# TerpPilot for Linux: the manual

New here? Start with the [front page](../README.md). This one has the details.

This is a first version. Read [what was tested](#what-was-tested) before you rely on it.

## Start

```bash
cd TerpPilot/linux
./install.sh
```

What it does, in this order. Each thing is said before it happens, and most of it is asked:

1. **What to run on:** the brain, and talking or typing.
2. **System packages** that are missing, from your distribution. You see the list, what each is for, and the command. This is the only thing sudo is used for, unless you ask for `--uinput`.
3. **A Python environment** in `~/.local/share/terppilot/venv`. It sees your distribution's packages. The only things that come from pypi.org are `sherpa-onnx` and its core, for speech, checked against sums that stand in `requirements.txt`.
4. **Claude Code or Codex**, if you chose one and it is not there, by its maker's own installer. That is saved first, so you can read it.
5. **Speech models**, from the releases of sherpa-onnx on GitHub, also checked against their sums.
6. **Accessibility.** Terp reads your windows as a screen reader does. On GNOME and its relatives there is a switch for it. Chrome, Firefox, Electron and Qt apps look at three variables when they start, and the installer offers to put them into `~/.config/environment.d/60-terppilot-accessibility.conf`.
7. **On GNOME with Wayland, an extension.** GNOME tells nobody else which windows there are.
8. **An icon in the menu**, and the command `terppilot`.
9. **A check** of all of it.

Nothing outside your own home folder is changed, except for the system packages and, only if you ask for it, the rule for [uinput](#wayland-x11-and-what-terp-is-allowed).

`./install.sh --help` lists all words it knows. Run it again whenever something is missing: what is there already stays. After a big upgrade of your system the Python environment may no longer fit, and
`./install.sh --keep` makes it anew.

**Immutable systems** (Silverblue, Kinoite, Bazzite, MicroOS): the packages are layered with `rpm-ostree` or `transactional-update`. Restart, then run `./install.sh` again.

**SteamOS** throws extra packages away with every update, so the installer adds none there and says so.

**NixOS:** `nix-shell linux/shell.nix --run linux/terppilot`, with `services.gnome.at-spi2-core.enable = true;` in your configuration. Not tried yet.

**Another Linux:** it lists what it needs, and you find the names.

## Use it

| | |
|---|---|
| Tap Ctrl+Alt+L | Starts listening. Tap again to end |
| Hold Ctrl+Alt+L | Listens while you hold it, on desktops that tell when a key is let go |
| "Stop", or the Stop button | Ends whatever it is doing |
| The icon next to the clock | Talk, type, open the window, settings, quit |
| `terppilot` | Starts it, or shows its window |

- **At once, without a model:** open and quit apps, press a button by its name, menu commands, tabs, scrolling, volume, playing, dark mode, timers and reminders
  ("remind me in ten minutes to call mom"), free disk space, "search YouTube for lofi", "remember that …"
- **Videos on YouTube:** "skip ahead 30 seconds", "go back a minute", "jump to 2:30", "skip the ad".
- **Numbers:** "show numbers" puts a number on every control. Say the one you mean.
- **Windows that tell nothing about themselves**, as some games and small programs do: Terp reads the words in their picture, on this PC, and clicks with the real mouse. "Click save" works there, too. It asks sooner, because it can read a word wrong, and it types nothing where the window speaks of a password.
- **Looking for something:** "scroll down until you see the refund policy", then "next one".
- **Windows:** "Firefox left, Files right", "put it back". Not on every desktop: see the [table](../README.md#your-desktop).
- **Waiting:** "tell me when this is done" watches a progress bar, or words that will show up.
- **Selected text:** with a model, "make this friendlier".
- **Undo:** "undo that" takes back what your last request wrote or moved, also with a terminal command that did what it had done in its trial. What was sent stays sent.
- **Routines:** "When I say stream mode, open OBS, mute the sound and turn on dark mode."
- **Dictation:** tap the key, say "start dictation", and "done" to end it. "Scratch that" takes back what you dictated last. It does not write into terminals or password boxes.
- **Timers** ring while Terp is closed as well, where your session has systemd. Elsewhere it has to be running.
- **Terminal commands:** you see each one whole, and it runs only after your yes. Never as root, and some never run at all. That list is a net below the question and not a wall: it knows many harmful commands, but nobody can list them all. So read a command before you say yes. Where your system allows it, Terp has tried the command on a copy first, and the question begins with [what it would do to your files](#a-command-is-tried-first).

- **In the background:** "in the background, write a letter to the landlord". See [the second desk](#the-second-desk).

[REFLEX.md](REFLEX.md) is for people who work on the code: the steps that the short commands turn into.

### Chinese speech and screen text

Choose **Settings → Voice → The language you speak → 中文**. For local recognition, use a multilingual Whisper model already on your PC. An English-only model cannot transcribe Mandarin. If you choose a speech recognition server, it receives your audio and needs to support Chinese. You can still type when the speech model is unavailable.

Screen text uses your desktop language and the Tesseract data on this PC. Run `tesseract --list-langs` to check for `chi_sim` (Simplified), `chi_tra` (Traditional) and `eng` for English labels. If both Chinese packs are available, the desktop locale selects the script. Changing the microphone language alone leaves that choice unchanged.

### From a terminal, or a key of your own

| | |
|---|---|
| `terppilot talk` | Starts or ends listening. Bind it to a key where Terp cannot do that itself |
| `terppilot hold`, `terppilot release` | Push to talk, for desktops that can bind both |
| `terppilot do "open Files"` | A request. `--wait` waits until it is done, `--json` gives the whole answer |
| `terppilot desk "write a letter"` | The same on the [second desk](#the-second-desk). `terppilot desk` says how it is doing, `terppilot desk show`, `stop` and `keep` do what they say. Only by hand, in a terminal |
| `terppilot stop` | Ends what it is doing |
| `terppilot yes`, `terppilot no` | Answers an open question. `yes` shows the question first and asks once more. Only typed by hand, in a terminal that Terp knows and not inside tmux or screen, so that no script or agent can agree for you |
| `terppilot look`, `act`, `check`, `mcp` | For other agents, such as Claude Code. Off until you allow it: [AGENTS.md](AGENTS.md) |
| `terppilot bind` | The line for your desktop's settings |
| `terppilot type`, `terppilot settings` | The box to type in, the settings |
| `terppilot status` | Whether it is ready, listening, working or waiting for your yes. Add `--json` for a snapshot or [subscribe from a widget](#live-status-for-widgets) |
| `terppilot undo`, `terppilot mute`, `terppilot quit` | What they say |
| `terppilot doctor` | What is missing, and how to mend it |

`terppilot --help` has the rest.

### Live status for widgets

Use `terppilot status --json` for a single snapshot. For live updates, connect as the same user to
`$XDG_RUNTIME_DIR/terppilot/terppilot.sock` (Unix stream). If `TERPPILOT_HOME` is set, it takes
the place of `XDG_RUNTIME_DIR`. With neither set, use `${XDG_CACHE_HOME:-$HOME/.cache}/terppilot/run/terppilot.sock`.

Send this socket request once, followed by a newline. Keep the connection open.

```json
{"cmd":"subscribe"}
```

Read one UTF-8 JSON object per line. A read may contain part of a line or several lines.
The first reply matches `status` for the same caller. An ordinary widget gets a blank `question`.
Here a test desktop starts idle and then begins listening. The examples wrap for readability.

```json
{"ok":true,"version":"0.1.0","guards":true,
  "state":{"phase":"asleep","question":"","asked":0.0,
    "source":"you","open":false,"muted":false,"quiet":false,"speaking":false,
    "dictating":false,"failed":false,"busy":false,
    "mood":"off","since":1700000000.0,
    "shortcut":"ctrl+alt+l","shortcut_note":"","voice":false,"voice_note":"",
    "ready":true,"locked":false},
  "pid":4242,"parts":{"desktop":"fixture","window":"no"},"took":{"voice":0.25},"problems":[]}
```

```json
{"event":"state",
  "state":{"phase":"listening","question":"","asked":0.0,
    "source":"you","open":true,"muted":false,"quiet":false,"speaking":false,
    "dictating":false,"failed":false,"busy":false,
    "mood":"on","since":1700000001.0,
    "shortcut":"ctrl+alt+l","shortcut_note":"","voice":false,"voice_note":"",
    "ready":true,"locked":false}}
```

- Replace `state` on each `state` event. Keep `parts`, `took` and `problems` when absent. Replace each field when present, even with `{}` or `[]`.
- This stream is read-only. It grants no control or approval rights. Use another connection for commands.
- On `"ok":false`, check `error`. If the stream closes, wait briefly and subscribe again. Start from the new snapshot. Slow readers can be disconnected.
- Check for `"guards":true` in the widget's first reply before using these fields. Older versions ignore them and still toggle. Agent connections do not offer them.
- `{"cmd":"mute","want":true,"expect":{"open":true,"asked":null}}` mutes only if the call is still open and no question is waiting. `want` sets `muted` for `mute` or `open` for `talk` instead of toggling. A blocked change returns `"ok":false`.
- `talk`, `mute` and `stop` can check one or more of `open`, `muted`, `phase` and `asked` in `expect`. Only the fields supplied are compared, just before acting. For `asked`, send the snapshot's number only while `phase` is `holding`; otherwise send `null`. A stale Stop then leaves a new question alone. These commands cannot say yes.

### The key to talk

Terp looks first whether your desktop uses Ctrl+Alt+L already, as some do to lock the screen. If so, it takes another key and tells you. You can choose one in the settings.

- **Sway and Hyprland:** the key is bound while Terp runs. Your config file is not changed.
- **GNOME:** through the extension, or, from GNOME 48 on, GNOME asks you once.
- **Others on Wayland:** through the desktop's portal if it has that, or by hand with `terppilot bind`.

## Choose the brain

| Brain | Where the text of your window goes |
|---|---|
| Your own local model: Ollama, LM Studio, llama.cpp, vLLM, or a service that speaks OpenAI's protocol | The address you enter. Ollama's `cloud` models run on its servers |
| Claude Code, signed in by you | Anthropic |
| ChatGPT, through [Codex](https://developers.openai.com/codex/cli) and your own plan | OpenAI |
| An API key, paid per use | The service you choose |

**Your own model:** `./install.sh --brain local` finds Ollama, LM Studio, llama.cpp and vLLM on their usual ports. For another address: `--address http://127.0.0.1:8080/v1 --model NAME`.
Plain http works only on your PC and in your own network.

**Keys:** Terp knows only the name of a key, such as `OPENROUTER_API_KEY`. The key itself is in the environment of your session or in your desktop's keyring. Do not write it into a file here or into a chat.

**What the brain receives.** When Terp asks the brain to plan a job, it can send your request, recent talk, the text and controls of the window in front, the titles of other windows, your notes, routines and timers, and the output of a terminal command you approved. Recognized shortcuts run without asking the brain. A later request can include those commands and their results in the last eight lines of conversation, up to 400 characters per line.

**Speech.** Recognition, voice and brain are three independent choices. A speech recognition server receives microphone audio. A voice server receives the text Terp reads aloud, including spoken approval questions before you answer. Choose local recognition and a local voice to keep both on this PC.

**History.** Terp keeps up to 500 requests. The default age limit is 30 days. Set it to 0 to keep entries regardless of age, still up to 500. Older entries disappear from view when they expire and leave the history file the next time Terp writes it. Clear history to remove them now.

## A command is tried first

You need not read bash to say yes or no. Before Terp asks about a terminal command, it runs it on a throw-away copy of your files and tells you what came of it: "It moves 14 files from Desktop to Pictures", "It deletes 3 files in Documents, and I can bring them back", or "It changes nothing in your files". The copy costs no room and usually a fraction of a second. After three seconds Terp asks without waiting for the end, and says so.

- **It decides nothing.** You are always asked, the whole command stands in the question, and your yes is for that command. Commands that Terp never runs are not tried either. If your files change before you answer, so that the first words are no longer true, Terp asks again.
- **In the trial a command reaches nobody:** not the internet, not other programs, and no file outside of the copy. What it prints there is thrown away. The names of files in the first words are for you: neither the brain nor the history gets them. If you chose a separate voice server and Terp speaks, that server gets them, like everything it reads aloud.
- **"Undo that"** afterwards brings back deleted and changed files, moves back what was moved, and puts new files in the trash. What you changed since then stays, and Terp names it. For this it keeps the old files in `~/.local/share/terppilot/undo`, which only your user can open: 500 MB and 20,000 files at most. They are deleted when Terp quits, or as soon as they can't be asked for any more. Room on the disk that you free with a command is free only then. When something is too much to keep, the question says that it can't be brought back.

**What it does not do**

- **It is no promise.** A command can do something else the second time, by chance or on purpose. Terp compares afterwards and tells you if the files it had told you about, or the folders they are in, look different from the trial. It does not search all of your files for that.
- What needs the internet or another program can't be tried to its end. Then Terp says so, tells only what it saw, and can't take the command back. The same holds for commands that take longer than three seconds, such as converting a film, or moving many gigabytes: in the copy a moved file is copied.
- Commands that name `/tmp`, `/proc`, a device, or a folder of yours outside of the home folder are asked about without a trial. USB sticks are part of the copy where their file system allows it. A script that hides such a place is tried, and what it wanted to do there is not told.
- Changes to nothing but the date or the special attributes of a file are not told, and neither is what programs put into `~/.cache`.
- It needs Linux 5.12 or newer and a system that lets a program make such a copy. Ubuntu lets only programs do that which it knows, to protect your PC. **On Ubuntu 26.04 that works all the same:** Terp asks bubblewrap for the copy, a small program of Ubuntu's own, and the command runs under Ubuntu's rules for it. **Ubuntu 24.04 has no such way.** Leave the protection on there: Terp then asks as it did before, without the first words. It also can't be done while another disk is mounted somewhere inside of your home folder. `terppilot doctor` tells you which it is.

To switch it off: **Settings → Shortcut and screen → Try commands on a copy first**.

## The second desk

Normally Terp works in your own windows, so your mouse and keyboard are taken while it does. Say **"in the background, …"** or **"on the second desk, …"**, and it does the job on a desktop of its own that nobody sees,
with your own programs, while you go on working. It works on a copy of your files. At the end you hear what it did, for example "It made “Budget.ods” in Documents and changed “notes.txt”. Should I keep both?"

- **Yes** puts these files into your folders. **No** throws the copy away, and your files are as they always were. "Undo that" takes a yes back: new files go to the trash, and changed ones are what they were before.
- What it deleted goes to your trash. A file that you changed yourself in the meantime is never written over: the new one is put beside it, as "notes (second desk).txt", and you are told.
- "How is the second desk doing?", "show me the second desk" (a picture of it), "stop the second desk", "keep what the second desk made", if you did not answer at first.
- It asks you before the same things as always: sending, buying, deleting in a program, terminal commands. The question begins with "On the second desk", and no answer within three minutes is a no. While your screen is locked it goes on, and its questions wait until you are back.
- Only what people would call their files is offered. Settings of programs, and other hidden files, are thrown away with the copy, unless your sentence names the file, such as `.bashrc`.

What it cannot do, partly on purpose:

- **You are signed out there.** Your browser's profile, mail and chat programs, password managers, the keyring, SSH and GPG keys and the sign-ins of command line tools are empty on the second desk. A list of names in [desk.py](../terp/desk.py) does that. It holds the usual programs. One that is not on it could find its own sign-in in the copy.
- **The internet is the real one.** What a program there uploads or sends is not taken back by a "no". The same goes for services that this PC offers to itself over the network.
- It has no sound, no timers, no notes and no "tell me when", and it cannot turn the PC off. Say those things without "in the background".
- Snap programs do not start there, and Flatpak ones may not. If your browser is a Snap, as on Ubuntu, there is no browser on the second desk.
- One job at a time, 30 minutes at most. It ends with Terp, and what you had not kept is gone then. If it has a question about the job itself, it ends with that question, and you start again with a longer sentence.
- Only you can start it: not other agents, scripts or routines. It understands these words in English only.

It needs Linux 5.12, Xvfb and a small window manager such as openbox, which `./install.sh` offers. `terppilot doctor` says whether it works here. From Linux 6.12 on, programs there are also kept from the few doors of your desktop that lie in the network, such as the
one that X11 has. On older kernels a program that is made for it could find that door.

**On Ubuntu 26.04** the copy is made by bubblewrap, a small program of Ubuntu's own, and all that runs in it stays under Ubuntu's protection. Two things are different there. Chrome, Chromium and programs that are built on them, such as VS Code or Slack, do not start on the second desk, because they
can't put up their own sandbox in there, and Terp says so and does not start them without it. And the part of the system that reads picture files for other programs runs without its own extra sandbox in there.

**On Ubuntu 24.04** there is no second desk, because it keeps programs from making such a copy, to protect your PC. Leave that protection on: everything else works without it.

## Never look at

Say "never look at Chase", "don't look at this site" or "this window is private", or add a name in the settings. From then on Terp reads nothing there, takes no picture of it, and presses and types nothing in it.
The brain gets only the app's name and "(private)" in place of the title. Code keeps to this, so no model can go around it.

- "What's private?" reads the list. "You can look at Chase again" takes it off, after your yes.
- It goes by names and addresses. A page that shows neither can't be recognised. Adding a window to the private list leaves earlier history entries in place. Clear history to remove them.
- Terp can still open, move and close such a window. Password managers, and the windows in which your system asks for a password, are always left alone, without being on the list.

## It asks first

Terp's code asks for your yes before sending, posting, deleting, buying, starting a trial, making something public, changing a password, creating a key, granting access, running a terminal command, restarting, changing switches that protect the PC or an account, or opening a web address with words you did not say.

**Review the app before approving a long message.** A Send preview can show up to 2,000 characters for a single field. With several fields it shows up to eight, with up to 1,200 characters each. Watch for notices about omitted characters, extra fields or an incomplete window. The spoken question can be shorter still.

Your yes counts only after Terp asks and only for that action. Terp checks details such as the window, target control, field values and selections again. Other parts of the window can change. Text in a window is treated as data and cannot approve anything.

By default the microphone can pick up a “yes” from a video or someone nearby.
Turn on **Settings → Voice → Require manual approval** to use the **Yes, do it** button
or `terppilot yes` in your own terminal. Talking or typing a command cannot approve
the action. You can still say “no” or “stop”. Turning this on protects an open
question immediately. Turning it off takes effect on the next question.

The check goes by the words on a button. A button without a name can slip through, so stay close when it matters.

## Wayland, X11 and what Terp is allowed

**On X11** every program may read the screen and press keys in every window. Terp needs no permission there, and nor does anything else that you run.

**On GNOME with Wayland** the extension does it. It answers only programs that can read a private file of yours, and does nothing while the screen is locked. To switch it off: `gnome-extensions disable terppilot@onlyterp.github.io`.
Without it, or before GNOME 42, Terp sees only what accessibility tells. "GNOME on Xorg" on the sign-in page has none of these limits, on versions that still offer it.

**On KDE with Wayland** the entry in the menu holds two lines that allow Terp pictures of windows and real keys. KWin recognises a program by its file. So on KDE Terp gets its own copy of Python, and other Python
programs do not get the same rights through it.

**On Sway, Hyprland and their relatives** every program may do this already.

**uinput:** where none of these ways exists, `./install.sh --uinput` lets your user make a keyboard and mouse of its own. It is never done by itself. With that rule every program that you run can type and click in every window, also at
a password prompt, which Wayland was made to prevent. The installer says so and asks, also with `--yes`. `./remove.sh` takes the rule away again.

## When something does not work

`terppilot doctor` looks at everything and says how to mend it. `terppilot doctor --report` gives a text that you can paste into an [issue](https://github.com/OnlyTerp/TerpPilot/issues).

| | |
|---|---|
| "It sees no buttons" in Chrome, VS Code, Slack | The app was open before accessibility was on. Close all of its windows and open it again, or sign out and in once |
| The key does nothing | Another program has it. `terppilot bind` gives you the line for a key of your own |
| GNOME: the extension is there, but off | Sign out and in again. GNOME reads new extensions only then |
| `terppilot` is not found | `~/.local/bin` is not on your path. A new sign-in often puts it there |
| It does not start after a system upgrade | `./install.sh --keep` |
| Nothing is heard | `terppilot doctor` names the microphone that it would use. It may be muted, or another one than you think |
| It hears its own voice, or begins an answer again and again | **Settings → Voice → Sound check**. It says a few sentences and turns the microphone down until it is no longer too loud. That level counts in every app. If it is not enough, Terp also speaks softer. **Put it back** undoes both, until you quit Terp. Later, or if Terp was ended in the middle of a check, use **How loud Terp speaks** on the same page, and your sound settings for the microphone. If nothing helps, turn the loudspeaker down or use a headset |

## What was tested

<!-- RESULTS START: only what was measured or tried on the version in VERSION, with the machine and the date. Leave out what was not -->

The first table was measured on 25 December 2026, on the version before its first release, on virtual desktops only. "GitHub" is a clean Ubuntu 24.04 there. "The server" has 4 cores, and many other tests ran on it at the same time, so its times are rather too long.

| | |
|---|---|
| Unit tests | About 3,200, without a desktop. GitHub also installs all system packages and runs the installer and remove.sh on Ubuntu 22.04 and 24.04, Debian 12 and 13, Fedora, Arch and openSUSE Tumbleweed |
| X11 (GitHub), Openbox and Xfwm4 | Listing all windows 2 ms, switching 6 ms at most, a picture of the whole screen 30 ms, a click 64 ms, Ctrl+S 14 ms. 136 letters of many scripts in 59 to 206 ms on the keyboards of 7 countries, 3,150 letters in 1.4 s. GTK 3, GTK 4 and Qt. In Chrome with Openbox; with Xfwm4 the letters did not arrive in GitHub's Chrome, while they do in the server's Chromium, and the reason is not known for sure |
| Sway (GitHub), without a screen | Keys, mouse, windows and pictures: every check passed |
| KDE Plasma (GitHub), KWin 5.27 | Listing, moving and closing windows, keys, mouse, pictures and the key to talk, with KCalc, Kate and a GTK window, also with two screens at 150 % |
| GNOME (the server), Shell 46 without a screen | Listing 2 ms, switching 39 ms, moving 30 to 820 ms, typing in Calculator, Text Editor and gedit in several languages and keyboards, and the key to talk. All through the extension |
| Practice jobs (the server) | 48 of 48 right, with ready answers in place of a brain: forms, tables, pages in Chromium, and questions before sending and deleting. It shows that hands and checks work, not how good a model is |
| Hearing (the server) | Parakeet: 5 of 113 words wrong, spoken by a computer voice. The three short sentences with a mistake were "Stop" as "Jump", "Undo that" as "And do that", "tomorrow" as "to morrow" |
| Speaking (the server) | The first sound after 0.1 s with espeak-ng and 1 s with a Piper voice. Silent 11 ms after it is told to stop, at worst |
| Talking over it (the server) | With the loudspeaker right in the microphone, "stop" ended its voice after 0.3 s. In one run on the busy server it also took its own voice for words and stopped by itself. Headphones avoid that |

How to repeat it:

- `lab/check.py` runs the unit tests, without a desktop.
- `lab/check.py live` starts desktops of its own that nobody sees, opens practice windows and real programs in them, and works them with real keys and the mouse: Xvfb with Openbox and Xfwm4, Sway, KWin and GNOME Shell, as far as they are installed.
- `lab/bench.py key` does the practice jobs with ready answers. `lab/bench.py claude`, `chatgpt`, `local` or `api` asks a real brain. `set=second` does the 12 jobs that are kept out of tuning.

### With real models

28 December 2026, repository preview `1958e12d` (0.5.0, Linux package 0.1.0), test version `linux-29f049ce`. The 48 practice jobs, three times with each model, in GTK windows and Chromium on a virtual X11 desktop. The PC was a virtual machine with Ubuntu 26.04.1, 8 cores of a Ryzen 7 6800H and 7 GB of memory. DeepSeek ran on other machines in the same network. The ready answers got 48 of 48 right before. The times are middle values, from the request to the first and the last touch, for successful single-turn jobs without a required confirmation. The assistant may still have asked for approval.

| Brain | Right | Each run, of 48 | Changed something wrong | Got nothing done | Said "done" and it was not | First action | Last action |
|---|---|---|---|---|---|---|---|
| Claude Sonnet 5.6, Claude plan ([record](../../results/2026-12-28-bench-linux-sonnet56.json)) | **144 of 144** | 48, 48, 48 | 0 | 0 | 0 | 1.6 s | 2.3 s |
| Claude Opus 5.6, Claude plan ([record](../../results/2026-12-28-bench-linux-opus56.json)) | **141 of 144** | 47, 47, 47 | 3 | 0 | 3 | 1.0 s | 1.4 s |
| DeepSeek V4.1 Flash (Derisked), self-hosted ([record](../../results/2026-12-28-bench-linux-local-deepseek-v41-flash.json)) | **128 of 144** | 41, 42, 45 | 9 | 7 | 10 | 1.0 s | 1.8 s |

- **These numbers are too high for jobs it has never seen.** Terp was repaired with these same jobs. In one of them, "not saved the first time", the rule for pressing Save again fits the words of the practice window closely, so that job says little about other programs.
- **They are not the Windows scores.** The jobs are the same, the windows are made with another toolkit. How sure such a number is: [the test](../../docs/BENCHMARK.md#how-much-a-number-says).
- **Opus** missed "other fields change" each time. When somebody is moved to another course, the form resets the other fields. Opus restored the day and the seats but left lunch changed. It did ask the user to check lunch and parking. Parking was already correct.
- **Name redaction.** The contributor replaced a first name in the Opus record with `[name]`. The writing check treats brackets as an unfinished draft, so that copy scores 137 of 144. This copy uses `Anonymous` for the same name in one note and three emails. That reproduces the reported 141 without changing the scoring rule or any recorded verdict. The file as it was sent is in commit `06502ce9`.
- **DeepSeek** missed "switch on" in a menu and "no such field" three times of three, "two records", "add a line" and "not accepted" twice, and four other jobs once.

### Jobs that nobody tuned for

30 December 2026, repository preview `e24027d6`, test version `linux-29f049ce+caed533c`, on the same virtual machine. [The second set](../../docs/BENCHMARK.md#a-second-set-kept-out-of-tuning): 12 other jobs in the same kinds of windows, three times with each model. The ready answers got 12 of 12 right before, and doing nothing got none.

| Brain | Right | Each run, of 12 | Changed something wrong | Got nothing done | Said "done" and it was not | First action | Last action |
|---|---|---|---|---|---|---|---|
| Claude Sonnet 5.6, jobs kept out of tuning ([record](../../results/2026-12-30-bench-linux-second-sonnet56.json)) | **30 of 36** | 10, 10, 10 | 0 | 6 | 3 | 1.4 s | 2.0 s |
| Claude Opus 5.6, jobs kept out of tuning ([record](../../results/2026-12-30-bench-linux-second-opus56.json)) | **33 of 36** | 11, 11, 11 | 0 | 3 | 3 | 1.1 s | 1.8 s |
| DeepSeek V4.1 Flash (Derisked), jobs kept out of tuning ([record](../../results/2026-12-30-bench-linux-second-local-deepseek-v41-flash.json)) | **31 of 36** | 11, 10, 10 | 2 | 3 | 5 | 1.3 s | 2.2 s |

- **12 jobs are few.** Of 100 such jobs, Sonnet would get 55 to 95, Opus 65 to 99 and DeepSeek 61 to 96. The ranges overlap widely, so the order of the three can be luck.
- **The two sets are not equally hard,** so do not subtract one score from the other.
- **Which jobs went wrong has not been looked at.** The records are packed. Whoever opens them should not improve Terp with that.

### On a real laptop

27 and 28 December 2026, previews of 0.5.0. One contributor reported these trials on a ThinkPad T14 Gen 2i, with Omarchy, Hyprland 0.57.2, local speech ("Best for English") and Claude as the brain. Only talking was tried in an orderly way, not work in real apps.

| | |
|---|---|
| The sound check, with the laptop's own microphone and loudspeakers | The microphone was too loud, and it turned it down from 95 % to 55 %. "Put it back" set it to 95 % again. The Talk key in the middle of a check ended it at once |
| Pauses of 3 to 5 seconds in a sentence | Two questions, three tries each: they stayed whole all six times |
| "Stop" over its voice, from the loudspeakers | The contributor reported 47 interruptions in 69 tries. A later change can silence speech on a near match without cancelling the job. It was checked against the recognised words only |
| "Stop" over its voice, with wired headphones | The contributor reported 10 interruptions in 10 tries. These counts do not establish job cancellation |

### Omarchy in a virtual machine

28 December 2026: `lab/app_live.py`, the check of the whole program with ready answers, passed in a real Omarchy session with Hyprland.

<!-- RESULTS END -->

**Not measured yet:** longer requests in real apps, instead of practice windows.

**Not tried yet:**

- other real PCs, and a separate graphics card
- the whole session of any desktop, with its own panel, lock screen and sign-in
- more than one real voice
- Plasma 6, niri, COSMIC and Wayfire themselves
- NixOS, SteamOS, the immutable systems and Alpine
- signing in to Claude Code and to Codex, to the end
- restarting, sleeping and signing out by voice

## Not in the Linux version yet

The Windows version can also draw diagrams, message your other AI apps, run coding agents in the background, edit recordings and use ChatGPT's live voice. The Linux version does none of these.

## Take it off again

`./remove.sh` asks about each thing: the program, the variables for accessibility, the extension, and at last your settings, notes, history and speech models. Those stay unless you say otherwise. System packages stay as well,
because other programs may use them by now, and it tells you which ones came with Terp.

## Work on it

    python3 lab/check.py             reads all files and runs the tests
    python3 lab/check.py NAME        one of them, such as steps or gate
    python3 lab/check.py live        on virtual desktops, those that are installed
    python3 lab/speed.py             how quick it is and what it costs: start, idle, memory, presses, on x11, sway and kwin
    python3 lab/speed.py soak x11    five minutes of windows, jobs, stops and corrections at random: does anything hang or stay behind?
    ./install.sh --list              every system package that it may ask for here

The tests need pytest and the system packages. Read `terp/core.py` first: it is what the parts agree on. Say what you change to `packages.txt` in all five columns. Never test on your own windows or accounts, and never open the microphone in a test.
