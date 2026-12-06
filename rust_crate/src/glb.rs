//! Just enough glTF 2.0 binary to draw a PubCast avatar: skinned triangle meshes
//! with an embedded PNG base colour, and linear or stepped node animation.
//!
//! Anything outside that is refused with a plain reason. Nothing is guessed: a
//! file this loader accepts is drawn from its own skin and bind matrices.

use std::collections::HashMap;
use std::sync::Arc;

use anyhow::{anyhow, bail, Context};
use nalgebra::{Matrix4, Quaternion, Translation3, UnitQuaternion, Vector3};
use serde_json::Value;

const MAX_BYTES: u64 = 64 * 1024 * 1024;
const MAX_VERTICES: usize = 500_000;

pub struct Node {
    pub name: String,
    pub parent: Option<usize>,
    pub translation: Vector3<f32>,
    pub rotation: UnitQuaternion<f32>,
    pub scale: Vector3<f32>,
}

pub struct Texture {
    pub width: u32,
    pub height: u32,
    pub rgba: Vec<u8>,
}

#[derive(Clone, Copy)]
pub struct SkinVertex {
    pub position: Vector3<f32>,
    pub normal: Vector3<f32>,
    pub uv: [f32; 2],
    pub joints: [u16; 4],
    pub weights: [f32; 4],
}

pub struct Primitive {
    pub vertices: Vec<SkinVertex>,
    pub indices: Vec<u32>,
    /// Index into `Model::textures`; `None` draws the base colour factor alone.
    pub texture: Option<usize>,
    pub color: [f32; 4],
    pub alpha_cutoff: f32,
}

#[derive(Clone, Copy, PartialEq)]
pub enum Path {
    Translation,
    Rotation,
    Scale,
}

pub struct Channel {
    pub node: usize,
    pub path: Path,
    pub times: Vec<f32>,
    pub values: Vec<f32>,
    pub step: bool,
}

pub struct Clip {
    pub name: String,
    pub duration: f32,
    pub channels: Vec<Channel>,
}

pub struct Model {
    pub nodes: Vec<Node>,
    /// Node indices ordered so that a parent always comes before its children.
    order: Vec<usize>,
    pub joints: Vec<usize>,
    inverse_bind: Vec<Matrix4<f32>>,
    pub primitives: Vec<Primitive>,
    pub textures: Vec<Arc<Texture>>,
    pub clips: Vec<Clip>,
    /// Rest-pose height in file units, and the point under the middle of the feet.
    pub height: f32,
    pub origin: Vector3<f32>,
}

/// One node's local pose: translation, rotation, scale.
#[derive(Clone, Copy)]
pub struct Local {
    pub translation: Vector3<f32>,
    pub rotation: UnitQuaternion<f32>,
    pub scale: Vector3<f32>,
}

impl Model {
    pub fn load(path: &std::path::Path) -> anyhow::Result<Self> {
        let size = std::fs::metadata(path)
            .with_context(|| format!("avatar file {} cannot be read", path.display()))?
            .len();
        if size > MAX_BYTES {
            bail!("avatar file is larger than 64 MB");
        }
        let data = std::fs::read(path)?;
        Self::parse(&data).with_context(|| format!("avatar file {}", path.display()))
    }

    pub fn parse(data: &[u8]) -> anyhow::Result<Self> {
        let (json, bin) = chunks(data)?;
        let file = File { json: &json, bin };
        let nodes = file.nodes()?;
        let order = parents_first(&nodes)?;
        let textures_json = json["textures"].as_array().cloned().unwrap_or_default();

        let mut primitives = Vec::new();
        let mut textures = Vec::new();
        let mut texture_of_image: HashMap<usize, usize> = HashMap::new();
        let mut skin_index = None;
        let mut vertex_total = 0usize;
        for node in json["nodes"].as_array().into_iter().flatten() {
            let Some(mesh) = node["mesh"].as_u64() else { continue };
            let skin = node["skin"].as_u64().ok_or_else(|| anyhow!("the mesh is not skinned to a skeleton"))? as usize;
            if *skin_index.get_or_insert(skin) != skin {
                bail!("the file uses more than one skin");
            }
            for prim in json["meshes"][mesh as usize]["primitives"].as_array().into_iter().flatten() {
                if prim["mode"].as_u64().unwrap_or(4) != 4 {
                    bail!("only triangle meshes are drawn");
                }
                let attributes = &prim["attributes"];
                let positions = file.floats(&attributes["POSITION"], 3).context("POSITION")?;
                let count = positions.len() / 3;
                vertex_total += count;
                if vertex_total > MAX_VERTICES {
                    bail!("the avatar has more than {MAX_VERTICES} vertices");
                }
                let normals = file.floats(&attributes["NORMAL"], 3).context("NORMAL")?;
                let joints = file.floats(&attributes["JOINTS_0"], 4).context("JOINTS_0")?;
                let weights = file.floats(&attributes["WEIGHTS_0"], 4).context("WEIGHTS_0")?;
                let uvs = match attributes.get("TEXCOORD_0") {
                    Some(accessor) => file.floats(accessor, 2).context("TEXCOORD_0")?,
                    None => vec![0.0; count * 2],
                };
                if normals.len() != count * 3 || joints.len() != count * 4
                    || weights.len() != count * 4 || uvs.len() != count * 2
                {
                    bail!("vertex attributes have different lengths");
                }
                let vertices = (0..count)
                    .map(|i| SkinVertex {
                        position: Vector3::new(positions[i * 3], positions[i * 3 + 1], positions[i * 3 + 2]),
                        normal: Vector3::new(normals[i * 3], normals[i * 3 + 1], normals[i * 3 + 2]),
                        uv: [uvs[i * 2], uvs[i * 2 + 1]],
                        joints: std::array::from_fn(|k| joints[i * 4 + k] as u16),
                        weights: std::array::from_fn(|k| weights[i * 4 + k]),
                    })
                    .collect::<Vec<_>>();
                let indices = match prim.get("indices") {
                    Some(accessor) => file.floats(accessor, 1).context("indices")?.into_iter().map(|v| v as u32).collect(),
                    None => (0..count as u32).collect::<Vec<_>>(),
                };
                if indices.iter().any(|&i| i as usize >= count) {
                    bail!("a triangle points past the last vertex");
                }

                let material = prim["material"].as_u64().map(|m| &json["materials"][m as usize]);
                let pbr = material.map(|m| &m["pbrMetallicRoughness"]);
                let color = std::array::from_fn(|k| {
                    pbr.and_then(|p| p["baseColorFactor"][k].as_f64()).unwrap_or(1.0) as f32
                });
                let alpha_cutoff = match material.and_then(|m| m["alphaMode"].as_str()) {
                    Some("MASK") => material.and_then(|m| m["alphaCutoff"].as_f64()).unwrap_or(0.5) as f32,
                    _ => 0.0,
                };
                let texture = match pbr.and_then(|p| p["baseColorTexture"]["index"].as_u64()) {
                    None => None,
                    Some(t) => {
                        let image = textures_json
                            .get(t as usize)
                            .and_then(|t| t["source"].as_u64())
                            .ok_or_else(|| anyhow!("a material names a texture that is missing"))? as usize;
                        Some(match texture_of_image.get(&image) {
                            Some(&at) => at,
                            None => {
                                textures.push(Arc::new(file.png_image(image)?));
                                texture_of_image.insert(image, textures.len() - 1);
                                textures.len() - 1
                            }
                        })
                    }
                };
                primitives.push(Primitive { vertices, indices, texture, color, alpha_cutoff });
            }
        }
        let skin = &json["skins"][skin_index.ok_or_else(|| anyhow!("the file has no skinned mesh"))?];
        let joints = skin["joints"]
            .as_array()
            .ok_or_else(|| anyhow!("the skin lists no joints"))?
            .iter()
            .map(|j| j.as_u64().map(|v| v as usize).filter(|&v| v < nodes.len()))
            .collect::<Option<Vec<_>>>()
            .ok_or_else(|| anyhow!("the skin names a joint that does not exist"))?;
        let inverse_bind = match skin.get("inverseBindMatrices") {
            Some(accessor) => file.floats(accessor, 16)?.chunks_exact(16).map(Matrix4::from_column_slice).collect(),
            None => vec![Matrix4::identity(); joints.len()],
        };
        if inverse_bind.len() != joints.len() {
            bail!("the skin has a different number of joints and bind matrices");
        }
        if primitives.iter().flat_map(|p| &p.vertices).any(|v| v.joints.iter().any(|&j| j as usize >= joints.len())) {
            bail!("a vertex is bound to a joint the skin does not have");
        }

        let clips = file.clips(nodes.len())?;
        let mut model = Model {
            nodes, order, joints, inverse_bind, primitives, textures, clips,
            height: 1.0, origin: Vector3::zeros(),
        };
        let (mut low, mut high) = (Vector3::repeat(f32::MAX), Vector3::repeat(f32::MIN));
        for (positions, _) in model.skin(&model.rest_pose()) {
            for p in positions {
                low = low.inf(&p);
                high = high.sup(&p);
            }
        }
        model.height = high.y - low.y;
        if !(model.height.is_finite() && model.height > 1e-6) {
            bail!("the model has no height");
        }
        model.origin = Vector3::new((low.x + high.x) / 2.0, low.y, (low.z + high.z) / 2.0);
        Ok(model)
    }

    pub fn rest_pose(&self) -> Vec<Local> {
        self.nodes
            .iter()
            .map(|n| Local { translation: n.translation, rotation: n.rotation, scale: n.scale })
            .collect()
    }

    pub fn clip(&self, name: &str) -> Option<&Clip> {
        self.clips.iter().find(|c| c.name == name)
    }

    pub fn node_named(&self, name: &str) -> Option<usize> {
        self.nodes.iter().position(|n| n.name == name)
    }

    /// The rest pose with `clip` applied at `seconds`, repeating.
    pub fn sample(&self, clip: &Clip, seconds: f32) -> Vec<Local> {
        let mut pose = self.rest_pose();
        let t = if clip.duration > 0.0 { seconds.rem_euclid(clip.duration) } else { 0.0 };
        for channel in &clip.channels {
            let width = if channel.path == Path::Rotation { 4 } else { 3 };
            let after = channel.times.partition_point(|&k| k <= t);
            let (a, b) = (after.saturating_sub(1), after.min(channel.times.len() - 1));
            let span = channel.times[b] - channel.times[a];
            let mix = if channel.step || span <= 0.0 { 0.0 } else { ((t - channel.times[a]) / span).clamp(0.0, 1.0) };
            let key = |i: usize| &channel.values[i * width..(i + 1) * width];
            let local = &mut pose[channel.node];
            match channel.path {
                Path::Rotation => {
                    let (qa, mut qb) = (quat(key(a)), quat(key(b)));
                    if qa.coords.dot(&qb.coords) < 0.0 {
                        qb = UnitQuaternion::new_unchecked(-qb.into_inner());
                    }
                    local.rotation = qa.nlerp(&qb, mix);
                }
                Path::Translation => local.translation = vec3(key(a)).lerp(&vec3(key(b)), mix),
                Path::Scale => local.scale = vec3(key(a)).lerp(&vec3(key(b)), mix),
            }
        }
        pose
    }

    /// Linear blend skinning: world-space (positions, normals) per primitive.
    pub fn skin(&self, pose: &[Local]) -> Vec<(Vec<Vector3<f32>>, Vec<Vector3<f32>>)> {
        let mut world = vec![Matrix4::<f32>::identity(); self.nodes.len()];
        for &i in &self.order {
            let local = &pose[i];
            let matrix = Translation3::from(local.translation).to_homogeneous()
                * local.rotation.to_homogeneous()
                * Matrix4::new_nonuniform_scaling(&local.scale);
            world[i] = match self.nodes[i].parent {
                Some(parent) => world[parent] * matrix,
                None => matrix,
            };
        }
        let bones: Vec<Matrix4<f32>> = self
            .joints
            .iter()
            .zip(&self.inverse_bind)
            .map(|(&node, inverse)| world[node] * inverse)
            .collect();
        self.primitives
            .iter()
            .map(|primitive| {
                let mut positions = Vec::with_capacity(primitive.vertices.len());
                let mut normals = Vec::with_capacity(primitive.vertices.len());
                for v in &primitive.vertices {
                    let mut blend = Matrix4::<f32>::zeros();
                    let total: f32 = v.weights.iter().sum();
                    if total > 1e-6 {
                        for k in 0..4 {
                            if v.weights[k] > 0.0 {
                                blend += bones[v.joints[k] as usize] * (v.weights[k] / total);
                            }
                        }
                    } else {
                        blend = Matrix4::identity();
                    }
                    let rotation = blend.fixed_view::<3, 3>(0, 0);
                    positions.push(rotation * v.position + Vector3::new(blend[(0, 3)], blend[(1, 3)], blend[(2, 3)]));
                    let normal = rotation * v.normal;
                    normals.push(normal.try_normalize(1e-9).unwrap_or_else(Vector3::z));
                }
                (positions, normals)
            })
            .collect()
    }
}

fn quat(v: &[f32]) -> UnitQuaternion<f32> {
    UnitQuaternion::from_quaternion(Quaternion::new(v[3], v[0], v[1], v[2]))
}

fn vec3(v: &[f32]) -> Vector3<f32> {
    Vector3::new(v[0], v[1], v[2])
}

fn chunks(data: &[u8]) -> anyhow::Result<(Value, &[u8])> {
    let word = |at: usize| -> anyhow::Result<u32> {
        let bytes = data.get(at..at + 4).ok_or_else(|| anyhow!("the file is cut short"))?;
        Ok(u32::from_le_bytes(bytes.try_into().expect("four bytes")))
    };
    if data.get(0..4) != Some(b"glTF") || word(4)? != 2 {
        bail!("not a glTF 2.0 binary (.glb) file");
    }
    let json_len = word(12)? as usize;
    let json_bytes = data.get(20..20usize.saturating_add(json_len)).ok_or_else(|| anyhow!("the file is cut short"))?;
    let json: Value = serde_json::from_slice(json_bytes).context("the glTF description is not valid JSON")?;
    let at = 20 + json_len;
    let bin_len = word(at)? as usize;
    let bin = data.get(at + 8..(at + 8).saturating_add(bin_len)).ok_or_else(|| anyhow!("the file is cut short"))?;
    Ok((json, bin))
}

fn parents_first(nodes: &[Node]) -> anyhow::Result<Vec<usize>> {
    let mut depth = Vec::with_capacity(nodes.len());
    for start in 0..nodes.len() {
        let (mut at, mut d) = (start, 0usize);
        while let Some(parent) = nodes[at].parent {
            at = parent;
            d += 1;
            if d > nodes.len() {
                bail!("the node tree loops back on itself");
            }
        }
        depth.push(d);
    }
    let mut order: Vec<usize> = (0..nodes.len()).collect();
    order.sort_by_key(|&i| depth[i]);
    Ok(order)
}

struct File<'a> {
    json: &'a Value,
    bin: &'a [u8],
}

impl File<'_> {
    fn view(&self, index: &Value) -> anyhow::Result<(&[u8], Option<usize>)> {
        let index = index.as_u64().ok_or_else(|| anyhow!("missing buffer view"))? as usize;
        let view = &self.json["bufferViews"][index];
        if view["buffer"].as_u64().unwrap_or(0) != 0 || self.json["buffers"][0].get("uri").is_some() {
            bail!("the file keeps data outside itself");
        }
        let start = view["byteOffset"].as_u64().unwrap_or(0) as usize;
        let length = view["byteLength"].as_u64().ok_or_else(|| anyhow!("a buffer view has no length"))? as usize;
        let bytes = self.bin.get(start..start.saturating_add(length)).ok_or_else(|| anyhow!("a buffer view runs past the data"))?;
        Ok((bytes, view["byteStride"].as_u64().map(|v| v as usize)))
    }

    /// An accessor as floats, `width` numbers per element, normalised integers scaled.
    fn floats(&self, accessor: &Value, width: usize) -> anyhow::Result<Vec<f32>> {
        let index = accessor.as_u64().ok_or_else(|| anyhow!("missing accessor"))? as usize;
        let accessor = &self.json["accessors"][index];
        if accessor.get("sparse").is_some() {
            bail!("sparse data is not supported");
        }
        let kind = match accessor["type"].as_str() {
            Some("SCALAR") => 1,
            Some("VEC2") => 2,
            Some("VEC3") => 3,
            Some("VEC4") => 4,
            Some("MAT4") => 16,
            _ => 0,
        };
        if kind != width {
            bail!("an accessor has the wrong shape");
        }
        let component = accessor["componentType"].as_u64().unwrap_or(0);
        let size = match component {
            5120 | 5121 => 1,
            5122 | 5123 => 2,
            5125 | 5126 => 4,
            _ => bail!("unknown number type"),
        };
        let normalized = accessor["normalized"].as_bool().unwrap_or(false);
        let count = accessor["count"].as_u64().ok_or_else(|| anyhow!("an accessor has no count"))? as usize;
        let (bytes, stride) = self.view(&accessor["bufferView"])?;
        let stride = stride.unwrap_or(size * width);
        let offset = accessor["byteOffset"].as_u64().unwrap_or(0) as usize;
        if count > 4_000_000 || (count > 0 && offset + (count - 1) * stride + size * width > bytes.len()) {
            bail!("an accessor runs past its data");
        }
        let mut out = Vec::with_capacity(count * width);
        for element in 0..count {
            for k in 0..width {
                let at = offset + element * stride + k * size;
                let b = &bytes[at..at + size];
                let value = match component {
                    5120 => b[0] as i8 as f32 / if normalized { 127.0 } else { 1.0 },
                    5121 => b[0] as f32 / if normalized { 255.0 } else { 1.0 },
                    5122 => i16::from_le_bytes([b[0], b[1]]) as f32 / if normalized { 32767.0 } else { 1.0 },
                    5123 => u16::from_le_bytes([b[0], b[1]]) as f32 / if normalized { 65535.0 } else { 1.0 },
                    5125 => u32::from_le_bytes([b[0], b[1], b[2], b[3]]) as f32,
                    _ => f32::from_le_bytes([b[0], b[1], b[2], b[3]]),
                };
                if !value.is_finite() {
                    bail!("the file contains a number that is not finite");
                }
                out.push(value);
            }
        }
        Ok(out)
    }

    fn nodes(&self) -> anyhow::Result<Vec<Node>> {
        let list = self.json["nodes"].as_array().ok_or_else(|| anyhow!("the file has no nodes"))?;
        let mut nodes: Vec<Node> = list
            .iter()
            .map(|n| {
                if n.get("matrix").is_some() {
                    bail!("nodes placed by a raw matrix are not supported");
                }
                let read = |key: &str, i: usize, default: f64| n[key][i].as_f64().unwrap_or(default) as f32;
                Ok(Node {
                    name: n["name"].as_str().unwrap_or_default().to_string(),
                    parent: None,
                    translation: Vector3::new(read("translation", 0, 0.0), read("translation", 1, 0.0), read("translation", 2, 0.0)),
                    rotation: UnitQuaternion::from_quaternion(Quaternion::new(
                        read("rotation", 3, 1.0), read("rotation", 0, 0.0), read("rotation", 1, 0.0), read("rotation", 2, 0.0))),
                    scale: Vector3::new(read("scale", 0, 1.0), read("scale", 1, 1.0), read("scale", 2, 1.0)),
                })
            })
            .collect::<anyhow::Result<_>>()?;
        for (parent, n) in list.iter().enumerate() {
            for child in n["children"].as_array().into_iter().flatten() {
                let child = child.as_u64().ok_or_else(|| anyhow!("bad child index"))? as usize;
                nodes.get_mut(child).ok_or_else(|| anyhow!("a child node does not exist"))?.parent = Some(parent);
            }
        }
        Ok(nodes)
    }

    fn png_image(&self, index: usize) -> anyhow::Result<Texture> {
        let image = &self.json["images"][index];
        if image["mimeType"].as_str() != Some("image/png") {
            bail!("only PNG textures inside the file are supported");
        }
        let (bytes, _) = self.view(&image["bufferView"])?;
        decode_png(bytes)
    }

    fn clips(&self, node_count: usize) -> anyhow::Result<Vec<Clip>> {
        let mut clips = Vec::new();
        for animation in self.json["animations"].as_array().into_iter().flatten() {
            let mut channels = Vec::new();
            let mut duration = 0.0f32;
            for channel in animation["channels"].as_array().into_iter().flatten() {
                let path = match channel["target"]["path"].as_str() {
                    Some("translation") => Path::Translation,
                    Some("rotation") => Path::Rotation,
                    Some("scale") => Path::Scale,
                    _ => continue, // morph weights: no face shapes are drawn yet
                };
                let Some(node) = channel["target"]["node"].as_u64().map(|v| v as usize) else { continue };
                if node >= node_count {
                    bail!("an animation moves a node that does not exist");
                }
                let sampler = &animation["samplers"][channel["sampler"].as_u64().unwrap_or(0) as usize];
                let step = match sampler["interpolation"].as_str().unwrap_or("LINEAR") {
                    "LINEAR" => false,
                    "STEP" => true,
                    other => bail!("{other} animation is not supported"),
                };
                let times = self.floats(&sampler["input"], 1)?;
                let width = if path == Path::Rotation { 4 } else { 3 };
                let values = self.floats(&sampler["output"], width)?;
                if times.is_empty() || values.len() != times.len() * width {
                    bail!("an animation has mismatched keys");
                }
                duration = duration.max(*times.last().expect("not empty"));
                channels.push(Channel { node, path, times, values, step });
            }
            clips.push(Clip { name: animation["name"].as_str().unwrap_or_default().to_string(), duration, channels });
        }
        Ok(clips)
    }
}

/// Any 8-bit PNG as straight RGBA.
pub fn decode_png(bytes: &[u8]) -> anyhow::Result<Texture> {
    let mut decoder = png::Decoder::new(bytes);
    decoder.set_transformations(png::Transformations::EXPAND | png::Transformations::STRIP_16);
    let mut reader = decoder.read_info().context("not a readable PNG")?;
    let (width, height) = (reader.info().width, reader.info().height);
    if width == 0 || height == 0 || width > 8192 || height > 8192 {
        bail!("picture size {width}x{height} is not supported");
    }
    let mut pixels = vec![0u8; reader.output_buffer_size()];
    let info = reader.next_frame(&mut pixels).context("the PNG is damaged")?;
    pixels.truncate(info.buffer_size());
    let rgba = match info.color_type {
        png::ColorType::Rgba => pixels,
        png::ColorType::Rgb => pixels.chunks_exact(3).flat_map(|p| [p[0], p[1], p[2], 255]).collect(),
        png::ColorType::Grayscale => pixels.iter().flat_map(|&g| [g, g, g, 255]).collect(),
        png::ColorType::GrayscaleAlpha => pixels.chunks_exact(2).flat_map(|p| [p[0], p[0], p[0], p[1]]).collect(),
        png::ColorType::Indexed => bail!("the PNG palette could not be expanded"),
    };
    if rgba.len() != width as usize * height as usize * 4 {
        bail!("the PNG did not decode to the size it declares");
    }
    Ok(Texture { width, height, rgba })
}
