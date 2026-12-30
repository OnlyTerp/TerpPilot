"""Practice pages, a PDF, a log window and an error box for lab/reader_test.py. Everything is made up."""
from here import LAB, ROOT, SCRATCH
import http.server, subprocess, sys, threading, time
from pathlib import Path
sys.path[:0] = [ROOT, LAB]
P, OUT = time.perf_counter, Path(SCRATCH + "/reader"); OUT.mkdir(parents=True, exist_ok=True)


def pdf(pages):
    """The smallest PDF with real text in it."""
    objs, kids = ["<</Type/Catalog/Pages 2 0 R>>", None, "<</Type/Font/Subtype/Type1/BaseFont/Helvetica>>"], []
    for lines in pages:
        s = "BT /F1 12 Tf 50 780 Td 15 TL " + " ".join("(%s) Tj T*" % x.replace("(", "\\(").replace(")", "\\)") for x in lines) + " ET"
        objs += [f"<</Length {len(s)}>>stream\n{s}\nendstream", f"<</Type/Page/Parent 2 0 R/MediaBox[0 0 595 842]/Contents {len(objs) + 1} 0 R/Resources<</Font<</F1 3 0 R>>>>>>"]
        kids.append(f"{len(objs)} 0 R")
    objs[1] = f"<</Type/Pages/Kids[{' '.join(kids)}]/Count {len(kids)}>>"
    out, at = "%PDF-1.4\n", []
    for n, o in enumerate(objs): at.append(len(out)); out += f"{n + 1} 0 obj{o}endobj\n"
    x = len(out)
    return (out + f"xref\n0 {len(objs) + 1}\n0000000000 65535 f \n" + "".join(f"{a:010} 00000 n \n" for a in at) + f"trailer<</Size {len(objs) + 1}/Root 1 0 R>>\nstartxref\n{x}\n%%EOF").encode("latin-1")


TOPICS = ["Parties", "The flat", "Term", "Rent", "Late rent", "Heating", "Water", "Electricity", "Internet", "Rubbish", "Stairs", "Bikes", "Balcony", "Noise", "Guests", "Subletting", "Keys", "Smoke alarms", "Windows", "Repairs", "Painting", "Drilling", "Deposit", "Insurance", "Visits by the owner",
          "Moving out", "Notice", "Handover", "Changes", "Signatures"]
FACT = {3: "The rent is 1,480 dollars a month, due on the third working day.", 4: "Rent that is ten days late costs a fee of 35 dollars.", 22: "The deposit is 3,150 dollars. It is paid back within 45 days after the handover.", 26: "Either side can end this agreement with 90 days notice, in writing."}
LEASE = [[f"{n + 1}. {t}", FACT.get(n, f"This part sets out what both sides agreed about {t.lower()}."), *[f"{n + 1}.{i} The tenant and the owner follow the house rules on {t.lower()}, and tell each other early when something changes." for i in range(1, 34)]] for n, t in enumerate(TOPICS)]
BOOK = "<title>Team handbook</title><h1>Team handbook</h1>" + "".join(f"<h2>Part {n}</h2><p>In part {n} we talk about how the team works together, week after week, and nothing else of note.</p>" +
       ("<p>The wifi password for guests changes on the 9th of every month.</p>" if n == 700 else "") for n in range(1, 1001))
STATUS = """<title>Orders today</title><h1>Orders today</h1><p id=t>Updated 2 minutes ago</p><ul id=l><li>Maya, desk lamp, packed</li><li>Theo, monitor arm, waiting for stock</li><li>Priya, standing mat, sent</li></ul><p>Total: <b id=n>412</b> dollars</p>"""
CANVAS = "<title>Installer</title><canvas id=c width=1000 height=560></canvas><script>const x=c.getContext('2d');x.fillStyle='#fff';x.fillRect(0,0,1000,560);x.fillStyle='#b00';x.font='34px Arial';x.fillText('Error 0x80070070',40,90);x.fillStyle='#111';x.font='26px Arial';x.fillText('Setup needs 12 GB on drive D. There are 3 GB free.',40,150)</script>"
CHART = "<title>Sales</title><h1>Sales this year</h1><p>Every bar is one month. The figures come from the shop's own till, and returns are already taken off.</p><p>The chart is made anew every night.</p><img id=i alt=Chart width=900 height=460><script>const c=document.createElement('canvas');c.width=900;c.height=460;const x=c.getContext('2d');x.fillStyle='#fff';x.fillRect(0,0,900,460);['Jan','Feb','Mar','Apr','May','Jun'].forEach((m,n)=>{const h=[90,120,150,200,380,210][n];x.fillStyle='#36c';x.fillRect(60+n*135,410-h,90,h);x.fillStyle='#111';x.font='22px Arial';x.fillText(m,80+n*135,440)});i.src=c.toDataURL()</script>"
LOG = "\r\n".join("[03111] ERROR EADDRINUSE: address already in use 0.0.0.0:5432 (held by postgres.exe, pid 9120)\r\n[03112] database container did not start, giving up" if i == 3111 else f"[{i:05}] step {i} ok, cache warm, {i * 7 % 97} files" for i in range(3112))

# What people wrote comes only half a second after somebody has scrolled to it, as under a video
VIDEO = """<title>Lighthouse film</title><h1>Lighthouse film</h1><p>A walk to the old lighthouse.</p><div style="height:2600px"></div><h2><span id=c>Comments</span></h2><div id=l style="height:900px"></div>
<script>new IntersectionObserver((x,o)=>{if(!x[0].isIntersecting)return;o.disconnect();setTimeout(()=>{c.textContent='214 Comments';l.innerHTML='<p>Maya: the fog horn at the end gave me goosebumps, and I have now watched this walk three times in a row.</p>'.repeat(3)},500)}).observe(c)</script>"""


class Web(http.server.BaseHTTPRequestHandler):
    def do_GET(s):
        kind = "application/pdf" if s.path.endswith(".pdf") else "text/html; charset=utf-8"
        b = PAGES.get(s.path, b"x"); b = b if isinstance(b, bytes) else b.encode()
        s.send_response(200); s.send_header("Content-Type", kind); s.send_header("Content-Length", str(len(b))); s.end_headers(); s.wfile.write(b)
    def log_message(s, *a): pass


PAGES = {"/lease.pdf": pdf(LEASE), "/book": BOOK, "/orders": STATUS, "/canvas": CANVAS, "/chart": CHART, "/video": VIDEO}
SIDE = []


def serve():
    web = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Web); threading.Thread(target=web.serve_forever, daemon=True).start()
    return f"http://127.0.0.1:{web.server_port}"


def window(hands, title, wait=20):
    end = time.time() + wait
    while time.time() < end:
        hit = next((x for x in hands.call("list_windows")["data"]["windows"] if title in (x.get("title") or "")), None)
        if hit: return hit
        time.sleep(.1)
    raise RuntimeError(f"no window called {title}")


def show(hands, title, **more):
    """A practice window: File= a log in a text box, Say= an error box."""
    SIDE.append(subprocess.Popen(["pwsh", "-NoProfile", "-STA", "-File", str(Path(__file__).with_name("log.ps1")), "-Title", title, *[x for k, v in more.items() for x in ("-" + k, str(v))]], creationflags=0x08000000))
    return window(hands, title)


def shut():
    for p in SIDE: p.kill()
