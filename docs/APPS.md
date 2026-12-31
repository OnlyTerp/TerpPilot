# Working in your apps

Say what you want done, not where to click. TerpPilot reads the window in front, plans the steps, does them one after the other and then looks whether it worked.

- "Add an order for Ada, two brass gears, high priority, gift wrapped."
- "Duplicate Maya's order, then change the copy to a floor lamp."
- "Write a post that says good morning, but don't send it."
- "Open Hacker News and tell me the top story."
- "What does this error mean?"

## What makes it feel quick

- **It starts before you finish.** While you talk, it reads the window and plans. With ChatGPT's live voice, the first parts of a longer request are done while you say the rest, if they only open an app or a site, go to a tab or scroll. Everything else waits until you are done.
- **It does the first step while the next one is being written.** A long text appears in the box as it is being written.
- **Short commands skip the AI.** "Next tab" or "open my notifications" is matched against what is on your screen. Exactly one match, and it is pressed. Two buttons with the same name, and the brain decides, or asks you, unless your words say which one, such as the second, or the one next to a name.
- **Your mouse stays yours.** It works through the window itself, in the background. Go on reading, scrolling or typing in another one. Some programs hear a key or a click only while they are in front. Those come up for a moment, and then your window and your mouse are back where they were. It drags with your real mouse only after you say so.

## What it works in

| | |
|---|---|
| Websites | In Chrome, Edge, Brave, Vivaldi, Opera and Arc, in the tabs you have open and signed in, and in Firefox 143 and newer. [Which browser is tried how](#which-browser-is-tried-how) |
| Modern apps, such as Discord, Claude and ChatGPT | The same way as websites |
| Ordinary Windows programs | By the names of their buttons, fields and menus |
| Spreadsheets and documents | LibreOffice Calc, Writer and Impress: totals, charts, invoices, summaries and slides. Excel, Word and PowerPoint support has been tested with stand-ins, not the real programs |
| Certain apps and sites, such as GitHub, Gmail and Discord | It also knows their pages, searches and shortcuts by name: [which ones, and what to say](KNOWN.md). Only those of Obsidian were tried in the real app yet |
| Windows and pages that paint themselves | It reads their picture: words, buttons and icons. It presses in the background and looks whether the picture changed |

**Windows or a browser in another language.** Players, tabs, zoom, search boxes, menus and popups are also known by their German, French, Spanish, Portuguese and Italian names, whatever language you speak to it. This was only tested with stand-ins, not on such a PC.

### Game props in Blender

On Windows, keep just one Blender window open and ask for an edit, for example “Add a cone.” Say yes to install the bundled helper and continue your request. Keep Blender in front and let go of the mouse and keyboard while it installs. It works offline and doesn't reopen your file. Say no to leave it out. Then, and for what the helper cannot do, such as "Switch to wireframe" or "Enter edit mode", TerpPilot presses Blender's own keys while Blender is in front and you are not using the mouse or keyboard. Deleting something you did not ask for, files and scripts ask first or are left out.

For manual setup, switch on `blender` in TerpPilot's [Add-ons](ADDONS.md#try-one-now). Then say any of the sentences below with Blender in front. TerpPilot puts **TerpPilot for Blender.zip** into **TerpPilot Exports** in your home folder and tells you so. In Blender go to **Edit → Preferences → Add-ons → Install from Disk** (in the drop-down menu), choose that file and enable **TerpPilot**. Close Preferences. To stop the connection, disable it in Blender too. Tested with Blender 4.5 LTS. After an update of TerpPilot install the file again if it asks for it.

Keep one Blender window in front, a 3D viewport open, playback paused and Global Undo on. Start in Object Mode. Say one request at a time. The add-on uses fixed Blender actions, not Python written by a model.

**Edit existing props.** Select the meshes first. “Give all the selected crates the same worn wood.” “Number the selected meshes with prefix Rock, delete nothing.” “Get the selection under 10k triangles but keep the Face.” Select one static body and a separate mesh named Face or Head. “Make the selected blade 20 percent longer from the base.” Stand the blade upright and select only Blade, not the handle. “Put the origin at the feet and face forward from +Y to -Y.” “Why is this black in the game?” checks normals and materials here, not the game itself.

**Pictures and exports.** “Light this like evening and render a picture” adds a warm sun and uses the scene camera. “Export three GLB versions: red, gold and blue” leaves the original alone. “Animate the lid opening 90 degrees on local X from frame 1 to frame 36 and export animated GLB.” Select only Lid, with its pivot on the hinge, rotation applied, a UV map and a material. Files go in **TerpPilot Exports**. Undo takes back the scene job, not exported files. Your .blend isn't saved.

**Build something new.** "Blender, make a grove of five oak trees, bark in deep brown, about five meters tall." "Build a treasure chest that opens 110 degrees, copper bands, export as glTF for Godot." "A small village square with a well, four cottages and a market stall, thirty meters across." Your AI chooses from a library of finished low-poly models and sets kind, size in metres, colors, number, arrangement and motion:

| | |
|---|---|
| Nature | trees (oak, pine, birch, palm, willow, cypress, redwood, cactus, bare), bushes, grass, flowers, rocks, ponds, mushrooms |
| To hold | swords, daggers, katanas, rapiers, axes, spears, hammers, shields, scythes, maces, crossbows, staffs, bows, torches |
| To collect | chests, crates, barrels, potions, coins, gems, keys, orbs, crowns, books, scrolls |
| Places | cottages, town houses, chapels, towers, windmills, clock towers, wells, fountains, market stalls, gazebos, tents, bridges, arches, statues, rune stones |
| Around them | lamp posts, lanterns, benches, tables, chairs, planters, fences with a gate, signs, notice boards, carts, troughs, campfires, platforms, boats, cauldrons, bells, anchors, drones, spyglasses, hourglasses, traffic cones, ice and stone blocks |

Swords and hammers can carry runes, stone chests moss and gems. Things can open, spin, swing, thrust, hover or sway. A color that you give to one part goes to that part only. A square gets paving, paths, trees, lamps and small things by itself. Ask for a forest, a desert, snow or night, and all colors go that way.

What the library does not have, your AI puts together from simple solids. That is marked "new, look at it". One yes from you lets your AI look at pictures of it, and it is only added when that look is good. This needs a model that sees pictures. The library does not.

Sizes, counts, distances and angles that you say are measured on the finished models. If one does not fit, the answer says "Not as you said". If something you named is still missing, it says "Not in it". Your AI can get words wrong, so look at the picture before you use it.

Each request ends with a picture from four sides, with the size in it, in **TerpPilot Exports**, or with a sentence on why there is none. It is one step: "undo that" takes all of it back. Say FBX, GLB (or glTF) or OBJ to get a file at once. Godot gets a GLB otherwise, Roblox and Unity an FBX. Every file is opened again and compared before you hear that it is saved. Lids turn at their hinge and weapons at their grip. OBJ files carry no motion, and Roblox does not import these motions either: there you turn the part yourself. A single mesh stays under 20,000 triangles for Roblox, 40,000 for Godot and 60,000 for Unity. GLB, FBX and OBJ files were opened in Godot 4.5; look at scale and motion in Unity and Roblox yourself.

For "Make this sword look worn", select a static mesh named Sword first. It makes a copy, not a change to your original. Keep a new set selected and say "Export it for Roblox" to get a file later.

- "Add a UV sphere." Adds one mesh at the 3D cursor. Other shapes: cube, cone, cylinder, plane, ico sphere and torus. "Switch to front view." With one 3D viewport, choose front, back, top, bottom, left or right without moving the camera. If you installed the earlier helper, install the new file from disk again.
- Point at the mesh and say "Blender, select that", or use the Outliner name: "Blender, select the barrel." The next edits use **one selected mesh**, not whatever the mouse passes over.
- "Move this up two meters." "Scale it on Z by three." "Rotate it ninety degrees around Y." Moves and rotations use world axes (up is +Z, right +X, forward +Y); scale uses the object's axes. Without a unit, distances are in Blender units.
- "Extrude the top face up half a meter." For a different face, select it in Edit Mode and say "Extrude this face by point two." In Edit Mode, "Bevel those edges by two centimeters" changes the selected edges. In Object Mode, "Bevel this with three segments" and "Mirror it across X" add modifiers.
- "Give it a blue metal material" assigns a new material to every face. "Make it low-poly" flat shades the mesh and adds an adjustable Decimate modifier targeting half the triangles.
- "Fix the origin and scale for Unity" moves the pivot to the bottom and applies scale without moving the geometry. Use a static, single-user prop without parents, children, shape keys or modifiers. "Rename this to Supply Crate." "UV unwrap this" makes a new map with Smart UV Project.
- "What's wrong with this mesh?" checks the evaluated triangle count against the [general Roblox mesh limit](https://create.roblox.com/docs/art/modeling/specifications), scale and signs of bad normals. It's a warning, not a guarantee that an engine will accept it.
- "Point the camera at this." "Render a preview" saves a small PNG of the scene. "Export the selection for Unity" saves an FBX. "Export this for Godot" saves a GLB. "Export this for Roblox" saves one glTF file in studs. In Studio choose Studs and leave Merge Meshes off. Look in **TerpPilot Exports** in your Windows home folder. Nothing is uploaded or overwritten.
- With your [Godot level open](GODOT.md), try “Put the taxi beside the house.” A name picks the visible model in Blender even if another object is selected. If there are two, say the full name, for example “Taxi.001”. “This” uses your selection. Face models towards Blender’s -Y and use one shared texture sheet.
- "Blender, undo all of it in one go" undoes the last group of consecutive voice edits, not the exported files. After a hand edit, mode change or file switch, use Blender's **Edit → Undo History** instead.

### Work on a table

Select the table **including its headings**. Include both sides of any blank rows, but leave out totals and neighbouring tables. Use real dates or text like `2026-03-31`. Say “Total these by month.” Each year stays separate. Change an amount and the totals recalculate. Select the two result columns and say “Make a chart of that.”

“Which customer owes the most?” groups outstanding balances by customer. “Highlight everything overdue” marks unpaid rows past their due date. “Clean up these names” puts a formula beside the table to remove extra spaces without replacing the originals. Select one formula to ask what it does. “Fix this formula” can correct a simple mistyped sum, not guess a missing range.

In Calc or Excel, select matching tables in exactly three open files, one in each. Say “Put these three files together.” Check the file names before saying yes. This copies the values, not links to the other books. “Undo that” takes the change back. In Google Sheets, say yes before an edit because Google saves it immediately. Overdue flags and bar charts there use cells beside the table.

“Summarize this in Word” and “Five slides from this” use the selected table or the text in a document. A table brings its own totals, so nobody has to add up.

### Offers, letters and slides from your notes

Open your notes in Word or Writer, messy ones too, and mark a part or nothing for all of it. A table in Excel or Calc works for slides, a report and a summary.

| Say | You get |
|---|---|
| “Make five slides from these notes.” | slides that say something in every title: “New phones at all three clinics by March 14”, not “Delivery” |
| “Make a one-page offer from these notes.” | an offer with the price, a table and a line to sign on |
| “Write a letter from these notes.” “Turn this into minutes.” “Make a report from these notes.” “Make a checklist out of this.” | a finished page; the boxes of a checklist can be ticked |
| “Make slides from these notes with speaker notes.” | the same, with what to say under each slide |

- **Only what your notes say.** Numbers, dates, names and currencies are compared with your notes. What your notes leave open stands once at the end under “Still open”, and you hear it. What is missing from your notes, a number, a date, an address or a whole line, is asked for once more, and if it still stays out you hear that too: “Not in it: ...”. A model can still word something in a way you would not, so read it before it goes out.
- **Fewer slides if there is less to say.** Five asked for and three worth it gives three, and it tells you.
- **It looks at the pages.** Your own program renders every page out of sight. It is measured for lost, tiny or overlapping text, and a model that sees pictures judges it without knowing the plan. What is weak is written again, three rounds at most, so a deck can take a few minutes. The notes and small pictures of the pages go to the model you set up.
- **In your look.** Put your template (`.potx`, `.dotx`, or a file with “template” in its name; in LibreOffice also `.otp` and `.ott`), a picture called “logo” or an earlier presentation beside your notes. A template is used exactly as it is. You can also say a colour such as #1f5fbf.
- **Change it by saying so.** While the draft is in front and you have not worked in it: “More serious.” “Less text.” “Make slide 3 punchier.” “In our colours.” “Add speaker notes.” That makes a new version, and “Undo that” brings the one before back. In slides of your own, it shows you the new wording first and asks.
- Look in **TerpPilot Drafts** in your Windows home folder. Your notes are never changed, and everything in the draft stays editable: text, tables, charts with their numbers, the master.
- Without a model you get your own words laid out, and it says so.

### Charts, headings and wording in open files

- Keep one Calc file and one Impress presentation open. Leave space under the title on slide 3. With one chart on the active sheet, say “Put the chart from the sheet on slide 3.” Or select a small table including its headings and say “Put the table on slide 3.” Check the file names before saying yes. This makes an editable copy, not a live link.
- “Make the headings the same” matches the lettering of named headings or slide titles to the first one. “Shorter” trims wordy phrases in the body or a selected passage. Check the proposed wording before saying yes. “Undo that” reverses the change in the program, not the copy on disk. Changes to open files are not saved for you.

**Five-minute check in Microsoft Office (unproven).** Use local practice files, AutoSave off, not a shared document.

1. **Minute 1.** In Word write five messy lines about a job, one of them `Price: ?`. Say “Make a one-page offer from these notes.” The missing price is spoken and stands under “Still open”, and nowhere is there a price. Edit a heading style: all headings follow.
2. **Minute 2.** In the notes say “Turn this into five slides.” Open Slide Master view: each kind of page has its layout. Change a theme colour: every page follows. Click a chart and choose **Edit Data**.
3. **Minute 3.** With the new slides in front say “Make slide 2 punchier,” then “Undo that.” Only slide 2 differs, and the first version is there again. Type a word into a draft, then say “Undo that”: it must leave your file alone.
4. **Minute 4.** In Excel make one column chart of `Jan 100`, `Feb 200`, `Mar 300`. With just one presentation open, leave room on slide 3. Request the chart there. Decline once; verify nothing landed. Repeat, approve and use **Edit Data** to check all three numbers. The source workbook must be unchanged.
5. **Minute 5.** Put your own `.potx` beside the notes and ask for slides again. Compare its master and layouts with the original.

### Pages, searches and shortcuts by name

For certain apps and sites it knows the way already, so it goes there at once, without an AI model: [the whole list](KNOWN.md).

| | Say |
|---|---|
| Pages, from any window | "Open my GitHub pull requests." "Show me my YouTube watch history." |
| Searches, from any window | "Search GitHub issues for memory leak." "Search Netflix for Dark." "Directions to the airport." |
| Shortcuts, only while that app is in front | "Jump to a channel" in Slack. "Show the word count" in Google Docs. |

- **What it asks.** Nothing before it opens a page or a search. No shortcut in the list is meant to send, delete, call or close something, and each goes through [the same rules](SAFETY.md) as every other key.
- **Where it opens.** In your own browser, with your sign-in there: in the same tab if that site is in front, else in a new one.
- **If nothing happens.** A shortcut you changed in the app does not work here. If nothing in the window changes, it says so. A request with more in it goes to your brain, as before.
- **Hints for the brain.** While one of these apps is in front, your brain also gets a few lines about it, such as what Enter does there.

To switch all of this off: Settings, **Change** beside **Add-ons**, then "Knowing your apps".

The addresses and shortcuts come from help pages and from the code of other programs; each file in `src/book` names its sources. Only those of Obsidian have been tried in the real app yet. If one is wrong or your app is missing, [you can add it](../CONTRIBUTING.md#add-an-app) without programming.

### Which browser is tried how

| | |
|---|---|
| Chrome, Edge | On practice pages, many times, and with everything in the next row |
| Brave, Vivaldi, Opera, Firefox 162 | On practice pages in the real browsers, each with a new profile on a fresh Windows: tabs, reading, pressing, typing, drop-downs, scrolling, going back, choosing a file, two windows, a private one, and with the developer tools open. Firefox also with its tabs on the side, and on the same practice pages as Chrome |
| Arc | Not tried |
| Firefox before 143 | Works as an ordinary Windows program: it knows neither the tabs nor the address |
| Zen, LibreWolf, Waterfox, Floorp | Made from Firefox and treated the same. Not tried |

Firefox gives every key to the page that had the cursor last, in whichever of its windows and tabs that is. So before TerpPilot types into a Firefox window that lies behind another program, it tells Firefox that this window is the one in use, and a moment later that it no longer is. What you have in front stays in front and keeps your own keys. Firefox also puts a window to sleep that others cover completely. TerpPilot keeps it awake for as long as it works there. While you work in another window of the same Firefox it leaves that alone: it still reads, presses, scrolls and gives a box its whole text, but it does not type. A box with links, pictures or bold words in it, a spreadsheet or a single key then has to wait, and you are told why. An address opens in a new tab. For the title of your stream or a whole Google sheet or document it has to type an address there, so then that window comes to the front for a moment, but not while others see your screen. A site you want left alone is known by its address in Firefox too, but in an older one only by its title.

It opens right-click menus and drop-downs, picks dates, moves sliders, marks text and moves around on a canvas or a map. It also drags cards, sortable lists, links and files onto a page.

**What it cannot do**

- In Firefox, a PDF on a website is read only as far as Firefox has drawn it, which is the pages around the one that shows, and you are told how many that were. A PDF that lies on your PC is read whole. YouTube's live chat cannot be read there, because Firefox does not say who wrote a line.
- Programs made with Java Swing are read and worked in the background through Java's own bridge for screen readers. Where it is off, TerpPilot asks you first, and after a yes it writes one line into `.accessibility.properties` in your user folder; then the program has to be opened again. That line counts for every Java program, and one with a cut-down Java may refuse to start with it. Say "switch Java's bridge off" to take it out. Newer Java programs made with JavaFX do not use this bridge. In Swing programs, right-click menus, double clicks, dragging and what is only painted do not work.
- In programs made with Tk, as many small Python tools are, it presses and types in the background and can choose from a plain menu, after your yes, but not from one with submenus or from drop-down lists.
- Programs that run as administrator, unless TerpPilot does too.
- What a rule on a managed PC has switched off, such as the Task Manager or a page of the settings. It says so.
- Remote desktops and Figma have not been tried, and [in game programs](GAMES.md) it presses nothing, unless you switch that protection off; on a web page it can play 2048. Google Sheets and Docs were tried on practice pages that are built like them, and only read on real ones. Dragging in the real Trello has not been tried, only on practice boards.
- An icon without words is known only by what the model calls it.

## Files, lists and two windows

- **Upload and save windows.** "Attach the newest screenshot." "Save this as budget on my desktop." Replacing a file always asks. Careful: some pages upload a file the moment it is chosen.
- **A whole list.** "Like every post about cats on this page." At most 200 at a time. If it is something that needs a yes, you see every item, and your yes counts for those only.
- **Fill a draft.** “Fill this from the contract” looks for one local file with that name. Try “fill this form from permit.pdf”, “from the open PDF” (in a browser), “from the open mail” (Outlook or Thunderbird), or “from the open sheet”. Use labelled lines like `City: Bath` in a PDF or plain-text email (.eml), or a heading row and one record in a CSV, TSV or Excel (.xlsx) file. You can also say “fill this in with Name is Jo and City is Bath”.
- **Check it.** “What is still missing?” Give the missing names and values together. Leave passwords, ID and card numbers, signatures and declarations to yourself. “Next form page” asks before continuing. “Submit this form”, “send this form”, “pay this form” and “sign this form” each need a separate yes on the checklist. A cleared form is not confirmation. If the page gives none, check it yourself before trying again.
- **Like last time.** Off by default. Say “turn on form memory” and confirm to keep the last values TerpPilot entered and read back, locked to your Windows account on this PC, for up to 100 forms. Say “fill this in like last time” on the same form or “forget my saved forms” to remove the values and switch this off.
- **Rows into a form.** “Put the rows I copied into this form.” Use what you copied or marked, or a CSV file. “The same for these 12 customers” uses one open sheet and checks the count before showing the rows and the button for your approval.
- **A sheet from invoices.** Select the PDFs, receipt pictures or a single folder of saved attachments in File Explorer. Try "Put these invoices into a sheet." Check the preview, then say yes. The new Excel workbook links each row to the original. Look in **Check** for blanks, possible duplicates, scans to review or totals that don't match net plus tax. Amounts are numbers: both 1,234.56 and 1.234,56 work. It reads labels in English, German, French, Spanish and Italian. Up to 120 files in one local folder, 16 MB each and 64 MB together. It doesn't move the files or open your mailbox.
- **One invoice per file.** Keep credit notes and account statements separate. If the only currency sign is `$`, or the date could mean two different days, check the original. A blank is not zero. Compare scans with the original even when the numbers add up.
- **Ask about the same selection.** "What did I spend on software in November?" counts items labelled software and marked paid, by invoice date, separately by year and currency. "Which of these is not paid yet?" uses printed status or a positive amount due. An unclear status isn't proof of payment.
- **Scans stay on this PC by default.** Windows reads the pictures. To use a picture-capable API or local model instead, add "using the brain for scans". It asks once for the batch, naming the destination and the images, which can contain sensitive information. Say no to cancel. Leave that phrase off, or add "on this PC only", for Windows recognition.
- **Add to a register instead.** Select one closed UTF-8 CSV or plain Excel file too. "Put the data of these ten invoices into this sheet." Use one sheet with headings like Invoice number, Customer, Date and Total on row one. It uses the columns you have (Source for the file address, Check for warnings). It shows the values and any files it has to leave out before you say yes.
- **Two PDFs.** Select a fillable form and a PDF with labelled details. "Fill this form from that PDF." Only clear matches in empty text boxes go into the new copy. Nothing is signed or sent.
- **Names and pages.** Select local PDFs. "Rename these by date and customer." Or "Merge these PDFs and leave page three out." The list shows the file order; page numbers count from the start of the combined file. Use plain PDFs without links or forms for merging. Say "Undo that" to reverse the last file job before closing TerpPilot.
- **Downloads.** "Sort my downloads into folders." Then "Every Friday do this." Check the 9 am time on the card. It remembers the folder, not a changing selection, and still asks before moving files.
- **From one window to another.** "Copy the order numbers and totals from this page into the spreadsheet." It writes into empty cells only.
- **You do one, it does the rest.** "I'll do the first one, you do the rest." Put one row into the form by hand and save it. You see every row that is left before it goes on. A form with several pages is too much for it.
- **Count out loud.** "Let me count into this table." Say a name and its number, and it lands in that row. What is not certain is not written, and you are asked about it at the end. It needs a call you speak in, and does not work in Excel on the web.

Lists, forms and copying between windows have been tried on practice pages, not on big real sites. Tell it to do three first, and look.

## Long pages, mail and papers

- **Ask the whole document.** "How much is the deposit in this PDF?" "Sum this page up." It reads all of a page, a PDF in Chrome or Edge, a log or an error, not only what shows. Of a PDF made of pictures it reads only the page that is showing. The text goes to your brain, and of a very long one only a part.
- **Your calendar.** "Put dentist on my calendar Thursday at 3." It asks with the exact day and time, then saves the entry in Google Calendar or Outlook in your browser. "Undo that" cannot take it out again.
- **Team chat.** In Slack, Discord and Microsoft Teams it tells you what is unread without opening it where the app allows that, and otherwise marks it as unread again. In Teams the other person can still see that you opened a private chat. It sends one message for one yes, to the person, channel or thread on the card, and sends nothing if the page shows another place by then. It never writes over a message you have begun. The app has to be set to English. Tried on copies of the three pages, not yet with real accounts.
- **Your mail.** "What needs an answer today?" "Find the invoice from Lena." "Reply that Thursday works, friendly." "Shorter." "Send it." In Thunderbird, and in Gmail or Outlook in your browser. A draft sounds like your own mails, and "send it" asks with the name, the subject and the text first. With two people of one name it asks which. It answers one person unless you say "all". "Cc Tom" puts him in copy, "take Tom off again" takes him out.
- **What comes with a mail.** "Save the attachment to my invoices folder." "Forward this to Tom, tell him it's his now." "Unsubscribe from this." "Archive all of these" takes the mails you chose.
- **Move a meeting.** "Move the 3 o'clock to tomorrow and tell them." It asks with both times and the names of those who hear of it, in Thunderbird, Google Calendar and Outlook in your browser. It leaves alone what repeats and what somebody else called.
- **Clear out your mail.** Ask it to delete the mails of one sender, with Gmail or Outlook in front, in your browser. You see the list first, and they go to the trash of your mail. It takes the mails that its search shows, so there may be more.
- **Put in your signature.** Ask it to sign a PDF form with a picture of your signature. Only a picture that you name, only in a PDF form with a place to sign, and only after your yes. It is a picture, not a digital signature. The original stays as it is.

## Calls and meetings

Zoom, Teams, Meet, Discord and Slack. No bot joins your call.

**Notes.** Say "Take notes on this call." It begins only then, never by itself. The bar shows "Taking notes of this call" the whole time, and one click there ends it. It tells you once at the start of each call that the others should know: telling them is your part, and in some places it is the law.

| Say | You get |
|---|---|
| "What did they just say?" "Sorry, I missed that." | the last sentences, with who said them |
| "Who promised what?" "What do I have to do?" "What did Ben say he'd do?" "When's that due?" | what somebody really took on, with the day. A day that was changed later in the call counts, and "we should some day" does not |
| "What did we decide?" "Any open questions?" "What did she say about the budget?" | decisions, questions nobody answered, or the words themselves |
| "Recap the call." "What did I miss, I was away for five minutes?" | all of it, or only the last minutes |
| "Put my tasks on my to-do list." "No, just the invoice thing." | your own tasks in your list, with the day |
| "Draft the follow-up email." | a draft in Gmail or Outlook if one is open in your browser, else in your mail program. It is never sent, and To stays empty |
| "Remind me of that before the next call." | ten minutes before the next entry in [your calendar](#long-pages-mail-and-papers), or, if it does not know your calendar, the moment your next call opens |
| "That was Maya." "That was Maya, not Kate." | the right name for that voice, from the start of the notes |
| "Off the record." "Back on the record." "Stop taking notes." "Delete the notes from that call." | it stops writing, goes on, ends, or deletes after your yes |

- **Who is who.** It tells voices apart on your PC. For that it asks once whether it may fetch a file of 28 MB. Names come from the tiles of the call where the program shows them, from what people call each other, and from you. Where it is not sure it says "voice 2" and not a name.
- **What stays on your PC.** Everything: the sound is turned into words here and then dropped, and the words lie in `data/addons-data/callnotes` as long as your call logs do. Finding tasks and decisions needs no AI model. Say "Write up the call with my model" for a fuller text: then the words of that call go to your AI model, and it tells you to whom. What comes back is checked against the call, and a name, a number or a day that nobody said is left out. With the ChatGPT voice, what is read out to you goes there, as always.
- **Your own words** come from your microphone. What you say while you are muted in the call, or to TerpPilot, is left out, as far as the call shows its mute button.
- **How good it is.** It was tried with invented calls of two to four minutes and computer voices, played through a sound cable. In calls it had never met before, it found nearly all tasks, most with the right name. It got the day wrong or left it out for about every third task, and it missed more than half of the decisions. Your own model does better with days and decisions, so ask for “write up the call with my model” when they matter. Nobody has used it in a real call yet. Rooms with several people at one microphone, strong accents and people talking over each other will be worse. The rules for tasks and decisions know English only. Read the draft before you send it.

**In the call.** "Mute me." "Raise my hand." "Share this window." "Share my screen." "Stop sharing." They press the buttons of the call from whatever window you are in. Sharing asks first, with the name of the window that the others will see, and then chooses exactly that one. If it is not in the list, nothing is shared. This was tried with practice calls and with Chrome's own question what to share, not in the real Zoom, Teams, Meet or Discord.

## Dictation

Hold **Ctrl+Alt+D**, speak, let go. Your words are typed where the cursor is. No call is needed, and your voice stays on this PC, unless you chose ears on another one. In a call, "type everything I say" does the same until you say "done". The live voice gets silence meanwhile. Only words in the same breath as that sentence go to OpenAI.

You can start the message in the same breath as the request. Try "Type what I say: Hi Ada." Even if the first words sound like a command, they go into the box. To finish, say "done" on its own.

In English, a pause matters. "All done" on its own ends dictation. To write it and keep going, say "type the words all done" in one breath. This also works for "scratch that", "stop dictating" and "new line". Say "new line" by itself to make the actual line break.

Dictation stays out of password boxes and terminals. If you move the cursor or select other words during a correction, check the message on the bar.

**Say it as you would to a person.** "Tuesday, no, make that Thursday", "to the marketing team, no, to the sales team" and "scratch that" put it right. False starts and words said twice are left out. Spell a name right behind it: "Catherine, that's K-A-T-H-R-Y-N". If something could be meant as you said it, it usually stays.

**Numbers, signs and lists** are written the way you would type them, and [the table below](#dictating-numbers-signs-and-lists) shows how. In a sentence about them they stay words.

**It fits the place.** A chat, a mail, a search box, a sheet and a code editor are each written in their way, and so are boxes for an e-mail address, a number, a date or a subject. New words get the right space, capital and full stop on both sides of the cursor. Say "use the casual style here" when you are not dictating, and it writes small letters in that app; "use the plain style here" writes as you say it. Settings, "Dictation fits the program", has the other choices. Numbers as digits, signs, lists and mended slips each have a switch there too, or say "write numbers as words when I dictate" in a call.

**Nothing is lost.** If there is no box to type in, or it took only part, the text waits on the clipboard. "Paste what I said" brings back the last one, for ten minutes.

**Change what is written.** Mark it, hold the key and say how: [Changing text you marked](#changing-text-you-marked).

Names it always gets wrong go into Settings, "Your words". Or say "add Katrin to my words" on its own while you dictate, or spell it: "add Y-A-V-U-Z to my words". To try a spelling, enter `cloud code = Claude Code` there and type `I use cloud code` in **Try a sentence**. Only the spelling is checked, on this PC, without a speech model. Leaving both boxes saves the words and never the sentence.

Dictation is made for English: with another language chosen in Settings it writes in that one, but types corrections, signs and numbers as you say them. It never goes into a terminal, because there every line can run.

**Mend it afterwards.** "Tidy that up", said on its own while you dictate, mends grammar and slips. To have it every time, switch on "Tidy up after dictating" in Settings; it is off at first. Either way that text goes to your brain.

## Changing your mind

| Say | What happens |
|---|---|
| "No wait, make that four." | What is running takes the change along |
| "Stop." or Escape twice | It ends right there |
| "Undo that." | Your whole last request is put back |

## Dictating numbers, signs and lists

While you [dictate](#dictation) in English, these are written the way you would type them:

| You say | It types |
|---|---|
| "We meet at three thirty pm." | `We meet at 3:30 PM.` |
| "It costs twenty five dollars and fifty cents." | `It costs $25.50.` |
| "I need twenty five chairs and two tables." | `I need 25 chairs and two tables.` |
| "Write to sam dot lee at example dot com." | `Write to sam.lee@example.com.` |
| "Smith ampersand Sons" | `Smith & Sons` |
| "Bring milk and slash or eggs." | `Bring milk and/or eggs.` |
| "The plan, open parenthesis, see page 4, close parenthesis, is good." | `The plan (see page 4) is good.` |
| "Snake case user name", at the start or after a pause | `user_name` |
| "Number one, buy milk. Number two, call the bank." | `1. Buy milk`<br>`2. Call the bank` |
| "Bullet point fruit, sub bullet apples, next bullet bread." | `- Fruit`<br>`  - Apples`<br>`- Bread` |
| "Send it to the marketing team, no, to the sales team." | `Send it to the sales team.` |

- **Numbers.** Counts up to twelve and a number that begins a sentence stay words, and so does what can be read in two ways, like "nineteen ninety nine". To have words everywhere, switch off "Numbers as digits" in Settings.
- **Signs.** Many more go by their names, also "thumbs up emoji". To get the word and not the sign, say "literal comma".
- **Lists.** "Numbered list" begins one, "next item" goes on and "end list" ends it. "To-do item" makes a check box and "heading" a heading, but only where Markdown is read, as in Obsidian, GitHub and Discord, and in code editors. Elsewhere they are a plain point and a plain line. Word, Slack, Notion and Gmail get the marks `1)` and `•`, so that they do not start a list of their own on top. In a box of one line the whole list goes on one line.
- **In the middle of a text.** Put the cursor there and dictate: the spaces, the first capital and the last full stop fit what stands around it. This needs a box that tells TerpPilot what stands in it.
- **Boxes of a form and sheets.** In a box called Email or Phone an address or a number is written in one piece, and in a cell of a sheet a number is in digits. You can switch that off in Settings, under Dictation fits the program.
- **Lost it?** Say "paste what I said" in a call, or on its own while you dictate. The last text is kept for ten minutes, only in memory. What you say into a password box is not kept.

## Changing text you marked

Mark some text, hold **Ctrl+Alt+D**, say what should be different, and let go.

- **For your brain:** "shorter", "more polite", "in Spanish", "make the last sentence friendlier". The marked text and your words go to it. If a number, a link or a name would get lost, it tries once more, then leaves your text as it is and says why. A summary may leave such things out, and so may a change where it is not sure that a word is a name: then the bar says what is gone. Read it before you send it.
- **Done on this PC, without a model:** "all caps", "title case", "sort them alphabetically", "number these lines", "remove the emojis". "How many words is this?" is answered in the bar.
- **In steps.** For two minutes you can go on without marking it again: hold the key and say "even shorter", "no, warmer", "try again" or "back to the original". Leave the cursor behind the new text. If TerpPilot cannot find that text there any more, it changes nothing and says so.
- "Undo that", said the same way, brings your old text back.

Anything that is not such an order is typed over the marked text. The steps and the changes without a model are for English only.

The rules behind both parts were tested with written sentences and test boxes, not yet with a real voice in the programs named here.

## Undo

"Undo that", "undo the last three", "undo everything", "undo the rename", "put the volume back". Right after a request that can go back, a small **Undo** stands beside the bar for a few seconds. It does the same as saying "undo that".

Open **History** first to see what Undo can try to put back, what stays and what is uncertain. The preview changes nothing. An edit you made since can still prevent Undo.

It puts back text, files, windows, settings, sound and drawings, also files it put in the Recycle Bin. What you changed yourself since then stays as you left it. What was sent, posted or deleted for good cannot be taken back, and it says so. If another program still has a file open, close it there and say "undo that" again. More than ten minutes later, "undo that" means your own last step in the app.

If you changed a draft again after TerpPilot rewrote it, Undo can put your old words on the clipboard so you can paste them yourself. If the site has turned the same box into a password field, Undo leaves it alone and copies nothing.

What it asks before it does it: [You stay in charge](SAFETY.md).
