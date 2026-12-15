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
use std::panic::{catch_unwind, AssertUnwindSafe};
use std::sync::{Arc, Mutex, MutexGuard};
use std::time::Duration;
use tracing::{info, warn};
use wgpu::util::DeviceExt;

use crate::camera_control::FrameCameraState;
use crate::RenderTick;

pub const FRAME_WIDTH: u32 = 640;
pub const FRAME_HEIGHT: u32 = 360;
const FRAME_FORMAT: wgpu::TextureFormat = wgpu::TextureFormat::Rgba8UnormSrgb;

#[derive(Debug, Clone, Serialize)]
pub struct NativeFrame {
    pub mime: &'static str,
    pub width: u32,
    pub height: u32,
    pub camera_id: String,
    pub camera_revision: u64,
    pub draw_calls: u32,
    pub instance_count: u32,
    pub adapter: AdapterReport,
    pub sha256: String,
    pub base64: String,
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

/// What is actually doing the drawing. Sent with every frame so a software
/// fallback is never mistaken for the graphics card.
#[derive(Debug, Clone, Serialize)]
pub struct AdapterReport {
    pub name: String,
    pub backend: &'static str,
    pub kind: &'static str,
    pub software: bool,
    pub driver: String,
}

impl AdapterReport {
    fn from_info(info: &wgpu::AdapterInfo) -> Self {
        let name = info.name.to_ascii_lowercase();
        let software = info.device_type == wgpu::DeviceType::Cpu
            || ["llvmpipe", "softpipe", "swiftshader", "basic render"].iter().any(|s| name.contains(s));
        Self {
            name: info.name.clone(),
            backend: match info.backend {
                wgpu::Backend::Dx12 => "dx12",
                wgpu::Backend::Vulkan => "vulkan",
                wgpu::Backend::Gl => "gl",
                wgpu::Backend::Metal => "metal",
                _ => "other",
            },
            kind: match info.device_type {
                wgpu::DeviceType::DiscreteGpu => "discrete",
                wgpu::DeviceType::IntegratedGpu => "integrated",
                wgpu::DeviceType::VirtualGpu => "virtual",
                wgpu::DeviceType::Cpu => "cpu",
                wgpu::DeviceType::Other => "other",
            },
            software,
            driver: format!("{} {}", info.driver, info.driver_info).trim().to_string(),
        }
    }
}

/// Operator overrides for a machine where the automatic choice is wrong.
#[derive(Debug, Clone, Default)]
pub struct RenderPrefs {
    /// PUBCAST_RENDER_BACKEND: auto (default), dx12, vulkan or gl.
    pub backend: Option<String>,
    /// PUBCAST_RENDER_ADAPTER: part of the adapter's name, any case.
    pub adapter: Option<String>,
}

impl RenderPrefs {
    pub fn from_env() -> Self {
        let read = |key: &str| std::env::var(key).ok().map(|v| v.trim().to_ascii_lowercase()).filter(|v| !v.is_empty());
        Self { backend: read("PUBCAST_RENDER_BACKEND"), adapter: read("PUBCAST_RENDER_ADAPTER") }
    }

    fn backends(&self) -> anyhow::Result<Vec<wgpu::Backends>> {
        Ok(match self.backend.as_deref() {
            None | Some("auto") => {
                // Each platform's native API first; OpenGL last, for old machines.
                if cfg!(windows) {
                    vec![wgpu::Backends::DX12, wgpu::Backends::VULKAN, wgpu::Backends::GL]
                } else if cfg!(target_os = "macos") {
                    vec![wgpu::Backends::METAL]
                } else {
                    vec![wgpu::Backends::VULKAN, wgpu::Backends::GL]
                }
            }
            Some("dx12") => vec![wgpu::Backends::DX12],
            Some("vulkan") => vec![wgpu::Backends::VULKAN],
            Some("gl") => vec![wgpu::Backends::GL],
            Some("metal") => vec![wgpu::Backends::METAL],
            Some(other) => return Err(anyhow!("PUBCAST_RENDER_BACKEND={other} is not one of auto, dx12, vulkan, gl, metal")),
        })
    }
}

struct Gpu {
    device: wgpu::Device,
    queue: wgpu::Queue,
    pipeline: wgpu::RenderPipeline,
    camera_buffer: wgpu::Buffer,
    camera_bind_group: wgpu::BindGroup,
    vertex_buffer: wgpu::Buffer,
    index_buffer: wgpu::Buffer,
    index_count: u32,
    report: AdapterReport,
    fault: Arc<Mutex<Option<String>>>,
}

fn locked<T>(mutex: &Mutex<T>) -> MutexGuard<'_, T> {
    mutex.lock().unwrap_or_else(|poisoned| poisoned.into_inner())
}

fn panic_text(panic: Box<dyn std::any::Any + Send>) -> String {
    panic.downcast_ref::<&str>().map(|s| s.to_string())
        .or_else(|| panic.downcast_ref::<String>().cloned())
        .unwrap_or_else(|| "graphics driver panic".to_string())
}

/// Runs driver code that may panic, and reports the panic as an ordinary error.
fn guarded<T>(work: impl FnOnce() -> anyhow::Result<T>) -> anyhow::Result<T> {
    catch_unwind(AssertUnwindSafe(work)).unwrap_or_else(|panic| Err(anyhow!("{}", panic_text(panic))))
}

/// The adapters one graphics API offers, discrete cards first.
fn adapters_of(backend: wgpu::Backends) -> Vec<(AdapterReport, wgpu::Adapter)> {
    let listed = guarded(|| {
        let instance = wgpu::Instance::new(wgpu::InstanceDescriptor { backends: backend, ..Default::default() });
        Ok(instance.enumerate_adapters(backend))
    });
    let mut found: Vec<_> = match listed {
        Ok(adapters) => adapters.into_iter().map(|a| (AdapterReport::from_info(&a.get_info()), a)).collect(),
        Err(error) => {
            warn!("Could not list {backend:?} adapters: {error:#}");
            Vec::new()
        }
    };
    found.sort_by_key(|(report, _)| match report.kind {
        "discrete" => 0, "integrated" => 1, "virtual" => 2, "other" => 3, _ => 4,
    });
    found
}

/// An adapter is trusted only after it draws a test cube and gives the pixels back.
fn try_adapter(report: AdapterReport, adapter: &wgpu::Adapter, refusals: &mut Vec<String>) -> Option<Gpu> {
    let label = format!("{} ({})", report.name, report.backend);
    match guarded(|| {
        let gpu = Gpu::build(adapter, report)?;
        gpu.self_test()?;
        Ok(gpu)
    }) {
        Ok(gpu) => {
            info!("Drawing with {label}{}", if gpu.report.software { " - SOFTWARE rendering, no graphics card in use" } else { "" });
            Some(gpu)
        }
        Err(error) => {
            warn!("Cannot draw with {label}: {error:#}");
            refusals.push(format!("{label}: {error:#}"));
            None
        }
    }
}

/// Opens the first adapter that can really draw: hardware before software, then
/// in API preference order. A later API is only started if the earlier ones have
/// no working hardware, and one API's broken driver does not hide the others.
fn open_gpu(prefs: &RenderPrefs) -> anyhow::Result<Gpu> {
    let mut refusals = Vec::new();
    let mut software = Vec::new();
    let mut seen = Vec::new();
    let mut matched = prefs.adapter.is_none();
    for backend in prefs.backends()? {
        for (report, adapter) in adapters_of(backend) {
            seen.push(format!("{} ({})", report.name, report.backend));
            if let Some(wanted) = &prefs.adapter {
                if !report.name.to_ascii_lowercase().contains(wanted) { continue; }
                matched = true;
            }
            if report.software {
                software.push((report, adapter));
            } else if let Some(gpu) = try_adapter(report, &adapter, &mut refusals) {
                return Ok(gpu);
            }
        }
    }
    for (report, adapter) in software {
        if let Some(gpu) = try_adapter(report, &adapter, &mut refusals) {
            return Ok(gpu);
        }
    }
    if !matched {
        return Err(anyhow!("no graphics adapter named like '{}'; this machine offers: {}",
            prefs.adapter.as_deref().unwrap_or_default(), seen.join(", ")));
    }
    Err(anyhow!("no native GPU or standards-compliant software adapter is available{}{}",
        if refusals.is_empty() { "" } else { ": " }, refusals.join("; ")))
}

impl Gpu {
    fn build(adapter: &wgpu::Adapter, report: AdapterReport) -> anyhow::Result<Self> {
        let (device, queue) = tokio::runtime::Handle::current()
            .block_on(adapter.request_device(
                &wgpu::DeviceDescriptor {
                    label: Some("PubCast native frame device"),
                    required_features: wgpu::Features::empty(),
                    // The lowest tier: this pipeline needs no more, and old hardware offers no more.
                    required_limits: wgpu::Limits::downlevel_webgl2_defaults().using_resolution(adapter.limits()),
                },
                None,
            ))
            .context("native frame device request failed")?;
        // Without a handler a driver error panics the process.
        let fault = Arc::new(Mutex::new(None));
        let seen = Arc::clone(&fault);
        device.on_uncaptured_error(Box::new(move |error: wgpu::Error| {
            *locked(&seen) = Some(error.to_string());
        }));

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
            depth_stencil: None,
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
        Ok(Self { device, queue, pipeline, camera_buffer, camera_bind_group,
            vertex_buffer, index_buffer, index_count: indices.len() as u32, report, fault })
    }

    fn self_test(&self) -> anyhow::Result<()> {
        let view = Matrix4::new_nonuniform_scaling(&Vector3::new(0.5, 0.5, 0.25))
            .append_translation(&Vector3::new(0.0, 0.0, 0.5));
        let rgba = self.draw(&CameraUniform { view_proj: matrix_columns(&view) },
            &[instance(Matrix4::identity(), [1.0, 1.0, 1.0, 1.0])])?;
        let centre = ((FRAME_HEIGHT / 2 * FRAME_WIDTH + FRAME_WIDTH / 2) * 4) as usize;
        if rgba[centre..centre + 3] == rgba[..3] {
            return Err(anyhow!("test cube did not appear in the read-back pixels"));
        }
        Ok(())
    }

    fn draw(&self, uniform: &CameraUniform, instances: &[Instance]) -> anyhow::Result<Vec<u8>> {
        self.queue.write_buffer(&self.camera_buffer, 0, bytemuck::bytes_of(uniform));
        let instance_buffer = self.device.create_buffer_init(&wgpu::util::BufferInitDescriptor {
            label: Some("PubCast frame instances"),
            contents: bytemuck::cast_slice(instances),
            usage: wgpu::BufferUsages::VERTEX,
        });
        let texture = self.device.create_texture(&wgpu::TextureDescriptor {
            label: Some("PubCast readable native frame"),
            size: wgpu::Extent3d { width: FRAME_WIDTH, height: FRAME_HEIGHT, depth_or_array_layers: 1 },
            mip_level_count: 1,
            sample_count: 1,
            dimension: wgpu::TextureDimension::D2,
            format: FRAME_FORMAT,
            usage: wgpu::TextureUsages::RENDER_ATTACHMENT | wgpu::TextureUsages::COPY_SRC,
            view_formats: &[],
        });
        let view = texture.create_view(&wgpu::TextureViewDescriptor::default());
        let unpadded = FRAME_WIDTH * 4;
        let padded = ((unpadded + wgpu::COPY_BYTES_PER_ROW_ALIGNMENT - 1)
            / wgpu::COPY_BYTES_PER_ROW_ALIGNMENT) * wgpu::COPY_BYTES_PER_ROW_ALIGNMENT;
        let readback = self.device.create_buffer(&wgpu::BufferDescriptor {
            label: Some("PubCast native frame readback"),
            size: (padded * FRAME_HEIGHT) as u64,
            usage: wgpu::BufferUsages::COPY_DST | wgpu::BufferUsages::MAP_READ,
            mapped_at_creation: false,
        });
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
                depth_stencil_attachment: None,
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
        encoder.copy_texture_to_buffer(
            wgpu::ImageCopyTexture {
                texture: &texture,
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
        rx.recv_timeout(Duration::from_secs(10)).context("native frame readback callback never came")?
            .context("native frame readback mapping failed")?;
        let mapped = slice.get_mapped_range();
        let mut rgba = vec![0u8; (unpadded * FRAME_HEIGHT) as usize];
        for row in 0..FRAME_HEIGHT as usize {
            let source = &mapped[row * padded as usize..row * padded as usize + unpadded as usize];
            rgba[row * unpadded as usize..(row + 1) * unpadded as usize].copy_from_slice(source);
        }
        drop(mapped);
        readback.unmap();
        if let Some(fault) = locked(&self.fault).take() {
            return Err(anyhow!("graphics driver reported: {fault}"));
        }
        Ok(rgba)
    }
}

struct Shared {
    gpu: Mutex<Option<Gpu>>,
    prefs: RenderPrefs,
}

impl Shared {
    /// One frame at a time, on whatever device still works. A lost device
    /// (driver update, sleep, reset) is thrown away and opened again once.
    fn frame(&self, uniform: CameraUniform, instances: &[Instance]) -> anyhow::Result<(Vec<u8>, AdapterReport)> {
        let mut slot = locked(&self.gpu);
        let mut failure = String::new();
        for attempt in 1..=2 {
            if slot.is_none() {
                *slot = Some(open_gpu(&self.prefs)?);
            }
            let gpu = slot.as_ref().expect("opened above");
            match guarded(|| gpu.draw(&uniform, instances)) {
                Ok(rgba) => return Ok((rgba, gpu.report.clone())),
                Err(error) => {
                    failure = format!("{error:#}");
                    warn!("Frame failed (try {attempt} of 2), reopening the graphics device: {failure}");
                    let broken = slot.take();
                    let _ = catch_unwind(AssertUnwindSafe(move || drop(broken)));
                }
            }
        }
        Err(anyhow!("drawing failed twice: {failure}"))
    }
}

pub struct NativeFrameRenderer {
    shared: Arc<Shared>,
}

impl NativeFrameRenderer {
    pub async fn new() -> anyhow::Result<Self> {
        Self::with_prefs(RenderPrefs::from_env()).await
    }

    pub async fn with_prefs(prefs: RenderPrefs) -> anyhow::Result<Self> {
        tokio::task::spawn_blocking(move || {
            let gpu = open_gpu(&prefs)?;
            Ok(Self { shared: Arc::new(Shared { gpu: Mutex::new(Some(gpu)), prefs }) })
        })
        .await
        .context("graphics start-up task failed")?
    }

    pub async fn render(&self, camera: &FrameCameraState, tick: &RenderTick) -> anyhow::Result<NativeFrame> {
        let instances = instances_for(tick);
        if instances.is_empty() {
            return Err(anyhow!("the admitted scene has no drawable objects or performer joints"));
        }
        let uniform = CameraUniform { view_proj: matrix_columns(&view_projection(camera)?) };
        let instance_count = instances.len() as u32;
        let shared = Arc::clone(&self.shared);
        // Reading pixels back blocks, so it runs off the socket and mocap threads.
        let (png, adapter) = tokio::task::spawn_blocking(move || {
            let (rgba, adapter) = shared.frame(uniform, &instances)?;
            anyhow::Ok((encode_png(&rgba)?, adapter))
        })
        .await
        .context("frame task failed")??;
        let sha256 = format!("{:x}", Sha256::digest(&png));
        Ok(NativeFrame {
            mime: "image/png",
            width: FRAME_WIDTH,
            height: FRAME_HEIGHT,
            camera_id: camera.camera_id.clone(),
            camera_revision: camera.revision,
            draw_calls: 1,
            instance_count,
            adapter,
            sha256,
            base64: base64::engine::general_purpose::STANDARD.encode(png),
        })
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
    // Ids beginning "__" are health checks (e-Pete sends one every second), not performers.
    let performers = tick.avatars.iter().filter(|avatar| !avatar.avatar_id.starts_with("__"));
    for (avatar_index, avatar) in performers.enumerate() {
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

    fn walker_tick() -> RenderTick {
        let mut pose = Matrix4::<f32>::identity();
        pose[(1,3)] = 1.3;
        RenderTick { tick: 1, timestamp: 0.0, scene: SceneRenderQueue::default(), avatars: vec![RenderedAvatar {
            avatar_id: "walker".into(), timestamp: 0.0, world_matrices: pose.as_slice().to_vec(),
            blendshapes: Default::default(), joint_count: 1, joint_names: vec!["Pelvis".into()],
        }] }
    }

    #[tokio::test(flavor = "multi_thread", worker_threads = 4)]
    async fn many_shots_at_once_keep_their_own_camera() {
        let renderer = Arc::new(NativeFrameRenderer::new().await.unwrap());
        let tick = Arc::new(walker_tick());
        let want = [renderer.render(&camera(0.0), &tick).await.unwrap().sha256,
                    renderer.render(&camera(1.2), &tick).await.unwrap().sha256];
        let jobs: Vec<_> = (0..200usize).map(|i| {
            let (r, t) = (renderer.clone(), tick.clone());
            tokio::spawn(async move { (i % 2, r.render(&camera(if i % 2 == 0 { 0.0 } else { 1.2 }), &t).await.unwrap().sha256) })
        }).collect();
        for job in jobs {
            let (which, got) = job.await.unwrap();
            assert_eq!(got, want[which], "a shot showed another camera's view");
        }
    }

    #[tokio::test]
    async fn a_destroyed_graphics_device_is_reopened_and_draws_the_same_picture() {
        let renderer = NativeFrameRenderer::new().await.unwrap();
        let tick = walker_tick();
        let before = renderer.render(&camera(0.0), &tick).await.unwrap();
        locked(&renderer.shared.gpu).as_ref().unwrap().device.destroy();
        let after = renderer.render(&camera(0.0), &tick).await.expect("the renderer must recover");
        assert_eq!(before.sha256, after.sha256);
    }

    #[test]
    fn a_health_check_is_never_drawn_as_a_performer() {
        let mut tick = walker_tick();
        let real = instances_for(&tick).len();
        let mut probe = tick.avatars[0].clone();
        probe.avatar_id = "__epete_probe__".into();
        tick.avatars.push(probe);
        assert_eq!(instances_for(&tick).len(), real);
        tick.avatars.remove(0);
        assert!(instances_for(&tick).is_empty());
    }

    #[tokio::test]
    async fn bad_settings_are_refused_with_the_choices_named() {
        let bad = RenderPrefs { backend: Some("directx".into()), adapter: None };
        let error = NativeFrameRenderer::with_prefs(bad).await.err().unwrap().to_string();
        assert!(error.contains("dx12, vulkan, gl"), "{error}");
        let none = RenderPrefs { backend: None, adapter: Some("no-such-card".into()) };
        let error = NativeFrameRenderer::with_prefs(none).await.err().unwrap().to_string();
        assert!(error.contains("this machine offers"), "{error}");
    }
}
