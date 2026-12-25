# TerpPilot for Mac: the manual

New here? Start with the [front page](../README.md). This one has the details.

**Talk to your Mac. It does the rest.**

![The TerpPilot window while it listens](media/app-listening.png)

A native Mac app, written in Swift, with no Python, Electron or other packages. Press **⌃⌥L** in any app and say what you want. Terp presses the
real buttons in the window you have open, and shows each press with a pointer of its own. Your mouse stays where it is, except in games, drawings
and apps whose controls answer to nothing else.

This is a first version. Read [what was tested](#what-was-tested) before you rely on it.

## Start

You need macOS 26 or later, a Mac with Apple silicon, and Xcode 26 or later to build it.

```bash
cd mac
./build.sh --install
open /Applications/TerpPilot.app
```

`./build.sh` alone leaves the app in `mac/build`. `--dmg` also makes a disk image.

The first start walks you through two permissions, **Accessibility** and **Microphone**, and the choice of a brain.

macOS has renamed the first one twice. Terp shows the name that your Mac uses, and **Allow** opens that page in System Settings, under Privacy & Security:

| macOS | Name of the page |
|---|---|
| 26 | Accessibility |
| 27.0 to 27.2 | Device Control and Data Access |
| 27.3 and later | System & App Protection Override |

**From macOS 27.3 on** nothing asks you, and TerpPilot is not in the list by itself. Press the plus button, pick TerpPilot, then choose **Override System Protections** for every app, or **Choose Apps** for the ones you
pick. With chosen apps Terp works in those only, and says so when you ask for something in another one.

**If you build it again,** macOS sees a new app and drops the Accessibility permission. Quit Terp, open it again, press **Allow** and switch it on
in the list once more; Terp removes its old entry by itself. This does not happen when you sign with your own certificate: `SIGN_ID="Developer ID Application: ..." ./build.sh`. The app is not notarized, so on another
Mac Gatekeeper blocks it until you do that.

## Use it

| | |
|---|---|
| Tap ⌃⌥L | Starts listening. Tap again to end |
| Hold ⌃⌥L | Listens while you hold it |
| "Stop", or Escape twice | Ends whatever it is doing, in any app |
| The menu bar icon | Talk, type, open the window, settings |
| The speaker on the bar | Turns Terp's voice off and on. It shows when the mouse is on the bar |
| Drag the bar | It moves anywhere on the screen and stays there. Settings puts it back |

- **At once, without a model:** open and quit apps, press a button by its name, menu commands, tabs, scrolling, volume, playing, dark mode,
  timers and reminders ("remind me in ten minutes to call mom"), "search YouTube for lofi", "where is the search field?", "remember that …"
- **Videos on YouTube:** "skip ahead 30 seconds", "go back a minute", "jump to 2:30", "start it over", and "skip the ad", which waits for the Skip button. No model is needed.
- **Half a sentence:** after "Open…" Terp waits longer, then asks "Open what?" and puts the rest to it. It never guesses the other half.
- **Numbers:** when two buttons have the same name, each gets a number, and you say "the second one". "Show numbers" puts one on every control.
- **Looking for something:** "scroll down until you see the refund policy", then "next one".
- **Windows:** "Safari left, Notes right", "put it back".
- **Waiting:** "tell me when this is done" watches a progress bar, or words that will show up. It only looks, and it needs that window open.
- **Finding a command:** "how do I export this?" shows the menu, step by step, and says the shortcut.
- **Selected text:** "read this to me", or with a model "make this friendlier".
- **Undo:** "undo that", or the button, takes back everything your last request wrote or moved. What was sent stays sent.
- **With a model:** "Add an order for Ada, two brass gears, high priority." "What does this page say about returns?"
- **Routines:** "When I say stream mode, open OBS, mute the sound and turn on dark mode."
- **By sight:** in an app without readable buttons, Terp looks at a picture of the window and uses your real mouse and keyboard: clicks, drags, holds keys,
  draws. "Draw a house in this window."
- **Games:** "play this game for me". See [below](#games).
- **Private things:** "never look at Chase" keeps Terp out of an app or a site for good. See [below](#never-look-at).
- **The rest of the Mac:** brightness, Wi-Fi, sleep, restart, log out, emptying the Trash, and terminal commands: "how much space is left on my disk?"
  You see each command whole, and it runs only after your yes. Never as the administrator.
- **Dictation:** tap the key, say "start dictation", and "done" to end it. Escape twice and three minutes without a word end it, too. It does not work while the key is held down.

## Games

Open the game, put its window in front, and say "play this game for me", with a goal if you like: "play until level 3". Terp looks, makes a move, and
looks again, until the game is over, you say stop, another app comes to the front, eight moves in a row change nothing, or an hour is over.

Switch on **Pictures of windows** in Settings and allow Screen Recording; macOS wants Terp opened again after that. It also needs a brain that can see
pictures. For a model of your own, press **Try this brain**: Terp shows it a picture and finds out. A brain that cannot see gets only the
words and digits drawn in the window. That is enough for a number puzzle, not for chess pieces.

- **Speed:** a move takes as long as your brain needs to answer, often a second or more. Turn-based games, puzzles and cards suit it. Fast shooters and racing do not.
- **Your mouse and keyboard are in use** while it plays. Press Escape twice to get them back.
- **It asks first** before anything that costs money, reaches other people or deletes a saved game.
- **Online games** often forbid programs that play for you and may close your account. Terp cannot tell which do.

## Choose the brain

| Brain | Where the text of your window goes |
|---|---|
| **On this Mac** (Apple Intelligence, the default) | Nowhere |
| ChatGPT, through [Codex](https://developers.openai.com/codex/cli) and your own plan | OpenAI |
| Claude Code, signed in by you. The copy inside the Claude app works too | Anthropic |
| Gemini, through Google's [Antigravity](https://antigravity.google) and your own plan | Google |
| Claude API key | Anthropic |
| Your own local model: Ollama, LM Studio, vLLM, or a service that speaks OpenAI's protocol | The address you enter |

The model on your Mac is small. It suits one window and a few steps. For longer jobs, choose a larger one.

**Claude Code** needs a sign-in of its own, even if you use it inside the Claude app: that app keeps its sign-in to itself. Choose Claude Code in Settings,
press **Sign in**, and finish in the browser. Terp sees neither password nor key.

**Gemini** needs `agy`, Antigravity's command line program, signed in. Terp gives it an agent without tools and denies the rest, so it can only answer.
Only when a question needs the web may it search. It gets no pictures, so in games it sees only words and digits. Antigravity keeps every conversation in
its own history on your Mac, in `~/.gemini`, with the text of the window in it. Terp writes down which ones it opened and deletes those after each job;
your own are never touched. The last ones before you quit go when Terp starts again.

For your own model, enter the address, such as `http://127.0.0.1:11434/v1`, and press **Find models**. A machine in your network works too. Use its
name or IP address; a name that only `ssh` knows does not count, but Terp tries it with `.local` as well. Plain http works only inside your own network, and Terp looks where the name leads before it sends anything; to any other machine it sends nothing without https.

What goes to a brain that is not on your Mac: your request and the talk before it, the text and controls of the window in front, what you have
selected in it, the titles of your other windows, your notes, routines and timers. What a terminal command prints goes there as well, after you said yes to the command. Short commands send nothing.

A model of your own that runs on this Mac or in your own network, without a key, is the exception: it gets the text of the window in front as soon as the
microphone opens and when you begin to speak, also for a short command. So it has read the window by the time you finish. Password managers stay out of that, too.

Speech becomes text on your Mac, whichever brain you choose. Password fields are never read or typed in, and password managers are never read at all, neither their apps nor their pages in a browser. Pictures of windows are off until you
turn them on. With Screen Recording allowed but pictures off, Terp still reads the words drawn in a window that has no readable text, and only those words go to your brain. Keys are kept in the Keychain; history, notes, routines and timers are plain files in `~/Library/Application Support/TerpPilot` that
only your user can read. TerpPilot has no server and collects nothing.

## Never look at

Say "never look at Chase", "don't look at this site" or "this window is private", or add a name in Settings. From then on Terp reads nothing there, takes no
picture of it, and presses and types nothing in it. The brain gets only the app's name and "(private)" in place of the title. Code keeps to this, so no model can go around it.

- A site covers its other addresses too: chase.com also means secure.chase.com. A plain name covers the app, its site, and every page with that name in its title.
- If no app is called that, windows with the name in their title count too, such as a statement open in Preview.
- "What's private?" reads the list. "You can look at Chase again" takes it off, after your yes. Undo does not.
- It goes by names and addresses. A page that shows neither can't be recognised, and what Terp has read before stays in the history until you clear it.
- Terp can still open, move and close such a window. Password managers are always left alone, without being on the list. One that you run yourself is known by its title only, so add its address.

## It asks first

<img src="media/bubble-asks.png" width="420" alt="Terp asks before it sends a message, and shows the text">

Code decides what needs a yes, not the model: sending, posting, deleting, buying, starting a trial, upgrading, bidding, making something public, changing a password, creating a key, signing in with another account, allowing, every terminal command, restarting, typing into a terminal, shortcuts that are in none of the app's menus, single letters in a page where no text box is chosen, switches that protect the Mac or an account or decide who sees something, every switch in the System Settings on a page about access or security, and web addresses
with words in them that you did not say. The question shows what would go out. A yes counts only after the question, only for that question, and only while the window is unchanged.
Text in a window is treated as data and cannot approve anything. If you say "but don't send it", code keeps to that as well.
A spoken yes is any yes the microphone hears, also from a video that is playing or from somebody next to you. While a question stands, pause what is playing, or click the answer.

The check goes by the words on a button, in English and the most common ones in a dozen other languages. A button without a name can slip through, so stay close when it matters. That is more likely where Terp works
by sight, because there it knows only what is drawn and what the brain calls it.

## The model on this Mac

Apple's model is free and private, but small. So the app checks each of its plans before anything is pressed: every step has to name something that is really there and has to do with what you
said, and before a form is submitted, nothing you said may be missing from it. Otherwise Terp asks you. A time that you said goes into an empty box for the time. When the window complains after a press, or nothing changes, it stops and tells you. It is best for short jobs in one window. For "go to my notifications", when only one thing there is called that, no model is asked at all.
Apple's safety filter also turns down harmless requests now and then, such as "get rid of Slow Trains" in a music app. The app can't change that.

## When a press does nothing

Terp compares the window before and after a press. If nothing changed, or the window says something like "Phone is required", the brain is told so before it goes on, and you hear
what the window says instead of "done". "Save", "Send" and the like are not pressed a second time just because nothing seemed to happen.
Some commands leave nothing to see, so "nothing in the window changed" does not always mean that it failed.

## What was tested

On one Mac (M5 Ultra, macOS 27.2), against a practice window that the test opens itself.

The code as it is now:

| | |
|---|---|
| Short commands, no model, and the private window below | 19 of 19. A press takes about 0.12 s, a question like "where is the button" 0.01 s |
| Scrolling a page that is built like one in a browser | 18 of 18 |
| A practice game by sight: numbers, arrow keys, dragging a card | Won in 11 moves, none wrong. "Buy hints $4.99" was asked first, and "stop" let go of every key |
| The same game, moves by a DeepSeek model that reads only the words in it | Won 4 of 4, 11 moves each, none wrong. While testing, 4 of 5 earlier games were won, the other one got stuck |
| Longer requests, the same model on another machine in the network | 14 of 14 on the last run, 0.8 s in the middle. Two mistakes came up while testing and were fixed |
| Its first step in a window with 200 rows | 0.5 s if it read the window while you spoke, 1.6 s if not. The steps after that: 0.6 s instead of 1.7 s |
| Killed while it holds keys or drags, without really pressing any | All let go after about 0.01 s |
| Spoken files, made by a computer voice | 6 of 6 understood |
| The practice window made private | Not read, not pressed by name, by an older step or by its place. Pressed again once it was allowed |
| Dragging the bar about with a made-up mouse | 33 of 33 in two runs. Two other runs had two misses each, at different places, probably from the real mouse being moved |
| Longer requests, Apple's model on this Mac | 14 of 14 on the last run, 2 s in the middle. Of seven runs before that, six had all 14 right and one had 13. The app was tuned on these tasks. Of 16 requests it had not seen, in other windows, 10 were right, 3 asked back and 3 were wrong; the causes of those three were then fixed |
| Unit tests | 319 of 319 |

In the first game row, a script chose the moves. A model needs about 2 to 7 s for each move there, more when it is busy.

An earlier version, before a full code review changed much of it:

| | |
|---|---|
| Short commands, no model | 12 of 12, 0.12 s in the middle |
| Longer requests, model on the Mac | 7 of 8, 2 s in the middle. It counts when asked for names |
| Longer requests, ChatGPT | 8 of 8, 2.8 s in the middle |

The same tasks were used while building it, so expect lower numbers in your apps.

**A crash in macOS itself, not fixed:** the app and the practice program have each been ended once by macOS while it told other programs, such as its own Dictation, that
something in their window had changed. [Firefox](https://bugzilla.mozilla.org/show_bug.cgi?id=1838947) and [mpv](https://github.com/mpv-player/mpv/issues/12632) have met the same crash, and Mozilla has
reported it to Apple. The message goes to a wrong port; why is not known, and no way was found to prevent it from inside an app. Terp closes its text box in small steps, which may make it rarer.
If Terp disappears, open it again, and look at what your last request has done before you repeat it. Keys and mouse buttons that Terp was holding are let go by a small helper.

**Not tested yet:**

- the helper letting go of real keys
- a real game, a model that sees the picture itself, and the real mouse in other apps
- staying out of a private app or site in a real browser or another app, and leaving private windows out of a picture of the whole screen
- noticing that a press did nothing in real apps, which may show it in other ways than the practice window
- restart, sleep, log out, Wi-Fi and emptying the Trash
- the current version on the real accessibility path, and in it: replacing selected text, taking back dictation, moving windows, and the ring that
  points at a menu command
- other apps and real websites, which need the Accessibility permission
- moving a YouTube video, and skipping an ad, through the app itself. The keys were tried on the real page, the rest on a stand-in
- a live microphone and a real voice
- Claude Code and a Claude API key: only the reading of their answers, finding Claude Code, and what it says when signed out
- the **Sign in** button to its end, for Claude Code and for Antigravity
- pictures of windows, and macOS 26 itself

## Not in the Mac version yet

The Windows version can also draw diagrams, message your other AI apps, run background agents, edit recordings, use ChatGPT's live voice, let other
agents in, watch for things and run on a schedule. The Mac app does none of these. It is in English only.

## Work on it

    swift test                                  the engine: words, reflexes, gate, whole jobs
    swift run terp-lab                          short commands against the practice window. Add `page` to scroll a practice page, `game` to play a practice game, `grip` to kill a program while it holds keys, or `apple`, `chatgpt`, `claude`, `antigravity` or `local ADDRESS MODEL` for longer ones. `speed ADDRESS MODEL` measures how soon such a server begins
    swift run TerpPilot --try FOLDER            the real app with harmless commands and a store of its own. `--ask` adds a question to the Mac's model
    swift run TerpPilot --drag FOLDER           drags the bar about with a made-up mouse, and checks that it stays where it is put
    swift run TerpPilot --type 60               opens and closes the bar's text box 60 times. It takes your keyboard meanwhile
    swift run TerpPilot --shots FOLDER          a picture of every state
    swift run TerpPilot --demo FOLDER           films the app at work in a practice window, for the front page

`Sources/TerpCore` is the engine and knows nothing about the interface. `Sources/TerpPilot` is the app.
