# Add-ons that others wrote

How to look at one, get it, switch it on and get rid of it again, and what protects you while you do.

An add-on is a folder with a little Python in it, or [only words](#those-without-python), that teaches TerpPilot something new, such as finding what you copied this morning. It runs inside TerpPilot, on your PC, under your Windows account. So the question is always the same: do you trust who wrote it?

Everything below is typed into a terminal in the TerpPilot folder. To open one: go to that folder in Explorer, click the address bar at the top, type `cmd` and press Enter. Replace what is in CAPITALS, and keep the quotes: some links and folder names do not work without them.

## Those without Python

Some add-ons are only a list of steps in plain words, such as *read the text in front, look for mistakes, change nothing*. There is no program in them, and `read` shows you every step before you get one, as the settings do before you switch it on. When you say one of its sentences, those steps go to your AI model, which carries them out in your windows, one after the other.

Its questions are the same as always: a step that says you agreed already changes nothing, and *Send* still asks. But the steps do steer what is opened, read and typed, and much of that needs no yes. So read them, and leave one alone that wants something you would not ask for yourself.

You can write one yourself in Notepad: [Without programming](../kit/GUIDE.md#without-programming).

## Find one

There is no shop and no list that somebody checked. An add-on comes from a person: as a repository on GitHub, a zip or a folder. [Some come with TerpPilot](#those-that-come-with-terppilot), and [some examples](../kit/GUIDE.md#which-example-to-look-at) are in `kit/examples`.

```
.venv\Scripts\python kit\share.py list
```

shows those you have, which are on, and what each may do.

## Read it first

```
.venv\Scripts\python kit\share.py read "https://github.com/OWNER/REPO"
.venv\Scripts\python kit\share.py read "https://github.com/OWNER/REPO/tree/main/addons/NAME"
.venv\Scripts\python kit\share.py read "https://example.com/NAME-1.0.zip"
.venv\Scripts\python kit\share.py read "C:\Users\YOU\Downloads\NAME-1.0.zip"
```

Take the one line that fits: a repository on GitHub, a folder in one, a link to a zip, or a file on your PC. This changes nothing and runs nothing. It shows

- who says they wrote it, and which version it is. Anybody can write any name there
- **what is WRONG with it**, if anything is. Then TerpPilot does not take it, and you can stop reading
- what it may do, in plain words, with what can do the most harm first, and the first place in its code that uses each permission. If it only uses certain sites, they are named, with the key of yours that each one gets
- **what was not read.** Only its Python is. A program or script beside it is listed under a line in capitals, also when it is called a picture: look at it yourself, or leave the add-on alone
- what you can set for it, and what that is until you do
- from GitHub, the exact commit, with a link to read just that one there
- for a zip, its sha256. If the author told you that number somewhere else, compare the two

When nothing is wrong, the last line says what to type to get it.

Then look at [what each permission lets it do](#what-the-permissions-hold-back-and-what-not). Some are much wider than they sound.

## Get it

```
.venv\Scripts\python kit\share.py get "LINK"
```

with the same link, folder or file shows the same, asks, and puts it in `data/addons/NAME` when you type `yes`. **It stays off.** Getting one never switches it on. The last lines say how you do that.

What `read` calls WRONG is not taken, also not with `--yes`: code that does more than its list says, names that would land outside the folder, links, archives inside the zip, a zip that swells up, a Python file whose name looks like that of another one, the name of a part TerpPilot has already.

A download has to begin with `https://`, and so does every address it leads on to. Addresses on your PC or in your own network are never asked.

## Switch it on and off

In TerpPilot's settings, under **Add-ons**. It says once more what the add-on may do, with the names of its sites, and asks you to confirm. The same switch turns it off. Only you should press it, never an AI agent for you.

Its name under `extra` in `data/setup.toml` switches it on as well, from the next start and without that question. So look at that file if somebody else, or an agent, worked on it.

## Set it up

Some add-ons have options, such as a currency. In the settings, press **Set up** beside the add-on, change them and press **Save**. If it is on, it starts again with them at once. If it does not start, or if it is in the middle of something, it goes on as it was and the settings say why. You can set them before you switch it on.

They are kept in `data/setup.toml`, where you can change them as well:

```toml
[options.NAME]
currency = "USD"
```

What you write there counts from the next start, or once you switch the add-on off and on again. If you write something that cannot be, the add-on stays out, and TerpPilot says why.

A key or a password never goes there. An add-on that needs a key for a site names a Windows variable, and you put the key into that. The settings show its name, whether something is in it, and how to fill it. They never show or ask for the key itself. TerpPilot sends it to that site only, and the add-on's code is not handed the key, unless it may also use `files` or `programs`: with those it can read your Windows variables itself.

## Update it

`get` the new version the same way. It shows both versions, which files differ, whether it wants to do more or use other sites than before, and whether somebody else wrote it. The old one moves to `data/addons-removed`.

After an update it is off until you switch it on again in the settings. That holds for every change to its files, whoever made it.

## Remove it

Switch it off in the settings, then

```
.venv\Scripts\python kit\share.py remove NAME
```

It asks, moves the folder to `data/addons-removed`, and says how to get it back. Delete the folder there when you are sure.

What the add-on kept for itself stays in `data/addons-data/NAME`. An add-on of the same name that you get later finds it there, and `get` tells you so. Files it wrote elsewhere stay where they are.

## What the permissions hold back, and what not

**They hold back carelessness, not bad intentions.** TerpPilot reads the add-on's Python before it loads it, refuses what is plainly not on its list, and hands it only what it asked for. That stops mistakes and simple tricks. It is not a cage: the add-on runs inside TerpPilot, with your rights, and somebody who means harm can write code that does more than its list says. So a short list is a promise by the author, not a lock.

If the author is honest, this is what each one means:

| It asks for | What it can do then | What TerpPilot still asks you |
|---|---|---|
| nothing | Answer you, ask you things, keep files in a folder of its own. Like every add-on it may look at each sentence you say to TerpPilot, to see whether it is meant | |
| `windows`: read your open windows and work in them | Read every window you have open, at any time | Its clicks and typing ask where TerpPilot's own would. Many clicks need no yes. Reading never asks |
| `words`: know what you and TerpPilot said | Read what you and TerpPilot said lately | Nothing |
| `speak`, `show` | Say things out loud, draw on the screen | Nothing. What it says or draws is not TerpPilot speaking |
| `brain`: ask your AI models | Send them any text, on your plan. Its conversations are its own | Nothing |
| `sites`: only the sites it names | Look things up there. What it looks up is in the address, so that leaves your PC | Before it sends something: you see all of it. Looking up never asks |
| `network`: use the internet | Reach any site and send there whatever it knows | Nothing |
| `files`: read, change and delete files | Read, change and delete every file you can, and read your Windows variables, where keys may stand | Nothing |
| `programs`: start programs and use Windows directly | Everything you can do on this PC, **also what the other rows say**, whether it asked for that or not | Nothing |
| `private` | Not a power: what it finds stays out of TerpPilot's logs. What it keeps or sends itself is not covered | |

Where it says *nothing*, a good add-on still asks you before it deletes or sends something, but only its author's care makes it do so.

**What does hold:**

- Nothing runs because you downloaded or read it.
- TerpPilot starts an add-on only when it is switched on, and only while its files are the ones you switched on. After a change it takes no more requests until you switch it on again. That notices a change. It is no lock against another program on your PC.
- When an add-on asks you something through TerpPilot, the question carries its name and says that somebody else wrote it.

**Whatever its list says,** an add-on's own instructions go to your AI model with your requests while it is on, and so does what it answers. That goes to the service you chose, like everything else the model reads: see [PRIVACY.md](PRIVACY.md).

*Nothing wrong was found* means that this simple reader saw nothing, and no more. So read the add-on, or let somebody you trust read it. When you cannot, leave it off. One by a stranger that wants `programs`, `files` or `network` deserves the most doubt.

If you switched on one that you no longer trust, switch it off and close TerpPilot. That ends the add-on, but not what it may have started or changed elsewhere.

`.venv\Scripts\python kit\kit.py check NAME` is meant for authors, and it runs the add-on and its test: do not use it on one you have not read.

[SAFETY.md](SAFETY.md) says what TerpPilot itself asks before it does it.

## Those that come with TerpPilot

They are in `addons/` and off until you switch them on. The settings treat them like any other, so they ask you to confirm as well. The Minecraft teammate `mate` has [a page of its own](MINECRAFT.md). These are new. [GALLERY.md](GALLERY.md) has all of them with what each may do.

| | Say | Good to know |
|---|---|---|
| `convert` | *How many ounces is 250 grams?* | Works units out exactly, and says which cup, gallon or ton it took. No currencies |
| `worldclock` | *What time is it in Tokyo?* *Is it too late to call Sam in Sydney?* | About 220 cities, from a table of November 2026: a later change of the clocks is not in it. *Sam lives in Sydney* keeps that. The names you keep go to your AI model with each request |
| `score` | *Keep score for Sam and Alex.* *Two points for Sam.* *Undo that.* | Up to 12 players. The call, and so the microphone, stays open for up to 20 minutes between points |
| `rounds` | *Start a tabata.* *Do box breathing with me for three minutes.* | Says each start and end out loud, so open a call first. *Stop the rounds* ends it. Nothing is kept |
| `spending` | *I spent 12.50 on lunch.* *How much did I spend on food this month?* | A plain table, `spending.csv`, that Excel opens. Close it there before you add something. Asks before it changes or removes a line. Never adds different currencies together |
| `streaks` | *Track running for me as a habit.* *How is my running streak going?* | A new day begins at four in the morning. Asks before it takes a day off or deletes a habit |
| `loans` | *I lent Sam my drill until Friday.* *What have I lent out?* | Also what you borrowed, and parcels you wait for. It says the date it understood. It does not remind you by itself, and it does not look up a parcel on the internet. Asks before it deletes. What you ask for goes to your AI model |
| `tally` | *Add up the prices on this page.* *Which one here is the cheapest?* | Counts only what shows in the window now, and says what it left out. Not for spreadsheets. It never clicks, though its permission would allow that |
| `repo` | *My projects are in C:\code.* *What did I commit yesterday?* | Needs Git 2.35.2 or newer. Looks only in the folders you name, on this PC. Never commits, pushes or fetches, so *not pushed* means as far as this PC knows |
| `money` | *How much is 40 dollars in euros?* | The European Central Bank's rate of the day, once a day, for 30 currencies. A bank or card takes another one. The amount stays on this PC |
| `define` | *What does ephemeral mean?* | Meanings from Wiktionary. Only the word goes out |
| `headlines` | *What is in the news?* | Reads the feeds of the publishers you chose, and says who wrote what |
| `house` | *Are any lights on?* *Turn off the kitchen light.* | Your own Home Assistant. Asks before each change, and leaves locks, garages and alarms alone |
| `phone` | *Send this address to my phone.* | Through ntfy. You see all of it first. Needs a topic that only your account may read |
| `hub` | *Which pull requests wait for me?* | GitHub, reading only, with a key of yours that can only read |
| `air` | *How is the air quality in Lisbon?* *Do I need sunscreen tomorrow?* | A forecast by CAMS, from Open-Meteo.com, free for private use. Gets the town and roughly where it is. Put yours under `[options.air]`, or name one. Pollen only in Europe and in the season. TerpPilot does the weather without it |

The last seven were tested with made-up answers, and not yet with the real sites.

What they keep is in `data/addons-data/NAME`, not encrypted. *Delete everything you have on me* removes it too.

They were checked by their own tests, with stand-ins for the windows, the clock and the voice. Nobody has reported on them from a real call yet, so check what matters.

## Hand out your own

[kit/GUIDE.md](../kit/GUIDE.md) takes you, or your coding agent, from an idea to a tested add-on. Then

```
.venv\Scripts\python kit\share.py pack NAME
```

makes `NAME-VERSION.zip` in the folder you are in, without `data`, `.git` and what Python left behind. It lists every file, so look for anything that is only yours. The same files always give the same zip, so the sha256 it shows is worth telling people, somewhere else than beside the zip.

A public repository on GitHub works as well, with `addon.toml` at the top or in a folder of its own.
