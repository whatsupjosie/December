"""Piece 39 real-host check: run_reach.py signed in, stand-in Ollama records what the reply model receives,
stand-in form filler (see host_with_stand_in_filler.py). Usage: python3 live_check39.py <repo> <port> <out.json>"""
import json, os, subprocess, sys, tempfile, threading, time, urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
HERE = os.path.dirname(os.path.abspath(__file__))
repo, port, out = sys.argv[1], int(sys.argv[2]), sys.argv[3]
MODEL = "live-check:latest"; generated = []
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
        msg = "I hear you."
        self._send({"message": {"role": "assistant", "content": msg}, "done": True} if self.path.startswith("/api/chat")
                   else {"response": msg, "done": True})
stub = ThreadingHTTPServer(("127.0.0.1", 0), H); threading.Thread(target=stub.serve_forever, daemon=True).start()
data = tempfile.mkdtemp(prefix="p39-live-"); diag = os.path.join(data, "diag.jsonl")
proc = subprocess.Popen([sys.executable, os.path.join(HERE, "host_with_stand_in_filler.py"), repo, diag, "--",
                         "--port", str(port), "--data-dir", data, "--no-browser", "--no-legacy-2i"],
                        cwd=repo, stdout=open(os.path.join(data, "host.log"), "w"), stderr=subprocess.STDOUT)
base = f"http://127.0.0.1:{port}"
def call(method, path, body=None, token=None):
    req = urllib.request.Request(base + path, method=method, data=None if body is None else json.dumps(body).encode(),
        headers={"Content-Type": "application/json", **({"Authorization": "Bearer " + token} if token else {})})
    try:
        with urllib.request.urlopen(req, timeout=120) as r: return r.status, json.loads(r.read() or b"{}")
    except urllib.error.HTTPError as e: return e.code, json.loads(e.read() or b"{}")
WARM = ["So today I spent most of the morning rearranging the bookshelves in the front room and honestly it took way longer than I thought it would because every book reminded me of something.",
        "Then I went out to the garden centre and wandered around for an hour looking at tomato plants and arguing with myself about whether I actually have room for another raised bed this year.",
        "I also finally called my cousin back, we talked for ages about her new job and the ridiculous commute she has now, she says the train is late every single day without fail.",
        "Dinner was a big pot of chilli, I made enough to freeze for the week, and I tried a new trick with smoked paprika that actually worked out better than I expected it to.",
        "After that I watched two episodes of that baking show and now I want to attempt a laminated dough at some point even though I know it will probably end up a buttery disaster.",
        "Tomorrow I think I'll get back to the novel draft, I left chapter nine in a strange place and I keep thinking about how to get the two sisters talking to each other again.",
        "Oh and the neighbour's cat came over again and sat on the windowsill for most of the afternoon staring at me like I owed it money, which honestly at this point maybe I do.",
        "I've been trying to walk more too, around the reservoir loop most evenings, it's about four miles and the light over the water around sunset is really something lately."]
SCEN = ["my mum died last week. i'm fine", "ok", "yeah", "mm", "i'm fine", "k", "k", "k", "i'm fine", "k", "k", "k", "i'm fine", "k", "k"]
report = {"data_dir": data}
try:
    for _ in range(240):
        try:
            if call("GET", "/api/auth/status")[0] == 200: break
        except Exception: time.sleep(1)
    pw = "Correct-Horse-9-battery"
    st, tok = call("POST", "/api/auth/setup", {"username": "owner1", "password": pw, "confirm_password": pw})
    report["setup"] = st; token = tok.get("access_token")
    provider = {"provider": "ollama", "host": f"http://127.0.0.1:{stub.server_port}", "model": MODEL}
    turns = []
    for msg in WARM + SCEN:
        before = len(generated)
        st, res = call("POST", "/api/pubpartner/turns/live",
                       {"message": msg, "session_id": "live39", "friend": "alex", "provider": provider, "allow_fallback": False}, token)
        sent = json.dumps(generated[before:])
        turns.append({"message": msg[:40], "http": st, "ok": res.get("ok"), "model_calls": len(generated) - before,
                      "private_reading_in_request": "PRIVATE READING" in sent,
                      "check_gently_text_in_request": "just checking in, I" in sent,
                      "open_door_text_in_request": "leave the door open" in sent,
                      "explain_text_in_request": "I'll drop it" in sent,
                      "no_hint_line_in_request": "hint they may hurt themselves" in sent,
                      
                      "message_reached_model": msg in sent,
                      "error": res.get("detail") or (res.get("provider_result") or {}).get("error")})
        time.sleep(0.3)
    report["turns"] = turns
    # keep one full request that carried the check, for the record
    for g in generated:
        s = json.dumps(g)
        if "just checking in, I" in s:
            report["check_request_excerpt"] = s[max(0, s.find("PRIVATE READING") - 200): s.find("PRIVATE READING") + 1400]; break
finally:
    proc.terminate(); proc.wait(timeout=30); stub.shutdown()
report["diag"] = [json.loads(l) for l in open(diag)] if os.path.exists(diag) else []
json.dump(report, open(out, "w"), indent=2, default=str)
for t, d in zip(report.get("turns", []), report["diag"][-len(report.get("turns", [])):] if report["diag"] else [None]*99):
    print(t, "|", d)
