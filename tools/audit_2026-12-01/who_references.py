import sys, pathlib, re, collections
root = pathlib.Path(sys.argv[1])
names = sys.argv[2:]
skip = {".git","venv","node_modules","__pycache__"}
files = []
for p in root.rglob("*"):
    if p.is_file() and not any(s in p.parts for s in skip) and p.suffix.lower() in (".py",".js",".html",".json",".md",".ps1",".bat",".sh",".yml",".yaml",".toml",".txt",".cfg",".ini",".mjs",".ts"):
        try:
            if p.stat().st_size < 3_000_000: files.append(p)
        except Exception: pass
texts = {}
for p in files:
    try: texts[p] = p.read_text(encoding="utf-8", errors="ignore")
    except Exception: pass
def kind(rel):
    s = str(rel)
    if s.startswith("tests/") or "/tests/" in s: return "tests"
    if s.endswith(".md") or s.startswith("handoffs/") or s.startswith("docs/"): return "docs"
    if s.endswith(".py") and s.startswith("modules/"): return "module"
    if s.endswith(".py"): return "script/other-py"
    return "non-py"
for n in names:
    pat = re.compile(r"\b" + re.escape(n) + r"\b")
    hits = collections.defaultdict(set)
    for p, t in texts.items():
        rel = p.relative_to(root)
        if rel.stem == n and rel.suffix == ".py": continue
        if str(rel).startswith("modules/" + n + "/"): continue
        if pat.search(t): hits[kind(rel)].add(str(rel))
    parts = []
    for k in ("module","script/other-py","non-py","tests","docs"):
        if hits[k]:
            ex = sorted(hits[k])[:2]
            parts.append(f"{k}:{len(hits[k])} (e.g. {', '.join(ex)})")
    print(f"{n}: " + ("; ".join(parts) if parts else "NOTHING references it"))
