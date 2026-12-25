# Add-ons that others wrote

How to look at one, get it, switch it on and get rid of it again, and what protects you while you do.

An add-on is a folder with a little Python in it that teaches TerpPilot something new, such as finding what you copied this morning. It runs inside TerpPilot, on your PC, under your Windows account. So the question is always the same: do you trust who wrote it?

Everything below is typed into a terminal in the TerpPilot folder. To open one: go to that folder in Explorer, click the address bar at the top, type `cmd` and press Enter. Replace what is in CAPITALS, and keep the quotes: some links and folder names do not work without them.

## Find one

There is no shop and no list that somebody checked. An add-on comes from a person: as a repository on GitHub, a zip or a folder. Those that come with TerpPilot are in `addons/`, and [three examples](../kit/GUIDE.md#which-example-to-look-at) are in `kit/examples`.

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

A permission is a wide thing. "Start programs and use Windows directly" can do nearly everything you can, also reach the internet, whether it asked for that or not.

## Get it

```
.venv\Scripts\python kit\share.py get "LINK"
```

with the same link, folder or file shows the same, asks, and puts it in `data/addons/NAME` when you type `yes`. **It stays off.** Getting one never switches it on. The last lines say how you do that.

What `read` calls WRONG is not taken, also not with `--yes`: code that does more than its list says, names that would land outside the folder, links, archives inside the zip, a zip that swells up, a Python file whose name looks like that of another one, the name of a part TerpPilot has already.

A download has to begin with `https://`, and so does every address it leads on to. Addresses on your PC or in your own network are never asked.

## Switch it on and off

Open TerpPilot's settings: click the icon next to the clock with the right mouse button and choose Open, or say "open your settings". There it is under **Add-ons**. It says once more what the add-on may do, and asks you to confirm. The same switch turns it off. Only you should press it, never an AI agent for you.

## Update it

`get` the new version the same way. It shows both versions, which files differ, whether it wants to do more or use other sites than before, and whether somebody else wrote it. The old one moves to `data/addons-removed`.

After an update it is off until you switch it on again in the settings. That holds for every change to its files, whoever made it.

## Remove it

Switch it off in the settings, then

```
.venv\Scripts\python kit\share.py remove NAME
```

It asks, and moves the folder to `data/addons-removed`. It also says how to get it back. Delete the folder there when you are sure.

What the add-on kept for itself stays in `data/addons-data/NAME`. An add-on of the same name that you get later finds it there, and `get` tells you so. Files it wrote elsewhere stay where they are.

## What this protects from, and what not

**It does:** nothing runs because you downloaded or read it. An add-on runs only after you switched it on, and only as long as its files are the ones you switched on. Its code is read before it is loaded, and it gets only what it asked for. When it asks you something, the question carries its name.

**It does not:** stop somebody who means harm. There is no cage around an add-on. Python can hide what it does from a reader as simple as this one, and "nothing wrong was found" says no more than that. An add-on you switched on can do what a program you started can do.

So read it, or let somebody you trust read it. When you cannot, leave it off. An add-on by a stranger that wants programs, files or the internet deserves the most doubt.

Two more things to know. `.venv\Scripts\python kit\kit.py check NAME` is meant for authors, and it runs the add-on and its test: do not use it on one you have not read. And what an add-on tells TerpPilot goes to the AI model you chose, like everything else it reads: see [PRIVACY.md](PRIVACY.md).

[SAFETY.md](SAFETY.md) says what TerpPilot itself asks before it does it.

## Hand out your own

[kit/GUIDE.md](../kit/GUIDE.md) takes you, or your coding agent, from an idea to a tested add-on. Then

```
.venv\Scripts\python kit\share.py pack NAME
```

makes `NAME-VERSION.zip` in the folder you are in, without `data`, `.git` and what Python left behind. It lists every file, so look for anything that is only yours. The same files always give the same zip, so the sha256 it shows is worth telling people, somewhere else than beside the zip.

A public repository on GitHub works as well, with `addon.toml` at the top or in a folder of its own.
