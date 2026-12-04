struct CameraUniform { view_proj: mat4x4<f32> }
@group(0) @binding(0) var<uniform> camera: CameraUniform;

struct VertexInput {
  @location(0) position: vec3<f32>,
  @location(1) normal: vec3<f32>,
  @location(2) color: vec3<f32>,
  @location(3) model_0: vec4<f32>,
  @location(4) model_1: vec4<f32>,
  @location(5) model_2: vec4<f32>,
  @location(6) model_3: vec4<f32>,
  @location(7) tint: vec4<f32>,
}
struct VertexOutput {
  @builtin(position) position: vec4<f32>,
  @location(0) normal: vec3<f32>,
  @location(1) color: vec3<f32>,
}
@vertex fn vs_main(input: VertexInput) -> VertexOutput {
  let model = mat4x4<f32>(input.model_0, input.model_1, input.model_2, input.model_3);
  var output: VertexOutput;
  output.position = camera.view_proj * model * vec4<f32>(input.position, 1.0);
  output.normal = normalize((model * vec4<f32>(input.normal, 0.0)).xyz);
  output.color = input.color * input.tint.rgb;
  return output;
}
@fragment fn fs_main(input: VertexOutput) -> @location(0) vec4<f32> {
  let light = normalize(vec3<f32>(0.45, 0.8, 0.35));
  let diffuse = max(dot(normalize(input.normal), light), 0.0);
  return vec4<f32>(input.color * (0.22 + diffuse * 0.78), 1.0);
}
