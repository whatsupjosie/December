//! GPU side of the 2.5D stage: the room picture, then each performer far to
//! near, each followed by the furniture cut-outs that stand in front of them.

use std::collections::HashMap;
use std::sync::{Arc, Mutex, Weak};

use anyhow::{anyhow, bail};
use bytemuck::{Pod, Zeroable};
use wgpu::util::DeviceExt;

use crate::camera_control::FrameCameraState;
use crate::glb::Texture;
use crate::stage::{framing, place, Stage};

pub const SAMPLES: u32 = 4;
const DEPTH_FORMAT: wgpu::TextureFormat = wgpu::TextureFormat::Depth32Float;

/// Joint rotations that arrived live, per avatar id.
pub type Mocap = HashMap<String, HashMap<String, [f32; 4]>>;

#[repr(C)]
#[derive(Clone, Copy, Pod, Zeroable)]
struct StageVertex {
    position: [f32; 3],
    uv: [f32; 2],
    normal: [f32; 3],
    tint: [f32; 4],
    cutoff: f32,
}

#[derive(Default)]
struct Batch {
    vertices: Vec<StageVertex>,
    indices: Vec<u32>,
    /// (index range, texture)
    draws: Vec<(std::ops::Range<u32>, Arc<wgpu::BindGroup>)>,
}

impl Batch {
    fn push(&mut self, vertices: impl IntoIterator<Item = StageVertex>, indices: impl IntoIterator<Item = u32>,
            texture: Arc<wgpu::BindGroup>) {
        let base = self.vertices.len() as u32;
        let start = self.indices.len() as u32;
        self.vertices.extend(vertices);
        self.indices.extend(indices.into_iter().map(|i| base + i));
        self.draws.push((start..self.indices.len() as u32, texture));
    }
}

pub struct StagePainter {
    pipeline: wgpu::RenderPipeline,
    layout: wgpu::BindGroupLayout,
    clamp: wgpu::Sampler,
    repeat: wgpu::Sampler,
    /// Uploaded textures, kept while the picture they came from is alive.
    uploaded: Mutex<Vec<(Weak<Texture>, Arc<wgpu::BindGroup>)>>,
    white: Arc<Texture>,
}

impl StagePainter {
    pub fn new(device: &wgpu::Device, format: wgpu::TextureFormat) -> Self {
        let layout = device.create_bind_group_layout(&wgpu::BindGroupLayoutDescriptor {
            label: Some("PubCast stage texture layout"),
            entries: &[
                wgpu::BindGroupLayoutEntry {
                    binding: 0,
                    visibility: wgpu::ShaderStages::FRAGMENT,
                    ty: wgpu::BindingType::Texture {
                        sample_type: wgpu::TextureSampleType::Float { filterable: true },
                        view_dimension: wgpu::TextureViewDimension::D2,
                        multisampled: false,
                    },
                    count: None,
                },
                wgpu::BindGroupLayoutEntry {
                    binding: 1,
                    visibility: wgpu::ShaderStages::FRAGMENT,
                    ty: wgpu::BindingType::Sampler(wgpu::SamplerBindingType::Filtering),
                    count: None,
                },
            ],
        });
        let shader = device.create_shader_module(wgpu::ShaderModuleDescriptor {
            label: Some("PubCast stage shader"),
            source: wgpu::ShaderSource::Wgsl(include_str!("stage_frame.wgsl").into()),
        });
        let pipeline_layout = device.create_pipeline_layout(&wgpu::PipelineLayoutDescriptor {
            label: Some("PubCast stage pipeline layout"),
            bind_group_layouts: &[&layout],
            push_constant_ranges: &[],
        });
        let pipeline = device.create_render_pipeline(&wgpu::RenderPipelineDescriptor {
            label: Some("PubCast stage pipeline"),
            layout: Some(&pipeline_layout),
            vertex: wgpu::VertexState {
                module: &shader,
                entry_point: "vs_main",
                buffers: &[wgpu::VertexBufferLayout {
                    array_stride: std::mem::size_of::<StageVertex>() as u64,
                    step_mode: wgpu::VertexStepMode::Vertex,
                    attributes: &wgpu::vertex_attr_array![0 => Float32x3, 1 => Float32x2, 2 => Float32x3, 3 => Float32x4, 4 => Float32],
                }],
            },
            fragment: Some(wgpu::FragmentState {
                module: &shader,
                entry_point: "fs_main",
                targets: &[Some(wgpu::ColorTargetState {
                    format,
                    blend: Some(wgpu::BlendState::REPLACE),
                    write_mask: wgpu::ColorWrites::ALL,
                })],
            }),
            primitive: wgpu::PrimitiveState { cull_mode: None, ..Default::default() },
            depth_stencil: Some(wgpu::DepthStencilState {
                format: DEPTH_FORMAT,
                depth_write_enabled: true,
                depth_compare: wgpu::CompareFunction::Less,
                stencil: wgpu::StencilState::default(),
                bias: wgpu::DepthBiasState::default(),
            }),
            multisample: wgpu::MultisampleState { count: SAMPLES, ..Default::default() },
            multiview: None,
        });
        let sampler = |mode| {
            device.create_sampler(&wgpu::SamplerDescriptor {
                label: Some("PubCast stage sampler"),
                address_mode_u: mode,
                address_mode_v: mode,
                mag_filter: wgpu::FilterMode::Linear,
                min_filter: wgpu::FilterMode::Linear,
                mipmap_filter: wgpu::FilterMode::Linear,
                ..Default::default()
            })
        };
        Self {
            clamp: sampler(wgpu::AddressMode::ClampToEdge),
            repeat: sampler(wgpu::AddressMode::Repeat),
            pipeline,
            layout,
            uploaded: Mutex::new(Vec::new()),
            white: Arc::new(Texture { width: 1, height: 1, rgba: vec![255; 4] }),
        }
    }

    fn upload(&self, device: &wgpu::Device, queue: &wgpu::Queue, source: &Arc<Texture>, repeat: bool)
              -> anyhow::Result<Arc<wgpu::BindGroup>> {
        let mut cache = self.uploaded.lock().map_err(|_| anyhow!("texture cache is poisoned; restart the renderer"))?;
        cache.retain(|(alive, _)| alive.strong_count() > 0);
        if let Some((_, group)) = cache.iter().find(|(alive, _)| alive.as_ptr() == Arc::as_ptr(source)) {
            return Ok(group.clone());
        }
        let limit = device.limits().max_texture_dimension_2d;
        if source.width > limit || source.height > limit {
            bail!("a {}x{} picture is larger than this GPU's {limit} pixel limit", source.width, source.height);
        }
        let levels = 32 - source.width.max(source.height).leading_zeros();
        let texture = device.create_texture(&wgpu::TextureDescriptor {
            label: Some("PubCast stage texture"),
            size: wgpu::Extent3d { width: source.width, height: source.height, depth_or_array_layers: 1 },
            mip_level_count: levels,
            sample_count: 1,
            dimension: wgpu::TextureDimension::D2,
            format: wgpu::TextureFormat::Rgba8UnormSrgb,
            usage: wgpu::TextureUsages::TEXTURE_BINDING | wgpu::TextureUsages::COPY_DST,
            view_formats: &[],
        });
        let (mut width, mut height, mut pixels) = (source.width, source.height, source.rgba.clone());
        for level in 0..levels {
            queue.write_texture(
                wgpu::ImageCopyTexture { texture: &texture, mip_level: level, origin: wgpu::Origin3d::ZERO, aspect: wgpu::TextureAspect::All },
                &pixels,
                wgpu::ImageDataLayout { offset: 0, bytes_per_row: Some(width * 4), rows_per_image: Some(height) },
                wgpu::Extent3d { width, height, depth_or_array_layers: 1 },
            );
            (width, height, pixels) = halve(width, height, &pixels);
        }
        let view = texture.create_view(&wgpu::TextureViewDescriptor::default());
        let group = Arc::new(device.create_bind_group(&wgpu::BindGroupDescriptor {
            label: Some("PubCast stage texture group"),
            layout: &self.layout,
            entries: &[
                wgpu::BindGroupEntry { binding: 0, resource: wgpu::BindingResource::TextureView(&view) },
                wgpu::BindGroupEntry {
                    binding: 1,
                    resource: wgpu::BindingResource::Sampler(if repeat { &self.repeat } else { &self.clamp }),
                },
            ],
        }));
        cache.push((Arc::downgrade(source), group.clone()));
        Ok(group)
    }

    /// The batches to draw in order: the room, then one per performer.
    fn batches(&self, device: &wgpu::Device, queue: &wgpu::Queue, stage: &Stage, camera: &FrameCameraState,
               frame: [f32; 2], seconds: f32, mocap: &Mocap) -> anyhow::Result<Vec<Batch>> {
        let home = stage.homes.get(&camera.camera_id).copied().unwrap_or([0.0, 1.65, 4.0]);
        let view = framing(stage, camera, home, frame)?;
        let picture = stage.plate.as_ref().ok_or_else(|| anyhow::anyhow!("stage has no painted room"))?;
        let (width, height) = (picture.width as f32, picture.height as f32);
        let plate = self.upload(device, queue, picture, false)?;
        // A point of the painting, painted as it is, at the given depth.
        let painted = |point: [f32; 2], depth: f32| {
            let ndc = view.to_ndc(point, frame);
            StageVertex { position: [ndc[0], ndc[1], depth], uv: [point[0] / width, point[1] / height],
                          normal: [0.0; 3], tint: [1.0; 4], cutoff: 0.0 }
        };

        let mut room = Batch::default();
        room.push([[0.0, 0.0], [width, 0.0], [width, height], [0.0, height]].map(|p| painted(p, 0.999)),
                  [0, 1, 2, 0, 2, 3], plate.clone());
        let mut batches = vec![room];
        for performer in &stage.performers {
            let placed = place(performer, seconds, mocap.get(&performer.spec.avatar_id));
            let mut batch = Batch::default();
            for (primitive, vertices) in performer.model.primitives.iter().zip(placed) {
                let source = match primitive.texture {
                    Some(index) => &performer.model.textures[index],
                    None => &self.white,
                };
                let texture = self.upload(device, queue, source, true)?;
                let vertices = vertices.iter().zip(&primitive.vertices).map(|(at, v)| {
                    let ndc = view.to_ndc(at.picture, frame);
                    StageVertex { position: [ndc[0], ndc[1], (0.5 - at.depth * 0.2).clamp(0.01, 0.99)],
                                  uv: v.uv, normal: at.normal, tint: primitive.color, cutoff: primitive.alpha_cutoff }
                });
                // Counter-clockwise stays front-facing through the picture mapping.
                batch.push(vertices, primitive.indices.iter().copied(), texture);
            }
            if !performer.cutouts.is_empty() {
                let count = performer.cutouts.len() as u32;
                batch.push(performer.cutouts.iter().map(|&p| painted(p, 0.0)), 0..count, plate.clone());
            }
            batches.push(batch);
        }
        Ok(batches)
    }

    /// Record the stage into `target` (the single-sample frame texture).
    #[allow(clippy::too_many_arguments)]
    pub fn encode(&self, device: &wgpu::Device, queue: &wgpu::Queue, encoder: &mut wgpu::CommandEncoder,
                  target: &wgpu::Texture, stage: &Stage, camera: &FrameCameraState, seconds: f32, mocap: &Mocap)
                  -> anyhow::Result<(u32, u32)> {
        let size = target.size();
        let batches = self.batches(device, queue, stage, camera, [size.width as f32, size.height as f32], seconds, mocap)?;
        let attachment = |format| {
            device.create_texture(&wgpu::TextureDescriptor {
                label: Some("PubCast stage multisample target"),
                size,
                mip_level_count: 1,
                sample_count: SAMPLES,
                dimension: wgpu::TextureDimension::D2,
                format,
                usage: wgpu::TextureUsages::RENDER_ATTACHMENT,
                view_formats: &[],
            }).create_view(&wgpu::TextureViewDescriptor::default())
        };
        let (color, depth) = (attachment(target.format()), attachment(DEPTH_FORMAT));
        let resolved = target.create_view(&wgpu::TextureViewDescriptor::default());
        let mut draw_calls = 0;
        for (index, batch) in batches.iter().enumerate() {
            let vertices = device.create_buffer_init(&wgpu::util::BufferInitDescriptor {
                label: Some("PubCast stage vertices"),
                contents: bytemuck::cast_slice(&batch.vertices),
                usage: wgpu::BufferUsages::VERTEX,
            });
            let indices = device.create_buffer_init(&wgpu::util::BufferInitDescriptor {
                label: Some("PubCast stage indices"),
                contents: bytemuck::cast_slice(&batch.indices),
                usage: wgpu::BufferUsages::INDEX,
            });
            let load = if index == 0 { wgpu::LoadOp::Clear(wgpu::Color::BLACK) } else { wgpu::LoadOp::Load };
            let mut pass = encoder.begin_render_pass(&wgpu::RenderPassDescriptor {
                label: Some("PubCast stage pass"),
                color_attachments: &[Some(wgpu::RenderPassColorAttachment {
                    view: &color,
                    resolve_target: Some(&resolved),
                    ops: wgpu::Operations { load, store: wgpu::StoreOp::Store },
                })],
                // Each performer starts with an empty depth buffer: who is in
                // front of whom is the drawing order, as in the World Walker.
                depth_stencil_attachment: Some(wgpu::RenderPassDepthStencilAttachment {
                    view: &depth,
                    depth_ops: Some(wgpu::Operations { load: wgpu::LoadOp::Clear(1.0), store: wgpu::StoreOp::Discard }),
                    stencil_ops: None,
                }),
                occlusion_query_set: None,
                timestamp_writes: None,
            });
            pass.set_pipeline(&self.pipeline);
            pass.set_vertex_buffer(0, vertices.slice(..));
            pass.set_index_buffer(indices.slice(..), wgpu::IndexFormat::Uint32);
            for (range, texture) in &batch.draws {
                pass.set_bind_group(0, texture, &[]);
                pass.draw_indexed(range.clone(), 0, 0..1);
                draw_calls += 1;
            }
        }
        Ok((draw_calls, stage.performers.len() as u32))
    }
}

fn srgb_to_linear(v: u8) -> f32 {
    let v = v as f32 / 255.0;
    if v <= 0.04045 { v / 12.92 } else { ((v + 0.055) / 1.055).powf(2.4) }
}

fn linear_to_srgb(v: f32) -> u8 {
    let v = if v <= 0.003_130_8 { v * 12.92 } else { 1.055 * v.powf(1.0 / 2.4) - 0.055 };
    (v * 255.0).round().clamp(0.0, 255.0) as u8
}

/// The next mip level: a 2x2 average done in linear light.
fn halve(width: u32, height: u32, rgba: &[u8]) -> (u32, u32, Vec<u8>) {
    let (w, h) = ((width / 2).max(1), (height / 2).max(1));
    let mut out = Vec::with_capacity((w * h * 4) as usize);
    for y in 0..h {
        for x in 0..w {
            let at = |dx: u32, dy: u32| {
                let (sx, sy) = ((x * 2 + dx).min(width - 1), (y * 2 + dy).min(height - 1));
                ((sy * width + sx) * 4) as usize
            };
            let block = [at(0, 0), at(1, 0), at(0, 1), at(1, 1)];
            for channel in 0..3 {
                let sum: f32 = block.iter().map(|&i| srgb_to_linear(rgba[i + channel])).sum();
                out.push(linear_to_srgb(sum / 4.0));
            }
            let alpha: u32 = block.iter().map(|&i| rgba[i + 3] as u32).sum();
            out.push(((alpha + 2) / 4) as u8);
        }
    }
    (w, h, out)
}
