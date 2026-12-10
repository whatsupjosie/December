import ast, sys, pathlib, re
root = pathlib.Path(sys.argv[1])
mods = {}
for p in root.rglob("*.py"):
    rel = p.relative_to(root)
    if any(part in ("tests", ".git", "venv", "node_modules", "__pycache__") for part in rel.parts): continue
    name = ".".join(rel.with_suffix("").parts)
    isinit = name.endswith(".__init__")
    if isinit: name = name[:-9]
    mods[name] = (p, isinit)
def resolve_name(i):
    # try as-is, then under modules., then strip trailing attrs
    for cand in (i, "modules." + i):
        parts = cand.split(".")
        while parts:
            c = ".".join(parts)
            if c in mods: return c
            parts.pop()
    return None
def imports(name):
    path, isinit = mods[name]
    out = set()
    try: tree = ast.parse(path.read_text(encoding="utf-8", errors="ignore"))
    except Exception: return out
    pkg = name.split(".") if isinit else name.split(".")[:-1]
    for n in ast.walk(tree):
        if isinstance(n, ast.Import):
            for a in n.names: out.add(a.name)
        elif isinstance(n, ast.ImportFrom):
            if n.level:
                base = pkg[:len(pkg) - (n.level - 1)] if n.level - 1 <= len(pkg) else []
                b = ".".join(base + ([n.module] if n.module else []))
            else:
                b = n.module or ""
            if b: out.add(b)
            for a in n.names:
                if b: out.add(b + "." + a.name)
        elif isinstance(n, ast.Call):
            f = n.func
            fn = getattr(f, "attr", getattr(f, "id", ""))
            if fn in ("import_module", "__import__") and n.args and isinstance(n.args[0], ast.Constant) and isinstance(n.args[0].value, str):
                out.add(n.args[0].value)
    return out
seen, stack = set(), ["main"]
while stack:
    m = stack.pop()
    if m in seen or m not in mods: continue
    seen.add(m)
    for i in imports(m):
        r = resolve_name(i)
        if r and r not in seen: stack.append(r)
    parts = m.split(".")
    for k in range(1, len(parts)):
        par = ".".join(parts[:k])
        if par in mods and par not in seen: stack.append(par)
def top(m): 
    return m.split(".")[1] if m.startswith("modules.") and m.count(".")>=1 else None
alltop = sorted({top(m) for m in mods if top(m)})
reach = {top(m) for m in seen if top(m)}
print("top-level modules:", len(alltop), " reachable:", len(reach))
print("NOT reachable from main.py:")
for t in alltop:
    if t not in reach: print("  ", t)
