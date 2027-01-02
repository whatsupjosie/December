//! The 2.5D stage: one painted room picture, performers standing on its floor,
//! and the furniture cut-outs that are nearer than each performer.
//!
//! The host decides everything about the room (feet position, height in picture
//! pixels, which cut-outs are in front), using the World Walker's own size rule.
//! This module only lays that out for drawing. The walker's picture is the
//! reference: same orthographic 8 degree view of the avatar, same height in
//! picture pixels, same cut-outs repainted from the same picture.

use std::collections::{HashMap, HashSet};
use std::path::PathBuf;
use std::sync::Arc;
use std::time::Instant;

use anyhow::{anyhow, bail, Context};
use nalgebra::{Quaternion, UnitQuaternion, Vector3};
use serde::{Deserialize, Serialize};
use sha2::{Digest, Sha256};
use tokio::sync::RwLock;

use crate::camera_control::FrameCameraState;
use crate::glb::{decode_png, Model, Texture};

pub const STAGE_PROTOCOL: &str = "pubcast.renderer.stage.v1";
/// The walker looks slightly down on its floor.
const PITCH_DEG: f32 = 8.0;
const DEFAULT_FOV: f64 = 50.0;
const MAX_PERFORMERS: usize = 16;
const MAX_ZOOM: f32 = 8.0;

// ── What the host sends ─────────────────────────────────────────────────────

#[derive(Debug, Clone, Deserialize)]
pub struct PerformerSpec {
    pub avatar_id: String,
    /// Absolute path of the avatar's .glb on this machine.
    pub model: PathBuf,
    /// Feet position and height, in pixels of the room picture.
    pub x: f32,
    pub y: f32,
    pub height_px: f32,
    /// 0 faces the viewer; positive turns toward picture right.
    #[serde(default)]
    pub facing_deg: f32,
    #[serde(default = "idle")]
    pub clip: String,
    /// Cut-out polygons that are in front of this performer.
    #[serde(default)]
    pub occluders: Vec<Vec<[f32; 2]>>,
}

fn idle() -> String {
    "Idle".to_string()
}

#[derive(Debug, Clone, Copy, PartialEq, Deserialize)]
#[serde(rename_all = "lowercase")]
pub enum Shot {
    /// The whole picture.
    Wide,
    /// Follows the first performer, waist and up with room around her.
    Medium,
    /// Follows the first performer's head and shoulders.
    Close,
}

#[derive(Debug, Clone, Deserialize)]
pub struct StageSpec {
    pub id: String,
    /// Absolute path of the room picture as a PNG on this machine.
    #[serde(default)]
    pub plate: Option<PathBuf>,
    #[serde(default)]
    pub voxel: Option<VoxelSpec>,
    pub performers: Vec<PerformerSpec>,
    /// Base framing per camera id; cameras not named are wide.
    #[serde(default)]
    pub shots: HashMap<String, Shot>,
    /// Each camera's resting position; moves are measured from here.
    #[serde(default)]
    pub homes: HashMap<String, [f64; 3]>,
}

#[derive(Debug, Clone, Deserialize)]
pub struct VoxelSpec {
    geometry: String,
    revision: String,
}

#[derive(Deserialize)]
struct VoxelManifest {
    asset_id: String,
    source_sha256: String,
    subdivision: u32,
    cells: Vec<(i32, i32, i32, u8, u8, u8)>,
}

#[derive(Debug, Clone, Serialize)]
pub struct VoxelReceipt {
    pub asset_id: String,
    pub revision: String,
    pub block_count: usize,
}

pub struct VoxelSet {
    pub receipt: VoxelReceipt,
    pub size: f32,
    pub cells: Vec<(i32, i32, i32, u8, u8, u8)>,
}

impl VoxelSet {
    fn load(spec: VoxelSpec) -> anyhow::Result<Self> {
        if format!("{:x}", Sha256::digest(spec.geometry.as_bytes())) != spec.revision {
            bail!("voxel geometry does not match its selected revision");
        }
        let manifest: VoxelManifest = serde_json::from_str(&spec.geometry).context("voxel asset manifest")?;
        if manifest.asset_id.is_empty() || manifest.asset_id.len() > 384
            || manifest.source_sha256.len() != 64 || !manifest.source_sha256.bytes().all(|c| c.is_ascii_hexdigit())
            || !matches!(manifest.subdivision, 1 | 2 | 4 | 64 | 128)
            || !(1..=12_000).contains(&manifest.cells.len()) {
            bail!("voxel asset manifest has an invalid ID, subdivision or block count");
        }
        let mut positions = HashSet::new();
        for &(x, y, z, ..) in &manifest.cells {
            if [x, y, z].iter().any(|v| !(-16_384..=16_384).contains(v)) || !positions.insert((x, y, z)) {
                bail!("voxel asset has an invalid or repeated block position");
            }
        }
        let receipt = VoxelReceipt { asset_id: manifest.asset_id, revision: spec.revision, block_count: manifest.cells.len() };
        Ok(Self { receipt, size: 0.254 / manifest.subdivision as f32, cells: manifest.cells })
    }
}

#[derive(Debug, Deserialize)]
pub struct StageRequest {
    pub protocol: String,
    #[serde(default)]
    pub token: String,
    pub request_id: String,
    pub action: String,
    #[serde(default)]
    pub stage: Option<StageSpec>,
    #[serde(default)]
    pub voxel_stage: Option<StageSpec>,
    #[serde(default)]
    pub stage_id: Option<String>,
}

impl StageRequest {
    pub fn looks_like(text: &str) -> bool {
        text.contains("\"protocol\"") && text.contains(STAGE_PROTOCOL)
    }
}

// ── What is loaded ──────────────────────────────────────────────────────────

pub struct Performer {
    pub spec: PerformerSpec,
    pub model: Arc<Model>,
    /// The cut-outs as triangles in picture pixels.
    pub cutouts: Vec<[f32; 2]>,
}

pub struct Stage {
    pub id: String,
    pub plate: Option<Arc<Texture>>,
    pub voxel: Option<VoxelSet>,
    /// Far to near.
    pub performers: Vec<Performer>,
    pub shots: HashMap<String, Shot>,
    pub homes: HashMap<String, [f64; 3]>,
    /// Clock for the animation clips.
    pub since: Instant,
}

impl Stage {
    /// Read every file the spec names. Nothing changes on screen unless all of it loads.
    pub fn load(spec: StageSpec, previous: Option<&Stage>) -> anyhow::Result<Stage> {
        if spec.id.is_empty() || spec.id.len() > 120 {
            bail!("the stage needs a short id");
        }
        if spec.performers.len() > MAX_PERFORMERS {
            bail!("a stage holds at most {MAX_PERFORMERS} performers");
        }
        let voxel = spec.voxel.map(VoxelSet::load).transpose()?;
        let plate = match (spec.plate, &voxel) {
            (Some(path), None) => {
                let bytes = std::fs::read(&path)
                    .with_context(|| format!("room picture {} cannot be read", path.display()))?;
                Some(Arc::new(decode_png(&bytes).context("room picture")?))
            }
            (None, Some(_)) if spec.performers.is_empty() => None,
            _ => bail!("select a painted room or a native voxel set"),
        };

        let mut models: HashMap<PathBuf, Arc<Model>> = previous
            .map(|s| s.performers.iter().map(|p| (p.spec.model.clone(), p.model.clone())).collect())
            .unwrap_or_default();
        let mut performers = Vec::new();
        for p in spec.performers {
            let numbers = [p.x, p.y, p.height_px, p.facing_deg];
            if !numbers.iter().all(|v| v.is_finite()) || !(1.0..=20_000.0).contains(&p.height_px) {
                bail!("performer {} has an impossible position or height", p.avatar_id);
            }
            let model = match models.get(&p.model) {
                Some(model) => model.clone(),
                None => {
                    let model = Arc::new(Model::load(&p.model)?);
                    models.insert(p.model.clone(), model.clone());
                    model
                }
            };
            if model.clip(&p.clip).is_none() {
                bail!("avatar {} has no animation named {:?}", p.avatar_id, p.clip);
            }
            let mut cutouts = Vec::new();
            for polygon in &p.occluders {
                if !polygon.iter().flatten().all(|v| v.is_finite()) {
                    bail!("a cut-out has a point that is not a number");
                }
                cutouts.extend(triangulate(polygon)?);
            }
            performers.push(Performer { spec: p, model, cutouts });
        }
        performers.sort_by(|a, b| a.spec.y.total_cmp(&b.spec.y));
        Ok(Stage { id: spec.id, plate, voxel, performers, shots: spec.shots, homes: spec.homes, since: Instant::now() })
    }
}

#[derive(Clone, Default)]
pub struct StageStore {
    inner: Arc<RwLock<Option<Arc<Stage>>>>,
}

impl StageStore {
    pub async fn current(&self) -> Option<Arc<Stage>> {
        self.inner.read().await.clone()
    }

    pub async fn install_voxel(&self, stage: Arc<Stage>) {
        *self.inner.write().await = Some(stage);
    }

    /// `set` replaces the stage, `clear` removes it. A failed `set` keeps the old one.
    pub async fn apply(&self, action: &str, spec: Option<StageSpec>) -> anyhow::Result<()> {
        match action {
            "clear" => {
                *self.inner.write().await = None;
                Ok(())
            }
            "set" => {
                let spec = spec.ok_or_else(|| anyhow!("set needs a stage"))?;
                if spec.voxel.is_some() { bail!("voxel assets require stage verification"); }
                let previous = self.current().await;
                let stage = tokio::task::spawn_blocking(move || Stage::load(spec, previous.as_deref()))
                    .await
                    .context("stage loading task failed")??;
                *self.inner.write().await = Some(Arc::new(stage));
                Ok(())
            }
            _ => bail!("unsupported action"),
        }
    }
}

// ── The camera on a flat picture ────────────────────────────────────────────

/// Which part of the picture fills the frame: `scale` frame pixels per picture
/// pixel, with `center` (picture pixels) in the middle of the frame.
#[derive(Debug, Clone, Copy, PartialEq)]
pub struct Framing {
    pub center: [f32; 2],
    pub scale: f32,
}

impl Framing {
    pub fn to_ndc(&self, point: [f32; 2], frame: [f32; 2]) -> [f32; 2] {
        [
            (point[0] - self.center[0]) * self.scale * 2.0 / frame[0],
            -(point[1] - self.center[1]) * self.scale * 2.0 / frame[1],
        ]
    }
}

/// A flat painting cannot be orbited, so the camera pans, tilts and zooms across
/// it. The ordinary camera controls drive that: yaw and pitch turn, field of view
/// zooms, sideways and up/down moves slide, and forward/back moves dolly.
/// `home` is the camera's resting position; only the change from it counts.
pub fn framing(stage: &Stage, camera: &FrameCameraState, home: [f64; 3], frame: [f32; 2]) -> anyhow::Result<Framing> {
    let p = camera.pose.position.ok_or_else(|| anyhow!("Program camera has no position"))?;
    let r = camera.pose.rotation.ok_or_else(|| anyhow!("Program camera has no rotation"))?;
    let fov = camera.pose.fov.ok_or_else(|| anyhow!("Program camera has no field of view"))?;
    if !(1.0..=179.0).contains(&fov) || !p.iter().chain(r.iter()).all(|v| v.is_finite()) {
        bail!("Program camera pose is not finite and renderable");
    }
    let plate = stage.plate.as_ref().ok_or_else(|| anyhow!("stage has no painted room"))?;
    let (w, h) = (plate.width as f32, plate.height as f32);
    let fit = (frame[0] / w).min(frame[1] / h);

    let shot = stage.shots.get(&camera.camera_id).copied().unwrap_or(Shot::Wide);
    let subject = stage.performers.first();
    let (mut center, mut zoom) = ([w / 2.0, h / 2.0], 1.0f32);
    if let (Some(s), true) = (subject, shot != Shot::Wide) {
        let height = s.spec.height_px;
        // How much of the performer's height the frame shows, and where it looks.
        let (visible, aim) = if shot == Shot::Medium { (0.80, 0.66) } else { (0.36, 0.86) };
        zoom = (frame[1] / (height * visible * fit)).max(1.0);
        center = [s.spec.x, s.spec.y - height * aim];
    }

    let half = |degrees: f64| (degrees.to_radians() / 2.0).tan();
    zoom *= (half(DEFAULT_FOV) / half(fov)) as f32;
    let home_distance = home[2].abs().max(1.0);
    let dolly = (p[2] - home[2]).clamp(-home_distance * 0.75, home_distance * 3.0);
    zoom *= (home_distance / (home_distance + dolly)) as f32;
    zoom = zoom.clamp(1.0, MAX_ZOOM);

    // Picture pixels per radian of turn, from the picture filling the default view.
    let focal = (w / 2.0) / half(DEFAULT_FOV) as f32;
    let yaw = ((r[1] - 180.0 + 540.0).rem_euclid(360.0) - 180.0).clamp(-80.0, 80.0) as f32;
    let pitch = r[0].clamp(-80.0, 80.0) as f32;
    // Turning the yaw up from 180 turns left, as it does for the 3D camera.
    center[0] -= yaw.to_radians().tan() * focal;
    center[1] -= pitch.to_radians().tan() * focal;
    center[0] += ((p[0] - home[0]) as f32) * w * 0.1;
    center[1] -= ((p[1] - home[1]) as f32) * h * 0.1;

    // Never show past the edge of the painting while it can fill the frame.
    let scale = fit * zoom;
    for (axis, size) in [(0, w), (1, h)] {
        let half_view = frame[axis] / scale / 2.0;
        center[axis] = if half_view * 2.0 >= size {
            size / 2.0
        } else {
            center[axis].clamp(half_view, size - half_view)
        };
    }
    Ok(Framing { center, scale })
}

// ── The performer ───────────────────────────────────────────────────────────

/// A posed vertex placed on the picture: picture pixels, depth in avatar heights
/// (larger is nearer), and the world normal for lighting.
pub struct Placed {
    pub picture: [f32; 2],
    pub depth: f32,
    pub normal: [f32; 3],
}

/// Pose, skin and stand one performer. `mocap` holds local joint rotations
/// (x, y, z, w) that arrived live; they replace the clip for those joints only.
pub fn place(performer: &Performer, seconds: f32, mocap: Option<&HashMap<String, [f32; 4]>>) -> Vec<Vec<Placed>> {
    let model = &performer.model;
    let clip = model.clip(&performer.spec.clip).expect("checked when the stage loaded");
    let mut pose = model.sample(clip, seconds);
    let mut driven = false;
    for (name, q) in mocap.into_iter().flatten() {
        let length: f32 = q.iter().map(|v| v * v).sum();
        // The skeleton root's own turn is the stage's facing, not the performer's.
        if name == "Root" || !length.is_finite() || length < 1e-6 {
            continue;
        }
        if let Some(node) = model.node_named(name) {
            pose[node].rotation = UnitQuaternion::from_quaternion(Quaternion::new(q[3], q[0], q[1], q[2]));
            driven = true;
        }
    }
    let skinned = model.skin(&pose);
    // Live joints can bend the legs without moving the hips, so stand the lowest
    // point back on the floor. Authored clips keep their own height.
    let lift = if driven {
        let lowest = skinned.iter().flat_map(|(p, _)| p).map(|p| p.y).fold(f32::MAX, f32::min);
        model.origin.y - lowest
    } else {
        0.0
    };

    let turn = UnitQuaternion::from_axis_angle(&Vector3::y_axis(), performer.spec.facing_deg.to_radians());
    let (sin, cos) = PITCH_DEG.to_radians().sin_cos();
    let (cx, fy, height) = (performer.spec.x, performer.spec.y, performer.spec.height_px);
    skinned
        .into_iter()
        .map(|(positions, normals)| {
            positions
                .into_iter()
                .zip(normals)
                .map(|(p, n)| {
                    let q = turn * ((p + Vector3::new(0.0, lift, 0.0) - model.origin) / model.height);
                    let n = turn * n;
                    Placed {
                        picture: [cx + height * q.x, fy - height * (q.y * cos - q.z * sin)],
                        depth: (q.y - 0.5) * sin + q.z * cos,
                        normal: [n.x, n.y, n.z],
                    }
                })
                .collect()
        })
        .collect()
}

// ── Cut-outs ────────────────────────────────────────────────────────────────

/// Ear clipping for a simple polygon in either winding. Returns triangle corners.
pub fn triangulate(polygon: &[[f32; 2]]) -> anyhow::Result<Vec<[f32; 2]>> {
    let mut points: Vec<[f32; 2]> = Vec::with_capacity(polygon.len());
    for &p in polygon {
        if points.last() != Some(&p) {
            points.push(p);
        }
    }
    if points.len() > 1 && points.first() == points.last() {
        points.pop();
    }
    if points.len() < 3 || points.len() > 2000 {
        bail!("a cut-out needs between 3 and 2000 corners");
    }
    let cross = |a: [f32; 2], b: [f32; 2], c: [f32; 2]| -> f64 {
        (b[0] as f64 - a[0] as f64) * (c[1] as f64 - a[1] as f64)
            - (b[1] as f64 - a[1] as f64) * (c[0] as f64 - a[0] as f64)
    };
    let area: f64 = (0..points.len())
        .map(|i| {
            let (a, b) = (points[i], points[(i + 1) % points.len()]);
            a[0] as f64 * b[1] as f64 - b[0] as f64 * a[1] as f64
        })
        .sum();
    if area < 0.0 {
        points.reverse();
    }
    let mut out = Vec::new();
    while points.len() > 3 {
        let n = points.len();
        let ear = (0..n).find(|&i| {
            let (a, b, c) = (points[(i + n - 1) % n], points[i], points[(i + 1) % n]);
            cross(a, b, c) > 0.0
                && !points.iter().any(|&p| {
                    p != a && p != b && p != c
                        && cross(a, b, p) >= 0.0 && cross(b, c, p) >= 0.0 && cross(c, a, p) >= 0.0
                })
        });
        // No ear: three corners in a line (drop the middle one) or a polygon that crosses itself.
        let i = match ear {
            Some(i) => {
                out.extend([points[(i + n - 1) % n], points[i], points[(i + 1) % n]]);
                i
            }
            None => (0..n)
                .find(|&i| cross(points[(i + n - 1) % n], points[i], points[(i + 1) % n]) == 0.0)
                .ok_or_else(|| anyhow!("a cut-out outline crosses itself"))?,
        };
        points.remove(i);
    }
    out.extend(points);
    Ok(out)
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::camera_control::Pose;

    fn walking_girl() -> PathBuf {
        PathBuf::from(env!("CARGO_MANIFEST_DIR")).join("../static/world/test_avatars/WalkingGirl.glb")
    }

    fn stage(shots: &[(&str, Shot)]) -> Stage {
        let spec = PerformerSpec {
            avatar_id: "a".into(), model: walking_girl(), x: 600.0, y: 600.0, height_px: 400.0,
            facing_deg: 0.0, clip: "Idle".into(), occluders: vec![],
        };
        let model = Arc::new(Model::load(&spec.model).unwrap());
        Stage {
            id: "s".into(),
            plate: Some(Arc::new(Texture { width: 1586, height: 672, rgba: vec![0; 1586 * 672 * 4] })),
            voxel: None,
            performers: vec![Performer { spec, model, cutouts: vec![] }],
            shots: shots.iter().map(|(c, s)| (c.to_string(), *s)).collect(),
            homes: HashMap::new(),
            since: Instant::now(),
        }
    }

    fn camera(yaw: f64, fov: f64) -> FrameCameraState {
        FrameCameraState {
            camera_id: "c".into(), mode: "Program".into(), revision: 1,
            pose: Pose { position: Some([0.0, 1.65, 4.0]), rotation: Some([0.0, yaw, 0.0]), fov: Some(fov), focus: None },
        }
    }

    const FRAME: [f32; 2] = [640.0, 360.0];
    const HOME: [f64; 3] = [0.0, 1.65, 4.0];

    #[test]
    fn wide_shows_the_whole_picture_and_close_never_leaves_it() {
        let wide = framing(&stage(&[]), &camera(180.0, 50.0), HOME, FRAME).unwrap();
        assert_eq!(wide.center, [793.0, 336.0]);
        assert!((wide.scale - 640.0 / 1586.0).abs() < 1e-5);
        let close = stage(&[("c", Shot::Close)]);
        for yaw in [180.0, 100.0, 260.0] {
            let f = framing(&close, &camera(yaw, 50.0), HOME, FRAME).unwrap();
            let half = FRAME[0] / f.scale / 2.0;
            assert!(f.scale > wide.scale);
            assert!(f.center[0] - half >= -0.01 && f.center[0] + half <= 1586.01, "{f:?}");
        }
    }

    #[test]
    fn turning_left_and_zooming_follow_the_camera_controls() {
        let s = stage(&[("c", Shot::Medium)]);
        let ahead = framing(&s, &camera(180.0, 50.0), HOME, FRAME).unwrap();
        let left = framing(&s, &camera(185.0, 50.0), HOME, FRAME).unwrap();
        let tight = framing(&s, &camera(180.0, 25.0), HOME, FRAME).unwrap();
        assert!(left.center[0] < ahead.center[0]);
        assert!(tight.scale > ahead.scale);
        assert!(framing(&s, &camera(f64::NAN, 50.0), HOME, FRAME).is_err());
    }

    #[test]
    fn she_stands_on_the_given_spot_at_the_given_height() {
        let s = stage(&[]);
        let placed = place(&s.performers[0], 0.0, None);
        let ys: Vec<f32> = placed.iter().flatten().map(|v| v.picture[1]).collect();
        let (top, bottom) = ys.iter().fold((f32::MAX, f32::MIN), |(a, b), &y| (a.min(y), b.max(y)));
        assert!((bottom - 600.0).abs() < 16.0, "feet at {bottom}");
        assert!((bottom - top - 400.0).abs() < 32.0, "height {}", bottom - top);
    }

    #[test]
    fn live_joints_move_her_but_never_turn_the_root() {
        let s = stage(&[]);
        let flat = |m: Option<&HashMap<String, [f32; 4]>>| -> Vec<[f32; 2]> {
            place(&s.performers[0], 0.0, m).iter().flatten().map(|v| v.picture).collect()
        };
        let half = std::f32::consts::FRAC_1_SQRT_2;
        let arm = HashMap::from([("UpperArm_L".to_string(), [0.0, 0.0, half, half])]);
        let root = HashMap::from([("Root".to_string(), [0.0, 1.0, 0.0, 0.0])]);
        assert_ne!(flat(None), flat(Some(&arm)));
        assert_eq!(flat(None), flat(Some(&root)));
    }

    #[test]
    fn cut_outs_triangulate_in_either_winding_and_refuse_nonsense() {
        let square = [[0.0, 0.0], [10.0, 0.0], [10.0, 10.0], [0.0, 10.0]];
        let mut reversed = square;
        reversed.reverse();
        assert_eq!(triangulate(&square).unwrap().len(), 6);
        assert_eq!(triangulate(&reversed).unwrap().len(), 6);
        assert!(triangulate(&square[..2]).is_err());
    }

    #[test]
    fn broken_avatar_files_are_refused_without_a_crash() {
        let good = std::fs::read(walking_girl()).unwrap();
        for bytes in [&b""[..], &b"glTF"[..], &good[..64], &good[..good.len() / 2]] {
            assert!(Model::parse(bytes).is_err());
        }
    }
}
