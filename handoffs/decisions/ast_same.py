import ast, subprocess, sys
path = sys.argv[1]
rev = sys.argv[2]
old = subprocess.run(["git", "show", f"{rev}:{path}"], capture_output=True, text=True, check=True).stdout
new = open(path, encoding="utf-8").read()
a = ast.dump(ast.parse(old)); b = ast.dump(ast.parse(new))
print(path, "SAME code (syntax tree identical)" if a == b else "DIFFERENT code")
sys.exit(0 if a == b else 1)
