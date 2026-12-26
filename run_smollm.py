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
import threading
import time
import urllib.request
import urllib.error

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
from modules.default_model import default_alias  # noqa: E402
from modules.model_registry import ModelRegistryError, get_model, load_registry, TIERS  # noqa: E402


class LocalModelError(RuntimeError):
    def __init__(self, kind, message):
        self.kind = kind
        super().__init__(message)


def resolve_model(alias, *, root=None):
    """Return (spec, path) for a launcher model, refusing anything unverifiable."""
    try:
        spec = get_model(alias)
    except ModelRegistryError as error:
        raise LocalModelError("invalid_model", str(error)) from None
    if spec.runtime != "launcher":
        raise LocalModelError("invalid_model", f"{spec.alias} runs through {spec.runtime}, not this launcher")
    if not spec.sha256:
        raise LocalModelError("unverified_model", f"{spec.alias} has no SHA-256 in the model registry; add it before running "
                           "(PowerShell: Get-FileHash -Algorithm SHA256 <file>)")
    path = (ROOT if root is None else Path(root)) / "models" / spec.file
    if not path.is_file():
        raise LocalModelError("missing_model",
            f"Missing model file: {path}. Download and check it with tools\\install_local_model.ps1 "
            f"(-Alias {spec.alias}); nothing is downloaded unless you run that. "
            f"To start a different registered model instead, pass --model <alias>.")
    return spec, path


def verify_model(path, expected_sha, *, cancelled=None):
    digest = hashlib.sha256()
    with path.open("rb") as source:
        for block in iter(lambda: source.read(8 * 1024 * 1024), b""):
            if cancelled is not None and cancelled.is_set():
                raise LocalModelError("cancelled", "Local model startup was cancelled")
            digest.update(block)
    if digest.hexdigest() != expected_sha:
        raise LocalModelError("checksum_mismatch", "Model checksum failed. The file is incomplete or is not the registered model.")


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


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, request, fp, code, message, headers, newurl):
        # The ephemeral key belongs only to the launcher-owned loopback server.
        return None


class LocalModelService:
    """Own one registered model process without making it the host's lifetime.

    Ordinary Reach and the standalone model launcher share this owner. The model
    registry remains the model authority; AIChoiceService remains the provider
    choice authority. This object keeps only process state, never user settings.
    Startup performs no downloads. Once started successfully, a failed process
    gets three bounded restart attempts for this host session (1, 2, 4 seconds).
    A failed initial start or exhausted retries leave the application running.
    """

    _PUBLIC_MESSAGES = {
        "not_started": "Local model startup has not been requested.",
        "starting": "Checking and starting the installed local model.",
        "disabled": "Local model startup is disabled for this run.",
        "externally_managed": "A supplied local endpoint has its own owner; AI selection checks its availability.",
        "unavailable": "Local model is unavailable. Reach remains usable; see launcher output for installation details.",
        "restarting": "Local model is recovering. Reach remains usable.",
        "ready": "Local model is ready.",
        "exhausted": "Local model recovery attempts are exhausted. Reach remains usable; check the model log before restarting.",
        "stopped": "Local model supervision has stopped.",
    }

    def __init__(self, data, *, alias=None, port=8081, threads=None, lora="auto",
                 enabled=True, allow_installed_fallback=False,
                 restart_delays=(1.0, 2.0, 4.0), ready_timeout=120.0):
        self.root = ROOT
        self.data = Path(data)
        self.alias = alias or default_alias()
        self.port = port
        self.threads = threads or min(4, os.cpu_count() or 1)
        self.lora = lora
        self.enabled = enabled
        self.allow_installed_fallback = allow_installed_fallback and alias is None
        self.restart_delays = tuple(restart_delays)
        self.ready_timeout = ready_timeout
        self._closed = threading.Event()
        self._lock = threading.Lock()
        self._thread = None
        self._process = None
        self._log = None
        self._started = False
        self._close_complete = False
        self._restarts = 0
        self._configuration = {}
        self._previous_environment = {}
        self._state = "not_started"
        self._error_kind = None
        self._managed = False
        # Ignore proxies and redirects: these probes never leave loopback.
        self._http = urllib.request.build_opener(urllib.request.ProxyHandler({}), _NoRedirect())

    def snapshot(self):
        """Readiness for the host; no keys, prompts, or user settings are exposed."""
        with self._lock:
            return {"state": self._state, "ready": self._state == "ready",
                    "managed": self._managed, "model_alias": self.alias,
                    "restart_attempts": self._restarts, "restart_limit": len(self.restart_delays),
                    "message": self._PUBLIC_MESSAGES[self._state], "error_kind": self._error_kind}

    def _status(self, state, message):
        with self._lock:
            self._state = state
            if state == "ready":
                self._error_kind = None
        # Public readiness uses only the fixed messages above. Even private
        # launcher diagnostics redact a key if a broken server reflects it.
        key = self._configuration.get("PUBCAST_LOCAL_MODEL_KEY")
        if key:
            message = message.replace(key, "[redacted]")
        print(message, flush=True)

    def _installed_alias(self):
        """Prefer the canonical default, then an explicitly identified installed model.

        An explicit --model or PUBCAST_DEFAULT_MODEL is never silently replaced.
        The fallback is announced and applies only to this run, not the registry
        or the user's saved provider choice.
        """
        preferred = get_model(self.alias)
        if ((self.root / "models" / preferred.file).is_file()
                or not self.allow_installed_fallback
                or os.getenv("PUBCAST_DEFAULT_MODEL", "").strip().lower() == preferred.alias):
            return preferred.alias
        candidates = [spec for spec in load_registry().values()
                      if spec.runtime == "launcher" and spec.sha256
                      and (self.root / "models" / spec.file).is_file()]
        if not candidates:
            return preferred.alias
        candidates.sort(key=lambda spec: (TIERS.index(spec.tier),
                                         (self.root / "models" / spec.file).stat().st_size, spec.alias))
        chosen = candidates[0]
        print(f"Local default {preferred.alias} is not installed; using installed {chosen.alias} "
              "for this run. Your saved AI choice is unchanged.", flush=True)
        return chosen.alias

    def _prepare(self):
        self.alias = self._installed_alias()
        self.spec, self.model_path = resolve_model(self.alias, root=self.root)
        if platform.machine().lower() not in {"x86_64", "amd64"} or sys.platform not in {"win32", "linux"}:
            raise LocalModelError("unsupported_platform", "The local model runtime requires x64 Windows or Linux")
        self.runtime = self.root / "runtime" / ("windows-x64" if os.name == "nt" else "linux-x64")
        self.server = self.runtime / ("llama-server.exe" if os.name == "nt" else "llama-server")
        if not self.server.is_file():
            raise LocalModelError("missing_runtime", f"Missing runtime: {self.server}. Install the compatible local runtime separately.")
        if os.name != "nt":
            self.server.chmod(self.server.stat().st_mode | 0o100)
        print(f"Checking {self.spec.display_name}…", flush=True)
        verify_model(self.model_path, self.spec.sha256, cancelled=self._closed)
        self.adapter = _alex_adapter(self.lora, self.model_path, self.alias)
        self.log_path = self.data / "logs" / "smollm.log"
        self.log_path.parent.mkdir(parents=True, exist_ok=True)
        self._log = self.log_path.open("a", encoding="utf-8")
        self._configuration = {
            "PUBCAST_LOCAL_MODEL_URL": f"http://127.0.0.1:{self.port}/v1",
            "PUBCAST_LOCAL_MODEL_KEY": secrets.token_urlsafe(32),
            "PUBCAST_LOCAL_MODEL_ALIAS": self.alias,
        }
        self._environment = dict(os.environ, **self._configuration)
        self._environment["LLAMA_API_KEY"] = self._configuration["PUBCAST_LOCAL_MODEL_KEY"]

    def _command(self):
        return [str(self.server), "-m", str(self.model_path), "--alias", self.alias,
                "--host", "127.0.0.1", "--port", str(self.port), "-c", str(self.spec.context_tokens),
                "-np", "1", "-t", str(self.threads), "--no-context-shift", "--no-slots",
                # Supported by the pinned llama.cpp runtime; keep reply allowance
                # available for the actual answer, as the original launcher did.
                "--reasoning", "off", *(["--lora", str(self.adapter)] if self.adapter else [])]

    def _json(self, path):
        request = urllib.request.Request(f"http://127.0.0.1:{self.port}{path}",
            headers={"Authorization": "Bearer " + self._configuration["PUBCAST_LOCAL_MODEL_KEY"]})
        with self._http.open(request, timeout=2) as response:
            raw = response.read(65537)
        if len(raw) > 65536:
            raise ValueError("Local model readiness response is too large")
        value = json.loads(raw)
        if not isinstance(value, dict):
            raise ValueError("Local model readiness response must be an object")
        return value

    def _wait_ready(self):
        deadline = time.monotonic() + self.ready_timeout
        while not self._closed.is_set() and time.monotonic() < deadline:
            if self._process.poll() is not None:
                raise LocalModelError("process_exit", f"Model server exited with code {self._process.returncode}")
            try:
                healthy = self._json("/health").get("status") == "ok"
            except (OSError, ValueError):
                healthy = False
            if healthy:
                props = self._json("/props")
                settings = props.get("default_generation_settings")
                if (props.get("model_alias") != self.alias or not isinstance(settings, dict)
                        or settings.get("n_ctx") != self.spec.context_tokens):
                    raise LocalModelError("identity_mismatch", "Local model identity or context size does not match the registry")
                try:
                    with self._http.open(f"http://127.0.0.1:{self.port}/v1/models", timeout=2):
                        pass
                except urllib.error.HTTPError as error:
                    code = error.code
                    error.close()
                    if code != 401:
                        raise LocalModelError("authentication_failed", "Unexpected model authentication response") from None
                else:
                    raise LocalModelError("authentication_failed", "Model endpoint accepted an unauthenticated API request")
                return
            self._closed.wait(.25)
        if self._closed.is_set():
            raise LocalModelError("cancelled", "Local model startup was cancelled")
        raise LocalModelError("startup_timeout", "Local model did not become ready within the startup deadline")

    def _launch(self):
        if self._closed.is_set():
            raise LocalModelError("cancelled", "Local model startup was cancelled")
        # Never adopt or stop a process that already owns this port.
        with socket.socket() as probe:
            if os.name == "nt":
                probe.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
            else:
                # A just-stopped server can leave accepted sockets in TIME_WAIT.
                # Reuse those, while an existing listener still prevents binding.
                probe.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            try:
                probe.bind(("127.0.0.1", self.port))
            except OSError as error:
                raise LocalModelError("port_unavailable", f"Local model port {self.port} is already in use") from error
        options = {"creationflags": subprocess.CREATE_NEW_PROCESS_GROUP} if os.name == "nt" else {"start_new_session": True}
        self._process = subprocess.Popen(self._command(), env=self._environment, cwd=self.runtime,
            stdout=self._log, stderr=subprocess.STDOUT, **options)
        self._managed = True
        self._wait_ready()

    def start(self):
        if self._started or self._closed.is_set():
            return self.snapshot()
        self._started = True
        # A parent launcher or explicit local endpoint retains its ownership.
        # Reach never starts a second copy or stops somebody else's model.
        if os.getenv("PUBCAST_LOCAL_MODEL_URL", "").strip():
            from modules.local_model_config import configured_url
            from modules.model_registry import launcher_alias
            try:
                configured_url()
                self.alias = launcher_alias()
                self._status("externally_managed", "Using the supplied local model endpoint; its owner controls its lifetime.")
            except ValueError as error:
                self._error_kind = "invalid_configuration"
                self._status("unavailable", f"Local model configuration is unavailable: {error}. Reach will continue.")
            return self.snapshot()
        if not self.enabled:
            self._status("disabled", "Local model startup is disabled for this run.")
            return self.snapshot()
        self._status("starting", f"Starting local model {self.alias}; no files will be downloaded.")
        try:
            self._prepare()
            self._launch()
        except (OSError, RuntimeError, ValueError) as error:
            stop(self._process)
            self._error_kind = getattr(error, "kind", "startup_failed")
            self._status("unavailable", f"Local model unavailable: {error}. Reach will continue without it.")
            return self.snapshot()
        # Advertise only after file identity, readiness, context and auth checks.
        self._previous_environment = {key: os.environ.get(key) for key in self._configuration}
        os.environ.update(self._configuration)
        self._status("ready", f"{self.spec.display_name} ready. The host will stay open if the model stops.")
        self._thread = threading.Thread(target=self._supervise, name="pubcast-local-model", daemon=True)
        self._thread.start()
        return self.snapshot()

    def _supervise(self):
        while not self._closed.wait(.25):
            if self._process.poll() is None:
                continue
            while self._restarts < len(self.restart_delays):
                delay = self.restart_delays[self._restarts]
                self._restarts += 1
                self._status("restarting", f"Local model stopped; restart {self._restarts}/{len(self.restart_delays)} "
                             f"in {delay:g}s. Reach remains open.")
                if self._closed.wait(delay):
                    return
                try:
                    verify_model(self.model_path, self.spec.sha256, cancelled=self._closed)
                    self._launch()
                except (OSError, RuntimeError, ValueError) as error:
                    stop(self._process)
                    if self._closed.is_set():
                        return
                    self._error_kind = getattr(error, "kind", "restart_failed")
                    self._status("restarting", f"Local model restart failed: {error}. See {self.log_path}.")
                else:
                    self._status("ready", f"Local model {self.alias} recovered. Reach and your work stayed open.")
                    break
            else:
                self._status("exhausted", f"Local model restart limit reached; see {self.log_path}. "
                             "Reach remains open. Restart the application after correcting the model problem.")
                return

    def close(self):
        """Cancel recovery before stopping the owned child; never restart on Quit."""
        if self._close_complete:
            return
        self._closed.set()
        if self._thread is not None:
            self._thread.join(timeout=35)
        stop(self._process)
        if self._thread is not None and self._thread.is_alive():
            self._thread.join(timeout=5)
            if self._thread.is_alive():
                raise RuntimeError("Local model supervisor did not stop")
        if self._log is not None:
            self._log.close()
        for key, old_value in self._previous_environment.items():
            if os.environ.get(key) == self._configuration[key]:
                if old_value is None:
                    os.environ.pop(key, None)
                else:
                    os.environ[key] = old_value
        self._status("stopped", "Local model supervision stopped.")
        self._close_complete = True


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
    data = Path(args.data_dir).expanduser().resolve()
    chosen = model_alias(args)
    if not args.twoi and not args.pubpartner:
        # Reach itself owns the model now. Both entry points use the same host,
        # status object and Quit cleanup, without a second supervising host.
        from run_reach import main as reach_main
        arguments = ["--port", str(args.port), "--data-dir", str(data), "--no-legacy-2i",
                     "--model", chosen, "--model-port", str(args.model_port),
                     "--model-threads", str(args.threads), "--lora", args.lora]
        if args.no_browser:
            arguments.append("--no-browser")
        return reach_main(arguments)

    # Standalone 2i/PubPartner keep their startup switch, with the same model
    # lifecycle and no authority over the host's continued availability.
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", args.port))
    service = LocalModelService(data, alias=chosen, port=args.model_port,
                                threads=args.threads, lora=args.lora)
    child_options = {"creationflags": subprocess.CREATE_NEW_PROCESS_GROUP} if os.name == "nt" else {}
    host = None
    try:
        service.start()
        host = subprocess.Popen(host_command(args, data), cwd=ROOT, env=os.environ.copy(), **child_options)
        while host.poll() is None:
            time.sleep(.5)
        return host.returncode
    finally:
        stop(host)
        service.close()


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except KeyboardInterrupt:
        print("Stopped.")
    except (OSError, RuntimeError) as error:
        print(f"Startup failed: {error}", file=sys.stderr)
        raise SystemExit(1)
