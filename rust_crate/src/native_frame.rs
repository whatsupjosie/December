//! Headless native frame renderer for the PubCast Studio camera path.
//!
//! The recovered renderer owned the right wgpu ingredients but was tied to a
//! window surface, ignored `SceneManager`, and described a vertex layout that
//! did not match its shader.  This module keeps the useful GPU pipeline while
//! rendering the installed scene/mocap draw queue into a readable texture.

use anyhow::{anyhow, Context};
use base64::Engine;
use bytemuck::{Pod, Zeroable};
use nalgebra::{Isometry3, Matrix4, Perspective3, Point3, Vector3};
use serde::Serialize;
use sha2::{Digest, Sha256};
use std::sync::{Arc, Mutex, MutexGuard};
use wgpu::util::DeviceExt;

use crate::camera_control::FrameCameraState;
use crate::stage::Stage;
use crate::stage_gpu::{Mocap, StagePainter};
use crate::RenderTick;

pub const FRAME_WIDTH: u32 = 640;
pub const FRAME_HEIGHT: u32 = 360;
const FRAME_FORMAT: wgpu::TextureFormat = wgpu::TextureFormat::Rgba8UnormSrgb;
const DEPTH_FORMAT: wgpu::TextureFormat = wgpu::TextureFormat::Depth32Float;

#[derive(Debug, Clone, Serialize)]
pub struct NativeFrame {
    pub mime: &'static str,
    pub width: u32,
    pub height: u32,
    pub camera_id: String,
    pub camera_revision: u64,
    pub draw_calls: u32,
    pub instance_count: u32,
    pub sha256: String,
    pub base64: String,
    /// The 2.5D room this picture was drawn in, when a stage is set.
    #[serde(skip_serializing_if = "Option::is_none")]
    pub stage: Option<String>,
}

#[repr(C)]
#[derive(Clone, Copy, Pod, Zeroable)]
struct Vertex {
    position: [f32; 3],
    normal: [f32; 3],
    color: [f32; 3],
}

#[repr(C)]
#[derive(Clone, Copy, Pod, Zeroable)]
struct Instance {
    model_0: [f32; 4],
    model_1: [f32; 4],
    model_2: [f32; 4],
    model_3: [f32; 4],
    tint: [f32; 4],
}

#[repr(C)]
#[derive(Clone, Copy, Pod, Zeroable)]
struct CameraUniform {
    view_proj: [[f32; 4]; 4],
}

/// Cheap handle to the GPU state. Drawing happens on a blocking thread so a slow
/// GPU readback never stalls the socket and mocap tasks.
pub struct NativeFrameRenderer {
    gpu: Arc<Gpu>,
}

struct Gpu {
    /// One frame at a time: the camera uniform is shared, so writing it and
    /// submitting the pass that reads it must not interleave with another request.
    draw: Mutex<()>,
    device: wgpu::Device,
    queue: wgpu::Queue,
    pipeline: wgpu::RenderPipeline,
    camera_buffer: wgpu::Buffer,
    camera_bind_group: wgpu::BindGroup,
    vertex_buffer: wgpu::Buffer,
    index_buffer: wgpu::Buffer,
    index_count: u32,
    stage: StagePainter,
}

impl NativeFrameRenderer {
    pub async fn new() -> anyhow::Result<Self> {
        let instance = wgpu::Instance::new(wgpu::InstanceDescriptor {
            backends: wgpu::Backends::all(),
            ..Default::default()
        });
        let adapter = instance
            .request_adapter(&wgpu::RequestAdapterOptions {
                power_preference: wgpu::PowerPreference::HighPerformance,
                compatible_surface: None,
                force_fallback_adapter: false,
            })
            .await;
        let adapter = match adapter {
            Some(adapter) => adapter,
            None => instance.request_adapter(&wgpu::RequestAdapterOptions {
                power_preference: wgpu::PowerPreference::LowPower,
                compatible_surface: None,
                force_fallback_adapter: true,
            }).await.ok_or_else(|| anyhow!("no native GPU or standards-compliant software adapter is available"))?,
        };
        let (device, queue) = adapter
            .request_device(
                &wgpu::DeviceDescriptor {
                    label: Some("PubCast native frame device"),
                    required_features: wgpu::Features::empty(),
                    // Room pictures and avatar textures may be larger than the downlevel minimum.
                    required_limits: wgpu::Limits::downlevel_defaults().using_resolution(adapter.limits()),
                },
                None,
            )
            .await
            .context("native frame device request failed")?;

        let camera_buffer = device.create_buffer(&wgpu::BufferDescriptor {
            label: Some("PubCast camera uniform"),
            size: std::mem::size_of::<CameraUniform>() as u64,
            usage: wgpu::BufferUsages::UNIFORM | wgpu::BufferUsages::COPY_DST,
            mapped_at_creation: false,
        });
        let camera_layout = device.create_bind_group_layout(&wgpu::BindGroupLayoutDescriptor {
            label: Some("PubCast camera layout"),
            entries: &[wgpu::BindGroupLayoutEntry {
                binding: 0,
                visibility: wgpu::ShaderStages::VERTEX,
                ty: wgpu::BindingType::Buffer {
                    ty: wgpu::BufferBindingType::Uniform,
                    has_dynamic_offset: false,
                    min_binding_size: None,
                },
                count: None,
            }],
        });
        let camera_bind_group = device.create_bind_group(&wgpu::BindGroupDescriptor {
            label: Some("PubCast camera bind group"),
            layout: &camera_layout,
            entries: &[wgpu::BindGroupEntry {
                binding: 0,
                resource: camera_buffer.as_entire_binding(),
            }],
        });
        let shader = device.create_shader_module(wgpu::ShaderModuleDescriptor {
            label: Some("PubCast readable voxel shader"),
            source: wgpu::ShaderSource::Wgsl(include_str!("native_frame.wgsl").into()),
        });
        let pipeline_layout = device.create_pipeline_layout(&wgpu::PipelineLayoutDescriptor {
            label: Some("PubCast native frame pipeline layout"),
            bind_group_layouts: &[&camera_layout],
            push_constant_ranges: &[],
        });
        let pipeline = device.create_render_pipeline(&wgpu::RenderPipelineDescriptor {
            label: Some("PubCast native frame pipeline"),
            layout: Some(&pipeline_layout),
            vertex: wgpu::VertexState {
                module: &shader,
                entry_point: "vs_main",
                buffers: &[
                    wgpu::VertexBufferLayout {
                        array_stride: std::mem::size_of::<Vertex>() as u64,
                        step_mode: wgpu::VertexStepMode::Vertex,
                        attributes: &wgpu::vertex_attr_array![0 => Float32x3, 1 => Float32x3, 2 => Float32x3],
                    },
                    wgpu::VertexBufferLayout {
                        array_stride: std::mem::size_of::<Instance>() as u64,
                        step_mode: wgpu::VertexStepMode::Instance,
                        attributes: &wgpu::vertex_attr_array![3 => Float32x4, 4 => Float32x4, 5 => Float32x4, 6 => Float32x4, 7 => Float32x4],
                    },
                ],
            },
            fragment: Some(wgpu::FragmentState {
                module: &shader,
                entry_point: "fs_main",
                targets: &[Some(wgpu::ColorTargetState {
                    format: FRAME_FORMAT,
                    blend: Some(wgpu::BlendState::REPLACE),
                    write_mask: wgpu::ColorWrites::ALL,
                })],
            }),
            primitive: wgpu::PrimitiveState {
                topology: wgpu::PrimitiveTopology::TriangleList,
                cull_mode: Some(wgpu::Face::Back),
                front_face: wgpu::FrontFace::Ccw,
                ..Default::default()
            },
            depth_stencil: Some(wgpu::DepthStencilState {
                format: DEPTH_FORMAT,
                depth_write_enabled: true,
                depth_compare: wgpu::CompareFunction::Less,
                stencil: wgpu::StencilState::default(),
                bias: wgpu::DepthBiasState::default(),
            }),
            multisample: wgpu::MultisampleState::default(),
            multiview: None,
        });
        let (vertices, indices) = cube_mesh();
        let vertex_buffer = device.create_buffer_init(&wgpu::util::BufferInitDescriptor {
            label: Some("PubCast cube vertices"),
            contents: bytemuck::cast_slice(&vertices),
            usage: wgpu::BufferUsages::VERTEX,
        });
        let index_buffer = device.create_buffer_init(&wgpu::util::BufferInitDescriptor {
            label: Some("PubCast cube indices"),
            contents: bytemuck::cast_slice(&indices),
            usage: wgpu::BufferUsages::INDEX,
        });
        let stage = StagePainter::new(&device, FRAME_FORMAT);
        Ok(Self { gpu: Arc::new(Gpu { draw: Mutex::new(()), device, queue, pipeline, camera_buffer,
            camera_bind_group, vertex_buffer, index_buffer, index_count: indices.len() as u32, stage }) })
    }

    pub async fn render(&self, camera: &FrameCameraState, tick: &RenderTick) -> anyhow::Result<NativeFrame> {
        let instances = instances_for(tick);
        let (gpu, camera) = (Arc::clone(&self.gpu), camera.clone());
        tokio::task::spawn_blocking(move || gpu.draw_frame(&camera, &instances))
            .await
            .context("native frame task failed")?
    }

    /// The 2.5D stage: `seconds` is the animation clock.
    pub async fn render_stage(&self, camera: &FrameCameraState, stage: Arc<Stage>, seconds: f32, mocap: Mocap)
                              -> anyhow::Result<NativeFrame> {
        let (gpu, camera) = (Arc::clone(&self.gpu), camera.clone());
        tokio::task::spawn_blocking(move || gpu.draw_stage(&camera, &stage, seconds, &mocap))
            .await
            .context("native frame task failed")?
    }
}

impl Gpu {
    fn draw_frame(&self, camera: &FrameCameraState, instances: &[Instance]) -> anyhow::Result<NativeFrame> {
        if instances.is_empty() {
            return Err(anyhow!("the admitted scene has no drawable objects or performer joints"));
        }
        let uniform = CameraUniform { view_proj: matrix_columns(&view_projection(camera)?) };
        let turn = self.draw.lock().map_err(|_| anyhow!("an earlier native frame failed mid-draw; restart the renderer"))?;
        self.queue.write_buffer(&self.camera_buffer, 0, bytemuck::bytes_of(&uniform));
        let instance_buffer = self.device.create_buffer_init(&wgpu::util::BufferInitDescriptor {
            label: Some("PubCast frame instances"),
            contents: bytemuck::cast_slice(instances),
            usage: wgpu::BufferUsages::VERTEX,
        });
        let texture = self.frame_texture();
        let view = texture.create_view(&wgpu::TextureViewDescriptor::default());
        let depth = self.device.create_texture(&wgpu::TextureDescriptor {
            label: Some("PubCast native frame depth"),
            size: texture.size(),
            mip_level_count: 1,
            sample_count: 1,
            dimension: wgpu::TextureDimension::D2,
            format: DEPTH_FORMAT,
            usage: wgpu::TextureUsages::RENDER_ATTACHMENT,
            view_formats: &[],
        });
        let depth_view = depth.create_view(&wgpu::TextureViewDescriptor::default());
        let mut encoder = self.device.create_command_encoder(&wgpu::CommandEncoderDescriptor {
            label: Some("PubCast native frame commands"),
        });
        {
            let mut pass = encoder.begin_render_pass(&wgpu::RenderPassDescriptor {
                label: Some("PubCast native frame pass"),
                color_attachments: &[Some(wgpu::RenderPassColorAttachment {
                    view: &view,
                    resolve_target: None,
                    ops: wgpu::Operations {
                        load: wgpu::LoadOp::Clear(wgpu::Color { r: 0.015, g: 0.02, b: 0.03, a: 1.0 }),
                        store: wgpu::StoreOp::Store,
                    },
                })],
                depth_stencil_attachment: Some(wgpu::RenderPassDepthStencilAttachment {
                    view: &depth_view,
                    depth_ops: Some(wgpu::Operations { load: wgpu::LoadOp::Clear(1.0), store: wgpu::StoreOp::Discard }),
                    stencil_ops: None,
                }),
                occlusion_query_set: None,
                timestamp_writes: None,
            });
            pass.set_pipeline(&self.pipeline);
            pass.set_bind_group(0, &self.camera_bind_group, &[]);
            pass.set_vertex_buffer(0, self.vertex_buffer.slice(..));
            pass.set_vertex_buffer(1, instance_buffer.slice(..));
            pass.set_index_buffer(self.index_buffer.slice(..), wgpu::IndexFormat::Uint16);
            pass.draw_indexed(0..self.index_count, 0, 0..instances.len() as u32);
        }
        let png = self.read_back(encoder, &texture, turn)?;
        Ok(described(png, camera, 1, instances.len() as u32, None))
    }

    fn draw_stage(&self, camera: &FrameCameraState, stage: &Stage, seconds: f32, mocap: &Mocap) -> anyhow::Result<NativeFrame> {
        let turn = self.draw.lock().map_err(|_| anyhow!("an earlier native frame failed mid-draw; restart the renderer"))?;
        let texture = self.frame_texture();
        let mut encoder = self.device.create_command_encoder(&wgpu::CommandEncoderDescriptor {
            label: Some("PubCast stage frame commands"),
        });
        let (draw_calls, performers) = self.stage.encode(&self.device, &self.queue, &mut encoder, &texture,
                                                         stage, camera, seconds, mocap)?;
        let png = self.read_back(encoder, &texture, turn)?;
        Ok(described(png, camera, draw_calls, performers, Some(stage.id.clone())))
    }

    fn frame_texture(&self) -> wgpu::Texture {
        self.device.create_texture(&wgpu::TextureDescriptor {
            label: Some("PubCast readable native frame"),
            size: wgpu::Extent3d { width: FRAME_WIDTH, height: FRAME_HEIGHT, depth_or_array_layers: 1 },
            mip_level_count: 1,
            sample_count: 1,
            dimension: wgpu::TextureDimension::D2,
            format: FRAME_FORMAT,
            usage: wgpu::TextureUsages::RENDER_ATTACHMENT | wgpu::TextureUsages::COPY_SRC,
            view_formats: &[],
        })
    }

    /// Submit, copy the picture back from the GPU and encode it as PNG.
    fn read_back(&self, mut encoder: wgpu::CommandEncoder, texture: &wgpu::Texture, turn: MutexGuard<'_, ()>)
                 -> anyhow::Result<Vec<u8>> {
        let unpadded = FRAME_WIDTH * 4;
        let padded = ((unpadded + wgpu::COPY_BYTES_PER_ROW_ALIGNMENT - 1)
            / wgpu::COPY_BYTES_PER_ROW_ALIGNMENT) * wgpu::COPY_BYTES_PER_ROW_ALIGNMENT;
        let readback = self.device.create_buffer(&wgpu::BufferDescriptor {
            label: Some("PubCast native frame readback"),
            size: (padded * FRAME_HEIGHT) as u64,
            usage: wgpu::BufferUsages::COPY_DST | wgpu::BufferUsages::MAP_READ,
            mapped_at_creation: false,
        });
        encoder.copy_texture_to_buffer(
            wgpu::ImageCopyTexture {
                texture,
                mip_level: 0,
                origin: wgpu::Origin3d::ZERO,
                aspect: wgpu::TextureAspect::All,
            },
            wgpu::ImageCopyBuffer {
                buffer: &readback,
                layout: wgpu::ImageDataLayout {
                    offset: 0,
                    bytes_per_row: Some(padded),
                    rows_per_image: Some(FRAME_HEIGHT),
                },
            },
            wgpu::Extent3d { width: FRAME_WIDTH, height: FRAME_HEIGHT, depth_or_array_layers: 1 },
        );
        self.queue.submit(Some(encoder.finish()));
        let slice = readback.slice(..);
        let (tx, rx) = std::sync::mpsc::channel();
        slice.map_async(wgpu::MapMode::Read, move |result| { let _ = tx.send(result); });
        self.device.poll(wgpu::Maintain::Wait);
        rx.recv().context("native frame readback callback dropped")?
            .context("native frame readback mapping failed")?;
        let mapped = slice.get_mapped_range();
        let mut rgba = vec![0u8; (unpadded * FRAME_HEIGHT) as usize];
        for row in 0..FRAME_HEIGHT as usize {
            let source = &mapped[row * padded as usize..row * padded as usize + unpadded as usize];
            rgba[row * unpadded as usize..(row + 1) * unpadded as usize].copy_from_slice(source);
        }
        drop(mapped);
        readback.unmap();
        drop(turn); // PNG encoding does not touch the GPU; let the next frame start.
        encode_png(&rgba)
    }
}

fn described(png: Vec<u8>, camera: &FrameCameraState, draw_calls: u32, instance_count: u32, stage: Option<String>) -> NativeFrame {
    NativeFrame {
        mime: "image/png",
        width: FRAME_WIDTH,
        height: FRAME_HEIGHT,
        camera_id: camera.camera_id.clone(),
        camera_revision: camera.revision,
        draw_calls,
        instance_count,
        sha256: format!("{:x}", Sha256::digest(&png)),
        base64: base64::engine::general_purpose::STANDARD.encode(png),
        stage,
    }
}

fn view_projection(camera: &FrameCameraState) -> anyhow::Result<Matrix4<f32>> {
    let p = camera.pose.position.ok_or_else(|| anyhow!("Program camera has no position"))?;
    let r = camera.pose.rotation.ok_or_else(|| anyhow!("Program camera has no rotation"))?;
    let fov = camera.pose.fov.ok_or_else(|| anyhow!("Program camera has no field of view"))?;
    if !(1.0..=179.0).contains(&fov) || !p.iter().chain(r.iter()).all(|v| v.is_finite()) {
        return Err(anyhow!("Program camera pose is not finite and renderable"));
    }
    let pitch = (r[0] as f32).to_radians();
    let yaw = (r[1] as f32).to_radians();
    let forward = Vector3::new(yaw.sin() * pitch.cos(), pitch.sin(), yaw.cos() * pitch.cos());
    let eye = Point3::new(p[0] as f32, p[1] as f32, p[2] as f32);
    let target = eye + forward;
    let view = Isometry3::look_at_rh(&eye, &target, &Vector3::y()).to_homogeneous();
    let projection = Perspective3::new(FRAME_WIDTH as f32 / FRAME_HEIGHT as f32,
        (fov as f32).to_radians(), 0.1, 200.0).to_homogeneous();
    let depth = Matrix4::new(
        1.0, 0.0, 0.0, 0.0,
        0.0, 1.0, 0.0, 0.0,
        0.0, 0.0, 0.5, 0.5,
        0.0, 0.0, 0.0, 1.0,
    );
    Ok(depth * projection * view)
}

fn instances_for(tick: &RenderTick) -> Vec<Instance> {
    let mut result = Vec::new();
    for object in &tick.scene.objects {
        if object.kind != "static_mesh" && object.kind != "voxel_chunk" { continue; }
        if let Some(model) = matrix_from_flat(&object.model_matrix) {
            result.push(instance(model, [0.56, 0.67, 0.78, 1.0]));
        }
    }
    for (avatar_index, avatar) in tick.avatars.iter().enumerate() {
        let tint = if avatar_index % 2 == 0 { [0.91, 0.38, 0.55, 1.0] } else { [0.30, 0.70, 0.94, 1.0] };
        for matrix in avatar.world_matrices.chunks_exact(16) {
            if let Some(model) = matrix_from_flat(matrix) {
                let scaled = model * Matrix4::new_nonuniform_scaling(&Vector3::new(0.07, 0.07, 0.07));
                result.push(instance(scaled, tint));
            }
        }
    }
    result
}

fn matrix_from_flat(values: &[f32]) -> Option<Matrix4<f32>> {
    (values.len() == 16 && values.iter().all(|v| v.is_finite()))
        .then(|| Matrix4::from_column_slice(values))
}

fn instance(model: Matrix4<f32>, tint: [f32; 4]) -> Instance {
    let columns = matrix_columns(&model);
    Instance { model_0: columns[0], model_1: columns[1], model_2: columns[2], model_3: columns[3], tint }
}

fn matrix_columns(matrix: &Matrix4<f32>) -> [[f32; 4]; 4] {
    let s = matrix.as_slice();
    [[s[0],s[1],s[2],s[3]], [s[4],s[5],s[6],s[7]],
     [s[8],s[9],s[10],s[11]], [s[12],s[13],s[14],s[15]]]
}

fn encode_png(rgba: &[u8]) -> anyhow::Result<Vec<u8>> {
    let mut encoded = Vec::new();
    {
        let mut encoder = png::Encoder::new(&mut encoded, FRAME_WIDTH, FRAME_HEIGHT);
        encoder.set_color(png::ColorType::Rgba);
        encoder.set_depth(png::BitDepth::Eight);
        encoder.set_compression(png::Compression::Fast);
        let mut writer = encoder.write_header().context("PNG header failed")?;
        writer.write_image_data(rgba).context("PNG encoding failed")?;
    }
    Ok(encoded)
}

fn cube_mesh() -> (Vec<Vertex>, Vec<u16>) {
    let mut vertices = Vec::new();
    let mut indices = Vec::new();
    let faces = [
        ([0.0,0.0,1.0], [[-0.5,-0.5,0.5],[0.5,-0.5,0.5],[0.5,0.5,0.5],[-0.5,0.5,0.5]]),
        ([0.0,0.0,-1.0], [[0.5,-0.5,-0.5],[-0.5,-0.5,-0.5],[-0.5,0.5,-0.5],[0.5,0.5,-0.5]]),
        ([1.0,0.0,0.0], [[0.5,-0.5,0.5],[0.5,-0.5,-0.5],[0.5,0.5,-0.5],[0.5,0.5,0.5]]),
        ([-1.0,0.0,0.0], [[-0.5,-0.5,-0.5],[-0.5,-0.5,0.5],[-0.5,0.5,0.5],[-0.5,0.5,-0.5]]),
        ([0.0,1.0,0.0], [[-0.5,0.5,0.5],[0.5,0.5,0.5],[0.5,0.5,-0.5],[-0.5,0.5,-0.5]]),
        ([0.0,-1.0,0.0], [[-0.5,-0.5,-0.5],[0.5,-0.5,-0.5],[0.5,-0.5,0.5],[-0.5,-0.5,0.5]]),
    ];
    for (normal, positions) in faces {
        let base = vertices.len() as u16;
        vertices.extend(positions.map(|position| Vertex { position, normal, color: [1.0,1.0,1.0] }));
        indices.extend_from_slice(&[base,base+1,base+2,base,base+2,base+3]);
    }
    (vertices, indices)
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::{RenderedAvatar, SceneRenderQueue};

    fn camera(x: f64) -> FrameCameraState {
        FrameCameraState { camera_id: format!("c{x}"), mode: "Program".into(), revision: 1,
            pose: crate::camera_control::Pose { position: Some([x,1.65,4.0]), rotation: Some([0.0,180.0,0.0]), fov: Some(50.0), focus: Some(5.0) } }
    }

    #[test]
    fn camera_cut_changes_view_projection() {
        assert_ne!(view_projection(&camera(0.0)).unwrap(), view_projection(&camera(2.0)).unwrap());
    }

    #[test]
    fn admitted_joint_matrices_become_gpu_instances() {
        let tick = RenderTick { tick: 1, timestamp: 0.0, scene: SceneRenderQueue::default(), avatars: vec![RenderedAvatar {
            avatar_id: "walker".into(), timestamp: 0.0, world_matrices: Matrix4::<f32>::identity().as_slice().to_vec(),
            blendshapes: Default::default(), joint_count: 1, joint_names: vec!["Pelvis".into()],
        }] };
        assert_eq!(instances_for(&tick).len(), 1);
    }

    fn block(x: f32, y: f32, z: f32, size: f32) -> crate::SceneRenderObject {
        let mut model = Matrix4::<f32>::new_nonuniform_scaling(&Vector3::new(size, size, size));
        model[(0, 3)] = x;
        model[(1, 3)] = y;
        model[(2, 3)] = z;
        crate::SceneRenderObject { object_id: format!("b{z}"), kind: "static_mesh".into(), mesh_id: None,
            material_id: None, model_matrix: model.as_slice().to_vec() }
    }

    fn scene(objects: Vec<crate::SceneRenderObject>) -> RenderTick {
        RenderTick { tick: 1, timestamp: 0.0, avatars: vec![],
            scene: SceneRenderQueue { scene_name: Some("test".into()), objects } }
    }

    fn centre_pixel(frame: &NativeFrame) -> [u8; 4] {
        let png = base64::engine::general_purpose::STANDARD.decode(&frame.base64).unwrap();
        let mut reader = png::Decoder::new(png.as_slice()).read_info().unwrap();
        let mut pixels = vec![0u8; reader.output_buffer_size()];
        reader.next_frame(&mut pixels).unwrap();
        let at = ((FRAME_HEIGHT / 2) * FRAME_WIDTH + FRAME_WIDTH / 2) as usize * 4;
        [pixels[at], pixels[at + 1], pixels[at + 2], pixels[at + 3]]
    }

    #[tokio::test]
    async fn a_performer_behind_a_set_piece_stays_hidden() {
        let renderer = NativeFrameRenderer::new().await.unwrap();
        // Camera at z = 4 looking toward -z: the set piece at z = 1 is nearer than
        // the performer joint at z = -2. Joints are drawn last and in another colour.
        let near = block(0.0, 1.65, 1.0, 0.8);
        let mut joint = Matrix4::<f32>::new_scaling(1.2 / 0.07);
        joint[(1, 3)] = 1.65;
        joint[(2, 3)] = -2.0;
        let mut both = scene(vec![near.clone()]);
        both.avatars.push(RenderedAvatar { avatar_id: "behind".into(), timestamp: 0.0,
            world_matrices: joint.as_slice().to_vec(), blendshapes: Default::default(),
            joint_count: 1, joint_names: vec!["Pelvis".into()] });
        let alone = renderer.render(&camera(0.0), &scene(vec![near])).await.unwrap();
        let covered = renderer.render(&camera(0.0), &both).await.unwrap();
        assert_eq!(centre_pixel(&covered), centre_pixel(&alone), "the far performer painted over the near set piece");
    }

    #[tokio::test(flavor = "multi_thread", worker_threads = 8)]
    async fn simultaneous_requests_each_get_their_own_cameras_picture() {
        let renderer = std::sync::Arc::new(NativeFrameRenderer::new().await.unwrap());
        let tick = scene(vec![block(0.0, 1.65, 0.0, 0.8)]);
        let positions = [0.0, 0.6, -0.6, 1.2];
        let mut expected = Vec::new();
        for x in positions {
            expected.push(renderer.render(&camera(x), &tick).await.unwrap().sha256);
        }
        for _round in 0..25 {
            let jobs: Vec<_> = positions.iter().map(|&x| {
                let (renderer, tick) = (renderer.clone(), tick.clone());
                tokio::spawn(async move { renderer.render(&camera(x), &tick).await.unwrap().sha256 })
            }).collect();
            for (index, job) in jobs.into_iter().enumerate() {
                assert_eq!(job.await.unwrap(), expected[index], "a frame was drawn with another request's camera");
            }
        }
    }

    #[tokio::test]
    async fn gpu_readback_is_png_and_camera_cut_changes_pixels() {
        let renderer = NativeFrameRenderer::new().await.unwrap();
        let mut pose = Matrix4::<f32>::identity();
        pose[(1,3)] = 1.3;
        let tick = RenderTick { tick: 1, timestamp: 0.0, scene: SceneRenderQueue::default(), avatars: vec![RenderedAvatar {
            avatar_id: "walker".into(), timestamp: 0.0, world_matrices: pose.as_slice().to_vec(),
            blendshapes: Default::default(), joint_count: 1, joint_names: vec!["Pelvis".into()],
        }] };
        let a = renderer.render(&camera(0.0), &tick).await.unwrap();
        let b = renderer.render(&camera(1.2), &tick).await.unwrap();
        assert_eq!(a.mime, "image/png");
        assert!(a.base64.len() > 100);
        assert_ne!(a.sha256, b.sha256, "a real camera cut must change read-back pixels");
    }
}
