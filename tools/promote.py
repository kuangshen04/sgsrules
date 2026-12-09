"""Promote heading levels by one for the given files (### -> ##, #### -> ### ...)."""
import re
import sys

for path in sys.argv[1:]:
    with open(path, encoding="utf-8") as f:
        lines = f.read().split("\n")
    out = []
    changed = 0
    for ln in lines:
        m = re.match(r"^(#{2,5})( )(.*)$", ln)
        if m:
            ln = "#" * (len(m.group(1)) - 1) + " " + m.group(3)
            changed += 1
        out.append(ln)
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(out))
    print(f"{path}: {changed} headings promoted")
