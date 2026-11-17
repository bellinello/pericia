"""Gera dist/Visualizador_Pericial_WhatsApp.html: um unico arquivo, com sql.js embutido, que funciona offline.

Uso:  python build.py
"""
import base64
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent
VENDOR = ROOT / "vendor"


def main():
    wasm = (VENDOR / "sql-wasm.wasm").read_bytes()
    b64js = "window.SQL_WASM_B64=\"" + base64.b64encode(wasm).decode() + "\";\n"
    (VENDOR / "sql-wasm.b64.js").write_text(b64js, encoding="utf-8")

    src = (ROOT / "src" / "app.html").read_text(encoding="utf-8")
    lib = (VENDOR / "sql-wasm.js").read_text(encoding="utf-8")
    inline = "<script>\n" + lib.replace("</script", "<\\/script") + "\n</script>\n<script>" + b64js + "</script>"
    out, n = re.subn(r"<!--SQLJS-->.*?<!--/SQLJS-->", lambda _: inline, src, flags=re.S)
    if n != 1:
        raise SystemExit("marcador <!--SQLJS--> nao encontrado em src/app.html")
    dist = ROOT / "dist"
    dist.mkdir(exist_ok=True)
    target = dist / "Visualizador_Pericial_WhatsApp.html"
    target.write_text(out, encoding="utf-8")
    print(f"ok {target} ({target.stat().st_size / 1024:.0f} KB)")


if __name__ == "__main__":
    main()
