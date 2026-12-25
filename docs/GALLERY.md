<!-- Made by `python kit/gallery.py` from the addon.toml files. Do not change it by hand. -->
# Add-ons you can switch on

What each one does, two things to say to it, and what it may do on your PC. All of this is what the add-on says about itself.

They are all off until you switch them on. [ADDONS.md](ADDONS.md) shows how, how to get one from somebody else, and what protects you. To make one, see [kit/GUIDE.md](../kit/GUIDE.md); to hand it in, [CONTRIBUTING.md](../CONTRIBUTING.md#hand-in-an-add-on).

## Come with TerpPilot

Switch them on in TerpPilot's settings, under **Add-ons**.

### air

Air quality, UV index and pollen, now, today or tomorrow. A forecast by CAMS, through Open-Meteo, which gets the name of the town and roughly where it is.

- **Say:** *How is the air quality in Lisbon?* *Will I need sunscreen tomorrow?*
- **It may:** use the internet, only geocoding-api.open-meteo.com and air-quality-api.open-meteo.com
- **By:** TerpPilot, version 1\.0

### bookmark

Reads you a long file from your folders, part by part, and keeps your place in each one, also after a restart: text, Markdown, saved web pages, Word, LibreOffice and EPUB. No PDF.

- **Say:** *Read me the file lighthouse.epub from my downloads.* *Go on with the lighthouse book where we stopped yesterday.*
- **It may:** read, change and delete files; say things out loud; keep what it finds out of TerpPilot's own logs
- **By:** TerpPilot, version 0\.1

### boxes

Ticks or clears all the check boxes in the window in front at once, or those you name. It leaves boxes that agree to something to you.

- **Say:** *Tick all the boxes.* *Uncheck everything on this page except the necessary cookies.*
- **It may:** read your open windows and work in them
- **By:** TerpPilot, version 0\.1

### care

Knows when you last did the things that come round again at home: water the plants, change a filter, have the car serviced. It counts from the day you did it, and says what is due when you ask. It does not ring: for that there are TerpPilot's own reminders. Not for medicine. All of it lies in a plain file on this PC, data/addons-data/care/care.json.

- **Say:** *The furnace filter has to be changed every three months, I did it last on the first of December. Keep track of that.* *Keep track of when I water the plants, it should be about every ten days.*
- **It may:** keep what it finds out of TerpPilot's own logs
- **By:** TerpPilot, version 1\.0

### checklists

Checklists to use again and again, such as packing or closing the shop: it reads out one thing after the other, you say done, and next time it starts with nothing ticked. While you go through one, an open call, with its microphone, stays open for up to 10 minutes between two words.

- **Say:** *Make a checklist called packing: passport, charger, socks and toothbrush.* *I close the shop every evening. Make me a checklist for that: lights, till, back door, alarm, and go through it with me.*
- **It may:** nothing but keep things in a folder of its own
- **By:** TerpPilot, version 1\.0

### convert

Converts units exactly: lengths, weights, temperatures, cooking measures, speed, area, fuel use, data sizes, pressure, energy, power and time. It says which gallon, cup, ton or ounce it took. No currencies.

- **Say:** *How many ounces is 250 grams?* *The oven wants 350 Fahrenheit, what do I set on my Celsius one?*
- **It may:** nothing but keep things in a folder of its own
- **By:** TerpPilot, version 1\.0

### cook

Goes through a recipe with you, one step at a time, and works out the amounts for more or fewer people. The recipe is one that is open in front of you, that you type in, or that you saved. It looks up nothing on the internet. Saved recipes lie in a plain file on this PC, data/addons-data/cook/recipes.json.

- **Say:** *Walk me through the recipe on this page, one step at a time.* *I'm cooking the recipe that's open here, but for six people instead of four.*
- **It may:** read your open windows and work in them
- **By:** TerpPilot, version 1\.0

### define

Says what a word means, gives words that mean the same, and spells it, from Wiktionary (en.wiktionary.org). That site gets only the word itself, four words at most: never a sentence. It says up to three of the meanings that Wiktionary lists, shortened, and they are not always the commonest. The texts are by Wiktionary's authors, under CC BY-SA 4.0 (creativecommons.org/licenses/by-sa/4.0).

- **Say:** *What does ephemeral mean?* *I need a better word than happy, what else could I say?*
- **It may:** use the internet, only en.wiktionary.org
- **By:** TerpPilot, version 0\.1

### headlines

Reads you the headlines of the publishers you chose, from the feeds they put out, and says who wrote each one and how old the newest is. Tells you more about one of them in the publisher's own words.

- **Say:** *What is in the news?* *Give me the tech headlines.*
- **It may:** use the internet, only feeds.bbci.co.uk, www\.theguardian.com, rss.dw.com, www\.france24.com, feeds.npr.org, www\.aljazeera.com, feeds.arstechnica.com and www\.tagesschau.de
- **By:** TerpPilot, version 0\.1

### house

Early version, not tried with a real Home Assistant yet. Tells you what your home says (lights, temperatures, doors, windows) and, after your yes, switches lights, plugs and fans or dims lights. It only reads locks, doors, garages, blinds and alarms: it never opens, closes, locks or arms them. People, their places and cameras are told only when you say the exact name.

- **Say:** *Are any lights on?* *What is the temperature in the bedroom?*
- **It may:** use the internet, only your own server in HOME\_ASSISTANT\_URL (which gets your key from HOME\_ASSISTANT\_TOKEN); keep what it finds out of TerpPilot's own logs
- **By:** TerpPilot, version 0\.1

### hub

Tells you what waits for you on GitHub: pull requests that want your review, whether the checks passed on your last one, new issues, and what is assigned to you. It only reads. It needs a key of yours that can only read: a fine-grained token in the Windows variable TERPPILOT\_GITHUB\_TOKEN.

- **Say:** *Which pull requests wait for me?* *Did the checks pass on my last pull request?*
- **It may:** use the internet, only api.github.com (which gets your key from TERPPILOT\_GITHUB\_TOKEN); keep what it finds out of TerpPilot's own logs
- **By:** TerpPilot, version 0\.1

### loans

Remembers who has what: things you lent, things you borrowed and parcels on their way, with the day they are due.

- **Say:** *I lent Sam my drill until Friday.* *Who still has something of mine?*
- **It may:** keep what it finds out of TerpPilot's own logs
- **By:** TerpPilot, version 0\.1

### mate

A Minecraft teammate you talk to: it gets wood, stone and iron, follows, smelts, cooks, guards you, builds walls, bridges and houses where you look, and gets the two of you ready for the night. Early version: it lives in a small made-up practice world, or in a private Minecraft server on this PC that you set up yourself. It joins no other server. Needs Node.js.

- **Say:** *Start the practice world with my Minecraft teammate and have it get ten iron.* *Send my teammate in the practice world to get some wood.*
- **It may:** start programs and use Windows directly; say things out loud; know what you and TerpPilot said; read, change and delete files
- **By:** TerpPilot, version 0\.1

### money

Converts between 30 currencies with the reference rates of the European Central Bank, and says which day's rate it took. It asks api.frankfurter.dev for all rates at once, so that site never gets the amount. A bank or card has a rate of its own. No rates of the past, no crypto, no advice.

- **Say:** *How much is 40 dollars in euros?* *Convert 1,200 yen to pounds.*
- **It may:** use the internet, only api.frankfurter.dev
- **By:** TerpPilot, version 0\.1

### phone

Sends a note or a link to your own phone through ntfy, at ntfy.sh or on a server of yours. You see all of it and say yes each time. Before the first one: install the ntfy app, and close your topic so that only your account may read it.

- **Say:** *Text myself buy milk.* *Send https:\//example.com/recipes/bread to my phone.*
- **It may:** use the internet, only ntfy.sh (which gets your key from NTFY\_TOKEN) and your own server in NTFY\_URL (which gets your key from NTFY\_OWN\_TOKEN); keep what it finds out of TerpPilot's own logs
- **By:** TerpPilot, version 0\.1

### repo

Tells you about your git repositories: what is changed and not committed, which branch you are on, what is not pushed, and what you committed on a day. It only reads, never talks to a server, and looks only in the folders you name. Needs Git.

- **Say:** *What did I change in terppilot?* *Which branch am I on?*
- **It may:** start programs and use Windows directly; read, change and delete files; keep what it finds out of TerpPilot's own logs
- **By:** TerpPilot, version 0\.1

### rounds

An interval timer that talks: rounds of work and rest, or paced breathing. It says each start, in longer parts also halfway and a short countdown, and ends when you say stop. An open call, with its microphone, stays open while it runs.

- **Say:** *Eight rounds of forty seconds work and twenty rest.* *Start a tabata.*
- **It may:** say things out loud
- **By:** TerpPilot, version 1\.0

### score

Keeps the score of a game at the table or on the sofa: you say who gets how many, it adds up, says it back, knows whose turn it is and when somebody has won. During a game an open call, with its microphone, stays open for up to 20 minutes between points.

- **Say:** *Keep score for Sam and Alex.* *Can you count our points? It's me, Kim and Lee, first to eleven wins, by two.*
- **It may:** nothing but keep things in a folder of its own
- **By:** TerpPilot, version 1\.0

### spending

Keeps a list of what you spend: say what it cost and what for, ask for totals or the biggest one. It is one plain table on this PC, spending.csv in data/addons-data/spending, that opens in Excel. It connects to no bank and gives no advice about money.

- **Say:** *I spent 12.50 on lunch.* *Forty dollars for gas yesterday.*
- **It may:** keep what it finds out of TerpPilot's own logs
- **By:** TerpPilot, version 1\.0

### streaks

Counts the habits you ask it to track, such as running or glasses of water: how often, and how many days in a row. They lie in a plain file on this PC that you can read, data/addons-data/streaks/habits.json. A new day begins at four in the morning.

- **Say:** *Track running for me as a habit.* *I'm tracking running, and I went for a run with Sam this morning, so count it.*
- **It may:** keep what it finds out of TerpPilot's own logs
- **By:** TerpPilot, version 1\.0

### tally

Adds up, averages and compares the prices, ratings and other numbers that show in the window in front. It only reads.

- **Say:** *Add up the prices on this page.* *What do these come to together?*
- **It may:** read your open windows and work in them
- **By:** TerpPilot, version 0\.1

### turns

Gives each person in a standup, an interview panel or a debate the same time to talk: it says who is on, when little time is left, and who comes next, and at the end how long each one took. An open call, with its microphone, stays open while it runs, so TerpPilot also hears what the others in the room say.

- **Say:** *Give Anna, Ben and Cleo two minutes each.* *Our standup starts, we are six people and have twelve minutes. Make sure everybody gets the same time.*
- **It may:** say things out loud
- **By:** TerpPilot, version 1\.0

### worldclock

Tells the time in about 220 cities, turns a time there into yours, says whether it is too late to call somebody, and finds hours that suit several places. People and their cities lie in a plain file on this PC. It uses no internet: the times come from a table from November 2026. Governments change their clocks, sometimes with a few weeks' notice, so a later change is not in it. A city it does not have, it says so.

- **Say:** *What time is it in Tokyo?* *When it's 3 pm in New York, what time is it here?*
- **It may:** nothing but keep things in a folder of its own
- **By:** TerpPilot, version 1\.0

## Examples to learn from

They work, and each shows how something is done. In a terminal in the TerpPilot folder, `.venv\Scripts\python kit\kit.py new NAME` puts a copy of the one with that name into `data/addons`. Then it is in the settings with the others.

### clips

Finds what you copied earlier today by what it was, and keeps texts under a name for good. The history is only in memory; kept texts lie in a plain file on this PC. What a password manager marks as private is never read.

- **Say:** *Get me back the link I copied this morning.* *What have I copied today?*
- **It may:** start programs and use Windows directly; keep what it finds out of TerpPilot's own logs
- **By:** TerpPilot, version 1\.0

### focus

A focus timer that switches Windows' notifications off while it runs, puts them back afterwards, and says when the time is up.

- **Say:** *Let me focus on the report for twenty five minutes.* *Start a pomodoro.*
- **It may:** start programs and use Windows directly; say things out loud
- **By:** TerpPilot, version 1\.0

### followup

Writes a short, polite reminder as a reply to the mail or chat in front, when somebody has not answered you. You send it yourself.

- **Say:** *write a follow up to this* *nudge them about this*
- **It may:** read your open windows and work in them
- **By:** your name, version 0\.1

### player

Tells you what is playing, and jumps, shuffles, repeats or pauses in the player you name: Spotify, a video in the browser, anything that shows up in Windows' media controls.

- **Say:** *What song is this?* *Pause Spotify but leave the video running.*
- **It may:** start programs and use Windows directly
- **By:** TerpPilot, version 1\.0

### proofread

Reads what you have written in the window in front and says what to put right before it goes out. It changes nothing.

- **Say:** *check this before I send it* *proofread what I wrote*
- **It may:** read your open windows and work in them
- **By:** your name, version 0\.1

### standup

Asks you three short questions and writes your daily update from the answers into the box in front. You send it yourself.

- **Say:** *write my standup* *help me with my daily update*
- **It may:** read your open windows and work in them
- **By:** your name, version 0\.1
