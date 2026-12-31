# Coming from TerpPilot for Windows 0.5.4

The Mac app is a separate Swift program. This compares the [Windows voice guide](../../docs/COMMANDS.md), its [coding](../../docs/CODING.md), [game](../../docs/GODOT.md) and [hands-free](../../docs/HANDSFREE.md) commands, and the [add-on catalog](../../docs/GALLERY.md) by ability. You don't install the Windows program on a Mac. The Windows doctor requires Windows. Some of its Python helpers can find a process or a command on other systems, and Godot can export **to** macOS. None of those loads a Windows ability into the Mac app.

- **Mac** means there is a Mac command. **Mac · model** means you can ask the Mac planner to work with visible controls, not that it has the Windows integration. A model or a particular app may still be unable to do it.
- **Windows** means the named TerpPilot feature isn't in this Mac app. The example is a request to the assistant, not text to dictate. A refusal is not a successful action. For similar names, the distinction matters: a helper is **not** your existing chat, Quiet is **not** microphone-off, and a menu press is **not** a successful build.
- **Read** means checked in the Mac source or manual, not exercised here. Source names below are under [TerpCore](../Sources/TerpCore) or [its built-in commands](../Sources/TerpCore/Knacks). **Runner** means a focused Swift test on GitHub macOS 26, with synthetic transcriptions and app controls. It tests the specified command or refusal, not every paraphrase, live audio, a signed-in account or an installed third-party app.

## Commands where the Mac answer matters

The examples below are in [MacParityTests](../Tests/TerpCoreTests/MacParityTests.swift). **Runner** here means the exact example or its named test case, in English. For the Windows-only cases the test gives the planner an incorrect “Done” to return and checks that TerpPilot instead explains the limit aloud, without asking the planner or taking a desktop action. The live Quiet control, unlike the test harness, displays its explanation silently.

| Try saying | On Mac | Before → current answer or action | Evidence |
|---|---|---|---|
| “Open a new terminal tab”, “New terminal window” | Mac | Could fall through to the planner → requests Terminal's Shell menu command, only in Apple Terminal. | Runner: menu path, no success claim with unchanged controls. |
| “New terminal here”, “Open the command palette”, “Go to the definition” | Mac | Could miss the editor command → requests Terminal, View or Go in the foreground VS Code window. | Runner: exact menu, ignores a matching History entry. |
| “Run it”, “Play this scene” | Mac | Could miss or guess the target → asks before Run Project or Run Current Scene in Godot, using the menu or one named native toolbar button. | Runner: decline, changed project, incomplete speech, missing/duplicate command and wrong app. No blind function key. |
| “Ask Claude as a helper to explain TCP”, “Have Codex as a research helper compare Swift and Kotlin” | Mac | No single named route → starts a new text-only helper, not an existing chat. Codex selects the ChatGPT provider. | Runner: helper selection and rejection of “run the build”; provider sign-in not tested. |
| “What's my tab count?” | Mac | Missed the question or counted a partial strip as one → counts only verified native tabs in this window. If the tab bar is hidden, says it can't count. | Runner: partial strip, complete native retry, empty bar. |
| “Dock the current window to the left half”, “Snap the active window to the right half” | Mac | Could misread the target → places the front window, no app called “active”. | Runner: destination and half. Read: Layouts for corners, thirds, other monitors and saved layouts. |
| “Make a note called Paint colours that says hallway in sage green”, “Make an Apple note called Sprint”, “In Apple Notes, create a note called Sprint that says ship Friday” | Mac | Could miss the Notes request → uses the Notes action, separating title and text. | Runner: action, title, body, rejects a second instruction and an Obsidian target. Read: ApplesMac uses Automation. |
| “Start a new note in Apple Notes, title it Atlas, no body text” | Mac | Could write the instructions themselves as a new note → requests a note titled Atlas, with no text. Notes uses its first line as the name. | Runner: a single request, no body or selection; rejects extra words in readback. Read: after the write the app checks the title and text, then repeats the name and a short text preview. |
| “Add a reminder called Water plants with no body to Apple Reminders”, “Add an event called Design review with no body to my calendar tomorrow at noon” | Mac | Keeps the name separate from the instructions, date and time. Calendar asks before saving. | Runner: extracted name and Calendar preview. Read: EventKit. |
| “Make a note in Apple Notes called April in the folder Family”, “… and pin it” | Mac (limited) | Stops before writing, rather than adding those words to the text or guessing a destination. This Mac command cannot select a Notes folder or pin the item. | Runner: no service request or planner fallback for Notes, Reminders and Calendar. |
| “Pause this video” | Mac | No page-specific pause → requires one enabled Play/Pause button on a fully read page. Only confirms the same button changing state on the same page. | Runner: changed, ignored, already paused, ambiguous and partial page. Read: Play, Resume, Mute and Unmute use this route too. |
| “Pause”, “Play” without naming a player | Mac (limited) | An unknown audio state could flip the media key the wrong way → leaves it alone. | Runner: unknown and known state decisions. Read: a global media, skip or brightness key without feedback is reported as unverified. For a specific player, name Music or Spotify. |
| “What's waiting?”, “Do the last one first”, “Give me more time to speak” | Windows | No Windows queue inspection, reordering by voice or command for a longer listening pause. | Runner |
| “Take a screenshot of this window”, “Share this window” | Windows | Doesn't substitute a desktop screenshot or start screen sharing. For a window capture press Shift–Command–4, then Space and choose the window. | Runner |
| “Run git status in this window and tell me what it says”, “Which branch am I on?”, “Do I have anything not pushed?” | Mac (limited) | Ask from the project folder in Finder or a Terminal window that reports its folder. Check both command and folder before saying yes. The command runs separately. No project guessed from a title. | [Project checks](../Tests/TerpCoreTests/MacNextProjectTests.swift) |
| “Run the tests and push if they pass” | Mac (limited) | One approval for tests. Only after success, another approval for `git push`. Stop, No, a failure or a change of window or folder blocks the next step. | [Project checks](../Tests/TerpCoreTests/MacNextProjectTests.swift) |
| “Why is the build red?” | Windows | No build-service connection. | Runner |
| “Give this error to Claude and have it fix it”, “Which scenes use the coin?”, “Read the latest Unreal editor log” | Windows | No agent handoff or project inspection. | Runner |
| “When Sam writes read it to me”, “What did I miss in my notifications?”, “What did you learn from me?” | Windows | No notification watching, backlog or task learning from past activity. | Runner |
| “Start a pomodoro”, “Make a checklist called packing”, “Keep score for Sam and Alex”, “Give Anna and Ben two minutes each” | Windows | No corresponding Windows add-on or shared state. Timers and lists are separate. | Runner |
| “I spent 12.50 on lunch”, “I lent Sam my drill until Friday”, “Track running for me as a habit”, “Keep track of when I water the plants” | Windows | Doesn't log finances, loans, habits or maintenance. | Runner |
| “Turn off the office lights”, “How is the air quality in Lisbon?”, “Search my Work vault for Roadmap 42” | Windows | No connected home, air-quality or Obsidian service. | Runner |
| “What have I copied today?”, “Where did I see that article about heat pumps?”, “Go on with the lighthouse book where we stopped yesterday” | Windows | No clipboard history, browsing trail or saved book position. | Runner |
| “Start the practice world with my Minecraft teammate”, “Blender move this up two meters” | Windows | Neither game teammate nor Blender bridge is available. | Runner |
| “Watch my Codex sessions …”, “Handle my sessions while I'm gone” | Windows | No existing-session monitor. Can watch for text in an open window instead. | Runner |
| “Tell Claude Code to fix the build”, “Hey OMP …”, “Go to the login one in Tern”, “Catch me up on Codex” | Windows | No directing, routing between, navigating or reading history from existing coding agents. | Runner. Read: same limit for Hermes, Antigravity, T3 Code and PR threads. |
| “Show me what the agent changed”, “Show me before and after”, “Connect Roblox Studio”, “Tell me when I respawn” | Windows | No agent review snapshots, Studio connector, Counter-Strike 2 or Dota 2 game feed. | Runner |
| “Switch to the BRB scene in OBS”, “Am I live in OBS?” | Windows | No OBS control or live status. Opening OBS is a different request. | Runner |
| “Cut the first ten seconds off my last recording and add subtitles”, “Make three short vertical clips of the best parts” | Windows | No recording editor, highlights or subtitle export. | Runner |
| “Tell me when they say my name”, “Take notes on this call”, “What did we decide on this call?” | Windows | No app-audio listener, recording replay or call transcript. Can summarize text you supply. | Runner |
| “Put captions on this video”, “Translate this Spanish stream into English”, “Follow this video with me” | Windows | No live caption overlay, stream translation or synchronized lesson. | Runner |
| “Close the duplicate tabs”, “Close everything except my mail and this one”, “How many tabs do I have open across all windows?” | Windows | No bulk close or cross-window inventory. Try the current window count. | Runner |
| “Watch me do this …”, “Make a lesson out of that”, “Make a skill out of what we just did”, “What have you noticed?” | Windows | No recording, learning, proposing or exporting work from observation. Explicit routines are separate. | Runner |
| “Let me count into this table”, “I'll do the first one, you do the rest”, “Make a pie chart of this” | Windows | No spoken inventory mode, row learning or data plots. | Runner |
| “Send this to my phone …”, “Read my notifications”, “Count my hours”, “Install the Obsidian add-on” | Windows | No phone relay, notification reader, app-time tracker or Windows add-on loader. | Runner |
| “Turn on the magnifier”, “Click when I rest the mouse” | Windows | No Windows accessibility controls. Try macOS Zoom or Dwell Control. | Runner |
| “What did I say yes to today?”, “How much of my plan have I used?”, “Back up my documents every Sunday” | Windows | No decision ledger, plan balance or unattended backup service. | Runner |
| “Be silent from now on” | Windows | Quiet mode could be mistaken for microphone-off → explains that replies are silenced, not the microphone. End the call and disable wake listening yourself. | Runner: core response. Read: Assistant shows the notice without speaking. |

A command that can't find a unique control should stop, not guess a shortcut. “I pressed … but I couldn't verify the result” means **check before repeating it**. Runner tests also check for a new selected tab in Terminal and an enabled Stop Running Project button appearing in Godot. That button doesn't prove the game loaded successfully. These command matches aren't a language-wide guarantee. A different wording can reach the planner.

## Coding and games

| What you ask for | On Mac | Evidence and limits |
|---|---|---|
| Open Terminal, VS Code, Godot or another installed app | Mac | Read: MacDesktop, Reflex. VS Code is an alias for Visual Studio Code. |
| Start, check and hear a coding answer | Mac | “Start a new Codex coding agent to explain depth first search.” “How is my Codex agent doing?” “Read me the Codex agent's answer.” This starts a new background text helper using the named provider. It doesn't attach to an existing chat or edit your files. A name alone must identify one recent job. |
| Check a project folder | Mac | Ask directly in Finder or Apple Terminal. The app must be able to read a local folder. Open the project root in Finder if Terminal doesn't show it. “Run the tests” looks for one of `package.json`, `Package.swift`, `Cargo.toml`, `go.mod` or `Makefile`. It doesn't choose between multiple test setups. Approve only projects you trust. Project commands run separately, without the interactive shell's setup. |
| Run a shell command and read its output | Mac · model | Read: Gate, MacServices. Shows the command for approval. Starts a separate zsh in your home folder, **not** the tab's shell, environment or project. Output can go to your planner. |
| Read the error you can see; watch for “Build Succeeded” | Mac · model | Read: Prompts, Watch. Leave the window open. Not a project diagnosis or access to hidden logs. |
| Research, compare answers, revise, queue, stop, read, copy or save a helper's reply | Mac | Read: Helpers. Up to three assistants. A helper can write an answer, not use your tools or edit a repo. Attaching window text turns off web search. |
| Let other programs use Terp; use configured MCP tools or read an approved local skill | Mac | Read: Outside, MCP, Skills. Opt in yourself. Incoming requests cannot approve anything. |
| Play a visible puzzle, wait for a turn, drag, point, hold or release keys | Mac · model | Read: Pilot, Grip, GameProgress. Needs a compatible model and visible game. Not a fast-action player or direct game telemetry. |
| Fix a running game or site, give an error or preview to an agent, compare its edits and roll back | Windows | Read: the Mac planner can explain what it sees. It doesn't gather project files, open a repo chat or keep Windows playtest snapshots. |
| Godot nodes, properties, scripts, input map, collisions, asset search, import and export; Unreal or Unity logs; Roblox Studio build | Windows | Read: no project bridge. A model can still try ordinary editor controls. A Windows export **for** macOS is a different feature. |
| Collection of named Windows [app and site shortcuts](../../docs/KNOWN.md), including Office, design tools, games, music production, chat, maps and IDEs | Windows | Read: no Windows `src/book` loader in the Swift app. Use the Mac app name, a visible menu or a known URL. |

## Browser and desktop

| What you ask for | On Mac | Evidence and limits |
|---|---|---|
| Open an app or known site, switch windows, quit, minimize, maximize, full screen | Mac | Read: Reflex, MacDesktop, MacServices, AXScreen. Quitting the app is not closing one window. |
| Back, forward, refresh, new/next/previous/close tab, reopen, private window, find a named tab, bookmark, copy URL, zoom | Mac | Read: Reflex, Browsing, Pilot. Uses the browser's native controls. No promise of identical shortcuts in every browser. |
| Search the web or the current site; open a known page by name | Mac | Read: Reflex. Uses a search field or known address. Not the Windows application shortcut catalog. |
| Ask for research without opening a browser | Mac | Read: Helpers. Web access depends on the provider; not the same verified-search service as Windows. |
| Click by name, choose between duplicates, use the menus, scroll continuously or until a phrase appears | Mac | Read: Reflex, Phrases. “Next one” continues a search. |
| Reject cookies, dismiss a popup | Mac | Read: Browsing. A missing safe decline button isn't permission to accept. |
| Filter, sort or compare visible results; choose a row, go to the next page, check a cart or incomplete form, ask why a site failed | Mac · model | Read: Prompts, Pilot. No dedicated cross-page price scan, full checkout audit, network diagnosis for a site or saved way back to search results. |
| Ask about a page, selected text, errors or what changed since last time | Mac · model | Read: Recap, Prompts. Visible text, not full browser history. |
| Fill forms, draft without sending, correct yourself, continue after Stop, ask where it stopped | Mac · model | Read: Pilot, TaskLedger, Slips. Rechecks the target. Sending, buying, posting and deleting still require approval. |
| Repeat a press over a visible list; watch for a button, phrase, price or progress, then act | Mac | Read: Bulk, Watch, React. Limited to the visible controls and the named window. Not a background crawler. |
| Compare two windows or move data between them; drag, drop, attach or use a save dialog | Mac · model | Read: Pilot, Prompts, Fingers. Depends on what the windows expose. No dedicated spreadsheet import or background file-drop adapter. |
| Mark a button; show menu steps and shortcut; draw, simplify, save or copy a flow diagram | Mac | Read: Reflex, DiagramKnack, Diagram. Drawing by sight needs a model. Not the Windows keyboard-only tutorial. |
| Undo a change or restore window positions | Mac | Read: Pilot, MacServices. Last request where reversible, not historical selective undo. A sent message stays sent. |
| Choose a result by name, rank, colour or neighbour; find a noisy tab; open several links; return to a list or work across pages | Mac · model | Read: Reflex, Browsing, Prompts. Only what the window exposes. No guarantee of browser audio metadata, ten-page search, remembered result rank, or reopening the same site without a duplicate. |
| Draw freehand, circle, erase or point at a place in a picture, explain a command as you go | Mac · model | Read: Eyes, Fingers, Pilot. Screen Recording needed for sight. Ask for a diagram for a structured drawing, not a plotted series. |

## Files, notes and office work

| What you ask for | On Mac | Evidence and limits |
|---|---|---|
| Find, count, reveal, open, zip, rename, group or trash files; latest download, screenshot or PDF | Mac | Read: Files, FilesMac. Finder and Spotlight, not a Windows Explorer selection. Folder counts can be shown briefly. |
| In the Finder window in front, by name: “Rename draft.txt to final.txt”, “Move invoice.pdf into the Taxes folder”, “Put everything in this folder in the trash”, “Make a new folder in here called Receipts”, “How many files are in this folder?” | Mac | Real Finder. Renaming, moving and the Trash show every name first, and “undo that” takes them back. Nothing is written over. |
| “Change Monday to Thursday”, “Replace red wine with white wine everywhere” in the text where your cursor is | Mac | Real TextEdit. Whole words only, no model. If the words stand there more than once, it asks for “everywhere”. |
| “Save this file” in a program that says which file it shows; “Go to line 12” in VS Code | Mac | It looks at the file on the disk, and at the line number in the window, before it says done. |
| “Run touch notes.txt” with Terminal in front | Mac · model | Real Terminal. The question names the folder. The command runs there in a shell of its own, so it does not see what you set in that tab. |
| Look for disk usage, sort or restore Downloads, clean old installers | Mac | Read: Space, SpaceTidy. Review the plan. Trash recovery depends on access. |
| Resize or convert images, make a PDF, remove location data, read a picture or count pages | Mac | Read: Pictures, PicturesMac. Keeps originals. |
| Ask about local documents or a lease | Mac | Read: Papers, PapersMac. Needs readable text and accessible folders. Scans are not searchable as text. |
| Check your day or free time, find or add a meeting, warn before a meeting, add or complete a reminder | Mac | Read: CalendarKnack, ApplesKnack. Uses Apple Calendar and Reminders, not a Thunderbird profile or private feed. No guarantee of Windows scheduling buffers. |
| Keep shopping or task lists, remove items, store or recall a note about a name | Mac | Read: Lists, ListsPins. Ask for the note; don't count on an automatic popup. |
| Remember, recall or forget a fact; save a phrase as a routine; run an Apple Shortcut | Mac | Read: Reflex, MacServices, Shortcuts. No Windows app-preference learning or shared routine file. |
| Ask about the weather, sunrise or sunset | Mac | Read: WeatherKnack. Your town goes to Open-Meteo. |
| Read or change marked text, dictate lists, numbers, punctuation and corrections, save or insert snippets | Mac | Read: Dictation, Rewrite, Snippets. Use Control–Option–D. A rewrite needs a model. Snippets won't type into terminals. |
| Read clipboard text, paste plain text, check a draft or total before sending | Mac | Read: Snippets, RedPen. No password-manager text or Windows clipboard history. |
| Write in Word, edit visible cells, fill an onscreen PDF, sort a sheet, draft or find mail, handle an attachment, read or reply in team chat | Mac · model | Read: Prompts, Gate. Ordinary accessible controls only. No Windows Office, Sheets, PDF-copy, Thunderbird, mail or team-chat connector; no guarantee of preserving unread state or formulas. |

## Sound, video and the Mac

| What you ask for | On Mac | Evidence and limits |
|---|---|---|
| Sound level, mute, microphone, change speakers or headphones | Mac | Read: MacServices, Speakers. Hardware can refuse a change. Not a mixer for arbitrary apps. |
| Music library, playlists, artist, like, song name, Spotify volume or search | Mac | Read: MusicKnack, MusicScripts. Spotify search is not proof a track played. No Windows ranked video-result picker. |
| Skip an ad, rewind, seek, restart a YouTube video | Mac | Read: Film, Pilot. Needs the player and the right visible controls. |
| Mute, camera, raise hand, leave a call | Mac | Read: Meetings. Zoom, Meet, Teams, Discord, Slack, FaceTime or Webex when controls can be identified. Not automatic window sharing. |
| Dark mode, brightness keys, Wi-Fi, lock, sleep, restart, power off, log out, empty Trash, screenshot | Mac | Read: MacServices, Gate. Say “lock the Mac”. A desktop screenshot is not a capture restricted to one window. |
| Slow computer, memory, battery, connection, sound, printer or storage trouble | Mac | Read: Health, Space. Mac checks and selected repairs, not Windows device repair. |
| Install, remove or update programs; check TerpPilot's version or health | Mac | Read: Apps, DoctorKnack. Homebrew for packages. A TerpPilot update opens its release page; it doesn't replace itself. |

## Talking, accessibility, time and privacy

| What you ask for | On Mac | Evidence and limits |
|---|---|---|
| Start, hold to talk, type, stop, hang up, quiet, talk again, dictate, “Hey Terp” | Mac | Read: Words, Wake, Assistant. Control–Option–L; Escape twice stops. Wake is opt-in. Quiet silences replies only. |
| Other languages, live calls or a speech server | Mac | Read: Tongue, Ears, CodexCall, SpeechServer. English, German, French, Spanish, Italian, Portuguese and Simplified Chinese; not every short command translates. Live approvals require a click. |
| Numbers, grid, type into a numbered field, hover, right-click, ask where a control is | Mac | Read: Reflex, Grid, Pilot. Use named controls first. |
| Keyboard shortcuts, mouse actions, describe visible content, read selections | Mac · model | Read: Gate, Keys, Fingers, Pilot. Not continuous Windows switch access or a screen reader. |
| Timer, alarm, snooze, reminder, time left, weekday schedule | Mac | Read: Agenda, Reflex. Keep TerpPilot running. A schedule doesn't grant approval. |
| Sums, tips, units, dates, time in another city | Mac | Read: QuickSums, QuickUnits, QuickPlaces. |
| Help for this app, repeat, history, copy last answer | Mac | Read: Recap. A history summary is not a list of consent decisions. |
| Give another task while busy, correct a queued request, stop the queue, resume a plan | Mac | Read: Assistant, Turns, TaskLedger. Not a persistent Windows work list. |
| Review model call counts, choose a voice, get notified of a failed provider | Mac | Read: History in [the app guide](../README.md), Assistant. Not a subscription balance, Windows sound cues, or a promise of automatic model switching. |
| Eyes-free step-by-step form guidance, read headings, move the pointer by voice, correct spelling or add vocabulary | Mac · model | Read: Pilot, Dictation, DictationVocabulary. Some dictation edits are local. For continuous keyboard navigation and magnification use VoiceOver and Zoom. |
| Keep an app or site private, list exclusions, explain data sharing, forget recent history or wipe saved data | Mac | Read: Closed, Privacy, [privacy guide](PRIVACY.md). See the exclusions from a wipe. |

## Add-ons and their closest equivalents

| What you ask for | On Mac | Evidence and limits |
|---|---|---|
| Load a Windows add-on from the gallery or use its saved state | Windows | Read: `src/host.py` loads the Windows catalog. Mac uses Knacks. Installing an app with Homebrew does not install a TerpPilot add-on. |
| `convert`, `reckon`, `worldclock`, proofreading and current song | Mac | Read: QuickUnits, QuickSums, QuickPlaces, RedPen and MusicKnack have separate implementations. |
| `define`, `headlines`, `steps`, `cook`, `followup`, `standup`, `trace`, `tally` | Mac · model | Read: Helpers, Prompts. Ask for a written answer or show the relevant text. No saved recipe position, guaranteed current news, connected work history, hidden stack frames or verified whole-page total. |
| `boxes`, `checklists`, `bookmark`, `focus`, `player` | Mac (parts) | Read: Bulk, Lists, reading aloud, timers and Music. No import of saved book positions or Windows checklists, general per-player isolation or automatic repeating focus blocks. |
| `build`, `code`, `codefind`, `editor`, `git`, `hub`, `pair`, `ports`, `repo`, `review`, `snippets`, `terminal` | Windows | Read: no Windows repo, editor, spoken-code grammar, scaffold, CI, dev-server or attached terminal service. See the separate Mac menu commands, snippets, visible text and approved shell above. |
| `air`, `money`, `home`, `house`, `phone`, `phonenote`, `obsidian`, `seen`, `hours`, `clips` | Windows | Read: no matching air/UV, exchange-rate, connected home, phone, vault, browsing-history, app-time or clipboard-history integration. Weather and clipboard text still work. |
| `care`, `loans`, `rounds`, `score`, `spending`, `streaks`, `turns` | Windows | Read: no matching maintenance, lending, exercise interval, score, expense, habit or speaking-turn trackers. Try a named list or a timer instead. |
| `blender`, `mate` | Windows | Read: no Blender bridge or Minecraft teammate. Opening a game or moving the pointer isn't connecting to its engine. |

## Five minutes on your own Mac

Use a copy you built with these changes. Check Accessibility and the model connection first. Use a throwaway project you trust, not a live release. **Don't approve a push or spend money to test this.**

1. Open Terminal. Ask for “another tab in this same Terminal window.” Check the tab count, then close the new tab yourself.
2. Open a browser page with one playing video. Ask “pause the video in this tab,” then “resume this video.” Check the picture and the player's button both times. If the controls aren't readable, it should say so rather than toggle your other audio.
3. Open the project folder in Finder. Say “run git status.” Check the exact path and command and say **No**. Ask again and approve only if they're correct. Compare the filenames with the ones you changed.
4. Say “run the tests and push if they pass.” Say **No** at the first question. It must stop without asking about a push. If you have a quick failing test, run it: you should get its error and no push question.
5. With Codex signed in, use the three coding requests above. You should hear the answer to your question, not an old chat. If the provider isn't connected, expect a setup or failure message, not a claim that it worked.

Refund and payment controls need your approval even if a page tells the assistant to press them. If it reports a busy app, name that app explicitly before asking to quit it.

## What still needs a person

On an Apple silicon Mac, install a stable signed copy, then check [permissions](PROBLEMS.md#permissions). Only the person using it can allow **Accessibility** (including the relevant apps), **Microphone**, **Screen Recording**, **Files and Folders**, **Automation** for Finder, Notes, Music, Spotify and System Events, **Calendars** and **Reminders**. Don't grant everything to run the tests. Check the actual app's menu names, toolbar state, browser accessibility tree, window placement on a second display, voice and Stop timing, device switching, undo in Notes, and denied permissions. Account sign-ins, live assistants, calls, websites, Apple Intelligence and prompts from macOS were not exercised. [More things to try](MANUAL.md#to-try-on-a-real-mac).
