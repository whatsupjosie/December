import sys, os, json
sys.path.insert(0, os.getcwd())
from fastapi.testclient import TestClient
import main
with TestClient(main.app, raise_server_exceptions=False):
    import time; time.sleep(2)
    loaded = set()
    for k in list(sys.modules):
        parts = k.split(".")
        if parts[0] == "modules" and len(parts) > 1: loaded.add(parts[1])
        elif k in ("cre_eq","peq") or k.startswith(("cre_eq.","peq.")): loaded.add(parts[0])
    state = {n: type(getattr(main.app.state, n)).__name__ for n in dir(main.app.state) if not n.startswith("_") and n != "_state"}
json.dump({"loaded": sorted(loaded), "app_state": state}, open("/tmp/peqwork/scratch/boot_out.json","w"))
print("loaded top-level modules after boot:", len(loaded))
