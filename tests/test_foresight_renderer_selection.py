"""Bootstrap policy and constructor-failure checks, using controlled GL drivers.

These are supporting unit tests, not a claim of GPU rendering. The unchanged
chat archive browser test covers the real host, real selected renderer, iframe
click and downloaded bytes. Existing counter tests cover tray physics.
"""

import json
from pathlib import Path
import shutil
import subprocess

import pytest


ROOT = Path(__file__).resolve().parents[1]
pytestmark = pytest.mark.skipif(shutil.which("node") is None, reason="node unavailable")

RUNNER = r"""
const fs=require('node:fs'),vm=require('node:vm');
const html=fs.readFileSync(process.argv[1],'utf8'),input=JSON.parse(process.argv[2]);
const source=html.slice(html.indexOf('function createRenderer('),html.indexOf('const G = createRenderer'));
const state={full:0,simple:0,probes:0,released:0,badges:[],replacement:false};
class Canvas {
  constructor(id){this.id=id;}
  cloneNode(){return new Canvas(this.id+'-fresh');}
  replaceWith(next){state.replacement=next.id;}
  getContext(mode,options){
    state.probes++;state.probeOptions=options;
    if(input.unavailable)return null;
    return {
      RENDERER:2,
      getParameter(){return input.driver||'ANGLE (NVIDIA, hardware driver)';},
      getExtension(name){
        if(name==='WEBGL_debug_renderer_info')return input.privateDriver?null:{UNMASKED_RENDERER_WEBGL:1};
        if(name==='WEBGL_lose_context')return {loseContext(){state.released++;}};
        return null;
      }
    };
  }
}
const context={
  document:{createElement:tag=>tag==='canvas'?new Canvas('probe'):{setAttribute(){},style:{}},
            body:{appendChild:badge=>state.badges.push({text:badge.textContent,reason:badge.title})}},
  ForesightGL:class {
    constructor(canvas){state.full++;if(input.fullFails)throw Error('GL construction failed after context allocation');this.canvas=canvas;this.kind='full';}
  },
  ForesightCanvas2D:class {
    constructor(canvas){state.simple++;if(input.simpleFails)throw Error('Canvas 2D unavailable');this.canvas=canvas;this.kind='simple';}
  }
};
vm.createContext(context);vm.runInContext(source,context);
const notice={style:{},appendChild(link){this.link=link;}};
try{
  const result=context.createRenderer(new Canvas('visible'),notice,input.preference);
  state.kind=result.kind;state.canvas=result.canvas.id;
}catch(error){state.error=error.message;state.recovery=notice.link&&notice.link.href;}
console.log(JSON.stringify(state));
"""


def select_renderer(**options):
    result = subprocess.run(
        ["node", "-e", RUNNER, str(ROOT / "static/foresight_counter.html"), json.dumps(options)],
        check=True, capture_output=True, text=True, timeout=10,
    )
    return json.loads(result.stdout)


@pytest.mark.parametrize("driver", [
    "ANGLE (Google, Vulkan 1.3.0 (SwiftShader Device (Subzero)), SwiftShader driver)",
    "llvmpipe (LLVM 18.1.0, 256 bits)",
    "softpipe",
    "Software Rasterizer",
    "ANGLE (Microsoft, Microsoft Basic Render Driver, D3D11)",
])
def test_known_cpu_driver_uses_existing_compatibility_renderer(driver):
    result = select_renderer(driver=driver)
    assert result["kind"] == "simple" and result["full"] == 0
    assert result["canvas"] == "visible" and not result["replacement"]
    assert result["released"] == 1
    assert driver in result["badges"][0]["reason"]


@pytest.mark.parametrize("options", [{}, {"privateDriver": True, "driver": "WebKit WebGL"}])
def test_hardware_and_private_driver_keep_full_renderer(options):
    result = select_renderer(**options)
    assert result["kind"] == "full" and result["simple"] == 0
    assert result["canvas"] == "visible" and result["badges"] == []
    assert result["released"] == 1


def test_major_performance_caveat_falls_back_without_binding_visible_canvas():
    result = select_renderer(unavailable=True)
    assert result["kind"] == "simple" and result["full"] == 0
    assert result["canvas"] == "visible" and not result["replacement"]
    assert result["probeOptions"]["failIfMajorPerformanceCaveat"] is True


@pytest.mark.parametrize("preference,expected", [("webgl", "full"), ("canvas2d", "simple")])
def test_explicit_local_renderer_choice_is_respected(preference, expected):
    result = select_renderer(preference=preference, driver="SwiftShader")
    assert result["kind"] == expected and result["probes"] == 0


def test_partial_gl_failure_uses_a_fresh_canvas_for_compatibility():
    result = select_renderer(preference="webgl", fullFails=True)
    assert result["kind"] == "simple" and result["full"] == 1
    assert result["canvas"] == result["replacement"] == "visible-fresh"
    assert "GL construction failed" in result["badges"][0]["reason"]


def test_failure_of_both_renderers_keeps_the_existing_writer_recovery_route():
    result = select_renderer(unavailable=True, simpleFails=True)
    assert result["error"] == "Canvas 2D unavailable"
    assert result["recovery"] == "/writers-room" and result["badges"] == []
