"""Real PubCast host (run_reach.py), signed in, stand-in Ollama recording what the model receives.

Usage: python3 live_check.py <repo> <port> <out.json>
"""
import json, os, subprocess, sys, tempfile, threading, time, urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

repo, port, out = sys.argv[1], int(sys.argv[2]), sys.argv[3]
MODEL = "live-check:latest"
generated = []

class H(BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def _send(self, p):
        b = json.dumps(p).encode(); self.send_response(200)
        self.send_header("Content-Type", "application/json"); self.send_header("Content-Length", str(len(b)))
        self.end_headers(); self.wfile.write(b)
    def do_GET(self): self._send({"models": [{"name": MODEL}]} if self.path == "/api/tags" else {"ok": True})
    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        generated.append({"path": self.path, "body": body})
        if self.path.startswith("/api/chat"):
            self._send({"message": {"role": "assistant", "content": "Evening. Stay tuned."}, "done": True})
        else:
            self._send({"response": "Evening. Stay tuned.", "done": True})

stub = ThreadingHTTPServer(("127.0.0.1", 0), H)
threading.Thread(target=stub.serve_forever, daemon=True).start()
data = tempfile.mkdtemp(prefix="cmr-live-")
proc = subprocess.Popen([sys.executable, "run_reach.py", "--port", str(port), "--data-dir", data, "--no-browser", "--no-legacy-2i"],
                        cwd=repo, stdout=open(os.path.join(data, "host.log"), "w"), stderr=subprocess.STDOUT)
base = f"http://127.0.0.1:{port}"

def call(method, path, body=None, token=None):
    req = urllib.request.Request(base + path, method=method, data=None if body is None else json.dumps(body).encode(),
                                 headers={"Content-Type": "application/json", **({"Authorization": "Bearer " + token} if token else {})})
    try:
        with urllib.request.urlopen(req, timeout=120) as r: return r.status, json.loads(r.read() or b"{}")
    except urllib.error.HTTPError as e: return e.code, json.loads(e.read() or b"{}")

report = {"data_dir": data}
try:
    for _ in range(180):
        try:
            if call("GET", "/api/auth/status")[0] == 200: break
        except Exception: time.sleep(1)
    report["status"] = call("GET", "/api/auth/status")
    pw = "Correct-Horse-9-battery"
    st, tok = call("POST", "/api/auth/setup", {"username": "owner1", "password": pw, "confirm_password": pw})
    report["setup"] = st
    token = tok.get("access_token")
    provider = {"provider": "ollama", "host": f"http://127.0.0.1:{stub.server_port}", "model": MODEL}
    turns = []
    for msg, task in (("Why is that doing that?", {"attention": {"current_focus": "Connection Failed dialog", "confidence": 0.91}}),
                      ("I finished the chapter today.", None)):
        before = len(generated)
        body = {"message": msg, "session_id": "live1", "friend": "alex", "provider": provider, "allow_fallback": False}
        if task: body["task"] = task
        st, res = call("POST", "/api/pubpartner/turns/live", body, token)
        sent = generated[before:]
        sent_text = json.dumps(sent)
        turns.append({"message": msg, "http": st, "ok": res.get("ok"), "reply": res.get("reply"),
                      "provider": (res.get("provider_result") or {}).get("provider"),
                      "meaning_state": res.get("meaning_state"),
                      "model_calls": len(sent),
                      "message_reached_model": msg in sent_text,
                      "meaning_keys_in_model_request": [k for k in ("ambiguity_remaining", "literal_reading", "information_request", "pubcast.meaning.v1", "candidate_meanings") if k in sent_text],
                      "error": res.get("detail") or (res.get("provider_result") or {}).get("error")})
    report["turns"] = turns
    st, log = call("GET", "/api/pubpartner/sessions/live1/turns", token=token)
    report["log_http"] = st
    report["logged_meaning"] = [t.get("meaning_state") for t in log.get("turns", [])]
    report["log_contains_message_words"] = any(m in json.dumps(report["logged_meaning"]) for m in ("Why is that doing that?", "I finished the chapter today."))
finally:
    proc.terminate(); proc.wait(timeout=30); stub.shutdown()
json.dump(report, open(out, "w"), indent=2, default=str)
print(json.dumps(report, indent=2, default=str)[:6000])
