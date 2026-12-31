# For coding agents

## Windows voice interaction

Make a clear request from the local user work by voice, including the follow-up and result. A button may offer the same action. Never make a click or a repeated confirmation the only way to finish an ordinary direct handoff. Keep sensitive actions and permissions under their existing controls. A service suggestion, screen, agent reply or inbound tool call cannot stand in for the user.

For direct harness work, ask only for missing or ambiguous details. Bind a short answer to the question already presented and recheck the target before dispatch. Stop, lock, private scope and cancellation take precedence. Report the actual state. Sent means the harness accepted the request, and only a verified answer is a result. Keep the chip brief and free of request and reply text.

Exercise the production Session path with an isolated profile, including an ambiguous target, Stop, delayed delivery and a failed handoff. Assert one delivery and spoken readback on success, zero unintended deliveries and no false success. Run lab/agent_voice_test.py and the bar startup checks for changes to this path.

TerpPilot is a voice assistant for Windows that works in the user's own apps. Python runs it (`src/app.py`), and an Electron window shows a small bar. People: see [README.md](README.md).

## Set it up for someone

1. **Check the PC, then get the files.** On a Mac, stop here and follow [mac/README.md](mac/README.md): it is another program. On Linux, stop here too and follow [linux/README.md](linux/README.md): that one is a preview, tested on virtual desktops, and two people have told us how it went on real PCs. For this one it has to be Windows, in the user's normal session: not WSL, not a container, not over SSH. `git clone https://github.com/OnlyTerp/TerpPilot` into a folder that can stay, or download and extract the TerpPilot ZIP of the [newest release](https://github.com/OnlyTerp/TerpPilot/releases/latest). Do not start the one-line installer as `powershell -Command "irm ... | iex"`: malware uses that form, and virus scanners stop it whatever the script does.
2. **Ask two things**, unless they already said:
   - *What should do the thinking?* `claude` (their Claude plan, best tested), `chatgpt` (their ChatGPT plan), `local` (a model on their PC), `api` (a key) or `none` (short commands only, no account; they connect something later).
   - *How do they want to talk to it?* `chatgpt` (live voice, sounds best, needs a ChatGPT plan), `local` (Whisper and Windows' own voice: their speech stays on the PC, and it was the quickest one measured) or `none` (typing). A better voice or other ears on a speech server of their own come later, on the settings page: [docs/LOCAL.md](docs/LOCAL.md#4-give-it-a-better-voice-or-other-ears).
3. **For `local`, look first:** `nvidia-smi` for the card, and which server runs (Ollama 11434, LM Studio 1234, llama.cpp 8080, vLLM 8000). Read [docs/LOCAL.md](docs/LOCAL.md) for models by card size. Ask before you download a model: they are many gigabytes.
4. **Say what will be installed and get a yes**, because `-Yes` accepts it all: Python packages in `.venv`, Electron, [Cua Driver](https://cua.ai/docs/cua-driver), speech models, and, if they are missing, Python, Microsoft's Visual C++ runtime, Claude Code or Codex. Node.js is not needed. It takes about 3 GB. With an NVIDIA card of 6 GB or more (14 GB if a local model shares it), another 2.8 GB to download for hearing with it: `-Gpu off` leaves that out.
5. **Run it** from the repository's folder. It asks nothing with `-Yes`. Give the command 30 minutes, or run it in the background: most of it is downloads. If it was cut off, run it again: it goes on where it was. If Windows asks for permission, for the Visual C++ runtime, the user answers. On a PC without winget setup cannot get that runtime: it shows the link, and the user installs it.

   ```powershell
   .\install.cmd -Brain claude -Voice chatgpt -Yes
   .\install.cmd -Brain claude -Voice local -Yes
   .\install.cmd -Brain none -Voice local -Yes
   .\install.cmd -Brain local -Voice local -Model MODEL -Yes
   .\install.cmd -Brain local -Voice local -Address http://127.0.0.1:8080/v1 -Model MODEL -Yes
   .\install.cmd -Brain api -Address https://openrouter.ai/api/v1 -Key OPENROUTER_API_KEY -Model MODEL -Voice local -Yes
   ```

   `-Gpu on|off` decides whether the card or the processor does the hearing, `-Shortcut` puts it on the desktop too (it is always in the Start menu), `-Keep` leaves the settings alone. `-Key ANTHROPIC_API_KEY` needs no `-Address` and no `-Model`, `-Key OPENAI_API_KEY` no `-Address`. With `-Yes` it stops, and says what to do, where a person would have to decide: no model server runs or it has no model (it neither starts one nor downloads a model), it has several models and there is no `-Model`, or the only one runs in Ollama's cloud. It does not start TerpPilot either.

   It ends with 0 when all is there or only a sign-in is missing, and with 1 when it stopped or something else is missing: its last lines say what. With `-Brain api` and a key that is not set yet, 1 is normal: go on with step 6.
6. **Check it:** `.venv\Scripts\python src\doctor.py --json` gives `{"ok": true, "checks": [...], "next": null}`. It ends with 0 when `ok` is true, 2 when only a sign-in is missing, 1 otherwise. Each failed check has a `fix`, and `next` is the one to start with. Do it and check again, until only step 7 is left. Where a `fix` names `install.cmd`, add `-Yes`, or it asks. A check with `"needed": false` is only advice. For `api`, once the key is there, add `--ask`: one small question to the model, which costs a little. Only that shows that it answers.
7. **Leave these to the user:** signing in, and setting a key. If only `Signed in to ...` or `Key in ...` fails, start the app (step 8). For a sign-in it shows a **Sign in** button that opens Claude Code's or Codex's own sign-in, and goes on by itself afterwards. If Claude Code or Codex is not there, the same button offers to install it first, when winget or npm is on the PC. For a missing key the bar has a **Set key** button, which opens Windows' own window for environment variables: they click New, take the name that the bar shows, and put the key under Value. It goes on by itself then. A key that replaces a wrong one counts after a new start.
8. **Start it:** `.\start.cmd`. Tell them: press **Ctrl+Alt+L** and talk, press it again to hang up, say "stop" to stop. With typing only: press **Ctrl+Alt+K** and type. The first time, the bar itself gives them three things to try, and [docs/FIRST.md](docs/FIRST.md) has ten.

**To update it later:** the user says "update yourself" to it. You cannot start that for them. What you can do: ask them to close it (its icon next to the clock, Quit), then run `cmd /c ".\update.cmd < nul"`, which asks nothing and does not start it. Settings and history stay.

**Something is missing or broken:** with TerpPilot closed, `.\install.cmd -Keep -Yes` puts it back and leaves the settings alone. It installs missing programs too, so step 4 counts here as well.

**To remove it:** the user runs `remove.cmd`. It asks about each thing, and some of it cannot be brought back, so leave the answers to them.

**If security software stops a step:** tell the user what it said and which step it was, and stop there. Never add an exclusion, never switch protection off, and do not try the same thing in a disguise. [docs/PROBLEMS.md](docs/PROBLEMS.md) has the answer for people.

### Never

- Never ask for, print or store an API key or password. `-Key` and `key =` take the **name** of an environment variable.
- Never turn on "Let other agents use this PC" for them, or edit `data/settings.json` to do it. That switch is theirs.
- Never turn on "Use it from your phone" for them, and never pair a phone or press Allow for one. That is theirs too: [docs/PHONE.md](docs/PHONE.md).
- Never turn on "Start with a phrase" or "Start with Windows" for them, and never write either into `data/settings.json`: the first keeps the microphone open between calls. They choose that themselves, in setup or in the settings. With `-Yes` setup leaves both off.
- Never answer an approval for them, and never weaken the approval rules to make something pass.
- Never commit `data/`. It holds their calls and memory.

## Use the PC through TerpPilot

If the user wants you to look at windows and work in them, see [docs/AGENTS.md](docs/AGENTS.md): MCP or a command line, off until they switch it on.

## Teach it something new

Search [docs/COMMANDS.md](docs/COMMANDS.md) and `src/` first: TerpPilot may do it already. If not, do not edit `src/` for a new ability. Make an add-on: `.venv\Scripts\python kit\kit.py new NAME --kind KIND` (`says`, `keeps`, `site` or `acts`), then follow [kit/GUIDE.md](kit/GUIDE.md) until `.venv\Scripts\python kit\kit.py check NAME` passes. Never run `check` or `try` on somebody else's add-on that nobody has read, and leave switching one on to the user.

## Where things are

| | |
|---|---|
| `src/app.py` | the program: calls, window, timers |
| `src/start.py`, `src/stage.py`, `src/atlogin.py` | starting the program, starting its Electron windows, and starting when the user signs in to Windows |
| `src/pilot.py` | runs a request: plan, act, check. The approval rules are here |
| `src/accounts.py`, `src/chatgpt.py` | whether Claude Code and Codex are signed in, and starting their own sign-in |
| `src/brain.py`, `src/parts.py` | the models, and which part is used |
| `src/busy.py` | a model server that is busy, loading or set up a little wrong: whether to ask once more, and what to say. Keeps a model in Ollama loaded while it is used |
| `src/offline.py` | started without its model: short commands work, and the brain joins when it is back |
| `src/spare.py` | the second model that takes over while the first cannot be reached or its limit is used up |
| `src/fallback.py` | another brain for a while, after a yes, when a plan is used up |
| `src/receipts.py` | what the user said yes and no to, read back from the call logs |
| `src/manytabs.py`, `src/bykeys.py` | closing several tabs at once, and "show me how" with the keyboard alone |
| `src/steps.py` | reads what a model writes, step by step and while it is still writing: short lines from Claude and ChatGPT, JSON from the rest |
| `src/small.py`, `src/line.py` | help for small local models, and noticing that the internet or a model server went away |
| `src/effects.py`, `src/envelope.py`, `src/disguise.py`, `src/toolrisk.py` | what the approval rules ask: what a press does, what the user never named, hidden tricks, tools of MCP servers |
| `src/proof.py`, `src/saves.py`, `src/truth.py`, `src/heed.py` | whether a press worked, whether something is really saved, whether all that was asked is done and no more, and whether what was filled in is what the user said |
| `src/asking.py`, `src/files_kept.py` | what a program asks in the middle of a job: which questions are answered here, which go to the user. And whether the file he wanted is really on the disk |
| `src/exactfile.py` | a new table, document or slides under a name, written as a file, and the document in front as another kind of file |
| `src/plain.py`, `src/undo.py` | what the user is told when something did not work, and taking things back |
| `src/handover.py`, `src/overlay.py` | waiting for what only the user can do, such as a password, and recognising cookie notices and popups |
| `src/privacy.py`, `src/sent.py`, `src/meter.py`, `src/memory.py` | what is kept and forgotten, what the models were sent, what it cost, what it knows about the user |
| `src/silent.py`, `src/veil.py` | no microphone and no sound, and keeping private things off a screen that others can see |
| `src/choices.py` | the settings page: tries a new part before it replaces the old one |
| `src/voice.py`, `src/speech.py`, `src/ears.py` | live voice, local voice, speech recognition |
| `src/parakeet.py` | Parakeet as the ears on this PC: its files, how it reads a phrase, and when Whisper does it instead |
| `src/scribe.py` | ElevenLabs as the ears: what is sent, and when this PC hears by itself |
| `src/phones.py`, `src/phonedesk.py`, `src/qr.py`, `src/ui/phone.html` | the phone as a remote control: the door and who gets in, what a phone may do here, the code it scans, and its page |
| `src/nearby.py` | speech servers: hearing and talking with models that run in another program or on another PC |
| `src/alike.py` | which one of several controls with the same name: the words the brain is told beside them |
| `src/spots.py` | "the button at the bottom left": which controls lie there, told to a brain that sees no picture |
| `src/placed.py` | rewriting: what kind of place the marked text stands in |
| `src/deck.py` | pause, play, next, ads, and moving a video: which player is meant, the one in front first |
| `src/playit.py` | "play that", "the second one", "put on some jazz", "loop this": what can be played on the page in front, which one is meant, and whether it plays |
| `src/pagelist.py` | the one answer to which list on a page is the page's own, and with it "open the second one", "the cheapest", "in the left list", "star next to that", "the green button", "close that" |
| `src/onhand.py` | an ordinary press on something that shows, when the brain gave up on it without a try |
| `src/fault.py` | where something went wrong, as a code for the report: kinds and places, never a message |
| `src/ledger.py` | how far one long request got: what the brain is told of it in every question, going on with it after a stop or a restart, and nothing sent twice. Kept like the run of a routine, see `src/course.py` |
| `src/lastlook.py` | a job with several parts: his words as a list of points, how the folders and programs looked before, and whether each point is so at the end, before he hears "done" |
| `src/made.py`, `src/gameparts.py` | a job over several programs: the list of what it made and where, which every later step and the end go by; and what comes into a Godot scene from outside: sheets, sounds on an event, models at their size |
| `src/onejob.py`, `src/filework.py` | a job of several parts: his answer to a question about it and his change of mind go on with it; and its steps for text files, folders and commands |
| `src/allofit.py` | whatever the brain gets only in part says so, with the step for the rest; counting, adding up and finding all is done here over the whole of a file or table; an answer that rests on a part says that |
| `src/presets.py` | what a form had chosen by itself before it is sent: chosen from his words, or named on the card and at the end |
| `src/ownwork.py` | the list of what a job made: its own scripts lie in the scratch folder and go when it ends, however it ends; nothing among his files ever goes by itself: what a command left there is named, and only his yes puts it into the Recycle Bin |
| `src/earlier.py` | the orders before this one are over: what the brain hears of them, and a step that belongs to one of them is left |
| `src/rowbook.py` | which rows went into a form, so that a list that was cut off is not entered twice without a word |
| `src/reflex.py`, `src/words.py` | short commands that need no model |
| `src/sums.py` | sums, units, dates and the time, answered without a model |
| `src/tradinghours.py` | when the American stock exchanges are open, worked out from their calendar |
| `src/nowfacts.py` | what changes with time (prices, rates, scores, versions): an answer has to rest on something that was read, or it is looked up, or it says that it does not know |
| `src/begun.py` | which first parts of a longer request are done while the user still says the rest, and what becomes of them |
| `src/tastes.py` | the user's own names for things, their pages, the apps and the browser they prefer, and who is in which app, read out of their notes |
| `src/before.py` | "the coin from yesterday", "like last time", "the usual", "message Sam": what they did before, read out of the logs and the notes, and asked once where nobody knows |
| `src/notices.py` | what they ask for again and again, counted and offered, never set up by itself |
| `src/recalls.py` | what it knows about one topic, and forgetting that or what it learned |
| `src/tongue.py`, `src/languages.toml`, `src/languages/`, `src/offer.py` | languages other than English: what is understood and said, and the offer to somebody new. The words are in the second and in the folder, one file for each newer language: [how to add one](src/languages/README.md) |
| `src/likely.py`, `src/speakers.py`, `src/whose.py`, `src/wake.py`, `src/aloud.py` | names on the screen as a help for hearing, telling the PC's own sound from the user, whether a yes came from another voice, the start phrase, how text is read out |
| `src/twins.py` | short commands that sound alike: "undo that" and "and do that", told apart by the sound and by what has just happened |
| `src/desktop.py`, `src/page.py`, `src/hands.py` | windows, web pages, clicks and typing |
| `src/dictate.py` | writing by voice: from what was heard to what stands in the box. The files below down to `src/lastsaid.py` each do one part of it, by rules and without a model |
| `src/meant.py` | is a word a command here, or only itself: "comma", and "the the" |
| `src/restart.py` | sentences begun twice, and slips put right |
| `src/figures.py` | numbers, dates, money and addresses in digits |
| `src/signs.py` | symbols and emoji by their names |
| `src/outline.py` | lists, check boxes and headings |
| `src/formboxes.py` | boxes of a form, and comments in code |
| `src/joins.py` | how new words join the text on both sides of the cursor |
| `src/shapes.py` | ages, blood pressure and times of day, written the usual way |
| `src/lastsaid.py` | what was dictated last, for "paste what I said" |
| `src/asks.py` | rewriting marked text (`src/rewrite.py`): the orders that people say |
| `src/plainly.py` | orders about marked text that need no model |
| `src/whichpara.py` | which one "the second paragraph" is: the title, headings and empty lines do not count |
| `src/facts.py` | does the new text still have the numbers, names and dates of the old one |
| `src/placed.py` | what kind of place the marked text stands in, for the model |
| `src/onward.py` | "even shorter", "the first version": going on without marking again |
| `src/lazy.py` | patterns that are only built when they are first used, so that the program starts sooner |
| `src/appbook.py`, `src/book/` | pages, searches and shortcuts of certain apps, one small file each. `python lab/appbook_test.py NAME` checks one, on any system |
| `src/native.py`, `src/fresh.py`, `src/byname.py` | small Windows calls, whether a window changed since it was read, and controls that are not there yet |
| `src/pointat.py`, `src/went.py` | what the mouse was on when the user said "this", and whether they went to a window themselves or it just came up |
| `src/borrow.py` | using the clipboard for a moment and giving it back as it was |
| `src/points.py`, `src/kinds.py`, `src/remarks.py` | a new point of a list in a text of letters; changing a text on a page line by line so that its lists and headings stay; whether a comment in code stands where he said and the code is as it was |
| `src/sight.py`, `src/eyes.py` | windows that paint themselves: text recognition, and boxes and icons in the picture |
| `src/knobs.py`, `src/chords.py`, `src/strokes.py`, `src/carry.py`, `src/held.py` | menus, dates and sliders, shortcuts, dragging and drawing, real drag and drop, keys held down |
| `src/terminal.py`, `src/java.py`, `src/jab.py`, `src/tk.py`, `src/gecko.py`, `src/deaf.py` | what needs a way of its own: terminals, Java programs, Tk programs, Firefox and its relatives, and programs that ignore keys or clicks in the background |
| `src/letgo.py` | a stop does not wait for a call that nobody can end, such as Windows describing a page of thousands of lines: that call is left behind, and nothing it does later counts |
| `src/host.py`, `src/extras.py` | built-in abilities, and add-ons from others. `ADDONS` in the first lists the built-in ones: `draw` is `src/draw.py`. The rows below are mostly these |
| `src/recipe.py` | an add-on without Python: sentences and steps in words, in its `addon.toml` |
| `src/fence.py`, `src/sites.py`, `src/options.py` | what an add-on's Python can reach, the sites it named, and what the user can set in it |
| `src/door.py` | calls to the abilities go through here, so that one that breaks or hangs costs only its own answer |
| `src/reader.py`, `src/papers.py`, `src/quiz.py`, `src/redpen.py`, `src/slips.py` | questions about a window or the user's documents, a test on the text in front, and mistakes in a text before it goes out |
| `src/office.py`, `src/gdocs.py`, `src/pdfform.py`, `src/pdfpage.py`, `src/mailweb.py`, `src/mailapp.py`, `src/mailstore.py`, `src/agenda.py`, `src/ics.py` | Excel, Word and LibreOffice, Google Sheets and Docs, PDF forms, web mail, the mail programs on this PC and what lies in them, the calendar |
| `src/bugmate.py`, `src/bugcause.py`, `src/bugrun.py`, `src/bugpreview.py` | the error in front of him: what it means, one small correction, and running the same thing before and after |
| `src/drafting.py`, `src/story.py`, `src/draftwords.py`, `src/deckfile.py`, `src/paperfile.py`, `src/brand.py`, `src/critic.py`, `src/pageproof.py` | slides, offers, letters and more from notes: the way of an order, the words and what may stay of them, the presentation, the document, the user's own look, and the check of every page by measure and by eye |
| `src/across.py`, `src/bulk.py`, `src/rest.py`, `src/count.py`, `src/surf.py`, `src/pickers.py` | work across windows, whole lists, repeating a row the user did, counting aloud, finding things on pages, file windows |
| `src/system.py`, `src/tidy.py`, `src/space.py`, `src/chores.py`, `src/fixit.py`, `src/pulse.py`, `src/programs.py`, `src/tweaks.py` | files, clipboard and power, disk space, small jobs, repairs, what the PC is doing, installing programs, Windows settings |
| `src/pc.py`, `src/when.py`, `src/bell.py`, `src/lists.py`, `src/weather.py`, `src/inbox.py` | sound and timers, clock times, ringing while closed, lists and notes, weather, notifications |
| `src/habits.py`, `src/teach.py`, `src/lesson.py`, `src/pins.py`, `src/react.py`, `src/skills.py` | routines, watchers and schedules, learning by watching, lessons to share, notes that wait, pressing at the right moment, SKILL.md folders |
| `src/rehearsal.py`, `src/ui/practice.html` | "let me practise": the first two minutes in a made-up chat. While it is open his words go there and nowhere else |
| `src/gameseat.py` | where the small game opens beside the bar, and whether he is playing in it |
| `src/wrappers.py` | what comtypes writes the first time to speak to Windows' accessibility, made by one program at a time and never half |
| `src/jobs.py` | "what was I doing?": one list over the parts that have jobs, with go on and forget. It keeps nothing itself; `add` takes one more store |
| `src/problems.py` | the problems the bar can name, and the one button that helps with each |
| `src/late.py` | requests whose time went by, and what waits behind the one that is running |
| `src/backup.py`, `src/copies.py`, `src/scheduler.py` | backups that go on while TerpPilot is closed: arranging them, the small program that copies, and Windows' own scheduler |
| `src/roblox.py`, `src/studiobuild.py` | Roblox Studio: short orders, and the small builds that are ready |
| `src/studiojob.py`, `src/studiolive.py`, `src/studiofix.py`, `src/studiolint.py` | changes, traces and repairs in a Roblox place that is already large |
| `src/draw.py`, `src/diagram.py`, `src/script.py`, `src/scene.py`, `src/guide.py`, `src/follow.py` | marks and diagrams on the screen, pointing the way step by step, following a video |
| `src/easel.py`, `src/things.py`, `src/craft/lessons.json` | the picture of an explanation: where everything stands in each form, what things look like, and one good answer for each form that the model gets to see |
| `src/playtest.py` | the loop of somebody who makes a game, a site or a program: run it, hand what is wrong to the coding agent, run it again, go back |
| `src/agents.py`, `src/agent_connect/`, `src/workers.py`, `src/waits.py`, `src/deeds.py`, `src/agentlog.py` | messages to the user's Claude, Codex, Antigravity, OMP, T3 Code and Tern apps, background agents, agents that wait for an answer, what an agent really did, and what each was told and answered |
| `src/outside.py`, `src/callers.py`, `src/terppilot.py`, `src/servers.py` | other programs using this PC through TerpPilot, and TerpPilot using MCP servers |
| `src/rewrite.py`, `src/styles.py`, `src/digits.py`, `src/access.py`, `src/narrate.py` | changing marked text, saved texts, numbers on controls, screen readers, saying again what happened |
| `src/media.py`, `src/tunes.py`, `src/listen.py`, `src/captions.py`, `src/hearsay.py`, `src/meetings.py`, `src/callnotes.py`, `src/minutes.py`, `src/voiceprint.py`, `src/obs.py`, `src/onair.py`, `src/gaming.py`, `src/gamefeed.py` | editing recordings, music, what the PC plays, live captions, listening for a name, calls, notes of a call (writing it down, who took on what, whose voice), OBS and streams, games |
| `src/planes.py` | `doctor.py --offline`: what works without the internet |
| `src/digits.py`, `src/pointer.py`, `src/dwell.py`, `src/keys.py`, `src/menuing.py`, `src/windowing.py`, `src/scrolls.py`, `src/formfill.py`, `src/headings.py`, `src/retouch.py`, `src/spelling.py`, `src/ease.py`, `src/unhurried.py` | working without hands or without the screen, all without a model: numbers, the mouse, keys, menus, windows, scrolling, forms, headings, changing text, spelling, Windows' own help, more time to speak |
| `src/trail.py`, `src/sitesearch.py`, `src/results.py`, `src/gather.py`, `src/sift.py`, `src/checkout.py`, `src/webstate.py`, `src/tabkeeper.py`, `src/formcheck.py` | web pages without a model: next page, searching a site, the cheapest, several pages of results, filters, a cart, pages that do not load, tabs, forms that do not go through |
| `src/manyeyes.py`, `src/manyhands.py`, `src/manyforms.py`, `src/manysearch.py` | several windows at once: reading, switches and fields, forms, searches |
| `src/horizon.py`, `src/quick_turn.py`, `src/chess_rules.py`, `src/chess_history.py` | jobs that may take as many turns as they need, one quick turn in one window, and a chess board |
| `src/engine.py`, `src/enginewords.py`, `src/godot/` | game engines by voice: what is done, what people say, and the helper inside Godot |
| `src/roblox.py`, `src/studiobuild.py` and the `.luau` files | Roblox Studio, and the checked builds in a new Baseplate |
| `src/projectstart.py`, `src/projectrun.py`, `src/pointfix.py`, `src/webspot.py` | a new project with its folder and preview, and "make this button bigger" in the preview of a site |
| `src/termflow.py`, `src/frontterm.py`, `src/codewindow.py`, `src/codevalue.py`, `src/deskwork.py` | terminal lines that go without a question, writing into VS Code, a named number in a file, and short requests about the document in front |
| `src/workbook.py`, `src/paperwork.py`, `src/register.py`, `src/briefing.py`, `src/assets.py` | the table in front, documents marked in File Explorer, rows for a list of invoices, a summary or slides, game files marked in File Explorer |
| `src/teamchat.py`, `src/charts.py`, `src/markets.py`, `src/market.py` | Slack, Discord and Teams, price charts and pages of pairs, and a price read from a search |
| `src/ramble.py`, `src/recall.py`, `src/addressed.py`, `src/agentdesk.py` | messages to agents: thinking aloud put in order, taking one back, "Hey Hermes", "what is everyone doing?" |
| `src/proofs.py` | what would prove each part of an order (the timer in the list, the file on the disk, the value in its box), looked up before "done" is said of that part; what nothing can show is named |
| `src/takeback.py` | which part of his order a "without the milk" or "not that one" takes back; `src/bars.py` keeps it by the time he spoke and holds it before each act |
| `src/mandate.py`, `src/hisorder.py`, `src/onlyasked.py` | the gate for every step that a model writes: what each kind of step can do, whether his own words order that, and what he is asked when they do not. A kind of step that is not in its table is refused, and `lab/mandate_traps_test.py` is red until every act has been read and named |
| `src/unasked.py`, `src/settled.py`, `src/bars.py`, `src/stepfresh.py`, `src/physical.py` | what the user did not mention stays, what goes out waits for what came before, "don't save it", whether a control is still the one that was chosen, and the real mouse and keyboard as the last way |
| `src/turnon.py`, `src/addon_words.toml` | the offer to switch on an add-on that fits what was asked |
| `src/hello.py`, `src/welcome.py` | the first minute, and the page of the installer |
| `src/configure.py`, `src/doctor.py`, `src/install.ps1`, `get.ps1` | setup, update and health check |
| `src/renew.py`, `src/swap.py` | "update yourself": it fetches and checks a release, and puts it in place or back |
| `src/signed.py` | whether the owner signed an update. No key is set yet: [docs/SIGNING.md](docs/SIGNING.md) |
| `src/ui/`, `src/shell/` | what is on the screen |
| `VERSION`, `CHANGELOG.md` | which version this is, and what is new in it. Only the owner publishes one, with `lab/release.py` |
| `lab/`, `kit/`, `docs/`, `results/` | tests, add-on kit, guides, scores |

## Change the code

- `.venv\Scripts\python -m pip install -r lab\requirements.txt` once. Then `.venv\Scripts\python lab\check.py` before every commit: it reads all files and runs every test that needs no model and touches nothing on the screen. `lab\check.py quick` only reads, in seconds.
- On Linux, `python lab/elsewhere.py lab/lists_test.py` runs one test with a stand-in for Windows, and `python lab/elsewhere.py all` the whole list (`all part 1/6` for a sixth of it). It says passed, failed, needs Windows or timed out, and only the first is a pass. `pip install numpy psutil` is enough for the commands and the guides; other tests name the package they miss. To see what a change broke: `all --keep before.json` without it, then `all against before.json` with it. It is a first look; `lab/check.py` on Windows is what counts.
- No Windows at hand? `bash lab/wine/setup.sh`, as root in a Debian or Ubuntu container that you can throw away, installs Wine and a Windows Python. Then `wintest "$PWD" "digits_test.py"` runs a test. It has no Chrome, Electron, UI Automation or sound, so GitHub's Windows machines stay the real check.
- Anything that opens windows runs through `lab/aside.py`, on an invisible desktop: `python lab/aside.py lab/quick.py`. It starts only on a test machine, see `lab/testpc.py`. Never set `TERPPILOT_LAB_DESKTOP` on a PC that somebody uses, and never put its mark there.
- Never open the microphone in a test, and never test on the user's real windows or accounts.
- A change to what needs a yes needs a test in `lab/voice/rules.py`.
- `mac/` is a program of its own, in Swift, and shares no code with the rest. Everything here is about the Windows version.
- `linux/` is a program of its own too, in Python, and shares no code with `src/`. Start with `linux/terp/core.py`, and run `python3 lab/check.py` in `linux/` before every commit there.
- `android/` is the start of a program of its own too, in Kotlin, and shares no code with `src/`. The app itself is only a launcher screen so far. Start with `android/README.md`, and run `python lab/check.py` in `android/` before every commit there.
- Windows only, Python 3.11 or newer, no new package without a good reason and a line in `NOTICE`.
