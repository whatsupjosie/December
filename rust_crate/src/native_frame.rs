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
use crate::stage::{Stage, VoxelReceipt, VoxelSet};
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
    /// The graphics adapter that drew it, so a software fallback is never mistaken for the card.
    pub adapter: AdapterReport,
    pub sha256: String,
    pub base64: String,
    /// The 2.5D room this picture was drawn in, when a stage is set.
    #[serde(skip_serializing_if = "Option::is_none")]
    pub stage: Option<String>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub voxel: Option<VoxelReceipt>,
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

/// A failure of the graphics device itself (lost, reset, a driver error or panic,
/// a readback that never came back), as opposed to a request it cannot draw.
/// Only these make the renderer throw the device away and open it again.
#[derive(Debug)]
struct DeviceFault(String);
impl std::fmt::Display for DeviceFault {
    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result { f.write_str(&self.0) }
}
impl std::error::Error for DeviceFault {}
fn fault(message: impl Into<String>) -> anyhow::Error { anyhow::Error::new(DeviceFault(message.into())) }

/// Cheap handle to the GPU state. Drawing happens on a blocking thread so a slow
/// GPU readback never stalls the socket and mocap tasks. The device itself can be
/// replaced: after a device fault the next request opens a working one again.
pub struct NativeFrameRenderer {
    shared: Arc<Shared>,
}

struct Shared {
    gpu: Mutex<Option<Arc<Gpu>>>,
    prefs: RenderPrefs,
}

impl Shared {
    fn current(&self) -> anyhow::Result<Arc<Gpu>> {
        let mut slot = locked(&self.gpu);
        if slot.is_none() {
            *slot = Some(Arc::new(open_gpu(&self.prefs)?));
        }
        Ok(Arc::clone(slot.as_ref().expect("opened above")))
    }

    /// Run one drawing job; a device fault drops that device and the job is tried
    /// once more on a freshly opened one. Other errors are returned as they are.
    fn with_gpu<T>(&self, work: impl Fn(&Gpu) -> anyhow::Result<T>) -> anyhow::Result<T> {
        let mut last = String::new();
        for attempt in 1..=2 {
            let gpu = self.current()?;
            match guarded(|| work(&gpu)) {
                Ok(value) => return Ok(value),
                Err(error) if error.downcast_ref::<DeviceFault>().is_some() => {
                    last = format!("{error:#}");
                    warn!("Graphics device failed (try {attempt} of 2), opening it again: {last}");
                    let mut slot = locked(&self.gpu);
                    if slot.as_ref().is_some_and(|current| Arc::ptr_eq(current, &gpu)) {
                        let broken = slot.take();
                        drop(slot);
                        let _ = catch_unwind(AssertUnwindSafe(move || drop(broken)));
                    }
                }
                Err(error) => return Err(error),
            }
        }
        Err(anyhow!("drawing failed twice: {last}"))
    }
}

struct Gpu {
    report: AdapterReport,
    /// The driver's own error reports, which would otherwise panic the process.
    errors: Arc<Mutex<Option<String>>>,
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
    /// For the per-picture camera uniforms of a video slot (several cameras in one submission).
    camera_layout: wgpu::BindGroupLayout,
}

/// One camera's picture at a chosen size, for continuous video.
#[derive(Clone)]
pub struct VideoJob {
    pub camera: FrameCameraState,
    pub width: u32,
    pub height: u32,
}

/// What every picture of one video slot shows: the same moment for every camera.
pub enum VideoScene {
    Blocks(RenderTick),
    Stage { stage: Arc<Stage>, seconds: f32, mocap: Mocap },
}

/// Smallest and largest video picture: even sizes only (the encoders' 4:2:0 needs them), up to 4K UHD.
pub const VIDEO_MIN_SIDE: u32 = 16;
pub const VIDEO_MAX_WIDTH: u32 = 3840;
pub const VIDEO_MAX_HEIGHT: u32 = 2160;

impl NativeFrameRenderer {
    pub async fn new() -> anyhow::Result<Self> {
        Self::with_prefs(RenderPrefs::from_env()).await
    }

    pub async fn with_prefs(prefs: RenderPrefs) -> anyhow::Result<Self> {
        tokio::task::spawn_blocking(move || {
            let gpu = Arc::new(open_gpu(&prefs)?);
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
        let (shared, camera) = (Arc::clone(&self.shared), camera.clone());
        tokio::task::spawn_blocking(move || shared.with_gpu(|gpu| gpu.draw_frame(&camera, &instances)))
            .await
            .context("native frame task failed")?
    }

    /// Every camera of one video slot, drawn in one GPU submission and read back as
    /// raw RGBA rows (top row first, no padding). One result per job, in order: a
    /// camera that cannot be drawn fails alone and the others still get their picture.
    pub async fn render_video(&self, jobs: Vec<VideoJob>, scene: Arc<VideoScene>)
                              -> anyhow::Result<Vec<anyhow::Result<Vec<u8>>>> {
        let shared = Arc::clone(&self.shared);
        tokio::task::spawn_blocking(move || shared.with_gpu(|gpu| gpu.draw_video(&jobs, &scene)))
            .await
            .context("video frame task failed")?
    }

    /// The 2.5D stage: `seconds` is the animation clock.
    pub async fn render_stage(&self, camera: &FrameCameraState, stage: Arc<Stage>, seconds: f32, mocap: Mocap)
                              -> anyhow::Result<NativeFrame> {
        let (shared, camera) = (Arc::clone(&self.shared), camera.clone());
        tokio::task::spawn_blocking(move || shared.with_gpu(|gpu| gpu.draw_stage(&camera, &stage, seconds, &mocap)))
            .await
            .context("native frame task failed")?
    }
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
    catch_unwind(AssertUnwindSafe(work)).unwrap_or_else(|panic| Err(fault(format!("graphics driver panic: {}", panic_text(panic)))))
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
                    // Room pictures and avatar textures may be larger than the downlevel minimum.
                    required_limits: wgpu::Limits::downlevel_defaults().using_resolution(adapter.limits()),
                },
                None,
            ))
            .context("native frame device request failed")?;
        // Without a handler a driver error panics the process.
        let errors = Arc::new(Mutex::new(None));
        let seen = Arc::clone(&errors);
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
        Ok(Self { report, errors, draw: Mutex::new(()), device, queue, pipeline, camera_buffer,
            camera_bind_group, vertex_buffer, index_buffer, index_count: indices.len() as u32, stage,
            camera_layout })
    }

    /// Before an adapter is trusted it must draw a cube and give the pixels back.
    fn self_test(&self) -> anyhow::Result<()> {
        let view = Matrix4::new_nonuniform_scaling(&Vector3::new(0.5, 0.5, 0.25))
            .append_translation(&Vector3::new(0.0, 0.0, 0.5));
        let rgba = self.draw_blocks(matrix_columns(&view), &[instance(Matrix4::identity(), [1.0, 1.0, 1.0, 1.0])])?;
        let centre = ((FRAME_HEIGHT / 2 * FRAME_WIDTH + FRAME_WIDTH / 2) * 4) as usize;
        if rgba[centre..centre + 3] == rgba[..3] {
            return Err(anyhow!("test cube did not appear in the read-back pixels"));
        }
        Ok(())
    }

    fn take_turn(&self) -> anyhow::Result<MutexGuard<'_, ()>> {
        self.draw.lock().map_err(|_| fault("an earlier frame failed mid-draw on this device"))
    }

    /// A driver error reported since the last check: the device is no longer trusted.
    fn check_errors(&self) -> anyhow::Result<()> {
        match locked(&self.errors).take() {
            Some(error) => Err(fault(format!("graphics driver reported: {error}"))),
            None => Ok(()),
        }
    }

    /// Wait for a buffer mapping. A lost device may never answer, so this gives up.
    fn wait_mapped<T>(&self, rx: &std::sync::mpsc::Receiver<T>) -> anyhow::Result<T> {
        self.device.poll(wgpu::Maintain::Wait);
        rx.recv_timeout(Duration::from_secs(10)).map_err(|_| fault("the GPU never returned the picture"))
    }

    fn draw_frame(&self, camera: &FrameCameraState, instances: &[Instance]) -> anyhow::Result<NativeFrame> {
        let view_proj = matrix_columns(&view_projection(camera, FRAME_WIDTH, FRAME_HEIGHT)?);
        let rgba = self.draw_blocks(view_proj, instances)?;
        Ok(described(encode_png(&rgba)?, camera, 1, instances.len() as u32, None, &self.report))
    }

    fn draw_blocks(&self, view_proj: [[f32; 4]; 4], instances: &[Instance]) -> anyhow::Result<Vec<u8>> {
        let uniform = CameraUniform { view_proj };
        let turn = self.take_turn()?;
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
        self.read_back(encoder, &texture, turn)
    }

    fn draw_stage(&self, camera: &FrameCameraState, stage: &Stage, seconds: f32, mocap: &Mocap) -> anyhow::Result<NativeFrame> {
        if let Some(voxel) = &stage.voxel {
            let instances = voxel_instances(voxel);
            let framed = voxel_camera(camera, stage, voxel);
            let projection = matrix_columns(&view_projection(&framed, FRAME_WIDTH, FRAME_HEIGHT)?);
            let rgba = self.draw_blocks(projection, &instances)?;
            anyhow::ensure!(rgba.chunks_exact(4).any(|pixel| pixel != &rgba[..4]),
                            "the selected voxel set is outside the camera frame");
            let mut frame = described(encode_png(&rgba)?, camera, 1, instances.len() as u32,
                                      Some(stage.id.clone()), &self.report);
            frame.voxel = Some(voxel.receipt.clone());
            return Ok(frame);
        }
        let turn = self.take_turn()?;
        let texture = self.frame_texture();
        let mut encoder = self.device.create_command_encoder(&wgpu::CommandEncoderDescriptor {
            label: Some("PubCast stage frame commands"),
        });
        let (draw_calls, performers) = self.stage.encode(&self.device, &self.queue, &mut encoder, &texture,
                                                         stage, camera, seconds, mocap)?;
        let rgba = self.read_back(encoder, &texture, turn)?;
        Ok(described(encode_png(&rgba)?, camera, draw_calls, performers, Some(stage.id.clone()), &self.report))
    }

    fn frame_texture(&self) -> wgpu::Texture {
        self.sized_texture(FRAME_WIDTH, FRAME_HEIGHT)
    }

    fn sized_texture(&self, width: u32, height: u32) -> wgpu::Texture {
        self.device.create_texture(&wgpu::TextureDescriptor {
            label: Some("PubCast readable native frame"),
            size: wgpu::Extent3d { width, height, depth_or_array_layers: 1 },
            mip_level_count: 1,
            sample_count: 1,
            dimension: wgpu::TextureDimension::D2,
            format: FRAME_FORMAT,
            usage: wgpu::TextureUsages::RENDER_ATTACHMENT | wgpu::TextureUsages::COPY_SRC,
            view_formats: &[],
        })
    }

    fn draw_video(&self, jobs: &[VideoJob], scene: &VideoScene) -> anyhow::Result<Vec<anyhow::Result<Vec<u8>>>> {
        let instances = match scene {
            VideoScene::Blocks(tick) => instances_for(tick),
            VideoScene::Stage { stage, .. } => stage.voxel.as_ref().map(voxel_instances).unwrap_or_default(),
        };
        let instance_buffer = (!instances.is_empty()).then(|| self.device.create_buffer_init(&wgpu::util::BufferInitDescriptor {
            label: Some("PubCast video instances"),
            contents: bytemuck::cast_slice(&instances),
            usage: wgpu::BufferUsages::VERTEX,
        }));
        let turn = self.take_turn()?;
        let mut encoder = self.device.create_command_encoder(&wgpu::CommandEncoderDescriptor {
            label: Some("PubCast video slot commands"),
        });
        // Per job: Ok((readback buffer, padded row bytes, width, height)) or why it could not be drawn.
        let mut pending: Vec<anyhow::Result<(wgpu::Buffer, u32, u32, u32)>> = Vec::with_capacity(jobs.len());
        for job in jobs {
            let drawn = (|| -> anyhow::Result<(wgpu::Buffer, u32, u32, u32)> {
                let (width, height) = (job.width, job.height);
                anyhow::ensure!(width % 2 == 0 && height % 2 == 0
                    && (VIDEO_MIN_SIDE..=VIDEO_MAX_WIDTH).contains(&width)
                    && (VIDEO_MIN_SIDE..=VIDEO_MAX_HEIGHT).contains(&height),
                    "video size {width}x{height} is not an even size from 16x16 to 3840x2160");
                let texture = self.sized_texture(width, height);
                match scene {
                    VideoScene::Stage { stage, seconds, mocap } if stage.voxel.is_none() => {
                        self.stage.encode(&self.device, &self.queue, &mut encoder, &texture, stage, &job.camera, *seconds, mocap)?;
                    }
                    _ => {
                        let Some(instance_buffer) = instance_buffer.as_ref() else {
                            return Err(anyhow!("the admitted scene has no drawable objects or performer joints"));
                        };
                        // Its own uniform: a shared one would be overwritten by the next camera
                        // before this submission runs.
                        let camera = match scene {
                            VideoScene::Stage { stage, .. } => stage.voxel.as_ref()
                                .map(|voxel| voxel_camera(&job.camera, stage, voxel))
                                .unwrap_or_else(|| job.camera.clone()),
                            VideoScene::Blocks(_) => job.camera.clone(),
                        };
                        let uniform = CameraUniform { view_proj: matrix_columns(&view_projection(&camera, width, height)?) };
                        let buffer = self.device.create_buffer_init(&wgpu::util::BufferInitDescriptor {
                            label: Some("PubCast video camera uniform"),
                            contents: bytemuck::bytes_of(&uniform),
                            usage: wgpu::BufferUsages::UNIFORM,
                        });
                        let bind_group = self.device.create_bind_group(&wgpu::BindGroupDescriptor {
                            label: Some("PubCast video camera bind group"),
                            layout: &self.camera_layout,
                            entries: &[wgpu::BindGroupEntry { binding: 0, resource: buffer.as_entire_binding() }],
                        });
                        self.encode_blocks(&mut encoder, &texture, &bind_group, instance_buffer, instances.len() as u32);
                    }
                }
                let padded = padded_row(width);
                let readback = self.device.create_buffer(&wgpu::BufferDescriptor {
                    label: Some("PubCast video readback"),
                    size: (padded * height) as u64,
                    usage: wgpu::BufferUsages::COPY_DST | wgpu::BufferUsages::MAP_READ,
                    mapped_at_creation: false,
                });
                copy_to_buffer(&mut encoder, &texture, &readback, padded, width, height);
                Ok((readback, padded, width, height))
            })();
            pending.push(drawn);
        }
        self.queue.submit(Some(encoder.finish()));
        let (tx, rx) = std::sync::mpsc::channel();
        let mut waiting = 0;
        for (index, entry) in pending.iter().enumerate() {
            if let Ok((buffer, ..)) = entry {
                let tx = tx.clone();
                buffer.slice(..).map_async(wgpu::MapMode::Read, move |result| { let _ = tx.send((index, result)); });
                waiting += 1;
            }
        }
        drop(tx);
        let mut mapped: Vec<Option<Result<(), wgpu::BufferAsyncError>>> = (0..pending.len()).map(|_| None).collect();
        for _ in 0..waiting {
            let (index, result) = self.wait_mapped(&rx)?;
            if let Err(error) = &result {
                return Err(fault(format!("video readback mapping failed: {error}")));
            }
            mapped[index] = Some(result);
        }
        let mut results = Vec::with_capacity(pending.len());
        for (index, entry) in pending.into_iter().enumerate() {
            results.push(match entry {
                Err(error) => Err(error),
                Ok((buffer, padded, width, height)) => match mapped[index].take() {
                    Some(Ok(())) => {
                        let rgba = unpad(&buffer.slice(..).get_mapped_range(), padded, width, height);
                        buffer.unmap();
                        Ok(rgba)
                    }
                    Some(Err(error)) => Err(anyhow!("video readback mapping failed: {error}")),
                    None => Err(anyhow!("video readback never completed")),
                },
            });
        }
        drop(turn);
        self.check_errors()?;
        Ok(results)
    }

    fn encode_blocks(&self, encoder: &mut wgpu::CommandEncoder, texture: &wgpu::Texture, camera: &wgpu::BindGroup,
                     instances: &wgpu::Buffer, instance_count: u32) {
        let view = texture.create_view(&wgpu::TextureViewDescriptor::default());
        let depth = self.device.create_texture(&wgpu::TextureDescriptor {
            label: Some("PubCast video depth"),
            size: texture.size(),
            mip_level_count: 1,
            sample_count: 1,
            dimension: wgpu::TextureDimension::D2,
            format: DEPTH_FORMAT,
            usage: wgpu::TextureUsages::RENDER_ATTACHMENT,
            view_formats: &[],
        });
        let depth_view = depth.create_view(&wgpu::TextureViewDescriptor::default());
        let mut pass = encoder.begin_render_pass(&wgpu::RenderPassDescriptor {
            label: Some("PubCast video block pass"),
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
        pass.set_bind_group(0, camera, &[]);
        pass.set_vertex_buffer(0, self.vertex_buffer.slice(..));
        pass.set_vertex_buffer(1, instances.slice(..));
        pass.set_index_buffer(self.index_buffer.slice(..), wgpu::IndexFormat::Uint16);
        pass.draw_indexed(0..self.index_count, 0, 0..instance_count);
    }

    /// Submit and copy the picture back from the GPU as raw RGBA rows.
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
        self.wait_mapped(&rx)?.map_err(|error| fault(format!("native frame readback mapping failed: {error}")))?;
        let mapped = slice.get_mapped_range();
        let mut rgba = vec![0u8; (unpadded * FRAME_HEIGHT) as usize];
        for row in 0..FRAME_HEIGHT as usize {
            let source = &mapped[row * padded as usize..row * padded as usize + unpadded as usize];
            rgba[row * unpadded as usize..(row + 1) * unpadded as usize].copy_from_slice(source);
        }
        drop(mapped);
        readback.unmap();
        drop(turn); // PNG encoding does not touch the GPU; let the next frame start.
        self.check_errors()?;
        Ok(rgba)
    }
}

fn described(png: Vec<u8>, camera: &FrameCameraState, draw_calls: u32, instance_count: u32, stage: Option<String>,
             adapter: &AdapterReport) -> NativeFrame {
    NativeFrame {
        mime: "image/png",
        width: FRAME_WIDTH,
        height: FRAME_HEIGHT,
        camera_id: camera.camera_id.clone(),
        camera_revision: camera.revision,
        draw_calls,
        instance_count,
        adapter: adapter.clone(),
        sha256: format!("{:x}", Sha256::digest(&png)),
        base64: base64::engine::general_purpose::STANDARD.encode(png),
        stage,
        voxel: None,
    }
}

fn padded_row(width: u32) -> u32 {
    let unpadded = width * 4;
    ((unpadded + wgpu::COPY_BYTES_PER_ROW_ALIGNMENT - 1) / wgpu::COPY_BYTES_PER_ROW_ALIGNMENT) * wgpu::COPY_BYTES_PER_ROW_ALIGNMENT
}

fn copy_to_buffer(encoder: &mut wgpu::CommandEncoder, texture: &wgpu::Texture, buffer: &wgpu::Buffer,
                  padded: u32, width: u32, height: u32) {
    encoder.copy_texture_to_buffer(
        wgpu::ImageCopyTexture { texture, mip_level: 0, origin: wgpu::Origin3d::ZERO, aspect: wgpu::TextureAspect::All },
        wgpu::ImageCopyBuffer {
            buffer,
            layout: wgpu::ImageDataLayout { offset: 0, bytes_per_row: Some(padded), rows_per_image: Some(height) },
        },
        wgpu::Extent3d { width, height, depth_or_array_layers: 1 },
    );
}

/// GPU rows are padded to 256 bytes; video rows are exactly `width * 4`.
fn unpad(mapped: &[u8], padded: u32, width: u32, height: u32) -> Vec<u8> {
    let row = (width * 4) as usize;
    let mut rgba = Vec::with_capacity(row * height as usize);
    for y in 0..height as usize {
        let at = y * padded as usize;
        rgba.extend_from_slice(&mapped[at..at + row]);
    }
    rgba
}

fn view_projection(camera: &FrameCameraState, width: u32, height: u32) -> anyhow::Result<Matrix4<f32>> {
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
    let projection = Perspective3::new(width as f32 / height as f32,
        (fov as f32).to_radians(), 0.1, 200.0).to_homogeneous();
    let depth = Matrix4::new(
        1.0, 0.0, 0.0, 0.0,
        0.0, 1.0, 0.0, 0.0,
        0.0, 0.0, 0.5, 0.5,
        0.0, 0.0, 0.0, 1.0,
    );
    Ok(depth * projection * view)
}

fn voxel_instances(voxel: &VoxelSet) -> Vec<Instance> {
    let linear = |byte: u8| {
        let srgb = f32::from(byte) / 255.0;
        if srgb <= 0.04045 { srgb / 12.92 } else { ((srgb + 0.055) / 1.055).powf(2.4) }
    };
    voxel.cells.iter().map(|&(x, y, z, r, g, b)| {
        let point = Vector3::new(x as f32, y as f32, z as f32) * voxel.size;
        let model = Matrix4::new_translation(&point) * Matrix4::new_scaling(voxel.size);
        instance(model, [linear(r), linear(g), linear(b), 1.0])
    }).collect()
}

/// Frame the set's measured bounds at the camera's home position. Camera moves
/// still apply in meters and the ordinary heading and field of view still apply.
fn voxel_camera(camera: &FrameCameraState, stage: &Stage, voxel: &VoxelSet) -> FrameCameraState {
    let mut minimum = [i32::MAX; 3];
    let mut maximum = [i32::MIN; 3];
    for &(x, y, z, ..) in &voxel.cells {
        for (axis, coordinate) in [x, y, z].into_iter().enumerate() {
            minimum[axis] = minimum[axis].min(coordinate);
            maximum[axis] = maximum[axis].max(coordinate);
        }
    }
    let size = f64::from(voxel.size);
    let center = std::array::from_fn::<_, 3, _>(|i| f64::from(minimum[i] + maximum[i]) * size / 2.0);
    let span = (0..3).map(|i| maximum[i] - minimum[i] + 1).max().unwrap_or(1);
    let distance = (f64::from(span) * size * 1.7).max(0.35);
    let home = stage.homes.get(&camera.camera_id).copied().unwrap_or([0.0, 1.65, 4.0]);
    let mut framed = camera.clone();
    framed.pose.position = camera.pose.position.map(|position| [
        center[0] + position[0] - home[0],
        center[1] + distance * 0.17632698 + position[1] - home[1],
        f64::from(maximum[2]) * size + distance + position[2] - home[2],
    ]);
    framed.pose.rotation = camera.pose.rotation.map(|rotation| [rotation[0] - 10.0, rotation[1], rotation[2]]);
    framed
}

fn instances_for(tick: &RenderTick) -> Vec<Instance> {
    let mut result = Vec::new();
    for object in &tick.scene.objects {
        if object.kind != "static_mesh" && object.kind != "voxel_chunk" { continue; }
        if let Some(model) = matrix_from_flat(&object.model_matrix) {
            result.push(instance(model, [0.56, 0.67, 0.78, 1.0]));
        }
    }
    // An id wrapped in double underscores is a diagnostic stand-in (e-PETE sends "__epete_probe__" every
    // second to prove the renderer still listens); it is not a performer and never belongs in a picture.
    let shown = tick.avatars.iter().filter(|a| !(a.avatar_id.starts_with("__") && a.avatar_id.ends_with("__")));
    for (avatar_index, avatar) in shown.enumerate() {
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
        assert_ne!(view_projection(&camera(0.0), FRAME_WIDTH, FRAME_HEIGHT).unwrap(),
                   view_projection(&camera(2.0), FRAME_WIDTH, FRAME_HEIGHT).unwrap());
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

    #[tokio::test]
    async fn one_video_slot_draws_every_camera_at_its_own_size() {
        let renderer = NativeFrameRenderer::new().await.unwrap();
        let tick = scene(vec![block(0.0, 1.65, 0.0, 0.8)]);
        let scene = Arc::new(VideoScene::Blocks(tick));
        let jobs = vec![
            VideoJob { camera: camera(0.0), width: 320, height: 180 },
            VideoJob { camera: camera(1.2), width: 320, height: 180 },
            VideoJob { camera: camera(0.0), width: 64, height: 48 },
            VideoJob { camera: camera(0.0), width: 63, height: 48 },
        ];
        let pictures = renderer.render_video(jobs, scene).await.unwrap();
        let a = pictures[0].as_ref().unwrap();
        let b = pictures[1].as_ref().unwrap();
        let small = pictures[2].as_ref().unwrap();
        assert_eq!(a.len(), 320 * 180 * 4, "raw RGBA with no row padding");
        assert_eq!(small.len(), 64 * 48 * 4);
        assert_ne!(a, b, "two cameras in one slot must see different pictures");
        assert!(a.chunks_exact(4).any(|pixel| pixel[..3] != a[..3]), "the picture must not be one flat colour");
        assert!(pictures[3].is_err(), "an odd width is refused without spoiling the others");
    }

    fn walker_tick() -> RenderTick {
        let mut pose = Matrix4::<f32>::identity();
        pose[(1, 3)] = 1.3;
        RenderTick { tick: 1, timestamp: 0.0, scene: SceneRenderQueue::default(), avatars: vec![RenderedAvatar {
            avatar_id: "walker".into(), timestamp: 0.0, world_matrices: pose.as_slice().to_vec(),
            blendshapes: Default::default(), joint_count: 1, joint_names: vec!["Pelvis".into()],
        }] }
    }

    #[tokio::test]
    async fn a_destroyed_graphics_device_is_reopened_and_draws_the_same_picture() {
        let renderer = NativeFrameRenderer::new().await.unwrap();
        let tick = walker_tick();
        let before = renderer.render(&camera(0.0), &tick).await.unwrap();
        locked(&renderer.shared.gpu).as_ref().unwrap().device.destroy();
        let after = renderer.render(&camera(0.0), &tick).await.expect("the renderer must recover");
        assert_eq!(before.sha256, after.sha256);
        // Video uses the same device, so it recovers too.
        locked(&renderer.shared.gpu).as_ref().unwrap().device.destroy();
        let jobs = vec![VideoJob { camera: camera(0.0), width: 64, height: 48 }];
        let pictures = renderer.render_video(jobs, Arc::new(VideoScene::Blocks(tick))).await.expect("video must recover");
        assert_eq!(pictures[0].as_ref().unwrap().len(), 64 * 48 * 4);
    }

    #[tokio::test]
    async fn a_request_that_cannot_be_drawn_does_not_reopen_the_device() {
        let renderer = NativeFrameRenderer::new().await.unwrap();
        let first = Arc::as_ptr(locked(&renderer.shared.gpu).as_ref().unwrap());
        let empty = scene(vec![]);
        assert!(renderer.render(&camera(0.0), &empty).await.is_err());
        let mut far = camera(0.0);
        far.pose.fov = Some(500.0);
        assert!(renderer.render(&far, &walker_tick()).await.is_err());
        assert_eq!(Arc::as_ptr(locked(&renderer.shared.gpu).as_ref().unwrap()), first);
    }

    #[tokio::test]
    async fn every_frame_names_the_adapter_that_drew_it() {
        let renderer = NativeFrameRenderer::new().await.unwrap();
        let frame = renderer.render(&camera(0.0), &walker_tick()).await.unwrap();
        assert!(!frame.adapter.name.is_empty() && ["dx12", "vulkan", "gl", "metal"].contains(&frame.adapter.backend));
    }

    #[test]
    fn a_health_check_is_never_drawn_as_a_performer() {
        let mut tick = walker_tick();
        let real = instances_for(&tick).len();
        let mut probe = tick.avatars[0].clone();
        probe.avatar_id = "__epete_probe__".into();
        tick.avatars.push(probe);
        assert_eq!(instances_for(&tick).len(), real);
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
