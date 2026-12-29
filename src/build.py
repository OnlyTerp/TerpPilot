import base64, pathlib
w = pathlib.Path(__file__).parent
r = lambda n: (w / n).read_text(encoding="utf-8")
out = r("page.html").replace("@@FONT@@", base64.b64encode((w / "a.woff2").read_bytes()).decode()).replace("@@DRAWINGS@@", r("drawings.js")).replace("@@APP@@", r("app.js"))
(w.parent / "index.html").write_text(out, encoding="utf-8", newline="\n")
print(len(out))
