"""Собрать одиночный HTML: инлайнить движок в шаблон."""
from pathlib import Path

root = Path(__file__).resolve().parent
template = (root / "index.template.html").read_text(encoding="utf-8")
engine = (root / "engine.js").read_text(encoding="utf-8")
out = template.replace("/*__ENGINE__*/", engine)
target = root.parent / "chess-owl.html"
target.write_text(out, encoding="utf-8")
print(target, len(out), "bytes")
