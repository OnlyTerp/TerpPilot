"""The bar's page alone, in a Chrome without a window, for somebody who has just installed it: one thing to try that is in the box already, and only afterwards what is still to be connected. Nothing is opened and nothing is heard.
    python lab/first_bar_test.py"""
import os, sys
import barmic_test as mic
from barmic_test import Bar, check, sync_playwright
CARD = dict(t="limited", on=True, text="Connect ChatGPT or Claude", sub="For longer tasks, now or later", fix="connect", owed=True)


def sent(b, **m): return [x for x in b.js("OUT") if all(x.get(k) == v for k, v in m.items())]
def new(chrome, voice="none", card=CARD, learned=0): b = Bar(chrome, learned).ready(voice).say(t="tip", text="open Notepad"); return b.say(**card) if card else b


def begins(chrome):
    b = new(chrome); b.p.wait_for_timeout(200)
    check("the first thing it says is what to try, not what is missing", b.seen() == ["Try \u201copen Notepad\u201d", "Click Type, then press Enter", "Type"], b.seen())
    b.js("$('main').click();1"); check("the words stand in the box, marked", b.wait("$('box').value==='open Notepad'&&$('box').selectionEnd-$('box').selectionStart===12"), b.js("$('box').value"))
    b.p.wait_for_timeout(100); b.p.keyboard.press("Enter"); check("so Enter is enough", b.wait("OUT.some(m=>m.t==='type'&&m.text==='open Notepad')"), b.js("OUT"))
    b = new(chrome); b.js("$('main').click();1"); b.wait("$('box').value"); b.p.wait_for_timeout(100); b.p.keyboard.type("open paint"); check("whoever writes something else has only that in the box", b.js("$('box').value") == "open paint", b.js("$('box').value"))
    b.p.keyboard.press("Enter"); check("  and it is sent as he wrote it", len(sent(b, t="type", text="open paint")) == 1, b.js("OUT"))
    b = new(chrome); b.js("$('main').click();1"); b.wait("$('box').value"); b.p.wait_for_timeout(100); b.p.keyboard.press("Escape"); b.p.wait_for_timeout(200); check("Escape sends nothing and leaves nothing behind", not sent(b, t="type") and b.js("$('box').value") == "", b.js("OUT"))
    b = new(chrome, learned=3, card=None); b.js("$('main').click();1"); b.p.wait_for_timeout(200); check("somebody who knows it has an empty box", b.js("$('box').value") == "")
    check("no error on the page", not b.wrong, b.wrong)


def afterwards(chrome):
    b = new(chrome); b.say(t="job", text="open Notepad").say(t="learned", n=1).say(t="result", status="done", text="Done: opened Notepad", ms=300); check("it worked: that is said first", b.seen()[0] == "Opened Notepad", b.seen())
    b.say(t="tip", text="make me a small game"); b.later(9); check("  then one whole job, before anything is to be connected", b.seen() == ["Try \u201cmake me a small game\u201d", "Click Type, then press Enter", "Type"], b.seen())
    b.js("$('main').click();1"); check("  its words stand in the box too", b.wait("$('box').value==='make me a small game'"), b.js("$('box').value")); b.js("write(false);1")
    b.say(t="mode", to="practice"); b.js("$('main').click();1"); b.p.wait_for_timeout(200); check("  in practice the box is empty: there he writes himself", b.js("typing&&$('box').value") == "", b.js("$('box').value")); b.js("write(false);1"); b.say(t="mode", to="")
    b.say(t="job", text="make me a small game").say(t="learned", n=2).say(t="result", status="done", text="Done", ms=300)
    b.later(9); check("  that worked too: now it offers to connect something", b.seen() == ["Connect ChatGPT or Claude", "For longer tasks, now or later", "Connect"], b.seen()); check("  and all of it can be read", b.whole(), b.seen())
    b.js("$('main').click();1"); check("  the button opens the page for that, and signs nobody in", sent(b, t="panel", page="settings/brain") and not sent(b, t="signin"), b.js("OUT"))
    b.js("shown-=40000;1"); b.later(9); check("  left alone it goes away again, and what to try next is back", b.seen()[2] == "Type" and "Connect" not in b.seen()[0], b.seen())
    b.say(t="job", text="write a poem").say(t="result", status="error", text="That needs something that thinks for me.", ms=5); check("a request that needs it brings the button back", b.seen()[2] == "Connect", b.seen())
    b.say(t="limited", on=False, text="Everything works again", sub="", fix=""); b.later(9); check("connected: nothing asks for it any more", b.seen()[2] == "Type", b.seen()); check("no error on the page", not b.wrong, b.wrong)


def playing(chrome):
    """The small game is open: what to try next is a change of it, before anything is to be connected. While he plays the bar is small and says nothing."""
    b = new(chrome, learned=1); b.say(t="job", text="make me a small game").say(t="learned", n=2).say(t="result", status="answer", text="Here is your game. Press Space or click to play.", ms=300)
    b.say(t="tip", text="make the stars faster", first=True); b.p.wait_for_timeout(200); tall = b.js("$('cap').offsetHeight"); check("the answer stands there first", "Here is your game" in b.seen()[0], b.seen())
    b.say(t="game", on=True); b.p.wait_for_timeout(700); check("he plays: it is small at once, by itself", b.seen()[0] == "Terp" and b.js("$('cap').offsetHeight") < tall and b.js("$('cap').offsetHeight") <= 60, (b.seen(), tall, b.js("$('cap').offsetHeight")))
    check("  and the keyboard stays in the game", not b.js("document.activeElement===$('box')||typing"), b.js("document.activeElement.id"))
    b.say(t="tip", text="make the stars faster", first=True); b.later(9); check("  no suggestion comes in between", b.seen()[0] == "Terp", b.seen())
    b.say(t="game", on=False); b.p.wait_for_timeout(300); check("he stops: now it says what to try, and does not ask to be connected", b.seen() == ["Try \u201cmake the stars faster\u201d", "Click Type, then press Enter", "Type"], b.seen())
    b.js("$('main').click();1"); check("  its words stand in the box", b.wait("$('box').value==='make the stars faster'"), b.js("$('box').value")); b.js("write(false);1")
    b.say(t="hold", of="q", what="Change small-game", item="", who=""); b.say(t="game", on=True); b.p.wait_for_timeout(200); check("a question stays, also while he plays", b.js("holding"), b.seen()); b.say(t="held", yes=False)
    b.say(t="game", on=False).say(t="tip", text="let me practise"); b.later(9); check("the game is changed or closed: now it offers to connect", b.seen()[2] == "Connect", b.seen()); check("no error on the page", not b.wrong, b.wrong)


def others(chrome):
    sign = dict(t="limited", on=True, text="Sign in to ChatGPT", sub="For longer tasks, now or later", fix="chatgpt", owed=True)
    b = new(chrome, card=sign); check("not signed in: something works first all the same", b.seen()[2] == "Type" and "open Notepad" in b.seen()[0], b.seen())
    b.say(t="job", text="open Notepad").say(t="learned", n=1).say(t="result", status="done", text="Done: opened Notepad", ms=300).say(t="tip", text="make me a small game"); b.later(9); check("  then one whole job, which needs no sign-in either", "small game" in b.seen()[0], b.seen())
    b.say(t="job", text="make me a small game").say(t="learned", n=2).say(t="result", status="done", text="Done", ms=300); b.later(9); check("  then the sign-in", b.seen()[::2] == ["Sign in to ChatGPT", "Sign in"], b.seen()); b.js("shown-=40000;1"); b.later(9); check("  he chose that plan, so it stays there", b.seen()[2] == "Sign in", b.seen())
    b.js("$('main').click();1"); check("  the button signs in", sent(b, t="signin", who="chatgpt"), b.js("OUT")); b.say(**dict(sign, sub="Finish it in its window or your browser", doing=True)); check("  and it says where that goes on", "browser" in b.seen()[1], b.seen())
    b = new(chrome, card=sign, learned=3); check("somebody who has used it before and was signed out sees that at once", b.seen()[::2] == ["Sign in to ChatGPT", "Sign in"], b.seen())
    b = new(chrome, card=dict(t="limited", on=True, text="No connection to Claude", sub="Short commands work, the rest when it is back", fix="", owed=False)); check("no internet is no matter of connecting: said at once, as before", "No connection" in b.seen()[0], b.seen())
    b = new(chrome, voice="local", card=None); b.js("navigator.mediaDevices.enumerateDevices=async()=>[];plugged(true);1"); b.p.wait_for_timeout(200); b.say(t="write"); b.p.wait_for_timeout(200); check("who opens the box to type hears nothing of a microphone", "icrophone" not in b.js("$('told').innerText"), b.js("$('told').innerText"))
    b.js("write(false);$('main').click();1"); b.p.wait_for_timeout(300); check("  nor who clicks the button that says Type", b.js("typing") and "icrophone" not in b.js("$('told').innerText"), b.js("$('told').innerText"))
    b.js("write(false);1"); b.say(t="toggle"); b.p.wait_for_timeout(300); check("  who wanted to talk does", "No microphone found" in b.js("$('told').innerText"), b.js("$('told').innerText"))


def offered(chrome):
    """A question that nobody asked for never stands between him and the box: what he writes then would go into the window in front."""
    card = dict(t="hold", of="o1", what="Editor: \u201cGo to line 42\u201d. Switch it on?", item="", who="", offer=True)
    b = new(chrome, card=None); b.say(**card); b.p.wait_for_timeout(150); check("an offer stands there, with one question mark", b.js("holding") and b.js("text[0]").endswith("on?") and "??" not in b.js("text[0]"), b.js("text[0]"))
    b.say(t="write"); b.p.wait_for_timeout(200); check("the key to write puts it away and opens the box", b.js("!holding&&typing&&document.activeElement===$('box')") and sent(b, t="later", of="o1") and not sent(b, t="answer"), b.js("OUT"))
    b.say(t="held", yes=False); b.p.keyboard.type("speed to 17"); check("  what he writes stands in it", b.js("$('box').value") == "speed to 17", b.js("$('box').value"))
    b.say(**dict(card, of="o2")); b.p.wait_for_timeout(150); b.p.keyboard.type(", limit 40"); check("one that comes while he writes does not take the box from him", b.js("$('box').value") == "speed to 17, limit 40" and not b.js("holding") and sent(b, t="later", of="o2"), b.js("OUT"))
    b = new(chrome, card=None); b.say(t="hold", of="q", what="Delete a.txt", item="", who=""); b.p.wait_for_timeout(150); b.say(t="write"); b.p.wait_for_timeout(200)
    check("a question about his own request stays, and the key only takes him to it", b.js("holding&&!typing") and not sent(b, t="later"), b.js("OUT")); check("no error on the page", not b.wrong, b.wrong)


if __name__ == "__main__":
    with sync_playwright() as p:
        exe = os.environ.get("TERPPILOT_CHROMIUM"); chrome = p.chromium.launch(**(dict(executable_path=exe) if exe else dict(channel="chrome")), headless=True)
        for do in begins, afterwards, playing, others, offered: do(chrome)
        chrome.close()
    print(f"{mic.good} of {mic.good + mic.bad}"); sys.exit(bool(mic.bad))
