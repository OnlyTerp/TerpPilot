"""Which built-in parts press or type in a window by themselves, past pilot.act, and who asked the user before they do. No model, no window: it only reads src/.

    python lab/handsgate_test.py            the check
    python lab/handsgate_test.py list       every such call that it sees, with its line

A step normally goes through pilot.act, and there risk() and pressing() decide what needs his yes. An add-on from others cannot get around that: extras.needs() refuses it.
A part in src/ can, and most have a good reason. So each function that does it stands in REVIEWED with that reason, written down by somebody who followed it back to who asks.

It is a tripwire and no proof. It goes by names, so this gets past it: a window under a name that is not in WINDOWS, a method taken out of it first (tap = window.tap, getattr), strokes.py's Pen,
messages sent to a window straight through Windows, COM's SetValue, an Invoke hidden behind a different name, and a second press in a function that is listed already. That a function is listed says that it was read once, not that it is still right.
"""
from here import LAB, ROOT          # noqa: F401
import ast, sys
from pathlib import Path
TOP = Path(__file__).resolve().parents[1]; SRC = TOP / "src" if (TOP / "src").is_dir() else TOP          # in the public copy the program is in src/
sys.stdout.reconfigure(encoding="utf-8")

WINDOWS = {"window", "page", "side", "w", "x", "current", "here", "spot", "native"}          # what the parts call a window, also as self.window; and native.press
GIVES = {"at", "current", "front_of", "go", "open"}                                          # desk.at(...).click(...): these hand one out
VIA = {"visits", "hit", "type", "into"}                                                        # helpers that press in the window they are handed: visits(window, url, still). Whoever calls one of them stands in the list as well
TOOLS = {"click", "double_click", "right_click", "set_value", "type_text", "press_key", "hotkey", "drag"}       # hands.call("click", ...), the way under all of it
SKIP = {"pilot": "it is the one that asks", "page": "it is the hands on a page", "hands": "the hands", "desktop": "hands out the windows", "jab": "the hands in Java's windows, called where hands.call is"}

ASKED = "pilot.act has asked: it is only reached from there, by pilot.knob, after risk()"
FORM = "part of page.set: pilot.act asks before it, and any other part that calls it is in this list"
OWN = "its own tab and the browser's bar"
# "module.function": who asks, or why nobody has to. OPEN means: it can press something that needs a yes, and nobody asks. That is a fault to mend, not a reason.
REVIEWED = {
    "storedraft.save": "host.approve covers every staged file and the description. Re-read the same draft before each change. Never clicks Publish.",
    "deskwork.office": "only a normal close of the saved document; Ctrl+S goes through risk. Only the same program's keep-current-format button, never an overwrite or discard",
    "codewindow.Editor.key": "pilot.risk, then only the same focused VS Code buffer and a verified selection. No terminal or Enter.",
    "codewindow.unhinted": "harmless: escape while the keyboard is in the list of suggestions of the same editor, which puts only that list away",
    "codewindow.Editor.write": "whole lines or all of the file, called by exchange() after pilot.risk and his yes to the diff; what is marked was copied and is exactly what goes",
    "codeput.put.key": "the keys around one paste into the code box, for a type step that pilot.act has already asked about: copy, paste, undo, redo and arrows, never Enter",
    "termline.one": "one line of a type step in the terminal of VS Code that pilot.act has already asked about. It has no Enter in it",
    "termline.enter": "Enter in the terminal of VS Code: a key or type step that pilot.act has already asked about, and only while the line that was typed and seen still stands there",
    "codewindow.Editor.go": "Go to Line in VS Code: digits and Enter only while its own box holds a colon and just these digits, then the line number is read back",
    "across.Across.glimpse": "harmless: brings up a tab to read it, and then the one he had",
    "across.Across.write": "asks in Across.fill, by risk() and approve(), for formulas and addresses. Cells only, left with tab, never with enter",
    "app.Session.pc": "harmless: volume, back, forward, reload, close one tab or request a normal window close. The browser asks by itself where something typed would be lost",
    "pilot.TerpPilot.later": "one named app, or his settled follow-up on the same fresh, foreground, verified opening. Asks the app to close normally, never answers Save",
    "windowing.Windowing.shut": "a normal window close. Asks first for a group or multiple tabs. Leaves any Save question to him",
    "bulk.Bulk.tap": "asks in Bulk.gate before every press, or on the card with all rows (ask_all). A box to tick in a form stands on that card with its value",
    "bulk.Bulk.put": "asks on the card with all rows (ask_all). What risk() would still ask about is refused",
    "chords.lettered": "read only: checks for an Invoke pattern. chords.press decides whether to use it",
    "chords.press": "pilot.act has asked: risk() looks up what the key does in the window's menu, and it stops when that is something else by now",
    "deck.past": "only YouTube's own ad Skip during a requested skip or seek. No yes needed. Rechecks the selected tab, video and same enabled button before invoking it once",
    "deck.skip": "harmless: YouTube's own key for the next video, once its player has the keyboard",
    "dictate.Box.erase": "takes back dictated letters or deletes a native selection checked by rewrite.Marked.put, including a retouch edit",
    "dictate.Box.put": "dictation or an edit in a box accepted by pilot.risk. retouch.Place.write checks the replacement and Place.ready checks focus and passwords, including on Undo",
    "dictate.Box.remove": "his dictation, marked edit or Undo in a box accepted by Box and pilot.risk. Only the exact text still selected in that box is removed",
    "dictate.Box.writer.send": "the same check as Box.put, and the selection, focus and password checks before every few words and each line break",
    "gdocs.Gdocs.aside": f"harmless: {OWN}, to read Google's plain copy of the same file",
    "gdocs.Gdocs.drop": "harmless: escape, out of a cell he or it was typing into, and only while stay() finds the same sheet with the cursor in it. The cell has again what it had before",
    "gdocs.Gdocs.hit": "one key, after stay() found the same page and only with the cursor in the place it is handed. Who asks stands with each part that calls it",
    "gdocs.Gdocs.type": "letters, in the same way as Gdocs.hit",
    "gdocs.Gdocs.shut": f"harmless: closes {OWN[:11]}, found by its id, and shows the one he had",
    "gdocs.Gdocs.whole.got": "harmless: loads that plain copy again, in its own tab",
    "gdocs.Gdocs.go": "harmless: goes to a cell by the box with the cell's name. Enter only when the box says that name, and stay() looks for the same sheet",
    "gdocs.Gdocs.go.back": "harmless: escape, out of the box with the cell's name",
    "gdocs.Gdocs.tour.away": "harmless: tab or an arrow, to the next cell. What was typed into this one was asked about before, see Gdocs.write",
    "gdocs.Gdocs.write.one": "asks in Gdocs.gsheet_put, for emptied cells, many filled ones and formulas that reach out, or in Across.fill. count.py types what he calls out; Gdocs.unput is his undo",
    "gdocs.Gdocs.gdoc_add": "nobody is asked, as for typing into any box: it adds to the document in front and replaces nothing. Pilot.wanted asks before when his account's address is in it. "
                            "The enter is a new line there: focus() saw the cursor in the text, stay() looks before each key, and escape closes a list of people",
    "gdocs.Gdocs.focus": "harmless: a click into the middle of the document's text",
    "gdocs.Gdocs.unwrite": "his undo: takes out as many letters as were put in, and only when the text is to the letter what it was after that",
    "knobs.invoke.go": "the menu or form control checked by the caller, including chords.press and the More button in a file picker",
    "meetings.Meetings.choose": "Meetings.share: self.yes shows the title of the very window and says that everybody in the call sees it. Only then the row with exactly that title, or the tab that lists the windows, is chosen in the call program's own picker",
    "playtest.Playtest.reload": "harmless: F5 on a page of this PC (localhost) that belongs to the project he asked about, after his yes to the round or his own run it again",
    "knobs.put": ASKED,
    "knobs.put.write": ASKED,
    "knobs.menu": f"{ASKED}. proof.py opens a menu to see what is ticked, and chooses nothing",
    "knobs.page_menu": ASKED,
    "kinds.each": f"{FORM}: the lines and marks of a list in a web editor. Pastes only while the clipboard is its own, and reads every line back",
    "kinds.each.back": f"{FORM}: ctrl+z for its own paste into that list, read back",
    "kinds.each.select": f"{FORM}: marks one line of that list, never outside the box",
    "knobs.unfold": f"{FORM}: opens or closes an entry of a tree",
    "knobs.into": f"{FORM}: a click into one field of a date or a time",
    "knobs.turn": f"{FORM}: a slider",
    "knobs.choose": f"{FORM}: an option of a list. A risky one that was not named in full is refused here",
    "knobs.choose.shut": f"{FORM}: closes that list",
    "knobs.fill": f"{FORM}: a date or a time",
    "listen.invoke": "only the video player's own controls in deck and listen, or the video's transcript panel",
    "listen.Listen.panel.press": "harmless: only the page's own \"Show transcript\", \"more\" and what closes them, on a video's page",
    "listen.Listen.seek": "harmless: another moment of the same video, on its own time line or by its address",
    "mailattach.Surface.add": "Delivery.approve named every file before the chooser opens. Only an owned Open dialog may receive the approved snapshot.",
    "mailattach.Surface.remove": "Delivery.approve named the files being replaced and checked the draft still holds exactly those.",
    "mailweb.Mailweb.open_outlook_sent": "Opens one Sent Items folder with no open editor, never a message or a Send button.",
    "mailweb.Mailweb.outlook_write": "Only opens Sent Items and New mail. File upload and sending wait for Delivery.approve on the read-back draft.",
    "mailweb.Mailweb.search": "harmless: the search of his own mail, by address or in its box",
    "mailweb.Mailweb.enter": "opens a mail of the list that it found: a row with a box to tick beside it, never a button. That sends, pays and deletes nothing",
    "mailweb.Mailweb.among_sent": "only opens the newly arrived message row in Sent to check who received it and the complete text. Never a link in a message",
    "mailweb.Mailweb.reply": "asks nobody: Reply only opens a draft, in the mail he means, and he asked for one. Sending is Mailweb.send, which asks",
    "mailweb.Mailweb.type": "asks nobody, because it only writes a draft into an empty box. Sending is a press of its own, through pilot.act",
    "mailweb.Mailweb.bin": "asks in Mailweb.delete, with every mail on the card. Nothing is pressed when any other mail is ticked",
    "mailweb.Mailweb.end": "asks in Mailweb.unsubscribe, with every sender on the card",
    "mailweb.Mailweb.forward": "asks nobody: an address and a text into a new draft. The address is read back, and sending is Mailweb.send, which asks",
    "mailweb.Mailweb.send": "asks right there, with everybody it goes to, the subject and the text read from the draft. It reads the draft again after the yes, and any difference stops it",
    "mailmore.More.beside": "harmless: a tab of its own in his mail to look an address up, closed again, and the tab he had before",
    "mailmore.More.drop": "asks nobody: takes an address out of that draft at his word, read back. Sending is Mailweb.send or the program's own, which ask with everybody in it",
    "mailmore.More.include": "asks nobody: an address into the copy line of a draft that he asked for, read back. Sending is Mailweb.send, which asks with everybody in it",
    "mailweb.Mailweb.redo": "asks nobody, as for typing into any draft: he said how the text should be. Sending is Mailweb.send",
    "mailweb.Mailweb.archive": "only what he ticked or has open himself, and it stays in all mail. Those of a sender go through Mailweb.delete, which asks with the list",
    "mailweb.Mailweb.attached": "Download on the open mail, at his word. The folder is found first, and nothing is written over",
    "dayplan.Change.card": "opens an exact event to read its details, never an action in it",
    "dayplan.Change.press": "Change.change asks with attendees, occurrence and times before delete or save. Invitation autocomplete and opening a card only prepare the edit. Each cancellation asks separately",
    "dayplan.Change.invite": "guest search in the open editor only. Change.change asks with the resolved address before saving",
    "dayplan.Change.edit": "writes dates after the move card. Checks title, guests, start and end before saving",
    "mailapp.Bird.push": "Thunderbird's own buttons. Send is pressed only in Bird.dispatch, after Program.send asked; Archive on what he chose; Delete, others' mails and entries after a card. Reply and Forward only open a draft",
    "mailapp.Bird.key": "keys for a draft or a list he named: cursor, paste, tab, m. Never ctrl+enter, which sends",
    "mailapp.Bird.reply": "asks nobody, as for typing into any draft. It checks that just the one who wrote gets it, unless he said all",
    "mailapp.Bird.forward": "an address and a text into a new draft. The address is read back, and sending is Program.send, which asks",
    "mailweb.Mailweb.visited": "opens his own Sent folder or calendar after the card in Mailweb.send or Mailweb.event, or reads Sent on a receipt request",
    "mailweb.Mailweb.new_tab": "a separate tab for the calendar or Sent, leaving the draft intact",
    "mailweb.Mailweb.close_tab": "only closes the tab it opened itself, when still selected",
    "mailweb.Mailweb.back": "harmless: the tab he had before",
    "mailweb.Mailweb.save": "asks in Mailweb.event, with title and time. Save is pressed only when the page shows just that",
    "mailweb.Mailweb.save_open": "asks with the open entry, reads it again and will not send guest updates",
    "onair.Onair.aside": f"harmless: {OWN}, for one of the addresses in SITES",
    "onair.Onair.shut": f"harmless: closes {OWN[:11]}, also when the browser asks about what was typed there by this part",
    "onair.Onair.front": "harmless: brings up its own tab again",
    "onair.Onair.dashboard": "harmless: the address of his own dashboard",
    "onair.Onair.form": "harmless: the one button that opens the form with the title. Saving is in Onair.change",
    "onair.Onair.pick": "harmless: fills the category into a form that is not saved yet. Onair.change asks before it is",
    "onair.Onair.change": "asks right there, always, between filling the form and Save",
    "onair.Onair.kept": "harmless: loads the form again to read what the site has now",
    "onair.Onair.drafts": "asks before any file choice; only confirmed generated pairs on the same Studio channel, exact title and Save draft",
    "onair.Onair.do_say": "asks right there, always and to the letter, before the message is typed and sent",
    "outside.Outside.let_in": "no window at all: self.here is the list of programs that he let in",
    "pdfform.Pdfform.show": "harmless: loads the PDF again that it has just written",
    "react.Pane.push": "asks in React.press, by question(): risk(), the stakes and what a message box says",
    "react.React.press": "asks right there, by question(). A bare spot in a picture has no control under it, and is refused where risky words stand in it",
    "react.React.find_board": "harmless: only on a page that is a 2048 or that he called one, and idle_spot() refuses a number that is part of anything a click would press",
    "react.React.pushed": "harmless: arrow keys, after find_board saw a board of four by four that answers to them",
    "rest.Filler.swiftly": "asks on the card with all rows (Filler.fill). A box that risk() would ask about is left to Bulk.put, which refuses it",
    "rest.Filler.tap": "asks on that card, where enter stands as one of the presses, or in Bulk.gate",
    "sight.Sight.press": ASKED.replace("by pilot.knob, ", ""),
    "strokes.Excalidraw.label": "harmless: a label in a drawing that this part draws, on the drawing board only",
    "strokes.Strokes.drag": "asks in Strokes.asked before the hand moves, for what is picked up and what it is dropped on",
    "strokes.Strokes.let_go": "harmless: picks another tool in Paint",
    "strokes.Strokes.undo": "harmless: the drawing board's own undo or redo",
    "surf.Surf.show": "harmless: the tab he named",
    "gather.Gather.visit": "harmless: opens the address of a page of results again that he was on a moment ago",
    "manytabs.Closer.reopen.back": "harmless: brings the tabs back that it closed a moment ago, when he says undo that",
    "trail.Trail.press": "asks right there, by risk() on that link, and looks again after the yes",
    "trail.Trail.turn": "harmless: opens the address of the next page of the same list, the one with the button goes through Trail.press",
    "trail.Trail.walk": "harmless: opens the next of the results that stood on the page he was on",
    "trail.Trail.back": "harmless: goes back to the list of results he came from",
    "webstate.again": "harmless: loads a page once more that failed for a moment, only one that was opened by an address that just reads",
    "sift.Sift.press": "asks right there, by risk() on that filter, and looks again after the yes",
    "sift.Sift.span": "asks right there, by risk() on Enter in the box for the price",
    "sift.Sift.write": "asks right there, by risk() on the box and what goes into it",
    "sitesearch.Sitesearch.enter": "his own words in the site's search box. Sitesearch.search asks before for any that he did not say, and leaves a box for passwords alone",
    "sitesearch.Sitesearch.push": "asks right there, by risk() on that button, and looks again after the yes",
    "teamchat.Teamchat.search": "harmless: the app's own search box",
    "teamchat.Teamchat.switch": "harmless: opens the app's own list to jump to a conversation and types the name there. Enter is not pressed",
    "teamchat.Teamchat.shut": "harmless: escape, only while that list is open",
    "teamchat.Teamchat.open": "harmless: opens the one conversation he named. Sending is in Teamchat.out",
    "teamchat.Teamchat.leave": "harmless: back to the conversation he had open",
    "teamchat.Teamchat.where.back": "harmless: the tab he had before",
    "teamchat.Teamchat.overview": "harmless: the app's own Unreads, Activity and Inbox, which mark nothing as read",
    "teamchat.Teamchat.menu": "asks in the step that calls it, by Teamchat.small: he ordered it in his own words, or a card. Only entries of a menu that this press opened, by their whole names: mute, unread, status, reply",
    "teamchat.Teamchat.thread": "harmless: opens the box for an answer to one message. Sending is in Teamchat.out",
    "teamchat.Teamchat.untick": "harmless: takes the tick off \"Also send to #channel\", so that an answer stays in its thread",
    "teamchat.Teamchat.out": "asks in Teamchat.send and Teamchat.reply, always, with the person and the place. The place is read again from the page before the first letter and before Send",
    "teamchat.Teamchat.react": "asks right there, by Teamchat.small: he ordered it in his own words, or a card",
    "teamchat.Teamchat.react.back": "his undo: the same reaction off again",
    "teamchat.Teamchat.status": "asks right there, by Teamchat.small: he ordered it in his own words, or a card",
    "teamchat.Teamchat.lasting": "asks in Teamchat.status, by Teamchat.small",
    "sitesearch.Sitesearch.search": "asks right there for words in the address that he did not say",
    "surf.Surf.pressed": "asks right there, by risk() on that button of the cookie notice",
    "meetings.press": "Meetings.his checks for his explicit request or asks before enabling the mic or camera or leaving. Ending for everybody always asks in Meetings.yes",
    "tabkeeper.Tabkeeper.asks": "harmless: when the browser asks whether to leave a page it stays there, so nothing he wrote is lost",
    "tabkeeper.Tabkeeper.bring": "harmless: brings back a tab that it closed, when he says undo that",
    "tabkeeper.Tabkeeper.close_many": "harmless: ends the full screen of a video, so that the tabs can be seen. The closing asks with a card of all their names",
    "tabkeeper.Tabkeeper.fresh": "harmless: one new tab in the browser he asked for, without sending an address or typing on a page",
    "tabkeeper.Tabkeeper.press": "the cross of a tab that stood on the card he said yes to",
    "tabkeeper.Tabkeeper.remembered": "harmless: goes back to the tab he was on",
    "tabkeeper.Tabkeeper.remembered.back": "harmless: goes back to the tab he was on, after undo",
    "tabkeeper.Tabkeeper.show": "harmless: looks at a tab",
    "tabkeeper.Tabkeeper.shut": "closes a tab that stood on the card he said yes to",
    "tabkeeper.Tabkeeper.addresses": "harmless: goes back to the tab he was on",
    "results.Results.open": "asks right there, by risk() on that link and by what its address can do, and looks again after the yes",
    "retouch.Place.press": "asks right there, by risk() on the keys, or goes through pilot.act",
    "manytabs.Closer.open": "harmless: opens again the tabs it closed a moment ago, when he says undo that",
    "manytabs.Closer.close": "asked before: the card names every tab, and each is looked up again right before it is closed",
    "surf.Surf.zoom": "harmless: the browser's zoom",
    "surf.Surf.by_keys": "harmless: the browser's zoom, by its own keys",
    "system.System.do_record": "OBS recording controls. System.serve checks his words or asks in allowed for a start. Undo can only stop it",
    "system.System.do_paste": "asks right there, by risk() and formula(): in a terminal, with new lines, and for formulas. A picture or files that are copied go in without a question, as with a ctrl+v step",
    "playit.Playit.start": "asks terppilot.risk before it, and leaves alone what needs a yes. The press is on a video or song in a list, and the address is that link's own",
    "playit.Playit.runs": "harmless: the Play button of the video that was just opened",
    "playit.Playit.loop": "harmless: Escape closes the player's own menu, which it opened itself",
    "playit.Playit.repeat": "harmless: the player's Repeat button, which he asked for",
    "playit.Playit.fetch": "asks terppilot.risk before it, and host.approve where that says so: the page's own Download, which he asked for",
    "tunes.Tunes.goes": "no press of its own: Spot.visit, see there",
    "tunes.Tunes.start": "asks in Tunes.serve, for words to search that he did not say. The press is on a song in a list of PLACES",
    "tunes.Tunes.search": "asks in Tunes.serve, as above: the player's own search box and its \"Playlists\"",
    "tunes.Tunes.plays": "harmless: the link of the song that was just pressed, and its Play button",
    "tunes.Spot.show": "harmless: the tab with the music",
    "tunes.Spot.fresh": "harmless: a new tab for the music",
    "tunes.Spot.visit": "asks in Tunes.serve, as above. The address is one of PLACES with those words",
    "tunes.Spot.back": "harmless: the tab he had before",
    "undo.on_pc.video": "his undo: the sound of a video as it was",
    "undo.on_pc": "his undo: out of full screen again",
    "undo.on_pc.reopen": "his undo: opens the tab again that was closed",
    "undo.travel.back": "his undo: back or forward, if the page is still the one it led to",
    "undo.went.back": "his undo: back to the page he came from",
    "undo.swap": "his undo: the words that stood in this box before, and only where what was typed since is known to be ours",
    "undo.swap.anew": "his undo, the same in Firefox",
}
good = bad = 0


def check(name, ok, seen=""):
    global good, bad
    good, bad = good + bool(ok), bad + (not ok)
    print("PASS" if ok else "FAIL", name, "" if ok else f"| {seen}"[:3000], flush=True)


def acts():
    """What presses or types on a window: the very lists that extras.py refuses an add-on, so that the two cannot drift apart."""
    got = {t.id: ast.literal_eval(x.value) for x in ast.parse((SRC / "extras.py").read_text("utf-8")).body if isinstance(x, ast.Assign) for t in x.targets if isinstance(t, ast.Name) and t.id in ("HANDS", "ACTS")}
    return got["HANDS"] | got["ACTS"]


def is_window(x):
    if isinstance(x, ast.Call):
        return isinstance(x.func, ast.Attribute) and x.func.attr in GIVES
    return (x.attr if isinstance(x, ast.Attribute) else getattr(x, "id", "")) in WINDOWS


def presses(module, text, does):
    """{"module.Class.function": [lines]} of the calls that press or type in a window."""
    out = {}
    ordinary = module not in SKIP     # a direct window close still counts even inside the planner

    def go(at, names):
        for n in ast.iter_child_nodes(at):
            # UI Automation can hand out a callable long before the press.
            # Include requests for the pattern as well, even a read-only probe.
            if ordinary and isinstance(n, ast.Attribute) and (n.attr == "IUIAutomationInvokePattern" or n.attr == "Invoke" and isinstance(n.value, ast.Call)):
                lines = out.setdefault(".".join([module, *names]), [])
                if n.lineno not in lines:
                    lines.append(n.lineno)
            if isinstance(n, ast.Call) and isinstance(n.func, (ast.Attribute, ast.Name)):
                bare, first = isinstance(n.func, ast.Name), n.args[0] if n.args else None
                what = n.func.id if bare else n.func.attr
                closes = not bare and what == "frame" and isinstance(n.func.value, ast.Name) and n.func.value.id == "pc" and (
                    not isinstance(first, ast.Constant) or first.value == "close")
                if closes or ordinary and (not bare and (what in does and is_window(n.func.value) or what == "call" and isinstance(first, ast.Constant) and first.value in TOOLS) or what in VIA and not (bare and what == "type") and first is not None and is_window(first)):
                    out.setdefault(".".join([module, *names]), []).append(n.lineno)
            go(n, names + [n.name] if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)) else names)
    go(ast.parse(text), [])
    return out


def compare(found, reviewed):
    """What is wrong, in words that say what to do."""
    new = [f"{k.split('.')[0]}.py line {', '.join(map(str, lines))}: {k} presses or types in a window by itself, past pilot.act, so nobody may have asked the user. Send it through self.host.terppilot.act(step, window). "
           f"If it has to be direct, follow it back to who asks (host.approve, or terppilot.risk before it), and put \"{k}\" with that reason into REVIEWED in lab/handsgate_test.py"
           for k, lines in sorted(found.items()) if k not in reviewed]
    old = [f"{k} is in REVIEWED in lab/handsgate_test.py, but presses nothing any more. Take the line out. If the function was renamed or moved, follow it back to who asks again, before you give the line its new name"
           for k in sorted(reviewed) if k not in found]
    return new, old


does = acts()
found, count = {}, 0
for p in sorted(SRC.glob("*.py")):
    if p.stem not in SKIP or p.stem == "pilot": found.update(presses(p.stem, p.read_text("utf-8-sig"), does))
if sys.argv[1:] == ["list"]:
    for k, lines in sorted(found.items()): print(f"{k}: line {', '.join(map(str, lines))} | {REVIEWED.get(k, 'NOT REVIEWED')}")
    sys.exit()

# ---- does it notice? On sources that were made up for this
part = lambda body: "class Part:\n    def serve(self, step, window):\n        " + body
seen = lambda body: presses("part", part(body), does)
for body in ("window.click(window.rows[step['id']])", "self.window.chord('enter')", "self.desk.at(x).click(tab)", "self.host.hands.call('click', element_token=1)", "later = lambda: window.key('enter')", "self.hit(window, on, 'enter', at)", "visits(window, address, still)", "row['el'].GetCurrentPattern(10000).Invoke()", "press = el.GetCurrentPattern(10000).QueryInterface(U.IUIAutomationInvokePattern).Invoke", "getattr(p.QueryInterface(U.IUIAutomationInvokePattern), method)()"):
    check(f"a new press past pilot.act is noticed: {body}", list(seen(body)) == ["part.Part.serve"], seen(body))
check("a direct window close counts even inside the planner", presses("pilot", part('pc.frame("close", hwnd)'), does) == {"pilot.Part.serve": [3]})
check("a variable action can close too, a resize cannot", seen("pc.frame(act, hwnd)") and not seen("pc.frame('maximize', hwnd)"))
new, old = compare(seen("window.click(1)"), {})
check("and the message says where, and what to do", len(new) == 1 and not old and "part.py line 3" in new[0] and "terppilot.act" in new[0] and "REVIEWED" in new[0], new)
check("one that is listed passes", compare(seen("window.click(1)"), {"part.Part.serve": "asks"}) == ([], []))
check("the same in another function does not", len(compare(presses("part", part("window.click(1)").replace("serve", "other"), does), {"part.Part.serve": "asks"})[0]) == 1)
new, old = compare(seen("return window.read()"), {"part.Part.serve": "asks"})
check("a line in the list that fits nothing any more is noticed, and reading is no press", not new and len(old) == 1 and "Take the line out" in old[0], (new, old))
check("the way through pilot.act is no bypass", not seen("self.host.terppilot.act(dict(do='click', id=5), window)"))
# These get past it, as it says at the top. If one of them is noticed one day, that is good: then change the line, and what it says up there.
for body in ("tap = window.tap; tap(1, 2)", "getattr(window, 'click')(1)", "glass = window; glass.click(1)", "action = getattr(automation, 'Invoke'); action()"):
    check(f"known gap, not noticed: {body}", not seen(body), seen(body))

# ---- and the program itself
check("extras.py still names the hands", {"click", "tap", "set", "write", "key", "press"} <= does, does)
check("every module that is left out is there", all((SRC / f"{x}.py").is_file() for x in SKIP))
new, old = compare(found, REVIEWED)
check("every built-in part that presses or types past pilot.act was reviewed", not new, "\n     ".join(new))
check("nothing is listed that does not press any more", not old, "\n     ".join(old))
check("each has a reason", all(len(x.split()) > 3 for x in REVIEWED.values()))
for k, why in REVIEWED.items():
    if why.startswith("OPEN"): print("OPEN", k, "|", why[6:])            # known, not mended yet, and no reason to stop everybody else's work
print(f"{good} of {good + bad} passed. {sum(map(len, found.values()))} direct presses in {len(found)} functions")
sys.exit(bad > 0)
