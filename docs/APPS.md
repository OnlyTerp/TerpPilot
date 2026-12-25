# Working in your apps

Say what you want done, not where to click. TerpPilot reads the window in front, plans the steps, does them one after the other and then looks whether it worked.

- "Add an order for Ada, two brass gears, high priority, gift wrapped."
- "Duplicate Maya's order, then change the copy to a floor lamp."
- "Write a post that says good morning, but don't send it."
- "Open Hacker News and tell me the top story."
- "What does this error mean?"

## What makes it feel quick

- **It starts before you finish.** While you talk, it reads the window and plans. Nothing is pressed until you are done.
- **It does the first step while the next one is being written.** A long text appears in the box as it is being written.
- **Short commands skip the AI.** "Next tab" or "open my notifications" is matched against what is on your screen. Exactly one match, and it is pressed. Two buttons with the same name, and the brain decides, or asks you.
- **Your mouse stays yours.** It works through the window itself, in the background. Go on reading, scrolling or typing in another one.

## What it works in

| | |
|---|---|
| Websites | In Chrome, Edge, Brave, Vivaldi, Opera and Arc, in the tabs you have open and signed in, and in Firefox 143 and newer. [Which browser is tried how](#which-browser-is-tried-how) |
| Modern apps, such as Discord, Claude and ChatGPT | The same way as websites |
| Ordinary Windows programs | By the names of their buttons, fields and menus |
| Spreadsheets and documents | LibreOffice Calc and Writer: cells, totals, sorting, bold, headings. The same is built for Excel and Word, but nobody has tried it in the real programs yet |
| Windows and pages that paint themselves | It reads their picture: words, buttons and icons. It presses in the background and looks whether the picture changed |

### Which browser is tried how

| | |
|---|---|
| Chrome, Edge | On practice pages, many times |
| Brave, Vivaldi, Opera, Firefox 143 and newer | In the real ones, each with a new profile on a fresh Windows: tabs, reading, pressing, typing, drop-downs, scrolling, going back, choosing a file, two windows, a private one, and with the developer tools open. Firefox also with its tabs on the side |
| Arc | Not tried |
| Older Firefox | As an ordinary Windows program: it knows neither the tabs nor the address |
| Zen, LibreWolf, Waterfox, Floorp | Made from Firefox and treated the same. Not tried |

In Firefox, TerpPilot puts a text into a box all at once instead of typing it, because Firefox does not say where its cursor is while another window is in front. A box with links, pictures or bold words in it would lose them that way, so there it types behind them, and only while Firefox is in front. For the same reason an address goes into the tab you see only while Firefox is in front, and into a new tab otherwise. To read a whole Google sheet or to set the title of your stream it needs an address in a tab of its own, so a Firefox behind other windows comes to the front for a moment. Over a game, or while others see your screen, it does not, and you are asked to go to Firefox first. Firefox also does not say which box takes more than one line. TerpPilot goes by what stands in the box and how high it is, so in a low, empty one "new line" becomes a space. A site you want left alone is known by its address there too, but in an older Firefox only by its title. It cannot keep a page scrolling by itself in Firefox, find words that a page only loads further down, or tell which tab makes sound.

It opens right-click menus and drop-downs, picks dates, moves sliders, marks text and moves around on a canvas or a map. It also drags cards, sortable lists, links and files onto a page.

**What it cannot do**

- Programs made with Java Swing are read and worked in the background through Java's own bridge for screen readers. Where it is off, you are asked once, and after a yes it writes one line into `.accessibility.properties` in your user folder; then the program has to be opened again. That line counts for every Java program, and one with a cut-down Java may refuse to start with it. Say "switch Java's bridge off" to take it out. Newer Java programs made with JavaFX do not use this bridge. Right-click menus, dragging and what is only painted do not work there.
- In programs made with Tk, as many small Python tools are, it presses and types in the background, but it cannot choose from their menus and drop-down lists.
- Programs that run as administrator, unless TerpPilot does too.
- Remote desktops and Figma have not been tried, and [in game programs](GAMES.md) it never presses anything; on a web page it can play 2048. Google Sheets and Docs were tried on practice pages that are built like them, and only read on real ones. Dragging in the real Trello has not been tried, only on practice boards.
- An icon without words is known only by what the model calls it.

## Files, lists and two windows

- **Upload and save windows.** "Attach the newest screenshot." "Save this as budget on my desktop." Replacing a file always asks. Careful: some pages upload a file the moment it is chosen.
- **A whole list.** "Like every post about cats on this page." At most 200 at a time. If it is something that needs a yes, you see every item, and your yes counts for those only.
- **Rows into a form.** "Put the rows I copied into this form." From what you copied or marked, or from a CSV file, not from an Excel file.
- **From one window to another.** "Copy the order numbers and totals from this page into the spreadsheet." It writes into empty cells only.

Lists, forms and copying between windows have been tried on practice pages, not on big real sites. Tell it to do three first, and look.

## Dictation

Hold **Ctrl+Alt+D**, speak, let go. Your words are typed where the cursor is. No call is needed, and your voice stays on this PC, unless you chose ears on another one. In a call, "type everything I say" does the same until you say "done". With the live voice, OpenAI hears that as well.

**Say it as you would to a person.** "Tuesday, no, make that Thursday", "to the marketing team, no, to the sales team" and "scratch that" put it right. False starts and words said twice are left out. Spell a name right behind it: "Catherine, that's K-A-T-H-R-Y-N". If something could be meant as you said it, it usually stays.

**Numbers, dates and addresses** are written in figures: "twenty five dollars and fifty cents" is $25.50, "three thirty pm" is 3:30 PM, "sam dot lee at example dot com" is one address. Small counts, sayings and a number that begins a sentence stay words.

**Signs and lines** by their names: "new line", "new paragraph", "question mark", "em dash", "open bracket", "hashtag release", "thumbs up emoji", "camel case get user name". In a sentence about them they stay words, and "literal comma" always does.

**Lists:** "numbered list", then "next item", and "end list" to leave it. "Bullet point", "sub bullet", "to-do item" and "heading" work too. A box with one line gets a plain sentence.

**It fits the place.** A chat, a mail, a search box, a sheet and a code editor are each written in their way, and so are boxes for an e-mail address, a number, a date or a subject. New words get the right space, capital and full stop on both sides of the cursor. Settings, "Dictation fits the program", has the choices. Numbers as digits, signs, lists and mended slips each have a switch there too, or say "write numbers as words when I dictate" in a call.

**Nothing is lost.** If there is no box to type in, or it took only part, the text waits on the clipboard. "Paste what I said" brings back the last one, for ten minutes.

**Change what is written.** Mark it, hold the key and say how: "shorter", "more polite", "fix the typos". Then go on without marking again: "even shorter", "another version", "the first version". Capitals, sorting, lists and word counts need no model.

Names it always gets wrong go into Settings, "Your words". Dictation is English only, and it never goes into a terminal, because there every line can run.

## Changing your mind

| Say | What happens |
|---|---|
| "No wait, make that four." | What is running takes the change along |
| "Stop." or Escape twice | It ends right there |
| "Undo that." | Your whole last request is put back |

## Undo

"Undo that", "undo the last three", "undo everything", "undo the rename", "put the volume back".

It puts back text, files, windows, settings, sound and drawings, also files it put in the Recycle Bin. What you changed yourself since then stays as you left it. What was sent, posted or deleted for good cannot be taken back, and it says so. More than ten minutes later, "undo that" means your own last step in the app.

What it asks before it does it: [You stay in charge](SAFETY.md).
