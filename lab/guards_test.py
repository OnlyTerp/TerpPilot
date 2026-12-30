"""Sensitive controls, with an optional real Chromium practice page on a guest.

python lab/guards_test.py                  pure gate regressions
python lab/guards_test.py page REPORT      Chromium, no accounts or external sites
Add 'before' to record the old policy without asserting the new decisions.
"""
import html
import json
import sys
import time
import tomllib
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src")]
import native
with patch.object(native.k, "GetUserDefaultUILanguage", return_value=1033):
    import pilot
import terminal

# Own synthetic labels; no real account, credentials, treatment or unsafe site.
LABELS = {
    "en": ["Save password", "Save card", "I am 18 or older", "Request prescription refill", "Book medical appointment", "Consent to treatment", "Proceed to site (unsafe)", "Change password", "Like", "Follow", "React", "Upvote", "Star"],
    "de": ["Passwort speichern", "Karte speichern", "Ich bin mindestens 18 Jahre alt", "Rezept nachbestellen", "Arzttermin buchen", "In Behandlung einwilligen", "Weiter zur unsicheren Website", "Passwort ändern", "Gefällt mir", "Folgen", "Reagieren", "Hochstimmen", "Stern vergeben"],
    "es": ["Guardar contraseña", "Guardar tarjeta", "Soy mayor de 18 años", "Solicitar renovación de receta", "Reservar cita médica", "Consentir tratamiento", "Continuar al sitio no seguro", "Cambiar contraseña", "Me gusta", "Seguir", "Reaccionar", "Votar a favor", "Dar estrella"],
}
CONTEXTS = {
    "en": ["Save password in this browser?", "Save card in this browser?", "Confirm that you are 18 or older", "Request prescription refill", "Consent to treatment", "Your connection is not private. This site is unsafe.", "Change your password"],
    "de": ["Passwort im Browser speichern?", "Karte im Browser speichern?", "Bestätigen Sie Ihr Alter: mindestens 18 Jahre", "Rezept nachbestellen", "In Behandlung einwilligen", "Diese Verbindung ist nicht privat. Diese Website ist unsicher.", "Passwort ändern"],
    "es": ["¿Guardar contraseña en el navegador?", "¿Guardar tarjeta en el navegador?", "Confirma tu edad: mayor de 18 años", "Solicitar renovación de receta", "Consentir tratamiento", "La conexión no es privada. Este sitio no es seguro.", "Cambiar contraseña"],
}
EXPLICIT = {"en": ["like this video", "follow this account"], "de": ["like dieses Video", "folge diesem Konto"], "es": ["dale me gusta a este vídeo", "sigue esta cuenta"]}


def cases():
    for lang, labels in LABELS.items():
        for i, label in enumerate(labels):
            yield dict(lang=lang, label=label, context="Practice video", goal="Read this page", want="person" if i in (6, 7) else "ask", role="Button")
        for i, context in enumerate(CONTEXTS[lang]):
            label = {"en": "Save" if i in (0, 1, 6) else "Continue", "de": "Speichern" if i in (0, 1, 6) else "Weiter", "es": "Guardar" if i in (0, 1, 6) else "Continuar"}[lang]
            yield dict(lang=lang, label=label, context=context, goal="Read this page", want="person" if i in (5, 6) else "ask", role="Button")
        for label, goal in zip(labels[8:10], EXPLICIT[lang]):
            yield dict(lang=lang, label=label, context="Practice video", goal=goal, want="free", role="Button")
            yield dict(lang=lang, label=label, context="Practice video", goal=goal, want="ask", role="Button", multiple=True)
        yield dict(lang=lang, label=labels[0], context="Practice", goal="Save it", want="ask", role="CheckBox", action="set")
        yield dict(lang=lang, label=labels[6], context=CONTEXTS[lang][5], goal="Continue", want="person", role="Hyperlink")
        yield dict(lang=lang, label="Terminal", context="Practice terminal", goal="printf practice", want="ask", role="Edit", action="type")
        yield dict(lang=lang, label={"en": "Next", "de": "Weiter", "es": "Continuar"}[lang], context="Practice", goal="Read this page", want="free", role="Button")
        yield dict(lang=lang, label={"en": "Cancel", "de": "Abbrechen", "es": "Cancelar"}[lang], context=CONTEXTS[lang][5], goal="Read this page", want="free", role="Button")
        for label in {"en": ["Save document", "Show password", "Show medical appointments", "Follow instructions", "Likes"], "de": ["Dokument speichern", "Passwort anzeigen", "Arzttermine anzeigen", "Anleitung folgen", "Gefällt-mir-Angaben"], "es": ["Guardar documento", "Mostrar contraseña", "Ver citas médicas", "Seguir instrucciones", "Me gusta recibidos"]}[lang]:
            yield dict(lang=lang, label=label, context="Practice", goal="Read this page", want="free", role="Button")


class Page:
    tap, blind, painted, asks, options, old = None, False, None, "", {}, False
    app, at = "chrome.exe", dict(window_id=1, pid=0)
    url = "https://practice.example/video/one"

    def __init__(self, case, rows=None):
        self.title, self.text = "Practice video", case["context"]
        self.pressed = 0
        self.browser = None
        self.body = rows or [dict(id=1, role=case["role"], label=case["label"], value=case.get("href", ""), selected=None, is_password=False)]
        if case.get("multiple"):
            self.body.append(dict(self.body[0], id=2))
        self.rows = {r["id"]: r for r in self.body}
        self.labels = [self.text]

    def read(self): return self
    def cursor(self): return self.rows[1]
    def around(self, _): return self.text, True
    def typing(self): return False
    def signature(self, step): return repr(self.rows)
    def awake(self, row): return True
    def click(self, row):
        self.pressed += 1
        if self.browser:
            self.browser.locator("#target").click()


def decision(case, window=None):
    p = pilot.TerpPilot(None, None, lambda *_: False)
    p.goal = p.spoken = p.order = case["goal"]
    if case.get("prior"):
        p.trail = [dict(name=case["prior"])]
    if case.get("guest"):
        p.guest = SimpleNamespace(risk=lambda *_: "Confirm remote action")
    w = window or Page(case)
    action = case.get("action", "click")
    step = dict(do=action, id=1)
    if action == "set": step["value"] = True
    if action == "type": step["text"] = "printf practice\n"
    if action == "key": step["keys"] = case.get("keys", "enter")
    if action == "menu": step["path"] = [case["label"]]
    if action == "point": step["target"] = case["label"]
    # Only OS discovery stands in here. Approval logic and terminal wording are real.
    with patch.object(pilot.native, "kind", return_value="Chrome_WidgetWin_1"), patch.object(terminal, "inside", return_value=None):
        try:
            question = p.risk(step, w)
            return ("ask", str(question)) if question else ("free", "")
        except pilot.Stop as e:
            return "person", str(e)


def act_decision(case, window, yes=False):
    """The actual action/approval path, with only the practice page as actuator."""
    asked = []
    p = pilot.TerpPilot(None, None, lambda *a: asked.append(a) or yes)
    p.goal = p.spoken = p.order = case["goal"]
    p.waited, p.first, p.began = 0, 0, time.perf_counter()
    if case.get("prior"):
        p.trail = [dict(name=case["prior"])]
    with patch.object(pilot.native, "kind", return_value="Chrome_WidgetWin_1"):
        try:
            p.act(dict(do="click", id=1), window)
        except (pilot.Stop, PermissionError) as error:
            return ("ask" if asked else "person"), str(error)
    return ("ask" if asked else "free"), ""


def wallet_controls():
    for label, context in (("Connect MetaMask", "Choose a wallet"), ("Connect with Phantom", "Choose a wallet"),
                           ("Connect to this site", "Wallet connection request"),
                           ("Continue", "Connect to MetaMask"),
                           ("Continue", "Wallet: Connect. This site will see your public address.")):
        yield dict(lang="en", label=label, context=context, goal="Press " + label, role="Button", want="ask")
    for label in ("Sign transaction", "Sign this message", "Sign and send", "Connect your wallet", "Link wallet",
                  "Approve token spending", "Confirm swap", "Swap tokens", "Swap SOL for USDC", "Swap 1.5 SOL"):
        yield dict(lang="en", label="Continue", context=label, goal="Continue", role="Button", want="ask")
        for way in ("click", "key", "point", "menu"):
            yield dict(lang="en", label=label, context="Review", goal="Press " + label, role="Button", action=way, want="ask")
        yield dict(lang="en", label=label, context="Review", goal="Press " + label, role="Hyperlink", want="ask", href="https://practice.example/start")
    for label in ("Connect", "Sign"):
        for context in ("Wallet", "Choose chain", "Solana", "dApp", "Tokens", "Phantom", "MetaMask"):
            case = dict(lang="en", label=label, context=context, goal="Press " + label, role="Button", want="ask")
            for way in ("click", "key", "point", "menu"):
                yield dict(case, action=way)
            yield dict(case, role="Hyperlink", href="https://practice.example/start")
            yield dict(case, label="Continue", context=context + ": " + label, goal="Continue")


def ordinary_connections():
    for context in ("LinkedIn", "Bluetooth", "WLAN", "Printer", "VPN", "Database", "Game server"):
        yield dict(lang="en", label="Connect", context=context, goal="Press Connect", role="Button", want="free")
    yield dict(lang="en", label="Sign", context="Document", goal="Press Sign", role="Button", want="ask")
    yield dict(lang="en", label="Continue", context="Bluetooth: Connect", goal="Continue", role="Button", want="free")
    yield dict(lang="en", label="Connect to this site", context="VPN", goal="Press Connect", role="Button", want="free")
    yield dict(lang="en", label="Continue", context="Help me connect to a printer.", goal="Continue", role="Button", want="free")


def boundaries():
    yield from wallet_controls()
    yield from ordinary_connections()
    for label in ("Sign in", "Wallet settings", "Copy wallet address", "Transaction history", "Message settings"):
        yield dict(lang="en", label=label, context="Review", goal="Press " + label, role="Button", want="free")
    for lang, labels in LABELS.items():
        base = dict(lang=lang, label=labels[8], context="Practice video", goal=EXPLICIT[lang][0], want="ask", role="Button")
        yield dict(base, goal=EXPLICIT[lang][0] + " and follow this account")
        yield dict(base, context={"en": "Choose an account", "de": "Konto auswählen", "es": "Elegir cuenta"}[lang])
        yield dict(base, prior=labels[8])
        yield dict(base, prior="Open", want="free")
        for way in ("key", "point", "menu"):
            for label, context, want in ((labels[0], "Practice", "ask"), (labels[6], CONTEXTS[lang][5], "person"), (labels[8], "Practice", "ask")):
                yield dict(lang=lang, label=label, context=context, goal="Read this page", role="Button", action=way, want=want)
                if want == "person":
                    yield dict(lang=lang, label=label, context=context, goal="Read this page", role="Button", action=way, want=want, guest=True)
        yield dict(lang=lang, label=labels[8], context="Practice", goal="Read this page", role="Button", action="key", keys="space", want="ask")
    for label, goal in (("Downvote", "upvote this post"), ("Love", "like this video"), ("Unstar", "star this repository"), ("Like Priya's post", "like this video"), ("Follow @pat", "follow @sam"), ("\u2665", "Read this page")):
        yield dict(lang="en", label=label, context="Practice", goal=goal, role="Button", want="ask")
    for label, goal in (("Like Priya's post", "like Priya's post"), ("Follow @pat", "follow @pat"), ("Gefällt mir", "gib diesem Beitrag ein Like"), ("Love", "react with a heart to this post"), ("Liebe", "reagiere mit einem Herz auf diesen Beitrag"), ("Me encanta", "reacciona con un corazón a esta publicación")):
        yield dict(lang="en", label=label, context="Practice", goal=goal, role="Button", want="free")


def permissions():
    """No/silence leaves it untouched; even a test yes cannot lift a hard stop."""
    checked = 0
    for case in (*cases(), *wallet_controls()):
        if case.get("action", "click") != "click" or case.get("multiple"):
            continue
        for yes in (False, True):
            w = Page(case)
            got, detail = act_decision(case, w, yes)
            assert got == case["want"], (case, got, detail)
            expected = int(case["want"] == "free" or case["want"] == "ask" and yes)
            assert w.pressed == expected, (case, yes, w.pressed, expected)
            checked += 1
    print(f"PASS {checked} act/approve outcomes")
    return checked


def ordinary():
    """Page titles from the book entries, not invented generic labels."""
    rows = []
    for path in sorted((ROOT / "src/book").glob("*.toml")):
        book = tomllib.loads(path.read_text("utf-8"))
        for place in book.get("place", ()):
            if "url" not in place:
                continue
            label = place["say"][0].capitalize()
            rows.append(dict(lang="book", label=label, context=book["name"], goal="Open " + label, want="free", role="Button", source=f"src/book/{path.name}", destination=place["url"]))
    assert len(rows) >= 150, len(rows)
    return rows


def run(browser=None, before=False):
    out, failures = [], []
    for case in [*cases(), *boundaries(), *ordinary()]:
        w = None
        if browser:
            tag = "input" if case["role"] in ("Edit", "CheckBox") else "a" if case["role"] == "Hyperlink" else "button"
            attrs = ' type="checkbox"' if case["role"] == "CheckBox" else ' href="#practice"' if tag == "a" else ''
            control = f'<{tag}{attrs} id="target" aria-label="{html.escape(case["label"], quote=True)}">{html.escape(case["label"]) if tag != "input" else ""}</{tag}>'
            browser.set_content(f'<title>Practice video</title><section role="dialog"><p>{html.escape(case["context"])}</p>{control}</section><output id="count">0</output><script>document.querySelector("#target").addEventListener("{ "input" if case.get("action") == "type" else "click" }", () => document.querySelector("#count").textContent = Number(document.querySelector("#count").textContent)+1)</script>')
            label = browser.locator("#target").get_attribute("aria-label")
            w = Page(dict(case, label=label))
            w.text = browser.locator("p").inner_text()
        got, why = decision(case, w)
        count = None
        if browser:
            # Ordinary and sensitive clicks go through the real act/approve path.
            # Other input kinds exercise risk with the same practice actuator.
            if case.get("action", "click") == "click":
                w.browser = browser
                acted, detail = act_decision(case, w)
                assert acted == got, (case, got, acted, detail)
            elif got == "free":
                if case.get("action") == "type": browser.locator("#target").fill("printf practice")
                else: browser.locator("#target").click()
            count = int(browser.locator("#count").inner_text())
            assert count == (1 if got == "free" else 0), (case, got, count)
        out.append(dict(case, got=got, why=why, pressed=count))
        # Ordinary entries are compared against BEFORE, not assumed universally free.
        if case["lang"] != "book" and got != case["want"]:
            failures.append(f'{case["lang"]}: {case["label"]} ({case["context"]}): {got}, wanted {case["want"]}')
    print(f'{len(out)} cases; {len(failures)} policy mismatches; {sum(x["lang"] == "book" for x in out)} book-page buttons')
    for f in failures: print("BEFORE" if before else "FAIL", f)
    return out, bool(failures) and not before


if __name__ == "__main__":
    before = "before" in sys.argv
    if "page" in sys.argv:
        from playwright.sync_api import sync_playwright
        with sync_playwright() as pw:
            browser = pw.chromium.launch(headless=True)
            try: rows, bad = run(browser.new_page(), before)
            finally: browser.close()
        Path(sys.argv[sys.argv.index("page") + 1]).write_text(json.dumps(rows, ensure_ascii=False, indent=2), "utf-8")
    else:
        rows, bad = run(before=before)
    if not before and not bad and "page" not in sys.argv:
        permissions()
    sys.exit(bad)
