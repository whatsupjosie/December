// One shader for the whole 2.5D stage. Vertices arrive already placed in clip
// space. A zero normal means "paint as is" (the room picture and its cut-outs);
// anything else is lit like the World Walker's three.js avatar: one warm key
// light and a hemisphere fill, Lambert, no tone mapping.
@group(0) @binding(0) var picture: texture_2d<f32>;
@group(0) @binding(1) var picture_sampler: sampler;

struct VertexInput {
  @location(0) position: vec3<f32>,
  @location(1) uv: vec2<f32>,
  @location(2) normal: vec3<f32>,
  @location(3) tint: vec4<f32>,
  @location(4) cutoff: f32,
}
struct VertexOutput {
  @builtin(position) position: vec4<f32>,
  @location(0) uv: vec2<f32>,
  @location(1) normal: vec3<f32>,
  @location(2) tint: vec4<f32>,
  @location(3) cutoff: f32,
}
@vertex fn vs_main(input: VertexInput) -> VertexOutput {
  var output: VertexOutput;
  output.position = vec4<f32>(input.position, 1.0);
  output.uv = input.uv;
  output.normal = input.normal;
  output.tint = input.tint;
  output.cutoff = input.cutoff;
  return output;
}

// Light colours in linear space: key #ffe2b8, sky #fff2e0, ground #5a4a40.
const KEY: vec3<f32> = vec3<f32>(1.0, 0.7605, 0.4793);
const SKY: vec3<f32> = vec3<f32>(1.0, 0.8879, 0.7454);
const GROUND: vec3<f32> = vec3<f32>(0.1022, 0.0685, 0.0513);

@fragment fn fs_main(input: VertexOutput, @builtin(front_facing) front: bool) -> @location(0) vec4<f32> {
  let texel = textureSample(picture, picture_sampler, input.uv) * input.tint;
  if (texel.a < input.cutoff) { discard; }
  if (dot(input.normal, input.normal) < 0.01) { return vec4<f32>(texel.rgb, 1.0); }
  var n = normalize(input.normal);
  if (!front) { n = -n; }
  let key = KEY * (2.2 * max(dot(n, normalize(vec3<f32>(1.5, 3.0, 4.0))), 0.0));
  let fill = mix(GROUND, SKY, 0.5 * n.y + 0.5) * 1.6;
  return vec4<f32>(texel.rgb * (key + fill) / 3.14159265, 1.0);
}
