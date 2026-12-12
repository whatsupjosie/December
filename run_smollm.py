"""Launch a local CPU model and the existing authenticated Reach host.

The model is chosen by alias from the model registry (modules/model_registry.py
plus data/model_registry.json). With no --model, the default is the model chosen in
modules/default_model.py (Gemma 4 E2B at Q4); SmolLM2 stays available with --model smollm2.
Any other model needs a registry entry with its .gguf file name, SHA-256, context size
and tier, and the file placed in models/.
"""
from pathlib import Path
import argparse
import hashlib
import json
import os
import platform
import secrets
import signal
import socket
import subprocess
import sys
import time
import urllib.request
import urllib.error

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
from modules.default_model import default_alias  # noqa: E402
from modules.model_registry import ModelRegistryError, get_model  # noqa: E402


def resolve_model(alias):
    """Return (spec, path) for a launcher model, refusing anything unverifiable."""
    try:
        spec = get_model(alias)
    except ModelRegistryError as error:
        raise RuntimeError(str(error)) from None
    if spec.runtime != "launcher":
        raise RuntimeError(f"{spec.alias} runs through {spec.runtime}, not this launcher")
    if not spec.sha256:
        raise RuntimeError(f"{spec.alias} has no SHA-256 in the model registry; add it before running "
                           "(PowerShell: Get-FileHash -Algorithm SHA256 <file>)")
    path = ROOT / "models" / spec.file
    if not path.is_file():
        raise RuntimeError(
            f"Missing model file: {path}. Download and check it with tools\\install_local_model.ps1 "
            f"(-Alias {spec.alias}); nothing is downloaded unless you run that. "
            f"To start a different registered model instead, pass --model <alias>.")
    return spec, path


def verify_model(path, expected_sha):
    digest = hashlib.sha256()
    with path.open("rb") as source:
        for block in iter(lambda: source.read(8 * 1024 * 1024), b""):
            digest.update(block)
    if digest.hexdigest() != expected_sha:
        raise RuntimeError("Model checksum failed. The file is incomplete or is not the registered model.")


def stop(process):
    if process is None or process.poll() is not None:
        return
    try:
        process.send_signal(signal.CTRL_BREAK_EVENT if os.name == "nt" else signal.SIGINT)
        process.wait(timeout=15)
    except (OSError, subprocess.TimeoutExpired):
        if process.poll() is None:
            process.terminate()
            try:
                process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait(timeout=5)


def interrupt(signum, frame):
    raise KeyboardInterrupt


def default_data_dir():
    legacy = ROOT / "data"
    # The first integration used data/. Never silently hide an existing account.
    return legacy if (legacy / "secure" / "jwt_secret.txt").is_file() else ROOT / "reach_userdata"


def _alex_adapter(choice: str, model_path: Path, alias: str):
    """The LoRA trained by tools/alex_training, or None. Says which one is used, with its SHA-256."""
    if str(choice).lower() == "off":
        return None
    path = model_path.with_name(f"alex-lora-{alias}.gguf") if str(choice).lower() == "auto" else Path(choice).expanduser()
    if not path.is_file():
        if str(choice).lower() != "auto":
            raise RuntimeError(f"Alex adapter not found: {path}")
        return None
    import hashlib
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    print(f"Using Alex's trained adapter {path.name} (sha256 {digest[:16]}...). Start with --lora off to compare.", flush=True)
    return path


def model_alias(args):
    """The model this start runs. PubCast: --model, else default_alias(). 2i on its own: --2i-model, else --model,
    else default_alias("2i") (owner's choice, 2026-12-11: "Lets test both 4b in 2i and 2b in pub"). A missing 2i
    model stops the start and names both ways on; it is never swapped for PubCast's model without saying so."""
    pubcast = args.model or default_alias()
    if not args.twoi:
        return pubcast
    chosen = args.twoi_model or args.model or default_alias("2i")
    try:
        path = ROOT / "models" / get_model(chosen).file
    except ModelRegistryError:
        return chosen  # resolve_model reports the unknown alias
    if not path.is_file() and chosen != pubcast:
        raise RuntimeError(
            f"2i on its own runs {chosen}, and its file is missing: {path}. Download and check it with "
            f"tools\\install_local_model.ps1 (-Alias {chosen}), or start 2i with PubCast's model "
            f"instead by adding --2i-model {pubcast}.")
    return chosen


def host_command(args, data):
    """The app started next to the model: PubCast (run_reach.py), or with --2i, 2i on its own (2i/open_2i.py), or
    with --pubpartner, PubPartner on its own (run_pubpartner.py). All read the model from the same
    PUBCAST_LOCAL_MODEL_* settings this launcher sets."""
    if getattr(args, "pubpartner", False):
        command = [sys.executable, str(ROOT / "run_pubpartner.py"), "--port", str(args.port), "--data-dir", str(data)]
    elif args.twoi:
        command = [sys.executable, str(ROOT / "2i" / "open_2i.py"), "--port", str(args.port), "--data-dir", str(data)]
    else:
        command = [sys.executable, str(ROOT / "run_reach.py"), "--port", str(args.port),
                   "--data-dir", str(data), "--no-legacy-2i"]
    if args.no_browser:
        command.append("--no-browser")
    return command


def choose_app(args):
    """Which app starts beside the model, and its port, from the flags and from what this copy holds."""
    # A copy without PubCast or 2i (the pubpartner program on its own) starts PubPartner, with PubCast's model.
    args.pubpartner = args.pubpartner or (not args.twoi and not (ROOT / "run_reach.py").is_file()
                                          and not (ROOT / "2i" / "open_2i.py").is_file()
                                          and (ROOT / "run_pubpartner.py").is_file())
    # A copy without PubCast (the 2i program on its own) starts 2i: the same startup switch as 2i/open_2i.py.
    args.twoi = args.twoi or (not args.pubpartner and not (ROOT / "run_reach.py").is_file())
    if args.port is None:
        args.port = 28744 if args.pubpartner else (28742 if args.twoi else 8000)
    return args


def main():
    if sys.version_info < (3, 11):
        raise RuntimeError("Python 3.11 or newer is required")
    signal.signal(signal.SIGTERM, interrupt)
    if hasattr(signal, "SIGBREAK"):
        signal.signal(signal.SIGBREAK, interrupt)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=None,
                        help="port for the app (default 8000 for PubCast, 28742 for 2i on its own, "
                             "28744 for PubPartner on its own)")
    parser.add_argument("--2i", dest="twoi", action="store_true",
                        help="start 2i on its own with this model as its writing partner, instead of PubCast")
    parser.add_argument("--pubpartner", action="store_true",
                        help="start PubPartner on its own with this model, instead of PubCast")
    parser.add_argument("--model-port", type=int, default=8081)
    parser.add_argument("--threads", type=int, default=min(4, os.cpu_count() or 1))
    parser.add_argument("--data-dir", default=str(default_data_dir()))
    parser.add_argument("--no-browser", action="store_true")
    parser.add_argument("--lora", default="auto",
                        help="Alex's trained adapter (tools/alex_training). 'auto' uses alex-lora-<model>.gguf next to "
                             "the model file when it is there; 'off' never does; or give a path.")
    parser.add_argument("--model", default=None,
                        help="model alias from the model registry (default: default_alias(), the one chosen in "
                             "modules/default_model.py)")
    parser.add_argument("--2i-model", dest="twoi_model", default=None,
                        help="the model for 2i started on its own; without it, 2i uses --model when given, else "
                             "2i's choice in modules/default_model.py")
    args = parser.parse_args()
    if args.twoi and args.pubpartner:
        parser.error("Choose --2i or --pubpartner, not both")
    choose_app(args)
    if not (1 <= args.port <= 65535 and 1 <= args.model_port <= 65535) or args.threads < 1:
        parser.error("Ports must be 1–65535 and threads must be positive")
    if args.port == args.model_port:
        parser.error("Reach and the model need different ports")
    if platform.machine().lower() not in {"x86_64", "amd64"}:
        parser.error("Bundled runtimes require an x64 Windows/Linux computer, not Android or ARM")
    if sys.platform not in {"win32", "linux"}:
        parser.error("This package includes Windows and Linux runtimes only")
    runtime = ROOT / "runtime" / ("windows-x64" if os.name == "nt" else "linux-x64")
    server = runtime / ("llama-server.exe" if os.name == "nt" else "llama-server")
    if not server.is_file():
        raise RuntimeError(f"Missing runtime: {server}")
    if os.name != "nt":
        server.chmod(server.stat().st_mode | 0o100)
    for port in (args.model_port, args.port):
        with socket.socket() as probe:
            probe.bind(("127.0.0.1", port))
    spec, model_path = resolve_model(model_alias(args))
    print(f"Checking {spec.display_name}…", flush=True)
    verify_model(model_path, spec.sha256)
    adapter = _alex_adapter(args.lora, model_path, spec.alias)
    data = Path(args.data_dir).expanduser().resolve()
    logs = data / "logs"
    logs.mkdir(parents=True, exist_ok=True)
    env = os.environ.copy()
    env["PUBCAST_LOCAL_MODEL_URL"] = f"http://127.0.0.1:{args.model_port}/v1"
    env["PUBCAST_LOCAL_MODEL_KEY"] = secrets.token_urlsafe(32)
    env["LLAMA_API_KEY"] = env["PUBCAST_LOCAL_MODEL_KEY"]
    env["PUBCAST_LOCAL_MODEL_ALIAS"] = spec.alias
    child_options = {"creationflags": subprocess.CREATE_NEW_PROCESS_GROUP} if os.name == "nt" else {}
    model = host = None
    with (logs / "smollm.log").open("a", encoding="utf-8") as logfile:
        try:
            model = subprocess.Popen([str(server), "-m", str(model_path), "--alias", spec.alias,
                "--host", "127.0.0.1", "--port", str(args.model_port), "-c", str(spec.context_tokens),
                "-np", "1", "-t", str(args.threads), "--no-context-shift", "--no-slots",
                # Gemma 4 can slip into its "thinking" mode on its own: the reasoning fills the whole reply allowance
                # and the reply PubCast reads stays empty (found 2026-12-08). Off for every model; a model without a
                # thinking mode is unchanged. Supported by the pinned llama.cpp b11429.
                "--reasoning", "off",
                *(["--lora", str(adapter)] if adapter else [])], env=env, cwd=runtime,
                stdout=logfile, stderr=subprocess.STDOUT, **child_options)
            ready = False
            deadline = time.monotonic() + 120
            while time.monotonic() < deadline:
                if model.poll() is not None:
                    raise RuntimeError(f"Model server exited; see {logs / 'smollm.log'}")
                try:
                    request = urllib.request.Request(f"http://127.0.0.1:{args.model_port}/health",
                        headers={"Authorization": "Bearer " + env["PUBCAST_LOCAL_MODEL_KEY"]})
                    with urllib.request.urlopen(request, timeout=2) as response:
                        ready = json.load(response).get("status") == "ok"
                    if ready:
                        break
                except (OSError, ValueError):
                    pass
                time.sleep(0.5)
            if not ready:
                raise RuntimeError(f"Model did not become ready; see {logs / 'smollm.log'}")
            # A healthy endpoint is not enough: verify the required identity,
            # context and authentication before allowing the app to use it.
            request = urllib.request.Request(f"http://127.0.0.1:{args.model_port}/props",
                headers={"Authorization": "Bearer " + env["PUBCAST_LOCAL_MODEL_KEY"]})
            with urllib.request.urlopen(request, timeout=5) as response:
                props = json.load(response)
            if (props.get("model_alias") != spec.alias
                    or (props.get("default_generation_settings") or {}).get("n_ctx") != spec.context_tokens):
                raise RuntimeError("Local model identity or context size does not match this adapter")
            try:
                urllib.request.urlopen(f"http://127.0.0.1:{args.model_port}/v1/models", timeout=5)
            except urllib.error.HTTPError as error:
                if error.code != 401:
                    raise RuntimeError("Unexpected model authentication response") from None
            else:
                raise RuntimeError("Model endpoint accepted an unauthenticated API request")
            print(f"{spec.display_name} ready. Ctrl+C stops the session.", flush=True)
            host = subprocess.Popen(host_command(args, data), cwd=ROOT, env=env, **child_options)
            if args.twoi:
                print(f"Open http://127.0.0.1:{args.port}/2i for 2i's writing partner with {spec.display_name}.", flush=True)
            else:
                print(f"Open http://127.0.0.1:{args.port}/pubpartner for Alex with {spec.display_name}.", flush=True)
            while host.poll() is None:
                if model.poll() is not None:
                    raise RuntimeError("Model stopped unexpectedly; shutting Reach down")
                time.sleep(0.5)
            return host.returncode
        finally:
            stop(host)
            stop(model)


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except KeyboardInterrupt:
        print("Stopped.")
    except (OSError, RuntimeError) as error:
        print(f"Startup failed: {error}", file=sys.stderr)
        raise SystemExit(1)
