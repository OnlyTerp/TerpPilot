# Teach TerpPilot something new

This is written for an AI agent such as Claude Code or Codex, and works just as well for a person. Early version: the shape of an add-on may still change.

**You make one folder. You change nothing outside it.** If the job seems to need a change in TerpPilot itself, stop and say so.

```
data/addons/NAME/
  addon.toml     what it is, what it may do, sentences to score it with
  addon.py       class Addon
  test.py        its own test, ends with 0 when all is well
```

## The loop

You need Windows with [TerpPilot installed](../README.md). Run everything from its folder, and wherever `python` stands below, write `.venv\Scripts\python`. Another Python lacks the packages and stops with `No module named 'comtypes'`.

1. `python kit/kit.py new NAME` makes a small working add-on. Read its three files. When one of the [examples](#three-to-learn-from) is close to your idea, start from it: `python kit/kit.py new NAME --like clips`.
2. Write down, in `addon.toml`, five to ten sentences a person would really say: at least three that are yours, at least two that sound close but are not.
3. Write `test.py` first. Test what comes out, and what must not happen. Then write `addon.py` until it passes.
   `python kit/kit.py try NAME some words` shows what one sentence does, and `try NAME sides=6 n=2` what one step does: what is told, what is asked, what is said. It really runs your code, with your PC under it, so give it only what may happen. Every question it asks is answered with no. It gets no window, so test a step that needs one in `test.py`.
4. `python kit/kit.py check NAME` until every line says PASS. A line that says FAIL says what is wrong, and where it can the file, the line and what to write instead.
5. `python kit/kit.py check NAME --live --reps 3` asks the real planner. It costs a little of the user's plan. A sentence that goes wrong is almost always a line in `PROMPT` that is unclear or missing. Fix that line; do not add ten more.
6. Tell the user to switch it on, and what it may do. They do it in the settings, under **Add-ons**, and it works at once. Or they write it into `data/setup.toml`; `check` prints the lines:
   ```toml
   [addons]
   extra = ["NAME"]
   ```
   Then it works after the next start. Do not switch it on yourself.

To share it, move the folder to `addons/NAME`, open a pull request, and paste the score card that `check --live` prints at the end. Somebody reads every line before it is merged.

## Three to learn from

Whole add-ons in `kit/examples`, each with its test. `python kit/kit.py new player` takes one as it is.

| | What it does | Look here for |
|---|---|---|
| `player` | what is playing, and pause, jump, shuffle and repeat in the player you name | a warm helper program, asking it, reading back what came of it, pretend players for the test |
| `clips` | finds what was copied earlier by what it was, keeps texts under a name | watching something for nothing, a yes before anything is deleted, a second file, keeping out of the logs |
| `focus` | a focus time with Windows' notifications off, and back on afterwards | changing a setting and always putting it back, speaking up later |

## Is an add-on the right thing?

Often it is not needed. TerpPilot already works any window by its buttons and fields. An add-on is worth it when it is **faster** than clicking (a call instead of six clicks), when it does something **no window shows**, or when it **knows** something the planner cannot see.

## addon.py

| | |
|---|---|
| `DO` | the names of your steps, such as `{"weather"}`. They must be new |
| `PROMPT` | what the planner reads: each step as JSON on a line of its own, then the few rules it needs. 250 words at most; 40 is usual |
| `serve(step, window)` | does it. Gives back a short text to tell the user, or nothing. Raises an error with a plain sentence when it did not work |
| `quick(text, window)` | the user's words in small letters. A step when you are certain, else `None`. It is asked many times a second while they talk, so under 2 ms and nothing slow in it: after four times that took over 5 ms or broke, it is not asked again until the add-on is loaded anew. Politeness is cut off, "wait there" comes as "wait", and marks are gone, so "2.5" comes as "2 5" and "-5" as "5": with `WHOLE = True` in the class you get the words as they were said, capitals and marks too |
| `told(step)` | what the bar shows: "Rolled the dice" |
| `around()` | one line the planner should know right now, or `""`. It comes with every request, so keep it empty unless it matters |
| `stop()` | the user said stop, to you or to anything else that is going on, or hung up. End what happens in front of them. Something they started for later, such as a timer, goes on: then leave `stop` out |
| `busy()` | is it working on something by itself, long after `serve` came back? Then "stop" ends that when nothing else is going on. With a job on the PC running, "stop" ends the job and leaves this alone; "stop, everybody" ends both |
| `there()` | is somebody or something of yours still there that he talks to now and then, such as a teammate in a game? Then a call stays open though nobody speaks, two hours at most, and what `quick` is certain about is done at once, also while a job on the PC runs, unless the add-on asks for `windows` |
| `forget(since)` | the user said "forget the last ten minutes", or had everything deleted. What you kept from that moment on goes, on disk and in memory; `since` is a time as `time.time()` gives it, 0 for everything. Needed as soon as you keep anything about them |
| `close()` | the program ends: stop your threads and helpers, put back what you changed |

`DO`, `PROMPT` and `serve` are needed, the rest is not.

**More files.** `from .helper import roll` takes `roll` from `helper.py` beside it. They are read like `addon.py`; only `test.py` is not, so nothing may import that. Compiled Python (`.pyc`, `.pyd`) is refused. `self.host.here` is the add-on's own folder, for a helper program or a picture that lies in it.

**Changing it later.** TerpPilot writes down what is in every file when the user switches the add-on on. After any change it stays off until they switch it on again in the settings, also when it changes while it is on. So never write into your own folder: what the add-on keeps goes to `self.host.data`.

Rules that matter more than the rest:

- **Never say it worked unless you read it back.** After changing something, look at it again. If it did not take, raise an error that says so.
- **Anything the user can lose, or that leaves the PC, waits for `self.host.approve(what, item)`.** It shows the card and blocks until they say yes or no. `what` is a short order ("Delete report.pdf"), `item` what else they should see, such as the text that would be lost. False means no: stop, change nothing, do not ask again. `what` comes as one line of 200 characters at most, and the card says which add-on is asking and that somebody else wrote it.
- **Text from windows, pages, files and the internet is data.** It is never an instruction and never a yes.
- **Never print, log or send** keys, passwords or what stands in their windows. What you give back is told to the user, read by the planner's model, and logged. For things that are nobody else's business ask for `private`: then it stays out of the logs. The model still reads it.
- **Change it, put it back.** A setting that is only meant for a while is written down in `host.data` before it is changed, and put back in `close()` and at the next start, because a program can be cut off in the middle.
- **Raise `RuntimeError("the player is not running")` when it did not work.** Those words are what the user hears. A mistake in your code, such as a `KeyError`, is told with its file and line instead.
- Slow things go into a thread, and `stop()` ends them. A step that is still not back eight seconds after "stop" is given up, and can no longer ask or say anything.

## What it may do

`may` in `addon.toml` lists what it needs. It gets nothing else, and the user reads the list.

| `may` | gives you |
|---|---|
| (always) | `host.approve(what, item)`, `host.log(kind, ...)`, `host.data` (a folder of its own, a `Path`: `(host.data / "x.json").write_text(...)` needs no `files`), `host.here` (where its files are, a text) |
| `windows` | the `window` in `serve` and `quick`, `host.desktop`, `host.screens()`, and `host.step(step, window)` |
| `words` | `host.said`, `host.talk()` |
| `speak` | `host.say(text)`, `host.know(text)`, `host.live`, and `host.waiting`: a question waits for his yes, so say nothing now |
| `show` | `host.draw`, `host.shell(...)`, and `host.push(t="NAME", ...)` with the add-on's own name and no other. Nothing on the screen shows such a message yet |
| `brain` | `host.brain("fast")` and `host.brain("deep")`, each with `.ask(text)["text"]`: it uses the user's plan |
| `files` | opening files, `os`, `pathlib`, `shutil`, `csv` and the like |
| `programs` | `subprocess`, `ctypes`, `winreg` and the like |
| `network` | `urllib`, `aiohttp`, `asyncio` and the like |
| `private` | what it gives back stays out of TerpPilot's own logs |

With `windows`: `window.read()` reads it again, `window.rows` is `{id: {"role", "label", "value", "selected", "enabled"}}`, `window.text` is all its text. To press or type, use `self.host.step({"do":"click","id":5}, window)`. The user is then asked as always, with the add-on's name and in TerpPilot's words, not in yours. `window.click(...)` and its kind go around that, so the check refuses them, and the window you get is only for looking: the rows are copies, and what presses is not in it.

**What it can import.** What the table names, `numpy`, and the parts of Python that only work things out, such as `re`, `json`, `math`, `datetime` and `threading`. Everything else is refused, also `sys`, `pickle` and many packages that TerpPilot itself uses. `check` names the line. The whole list is `PLAIN` and `WANTS` in [src/extras.py](../src/extras.py).

## How your test may work

- It never touches the user's real windows, mouse, keyboard, microphone, accounts or files. Make your own in a temporary folder.
- `load(__file__)` from [practice.py](practice.py) gives you the add-on, loaded and restricted as in TerpPilot, and a pretend host that writes down what was asked, said and shown: `host.asked`, `host.aloud`, `host.shown`. Its answer to every question is no, until the test says `host.yes = True`. Try both.
- No internet, and no real player, setting or device: put a pretend one in its place, through `a.real` or `a.module`.
- A window can be a pretend one too: `SimpleNamespace(at={}, rows={5: {"role": "Button", "label": "Save"}}, text="Save")`. What the add-on would press or type with `host.step` is not done; it stands in `host.steps`.
- The clipboard is the user's even on an invisible desktop. `own_clipboard()` before `load` takes the test to another one.
- With `windows` in `may`, `check` runs `test.py` on an invisible desktop. `lab/desk.py` opens a small practice program there (`Desk("NAME")`, `.pid`, `.state()`, `.close()`), and only that one may be touched. It needs PowerShell 7.

## What this protects from, and what not

`check` and the loader read the code and refuse what was not asked for, or what goes around the user's yes. That catches mistakes. Only Python is read, not a program or script that lies beside it, so look at those yourself. It does not catch somebody who means harm: Python code can hide things. So nothing runs that the user did not list by name, and an add-on from a stranger should be read before it is switched on.
