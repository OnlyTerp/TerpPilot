"""Settings and Agents in the real panel page, in a headless browser: can he find how to call it without a key, and does the page say what is on this PC?

No window, microphone, provider or user configuration: a pretend session, and what the page sends goes through the real Server.asks.
"""
from here import LAB, ROOT, SCRATCH

import asyncio
import os
import secrets
import sys
import tempfile
import threading
from pathlib import Path
from types import SimpleNamespace

sys.path[:0] = [ROOT, LAB]
sys.stdout.reconfigure(encoding="utf-8")

from aiohttp import web
from playwright.async_api import async_playwright, expect

import addressed
import app
import choices

good = bad = 0


def check(name, ok, seen=""):
    global good, bad
    good, bad = good + bool(ok), bad + (not ok)
    print("PASS" if ok else "FAIL", name, "" if ok else f"| {seen!r}"[:700], flush=True)


def server(root):
    s = object.__new__(app.Server)
    s.data, s.key, s.others, s.latest = root, secrets.token_hex(8), {}, {}
    s.settings = dict(agents=False, wake=False, phrase="Hey Terp", silent=False, record=True)
    s.program, s.closed, s.keys, s.holds, s.other_ears = None, threading.Event(), {}, None, lambda: False
    s.session = SimpleNamespace(host=SimpleNamespace(addons={}, clicked=lambda d: None), state="idle", ask_plan=lambda n: None)
    s.pushed = []
    s.push = lambda **m: s.pushed.append(m)

    def keep(**new):
        s.settings.update(new)
        asyncio.run_coroutine_threadsafe(s.to_panels(dict(t="settings", **s.current_settings())), s.loop)
    s.set, s.saw, s.choices = keep, lambda m: None, SimpleNamespace(asked=lambda d: None)
    return s


async def settings(page, s, url):
    sets = page.locator(".page > .set:visible")
    phrase = page.locator(".page > .set", has=page.get_by_text("Start with a phrase", exact=True))
    find = page.get_by_label("Find a setting")
    await page.goto(f"{url}#settings")
    await expect(phrase).to_be_visible()
    for words in "wake", "wake word", "hey hermes", "Hey Terp", "hands-free", "hands free", "handsfree", "always on", "listen", "without a key", "voice activation":
        await find.fill(words)
        check(f"searching for {words!r} finds the switch", await phrase.is_visible(), await sets.all_inner_texts())
    startup = page.locator(".page > .set", has=page.get_by_text("Start with Windows", exact=True))
    for words in "startup", "autostart", "start with windows", "boot", "sign in":
        await find.fill(words)
        check(f"searching for {words!r} finds starting with Windows", await startup.is_visible(), await sets.all_inner_texts())
    await find.fill("")
    check("it is off, and says for whom it is", await startup.get_by_role("switch").get_attribute("aria-checked") == "false" and "for you alone" in await startup.inner_text())
    text = await phrase.inner_text()
    check("the switch names every phrase that works", all(f"\u201c{x}\u201d" in text for x in ("Hey Terp", *addressed.WAKES)), text)
    check("  and says that the microphone stays open", "microphone is then open all the time" in text, text)
    switch = phrase.get_by_role("switch", name="Start with a phrase")
    check("it is off until he switches it on", await switch.get_attribute("aria-checked") == "false")
    await switch.press("Space")
    await expect(switch).to_have_attribute("aria-checked", "true")
    notes = [m["text"] for m in s.pushed if m["t"] == "note"]
    check("switched on: the bar says once what to say, by the exact words", len(notes) == 1 and all(x in notes[0] for x in ("Hey Terp", *addressed.WAKES)), notes)
    await switch.press("Space")
    await expect(switch).to_have_attribute("aria-checked", "false")
    check("switched off again: nothing more is said", len([m for m in s.pushed if m["t"] == "note"]) == 1, s.pushed)
    s.settings["phrase"] = "Hello Pilot"
    await s.to_panels(dict(t="settings", **s.current_settings()))
    await expect(phrase).to_contain_text("\u201cHello Pilot\u201d")
    check("his own phrase stands there in place of the usual one", "\u201cHey Terp\u201d" not in await phrase.inner_text())
    await page.goto("about:blank")
    await page.goto(f"{url}#settings/phrase")
    await expect(switch).to_be_focused()
    check("the bar's button leads straight to the switch", True)


async def agents(page, s, url):
    apps = [dict(app="Codex", ok=False, why="CLI not found (set CODEX_EXE or install Codex)", agents=[]), dict(app="Tern", ok=False, why="Tern is not on this PC", agents=[]),
            dict(app="OMP", ok=True, why="", agents=[]), dict(app="T3 Code", ok=False, why="T3 Code is not open", agents=[]), dict(app="Antigravity", ok=False, why="Antigravity is not open", agents=[])]
    asked = []
    s.choices = SimpleNamespace(asked=asked.append)
    row = lambda app: page.locator(f".link[data-app={app}]")

    async def show(**here):
        s.latest["agent", "list"] = m = dict(t="agent", do="list", apps=apps, **here)
        await s.to_panels(m)
        await page.wait_for_timeout(200)
    s.latest["agent", "list"] = dict(t="agent", do="list", apps=apps, here=dict(codex=False, tern=False, hermes=False, omp=True, t3=False))
    s.settings["wake"] = False
    await page.goto("about:blank")
    await page.goto(f"{url}#agents")
    await page.get_by_text("Antigravity is not open").wait_for()          # the list has come
    for app, there in ("hermes", False), ("t3", False), ("omp", True):
        text = await row(app).inner_text()
        check(f"{app}: {'here, with what to say' if there else 'not here, and it says so'}", ("Not found on this PC" in text) != there and ("Say \u201cHey" in text) == there, text)
    check("nothing to manage in an app that is not here", await page.get_by_role("button", name="Manage tools").count() == 0)
    await page.get_by_role("button", name="Get it, Hermes Agent").click()
    await page.wait_for_timeout(150)
    check("Get it opens the maker's page, by a name from the list and not by an address", dict(t="choose", do="open", id="hermes") in asked and choices.PLACES["hermes"] == "https://hermesagent.com", asked)
    body = await page.locator("#main").inner_text()
    check("no developer's words about Codex", "CODEX_EXE" not in body and "CLI" not in body and "Not found on this PC: Codex, Tern." in body, body[-500:])
    check("  and an app that is only closed stays closed, not missing", "Antigravity is not open" in body, body[-500:])
    if shots := os.environ.get("TERPPILOT_SHOTS"):
        await page.screenshot(path=str(Path(shots) / "panel-agents-none.png"))
    await show(here=dict(hermes=True, t3=True, omp=True, codex=True, tern=True))
    texts = [await row(a).inner_text() for a in ("hermes", "t3", "omp")]
    check("all here: each with the words that call it", [addressed.wake_target(t.split("\u201c")[1]) for t in texts] == ["hermes", "t3", "omp"], texts)
    check("  and its tools", await page.get_by_role("button", name="Manage tools").count() == 2)
    await show()
    check("nobody knows: nothing is claimed", "Not found" not in await page.locator("#main").inner_text())
    link = page.get_by_role("button", name="switch on Start with a phrase")
    check("while it does not listen between calls, it says so and leads to the switch", await link.is_visible())
    await link.click()
    await expect(page.get_by_role("switch", name="Start with a phrase")).to_be_focused()
    s.settings["wake"] = True
    await s.to_panels(dict(t="settings", **s.current_settings()))
    await page.goto(f"{url}#agents")
    await expect(page.get_by_text("Start with a phrase is on, so you can say these between calls as well.")).to_be_visible()
    check("  switched on: it says that instead", await link.count() == 0)


async def main(root):
    s = server(root)
    s.loop = asyncio.get_running_loop()
    site = web.Application()
    site.add_routes([web.get("/panel", s.page), web.get("/live", s.live)])
    runner = web.AppRunner(site)
    await runner.setup()
    await web.TCPSite(runner, "127.0.0.1", 0).start()
    s.port = runner.addresses[0][1]
    async with async_playwright() as play:
        exe = os.environ.get("TERPPILOT_CHROMIUM") or play.chromium.executable_path
        browser = await play.chromium.launch(headless=True, **(dict(executable_path=exe) if Path(exe).is_file() else dict(channel="chrome")))
        page = await browser.new_page(reduced_motion="reduce", viewport=dict(width=900, height=675))
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.set_default_timeout(9000)
        try:
            for part in PARTS:
                await part(page, s, f"http://127.0.0.1:{s.port}/panel?k={s.key}")
                if shots := os.environ.get("TERPPILOT_SHOTS"):
                    await page.screenshot(path=str(Path(shots) / f"panel-{part.__name__}.png"), full_page=True)
            check("nothing went wrong in the page", not errors, errors)
        finally:
            await browser.close()
            await runner.cleanup()


PARTS = [settings, agents]
if __name__ == "__main__":
    with tempfile.TemporaryDirectory(dir=SCRATCH) as folder:
        asyncio.run(main(Path(folder)))
    print(f"{good}/{good + bad}")
    sys.exit(bad > 0)
