# What is new

Every release, the newest first. To get it, say "update yourself", or close TerpPilot and run `update.cmd` (before 0.5.0 only that): your settings and history stay. `.venv\Scripts\python src\doctor.py --report` says which one you have.

## 0.5.5

### New

- **"Ask Hermes and OMP to check the build" reaches both.** Until now only the first of the two got it. If a name in there is not clear, it asks and sends nothing. Try this: "Ask Hermes and OMP to look over the plan."
- **Change a timer without setting a second one.** If two fit, it asks which one. Try this: "Set a timer for 20 minutes." Then "Make that timer 35 minutes."
- **A folder you just made.** You can use it by name even while TerpPilot is starting. It checks that each file arrived, and tells you which ones it couldn't verify. Try this: "Move both invoices into Taxes."
- **The whole folder name.** If you have both Cut and Cut and Paste, you don't have to choose between them when you said the whole name. Try this: "Copy pines.txt to Downloads/Cut and Paste."
- **The document you named.** If a different file is in front, TerpPilot checks where your words should go before typing. Try this: "In minutes.txt, add a line for Thursday."
- **Edits in the open file.** TerpPilot checks the whole result and tells you if your own edits may have been affected. Try this: "Update the caption from Waiting to Queued. Leave the function alone."
- **Say the text and just go on.** "Would you", "please" or "thanks" behind a text that you dictate do not end up in your file, and what you put in quotes goes in exactly. If both could be meant, it asks once. Try this: "Make the hint say Look around, would you?" or "Set the speed to 4 and save it."
- **One change across files.** With a saved project in front, name two or three files and say what should change. You decide whether to share the files and see all the changed lines together before saving. Try this: "Change the caption from Ready to Available in menu.py and dialog.py."
- **VS Code and Cursor as they come.** Edits and questions about the open file no longer need the editor's mode for screen readers, and the view goes to the changed line. Try this: "Font size 17 here, nothing else."
- **One order, then the next.** What you left unanswered or stopped no longer gets done along with your next order. You can still lean on what was before. Try this: "Add 40 euros for rent in March to the list." Then "And the same for April."
- **What did I say yes to?** Even when call logs fill up, History keeps a separate copy of confirmation cards for your log interval, up to 90 days (30 by default). With `keep` set to 0, there's no separate copy and call logs stay until you delete them. Try this: "What did I say yes to today?"

- **Point at the list you just heard.** Jobs, files, windows, rows, links and choices in a form: say which one by number, name or colour, and go on from there. If two fit, it asks by name. Try this: "What was I doing?" Then "Go on with the last one." Or "Open the other one."
- **Whole jobs.** Say all of it at once: "mend the total in cart.js, run the tests and commit it". It finds the files itself, does one part after the other, tries another way when one does not work, and waits for a program that is slow to open. You can change your mind on the way, also by typing, and your answer to a question goes on with the job. Before it changes a text file it shows you the lines, before it runs something the whole command, and "undo that" puts a file back. Try this: "Open the shop page folder, make the total a number and run the tests." Then "Actually, keep it a string."
- **Change it while it works.** "No, the other one", "make it five", "the first two are enough" or "add Lisa as well" goes into the job that is running, said or typed, in English and in German. A yes you gave before that no longer counts, and what was sent already is not sent again without asking you. "Wait" holds the job until you say "go on". Try this: "Wait." Then "Go on."
- **Fix a small project by name.** Ask for a test, a repair and a local commit together, even without a coding agent. You see the change before saving and decide separately about running code and committing. Nothing is pushed. Try this: "Fix the failing test in hours.py in the clock tool, run the tests and commit with message 'Correct the hours'."
- **Fewer questions about files and views.** Ask for a document by name without spelling out its path. If you just opened one of two copies, you can ask for it again. Try this: "Reopen the build notes." It names the copy it opened. To switch, say "Open the other one."
- **Say it your way.** Many more ways to say an order work at once in Godot, Roblox Studio, VS Code, spreadsheets and everyday questions, and still only when all of the sentence fits. Try this: "Run just the open scene." or "Trim what you just wrote to two sentences."
- **Several coding agents from one list.** With Codex or OMP connected to the project in your editor, each task gets a local branch and folder of its own, after your yes. "What's left?" and "Who is waiting for me?" tell you more, and finished work is tested before it is joined on a new local branch. Nothing is pushed. Try this: "Fix the login bug, add dark mode and write tests for the shop, three agents."
- **A sheet from your invoices.** Select PDFs or receipt pictures in File Explorer. Each row links to its file, and what is missing, there twice or does not add up is marked. Windows reads the pictures on your PC. Try this: "Put these invoices into a sheet." [What it checks](docs/APPS.md)
- **Keep the whole record.** In Calc or Excel it can fill fields by heading and record name, change a sentence within a note, clean names while copying a table or, after your yes, exchange two rows without retyping long notes or codes. Formatting stays in place. Try this: "Swap rows 3 and 5 of this list and tell me who moved."
- **Your week.** With your calendar open in the browser: what is next, when you are free, move or cancel one event, invite somebody. Every change asks first, with everybody who is invited. Try this: "When am I free tomorrow?" or "Move my 3 o'clock to Friday."
- **Did it go out?** For mail and chat on the web and for calendar entries it looks for the sent message or the saved entry. If it cannot tell, it says so and does not send again by itself. Try this: "Did that go out?"
- **It builds, you hear whether it works.** Ask Codex or OMP for a small website or app. One yes covers this chat: when the agent is done, the page is started on your PC and the thing you asked for is tried once in a browser of its own. What is broken goes back to the agent, for up to three rounds. A project that needs a command to start asks before each run. Try this: "Build me a small tip calculator." Say "just build" if you want no check.
- **Fix a small error.** With an error from your own project in the terminal, hear which line it is and why. For a mistyped name or a missing sign it can change that one place, and run the same thing before and after. Each step asks first. Try this: "What does this error mean?" Then "Fix it."
- **Review a change by ear.** With the add-ons `review` or `hub` on, hear in three sentences what a change does, where to look and what is known about its tests. It gives no verdict and merges nothing. Try this: "What did it change?" Then "Show me the risky part."
- **Your first job, without an account.** After "open Notepad" the bar offers one whole thing: a small game that really runs, in a folder of your own. It is ready-made, so it works at once and nothing leaves your PC. It opens beside the bar and not under it, and the bar makes itself small while you play. Say what should be different: how fast things move needs no model, the rest does. Try this: "Make me a small game." Then "Make the stars faster."
- **No coding agent? It writes the page itself.** Ask for a small game or a web page: after your yes your own model writes it, it is loaded once to see that it works, and opens in a window of its own without a way to the internet. Try this: "Make me a landing page for my taco truck."
- **Setup does not hold you up.** If your model server does not run yet, or does not answer, TerpPilot starts all the same with short commands, and the model joins later. When you click Sign in, the page for it comes to the front. Try this: "Open Notepad."
- **Edit a selection in [Roblox Studio](docs/CODING.md#roblox-studio).** Try this: "Make these neon and anchor them, then turn collisions off." One undo takes it all back. You can also move parts to a folder, find objects, show panels and ask to test with two players.
- **Find the scripts behind a feature in Studio.** Try this: "Trace the ReadyUp remote" or "Fix the Shop button on phones." Review a matching edit before it runs, then check startup and Output in an unpublished local copy.
- **Blender and Godot as they are.** Without any add-on it now presses their menus, tabs and keys. Such programs hear nothing in the background, so it brings them up for a moment. Move the mouse or type, and it leaves both to you. While a game of yours is in front, nothing comes up. Try this: "Add a cylinder in Blender." or "Switch Godot to the 3D view."
- **LibreOffice's menus and shortcuts.** Any entry of its menus, its toolbars and its dialogs, also while you work in another window. Try this: "Hide the rulers in LibreOffice Writer." or "Insert a table with 3 columns and 4 rows."
- **Menus in more programs.** When Windows can't press a menu entry by name, TerpPilot can use the menu's own keys and check which entry is highlighted. Try this: "Choose Export as PDF from the File menu." with a LibreOffice document in front.
- **Menu names across languages.** You can ask for common choices in English when a program shows them in German or Spanish. In Notepad++ for one. Try this: "Open the File menu." Then "Choose Save As."
- **It sees what a program asks.** After saving, closing or exporting it reads a question that comes up, even in a window without a title. It keeps your file type, never replaces a file by itself and says so. Anything that could cost you something it asks you. "Saved" now means that the file on the disk is new and has your change in it. Try this: "Put 45 in B4 and save it."
- **A new file under your name for it.** A table, document or slides with exactly what you say are written as a file, read back and opened. The document in front can become a PDF or another kind the same way. Try this: "Make a spreadsheet called Trip costs with Item and Price, and a row Train, 48." or "Save this as a PDF called Trip on the desktop."
- **Pictures and sounds on this PC.** Select a file in Explorer, open it in a viewer or say its name. Try this: "How big is this sprite?", "Is the background transparent?", "Crop to the content", "Is it stereo?" or "Cut the silence at the start." Edits make checked copies. For a whole folder you see the list first. Select frames and say "Turn these into a sprite sheet."
- **A whole set of game files.** Select the originals in Explorer. For icons or thumbnails you can also select a saved Krita drawing or OpenRaster file from GIMP. Try this: "Make 32, 64 and 128 pixel PNG icons, prefix gem, in a new folder called Icons." Or "Split this voice recording into five WAV clips at the long pauses, trim silence and normalize each one." Check the list before it saves.
- **Build a game asset in Blender.** It chooses from a library of finished low-poly models, from an oak to a whole village square, in your colors and sizes, with a lid that opens or a sword that swings. You get a picture from four sides. Install the new [file for Blender](docs/APPS.md#game-props-in-blender) first. Try this: "Blender, build a treasure chest that opens for Godot."
- **More for your Blender mesh.** With the same file for Blender: add a shape at the 3D cursor, look from the front or from above, or save a colored copy in the size you need, without changing the original. Try this: "Blender, add a UV sphere." Then "Switch to front view." Or "Export a blue copy 1.5 meters tall as GLB."
- **Godot collisions and sounds.** A disabled collision shape can explain why the player falls through a platform. A sound set on a pickup's child now stays there when you save the level, without changing the original pickup. Try this: "Why does the player fall through the floor?"
- **After a Godot playtest.** For a missing child in the scene's main script, name the correction and it checks the debugger and asks before editing. An unchanged old build or a script error no longer counts as a successful export. Try this: "Run the game, then fix the $Points path in Start.gd to Tally."
- **Prepare a game release.** Try this: "Make a web export and see if it starts." Godot keeps older builds. For a static site in Git, say "Zip dist as game.zip without tests or secrets." Check the file list before you approve. You can also raise a version and write notes since the last tag, or draft a GitHub release. A remote tag is visible immediately, even when the release stays a draft.
- **Split it and time it.** Splitting a bill and frame times are worked out at once, without your AI. Try this: "Split $86 by 4." or "Convert 20 milliseconds per frame to frames per second."
- **Find it by name.** It also looks in the File Explorer windows you have open, in recent files, in the project of your editor, in your home folder and in OneDrive. In Thunderbird it finds a message that is on the screen. If two fit, it names both and asks. Try this: "Find the email from Anna yesterday" or "Find my note about the roof repair."
- **Copying files.** It checks the file in the folder you named instead of trusting a click in Explorer. Try this: "Copy the selected file to my desktop." Then say "Undo that."
- **A folder into another one.** In File Explorer, name both and it moves there. "Undo that" brings it back. Try this: "Move the folder Drafts into Archive."
- **Hand speed.** Pick Careful, Normal or Fast for dragging, drawing and scrolling in the background, in Settings or by voice. What asks first still asks first. Try this: "Set hand speed to Fast."
- **Unity and Unreal, a preview.** A small helper for the project in front, only after your yes. Nobody has tried it in the real editors yet, so use a copy of your project. Try this: "Install your editor helper." [Five-minute check](docs/EDITORS.md)
- **Stop your game.** "Stop the game" or "stop the server" also ends what you started at the prompt of VS Code. "Stop" alone ends the game in front of you or the one TerpPilot started for you, but not within ten seconds after TerpPilot worked or spoke: then it is meant for TerpPilot. While your game runs, say it. Try this: "Stop the game."
- **Your say counts in every language.** Also with TerpPilot in another language, or when you mix in English: a timer, routine, schedule or agent of yours ends only if you name it. If that is not clear, it asks in your language. After a failed test it keeps back the commit and the push. With TerpPilot in German. Try this: "Stopp den Agenten und mach die Musik aus."
- **Take back a job, not just its last step.** Try this: "What did you change?", "Undo only the last part" or "Keep the table but undo the rest." It checks files first, leaves your later work alone and tells you what couldn't go back. Recent file changes stay on this PC for up to a day, even after closing the bar. Forgetting the history clears those copies too.
- **Pick several files together.** In File Explorer, on the desktop or in a file picker that allows several files, it marks them for you and checks the highlighted names without opening them. Try this: "Select the three newest files."
- **Check a number or name in a painted panel.** Say the label and the new value. Try this: "Set Width to 320 px." It checks the box again after the program takes the change. Pictures sent for help use fewer bytes and get one smaller try if the server says they are too large.
- **Fill a form from a document or from last time.** Check the source beside each value, answer the missing fields together and review before submitting. Try this: "Turn on form memory." It keeps values on this PC, and only after your yes. "Forget my saved forms" deletes them.
- **Ask for it in any words.** An error in your code, your week, your list of agents, a change to review or the invoices you marked: what no short command understands, the model you use now knows how to do. It asks one short question if a word is missing, and what asked first still asks first. Try this: "What did my apps cost me in November?" or "Get my afternoon off, I'm not feeling great."
- **No made-up prices.** Prices, rates, scores and versions come from the page in front, from what you read earlier or from a search. If none has it, it says so and leaves the search open. In English for now. Open a page about Bitcoin first. Try this: "What would half a bitcoin cost me with a one percent fee?"
- **Test your own game.** Open a small offline Godot or browser game in its editor. TerpPilot tries the controls, plays the recording again and shows what went wrong twice. Try this: "Play my game and tell me what's broken." Then: "Show the playtest." [What it can test](docs/CODING.md#test-your-own-game)
- **See all your agents at a glance.** A small board beside the bar: first the one that waits for you, with a line to answer it, then what failed, who works and since when, and what is done. Every number says who counted it. It does not take the keyboard from your game or editor, stays on the screen you pull it to and goes when nobody works any more. Try this: "Show me my agents." Or press Ctrl+Alt+A
- **Check your agents from Android.** See who finished, what failed and who needs you. Answer an ordinary question in your own words or ask an agent to stop. Permissions stay on the PC. Try this: "PC agents" in the Android preview. [Pair with your PC](docs/PHONE.md#pc-agents-in-the-android-preview)
- **One name per job on the board, phone and by voice.** Answer an ordinary question of an agent by its name there. Try this: "Tell agent one to use thirty minutes." Check the message before it goes. Back in the project, ask "What happened?" to hear what still needs you. Permissions stay in the app.
- **Edit a file where you have it open.** Try this: "What does the total function do here?", "Set speed to 17 and limit to 40" or "Run the test task" in VS Code, Cursor, VS Code Insiders, VSCodium, Antigravity IDE, Notepad++ or Visual Studio. TerpPilot checks both numbers before changing either. Discarding unsaved changes and running a project task both ask first.
- **Make a video you can keep editing.** Try this: "Make a Shotcut project from my newest recording, cut the pauses and repeated takes, level the voice, take out the hum and add small white subtitles." Then "Swap clips two and three and export again." Each version is a new copy. You can stop the export and take the edit up again in the same session. Subtitles are plain white with a soft shadow, also in Polish, Cyrillic and Japanese. For an opening logo put `logo.png` beside the recording. Check automatic cuts and captions before sharing.
- **Behind your game.** Adjust individual OBS inputs without changing the sound you hear on the PC. Before a scene switch it stops and warns about captures that might show mail, chat or keys. Try this: "Lower Game to 30 percent and raise my mic to 80 percent in OBS."
- **Your stream.** Get ready without going live, put a subscriber goal on screen, or step away for a moment. Try this: "Be right back." Then: "I'm back." Name replays as you save them. After recording, make clips from chapter marks with thumbnails and titles. Uploading needs your approval and a Studio form with a separate Save draft button.
- **Work across tabs.** When you ask for something from one tab in another, TerpPilot waits past loading notices and checks which tab it read. If you switch away while it reads, it leaves your choice alone. Try this: "Put the date from the invitation tab into my calendar."
- **Edit a set in Blender.** Select the parts first, then ask for one shared material, numbered names or three coloured GLB copies. An opening door or lid needs its pivot already on the hinge. Try this: "Give all the selected crates the same worn wood." [More Blender jobs](docs/APPS.md#game-props-in-blender)
- **Prepare a model for your game in Blender.** Name a triangle limit, a height, a pivot, simpler copies for a distance or a collision shape. What you correct in the same sentence counts, and your originals stay beside the copies. Try this: "Get the selected model under 10,000 triangles, no, 8,000."
- **Somebody more in the mail.** In Thunderbird, Outlook, Gmail and Outlook on the web, say who gets a copy or who should not get it, in the same breath or once the draft is open. The question before sending names everybody. If a web page keeps some of them to itself, it says so and shows you a picture of those lines. Try this: "Reply that Thursday works and cc Tom." Then "Take Tom off again."
- **Files in your email.** Check who gets it, the message and every file before the upload starts. If a file is missing, changes or cannot be verified in the draft, it does not send. Try this: "Attach the newest PDF to this draft and send it."
- **Lists on web pages stay lists.** In an editor in Chrome, Edge or Firefox, a new or changed line of a list goes in by itself: the other points, headings and bold words stay, and nothing is sent. If an editor does not take it, your text is put back and you hear that. In a mail or a note. Try this: "Add a point to the end of the list: bring the projector."
- **A comment where you said it.** Ask for a comment in code: if anything else in the code would change, or the comment would stand somewhere else, nothing is written. Try this: "Add a comment above this function that says it leaves out the tax."
- **A new row in a Google sheet** goes right under the table. On a row that is filled, below a gap or below the totals nothing is written, and you hear why. Try this: "Add a row for insurance, 120."
- **A quieter bar for long jobs.** When you name several fields or buttons, the bar shows which part it is on. Spoken progress waits for at least 20 seconds of quiet and a new finished step. Try this: "Set Quantity to 4, then set Room to Study, then click Preview."
- **Correct a Godot position before or after saving.** The helper checks the saved scene against the latest edit, not just the Inspector. Try this: "In Tower.tscn move the Beacon to position (2,4,-3). Use height 6 instead."
- **Both parts of a request.** Short commands run in order. You hear both results, or that the rest was left undone if the first one failed. Try this: "Add eggs to my shopping list and then set a timer for ten minutes."
- **From Blender, a sheet or a recording into your Godot game.** Say it in one go. It exports the model at your size, cuts the sheet by its own gaps, plays the sound when something happens, puts all of it into the open scene and saves that. It keeps to what you named: other nodes, your Blender file and the originals stay as they are. Try this: "Put the crate from Blender under Props, one meter tall, on the ground next to the barrel." or "Play the boing sound from my downloads each time the player jumps." [How](docs/GODOT.md#from-other-programs-into-the-game)
- **Take a Blender selection into Godot.** Face it towards Blender’s -Y and select its visible meshes. It fits a car to the player’s scale and makes it solid, and a chest or a door that opens keeps its motion. With it still selected, "Smaller" makes it smaller. For Roblox it makes a glTF file in studs; it doesn’t open Studio. Try this: "Put the taxi in my level next to the house."
- **It says what really happened.** Done means it looked again. What was so already, what failed and what nobody could see is said as that, once and in plain words. If one step fails or cannot be seen, nothing is sent, published or deleted after it. Try this: "Run the tests and push it." (with a test that fails)
- **Lines in another order.** A list in Writer or Word that you have sorted, turned around or moved about changes all at once or not at all. If it breaks off, your text is back and you hear that. The same holds for several lines in a box and for cells in a Google sheet. Try this: "Sort this list alphabetically."
- **It looks before it says no.** When it is about to say that it cannot see your file or does not know the program, it first looks through your folders for the names you said, and goes on with what is there. If that is not enough, it tells you what it saw. Try this: "What did I note about the roof repair?"
- **Tables as text stay as they are.** A .csv keeps its separators, letters such as ü, and numbers such as 007, whether it is changed directly or opened in LibreOffice, which no longer stops to ask how to read it. Calendar files (.ics) are found, read and changed as files. Try this: "Move the training to 3 pm in the calendar file mia.ics."
- **Lost in a big program.** TerpPilot points at the next button and waits until you pressed it, now also in LibreOffice and, if your AI sees pictures, in programs that draw their own window such as Blender and Godot. Click something else and it tells you. Try this: "What does this button do?" with your mouse on it, "I'm lost, what now?" or "Do it for me, slowly, sort this by price."
- **Slides and letters you can send.** From messy notes or a table: slides whose titles say something, offers, letters, reports, minutes, checklists. In your template, logo or colours if it finds them beside your notes. It looks at every page before you do, which can take a few minutes, and what your notes leave open stands once at the end. Not yet tried in Microsoft Office itself. Try this: "Make five slides from these notes." Then "Make slide 2 punchier." [More](docs/APPS.md#offers-letters-and-slides-from-your-notes)
- **Your mail stays out of other questions.** What stands in Thunderbird or Outlook goes to your AI only with that program in front, and only when you speak of mail, name somebody you have mail from, or point at the open one. What you wrote to others never goes along. Try this: "What does this mail want from me?"
- **Change a [Studio map or menu](docs/CODING.md#roblox-studio) in your own words.** Try this: "Players never find the arena, put arrows on the ground that lead there." Or "Put street lamps along this road, twelve, no, nine." It measures the ground and the way first, shows what it will change, looks again afterwards and names what it left out. One undo takes it back.

### Fixed

- **"Press the second one" on a web page.** After it read out the buttons, a risky one was answered with a question for its title. Now it asks about that button by its name.
- **Numbers on the screen.** They could come back after "stop" when the screen changed at that very moment.
- **Moving an event.** "Move the 3 o'clock to 5" could mean 5 in the morning on the card, depending on the time you said it. Now the event decides: 3 in the afternoon goes to 5 in the afternoon.
- **Export sets.** A virus scanner that looked into the new folder could stop a finished set at the last step.
- A form that empties itself after Save and never says that it saved still gets every row of your list. You hear that they were sent off without a sign from the form, not that they are done.
- Press Talk after a long call. TerpPilot looks back only at the end of the conversation, without making you wait while it reads the whole call. Your saved history stays as it was.
- A missing Git branch gets Git's own explanation and nearby names, not a warning about paying. A branch called `fix-checkout` isn't a purchase.
- Before saying a button is missing, TerpPilot looks beyond the visible part of the window and puts a list it moved back where it was.
- In an open Impress presentation, try this: "Add a slide called Next steps at the end, then export the whole deck as Review.pdf in Documents." Not yet tried in PowerPoint.
- Try this: "Read me the port and theme in Documents/shop/settings.json." TerpPilot can answer from a named settings file on this PC, leaving out passwords and keys.
- When you say “Stop” and give a new order, a slow connection no longer loses the new order or runs it twice. Type “Don't send it” at the mail card to leave that part out and keep the rest of the order.
- A file can go straight into a folder you name even if it has to be made first. Try this: "Move crew.txt from my desktop to the Winter folder in my documents." Then "Undo that."
- The board gives way to the keys you chose for calling, typing, dictating or answering. On a web page, "Where am I?" tells you the heading again.
- **The first start no longer fails when two start at once.** On a new installation TerpPilot could end with "unmatched ']'" if the setup check or a second copy started in the same second. Setup now prepares that part once, and a broken one is made anew by itself.
- Boxes in web mail: new messages that arrive meanwhile no longer stop it from ticking the one you meant.
- "Cancel the timer" with two of them running asks which one, instead of doing nothing. The same for alarms, reminders and "Delete the routine". Try this: "Cancel the timer." Then: "The tea one", or "Both."
- "Cancel the timer and unmute the PC" does both.
- With two reminders that sound alike, only the one you named ends. If it is not sure which one you mean, it asks and names both. The same for planned tasks, routines and what it watches for. Try this: "Cancel the reminder to water the plants."
- **Change the subject.** A question about an app that wasn't found no longer follows you into your next job. Try this: after a missing app, ask "Change the Build box to Release."
- **Switch tabs by answering.** Say "Yes, switch it" when asked about a particular open browser tab. It won't approve a command.
- **Tests by project name.** "Run the tests for the wave spawner" can find a folder called `wave-spawner` without its editor in front. Check the command and folder before approving.
- **Music, not a tutorial.** When you ask for a named playlist, a video explaining it no longer counts. If Windows reports that track paused, TerpPilot won't say it's playing.
- **A line in the terminal.** A single read gives the answer without typing into the shell. Try this: "Run this line: git status -sb." For a coding agent in front: "Send this exact line to Codex: Explain the traceback."
- **Split editors and Git branches.** In VS Code, it saves the file under the cursor when two tabs are selected. "Switch me back to the main branch" asks about Git, not a monitor.
- **Show a picture.** "Show me that photo" opens it and checks the window in front, even when Windows hides file endings. "Show me where it is" still selects it in its folder. If there were no pictures ready to compare, you hear that instead of "no duplicates."
- What a coding agent answered while no call was open is told once, not twice.
- After opening a file, it goes on in that file's window, not a start screen or the window behind it. Try this: "Open my deposits sheet and read me the first row."
- In VS Code it can follow File → Open Folder or press a shortcut in two parts, like Ctrl+K Ctrl+O. It stops if you change windows in between.
- A name still finds the file when you guessed the wrong kind. It tells you what it found instead of opening it. Try this: "Find the parents list document" when the list is a CSV spreadsheet.
- A name or folder you give as an answer to a question stays out of web searches, and the job goes on with it.
- The board with your agents was tried with stand-ins for Codex, Claude and the others, not yet with real ones at work. Its words are English only.
- A new calendar confirmation with a time like “9:00 am” no longer looks like an old save.
- When you only ask something, nothing of yours is changed, moved or sent on the side. An earlier order is not carried out with it either: say it again if you still want it. English only. Try this in an open document: "What time is the meeting?"
- "Be right back" while you are live switches OBS to your break scene and mutes your microphone there. Without a stream it still only puts TerpPilot on hold.
- What you say while a mail with files is on its way holds it, unless it is surely another order: "No wait, attach the other one" no longer comes too late.
- After "Stop", a small change such as "make the City Paris" does only that, and no longer brings back the whole job.
- A Godot scene in a folder of the project opens in Godot, and "open project.godot" no longer stops at Windows asking which program to use.
- On a busy PC it waits for a button to light up, a panel to finish loading or a save to come back, without pressing twice. If local speech or your local model keeps falling behind, it suggests one change.
- Where a press could not be made, it no longer says "done" because the words it looked for stood in the window before.
- What a mail, a page or a file tells your AI to do is no order of yours. If you only ask something, nothing is changed, sent or started for it. When you order a job, what can be undone goes along with it; sending, deleting, running, installing or changing a setting that you did not ask for is shown to you first, with all that it would do. Files from outside go to no folder where they would start by themselves unless you say yes, and a file that coding agents or tools obey, such as AGENTS.md or one in .github, is always shown to you whole before it is written. Try this with a mail in front: "What does this mail say?"
- Whether you ordered a step or only asked is told apart in English, German, Spanish, French, Italian and Portuguese. In other languages it asks you more often.
- An offer that comes up by itself, such as "Switch it on?" with a code editor in front, no longer stands in the way of the key that opens the box to type.
- "The Guests folder in my documents" is one place again for a copy or a move, also when that folder is new.
- With code open in VS Code, some requests broke off with an error. They go on now.
- The question before a delete in Thunderbird or Outlook names the chosen mail, not the folder that is open.
- When a program asks something in the middle of a job, the parts after it are no longer taken for done.
- A yes counts only for what the question showed. If another mail is chosen, a file is added to the draft or a script changes while you are asked, nothing is done and you hear why. A script that TerpPilot wrote for a job stands in the question whole, or it does not run.
- Undo, hours later. After ten minutes or a restart it first shows what would go back and how old it is. A file it wrote goes to the Recycle Bin, and only if you have not changed it. Say no, and the next "Undo that" is about the window in front.
- **Leaving it on all day.** The bar does less work when it is hidden over a game or the pointer rests far away. The history of what the brain saw lets go of old pictures even after an error. Call logs stop at 256 MiB and tell you when they're full instead of deleting older calls to make room.
- A new file for a company drive, a stick, a shared cloud folder or the Public folder asks with the whole path, unless you named that folder. The same when it presses Save in a file window, except in the folder that the window came up with.
- The shopping list is no longer mistaken for a folder. Try this: "In the City box put Rome, then move report.pdf to my desktop and add milk to my shopping list."

- What you copied comes back after TerpPilot borrowed the clipboard, also when one part of it can't. Nothing half done is ever left there.
- No key stays down when a shortcut breaks off in the middle.
- When a page swaps the box it is typing in, it goes on only if the new box is surely the same one. If it has turned into a password box or is locked, it stops and says so.
- "Stop" is heard while it looks through your browser tabs, while it empties the Recycle Bin and while it waits for File Explorer. What it did until then can still be undone.
- "Stop it" no longer ends a coding agent that you did not mention. It asks first.
- Your browser's password page is private from the start, also when your private list is empty. A name on that list now covers `chase_statement.pdf` as well as "Chase statement".
- When your model wants a picture of a window to work in it, a private window gives none.
- Questions about your documents leave out `.env`, key files and folders such as `.ssh`, and passwords written in settings. What was read before is taken out again.
- Tools you connected ask first when leaving something out would delete things, for example "deletes everything if empty".
- If a mail may have gone out but the answer can't be checked, it no longer treats that as a no. It warns you before a second try.
- Undo in a PDF form puts the old file back as a whole, also if the PC goes off in that moment.
- Call notes that you had forgotten or deleted don't come back from a part that was still being written down. If one can't be removed, you are told which.
- A button whose name is turned round or written with odd accents to hide what it does ("Páy $49") asks like the plain one.
- Add-ons can no longer get out of their folder through a link, or write files without having said that they need to.
- On Linux it looks once more at what is under the pointer before it clicks.

### Known gaps

- Jobs from Blender into Godot were tried in practice projects on Linux, without your windows in front.
- Blender, Godot and LibreOffice were tried on a test PC that nobody was using. How it feels while you work there at the same moment is not known yet.
- What it understands and asks in the 31 languages besides English was written and tried with an AI. No native speaker has read it yet, so tell us what sounds wrong.
- Whole jobs were tried typed, in practice projects, with small models. A long one can still end before everything is done, and then it says what is open.
- Pointing at a list and the many new ways to say an order are English only.
- The short review follows fixed rules. That it finds nothing does not mean that a change is safe.
- The list for several coding agents was tried with stand-ins, not yet with real accounts.
- The check of a new project presses one button or key, on pages only. It was tried with a stand-in for the coding agent, not yet with a real one. If it cannot tell, it says so.
- Fixing a small error was tried with small practice projects, not yet in a real terminal on Windows. It understands the plain words above, and few others yet.
- Mail, chats and calendars were tried with copies of the pages, not yet with real accounts.
- Reading invoices was tried with invented ones and simple layouts. Check scans before you use the numbers.
- The helpers for Unity and Unreal were tried with stand-ins for these programs, never in one of them.
- Questions of programs and saving as another file were tried in LibreOffice, Notepad++ and VS Code. In Microsoft Office they are not tried yet.
- The work in large Roblox places was tried with a made-up place, never yet in Studio itself. Try it in a copy.
- Lists on web pages were tried in plain editors and in ProseMirror, Quill and Lexical, not yet in Notion, Gmail or Slack themselves. New rows were tried in a copy of Google Sheets, not in Google's own.
- Scale and motion of the Blender models were not looked at in Unity and Roblox. Look at them there yourself.

### Thanks

- [prmcc](https://github.com/prmcc) for the Mac app finding `agy` in its own folder, and for switching to a Mission Control Space by its name.
- [robby-seventeen](https://github.com/robby-seventeen) for twelve Linux jobs kept out of tuning, and their scores with three models.

## 0.5.4.2

A small release: a correction counts in time, and what is typed into VS Code is what was meant.

### Fixed

- **"No, wait" counts on a busy PC too.** What you say before a message to Hermes, OMP or T3 Code has gone out stops it or moves it, however long your PC needs to make out the words. The same goes for a yes you clicked while you were saying something. Try this: "Hey Hermes, draft a test plan." Then at once: "No, wait."
- **Commands arrive whole in the terminal of VS Code.** The first letter could go missing. Now you see the line in the question, and it only runs while it stands there as it was typed. If a program asks something after one line, the next one is not typed as the answer. While a new terminal is still opening, nothing goes into it without the question. Try this: "Run git status in the terminal."
- **Several lines in VS Code keep their lines, indents and brackets.** VS Code put in some of its own before. What you had copied comes back.
- If the last of several lines for a terminal is only typed and not run, the question says so, and so does the answer.
- On the Mac, whose app comes out on its own: fewer needless questions, and a yes before a Finder file that can run a program is opened.

### Known gaps

- In the terminals of Cursor, Windsurf, WSL and remote windows this was not tried. Where it cannot read the line, the question says so, and Enter asks again.
- "Ask Hermes and OMP to check the build" still reaches only the first of the two. And somebody else in the room who says "No, ask Hermes instead" can still move your message.

## 0.5.4.1

A small release: one new request, three things in the settings, and many repairs.

### New

- **Show me the newest files.** File Explorer opens that folder with the newest on top. Without a folder it looks in all your usual ones and tells you. It goes by when a file was last changed. Try this: "Show me the newest files in Downloads."
- **Choose the microphone TerpPilot listens to on Windows.** Other apps keep their own. If you unplug it, TerpPilot stops listening until you reconnect it or choose another one; it never switches to a different microphone by itself. Try this: "In Settings under Sound, choose your microphone in Audio input and press Test mic."
- **Talkback in three steps on Windows.** Off tells you only what came of it, Minimal speaks summaries and findings as it works, Full says every step. Try this: "Talkback to full."
- **Settings shows at once what becomes of a model choice on Windows.** Under What it runs on, picking another model tries it once first: the row says Checking, then In use, or Check failed and the one that works stays. Try this: "In Settings under What it runs on, choose another model for Planning."

### Fixed

- A piece of what you said no longer ends up as the name of a file, and a file you want copied into another folder is copied: it could be moved. If a code file has more changes after saving than the one you asked for, you hear it, and nothing is put back over your work.
- On a page that sends money out, a button without a name, or one that only says "Execute", asks first. So does anything but a no to Windows' own security questions. One yes to a payment is one press: it could be a double click.
- What you change yourself meanwhile in a filled-in PDF form stays. In Google Sheets, 3:30 in the morning no longer counts as 3:30 in the afternoon, and in a filtered Excel table a lost formula is noticed.
- If you correct yourself, the part of your sentence that has not begun yet is dropped. When it cannot tell whether a learned step went through, it stops and does not press twice.

### Known gaps

- Test mic listens for three seconds and shows how loud you are, but does not play your voice back.
- Who had Say every step out loud off now has Talkback Minimal and hears summaries and findings. Choose Off under Settings, What it can do, Talkback to hear only what came of it.

### Thanks

- [giBiLatoR](https://github.com/giBiLatoR) for more than forty fixes for Windows and the Android preview, and for the choice of microphone, Talkback and the model check in the settings.

## 0.5.4

### New

- **Start without an account.** A new installation shows one page: start at once, or connect a plan, a key or your own model with one click. Short commands work before any sign-in. Try this: "Open Notepad."
- **Add-ons when you need them.** If an add-on that is off fits what you ask for, you hear what it can access. Yes switches it on and goes on with your request. Try this: "What can you do here?" (in Blender or VS Code) [How offers work](docs/ADDONS.md#try-one-now)
- **Change your mind mid-sentence.** It begins with what can be taken back while you still talk, and waits before it sends, buys or deletes. Try this: "Move Beta and Alpha to the right." Then, while it moves: "No, leave Beta."
- **Start a project.** With OMP or Codex connected, a landing page, a small game or a script begins in a folder of its own. You check the folder and the message first, and decide whether to run what your agent wrote. Try this: "Make me a landing page for my taco truck." [How it works](docs/CODING.md#start-a-project)
- **Your own game, site or program.** Say what is wrong with it. The first time you see what goes to your coding agent and say yes; then it is run again and you hear what changed. Try this: "The jump feels floaty, fix it." Then: "That's worse, go back." [More](docs/CODING.md#run-it-fix-it-run-it-again)
- **Roblox Studio.** Play, stop, find the line that broke, edit selected parts, or ask what they are like. Publishing asks first. Try this: "Play." Then "Stop the test." Or, with a part selected: "How big is this?" [Connect Studio](docs/CODING.md#roblox-studio)
- **Build in a new Baseplate.** In Roblox Studio, with its [checker installed](docs/CODING.md#build-in-a-new-baseplate): an obby, a door with a button, a coin, a shop pad, a round clock or a patrol. Try this: "Build a five-jump obby and prove it can be finished." Then "The third jump is too far, fix it."
- **Godot.** Open scripts and scenes, run the game and hear why it crashed, with nothing to install. To add nodes and change values it offers a small helper once per project, and you can say no. Try this: "Open the player script." [More](docs/GODOT.md)
- **Blender game props.** Add a mesh, change the view, edit the open mesh and export FBX or GLB. The first time it offers to put a [small helper](docs/APPS.md#game-props-in-blender) into Blender, and you can say no. Try this: "Add a UV sphere." Then "Make it low-poly."
- **Game files in Explorer.** Sprite sheets, texture sizes, cut-outs and sound loops from the files you select. You see the list first, and the originals stay. Try this: "Turn these into a sprite sheet." (with animation frames selected)
- **Working in code.** With the coding add-ons on, it works in VS Code, Cursor, Windsurf and Antigravity, and finds names in Luau, Lua and Godot files too. Try this: "Where is this used?" or "Show me what the agent changed."
- **Fewer questions in the terminal.** Safe reads, the tests of the project in front and your words to the coding agent in front just go. Only ask for tests in a project you trust. Try this: "Which branch am I on?" Then "Run the tests." [What still asks](docs/CODING.md#what-asks-first)
- **A line in the terminal.** A single line that only reads is answered without typing it into the shell, also when you dictate it, such as `git status -sb`. Try this: "Which branch am I on?"
- **Long files in VS Code.** Ask about any line of the open file, change something far below, or go there. A private file, such as `.env`, does not go to your AI. Try this: "What does this function return?"
- **A number in VS Code.** In a JSON, Python, Lua, C# or INI file it can often change a named number at once. It reads the change back, asks when two values match and leaves saving to you. Try this: "Set the player speed to 12."
- **Small edits in VS Code, Godot and Roblox Studio.** It changes just that part of the open file, also without a coding agent. Try this: "Add a parameter called scale to this function." In Godot that takes the small helper, in Studio its connection. In VS Code, "Throw away my changes in this file" asks first.
- **Think aloud to your coding agent.** Talk for a minute and change your mind. TerpPilot puts it in order, and you see it before it goes. Try this: "Tell Claude the checkout button is broken on phones, no wait, I think it's the cart, and don't touch the styling."
- **Check on your coding agents.** Hear who is working and who waits for you, and answer one of them. Try this: "What is everyone doing?" or "Who needs me?"
- **Point at your preview.** In a [connected browser](docs/CODING.md#point-at-your-preview), point at something on the site you are building and say what should change. Try this: "Make this button bigger."
- **Ship on your own.** With the add-ons `hub` and `git` on: why a build failed, what a pull request really does, release notes as a draft, commit messages you read first. Try this: "Why is the build red?" or "Review this PR."
- **Spreadsheets by voice.** Totals by month, who owes the most, overdue invoices, clean names, charts, a summary or five slides. Select a table with its headings. Try this: "Total these by month."
- **Paperwork in File Explorer.** Put selected invoice PDFs into a table, fill a PDF form from another PDF, rename or join PDFs. You check the plan before anything happens. Try this: "Put these invoices in this sheet."
- **Mail in Thunderbird and Outlook on this PC.** Find, answer, archive, save what is attached. Before it sends, you see who gets it and what it says. Its window has to be in front. Classic Outlook was not tried with a real one yet. Try this: "What needs an answer today?"
- **Slack, Discord and Teams.** Hear what you missed, and it stays unread. Before a message goes out you see who gets it and where. Set the app to English; not yet tried with real accounts. Try this: "What did I miss in design?" Then "Answer in the thread: the lighter one."
- **Notes of a call.** It writes a call down on your PC, only when you say so, and the bar shows it. Then ask what was decided and who promised what. Tell the others that you take notes. Try this: "Take notes on this call." [More](docs/APPS.md#calls-and-meetings)
- **Show a window in your call.** It asks first, with the name of the window. Try this: "Share this window." Then "Stop sharing."
- **It knows you after a week.** Your board, your browser, who is in which app and the page from yesterday stay known after a restart. You see and delete all of it under Memory. Try this: "Remember that my board is on Trello", and then "Open my board."
- **Chess against a bot, quicker.** On a page with named squares and a move list it thinks while the bot thinks. Move the mouse to take over. Try this: "Play against the computer."
- **What was I doing?** One list of what runs, waits, stopped or is done, each with the reason. After a crash nothing goes on by itself. Try this: "What was I doing?" Then "Go on with the first one." [More](docs/ROUTINES.md)
- **Several windows at once.** Forms, switches and classic Notepad windows, without your mouse or keyboard. Say "Undo that" to put things back. Try this: "Check Trails in Ridge Map and turn on Margins in Oak Reader." (use the names of your own windows)
- **Diagrams start at once.** Each piece is drawn as soon as your AI has written it. Try this: "Draw me a diagram of how a game loop works."
- **Streaming.** OBS scenes, clips and chat read aloud by voice. Streamer mode hides TerpPilot from what your viewers see. Try this: "Clip the last 30 seconds." or "Turn on streamer mode."
- **Charts and prices.** Change a TradingView chart by voice, open coin pages by name, and be told once when a price on the screen crosses a level. Try this: "Ping me when SOLUSDT breaks 150." (on a SOLUSDT chart)
- **Compare shops.** Open each shop in a window of its own. Try this: "Compare board prices in the Adafruit, Vilros and PiShop windows."
- **Fewer questions.** It no longer asks when your words, the page or its last answer already say it. Sending, buying, deleting and giving access still ask. Try this: "Upvote the post about games" or "Show file endings."
- **Show a picture.** A photo you ask to see is opened, not only marked in its folder. Try this: "Show me the newest screenshot."
- **Buttons in pictures.** In windows that draw their own controls it tells repeated buttons apart and reads small print up close. Try this: "Click the Open button next to Reports."
- **Android preview.** The app for testers takes one request at a time, and you tap a button before anything goes to another app. It cannot work in other apps yet. Try this: "Set a ten minute timer for pasta."

### Fixed

- **The first start no longer fails when two start at once.** On a new installation TerpPilot could end with "unmatched ']'" if the setup check or a second copy started in the same second. Setup now prepares that part once, and a broken one is made anew by itself.
- **Lines in another order.** A list in Writer or Word that you have sorted, turned around or moved about changes all at once or not at all. The same holds for cells in a Google sheet. In a text box, if writing breaks off, TerpPilot tells you. Ctrl+Z may bring your text back, sometimes only after several presses. Please check it. Try this in Writer: "Sort this list alphabetically."
- It hears you better while its own voice talks, also a quick "stop". A yes said over the loudspeaker is asked for once more, so its own voice can never answer for you.
- **Long texts in a browser** are typed faster, and no letter is lost or turned into a shortcut when you go on working meanwhile. Try this: "Write a long bug report about the jump in this box", and go on in your editor.
- The bar goes on taking clicks after several quick ones.
- Writing into a file in VS Code no longer stops with a false alarm that something lies over it.
- **Changes in the open file of VS Code** reach the file, also when a name or a text changes in every place or lines go out. One "undo that" takes it back. Try this: "Rename total to amount in this file."
- The small helper for Blender goes in by itself, also with the bar lying over the Blender window.
- Files that you name go into a zip alone, not all of their folder. Try this: "Zip the contract and the invoice in Downloads."
- A file that tells coding agents what to do, such as `AGENTS.md`, is only changed in VS Code after you have seen the new text.
- In a program, picking something in a tree or a table no longer asks because of its name, such as a part called Stake.
- In a calendar on a web page it turns to the next week before it says that something is not there. Try this: "When is the dentist next week?"
- "Make all the text bigger" is one step bigger in Writer and Word, and nobody asks which size.
- After your no to a step, nothing that depended on it is done either, and most mails, payments, merges and deletions are left on top of a step that failed. Try this: "Commit my changes and push them", and then say no.
- A timer, alarm, reminder, routine or agent that you did not mention stays, also when your AI wants to end it on the side of another request. Try this with a timer running: "Delete the file notes on my desktop and unmute the PC." With the program in English; other languages follow.
- "Run the tests and push" waits for the tests and pushes nothing when they fail. If you then say "push it anyway", the question names what failed. Try this in your project: "Run the tests and push."
- Writing in one browser window goes on undisturbed while TerpPilot presses something in another.
- **Behind the start phrase** you can stop to think, as in a call, and "Hey Terp" is heard more often from across the room or over a game. Try this: "Hey Terp, look up the price ... of a new microphone."
- Programs that hide beside the clock come back when you ask for them, and a folder opens in your editor. Try this in File Explorer: "Open this folder in VS Code."
- On documentation pages "Copy the first code example" often works at once, saving an Office document mostly keeps its format, and a draft you stopped can often be made short. Try this in Notepad: "Never mind. Just write two sentences."
- **A new point in a list** of a Writer or Word document gets a line of its own with the list's own mark or number, and is no longer added to the last point. Try this: "Add a point to the end of the list: call the van."
- **"The first one" on any page.** It takes the page's own list, leaves out adverts, and asks your AI when two lists could be meant. Try this: "Open the newest one."
- **Forms.** It waits for suggestions that load late, closes a cookie banner that is in the way, does several fields, ticks and drop-downs in one go, and says which step it could not finish. Try this: "Set the city to Boston and check Free delivery."
- In Thunderbird and Outlook on this PC, "Put lunch with Maya on Friday" is only called done when it stands in your calendar, and a mail only counts as sent when it went out.
- **Refunds and payouts ask first**, on pages and in programs. The question does not say how much: look at the page. Buttons that withdraw, transfer or swap money ask in more languages too.
- An answer to your next order is no longer taken for the name of an app that it could not find. Try this after a missing app: "What time is it in Tokyo?"
- A thing in your Blender, Godot or Studio scene is no longer taken for the window of the same name. Try this in Blender: "Put the crate in the middle."
- It asks before it presses "Use my location", once for each site.
- On code sites it asks before it closes, reopens or changes an issue or a pull request, unless that is exactly what you said.
- **Your part stays yours.** It never goes past a browser's safety warning, presses the last button of a new password or switches off protection in Windows Security. It says "Your turn" and waits.
- Your request goes to the window in front, not to an empty browser behind it, and a file you open is followed to its own window, also when its program starts slowly.
- When something is wrong, the bar has the button for it, such as Sign in.
- **Files the way you say them.** "Delete demo recording" finds `demo-recording.mp4`, and "all the pictures" finds all of them. Deleting still asks, with the names.
- "Which files did I change today?" lists the files you wrote to, and no longer those you only opened, unpacked or downloaded.
- **Quicker on the way.** The homepage of a site is one press, an app or a tab is open as soon as it shows, and what goes on in an agent app is told without sending your chats anywhere. Try this: "Go to the homepage."
- When one button counts for all ticked items, such as Archive in your mail, it ticks them, presses it once and checks what became of them. Try this: "Archive the first three messages."
- When TerpPilot asks you for a folder or a file in the middle of a job, your answer goes into that job, and the job goes on.
- **Long lists** go on where they stopped, and "Undo that" takes back a whole list of likes.
- "No wait, ask OMP instead" is no longer sent to the first agent when it is misheard. It asks who should get it.
- "Look up the totals on this page and add them in the spreadsheet" is done. It used to ask which folder to search.
- A message to OMP no longer ends in "I couldn't verify the result in OMP" while OMP is at work on it. If OMP was connected before, run `disconnect omp` and `connect omp` once.
- "The second paragraph" is the second one of the text: the title, headings and empty lines do not count. You hear how the changed one begins. Try this in a note: "Make the second paragraph shorter."
- "Set City to Oslo" on a form no longer changes the town for your weather.
- "Unmute", said alone in a call, switches on your microphone there and no longer the sound of your PC.
- Menus in VLC and IDLE, file pickers in Paint and VLC, line breaks in Notepad++, cards dropped on a board, marks on links and pages of Windows' settings work more reliably.
- Sliders and lists in Windows' Settings move, and it checks that they did. Try this: "Set the mouse pointer speed to 7."
- When your AI cannot search the web, a question about the world is looked up in your browser and read out from there.
- When the US stock market opens and closes is worked out on your PC, with holidays and half days. Try this: "Is the stock market open?"
- It says what it did after a file went to the Recycle Bin or a window came up, where it said "I couldn't confirm the result".
- A quiet call no longer ends while you begin a sentence.
- "Stop" right after a request, before it has begun, now keeps it from being done with the live voice too. Try this: "Open Notepad." Then at once: "Stop."
- "Forget that", right after you told it something to remember, forgets it. Try this: "Remember that my page goes live on March 3." Then: "Forget that."
- When "Undo that" is heard as "And do that" right after a change, TerpPilot now mostly asks "Undo that?" instead of doing something else. Try this: "Volume to 40." Then "Undo that."
- With several windows of a browser open, "Bring Chrome back" brings the one you used last, and "Go to that one" after a comparison goes to the one it just named.
- "What's on my screen?" with every window minimized no longer ends with "That window was closed".
- **Shorter answers**, with the number first. Try this: "What's 17 times 23?"
- **Less work.** The bar uses less of your processor while it waits, a ChatGPT plan has less to read for each question, and cutting the start off a long recording can take seconds instead of a minute.
- An agent you let in can ask for a [close-up](docs/AGENTS.md) of small print without moving your mouse.

### Known gaps

- A name or folder you give as an answer to its question can still end up in a web search.
- In a browser, a button that opens a list or a menu still takes your keyboard for a moment when you write in another window of the same browser. You get it back at once, but a letter typed at that very moment can be lost.
- Talking while its voice talks was measured with recordings and made-up rooms, not yet with people in real rooms or with Bluetooth headphones. If it does not hear you, wait for the end of its sentence, or hang up with Ctrl+Alt+L.
- With the program in another language than English, your AI can still end a timer or something it watches for without asking, though you did not mention it.
- An entry on a calendar page can be called done although it was not saved. Please check.
- Marking text far below what is in sight does not work yet. TerpPilot tells you when it could not.
- In Firefox, a long text with many emoji can lose one of them. Read it over before you send it.
- A close-up enlarges the picture the window gives. Text that was already blurred can still be hard to read.
- Comments and issues on GitHub, messages to coding agents, going live in OBS, publishing from Roblox Studio and commands in a terminal are not held back yet when an earlier step failed. They ask as before.
- To go back to 0.5.3, delete the part `[privacy]` in `setup.toml` and the file `data/agents.json` first.

### Thanks

- [giBiLatoR](https://github.com/giBiLatoR) for the sample listening bar and the Android fixes for timers, directions, drafts, volume, dates and spoken questions.
- [joeynyc](https://github.com/joeynyc) for the quick cut at the start of a recording.
- [fylim](https://github.com/fylim) for the speech adapter for the Radeon 780M, linked in the guide to local models.

## 0.5.3.1

A small release for your safety. If you work in a shop's pages, please take it. Nothing else has changed.

### Fixed

- **Refunds and payouts ask first**, on pages and in programs. The question does not say how much: look at the page. In 0.5.3 a refund could go out without a question. Try this on the page of an order: "Refund this order." Then say "No", and nothing goes out.
- Other buttons that move money, end something or sign for you ask as well, such as "Withdraw", "Transfer funds", "Void invoice", "Close account" or "Accept offer", in every language TerpPilot speaks. Pages about it, such as "Payout history", still open without a question.
- Money needs your click or key, not only your voice, under every name TerpPilot knows for such a button, in every language it speaks. "Send transfer" went out on a spoken yes in 0.5.3.
- When a form names more than one sum, such as an amount and a fee, none is called the total any more. The card shows each with its own name: look at it before you press.
- After your "no" to a step, or after one that failed, mails, payments, publishing, pushes, merges and deletions that depended on it are left, and you hear what was left and why. Try this in a project with changes, with the add-on `git` on: "Commit this and push it." Then say "No" to the commit.
- A timer, alarm, reminder, routine or agent that you did not mention stays, also when your AI wants to end it on the side of another request. Try this with a timer running: "Delete the file notes on my desktop and unmute the PC." With the program in English.
- "Stop" right after a request, before it has begun, now keeps it from being done with the live voice too. Try this: "Open Notepad." Then at once: "Stop."

### Known gaps

- A button that moves money can still have a name TerpPilot does not know. Look at the page yourself when it is about money.
- With the program in another language than English, your AI can still end a timer or an agent without asking, though you did not mention it.
- Comments and issues on GitHub, messages to coding agents, going live in OBS and commands in a terminal are not held back yet when an earlier step failed.
- "Five is too short, do ten" and "I already called her" leave the old timer or reminder running. Say "Cancel the timer" first.
- A calendar entry made from a mail can be called done although it was not saved. Please check.
- A name or folder you give as an answer can still end up in a web search. A later version mends that.

## 0.5.3

### New

- **Play that.** What you ask it to play now plays at once, without waiting for your AI, which could refuse. "It" is the one TerpPilot has just named, or else the first real result: no advert, no Short. A name or a place in the list works too, on YouTube, YouTube Music, SoundCloud, Twitch, Dailymotion and pages with videos. If a site does not let it play, it says so. "Loop this" and "put on something else" work as well. A Play button that signs you in, downloads something, costs money or stands in an advert is not pressed without your yes. Open a page of YouTube results. Try this: "Yeah, play that."
- **Look at several windows at once.** Try this: "Compare the prices in these three shops." Name the shops you want it to look at. The bar shows their names and a pointer appears briefly in each window. Say "Stop" to stop them all.
- **Search several windows at once.** Try this: "Search North Books and City Library for Atlas and tell me what each found." If a page asks you to sign in, the search stops there and the others carry on.
- **Practise first.** Try this: "Let me practise." A window opens with a chat in it, and you talk as you always will: "write hello there", "no, make that hello Sam", "send it", "yes", "stop". You see each thing happen, on the real bar and the real card. While it is open, nothing you say or type reaches another app. If the microphone is silent, it says so and one press lets you type instead. At the end it shows three things to try for real. It needs no AI model.
- **Explanations worth a screenshot.** The picture now takes the form of the subject: a heart with its chambers, a room to scale, a map, a pitch, a chess board, a circuit, curves and timelines instead of boxes in a row. Words are larger and never lie over each other, also with a small local model. Try this: "How does a heat pump work? Draw it." "Draw a plan of my living room, 5 by 4 metres." "Explain the offside rule." [What you can ask for](docs/DRAW.md#explain-it-to-me).
- **Choose where you hear TerpPilot on Windows.** Other apps keep their own speakers. If you unplug your headphones, TerpPilot's voice and rings stay quiet until you reconnect them or choose another output. Try this: "In Settings under Sound, choose your headphones in Audio output and press Test sound."
- **Stop to think in the middle of a sentence.** It thinks along, but presses, types and sends nothing before you have been quiet for a good second, longer when your words promise more. Go on, and all of it is one request. Short commands, stop, yes and no are as quick as before. Take a breath of a second in the middle of it. Try this: "Send the invoice to Karen."
- **It hears you better without a graphics card.** Parakeet, another speech model for this PC, gets about half as many words wrong as the usual one, also from across the room or with an accent, and is ready sooner. Off until you choose it under **Settings**, **Ears**: it downloads 670 MB. Then go to the other side of the room. Try this: "Add milk and eggs to my shopping list." [The numbers](docs/LOCAL.md#fewer-mistakes-on-any-pc).

### Fixed

- In an open folder, "Delete the copies, keep the originals" goes to your AI when the names are not plain, and the card shows the files before anything goes to the Recycle Bin. It ended with "I couldn't match each name to one file".
- "Play that shit" plays it even when TerpPilot hears "play that should" or "play that ship", and also when your AI says that it can't play songs. TerpPilot then looks for the title itself. Try this: "Yeah, play that shit."
- An order you give just as TerpPilot begins to talk is no longer lost. Its echo canceller made you sound far away, so it took you for somebody else in the room. Try this: ask "What version of Windows am I running?" and say "Open Chrome" over the answer.
- "Find me a good Miles Davis song and play it" also works when YouTube fills the first screen with the artist and the songs begin below it. It used to say that YouTube shows nothing.
- "Put on whoever has the most viewers" is compared on the page again. It could open a channel that Twitch recommends at the edge. Try this on a Twitch category: "Put on whoever has the most viewers."
- "See, this is what I mean" no longer ends the conversation when TerpPilot hears "See you" at its start. "See you" by itself still does, a second later.
- Ask for a song and you get it on YouTube, not only a tip in words. TerpPilot says what it found and asks whether to play it. Try this: "Find me a good song by Miles Davis on YouTube", and then "Yeah."
- Go to another program while TerpPilot types into a box in Chrome: the whole text still arrives in its own box, and what you type stays in yours. It used to break off without a word. If you open another tab, the address field or another window of the same browser, it stops there, and you hear how much of the text is in the box; it used to type on into the new tab. Try this: "Write a long thank-you note here", then click into Notepad.
- A long text typed into Notepad arrives whole and once. Line breaks used to land a few letters late, and a text of more than 4,000 letters got a piece of itself twice. Try this in an empty Notepad: "Write me a long story about a lighthouse."
- “Search this site for green tea” uses the site's own search box instead of sending a new query elsewhere.
- “What version of Windows am I running?” now tells you the version and build from this PC, not a list of open windows.
- Try this in File Explorer: “Move these files into Finished.” An undoable local move needs no second yes. Replacing a file still does.
- In File Explorer, select files and say “Delete these files.” TerpPilot asks once, checks the Recycle Bin and can put the files back with “Undo.”
- When a page marks its main list, asking which item has the most reviews no longer counts the suggestions beside it.
- "Stop talking" turns quiet mode on again and "stop listening" ends the conversation. Both were taken for a stop and answered with "No matching TerpPilot work is running". A job that runs goes on. Try this: "Stop talking", and then "You can talk again."
- "Play the one that's by Miles Davis" and "play Miles Davis Spotify" no longer search for all of these words. "Which tab is the invoice on?" finds the tab, and "you can talk to Sam now" no longer ends quiet mode. Try this in quiet mode: "You can talk to me again."
- If your AI has no web search, a public market quote or currency conversion can open in your browser instead. Try this: "What's the price of gold today?"
- When you ask for one field or tick, TerpPilot looks at it again even if your AI forgot to check. Try this: "Set Quantity to 3."
- A map drawn beside a form no longer stops TerpPilot choosing a travel mode. Try this in Directions: "Choose walking."
- Editing an open document leaves it unsaved unless you ask to save. After a save, “Undo that” can still restore the text in the editor without changing the file on disk. Try this: “Fix the spelling in this note.”
- In File Explorer, “Make a folder in here called Old Clips” creates and selects it without asking to send the name. “Undo that” removes the new folder only if it is still empty.
- After reading or scrolling a page, "show more" keeps scrolling on that page. Try this: "Scroll down", then "More."
- A site's search dialog no longer needs a yes just to look up your words. A message or a form with other details still does. Try this: "Search this site for spare parts."
- Timers, alarms, reminders, sums, the weather, the clock, quiet mode and your agents understand many more ways of asking, slang and swearing included, at once and without your AI. Try this: "Gimme a ten minute timer for the pasta", "Don't let me forget to call Sam in half an hour", "What the hell is 15 percent of 80?" or "Get the timer going again."
- Many more ways to ask for the next tab, the volume, a jump in a video, the brightness and Windows settings are done at once, without waiting for your AI. Try this: "Turn that shit up", "kill this tab", or "jump to two minutes and thirty seconds".
- “Go back to” a site returns to its open tab. “Lower it” changes the volume straight away only while something is playing.
- Searches and web addresses work again in Chrome with the new address bar. A box on the page that looks just like the address bar does not count. Try this on Wikipedia: "Search for red pandas."
- A stop with a swear word in it is a stop: "stop that shit", "cut that out", "stop fucking everything", "knock that off", "hands off my mouse". Before, these went to your AI as a new request while the job went on. Try this while it works: "Quit that shit."
- "Play the second video later", "play that when I say so" and "play this on my phone" no longer look for something to play right away. "Watch my sessions" or "watch the download" looks for no video, and "play the second one, not the first" plays the second one. Try this on a page of videos.
- A task for another agent that ends in "later" or "when I say so" is no longer sent at once. It says that it can only pass it on now. Try this: "Hey Hermes, draft a test plan later."
- "Which tab is showing the invoice?" and "which tab is noisy?" find that tab. "Scroll to the top later" no longer looks for the word "later" on the page. Try this with a few tabs open.
- Try this: "Copy the contract address." On a token page, TerpPilot copies the full address with its original capitals or leaves your clipboard alone if it cannot tell which one. "Scroll to trades" looks for the transactions, not the traders. Connecting a wallet or signing a transaction needs your hand on the approval card, even when the button is a link. "Connect" on a printer is not a wallet request.
- Try this: "Connect my wallet." When the same button appears twice, the approval card is for the top one. Nothing is pressed until you approve it by hand.
- Ask "Is this a rug?" for a cautious read of the figures on the page, "Compare these two coins" for the first two in a ranking, or "How far down from the all-time high?"
- Try this: "Are there more buys or sells in the last hour?" TerpPilot checks the hour on the trade counts, not the chart.
- Try this: "Scroll to the bottom." If a feed loads more results as you get there, TerpPilot tells you there's more below instead of announcing the end.
- Try this: "Sort my pictures by month." Only photos are sorted, not everything in Pictures. A request to move a file to Downloads no longer waits for a download. Clicking a button called Delete no longer presses the Delete key when the button is missing.
- Close a window while TerpPilot is thinking about your request and it leaves the window behind it alone. It used to try the same request there instead.
- Ask it to change grey to orange in this document and it writes only orange. It used to put the words “in this document” into your text as well.
- Say "Cancel that" right after setting a timer to cancel just that one. A plain "Stop" still leaves timers alone.
- If Windows blocks the microphone, you can still type. Settings stays beside Send instead of taking its place. Try this: press Ctrl+Alt+K, then the up arrow to bring back your last request.
- More ways to ask for a file or a search work without waiting for the AI. Try this: "What’s the newest file in Downloads?" or "Find memory leak in GitHub issues."
- A quiet end to your start phrase followed by a louder request is less likely to lose the phrase. It also waits if you pause before a place name or in the middle of a word. Try this: "Hey Terp, what time is it in ... Seattle?"
- "What are people saying about it?" reads the comments under a video, also when you have not scrolled down to them yet. It used to know only the word "Comments". Your place on the page stays. Try this on any YouTube video.
- When your AI is busy the moment TerpPilot starts, it starts all the same. Short commands work at once, a line says that your AI is busy, and the rest works by itself as soon as it answers. It used to say "Could not start".
- When your AI says that it cannot do something on a web page, you hear that once. It used to ask again, wait, and say the same a second time.
- "Show me the lyrics" searches for them right away while a song plays, with its title and who sings it, and without a question. From any other page, such as a mail or your bank, it asks first, as before. Try this on a music video.
- "Open a new tab and go to Reddit" opens it in the browser you are in, also when Windows uses another one for links.
- On Google Maps a place is called by its name. "Which one has the best rating?" used to answer "Pizza restaurant".
- "What does this say in English?" on a page in another language tells you what the page says, and not only the word that your mouse happens to lie on.
- When something is not on a web page, you hear that after about 5 seconds. On a page without an end it used to look for 15.
- "Turn on subtitles" and "turn off the subtitles" press the player's own button at once. It used to go through the settings of the player, for 8 seconds and more. Try this on a YouTube video.
- "Give me the short version" on a page starts to read it right away. If TerpPilot has just told you something long, it still means that.
- "Go to his channel" is done when the channel is there. It used to wait and think once more, because the address was not the one it had guessed.
- Skipping ahead in a video that plays never leaves it paused.
- "Open the first one" on a page of results no longer asks whether you mean the file you have just downloaded.
- "Nearly there" is no longer among the words you hear while you wait. Often it was not true.
- "Scroll down to the threats" goes to that section, not to its line in the table of contents at the top. Try this on a long Wikipedia page.
- "Download this for me" takes the installer for your PC. It used to ask whether you want the one for Windows or the source code, or which processor you have. Try this on the page of a free program.
- "Make a shopping list from this in Notepad" starts at once. It used to ask which note it should read.
- "Open the first one" means the first result on the page in front of you, also right after a download. It used to go for the file.
- The warning that your microphone sends only silence no longer comes up when the microphone works. A microphone with noise removal sends real silence between your words, and that was taken for a fault. Try this: say "Hey Terp" after a quiet minute, and look at the bar.
- With ChatGPT and hooks of your own in Codex, the answer no longer takes up to eight seconds when you correct yourself or go on speaking. Try this: "Open my mail, no, open the calendar, no, the notes."
- When you ask for one like, upvote, follow, star, repost or subscription yourself, it is done without a second question, as long as it is clear which one you mean. Try this: "Like that picture" or "Upvote the first post." If a price stands on the button or your card is mentioned beside it, or its link leads to a till, it still asks.
- With ChatGPT and hooks of your own in Codex, your first request right after the start no longer waits until two more conversations are ready. Try this right after a restart: "Open my mail."
- When you ask for one like, upvote, follow, star, repost or subscription yourself, it is done without a second question, as long as it is clear which one you mean. Try this: "Like that picture" or "Upvote the first post."
- After you type a request into the bar, your keyboard is back in the window you were in the moment you press Enter. It could end up in a window that nobody sees, and what you typed next was lost until you clicked somewhere. Try this in Notepad: press Ctrl+Alt+K, type "What time is it?", press Enter and go on writing. While you type, a window that is only needed on the way stays behind yours.
- If your AI gives up on something as simple as opening a link that is right there, TerpPilot opens it itself. Anything that sends, buys, deletes, publishes, signs in or needs your yes is left alone, as before. Try this on a news page: "Open the story about the storm."
- A file whose ending Windows hides is renamed once, not several times. Try this with a text file selected: "Rename this to Summer.txt."
- "Stop" ends a request at once, also in the middle of reading a very long page, a big PDF or a program that does not answer, and while it types a long text. Before, it could take a second or more, and more letters could follow. If something was half done, such as some of the files renamed, that is told in one line after it. Try this on a long page: "Read all of this and sum it up", and then "stop".
- A "Stop" that it did not hear clearly no longer goes unnoticed while it types or clicks. It stands still at once, in the middle of a long text too, and asks "Stop it?". Say "no" or "go on" and it goes on where it was. If you say nothing, it stops.
- When you take a request away from an agent in the same breath and the new name was not understood, nothing is sent and it asks who should get it. Try this: "Hey Hermes, check the build. No wait, ask OMP instead." A correction of the task itself still goes along, such as "No wait, the settings page."
- Behind "Hey Terp" and the names of your agents you can stop to think as you can in a call, when your words say that more is coming. Try this: "Hey Terp, send the invoice to", think for two seconds, "Karen." A sentence that sounds finished, such as "Write the word lantern", still goes off at once.
- With a File Explorer window open, a job in 0.5.2 could wait for up to five minutes without a reason. It took a bar that File Explorer always has, but does not show, for a window that is still loading. Try this: "Move the newest download to my Documents folder."
- A text of more than 400 letters in Notepad and similar programs can be changed again, and Reply is pressed for a mail that was unread a moment ago. Both ended with "the target changed since it was read". Try this: "Answer the newest unread mail as a draft."
- In a table made from several pages, a quick model is asked to look up each amount that did not stand on the page it is written down for. And a job that is to write something no longer ends with a half answer from the first page. Try this: "Compare the price of this lamp in these three shops and put it into my list."
- When you ask for a draft, pressing "Save draft" needs no yes any more. Everything that sends, publishes or replaces a text that was there still asks, and if a page sends it all the same, you are told. Try this: "Answer the newest mail as a draft."
- "Don't save it!" while it works now holds the step at hand at once. Before, that step could still go out before the correction arrived. Nothing is saved from that moment, and it goes on with the rest. The same goes for "don't send it" and "don't delete that", also in German, Spanish, French, Italian and Portuguese. If it was done already, it says so, and offers to take it back where it can. "Now save it" allows it again. Try this while it works: "Don't save it!"
- It no longer gives up after the first page of results when something you named is not on it and the page can be turned or searched. Try this in a shop: "Find the prices of these three lamps and put them into my list."
- A job in File Explorer no longer stands still for minutes after a step. Try this with a folder open: "Rename the first file to Old plan, then tell me what is in this folder."
- A file that is renamed in File Explorer no longer gets its ending twice, as in "letter.txt.txt". Try this with a text file selected: "Rename this to letter.txt."
- When a window or a file that a job needs is closed, it says so at once, and no job waits for more than a minute and a half while nothing changes, unless you asked it to wait. Try this: ask it to copy something from one window into another, and close the first one.
- When you say in which order a list is to stand, its rows go in in that order, also when the model mixed them up. Try this: "Put the prices of these lamps into Notepad, cheapest first."
- Typing several lines into Notepad no longer asks whether a new line can send them. Try this: "Type a shopping list into Notepad."
- A heading on a web page and the text below it are no longer read as one line, so a name no longer gets a word from the heading. Try this on a page with a list: "Put the first name on this page into my notes."
- Some models, such as DeepSeek when it thinks first, sent their steps in a form that TerpPilot did not read, and the job ended with "gave no answer". Try this with such a model: "Find the price of the lamp and put it into my list."
- After a job over several windows, a small or quick model now gets the list of what was really done before it may say that it is finished. So it no longer counts a draft that it never wrote. Large models are no longer asked to compare first, and finish sooner.
- A new name for a file or a folder in File Explorer is no longer asked about as if it were sent to somebody. It still asks when the file would become a program, or when the new name was read somewhere and you did not say it. Try this with a file selected: "Rename this to Summer plan."
- On a web page with only a line or two on it, such as "Thank you" or a sign-in, the first step no longer waits three seconds. An empty page and one that is still loading are waited for as before. Try this on a short page: "What does this page say?"
- Try this on a page of results: "Which is cheapest?" A monitor marked "4K USD 299" costs 299 dollars. In "45K USD 99 reviews", the reviews still don't count as the price.
- Jobs over several windows come out right more often with a model on your own PC. It keeps what it read in one window when it goes on in the next, no longer walks the same windows in a circle, and leaves requests that stopped earlier alone. Try this with two shops and Notepad open: "Compare the prices of these two lamps and write the cheaper one into Notepad."
- "Write it into Notepad" no longer ends with "Which note should I use?" when two Notepad windows are open. That question is still asked before it reads notes and cannot tell which ones you mean.
- Pressing Enter in a page's own search field no longer asks for your yes, whatever that field is called. In a chat, a comment, an order, or a box that does not say what it is for, it still does. Try this on a shop's page: "Look up part KX 45."
- If a page has a Find or Go button beside a box, it presses that instead of Enter, so looking something up there needs no yes. Try this: "Look up account KX 45."
- A television or people talking in the room no longer end the call so easily: a "bye" made out of a scrap of somebody else's sentence is dropped. If a very soft "bye" of yours is not taken, say "hang up".
- Behind the start phrase, a request whose last words are spoken softly is no longer cut off in the middle, and its end is no longer heard a second time as a request of its own. It waits up to a second longer when your voice drops. A stop, a yes and a no are as fast as before.
- Try this: "Open the notes. Goodbye." What you ask for right before your goodbye is now still done, and then the call ends. Before, the goodbye took it back. Work that has been running for longer still ends with the call.
- Try this in a program that ignores background input: "Write this here." Long text is no longer refused at 300 characters. Foreground input checks its delivery, stops when you take over, and reports how much text was read back rather than assuming every letter arrived.
- A backup that runs at the same moment as another backup to the same folder no longer says a file could not be copied or mixes up which file goes where, and keeps the version before.
- Several times of day or numbers said in one sentence no longer make it stand still for seconds or longer in Arabic, Thai and Vietnamese. While it did, it could not even hear "stop". The first command in Arabic or Vietnamese can also come some seconds sooner.
- With several programs connected (MCP servers), one that hangs no longer holds up every search in the others for 45 seconds. It goes on after three and says which one is missing.
- A window with hundreds of lines and several buttons of the same name, such as a long log or chat, is read without the pause of up to a second before each step.
- This PC's own voice takes far less of the processor while it reads out a long answer that is still being written.
- With the voice on your PC, it hears the whole sentence once more when you go on after a pause, so fewer words get lost. It gets used to how long you pause, for the day and in memory only. Try this: "Forget today" empties that as well.
- When a list moved, or a line turned into another one, right before a press, the press could go to the wrong line. Now it looks once more at the button and the words beside it, and leaves it alone if they are not the ones you meant. Try this: "open the second invoice" in a list that keeps getting new lines.
- Before it deletes, sends or buys something, the whole window is read again: the same line, the same selection and the same words have to be there. If the page moves while the button is going down, it lets go somewhere else, and nothing is pressed.
- "Update yourself" asks a slow model on your own PC a short question before it switches, no longer one of 13,000 tokens. Before, that took minutes, and some updates were refused although nothing was wrong with them. A model that was still being loaded when it was asked gets a second try. It works from the first update that starts in this version.
- An explanation that is drawn while it is told goes on after you cut in with a question. Before, it could stand still for good. It waits for your question and the answer first, then goes on with the next line.
- **"Open the invoice" with two invoices asks which one.** In File Explorer and other programs it said that something broke on its side instead.

### Known gaps

- Practice is in English only.
- To search several shops at once, open each in its own window, not in separate tabs of the same window.
- A job over several windows asks your model once more before it says that it is done, so it can end a few seconds later.

### Thanks

- [joeynyc](https://github.com/joeynyc) for thirteen contributions: spoken numbers, connected programs, long windows, long spoken answers, updates with a slow model, drawn explanations, iPhone photos, long PDF forms, agents in Tern, dead addresses, a crashed T3 Code, and dictation and long talk on slow PCs.
- [giBiLatoR](https://github.com/giBiLatoR) for the choice of speakers, the 4K price, and fifteen contributions to the Android core and its first launcher screen.
- [robby-seventeen](https://github.com/robby-seventeen) for safer remote commands on Linux.

## 0.5.2

You can now talk to Hermes, T3 Code and OMP without touching anything: switch on **Start with a phrase** once, then say "Hey Hermes" and what you want. A request with a pause after the name now usually arrives whole, and soft last words are lost less often. It listens for "stop" and for corrections while it works, and if it is unsure who should get something, it asks first.

### New

- **Talk straight to your agents.** Name Hermes, OMP or T3 Code and say the whole request, with no key and no click. Try this: "Hey Hermes, draft a test plan."
- **Change who gets it.** Correct yourself before it has gone out, by voice or by typing, and Alex no longer gets it. Try this: "Send this to Alex. Actually, make that Sam."
- **Stop now, go on later.** It remembers long jobs and the steps it had checked for up to twelve hours, also after a restart. Try this: "What is unfinished?"
- **Ask while it works.** The answer leaves the running job and any open question alone. Ask how far it is, the time or a small sum. Try this: "What time is it?"
- **It waits for a slow button.** It waits up to two hours and then presses, where ten minutes was the most before. Try this: "Press the Generate button when it becomes active, even in 20 minutes."
- **It draws while it talks.** The first shape appears before its sentence is finished, and marks stay on the controls they belong to. Try this: "Explain how a candlestick chart works, draw it."
- **Your Obsidian notes.** An add-on, off until you switch it on, answers from the vault you choose, adds to today's note and makes new ones. Try this: "What do my notes say about sourdough?" [How it works](docs/ADDONS.md#your-obsidian-notes).

### Fixed

**Hands-free and agents**

- Setup asks once whether it may listen for "Hey Terp", "Hey Hermes", "Hey OMP" and "Hey T3 Code" between calls, and start when you sign in to Windows. It says first that the microphone then stays open on this PC and what leaves it, and Enter is no.
- To switch it on later, search Settings for "wake", "hey Hermes" or "hands-free". After your first call that worked, the bar tells you about it once, with a button to the switch.
- You can take a breath after "Hey", after the name or in the middle of the request, and far more voices wake it. Say only the name, and it asks what the app should do.
- In the middle of a call, the name of an agent is also found by its sound when the speech model writes down something else for it. If it only may have been one, you are asked "For OMP?" once you have finished, before anything happens. That is for the voice on your PC, in English.
- If you begin while TerpPilot itself is talking, the first words can be lost. After a request to an agent it then asks "Say that again?" and sends nothing.
- With the voice on your PC, a second voice in the room could make TerpPilot deaf for the rest of a call. That is over.
- A request with several parts stays together. Try this: "Hey Hermes, run the tests and tell me what failed." "Hey, use T3 Code and review the tests."
- When TerpPilot can't make out what you say right after a request to an agent, it says "Say that again?" and holds the request for a few seconds if it has not gone out. Before, those words were dropped without a sound. An unclear "Cancel that" or "No, wait" still stops a request that has not gone out. That is for the voice on your PC.
- Without a graphics card, a few calls in a row by name could make it deaf to the next one for up to half a minute. That is over.
- Right after a request to an agent you can still speak to your PC. Try this: "Hey Hermes, draft a test plan." Take a breath, then: "Pause the music." or "Set a timer for ten minutes." If your request was about music or time itself, the words go to the agent.
- A short request in one breath is heard to its end on a PC without a graphics card too. Try this: "Hey OMP, check the build." or "Hey Hermes, stop."
- Pause in the middle, and the rest still goes to the same agent. Try this: "Hey Hermes, write a summary", take a breath, "of the meeting notes from Tuesday." If you go on within a second and a half it arrives as one message, later as an addition in the same chat, also on a PC without a graphics card. After three seconds it asks "For Hermes?" when it cannot tell.
- With the voice on your PC, soft last words and a last word after a short breath are heard more often, while stop, yes and no are as quick as before. Try this: "Send the invoice to Karen", and let the end drop.
- Let go of the call key right on your last word, and that word is no longer lost. With the voice on your PC, what you say while the speech model loads waits for it.
- Take back what you asked of Hermes, OMP or T3 Code, or give it to another of them, until it has left. If one has it already, you are told. Try this: "Hey OMP, draft a test plan. No, I meant Hermes."
- If it is unclear which agent or chat you mean, answer the spoken question with its name or number. Desktop access can stay off.
- A correction finds the request it belongs to, also after you asked for something else, in English, German, Spanish, French, Portuguese and Italian, and from your phone. If it is not clear which one you mean, nothing goes out and you are asked once.
- Anything but a clear yes closes a question about sending, posting or paying. A question of your own, such as "What time is it?", leaves it open.
- If you are still talking, or your sentence did not sound over, a message that needs no yes waits up to half a second for the rest. Try this: "Tell Hermes to run the tests", then "no, wait".
- "Stop" first ends what goes on in front of you: the job, the question or the speech. Say it again right away, or say "Stop everything", and background helpers and the waiting for your agents end too.
- An agent's answer is read back only for your current request, without its headings, and not twice when it answers two questions at once. Locking Windows or turning listening off cancels what still waits here.
- Finished answers survive a restart of TerpPilot, and if your last chat is gone, a follow-up is not sent to another one. Try this: "Tell Codex to also add tests", then "What did Codex say?"
- Install Hermes, OMP or T3 Code while TerpPilot runs, and it finds the new app without a restart. If the app is missing, signed out or has no model or project, it says which and what to do, and sends nothing.
- A failed Hermes turn no longer blocks every later request as though it asked a question. If a chat really needs your reply, TerpPilot reads its question and tells you how to start a separate chat by voice.
- If Hermes is busy, you can ask it to take your next request when it is free. The end of a sentence you have just begun follows by itself, without a question. If a crash leaves a chat unusable and Hermes confirms it did not take the new request, TerpPilot starts a new chat for that request without repeating the old one.
- The Agents page shows which of the three are not on this PC, with a button to get them, and the words that call the others.
- When the connection to your model drops for a moment while it looks after agents, it recovers without an unrelated error.
- "Sent", "Checking" and the other delivery labels on the bar follow the language you chose.
- Music gets quieter while you speak and comes back afterwards. A microphone that is disconnected or sends only silence gets a spoken warning.
- Without a microphone, Ctrl+Alt+L says that there is none. If Windows keeps the microphone from TerpPilot, setup and the health check name the switches that are off, and setup offers to open that page.
- A voice of your PC that is set to talk fast no longer swallows the first word of its answer.

**Jobs that finish**

- Say "stop" in the middle of a long request, then "continue": it still knows all you asked for. It looks at the window first, and asks before it sends or adds anything a second time.
- Several stopped jobs stay in one list under **Routines**, with their goals, checked steps, reasons and ages. Try this: "Go on with the second one", or "Forget the second one."
- While you type or click in the window of a job, the job waits, looks again and leaves your text alone.
- If it cannot find the way, it looks through the app's notes, menus and help before it gives up. A web lookup needs your yes and leaves out words from your window, and what may have gone out already is not sent again in another way. Try this: "Arrange this window."
- While a page says that it is loading, uploading, downloading or queued, it waits by itself for up to five minutes, then asks whether to keep waiting. Try this: "Download the invoice."
- "Press the Generate button in 20 minutes" waits first and presses then, and "What are you waiting for?" tells you which button and until when. If you lock the PC or go to another page, it presses nothing.
- If a web form refuses to save, or nothing confirms it, you hear that instead of "Saved", and whether your text is still there. It asks before it presses again. Try this: "Save it."
- Before a long row-by-row job, a whole form or a long routine it says its plan, and "Let me do it" stops the work. Try this: "Go through all 40 rows in budget.xlsx and update the status column."
- "Show me what stream mode would do" checks the steps of a routine against the current window without running them. It says which ones it cannot check, such as those for add-ons and agents.

**Safety**

- When the buttons in a program change while your model is thinking, it looks again before it presses, so "Save" is not pressed where "Delete" stands by now. Try this: "Press Save."
- Shutting down, restarting, signing out, paying and security changes now need a click or a key. A spoken yes is not enough.
- Saving a password or a payment method, confirming your age and medical requests such as a prescription refill wait for your yes, in English, German and Spanish. Going on past a browser's safety warning and finishing a password change stay yours to do.
- A public like or follow asks first, unless you clearly asked for that one action and only one thing on the screen fits.
- If you name one note, correction or quick way, a model cannot turn that into all of them or into a different one. The card for "Forget all my notes" names every note that goes, and how many corrections and quick ways.
- A model cannot take a sticky note off unless you say what it is on. Unless you asked for it, it also cannot stop every watcher, remove a schedule or a routine step, drop waiting agent messages, forget your Obsidian vault or a skill, or undo an Obsidian note.
- What add-ons write down, such as your hours, scores, snippets, who lives where and project folders, is kept when a virus scanner holds the file at that moment.
- Getting or packing an add-on no longer refuses it with the wrong name when a virus scanner holds its fresh folder for a moment.

**Dictation, notes and lists**

- Replacing a word while you dictate works in every language it understands, and not only in English. Try this: "Ersetze Dienstag durch Donnerstag." "Cambia martes por jueves." "Remplace mardi par jeudi." "Troca terça por quinta." "Sostituisci martedì con giovedì."
- Try this while dictating: "Spell necessary for me." "Type rhythm letter by letter." "Write twelve dollars fifty in digits." "Type noon as numbers." The last two write $12.50 and 12:00.
- "Delete the last clause", "Take off the last list item", "Delete the last heading" and "Delete the last number" change the text.
- If it cannot do the edit you asked for, such as "Split the last paragraph", it says so and types nothing. Ordinary sentences like "Change is hard." are still written down.
- Dictation starts from more of the ways people ask for it, in English, German, Spanish, French, Portuguese and Italian, and the first words are typed as you said them. Try this: "Take this down: book the flight."
- "Add a period after thanks" and "Change the client to the team in this text" change the text instead of being typed into it.
- "Scratch that" after the last item of a dictated list no longer leaves an empty dash behind.
- "Clear my shopping list" asks first and then says how many things went, and "stop" right after your yes leaves the list alone. What you add meanwhile stays, also when you undo the clearing.

**Apps and drawing**

- When no short command fits, your model starts about 0.1 seconds sooner in an ordinary program, and up to 0.4 seconds sooner on a page that keeps changing. With another window over part of your browser, a click comes 0.2 seconds sooner.
- Marks on the screen follow their controls and disappear when a control changes or hides. A local model that sees no pictures can point too. Try this: "Explain this page and draw as you talk."
- Dragging and drawing lines works in the background again in ordinary Windows programs, apart from the known gaps below.
- "How much did that cost?" tells you what the last task used of your model, without a guessed price.
- With `fast = true` under `[brain]`, simple screen requests go to a second, quicker model that you set up yourself. Hard ones stay with your usual model, and a second one that fails never switches services without a word.
- "Set a timer for two minutes to call Sam" names the timer. Searching a site by its name works in German, Spanish, French, Portuguese and Italian too: "Busca en eBay zapatos rojos."

**Mac** (version 0.2.1 of the Mac app, which comes out on its own)

- Stop a long job, restart TerpPilot and say "continue" in the same, unchanged window. The request and the attempted steps are still there, and only checked progress earns it more turns.
- Longer requests wait up to two seconds for the last words, so a short pause or a soft last word cuts them short less often. They start about half a second later for that. With a speech server, quieter endings and the half second before you speak are kept too. Try this: "Open Microsoft … Word."
- A spoken "yes" counts more reliably when you said something else in the same call before it. Try this: ask for a message, listen to the question, and say "Yes."
- Test Model works with your own server over Tailscale without a key, at an address like `http://machine.tailnet.ts.net:port/v1`. Other remote HTTP addresses, and sending keys without HTTPS, stay blocked.

**Linux**

- A long job that runs by itself is followed to its end: as long as the count goes up, it keeps looking and presses nothing again. Try this: "Render all 18 layers."
- "Stop" counts up to the last look. If you say it while the result is being checked, you no longer hear that the job is done.
- 24:00 is the end of the day, so "Wake me on 5 January at 24:00" rings when the 5th ends. A time that does not exist, such as 24:00:01, is refused.

**Android**

- There is still no app to install. The part that is being built now answers square roots, speeds, the date in another city and more without a model, and can use a ChatGPT plan, which nobody has tried with a real account yet.

**Setup**

- The first page has a card for a model of your own. It says which model server is running, and with one model there is nothing more to answer.
- Switch on **Start with Windows** in Settings, under Keys, and TerpPilot opens when you sign in, for you alone and without an administrator. It is off until you choose it, and `remove.cmd` takes it away.
- Setup no longer leaves unused language files of the window menus behind. For a copy you have already, run `install.cmd -Keep`.

### Known gaps

- Hearing was tested with recorded and generated voices, not with everybody's microphone, room or accent. Some requests after a start phrase still do not wake it, or arrive with a wrong word.
- Anybody near your PC can say a start phrase.
- A longer pause in the middle of an ordinary request can still end it too soon. **Time to speak** in Settings gives you more time.
- Some roundabout ways to say stop, such as "No more moving the mouse", are still missed. Plain "stop" is the surest.
- Stopping, or correcting who gets it, cannot call back a message that has gone out. Work that an agent has already accepted may go on.
- Hermes, OMP and T3 Code were tried on test PCs without real accounts. A request that passes a task on to somebody else can still go whole to the agent you named.
- While you dictate, only replacing and changing words works in languages other than English.
- In an ordinary Windows program, dragging something that is a control of its own, such as a card on some boards, can put it in the wrong place although TerpPilot says it is done. Look at it, or say "use my mouse".
- Drawing in the Paint of Windows Server did not work in the background. Paint on Windows 11 was not tried.
- On Linux, a job is followed to its end only while its count goes up by one from look to look. If it jumps ahead, Terp stops after a few looks and says that it could not confirm the result.
- The new Mac version was tried on one real Mac with voices from files. Nobody has talked to it through a microphone yet.
- Most words on the bar and in Settings are still in English.

### Thanks

- [giBiLatoR](https://github.com/giBiLatoR) for the Linux alarm times, nearly all of the new Android answers and the ChatGPT plan there, and a benchmark that counts more strictly.
- [robby-seventeen](https://github.com/robby-seventeen) for testing Linux on a real laptop and with real models, each run with its record: [the scores](linux/docs/MANUAL.md).
- [cwschroeder](https://github.com/cwschroeder) for the Mac app learning the noise of the room only while nobody speaks.
- [outsourc-e](https://github.com/outsourc-e) for ideas in the long jobs on the Mac.

## 0.5.1

### Fixed

- Try this: "Write that down and save it." If the program says that the file is busy, it is saved once more, but only by itself where that cannot save anything twice. Otherwise you are asked first. If the file is read-only, the disk is full or you may not write there, you hear that it was not saved and why, and what you wrote stays in the window.
- If your document changes while a Retry question waits, it is not saved again using the earlier answer. Try this: "Save it", then edit the document before answering Retry.
- Setup with a model on your PC no longer gives up after five minutes while the model is still reading its first question. The two test answers together may now take up to twelve minutes.
- Try this: `.\install.cmd -Brain local`. Your own model server may want a key now, such as Basalt, or llama.cpp and vLLM with `--api-key`. Setup finds it and asks for the name of the Windows variable that holds the key. TerpPilot never keeps the key itself, and your model still counts as your own.
- Setup with your own model says in one sentence what to do when no server runs, when it has no model, when it wants a key or another one, and when it gives the model too little room.
- If Ollama has no model yet, setup shows up to three measured models that fit your card, with their sizes. It downloads one only after you choose it.
- A model that you set up as your own but that lies on the internet is no longer called "another PC of yours" where TerpPilot says what leaves your PC.
- An update that was cut off by a file in use can no longer leave files of two versions behind unnoticed. `update.cmd` and `install.cmd` find them and put them right.
- Setup installs Python without asking for an administrator, works from the 32-bit PowerShell window, and no longer blames the internet when Microsoft's Visual C++ runtime is missing.
- Removing TerpPilot also takes Cua Driver's folder off your path.
- In Excel, Undo restores the previous column widths after AutoFit. If a width has changed again, Undo leaves it alone.
- Try this: "Read the Tax column." A short heading like Tax can now be found even when the columns move.
- Ask for a line chart with just one reading. Its marker and label appear without a broken line.
- With Windows set to "ddd, M/d/yyyy", select "1/2/2026" and ask to read it aloud. It is January 2.
- If two damaged backup plans reuse a number in one clock tick, both files are kept for recovery.
- Try this: "Not the blue one." A form no longer picks Blue just because its name appeared in your reply.
- Try this: "Add ice cream and onion rings to my shopping list." You get two items. Sour cream and onion chips stay together.
- Try this: "Read my shopping list." Checked numbered items and headings like ## Friday stay out.
- Try this: "Search for work and play." The whole phrase is searched for and the player stays as it was.
- Try this: "Add another fourteen eggs to my shopping list." The full quantity stays together.
- Say "Pause all timers for pasta." The rice timer keeps running.
- Try this: "Set a soup timer for ten minutes for pasta." The quick command no longer chooses one name and ignores the other.
- On Wednesday, ask "What is on this Wednesday?" You get today, just as you do for "this Wednesday".
- Select "2023-02-29" and say "Read this aloud." The reader no longer announces a leap day in a year without one.
- On Sunday ask "Am I free on Monday of the coming week?" The calendar shortcut no longer treats it as a request for the entire week.
- Try this: "Add vitamin D and a lemon to my shopping list." You get two entries.
- Select "Extend it by 1/2 day" and say "Read this aloud." You hear one half day.
- Select "Compare 2.1/2 and 1/2." and say "Read this aloud." Only the second fraction is read as one half.
- Select "Width: <5 mm. Height: >5 mm." and say "Read this aloud." You hear less than and more than.
- With live captions on, a word added just before a line wraps stays visible long enough to read.
- Try this: "What is 8-negative 3?" It now subtracts a negative number and gets 11.
- Try this: "Convert .5 hours to minutes." You get 30 minutes.
- Try this: "Find me an hour tomorrow from ten to eleven." A reminder with no duration no longer splits the hour unless you ask for time around it.
- Pause a timer and set another for the same finish time. The two timers keep separate entries in the panel.
- Select "We reopen Jan. 5, 2027. See you then." and ask to read it aloud. The date stays together.
- Try this: "Which is cheapest?" A price written as $1 299.99 with a narrow space is no longer read as one dollar.
- Try this: "Sort by price, lowest first." The check uses the price of the pack even beside a price per tablet or per 50 grams.
- Select "Buy a $5 t-shirt." and say "Read this aloud." The price is five dollars.
- Try this: "Am I free after one day?" TerpPilot no longer answers for today after one in the afternoon.
- Select a subtraction that starts with a negative percentage and say "Read this aloud." You hear the minus before each negative number and the subtraction between them.
- Try this: "Read this article." Closing quotes and brackets stay with the sentence they finish.
- When asked "Napkins, I heard one four or six. Which number is it?", say "the first one" for fourteen or "the second one" for six.
- With only a ten-minute pasta timer running, say "Cancel the 10 minute timer for rice." The shortcut leaves pasta running.
- Try this: "Show me four stars and up." An exact four-star filter no longer counts as four and up.
- If a tick box stops reporting its state after a change, TerpPilot says it could not confirm the change.
- With "10,500 reviews" and no star rating on a result, ask "Which is rated highest?" The number of reviews no longer makes that item a ten out of ten.
- Try this: "Clear all filters." A colour and a brand both called Blue can now be cleared together.
- Try this: "Choose option zero." In a numbered list starting at one, the last option is no longer chosen.
- With "4.5 out of 5" above the price on a results card, ask "Which is rated highest?" The rating is still counted.
- Try this: "Replace every draft with final." If there are more than 1,000 matches in Word, it asks for more words before changing anything.
- Select the first paragraph in Word and say "Add a paragraph here." The new paragraph follows the one you selected.
- Try this: "Go to section 1.2." A heading numbered 1.1.2 no longer wins just because it appears first.
- Try this: "What is under the mouse?" A tick box with no readable state is described by name without guessing whether it is ticked.
- Try this: "Am I free in half weeks?" TerpPilot no longer looks up the day fifty weeks from now.
- Try this on a range with different styles: "Make these cells bold." If it cannot save the old formatting for Undo, it leaves the cells alone.
- Try this: "Sort by date." A row called Totals, or Total with spaces around it, stays at the bottom.
- Try this: "Count the Price column." If the table ends at the heading, it tells you there are no rows to count.
- Setup with a model on your PC no longer gives up after five minutes while the model is still reading its first question. The two test answers together may now take up to twelve minutes.
- Try this: `.\install.cmd -Brain local`. Your own model server may want a key now, such as Basalt, or llama.cpp and vLLM with `--api-key`. Setup finds it and asks for the name of the Windows variable that holds the key. TerpPilot never keeps the key itself, and your model still counts as your own.
- Setup with your own model says in one sentence what to do when no server runs, when it has no model, when it wants a key or another one, and when it gives the model too little room.
- If Ollama has no model yet, setup shows up to three measured models that fit your card, with their sizes. It downloads one only after you choose it.
- A model that you set up as your own but that lies on the internet is no longer called "another PC of yours" where TerpPilot says what leaves your PC.
- An update that was cut off by a file in use can no longer leave files of two versions behind unnoticed. `update.cmd` and `install.cmd` find them and put them right.
- Setup installs Python without asking for an administrator, works from the 32-bit PowerShell window, and no longer blames the internet when Microsoft's Visual C++ runtime is missing.
- Removing TerpPilot also takes Cua Driver's folder off your path.

### Known gaps

- Most words on the bar and in Settings are still in English.

## 0.5.0

The biggest step so far. It understands what you point at, speaks five more languages at once, works in Firefox and in your terminals, puts captions on whatever plays, and tells you more often what it saw instead of what it hoped. There are also scores for ten small local models under 7B in [docs/MODELS.md](docs/MODELS.md): none is ready to plan alone yet.

### New

- **More short commands that need no model.** For your Windows folders, and to make the current window bigger or smaller. Try this: "Open my Downloads folder."
- **Your version and updates, under the logo.** The panel shows which version you have, tells you when a newer one is out, and updates with one click and your yes. From 0.4.22 or older, close TerpPilot and run `update.cmd` once to get there. Try this: "Update yourself."
- **Point while you talk.** "This", "these three" and "there" mean what your mouse was on at that word. It outlines what it understood first, and asks when two things are equally near. Try this: "Put this there."
- **Everyday requests in five more languages, at once.** German, Spanish, French, Portuguese and Italian need no model for them any more, and what it asks you a yes for is in your language. Choose it in Settings, Language. Try this: "Weck mich morgen um halb acht."
- **Captions on anything that plays.** Small white lines at the bottom of the screen, made on your PC, also translated into English. They stay until you stop them or it goes quiet. "Hear what the PC plays" has to be on in Settings. Try this: "Put captions on this video."
- **Your own names for apps, and the apps you prefer.** Tell it once, and "my editor" or "my music app" opens without a model. Try this: "Remember that when I say the studio I mean OBS."
- **Try your own spellings on a sentence.** In the settings, under Your words, before you save them. Try this: "Open your settings."
- **It notices what you ask for again and again,** such as the same app at nine on four days, and has a routine or a time for it ready when you ask. It never brings it up and never does it by itself. It keeps counts on your PC for 30 days, and "stop noticing" deletes them. Try this: "What have you noticed?"
- **Ask about one thing it knows, or erase just that.** One question shows every note that would go. The Memory page has a search. Try this: "What do you know about my dog?"
- **It presses what moves.** One target after another as they appear, without a model. Try this: "Press the green ones, not the red ones."
- **Firefox, and browsers made from it.** From about version 143 on. Tabs, pages, forms, web mail, dragging, videos and reading along work much as they do in Chrome, also while Firefox lies behind another window. What is missing there is under Known gaps. Try this: "Go to the tab with my mail."
- **Your terminals.** It types into Git Bash and into the Windows Terminal tab you see while you work in another window, and shows you the text first. Never into vim, less or a question for a password. Try this: "Paste that into the terminal."
- **Drag and drop that arrives.** It holds on until the page shows the thing over its target, also when that is far down the list, and tells you where it really ended up. Try this: "Put the film card under Doing."
- **Count into a Google sheet.** Every number is said back. A name you said without its number is asked for at the end. Try this: "Let me count into this sheet."
- **One form, everybody in the sheet.** Fill it in for the first person by hand. You can save that one or leave it in the form: if the form is empty again, you are asked whether that person is in already. You see the others before anything is saved. Try this: "Do this for everybody in that sheet."
- **Google Docs: count and find.** It counts the words of a whole document, finds a word or a sentence in it with what stands around it, and reads on in the middle of a very long paragraph. Try this: "How many words are in this document?"
- **Skills.** It uses those of your Claude Code plugins and of the project you have open, and writes a new one from what you just did together. You see it before it is saved. Try this: "Make a skill out of what we just did, and call it weekly report."
- **A history for every agent.** What you asked, exactly what was sent to it, what came back, and what it asked you. In the panel, under Agents. Try this: "What did you tell Codex?"
- **Your threads in T3 Code.** Ask what they do, write to them, start new ones, and open one in a third of a second. It knows which one you had open before. Try this: "Back to the other thread."
- **A proper prompt for an agent.** Say in a few words what you want. It writes the whole message, and you see all of it before it goes out. Try this: "Write Codex a proper prompt to make the login page quicker."
- **Hermes Agent.** Ask it, start a new chat or stop its work by voice. You see the message and the folder before anything starts. It can also run in your T3 Code projects, and it can use your PC through TerpPilot once you allow it. [Set it up](docs/TEAM.md#hermes-agent). Try this: "Ask Hermes to draft a test plan."
- **Your OMP sessions.** [Connect OMP](docs/TEAM.md#omp) on Windows and reopen your sessions. Ask one by name, start a new one with your OK, or hear when one needs you. Try this: "Ask OMP what is left to do."
- **Your agents in Tern.** [Connect Tern](docs/TEAM.md#tern) on Windows to message an agent, bring it to the front or start a new tab. Check the pane for replies when Tern accepts or queues a message. Try this: "Go to the Claude one in Tern."
- **What your agents did while you were away.** It reads what was said in their chats in that time and tells you in two or three sentences, what waits for you first. Try this: "Read the last hour of my agents' chats and give me a summary."
- **The pull requests of your threads in T3 Code.** Which ones have a failed check, a conflict or a review, and it tells you when one is merged. Try this: "How are my PRs doing?"
- **The Minecraft teammate gets through a night and builds.** It makes iron tools and food, guards you, smelts, fills your chest, and builds where you look. For more than 100 blocks it shows the corners and asks first. It is an add-on, off until you [set it up](docs/MINECRAFT.md). Try this: "Build a wall from here to there, three high."
- **Silent.** The microphone stays shut, nothing makes a sound, and you type. Alarms then only show on the bar, so they cannot wake you. Try this: "Be silent from now on."
- **Backups on a schedule.** Also while TerpPilot is closed. It never deletes a file in the backup, and it tells you when one failed. Try this: "Back up my documents to the external drive every Sunday at 8 pm."
- **Two more questions for your day.** When a reminder rings the next few times, and where there is room between your meetings: "Find 45 minutes tomorrow from nine to noon, leaving ten minutes around each meeting". Both only read, without a model. Try this: "When will my workout reminder ring the next three times?"
- **Update by voice.** After your yes it gets the release, checks its checksum, tries it beside the old one and switches. If the new one does not start, the old one comes back by itself. Try this: "Update yourself."
- **It begins while you are still talking.** In a longer request, the first parts that only open something, go to a tab or scroll are done while you say the rest. That works with ChatGPT's live voice, and nothing else begins early. Try this: "Open Notepad, open Spotify, and then write my shopping list."
- **Change your mind in the middle.** The old steps are dropped, and it goes on with what you meant. Try this: "No, the other one."
- **Cover the words and test me.** On a web page the key words go under small covers. Each one goes when you say it, and what you missed comes back later. Try this: "Cover the important words and test me."
- **What you missed, once.** Your PC slept, TerpPilot was closed or a question stood open: it asks about everything that was due in one question, instead of doing it late in silence or forgetting it. Try this: "What's waiting?"
- **Choose the letters for calls and typing.** In the settings under Keys, when another program has Ctrl+Alt+L or Ctrl+Alt+K. Try this: "Open your settings."
- **Routines go on where they stopped.** They can also wait, decide and ask, and be changed and taught by voice. A long request with three parts or more is done the same way, step by step. Try this: "Where did you stop?"
- **Your phone as a remote.** Pair it in the settings, then talk or type on a page that your PC serves in your own network. It is off until you switch it on, and a yes is still only given on the PC. Try this: "What is on my screen?"
- **TerpPilot for Linux, in `linux/`.** Early: tried on virtual desktops only, not yet on a real PC, with a real microphone or with a real model's answers. Try this: "Open the calculator."
- **TrustedRouter as a service with a name.** Put your key in `TRUSTEDROUTER_API_KEY`: the settings then list it by name with one model, `trustedrouter/verified`, and say that what you ask goes to trustedrouter.com and through it to whoever runs the model. Chosen there, it gets no pictures of your windows unless you say yes in the setup or write `sees = true`. Before one goes out, TrustedRouter's list has to say that this route is kept to verified companies and takes pictures. Without that yes, neither the picture nor the question with it is sent. What you wrote into `data/setup.toml` by hand stays as it is, and under Another service you choose any model as before. Try this: "Open your settings."

### Fixed

- **Browser checkboxes keep their identity across reads.** TerpPilot can press the same checkbox after checking the page again. If the account selector or checkbox has been replaced, it stops.
- **Linux: snoozing for 90 seconds is 90 seconds,** not two minutes. And "a kitchen timer for five minutes called Pasta" is called Pasta.
- **Linux: "the current window" is the one in front,** also when you have an app called Current. And "on the left half" is a half, whatever the other window gets.
- **Linux: a note keeps its first word.** "Note Thatcham is our next stop" was kept as "Cham is our next stop", and pH and kW became PH and KW.
- **Two files with the same name no longer replace each other.** You asked to move a scan.pdf from Downloads and one from the desktop into the same folder, and the second could put the first in the Recycle Bin. Now nothing is moved, and it tells you why.
- **Tidying a folder includes online-only OneDrive files.** The confirmation count and move now use the same list. Undo checks that the file is still the one that moved.
- **Long notes keep their ending.** The panel and the planner accept notes up to 4,000 characters and refuse longer ones. Removing a note leaves the others intact, even if two have the same text.
- **"Choose print" in an open menu is Print, and not Print Preview.** Many programs underline a letter of each entry. If that letter was not the first one, TerpPilot did not know the entry by its name and could take one that begins the same. What deletes or sends still asks you first.
- **"The field below Words to watch for" is looked for under that whole name.** If there was also a field called just "Words", a model that gets no picture was told the field below that one. The same with names such as "Save and close".
- **"Play" goes on with the videos you paused, and with no other.** If you had paused two and one of them did not start again, the video in front of you started as well. Now it stays as it is, and you are told.
- **"Read the previous paragraph" reads the one right before your cursor.** On an empty line, where the cursor is after you press Enter, it left that one out and read the one before it. Behind a space at the end of a paragraph, "read this paragraph" read the next one. On a web page, "read the next level 2 section" now takes one of level 2.
- **Smaller points stay under their number.** Dictate a list with sub points where "1. " stands already, for example in Obsidian or on GitHub. The sub points became a list of their own between the numbers.
- **An add-on made of words gets all of what you set for it.** A list or a text of more than 200 letters was cut off, often in the middle of a word, and nothing told you.
- **"Am I free at the weekend?" leaves out what you marked as free.** It could say "Nothing at all on Saturday" and then name something on Saturday, because that entry is marked as free. "What do I have at the weekend?" still tells you everything.
- **"What did you say just now?" and "What did you do just now?" are answered at once.** They went to the model, while "What did you just say?" did not. Now you hear the last answer again, or what it did, without a model.
- **"Redo only step three" does only step three.** If a routine had stopped at that step, the steps after it ran as well. Now they wait until you say "go on".
- **Linux: "Plan A" finds Plan A,** also when there is a Plan, and "the Dock folder" is Dock, not a newer Dock.v2 beside it.
- **Linux: "17 - 4 = 13" is read out as a sum,** not as "17, 4 equals 13". And "the closing date is 07/11" is a date, not "07 out of 11".
- **Linux: what you search for is not cut in two** when you put it in single quotation marks, as in 'keep calm and scroll down', or when the search comes second, as in "refresh, then search for give and take examples".
- **Linux: "play the next song twice" no longer skips a song.** It went on by two. Your AI model takes that now. "Skip twice" still goes on by two.
- **Linux keeps follow-up instructions out of quoted searches.** If you ask to search for "tea" and then save a note, the shortcut leaves the mixed request for the planner. Your configured model can still receive the request.
- **Linux can pause speech on a loud, misheard “stop”.** In English, short sounds like “snap” can quiet the speaker while it talks. They do not cancel your job. Say “stop” to cancel.
- **"That's wrong" goes back a field.** On the way through a form, "undo", "take that back" and "that's wrong" were typed into the next field. Now TerpPilot goes back to the field before. If something stands in the field you are at, it asks what it should say.
- **What you look for in your own notes or mails is not typed into the page in front.** In English that was so already. Now it also holds for more places in German, Spanish, French, Portuguese and Italian, and for Polish, Turkish, Hindi and Chinese. "Busca contraseñas en Notas" went into the search box of the website you had open.
- **A mistake in your setup file no longer moves you to Claude and ChatGPT.** Everything ran on your PC, `data/setup.toml` had a mistake when TerpPilot started, and one click in the settings wrote a new file with Claude's model and ChatGPT's voice. Now you are asked to choose the model first, and the voice stays on your PC.
- **"マイクを切って" mutes your microphone.** "Turn the microphone off" ended the talk with TerpPilot in Japanese and left your microphone open in the call. In the other languages it muted it already.
- **A yes only counts for what was asked, in every language.** Asked "Should I press Send?", the Japanese "はい、消して" (yes, delete it) counted as a yes, and "yes, send it" counted for a question about deleting. 22 languages had one of these gaps or both. Now the question stays open, as it already did in English. A plain yes works as before.
- **A half-ticked box is not taken for an empty one.** The box above a list is half ticked when only some of the list are. Asked to untick it, TerpPilot found nothing to do. Now it unticks it and checks that. If the box is one that needs your yes, it still asks.
- **A message to an agent that you take back in the same breath is not sent at once.** "Tell the login thread to run the tests, scratch that" or "..., let me see it first" could go out anyway. Now you see the message first.
- **A password in the name of a chat is not read out.** A chat can be called after the first thing you wrote there. The question before a message goes to it now leaves out a key or password in that name.
- **A short message to one of your agents goes out in your words, or you see it first.** With "Tell Codex to send the report" the model could send up to three other words, such as "Publish all results online", without a question. The same went for a "do not" that got lost.
- **An older file is no longer taken for the download you just started.** With "Download the invoice and move it to documents", a site that needed more than three seconds got you the newest file that was already there. Now it waits for the new one, and tells you when none comes.
- **One question about what happened while TerpPilot was closed.** Let a watched file finish and a planned request come due while it is closed. On opening it again, the last file's follow-up could come in a separate question.
- **A search helper that starts late shuts down too.** Start offline, reconnect and quit just as the connection comes back. The helper could stay running after you quit.
- **Long strings of commands are read faster.** Try saying "Turn it up and turn it up and turn it up" with more steps after it.
- **Stopping a drag in a long list could still move the row.** Try saying "Stop" just as the list scrolls to the other row.
- **A wrong choice at Save is told.** You say "Set seats to 4, set note to lunch, set room to Oak and save it", and the form still shows another room when Save is pressed. It said that all was done. Now it names that last box.
- **Hard questions follow the model you choose for planning.** After a first start with a Claude or ChatGPT plan, choosing another model for planning in the settings left the hard questions on the old plan.
- **Short commands work without internet for Claude plans too.** If TerpPilot only had your plan to go by and could not check it offline, it waited at the start instead of running short commands. The Sign in button also stays until you are signed in.
- **Searching your notes works right after one was saved.** Saving a note in a folder inside your vault made TerpPilot ask for the full path of the vault, until the list of folders had been read again.
- **You can ask politely for a note in a vault.** "Can you" or "please" in front of the request made it fail, and so did a dot in the name of the note, such as v2.0.
- **Renaming a file checks every word of the new name.** If the new name differs from what you said by a single letter, such as plan b instead of plan a, it asks first. Names that Windows can't use, such as con, are refused before anything is touched.
- **You hear the answer of the chat you named.** Ask what the login thread in Codex said while only another Codex chat had answered, and you got that other answer. Now another chat's answer is not taken for it.
- **Sorting a table stops at a date or number that is only text.** Excel and Calc put such a cell at the end without a word. Now nothing is moved, and TerpPilot names the first cell that is in the way.
- **The check before you send reads more dates.** With a wrong weekday, "Tuesday 24/7/2026" passed, because 24/7 was taken for "around the clock". So did a day that does not exist, such as Friday, February 29, 2025.
- **"I attached the invoice for last month" without a file is noticed before you send.** The word "last" was taken to mean that you had sent it with an earlier mail.
- **TerpPilot notices more wrong entries before it saves a form.** You asked for thirty seats and the model put in 3, or it changed the right number to a wrong one, or it chose another entry than "Four Seasons" or "O'Malley" from a list. None of that was noticed.
- **"Make my screen brighter" works without a model.** So do "make the screen a bit darker" and "dim my display". Before, only sentences such as "brighten the screen" did.
- **A question about your calendar no longer swallows the rest of what you said.** "What do I have on Friday and open Notepad" only answered the question. Now both are done. And "Can you check if I'm free tomorrow?" is answered at once, without a model.
- **A web page that is read aloud leaves out passwords and keys,** as text you marked did before. "Read this web page aloud" needs no model any more, and when you name another tab, it does not read the one in front.
- **A reminder can name a notes app.** The notes are not read for that any more. Try this: "Remind me in ten minutes to check my Obsidian notes."
- **Codex can finish two turns between checks.** Answer its question and let a queued message run. If both finished before the next check, the chat could disappear from "How are my agents doing?" and the answer never came.
- **"Catch me up on this thread" in T3 Code** works even when 80 other threads are newer. It could find the thread you had open and then lose it while checking again for the summary.
- **Linux checks the original window before filling in a form.** If you ask Copilot to find Sam’s number in your contacts and put it in the open form, switching back to the form no longer counts as finishing the job. If the tab or record changes, Copilot stops before typing.
- **Linux resumes unfinished setup.** If you press Talk or reopen TerpPilot before clicking Done, you return to your place in setup. Click Done, then press Talk to start listening.
- **Windows asks which volume to change.** With a local model, try "Set the volume to 40" in a form with Music volume and Voice volume. TerpPilot asks which one you mean before changing either.
- **Linux: TerpPilot's window fits into half a screen.** On Hyprland and other desktops that put windows side by side, its right edge was cut off, with the button to send. Now the page gets narrower, and the menu shows only its pictures.
- **ElevenLabs is told only names that stand on the screen now.** After you went to another tab, took a name out of Your words, or opened a private window while the line was still opening, the names from before could still go along with your next sentence.
- **A message to an AI chat counts as sent when it stands there.** The chat says "Working..." while it answers, and TerpPilot waited until that was over, or for ten seconds. In the practice chat it says "Sent" after a little over one second now. "Sending..." and "Queued" are still waited for.
- **"Go back" and "go forward" at once in apps that are no browser,** when the window has exactly one such button. The model had to look for it before. Explorer and the Windows settings can now use the buttons' internal names in other languages. In older Explorer, TerpPilot looks for the three Alt shortcuts together on the toolbar.
- **Linux: the voice no longer stutters at the beginning of an answer.** In a room with a fan, or with a microphone that is boosted too far, it could take the noise or its own voice for somebody talking over it, and begin again and again. You can still talk over it. Only if it keeps hearing itself does it say so, and then just "stop" interrupts it until you hang up. A new sound check, under Settings, Voice, turns such a microphone down for you. Try this: "What can you do?"
- **A new thread in T3 Code gets the model you name.** If you asked for GPT 6.3 and had used GPT 6.3 mini last, it started with mini.
- **"Saved" is only said when it is true.** It looks at the file on the disk or at what the window itself says. If it cannot tell, or the program refused, it says that and why.
- **What it did is compared with what you said before "done".** Half of it done, Friday chosen when you said Monday, or a field changed that you never mentioned: it looks once more and puts it right, or tells you what is missing.
- **"Which other threads in T3 Code are running?" leaves out the one you have open.** It used to be in the answer.
- **It looks again before it says done.** "Turn on both spelling and grammar" is not over with one of the two boxes. "Set the seats to four, set the note to lunch and save it" is not over without a press on Save, and not while the last box you named is still empty.
- **A video, a stream or another PC in the room cannot say yes for you.** When TerpPilot is not sure that it was you, it asks you to say it again or to click. A "stop" that a stream alert reads out stops nothing, and yours still does.
- **While you are live in OBS or share your screen, notes, lists, your day and your notifications are hidden,** and it asks before it reads any of them out. While you are live in OBS, anything that cannot be taken back also needs a click or a key, not a spoken yes. You can switch both off in Settings.
- **"What is this thread in T3 Code doing?" is about that thread only.** You could hear about all the others instead.
- **The whole name of a thread or chat counts when you send a message.** With "Update" and "T3 Code Update" both open in T3 Code, "Tell the T3 Code Update thread to run the tests" went to Update. C, C++, C# and F# are names of their own now. If two fit equally well, it asks.
- **Stop is understood the way people say it:** "What are you doing? Stop!", "stop you're deleting the wrong ones", "hang on", and "nein stopp", "mais arrête" or "para tío" in the other languages. The reason you give is passed on.
- **Longer jobs.** TerpPilot used to stop after eight turns, even in the middle of a game. Now it keeps going while it can see progress. You can also ask it to [watch a window or your sessions](docs/COMMANDS.md) for changes. Say "Watch this window until I say stop."
- **Linux: your answer to its question finishes the job.** Asked "Which Kim?", you could say "Kim Osei", and it only pressed that name and forgot what you wanted. Now it goes on with the request. Try this, with two people of that name in a list: "Change Kim's seats to three."
- **Signing a document and cancelling a subscription wait for your yes** in more words: "Digitally sign", "Unterschreiben", "Firmar", "Cancel your subscription", "Annuler mon abonnement". And a click belongs to one question: if you held the button down on Yes while another question took its place, letting go does not answer that one.
- **A question leaves the decision open.** “Yes, no problem?” leaves Pay waiting. “Oui, supprime-le” can confirm a deletion only. A file drop stops if the target chat changes, and a paste stops if the cursor moves within the command while you answer.
- **A yes only counts for the question that was asked.** If the voice had asked "Should I press Cancel?" while "Buy now" waited for you, your yes to that bought it. Now it asks about "Buy now" by name first, in all six languages.
- **"Delete it" is no yes to a question about paying, buying or posting,** and what you take back at the end of a sentence is not done: "Close the calculator and open Spotify, just kidding."
- "Every five minutes for an hour" no longer rings for ever, and "delete all reminders" leaves the timer for the pasta alone.
- **"Be quiet and open YouTube" does both.** And "shut up Kyle" is not taken as meant for it.
- **"Volume up ten" is ten more,** not ten.
- **“Please don't” and “only if I say go” count after a pause.** TerpPilot now checks the rest of the sentence before opening a tab or starting a search. “Search in Outlook” stays out of the current page’s search box. Asking for Spotify leaves a paused YouTube video alone. You can ask for the temperature in Celsius.
- **Reminders and alarms.** Two reminders set for the same time both reach Windows when TerpPilot is closed. “Weck mich um 07:00” means seven in the morning. A missed repeating reminder comes back once. One damaged timer in the file no longer silences the others.
- **What you had copied is still there** after it draws or pastes for you: text, pictures, files and Excel cells, also when you stop it halfway.
- **One press counts once in a browser.** Enter sent some forms twice, pressed a button twice and made two line breaks, and space wrote two spaces.
- **Menus, sliders, Java programs and scrolling: only what you asked.** A command is not taken for a menu, text goes into the Java window you clicked in, and scrolling that you stop at once does not begin after all.
- **You can type in another program meanwhile.** A shift, ctrl or alt that you held there changed its keys for the browser behind it: enter became ctrl+enter, which sends in many mails, and ctrl+a opened the search for tabs.
- **Switching Firefox windows during typing.** TerpPilot checks which window will get the next letter after it waits for a key or checks the cursor. If you switched windows, it stops typing.
- **Forget can be tried again.** If the file with your last run is locked, "forget that run" or "forget the last ten minutes" tells you. Close what is using the file and ask again. "Delete everything" also checks for an unfinished save of your routines.
- **"All done" can be part of your message.** In English dictation, say "type the words all done" to write those words and keep going. That works for "scratch that" and "new line" too. Say "done" on its own to finish.
- **Forgotten captions stay gone.** New lines can still appear, but an old sentence or its translation can no longer come back when the speech model finishes. A question still open about saving those lines cannot save them either.
- **A small change to a long draft can be quick.** In a browser, adding a comma or taking out a few words used to mean typing the whole draft again. When TerpPilot can tell exactly where the change goes, it types just that part. The same goes for Undo.
- **Undo puts the words back where you marked them.** In a browser, if the same phrase appears twice, only the one you changed goes back. If you edited the draft again, TerpPilot offers the old words on the clipboard instead. If the box now holds a password, it leaves the box and clipboard alone.
- **Forget also stops a replay on its way to the bar.** A piece of sound already being read or slowed down could play again or ring for a word after you asked TerpPilot to forget it.
- **Start the message in the same breath.** With "Type what I say: Hi Ada." even a short greeting goes into the box. The opening words stay out of the call log and the next request, even if the live voice hears them first. This also works with the dictation commands in the five new languages.
- **A new line can be part of a sentence.** In Spanish, "una nueva línea de metro" stays on the page as you said it. A separate "nueva línea" still starts another line. German, French, Portuguese and Italian make that distinction too.
- **Corrections leave the rest of your draft alone.** Say "scratch that" after dictating a saved name with an emoji in it. In a browser one press could erase several letters at once, taking some of your draft with it. TerpPilot now checks what the box selected before replacing it. If you mark other words while dictating, the next sentence waits on the clipboard.
- **Short commands start sooner,** "set the copies to twelve" and "check the gift wrap box" need no model any more, and the bar says at once what it is opening.
- **It looks once more right before it presses.** A popup's "No thanks" that turns into "Subscribe", a cookie switch that comes back on, a mute button you pressed yourself: it leaves them alone.
- **Its name can stand in front of anything, and an uh in the middle does no harm.** "Hey TerpPilot, uh, next song."
- **Programs that ignore keys sent in the background now hear many of them.** The others come to the front for a moment. You are told why the first time, and you are put back where you were.
- **What you point at stays that thing.** A box that appears under the mouse meanwhile does not get your text, a photo and a document dropped together are each named with what happens to them, and a routine goes on only in its own window.
- **It uses what stands anywhere on a long page,** not only the part you see, and finds something far up in a long chat several times faster. If it runs out of time, it says how far back it looked.
- **A round for security and privacy.** Many more kinds of keys, and passwords and codes in six languages, stay out of the logs. An app or a chat on your private list is not asked and not named any more. A spoken yes answers one question only, and one that you can have known of. While others see your screen a reminder only says that there is one; what it is about comes afterwards. A key goes to its own service only, and an address on the internet gets https.
- **Private things stay private in more places.** "Search my bank statements for rent" no longer goes into the search box of the site in front. An account number in a form is not read out when a step fails. A card number at the end of one part of a long document stays out of the searchable copy. A model from Ollama's cloud gets no window before you have spoken. And if the setup file is empty or gone while TerpPilot runs, your model stays the one on your PC.
- **Notifications follow you at once.** Leave an app out, or say "stop" or "forget the last ten minutes" while Windows is still looking: what it finds after that is neither read out nor sent to a model.
- **Less waiting between your last word and the action.** Without a graphics card a short phrase is recognised in about half the time, with nearly as many words right (it was measured with 531 sentences, see [the pull request](https://github.com/OnlyTerp/TerpPilot/pull/59)). Programs that open are noticed sooner, a question for the stronger model is passed on at once, and "turn it down, I can't hear myself think" no longer waits for a model.
- **Three local models acted sooner with low thinking effort.** Setup and Settings can select `low` for recognized model names. Your manual choice takes priority. In [two runs of 48 practice tasks](docs/MODELS.md#more-runs-at-home-25-december-2026) on TerpPilot 0.4.13, we compared tasks each model completed correctly in one turn at both settings. After warm-up, median time to the first action fell 27% for Qwen4 35B A3B, 39% for Inkling 2 Mini and 57% for Muse-Glimmer 1.5 30B. Across all 96 attempts per setting, Inkling got one more right and the other two each got one fewer. In a separate order test, Inkling went from 43 correct out of 44 to 41.
- **Local models that do not quite do what they are told.** One that thinks aloud although it should not is held to the form of a step from the first request on. One that mixes up "Save" and "Save as", or Invoice 42 and Invoice 142, has to look again. The first click comes sooner when a model spreads a step over several lines.
- **One broken part no longer takes anything else down.** It costs its own answer only. You are told once which part it is, and `doctor.py` names it with what is wrong.
- **You can talk sooner after a start, and what is over gives its memory back.** Talk no longer waits for the model for hard questions. A speech model you swapped for another one, the settings window you closed and old steps of undo are let go, and the installer leaves out about 70 MB that nothing uses.
- **The line that installs TerpPilot, and "update yourself", work also in the first minutes after a release.** GitHub needs a moment until it shows the newest one everywhere. They told you that it had no checksum.
- **A private window, a quiz answer or a code does not turn up again later.** An agent's job that saw a private window stays hidden in the history, a quiz on a private page leaves nothing in the notes for the next request, and a code you said while teaching a routine is not kept. When your list of private apps cannot be read, everything counts as private until it can.
- **It can stay open for days.** After your PC slept it comes back by itself, and a question that was open is asked again.
- Words added to a long mail or note leave its links, its pictures and its end alone, also when you click somewhere else while they are being typed.
- "Stop" counts from the first moment. Said while it was still pressing on the box, the whole text was typed all the same, and an address could still be opened.
- **Hanging up and "stop" also end what you had only begun to say.** The last words of a call no longer start something in the next one. A request behind "Hey Terp" that you broke off by hanging up is over. And after "stop" your next sentence is not joined to the half one before it. An add-on that is slow to answer stays stopped as well.
- Click on another cell while it fills a sheet, and that cell keeps what it has. Before, the rest of the word could go into it.
- Undo brings back deleted files also when you have deleted a lot since, and while another program is using the Recycle Bin.
- **Undo leaves alone what you changed yourself since.** What you typed in the box and a file you added to stay as they are. The newest request in the History says what Undo can try to put back, and the small Undo beside the bar stays its full eight seconds.
- **Stop always frees the model.** If Claude or ChatGPT was running but said nothing any more, every later request waited behind it. After ten seconds it is replaced now.
- "Undo that" says what cannot be taken back, such as forms that went out, and no longer undoes something older instead.
- **The end of a sentence counts for the short commands as well.** "Search for lunch spots on Maps", "search the files on my laptop for payroll" and "search for bread recipes later" no longer end up in the search box of the page in front. "Stopp amal", "Fermati un attimo" and others stop a job too, and "wait, not that one" belongs to the job that is running.
- After a crash in the middle of a long list, the question before the next try says how many of its rows went into that form already.
- **A number in a name is that number.** Invoice 142 is not opened or read out when you said invoice 42, the timer for room 120 goes on when you cancel the one for room 12, and a tab, an app, a watch or an entry on a list called 2.3 is not taken for 2.2. A message from rider142 is not read out when you ask for rider42.
- **A tick is not a save.** "Choose Friday, set the note to lunch and save it" could end with "Saved" although Save was never pressed. It checks that now when there was a tick or a choice among the steps as well, and also whether the last field you named is still empty.
- "Copy for a report" says where in the program it went wrong, with the version. It never holds a name, a path or a text of yours.
- It only plays 2048 on a page that is a 2048.
- It understands more of how people talk, in six languages: words taken back, several requests in one breath, half sentences, stutters, an accent, spoken addresses, "one point five hours". A television in the room holds it up for less long. No real voices were used to check this, only written sentences.
- With ElevenLabs as the ears, the names you put under "Your words" in the settings are sent there as hints. Before, only names from the window in front were. What is in `words.txt` and your notes stays on your PC.
- **Speech servers that want a key.** Write the name of a Windows variable beside the address, never the key itself: [how to](docs/LOCAL.md#4-give-it-a-better-voice-or-other-ears). A server on this PC also gets the names from the window in front, as the ears on this PC do, so "click Kubek" is spelled right. A server elsewhere gets them only if you say so.
- More programs that let others onto your PC are only opened after your yes, among them Parsec, NoMachine and LogMeIn.
- "Put this there" also takes a drawing to your other screen, a lesson finds a box by the plain words beside it, and a broken line in the log of the last call no longer keeps the next one from opening.
- The e-mail address of your Claude account is only typed or passed on after your yes.
- Jobs that need several looks at a web page go on sooner. It notices when a page has stopped changing instead of waiting a fixed time, and when the page changes while it is thinking, it looks again instead of pressing on the old one.
- Uninstalling, repairs and downloads: of two programs with one name it takes the one you chose, a repair that you stop does not begin, and a download that is still being written is not called done.
- On a busy PC the second half of a sentence could be put aside and never come back.
- "Hello? Are you still on it?" while it works is answered at once with how far it is. It was taken for a new request before, and waited in line.
- A message in quotes stays one message, in all six languages: the end of "Message Sam «I'm ready, then open Spotify»" is no order. "Thanks" at the end of a message stays in it as well.
- Asked for something that was so already, like a window that is on that monitor, it now tells you. Before, nothing moved and nothing was said.
- "Pause the music", "next song" and "louder" work at once while something else is being done, instead of after it.
- **An update no longer fails because its plan is being read** at the moment it is written, by a virus scanner for one. It waits up to two seconds for that.
- "Mute" right after "unmute" is a new request. It was taken for the same one heard twice.
- Lists, counts and notes keep what you said: half a dozen eggs off two dozen leaves eighteen, "No, sixteen" asks which row you mean, and "take a note: two more chapters" keeps its "more".
- "Doom scroll for me" and "scroll through my feed" begin at once, without asking a model.
- **Lists arrive whole in editors that make them by themselves.** Many show a dot for a dash and begin the next line with its sign on their own. Before, the signs stood there twice, or it said that the text had not arrived although it had.
- **"Sent" is not said too early.** A message that is still queued or uploading after ten seconds, or that a chat puts back into the box a moment later, does not count as sent. If the page gives no sign at all, a second try does not put the same words into the same box again.
- **Chrome, more careful.** A key that is held stops when you go to another box. "Stop" in the middle of a long text ends it at that letter. A window behind another one is woken before a press, so "Next" is not pressed when it says "Send" by now. "Scroll until you see the lighthouse" also finds rows that load at once, and "reply that Thursday works" stops when two open drafts look the same.
- **The bar says how it ended and what helps.** A check, a question mark when it could not see whether it worked, a cross, or a square when you stopped it. Every failure has the button for just that: Windows' microphone page, Try again, Sign in, Type or the voices. A thin line shows how far a list, a routine or a lesson is, and with the mouse on the bar you see what you asked and the last steps.
- **A small Undo beside the bar** for a few seconds after something that can be taken back. It does what "undo that" does, says what it takes back, and says so when it did nothing.
- **A question can be judged in a second.** What it does, to whom and for how much stand out, and it says how many lines there are still to read.
- **A click that was meant for Stop no longer answers a question.** Yes stands where Stop was, so a click there counts only once the mouse has moved. "Be quiet" together with something else leaves an open question open as well.
- Short sounds when a call is open and nobody says it aloud: it needs you, it is done, it did not work.
- In TerpPilot's window, Remove and Forget ask once more, long lists start short, and History can show only what went wrong. All of it can be read with a screen reader, in a contrast theme and at twice the size.
- **Changing or forgetting one note touches only that note,** also when two long ones begin alike. A corrected birthday takes the place of the old one, and a no behind a greeting is a no to a suggested routine too.
- Settings, routines, plans, timers, calendars, window layouts and sticky notes could be gone, or start again from the first day, when a virus scanner looked at their file just as the PC started. It tries again for a moment now, and never writes over a file that it could not read.
- **Forgetting also reaches what was only half saved:** copies left by a save that broke off, a sticky note that another program held at the start, and the second copy of a skill. One damaged note no longer keeps the rest from going.
- "Stop", a yes or no, and what you type work while a call is still coming up. What you had asked for before a call dropped is no longer let go when the next one is slow to start.
- Routines do the steps you named: "only step one and not step two", amounts such as .50 and -5, and "repeat click Next twenty five times". A routine that waits stops when its time is up or its document is closed.
- On a PC in Russian, Japanese or another script that is not Latin, apps, windows, headphones and videos were mixed up, and the wrong file could be attached.
- On the phone, a step shows once, and the answer comes in the language you chose.
- Numbers as half of the world writes them: 3,5 in a chart was drawn as 35, a right sum such as "1.25 x 1.25 = 1.5625" was marked as wrong in a letter, and a sheet that turned 1,5 into 15 was told as filled in.
- **Totals that say what they would leave out.** Before it adds up a column, it tells you when a price in it is only text, when an earlier total stands in the middle, and when a count or a maximum is there already. Values that would go past the cells you named are not written. An amount like 12.50 that is too long for a box in a PDF is left out and no longer shortened to 1250. A meeting on two calendars keeps you busy if only one of them says "free".
- "Tomorrow from six to ten am" is the morning, "1:20 h" of a recording is an hour and twenty minutes, and a "stop" at the very end of a job no longer slows down the next one.
- "Am I free tonight from one to seven" is about the coming night, and a total that lacks a zero is not "corrected" to nonsense.
- A time that it understands only halfway, such as "in two business days at nine", goes to the model whole. And your day, a calendar entry or the weather says so when a part could not be read.
- Calendars: "this one and all that follow", moved in Outlook, stands on its new days, and rules for the last week of December, every hour or a time zone of their own are read right.
- **"Back up my documents" starts the plan for just that,** not one that holds more. "Check my documents backup" compares every copy with its original, and an update stops when you have changed one of its files meanwhile.
- "You do the rest" writes a birthday of 85 as 1985, and a price of .75 stays .75.
- "Start recording" tells you when the recording is paused, and "unmute my mic" opens every microphone it had muted in OBS.
- Captions stop at once and follow the meeting instead of a video beside it. A tutorial leaves alone another video that you open in its tab.
- A backup keeps the copy it had when a virus scanner holds the new one, and undo says so when a backup's time is over.
- **Your last change counts, in a backup and in undo.** A file that you save again within two seconds, with the same length, is no longer taken for unchanged by a backup, except in a few rare cases. "Tidy up my downloads" keeps a zip if you changed what came out of it. And undo leaves alone what you changed yourself since: a copied file, the format of an Excel cell, a number in a table. After a "stop" in the middle of a long text, "undo that" takes the last letters out, too.
- A key of another service that you name to the setup moves to that service. In a hotel's Wi-Fi you are told to sign in there first, not to switch the router off.
- "What came in" leaves out what is settled by now. The Usage page counts no night with the lid closed as a call.
- Dictation: ".NET", "C++" and "vitamin A" stay as you said them, and a word of your own beside a small one no longer swallows it.
- Dictation: a name in your word list may end in 's, "it is minus five, no, two" stays as you said it, and tidying up never makes 5 out of -5 or £25 out of $25. A price with a comma, such as 12,50 €, is read out with its cents.
- A check of your text says what it could not check, an invoice number is no amount, and stop ends a rewrite that has not begun. Of two saved texts with names that begin alike you get the one you named.
- Undo, or an agent, that moved a file which was open in another program left a second copy of it.
- The file you named is the one that is saved, attached or joined: "Join demo.mov and demo.mp4" joins the two, a yes to replacing one file counts for that one only, and a scan of several pages is not made smaller by losing some.
- Without Cua Driver, the part that clicks and types, TerpPilot did not start at all. Now it talks, and says what is missing when a window is needed.
- The guides were checked against the program sentence by sentence, above all what leaves your PC and what needs your yes. A page plays four recorded test runs again, one of them a mistake: [docs/demo](docs/demo/index.html).

### Fixed on Windows

- **More personal searches stay out of web search.** TerpPilot recognizes requests to look in your own notes or mail in fifteen more languages. If it cannot tell where to look, it asks. Your configured planning model can still receive the request.
- **A cancelled timer is confirmed once.** While you talk with it, "Cancel the pasta timer", "five more minutes" and "stop watching" were answered twice with the same sentence.
- **"In 2 hours" and "the 3 things" are not a time of day.** In Japanese, a reminder in two hours was set for two o'clock. In Spanish, "remind me of the 3 things I have to buy" was set for three. Now the model reads such a sentence.
- **A birthday in 85 is in 1985.** In a date field, "3/14/85" became 2085. Two digits from 50 to 99 now mean the 1900s. If the field hides the century, Pilot leaves it alone.
- **A page about memory usage keeps its whole title.** Two tabs called "Python - Memory usage - Profiling guide" and "Python - Memory usage - Benchmark report" were both read as "Python", so "go to the tab with the benchmark report" could miss it.
- **Plan A is not plan B in what TerpPilot remembers.** Asking about one, or having it forgotten, took the other along. The same goes for version 2.0 and 2.0.1.
- **What you planned keeps its time when the clocks change.** Asked for the day before the clocks go forward, "open my calendar every day at 2:30, even when you are closed" was shown as 3:30, and Windows was told to start TerpPilot for it at 3:28 on all the days after, too. And in the hour that comes twice in autumn, "every day at 1:30" begins with the 1:30 that is still ahead, not on the next day.
- **Your latest Claude chats are in the list.** With many closed chats in the Claude app, the newest could be missing and old ones stood in their place.
- **An address that only looks like the one you named is noticed with a 3 or a 5 in it, too.** "Open the Netflix link in this mail" could go to n3tflix.com without a question. It already asked for a 0 in place of an o and a 1 in place of an l.
- **A search on Google no longer replaces your mail, your document or your call.** "Google the best pizza in Miami" went into the same tab when Gmail, Google Docs or Google Meet was in front. Now each of Google's sites gets a tab of its own, and so do YouTube Studio and YouTube Music.
- **"What changed since I last looked" keeps your inbox and a mail apart.** After you had opened a mail in Gmail, every mail in the inbox could be told as new.
- **"Tomorrow at 12 noon" is tomorrow.** At the end of a reminder only "noon" was understood, so it rang at the next noon. A date in short or in numbers, such as "on Feb 29 at 6:30 PM" or "on 2/29", was lost the same way: now your AI model reads it. "06:30 PM" is set without the model.

- **Saving a text no longer costs you the others.** If another program held the file with your saved texts for a moment, or was just writing in it, only the new one could be left in it. Now the file stays as it is, and you are told to try again.
- **You are told when your routines, plans or reminders are missing.** If their file was damaged, or another program held it while TerpPilot started, they just didn't run. Now the bar says so at the start, and which file was kept.
- **After the PC slept, the microphone stays off.** If the connection had dropped just before, the call could still come back by itself after waking up. It also doesn't call back any more once the two minutes for that are over.
- **"Close the YouTube tabs in all Edge windows" leaves Chrome alone.** The tabs of both browsers were counted, listed and closed.
- **One damaged backup no longer hides the others.** With a time in its file that does not exist, "What backups do I have?" and "Stop all my backups" ended with an error. Now that one stops and you are told, and the others are listed.
- **"Open the C# thread" opens that one in T3 Code.** The sign got lost, so it went to a thread called "C", or did nothing.
- **"The latest Claude chat" is the latest one.** If you had just written to an older chat, your message for the latest one went to that older chat instead. "What is the newest Claude chat working on?" now tells you about that chat only.
- **The screen you name, the speed you say, and brightness zero.** If you ask for 144 Hz on the second monitor while it is unplugged, TerpPilot tells you there is only one screen. It changed the main one before. "59.94 Hz" is no longer read as 94, and "brightness to zero" sets it instead of telling you how bright it is.
- **A drawing comes on the screen you name now.** After a diagram on the left screen, "do that again on the right screen" could draw it on the left again. The same happened when you named the screen a moment later, while it was already working.
- **Logos and cut-out shapes in a drawing come out whole.** Many were torn into triangles of colour, such as the Discord, WhatsApp and Docker logos, and some icons were only half filled.
- **The graph of the square root of x minus 4 is no longer empty.** A curve is drawn wherever it has values. And a very small factor, written as `1e-3*x`, no longer turns it upside down.
- **A picture that was a little too big is made to fit.** Ask for 200 KB with a picture just above that, and it could say "small enough already" and make nothing. A picture with a dot in front of its name, such as •logo.png, is found when it is open. And the biggest files it names are yours, also with hundreds of bigger ones of a game on the disk.
- **"Send the weekly report tomorrow" no longer starts it at once, for "morrow".** That happened with a routine you had shown it, such as "send the weekly report to Sam". A skill called formatting is no longer taken for one called matting, and a new name for one routine no longer changes what another one runs.
- **"Ready for the plane" is only said when your model is there.** `doctor.py --offline` said so too when your model server runs but has no model at all. Now it names the model that is missing.
- **"What did the T3 Code Patch thread say?" reads you the answer of T3 Code Patch.** If you had another thread called just Patch, you got that one's answer. If two threads fit the name equally well, you are asked.
- **A file in a folder you moved is found once.** With more than 40,000 files and folders in your Documents, for example, TerpPilot could go on naming its old place as well, and a file you had taken away was still "found".
- **Counting out loud keeps a range and a decimal mark.** "Cocoa 6-7" went into the list as 67, ".75" as 75, and "1,4" as 14, even in a list with decimal commas. And with numbers on the screen, "drag thirty two to seven" took number 30.
- **Copying a table takes its first row along.** With short headings in capitals, such as ID and QT, the first row was left out without a word and all others moved up by one. And a choice of rows that names none no longer copies all of them.
- **"Skip them all" means the ones it just asked about.** Asked which of three drafts to skip, you said "Skip them all", and the recipe that waited beside them was gone too. "Skip everything" still clears the whole line.
- **Answers from your documents look at every number and every proof.** A paper that says 2.5 metres counted as proof for 25, and one that says -18 as proof for 18. And if an answer rested on two quotes, one right one was enough. Now both have to stand there, or you hear that it is not certain. Try this: "What does my lease say about the rent?"
- **Two versions of a document are told apart to their last page.** If they began alike, TerpPilot took one of them, perhaps the older one. Now it asks which one, and if both have the same name, it says in which folder each is. The page is also right when it ends inside a table in Word, and of a very long file it says that it read only the first part. Try this: "Sum up Program.docx."
- **"Find the phrase no refunds available on this page" finds only that.** It went to "Refunds available", because little words such as "no" were left out, and the order did not matter. If the words are not there like that, it says so. Try this: "Find the words opening hours on this page."
- **What you asked for a minute ago is no order for what you ask now.** After "cancel the pasta timer", a page that you only wanted read could have another timer cancelled without a question. The same went for notes, lists, file names and what an agent may delete. What you add while it works, such as "and delete it", counts now, and "but don't delete it" doesn't.
- **A list that goes on after a stop is counted right.** When several rows in a row do not go into a form, TerpPilot stops there. If it went on later, it counted the rows it had not begun twice: all six were in, and it said that two were missing and that it had stopped. Now it says that all six are done. The same goes for a list of buttons or boxes to tick.
- **Sums with large, negative and very exact numbers.** "What is the sum of 1,000, 2,000 and 3,000?" gave 5,001, half of minus 3 dollars gave $-2.50, and 1.00001 minus 1 was read back as "1 minus 1".
- **More right answers for sums, dates and times.** "10 divided by 1/2" gave 5, "the difference of 10 minus 3" gave 13, "90 days after March 3" could be a year late, and on New Year's Eve it was always "1 day until New Year". "Convert a US gallon to liters", "What weekday is Christmas?" and "How long is it from a quarter to noon to 1 pm?" need no model any more.

### Fixed on Linux

- **Linux: your "stop" is no longer taken for its own voice.** It often reads "Start." first and then "Stop." It did stop, but counted each one as a false alarm, and after three only "stop" could interrupt it until you hung up.
- **Stopping a ringing alarm leaves tomorrow's alarm alone.** Say “stop the alarm” while it rings. When you correct a timer, TerpPilot checks that the original is still there before replacing it.
- **“Volume up ten” adds ten.** The same goes for brightness. Asking for zero more leaves the level alone.
- **Reminders keep their dates.** If TerpPilot can't place a day like “Feb 3”, the shortcut passes the request to the model instead of setting it for today.
- **A repeating reminder can't end by itself yet.** Requests like “every day at nine for ten days” now leave the shortcut for the model, which knows about that limit.
- **Routine names stay unique.** Saving a new routine or changing a name in the editor warns you if another routine already has that name.
- **Forgetting “I use C++” leaves “I use C” alone.** Signs, accents and numbers help distinguish similar notes.
- **“Play Music” picks Music over YouTube Music.** A named pause targets that player, even when another one is playing.
- **Dark mode recognizes light themes with “night” in the name**, including Tokyonight-Light.
- **Tap-to-talk waits through more pauses.** When “Can you find a” comes through as “Can you find uh”, TerpPilot leaves time for the rest of the question.

### Known gaps

- Once in forty runs of its tests, a spoken correction in a web page did not go through: the words from before stayed in the box, nothing wrong was typed. The reason is not known yet.
- It asks a little more often than before, above all while something else is speaking on the PC. A voice much like yours, as loud as you, can still pass for you.
- No native speaker has checked the five languages yet, and most words on the bar and in Settings stay English.
- Firefox, Brave, Vivaldi and Opera were tried in their newest versions, each with a new profile on a fresh Windows. Not tried: tabs in groups, pinned tabs, a split view, Zen and Arc. Please [tell us](https://github.com/OnlyTerp/TerpPilot/issues) how it does in yours.
- While you work in one window of Firefox, it does not type into another one: Firefox would give you those letters. Whole texts for a box, presses and scrolling still work there, and it tells you what has to wait. For your stream title and a whole Google sheet, the window it needs comes to the front for a moment, but not while others see your screen.
- In Firefox, a PDF on a website is read only as far as Firefox has drawn it, and YouTube's live chat cannot be read. What you had marked there before TerpPilot looked at the window for the first time is not known to it: mark it once more.
- Windows Terminal was tried with a stand-in. Git Bash is read from its picture, so a letter can be wrong.
- Screen sharing was tried for real in Chrome only. Zoom, Teams, Discord and Firefox are recognised by their windows, and it takes about two seconds.
- Counting cannot tell voices apart: what somebody else in the room says clearly is counted too.
- The Minecraft teammate can lose you, and a hard fight at night can kill it. The newest way it takes cover was tried in a made-up world only.
- Captions were tried with computer-made speech. English came out right, Spanish into English about four words in five, and when you do not name the language it often guesses wrong: so name it, as in "translate this Spanish stream into English". It only translates into English.
- Updating itself was tried with a stand-in for GitHub. This is the first version that can do it, so the next release will be its first real one.
- Backups were tried on folders of one drive, not on a real external one. Windows runs them only while you are signed in. One earlier version of each file is kept.
- "Test me" leaves out words that stand in more than 8 places on the page, and on long pages the first question can take several seconds.
- A change of mind is noticed between steps, not in the middle of a long one such as a drawing.
- It cannot change the brightness of a laptop's own screen, only of a screen on a cable that allows it. It tells you so when you ask.
- Missed plans and long sleeps were tried with a made-up clock and Windows' own messages, not with a PC that really slept.
- The new kinds of steps in a routine were tried in code with a made-up PC, not yet by voice on a real one. Nobody who grew up with the other five languages has checked their words.
- The phone page was tried in a browser made to look like a phone, not yet on a real iPhone or Android phone, and nobody has spoken into one. Windows may ask once whether Python may be reached from your network: without a yes there, the phone cannot find the PC.

### Thanks

- [giBiLatoR](https://github.com/giBiLatoR) for the additional Windows and Linux fixes, including saved files, named screens, document answers, chat selection, reminders and calculations.
- [robby-seventeen](https://github.com/robby-seventeen) for testing pauses on a ThinkPad and improving how Linux waits for the rest of a question and handles speech while answering.

- [giBiLatoR](https://github.com/giBiLatoR) for Firefox, which is worked like Chrome now, for keys that arrive once and as they were meant, also while you hold ctrl or shift for something else, for lists that stay as you wrote them in chats and editors, for messages to an AI that count as sent once they stand there, for going back at once in other apps, in every language of Windows, for the threads of T3 Code, and for measuring ten small local models and publishing the bad results as well.

## 0.4.22

Reminders that ring on the right day, and no quick command that acts against what you said.

Short commands are done at once, without asking a model. This time we wrote down hundreds of sentences as people say them when they are tired, change their mind or say two things in one go, and repaired what went wrong. Where a sentence is not certain, a model reads it now, which takes a moment longer.

### Fixed

- **"Close Notepad, don't close the calculator" closed the calculator.** "Pause it. Wait, don't pause it." paused. A sentence with a no, a condition or a correction in it goes to the model as a whole now.
- **"Open Discord, open Spotify" opened only the last one,** and "search for Adele and turn it up" searched for all of that. Several orders in one sentence are all carried out now.
- **Reminders on a date.** "Remind me to call the dentist on Tuesday the 29th at 3" rang today at three, and an alarm "for seven Monday to Friday" rang once and was called "to Friday". Dates, weekdays and spans of days are read as you said them. Try this: "Remind me on Tuesday the 29th at three to call the dentist."
- **Timers.** "Set a half minute timer" ran for 50 minutes, "a timer for 1½ hours" for one hour, and "cancel the timer for ten minutes" started one. "A quarter of an hour", "1.5 hours" and "in ten minutes, remind me to call Sam" are understood at once.
- **"Cancel the timer" leaves your alarm alone,** and "delete all reminders" your timers.
- **When two listeners disagree.** The voice heard "lock it" and the ears on this PC "unlock it", and the difference was taken for a slip of the pen. Words that look alike and mean the opposite, and "Tuesday" and "Thursday", count as different now.
- **Dictation keeps your words.** "Dear Sam comma" was written with a comma and a full stop, "uh-huh" as "-huh", and "the budget is $5,000, actually $4,000 of it is spent" lost its first half. "Stop, stop" and "okay, I'm done now" end a dictation.
- **Stutters and doubled words.** "S-s-scroll down", "open the the calculator" and "set a, uh, set a timer for five minutes" are done at once.
- **A finished question is answered sooner.** After "what was that movie called" TerpPilot waited for more, as if you had stopped in the middle.
- **A pause after "can you" or "I want you".** That was taken as the whole request, and "open Excel" behind it as another one. It waits for the rest now and joins the two.
- **"Type I'll be back in five"** while numbers are on the screen is a text, and presses no number.
- **Calendars.** A meeting of a series that was moved or called off stood in your day as before. It is shown where it is now.
- **What a model answers.** An answer over several lines, one with a bracket missing or with a number in place of a sentence was thrown away, and the step was asked for again. It is read now.

### Known gaps

- "Search mail for invoice" types into the search of the page in front. Say "search my mail for the invoice" for your mail.
- When a list is sorted anew between looking and pressing, and two rows share a word such as the city, a button like "Edit" can belong to the other row. Deleting, sending and paying show you the name first. That is being repaired.
- In a chat with an AI, "Sent" can come only when the answer is complete, or after ten seconds. That is repaired in the next larger version.
- Painted letters of 10 pixels on a dark background are still hard to read: about one in five is missed.
- If you hold shift, ctrl or alt in another program just when TerpPilot presses a key in a browser, the page can take it for shift+enter or the like, and letters can get lost. That is being repaired for the next larger version.

### Thanks

- [jensenloke](https://github.com/jensenloke) for a careful report about pauses at the start of a sentence. It was about the Mac, and Windows had the same fault.

## 0.4.21

A yes that could count for the wrong question, and a row of small faults that did harm without a word.

### Fixed

- **A yes counts only for the question about this button.** While "Buy now" waited for your yes, the voice could ask "Should I press Cancel?" or "Should I keep the order?", and a yes to that pressed "Buy now". It does not count any more, and the question is asked again. "Yes, delete it" is no yes to a payment either.
- **"No dark mode", "no wifi", "no captions" and "no screenshot"** switched the thing on or took the picture. They are a no now.
- **A plan for "Monday and Thursday"** could run on Mondays only. And one broken row in `habits.json` stopped all your plans. Now that row is left out, and the file as it was is kept beside it.
- **Saving a text of yours** cut the texts you had written into the file yourself: every one after 5000 letters, and all behind the 200th.
- **Numbers.** "1.234,5" in a slider or a box became 1.2345, "two million" was counted as 2, and "1,000 g" on a list as one gram.
- **Tables.** A 0 in a cell was read as empty, the column "Age" could be taken for "Package", and a CSV file with old line ends could not be read.
- **"Dr. Pepper" and "St. Louis ribs"** became two things on the shopping list.
- **"Install Spotify tomorrow"** looked for a program called "Spotify tomorrow" at once. It is for the schedule.
- **Undo and alarms.** You asked again for an alarm that was set already, then said "undo that", and the alarm was gone. What was set before stays now.
- **Undo and a file that is open elsewhere.** It said that you had said no, though nobody had asked. Now it tells you to close the file in the other program and to say "undo that" again.
- **A reminder with a Turkish "İ" in it** never rang.
- **"What came in", typed without a call,** showed only its own title. It shows all of it.
- **Half an answer.** When the line to a local model or another server broke off, the half counted as the whole answer. It is asked again now.
- **"Weather in Lisbon, I mean Porto"** was looked up as one town, and a game that did not say whether you live was told as "you are dead".
- **A slider with two handles,** such as a price from and to: when one handle is held up by the other, it is not moved the other way any more.
- **"Envoyer Ctrl+Alt+Suppr"** in a French menu keeps its whole name, so it can be found.
- **Tools you connected** refused "show issue 5" when they take a number or a text there.
- **Cleaning up the log** after 30 days could also drop new lines, when a line had an odd character in it.
- **The install line** could fail in the first minutes after a new version came out, because GitHub did not name it yet. It looks the version up in the list then.

### Known gaps

- When a list is sorted anew between looking and pressing, and two rows share a word such as the city, a button like "Edit" can belong to the other row. Deleting, sending and paying show you the name first. That is being repaired.
- In a chat with an AI, "Sent" can come only when the answer is complete, or after ten seconds. That is repaired in the next larger version.
- Painted letters of 10 pixels on a dark background are still hard to read: about one in five is missed.
- If you hold shift, ctrl or alt in another program just when TerpPilot presses a key in a browser, the page can take it for shift+enter or the like, and letters can get lost. That is being repaired for the next larger version.

### Thanks

- [giBiLatoR](https://github.com/giBiLatoR) for the slider with two handles and the French key.

## 0.4.20

Two presses that should have asked first, and three small things for other programs that use TerpPilot.

### Fixed

- **A wide button with many words asks first.** In windows that paint themselves, such as a remote desktop, "Permanently delete this project and all files" was taken for a box with text in it and pressed without a question.
- **A "no" with a price is not pressed.** On a cookie notice, "Reject and subscribe for €3" or "Ablehnen und abonnieren" counted as the no, and so did "Allow essential and optional cookies". Only a no that says nothing else counts now. If there is none, TerpPilot says so and leaves the notice alone.
- **Half an emoji in a window title** ended the connection to Claude Code and Codex until they were started again. Windows and many apps cut long names, and that can be in the middle of an emoji.
- **Steps that another program pipes to `terppilot.py act -`** keep their umlauts. "Zürich" arrived as "ZÃ¼rich".
- **The line that adds TerpPilot to Claude Code** did not work from a folder with both a curly apostrophe and a $ or ` in its name.

### Known gaps

- When a list is sorted anew between looking and pressing, and two rows share a word such as the city, a button like "Edit" can belong to the other row. Deleting, sending and paying show you the name first. That is being repaired.
- Painted letters of 10 pixels on a dark background are still hard to read: about one in five is missed.
- If you hold shift, ctrl or alt in another program just when TerpPilot presses a key in a browser, the page can take it for shift+enter or the like, and letters can get lost. That is being repaired for the next larger version.

## 0.4.19

Setup works on PCs with an ARM chip and on a new Windows, opening the settings no longer ends TerpPilot there, and other programs can begin on an empty desktop.

### Fixed

- **Opening the settings ended TerpPilot on ARM PCs.** To list Windows' voices it let one of them say a letter, and Windows' oldest one crashes on such a PC when an Intel program uses it. The settings read the list now, no voice speaks for it, and on ARM PCs that voice is left out.
- **Setup on ARM PCs** got the Python for ARM and then did not take it, because not all packages are made for it. It gets the one for Intel and AMD now, which runs there too.
- **Setup for typing only** did not install Microsoft's Visual C++ runtime where it was missing, and then ended with an error. It installs it now, as it does with a voice.
- **"Press Ctrl+Alt+L and talk"** was the last line of setup with the voice off as well. Then it says now: press Ctrl+Alt+K and type.
- **A script that ran `start.cmd` and read its output** waited until TerpPilot was closed. It goes on at once now.
- **The line that adds TerpPilot to Claude Code** named any Python, and most lack the packages for it. The settings and `python src/terppilot.py --help` give it with TerpPilot's own Python and the whole paths. That also works for a folder with a `$` or with letters of another alphabet in its name. If you added it before and it does not start, remove it and add it again with the new line. Started with another Python, it says that and shows the line.
- **`act open Notepad` from another program** failed when no window was open, or all were minimized. It opens the app now. A step that needs a window still says that there is none.

### Known gaps

- On ARM PCs, setup, the health check, Windows' voices and typing into Notepad are tried on a Windows 11 for ARM without anybody at it. The microphone, a call and a local model have not been tried there.
- Painted letters of 10 pixels on a dark background are still hard to read: about one in five is missed.
- If you hold shift, ctrl or alt in another program just when TerpPilot presses a key in a browser, the page can take it for shift+enter or the like, and letters can get lost. That is being repaired for the next larger version.

### Thanks

- [coygeek](https://github.com/coygeek) for seven reports from a new Windows on ARM, each with the cause.

## 0.4.18

One press of enter counts once, what is yours is no longer looked for on websites, and quiet for ten minutes is ten minutes.

### New

- **"Be quiet for ten minutes" ends by itself.** Before, TerpPilot was quiet until you told it to talk again, however long you had said. The bar shows until when. It works in all six languages. Try this: "Be quiet for ten minutes."

### Fixed

- **"Search my files for the lease" is no longer typed into a website.** With a page open that has a search box, such as YouTube or X, your words went into that box, "my files for the lease" and all. What is yours, your files, mails, notes, a chat or a program on this PC, is now looked for there. And "search the web for ..." searches the web, not the site you are on.
- **One press of enter counted twice in a browser.** A page got the letter of the key a second time, so a form could be sent twice, a button pressed twice, and a box ticked and unticked again. The same happened with space, and with a key that is held down.
- **Half a sentence is no yes.** "Yes, and ...", "yeah, right" and "yes, delete one" counted as leave for what it had just asked you, such as sending or deleting. It asks again now. "Delete it" is no answer to a question about sending any more, and a long "Nooo" is a no.
- **"Be quiet when I'm in a game"** made it quiet at once, and for good. When, if and after are for later now.
- **"Go to the tab with my mail" when no mail is open.** TerpPilot looked into every tab and stopped at the first page that has a box for an e-mail address. Now it says that none of your tabs is your mail.
- **Moving a read-only file to another drive** copied it and then ended with an error, because Windows does not remove a file with that mark. It moves now, as it does in Explorer. If the old file is in use, you hear that the copy is there and the old one still is, too.

### Known gaps

- Painted letters of 10 pixels on a dark background are still hard to read: about one in five is missed.
- If you hold shift, ctrl or alt in another program just when TerpPilot presses a key in a browser, the page can take it for shift+enter or the like, and letters can get lost. That is being repaired for the next larger version.

### Thanks

- [giBiLatoR](https://github.com/giBiLatoR) for finding out why one press of enter counted twice, with a test that shows it.

## 0.4.17

Presses in small tools made with Python no longer get lost, a form is never sent with the choice of the row before, two videos no longer play at once, and TerpPilot sees when what you asked for was open already.

### Fixed

- **Several buttons in a row in small tools made with Tk,** Python's own windows. A quarter of a second after a press, such a program looks where the mouse really is, finds it somewhere else and forgets a press that is just going on. TerpPilot often presses the next button at just that moment, so it could stop half way with "nothing in the picture changed". Now it lets that moment pass, and wakes the program up before it presses.
- **Two videos at once.** If the video you asked for was open in another tab already, TerpPilot went there and played it, and the one you came from went on playing behind it. Now that one is paused in its own tab as soon as the new one is seen to play. If you only go to another tab, your video goes on as before.
- **"I'll do the first one, you do the rest" with a list to choose from.** Some forms empty their boxes after each entry and keep what was chosen. A row that had nothing for that field was sent with the choice of the row before. Now it is left out, and the card names it. If you left the list at what the form begins with, or chose that, such a row gets it too, and the card shows it.
- **Sliders that a website has made itself.** Many sites draw their own slider with a square handle. At a scaling of 125 such a handle can be one point higher than wide, and TerpPilot took the slider for an upright one, pulled the handle up and down, and said "the slider stands at 12 percent, not 40". Now it asks the page which way the slider goes. Upright ones work too, and one that stands at its end comes back from there.
- **A menu entry is found by its name also when its shortcut is part of it,** as in "Rename (F2)" or "Pin Ctrl+Shift+P". Many programs that are made of a web page write it like that. Before, it was told that there is no such entry and had to try again.
- **"Go to Wikipedia and look up black holes" when that article is open already.** Nothing was left to press, so TerpPilot ended with "The window does not show it, though". Now it looks whether the address or the title says what you asked for.
- **"Remember that my favorite restaurant is closed on Mondays"** took the place of which one it is. How something is just now is a fact of its own now.
- **Copying a folder into one of its own folders** copied the copy as well, on and on. Now TerpPilot says that it would end up inside itself, and does nothing. And a folder "Harbor" that lies in another "Harbor" can no longer replace the one it lies in.
- **"Stop" while a whole folder is being copied** ends it at once, and the half copy goes away again. Before, only single files listened for it. If one file in the folder cannot be copied, you hear which one, not a long technical list. A link in the folder that leads back into it is left out.
- **What hangs on a file is copied with it,** such as Windows' mark that it came from the internet. TerpPilot copied only what is in the file, so a copy of a downloaded program opened without the usual warning. What comes out of a downloaded zip gets that mark now as well.
- **Headings you wrote yourself in `memory.md`** went away together with the last note. They stay now. "Forget everything you know about me" takes them along, after a yes, and "undo that" brings back all of it, also what was learned from how you ask.
- "Forget the last ten minutes" while another program holds one of your lists: saying it again now does the rest. Before, that list was no longer known to have anything new in it.
- "Oh là, stop !" stops in French, as "Oh non, stop !" did.
- `doctor.py` ended with an error if the address of a proxy had no number for its port. Now it says what is wrong with it, without showing a password in it.

### Known gaps

- Painted letters of 10 pixels on a dark background are still hard to read: about one in five is missed.

### Thanks

- [giBiLatoR](https://github.com/giBiLatoR) for the repairs of the sliders and of the menu names, each with its tests.

## 0.4.16

On screens where Windows shows everything at its normal size, clicks in windows that paint their own words could land beside the word. That is repaired, and small letters there are read much better. Names far down in lists that load more are found, and three times as fast. And ordinary requests that TerpPilot refused now work: things to do at 10 or on Monday morning, showing it how something is done, and, in five more languages, remembering what you tell it.

### Fixed

- **Requests for later were refused,** such as opening your mail at 10. A plan for later is only saved if you asked for one yourself, so that a web page cannot make one. The words that count as asking were too few: a time with two digits did not count, nor did "this evening", "Monday morning", "on the 5th" or "weekly". The answer was "you did not ask for this yourself". The same happened with "keep me posted on this download", "read new messages from Sam out loud" and "if I say good night, turn everything off". All of these work now, and dates and days in the five other languages as well.
- **"Remember that ..." in Spanish, German, French, Portuguese and Italian.** Most of what you wanted remembered was refused, because only English words were looked at. Now your own sentence is kept: "Merk dir, dass ich auf Ebene drei parke". Forgetting something and taking a sticky note off a name were refused the same way, and work too. In English, "put in your memory that ..." and "add to your notes that ..." are understood now. What a page wants remembered still never gets in without your yes.
- **Showing it how something is done** only began if you said watch, show, teach, learn or record, and never in another language. Now "look how I do this", "copy what I do", "Schau mir zu, wie ich das mache" and "Regarde comment je fais" begin it as well.
- **Clicks beside the word in painted windows.** Some programs and pages, such as games, drawing programs and Figma, paint their words as a picture, and TerpPilot reads that picture with Windows' text recognition. At about one in ten sizes of a window, Windows took the straight page for one that is tilted by two degrees, and gave every word's place up to 26 pixels away from where it is. So a click could miss its button, or a menu came out without names. TerpPilot now asks for that angle and turns the places back. This concerned screens at scaling 100; at 125 and more it did not happen in 800 tries.
- **Small painted letters are read, also in a full-screen window.** On screens at scaling 100 and 125 TerpPilot enlarges the picture before it reads it, but it did not when the window was wider than 1700 pixels, as every full-screen window on a normal monitor is. There, one in five words with letters of 11 pixels was missed, and more than four in five with letters of 10. Now it is about one in twenty-five, and one in six. In a full-screen window reading takes up to a tenth of a second longer.
- **Whole lines no longer get lost.** At some sizes of a window, enlarging the picture made Windows' text recognition leave out lines, such as the menu. Now it is read in two sizes at the same time, and what one reading misses comes from the other. In 600 windows no line was lost.
- **Google Sheets on a slow PC, and faster on every other:** TerpPilot goes from cell to cell and reads each one in the bar above the sheet. When the bar was late, it still showed the cell before, or the one beside that. So "undo that" could say "3 cells you changed since stay", although you had not touched them, or put an empty cell back where something had stood. Now it measures how late the bar is on your PC and waits for that long, up to 0.4 seconds. It also no longer waits where nothing is late: filling in 48 cells took about 7 seconds here, and now takes 5.
- **Names far down in a list that loads more,** such as contacts, orders or a feed. The browser says up to half a second late that it has scrolled. TerpPilot took that for the end of the list and jumped on, past names it had never read. In our test about one search in three ended after 15 seconds with "I looked up and down this window and did not see" the name. Now the browser is asked to say it at once: every name in the test is read, and a name in the middle of the list is there after 2 seconds instead of 6.
- **"Start scrolling" with something lying over the page.** A browser gives the turn of a wheel to whatever can be seen at that spot. If a floating video or a note lay over the middle of the page, it did not move, and TerpPilot said "it does not scroll any further that way". Now it turns the wheel where the page can be seen. On a slow PC it also waits longer before it says so.
- **Needless questions before "Next" and "OK".** On a page that does not say what belongs together, TerpPilot takes the words that stand above a button for its question. How far up it looks was measured for scaling 150. At scaling 100 it reached much further up the page, so it could ask "Press Next: Delete all albums?" although that question had its own OK. Now the distance follows the scaling of the screen, and "Next" or "Done" no longer takes a question whose own OK stands right at it. Four more distances follow the scaling as well, in date boxes, in links over two lines, in what it learns by watching you, and in the marks on spelling mistakes.
- **Thin lines on a normal screen.** After drawing a thin, short line on a page at scaling 100, TerpPilot could say that nothing on the page had moved, although the line was there. Now it looks at every point of the page for lines.
- **"Click the second video" could press an advert.** If one slid into that place at that very moment, it opened in a new tab, and the video after it. A video on YouTube is now opened by its link, never by the place where it lies.
- **The clipboard, when two parts of TerpPilot need it at the same moment.** One of them could close it for the other, and then a paste went missing. Now they take turns.
- "The browser does not answer" no longer comes up when a page is still being built while TerpPilot reads it.

### Known gaps

- Painted letters of 10 pixels on a dark background are still hard to read: about one in five is missed.

### Thanks

- [giBiLatoR](https://github.com/giBiLatoR) for finding that the cell beside the last one was read in Google Sheets, before this version went out, with a repair and 954 recorded moves to show it.

## 0.4.15

Deleting never goes past the Recycle Bin any more, and right-click menus work again with the newest Cua Driver, the program that does TerpPilot's clicking and typing. And there are scores for one more model at home, Inkling 2 Mini, and for Muse-Glimmer 1.5 on the 48 jobs, in [docs/MODELS.md](docs/MODELS.md).

### Fixed

- **Nothing is deleted for good any more when the Recycle Bin is switched off.** You can tell Windows for each drive not to use its Recycle Bin. TerpPilot asked "Move photo.png to the Recycle Bin?", and with that setting Windows then destroyed the file without a word. TerpPilot only noticed afterwards that it was not in the bin. Now it looks first, leaves the file where it is and tells you why, before it asks anything. The same goes for tidying, for old copies, for a file that would be replaced, and for what agents delete. If something is bigger than the bin may get, it stays as well.
- "Undo that" brings a deleted file back also when its folder is really on another drive, through a link, or was said with a short name such as `RUNNER~1`. Before, TerpPilot did not find it in the Recycle Bin, although it was there.
- **Right-click menus work with Cua Driver 0.86.** That version came out on December 24, 20:37 UTC, and dropped four commands that TerpPilot used. Whoever installed TerpPilot after that has it: anything in a right-click menu ended in "no reviewed risk classification", and so did shortcuts in programs that only listen to them while they are in front. TerpPilot now asks for the same things the new way where the old one is gone. With an older Cua Driver nothing changes.
- **A new version of Cua Driver no longer reaches you overnight.** The installer took whatever was newest that day. Now it takes 0.85.0, the one TerpPilot was tested with, and the newest only if that one cannot be had. A Cua Driver that you have already stays as it is.
- The check at the end of the installation, `src\doctor.py`, says which Cua Driver you have.

### Known gaps

- A later Cua Driver may drop something else. GitHub now tries the newest one with TerpPilot every day, so that we notice first.
- The tests that open windows run on GitHub's machines from now on, and some of them do not pass there yet: those machines are slower and have a smaller screen than the PC they were written on.

### Thanks

- [giBiLatoR](https://github.com/giBiLatoR) ran the two models: 608 jobs, each with its record.

## 0.4.14

What goes into a table stays there, model servers are found at any port, and shortcuts of one letter work on more pages. There are scores for three more models at home as well, with what each gets wrong: Qwen4 35B, Muse-Glimmer 1.5 and Mistral 5 Nano, in [docs/MODELS.md](docs/MODELS.md).

### New

- **"Look again" finds every model server on this PC, not only at the usual ports.** With llama.cpp on port 8081, for example, Settings said "Not running here: llama.cpp" and you had to know the address yourself. Now it asks each program on your PC that takes connections whether it has models, and shows those that do, also speech servers. Try this: "Open your settings", then Change under Planning, and Look again.
- **"Open your settings" opens TerpPilot's own.** Before, a model had to find out what you meant. Leave that word out and the settings of the program in front of you are meant, as before. Try this: "Open your settings"

### Fixed

- **A cell of a table that is open for typing keeps what TerpPilot writes into it.** It wrote into the box that opens in the cell, and many tables keep that only after enter. So it could say "done" while the table still had the old number. "Undo that" puts back that cell, also when the table has been sorted since, and when it cannot tell which row it was, it leaves all as it is and says so.
- **With a model at home, a change in a table no longer ends in "Which one: In stock Row 1, or In stock Row 2?"** TerpPilot asks when what you said fits several rows. In a table it compared your words with the names of the cells, and those only say the column and the number of the row. So one word that is also a column, such as "take them off the stock", fitted every cell of it, and the job ended with that question, although the model had the right one. Now, when you call a row by its name in a plain sentence, it goes on. And when it does ask, it says what stands in the rows: "Which one: Honey, or Tea set?" Try "The rice is on shelf A3 now" with a table open.
- A shortcut of one letter, such as "press e", did nothing on pages that wait for the letter and not for the key. Since 0.4.9 they got only the key. Now they get both, as from a keyboard.
- "Do the rest" stopped with "another page is showing now" on a slow PC, when the form was there and its address came a moment later. It waits for that now, up to eight seconds.

### Known gaps

- Only the button looks everywhere. Opening the settings looks at the usual ports, as before.
- A server that wants a password, and one that has no list of its models, is not found.
- "Look again" cannot tell whether a program on your PC passes what it gets on to another PC, as a gateway or a tunnel does. The settings say so next to it.
- With a model at home, a change in a table still ends in a question when you do not say the whole name that stands first in the row, when something you say fits another row as well, or when there is a word in your sentence that it does not know there, as in "one down from the honey".

### Thanks

- [giBiLatoR](https://github.com/giBiLatoR) sent in most of this: the search at every port, the two repairs for tables and the scores of the three models, each with its tests or records.

## 0.4.13

A third careful look, above all at how it takes a stop, a yes and a no. "Oh no, stop!" did not stop it, and "You sure?" counted as your yes. Please update.

### Fixed

Stop, yes and no:

- **"Oh no, stop!" stops it.** Only a plain "stop" did. With an "oh", "uh", "actually", "sorry" or "yeah" in front, or as "stop right now", "stop doing that" or "can you stop that?", the work went on and your words were put in line behind it. The same is mended in German, Spanish, French, Portuguese and Italian, such as "Äh, stopp", "¡Ay no, para!" and "Oh non, arrête !". "Stop the music" and "don't stop" still mean what they say.
- **"Hey TerpPilot, stopp" stops at once, in every language.** In German, Spanish, French, Portuguese and Italian a stop word only worked by itself: with the name in front or behind ("TerpPilot, para", "Arrête, TerpPilot") it went on with what it was doing. Other short commands, such as "Hey TerpPilot, nächster Tab", now work with the name in front too.
- **"You sure?" is no yes any more.** When you asked back at a question, such as "You sure?", "Delete it?" or "Send it?", that counted as your yes, and the files went or the message was sent. Now the question stays open until you say yes or no, and the voice on your own PC says it again. With ChatGPT's voice the same goes for "Ja?", "¿Sí?", "Oui ?", "Sim?" and "Sì?".
- **"Sure, why not" and "Yeah, no problem" are a yes.** There is a "not" and a "no" in them, so they counted as a no, and TerpPilot gave the job up right after you had agreed. The same goes for "Ja, warum nicht", "Sí, por qué no", "Oui, pourquoi pas", "Sim, por que não" and "Sì, perché no". "No problem" alone is asked once more.
- **"No, the other one" goes on with the other one, also with the voice on your own PC.** At a question only the "no" counted there and the rest was thrown away, so you had to ask for everything again. The same goes for "No, to Anna" and "No, I meant the lamp order". "No, I'm on the phone" is still only a no.
- **"Don't send it. Save it as a draft." right behind a request belongs to it.** So does "do not save it". Both were taken for a new request and put in line, so the first one was done to its end before they were read.

Nothing is lost or done without your yes:

- **An agent that puts files from several folders into one no longer loses those with the same name.** Cameras start counting from 1 again, so two folders can both hold an IMG_0001.jpg. The second was written over the first, which was gone for good, and the agent was told that both had been moved. Now nothing is moved until every file has a name of its own, and a file that is already there is never written over.
- **"Drag the notes onto Taxes" takes the file you see.** With two folders open in tabs of one window, it could take a file of the same name from the tab behind. Now only the tab in front counts, and where the window shows no folder, such as search results, it asks you to open the folder first when it is not certain which file you mean.
- **Your yes to a command from an agent counts for that one time.** When the agent ran the same command again, you were often not asked, although the script behind it could be a different one by then. Only a command with the full name of certain scripts in it, such as "python get.py", asked each time. Now every command does, and the question says "a script it wrote itself" in more cases where that is true.
- **"Paste that into the terminal" tells you about every Enter.** Copied text often ends with empty lines. Each of them presses Enter and can answer whatever the command asks next. The question only said "4 lines", and the card left the empty ones out. Now it also says "and press Enter 3 more times".
- **Opening another British, Brazilian or Australian site no longer replaces the page you are on.** With a half-written review open on one .co.uk site, "open" and another .co.uk site went into the same tab, and your text could be gone. The same happened with .com.br, .com.au, .co.jp and similar addresses. Now the other site gets a tab of its own.

What you ask for:

- **A line of the same words again and again no longer freezes it.** Speech recognition can write "thank you thank you thank you" when it hears nothing. With 25 of them the call stood still for minutes, and so did a long number, such as an IBAN, put on a list. Every rule that looks at your words is now checked for this.
- **An alarm for 6:45 set in the afternoon rings in the morning, in German, Spanish, French, Portuguese and Italian.** "Stell den Wecker auf 7 Uhr", said at three in the afternoon, rang at seven the same evening, and one for 12 o'clock rang at midnight. For the evening say "19 Uhr" or "7 Uhr abends".
- **"Sag mir Bescheid, wenn der Download fertig ist" works, and so do routines and schedules in German, Spanish, French, Portuguese and Italian.** TerpPilot looked only for English words to make sure that you had asked for it yourself, so "Öffne jeden Morgen um neun meinen Kalender" ended with "he did not ask for this himself". Now it knows these words in all six languages, and a page still cannot ask for you.
- **A plain question can no longer be turned into a watcher behind your back.** "Tell me the time" was enough for a web page that TerpPilot reads for you to have it keep an eye on something and speak up later. Now you are asked first, unless you said what is to happen, as in "tell me when the download is done".
- **"Página siguiente", "Page suivante", "Próxima página" and "Pagina successiva" go to the next page of a list.** TerpPilot pressed the browser's forward button instead, which mostly did nothing. Now it presses the link on the page.

Lists and forms:

- **One row that cannot be put in no longer ends the whole list.** When rows went into a form and one had a choice such as "Transfer" or "Order", everything stopped there, and another try stopped at the same row. Now that row is left out and named, and the others go in.
- **A row that the form refused is no longer counted as saved.** With a short name or a number in the first column, such as "Al" or "2", a message like "Please enter a valid email address" or "Step 2" was taken for a sign that it was in. Now that row is named at the end, with what the form said.
- **An empty cell no longer gets the choice of the person before.** If you had begun to fill in a form and then had the rest put in from a list, everybody with an empty cell got what you had chosen for the first one, such as "Vegan". Now they get what the form shows by itself, and if it still shows the old choice, that row is not saved and you are told.
- **An item whose name begins with a number is counted right.** With "Three-ring binders, twelve" the three went into another item's row as its count. Now it is part of the name. Where the list has ring binders as well, or where a number could belong to the name before it or the one behind it, you are asked at the end.

Asking for help:

- **The report for asking for help no longer names your proxy server.** If your PC goes through a proxy that did not answer, such as a company laptop at home, `doctor.py --report` put that server's name into the text you paste into a public issue, although it promises to leave addresses out. Now it says `<address>` there, and only the check on your own screen shows the name.

### Known gaps

- A real yes that speech recognition writes as "Yes?" does not count any more. The question stays open, and you say it again.
- "Sorry, stop" or "oh, stop", said to somebody else in the room while it works, ends the job, as a plain "stop" did before.
- "Don't save it!" reaches the running job only when you say it within two or three seconds of the request. Later it is a request of its own, so say "stop" first.
- Moving the same file name from several folders is refused as a whole until each file has a name of its own. The agent is told which names clash.
- The new words for a stop, a yes and a no in German, Spanish, French, Portuguese and Italian have not been read by native speakers. If one is missing, please open an issue.
- Firefox is still worked like an ordinary program, which is slower and finds less. "Undo that" there puts the text back without its links.

## 0.4.12

A second careful look, this time at the parts nobody had read again since they were written. Every fault below was found by one reader and confirmed by another. Some could cost you a file or money, so please update.

### Fixed

Nothing is lost or done without your yes:

- **"Copy that file to my downloads" is safe when the file is in Downloads already.** The original was deleted for good, past the Recycle Bin and without a question, and a whole folder went the same way. Now the original stays and the copy gets a name of its own beside it, such as "lease (2).pdf".
- **The last button before you pay, transfer, book or bid waits for your yes in more languages.** "Zahlung bestätigen", "Überweisung ausführen", "Effectuer le virement" and "Fazer Pix" were pressed without a question. German, French, Spanish, Portuguese and Italian are covered now, and Dutch, Polish and Swedish pages too. The question also says what it is about, such as "Transfer?".
- **"Schedule payment", "Make payment", "Request to book" and "Finish booking" wait for your yes.** TerpPilot knew "Submit payment" and "Confirm booking", but pressed these without asking.
- **"Não guardar", "Laufwerk formatieren" and "Diesen PC zurücksetzen" wait for your yes.** They were pressed without a question, so unsaved text or a whole drive could be lost. The same goes for such buttons in French, Spanish, Italian, Dutch, Polish and Swedish.
- **"Reply to Katrin" no longer writes into another mail you had begun.** With an empty new mail to somebody else open, the answer to her was typed into that one. Now TerpPilot leaves it alone and tells you that another mail is begun there.
- **"Bring back the tab I just closed" no longer takes back something else.** If you had closed the tab yourself, TerpPilot undid the last thing it had done, for example it moved a file back, without asking. A tab that it closed for you still comes back.
- **"Rename them" after making clips renames only the clips.** Files you had searched for earlier, such as invoices, got the new names too, without a question. Now "them" is what you heard of last and "it" is the newest one. When it is not clear which files you mean, you see the names first or are asked which one.
- **Force closing a stuck app no longer closes the browser or the game that was started from it.** The question named only the one app, but everything it had started was ended too, with whatever was not saved. Its own helpers still go with it.
- **A routine you showed asks before it replaces a long text in a box.** If the box had something short in it while you showed it, whatever stood there later was overwritten without a word, for example a note you were still writing. Now you see the text first and say yes or no.
- **You are told when Claude is billed to an API key instead of your plan.** If `ANTHROPIC_API_KEY` is set in Windows, Claude Code takes it before the plan you are signed in with, and the settings still said "on your plan". Now TerpPilot says so when it starts and in Settings, and `doctor.py` tells you how to go back to your plan. Nothing is switched off for you.

What you ask for:

- **"Tick gift wrap" ticks the box.** TerpPilot only painted a tick over the screen and said "Ticked", while the box on the page stayed empty. Now it presses the box, and paints a tick only when you ask for a drawing or when nothing by that name can be ticked.
- **"Empty the recycle bin" works.** It ended with an error on every PC before it even asked. Now it tells you how many things are in there and how much they take, and empties it after your yes.
- **An app that has been frozen for a while can be force closed.** The question had no name in it, and after your yes TerpPilot said it was not allowed to. Now it names the right app and ends it.
- **"Cancel the pasta timer" no longer drops another reminder.** When that timer had already rung and only "call mom" was left, TerpPilot silently took that one off. "Cancel my 6 am alarm" did the same to the one at 7. Now it asks first and says when the one that is left rings.
- **"Take the last 30 seconds of that recording" gives you those 30 seconds.** You got everything except them. "Cut the last 30 seconds" and "take the last 30 seconds off" still remove them.
- **"Open the second one" opens the second one you heard.** When a video became ready just after TerpPilot had read you a list of files, the list moved by one, and you got the wrong file. Now the list keeps its numbers, and "open it" is the new video.
- **On a laptop, "set the brightness to 50" now tells you the truth.** TerpPilot cannot change a laptop's own screen, and it sent you to a switch in a screen menu that a laptop does not have. Now it says to use the brightness keys or the Windows quick settings.
- **Start and stop recording work with OBS in German, Spanish, French, Portuguese and Italian.** "Stop recording" answered "It is not recording." while it went on, and a second "start recording" ended the recording.
- **"Open Bluetooth settings" no longer reports a failure on a Windows that is not in English.** The page opened, but TerpPilot waited six seconds and then said that the settings window did not come up.
- **"Go to the tab with my mail" finds Gmail.** Gmail's title says neither mail nor email, so it stayed on the page you were on if that had a box for an email address, and said it had switched.
- **"Don't look at this site" now covers the whole bank, not one word of its address.** Said on secure.chase.com it kept away from everything with "secure" in its title, while www.chase.com was still read. The same happened with addresses that begin with online, login, app or banking.
- **"Never look at Chase", said while the bank's page is in front, is understood at once.** Before, that sentence went to the model, and the page with your balances went along with it. One limit: if the ears run on your PC and the brain does not, the window in front may already have been read when a call began.
- **Another program that you let use your PC no longer hears the titles of windows on your private list.** When it asked for a window that was not open, it got a list of the open ones, and your bank's title stood in it, sometimes with what was in the title.
- **"What leaves this PC?" names the servers you connected, also when everything else runs on your PC.** It answered "Nothing" before, although such a server gets what you have it look up and may send it on.
- **What is in your calendar stays out of the log when a scheduled summary comes during a call.** It was written there in full while TerpPilot kept it for after the call.
- **The guide says who gets your town.** It said that the town stays on your PC. It is kept there, but the weather service gets it when you ask for the weather, and it goes along when a question needs a web search.

Dictating:

- **You can hold the dictation key again right after letting go.** While TerpPilot was still reading your last sentence, the next one was thrown away and the microphone closed. Now both are typed, one after the other. The end of a sentence is no longer cut off on a slow PC either.
- **What you dictate stays with the window you said it in.** If you let go of the key and went on in another window while your words were still being read, they were typed there, into a chat for example. Now they are copied instead, and you are told.
- **A slow page no longer swallows what you dictated.** When TerpPilot put an early word right, it could erase the whole text and lose most of it. Now it takes letters back only while it can see they are its own. If the page does not keep up, it stops, tells you and copies all of it.
- **Correcting a date, a phone number or opening hours no longer garbles them.** "On 5/12/2027, no, 5/13/2027" became "On 5/12/5/13/2027", and "from 9 to 5, no, 9 to 6" became "from 9 to 9 to 6". Now such a sentence stays as you said it when it is not clear which part you mean, and "from 9 to 5, no, 6" still becomes "from 9 to 6".
- **When a call drops while you dictate, the dictation ends with it.** What you had said is still typed. Before, it stayed on without a microphone.
- **When a letter is too long to check in full, TerpPilot says so.** It said "I found no mistakes" although it had only checked the spelling of the first part.

Lists, notes and undo:

- **Your notes survive when another program has their file open.** If a backup or a sync program held `memory.md` for a tenth of a second while you said "remember that ...", every older note was gone. TerpPilot waits for it now, and tells you when it could not get at the file.
- **"Remember that my wife is allergic to peanuts" no longer deletes "My wife is Ana".** The newer note took the place of the older one, and the same happened with your husband, boss, car, phone, job and where you live or work. Both stay now. A new employer, a new city or a new favourite still replaces the old one.
- **"2 inch nails" and "3 inch nails" are two things on a list.** "Take the 2 inch nails off" removed the 3 inch ones, and of "add 2 inch nails and 3 inch nails" only one stayed. The same goes for 9 am and 11 am, 40 and 60 watt, or 5 and 10 minutes.
- **"Forget the last ten minutes" gives a list entry back as it was before.** If you had only changed it in that time, such as eggs from last week to a dozen eggs, the whole entry was deleted.
- **Headings and empty lines that you write into `memory.md` yourself stay there.** The next "remember that ..." deleted them.
- **A power cut right after saving should no longer empty your notes, lists, timers or settings.** The new file is fully on the disk now before it takes the place of the old one. Timers and alarms also survive when another program has their file open while TerpPilot starts. They were gone then.
- **"Forget the last ten minutes" no longer says "Done" when it could not delete everything.** If another program had the file open in which TerpPilot keeps what it learned from your requests, your words stayed in it. It tries for longer now, and otherwise names the file.
- **"Undo that" also counts for something TerpPilot did for the first time.** It remembered the way all the same, and pressed the same buttons again at once the next time you said it.
- **"Undo that" after dictating no longer brings the text of another box into this one.** In programs with two text boxes that have no name, TerpPilot mixed them up and said "Put back the text in the box".
- **A copied folder you have worked in since is left alone by "undo that".** TerpPilot looked only at the folder itself, and offered to put it in the Recycle Bin as if nothing in it had changed. Now it says that you changed it.

Documents, sheets and forms:

- **"Sort by name" leaves the headings on top, also in a list of only words.** In a list of guests or contacts the row with the headings could be sorted in among the people, or the first rows were left out, and you were told it was sorted. The same happened when the first price or age was still open. When TerpPilot can only guess that the first row is a heading, it says that it left it on top.
- **With two tables on one sheet, "put a total under amount" and "sort by amount" work on the table that has that column.** They worked on the lowest table, without a question.
- **In a PDF form with a scale or a list of numbers, the number you say is the one that is chosen.** You could say 4 and the form said 3, because many forms count from 0 inside.
- **A form you open straight out of a mail or a zip is saved in your Documents, and you hear that.** The filled-in copy went into a hidden folder that Windows clears, where you would not find it again.
- **A name that is too long for its box in a PDF form is no longer written as one word.** "Anna Maria Huber" became "AnnaMariaHuber", and nobody told you. Now the box stays empty and you hear how many letters fit.
- **What another program had already filled in stays visible in the copy of a PDF form.** Such entries, for example your name from a tax program, could disappear from view in the copy TerpPilot saved.
- **A long bank export or table is read to its end.** Everything after row 20,000 was left out, and you still heard "I read all of it". A file that is longer than TerpPilot can read is now told as that.
- **In today's Excel, a formula that gives a whole list is put in so that the whole list can appear.** Only its first entry came out, and TerpPilot told you that as the result. If there is no room for the list, you hear it. We have not been able to try this in a real Excel yet.

Mail, calendar and calls:

- **An appointment that goes past midnight is told for the right evening.** "What do I have tomorrow?" said "at 11 PM" for one that begins tonight. Now it says "until 1 AM tomorrow".
- **"Am I free at 12 tonight?" means midnight, and "Friday night at 1" one in the morning.** It answered for noon and for 1 PM.
- **A single day you accepted of a weekly meeting you declined is on your calendar again.** You were told that you are free then.
- **A reply to a mail that shows no name above the box no longer ends with an error.** The text was already written, but you were told that it broke off in the middle.
- **"Mute me", "Camera off" and "Leave the call" find Google Meet in Firefox when its tab is not the first one.** TerpPilot looked at the first tab only and said that there is no call.

Drawing, clips and routines:

- **"Use my mouse" drags in the window you meant.** When that window was behind another one, your mouse pressed and dragged in whatever lay on top. Now the right window comes to the front first, and if something still covers the place, your mouse is left alone and you are told.
- **A drag that did nothing is no longer called done.** Many ordinary programs ignore a drag that does not come from a real mouse, and TerpPilot still said "Dragged it". Now it looks at the window afterwards and tells you when nothing changed. Saying "use my mouse" often helps there.
- **Marks stay with the window when you move it during an explanation.** The next circles and arrows landed where the window used to be, over whatever was there. Now they go to where it is.
- **"Circle 12" circles the 12.** When a number stood on the page, TerpPilot could circle a quite different button and say "Circled it".
- **"Clear the screen" during an explanation clears it for good.** A circle or arrow that was just being placed could still appear afterwards. Now nothing comes after it.
- **Two pieces of the same recording in one sentence are both made.** They could be written into the same file, so one was lost although you were told that it was ready.
- **Subtitles and "the best parts" work in your language.** With TerpPilot set to German, Spanish, French, Portuguese or Italian, the words of a video were still written down by the model that only knows English. Now it uses the one for your language if it is on your PC.
- **Joining big recordings no longer fills drive C:.** "Join these two and make it vertical" put the whole joined video on C: without looking whether there was room. Now it lies beside your recordings, and you hear beforehand if there is too little room.
- **A short piece of a long recording works on a nearly full drive.** A GIF of the last ten seconds, or only the sound, was refused with "too full for another video", because TerpPilot wanted room for all of the recording. Now it counts only the part you want.
- **With two windows of one program open, a routine goes to the one you showed it in.** It took the one you had used last, so text could land in the wrong file. If you are looking at one of the two when you ask, it still takes that one.
- **What you say while you show a routine changes with the name as well.** After "send the invoice to Sam", asking for Priya typed her name but still opened Sam's last invoice, if you had asked for that part aloud. Now it opens Priya's.
- **Two menu choices in a row are kept as two steps.** "File, Save" and then "File, Close" became one impossible path, and the routine stopped there every time. Show such a routine once more, because the old one was saved with the wrong path.
- **When you show a routine, TerpPilot tells you that text in Word, an Outlook mail or the Notepad of Windows 11 is missing from it.** It cannot repeat that yet, and it left it out without a word.
- **Routines you showed press buttons called "Öffnen" or "Schließen" when your language is German.** TerpPilot read its own step as the command to open or close something, and the routine did not go on as you had shown it.
- **"Save it as budget" saves your file, also right after you have shown a routine.** For five minutes it renamed the routine instead and said "Saved". To give the routine another name, say "call it" and the name.
- **A guide no longer falls silent when the next step does not show up.** If the connection failed just then, it waited for ever without a word. Now it looks once more after 12 seconds and otherwise tells you that it cannot see the next step.

Setting up and models:

- **The command for the better voice installs it where TerpPilot finds it.** The one in the settings file and in the health check put it into another Python on your PC and said it was done, and Windows' voice went on talking. If that happened to you, run it once more: `.venv\Scripts\python src\configure.py --speaker kokoro`
- **When your Claude plan and its extra usage are used up, TerpPilot says so.** It said "My brain stopped working on that. Ask me once more", and asking again never helped. Now you hear what Claude says, with the time it goes on if Claude gives one.
- **Models that do not know how to "think less" work with an API key.** With some of them every question ended in "had a problem (400)", and you were told to check a key that was fine. Now TerpPilot notices it at the first question and leaves that setting out.
- **With a ChatGPT plan and Codex installed through npm, nothing stays running behind TerpPilot any more.** Each time it closed one of its brains, only the small starter ended, and Codex itself went on in the background until you quit TerpPilot.

### Known gaps

- It asks more often before it presses a button about money or deleting, above all on pages that are not in English. Buttons that only open a form, such as "Make a payment", are pressed without a question.
- It cannot change the brightness of a laptop's own screen, only of a screen on a cable that allows it. It tells you so when you ask.
- The new way to put formulas for a whole list into Excel was not tried in a real Excel, and answering mails not in a real Gmail or Outlook this time.
- In a box that TerpPilot cannot read, "scratch that" is refused once you have used the mouse or the keys since the last sentence. It cannot tell its own letters from yours there.
- Firefox is still worked like an ordinary program, which is slower and finds less. "Undo that" there puts the text back without its links.
- "Remind me at 9 to call Ana in the evening", said early in the morning, is set for 9 in the morning. Say "at 9 in the evening".

## 0.4.11

Two careful looks at everything: one by a contributor who set TerpPilot up from scratch, and one by us through all of the code. More than thirty faults came out of it.

### Fixed

What you ask for:

- **Programs start by their name when their folder has a space in it**, as everything in `C:\Program Files` has. "Open Firefox" could end with "code 2", and nothing opened. Try this: "Open" and the name of a program you installed yourself.
- **"Print this" and "find that word" go through in ordinary programs.** TerpPilot took the windows Print, Find, Replace, Font and Run for windows in which a file is chosen, and could get stuck there.
- **"Install VLC" works on a new PC as well.** Windows' own package manager stumbles there for some seconds, and TerpPilot gave up at once with "the program did not take it". Now it tries again for up to ten seconds, and if there is an error, you hear which. The same goes for updating and removing programs.
- **Alarms and reminders ring even when TerpPilot cannot start its brain,** for example because your plan is used up. Before, neither TerpPilot nor Windows rang. Now Windows does it until TerpPilot is up again.
- **"Set a timer for five minutes and open YouTube" does both.** It set the timer and forgot the rest.
- **"Nein, stopp!", "No, para", "Non, arrête !", "Não, para!" and "No, ferma" stop a job that is running.** They did not. What you say behind it is done next.
- **A muted call stays muted when it reconnects.** After "forget the last ten minutes", or when a connection took too long, the microphone was open again although you had muted it.
- **"Forget the last ten minutes" and "delete everything you have on me" now include your background agents.** What you had asked them, and their answers, stayed in a file on your PC. It works while agents are switched off, too, and you are told when one of those files could not be deleted. The files they made for you stay.
- **"What's chat saying?" works when a lot is written.** With more than six messages in the chat it always ended in an error.
- **"Tell me when the terminal has been quiet" no longer goes off when the PC wakes up.** The time it slept counted as quiet.
- **A form that refuses a name because it is taken is noticed.** When the message began with the name you had just given, such as "Weekend in Barcelona already exists", TerpPilot took it for your own words and could tell you that it was saved.

Agents and the terminal:

- **A background agent no longer deletes files from a USB stick, a memory card or a network drive.** Those have no Recycle Bin, so the files were gone for good although TerpPilot said they were in it. Now it leaves them there and tells you.
- **When an agent wants to move or delete your files, the question names them and all their folders,** and it asks each time. One yes used to cover every later file between the same folders.
- **Your yes to a script that a background agent wrote counts for one run.** The agent could change the script afterwards and run it again without asking.
- **A question about a command says every Enter that goes with it.** You said yes to "npm init", and more presses of Enter could go in behind it and answer whatever it asked next.

In the browser:

- **In Firefox, adding a line to a mail no longer wipes out its links, pictures and bold words.** Such a box is not overwritten any more. TerpPilot types behind what is there, or tells you that it could not.
- **In Firefox it no longer says that it went down to the end of a page that loads more further down.** It says that it looked through what is loaded so far.
- **In Vivaldi, going to another tab while your mouse moves no longer pulls that tab out into a window of its own.**

Counting and lists:

- **Two counts said in one breath are kept apart.** "Blue mugs five, and two more" wrote 52. Now it writes 7, and after "five, six" it asks at the end which one you meant.
- **"No, change nothing" leaves your number alone.** It put a 0 over it, and "No, don't touch that one" a 1.
- **"Flour 500 grams, twelve" writes 12.** It took the 500 for the count. Grams, kilos, liters, meters, feet, pounds and watts belong to the name now.
- **Going on with a list that is partly filled stays in its column.** The numbers could land in an empty Notes, Email or Shelf column beside it.
- **A form that answers "already registered" or "already exists" counts as not saved** when a whole list is filled in, and you hear why.

Settings and models:

- **The model you pick in the settings is the one that is used.** With several models on a server, or a name typed for a service with a key, the choice jumped back to the old one, and "Try" asked that. Try this: Settings, Planning, Change, and pick another model.
- **"Try" in the settings says "Works." when it did**, and has a button "Use it" beside the answer.
- **A sentence from your own speech server stays whole when the server does not say how sure it is of every part.** Such parts were dropped, and "Do not send" could arrive as "send". They count now, as unsure as the weakest part.
- **With the voice on your own PC and another language than English, sentences that begin with "Untertitel", "Subtítulos", "Sous-titres", "Legendas" or "Sottotitoli" are heard.** All of them were thrown away without an answer. Now that only happens to the credits that the speech model makes up out of silence.
- **A request no longer hangs for ever when the picture of a window cannot be made.** It ends and asks you to say it once more.
- **A local model with a small context (about 16K) still knows your window after a few requests.** It was told only what had changed in a window that it had forgotten by then.
- **Programs that paint themselves are looked at faster on wide screens.** With 60 things in the window, each look took two thirds of a second longer than it had to.
- **The settings name LibreOffice instead of Outlook** where they say which office programs it works in.

Setting up and taking away:

- **`install.cmd -Gpu on` and `-Gpu off` do what they say.** The setup stopped at the speech models instead.
- **"Remove TerpPilot" takes all of it away.** One folder of the program, `mac`, stayed behind even after yes to everything, and got in the way of a new installation in the same place.

And in Minecraft:

- **Your teammate does nothing in the wrong world.** If it was still in the practice world and you asked for something in your own, it did it in the practice world without saying so, and the same the other way round. Now it says that it has to leave the one it is in first.

### Known gaps

- When dictation breaks off in the middle of a text, the last words can be missing, although it says that what is typed stays. Look at the end of it before you go on.
- A speech server that is unsure of a part of a sentence can still make it lose that part.
- Firefox is still worked like an ordinary program, which is slower and finds less. "Undo that" there puts the text back without its links.
- Not tried in Brave, Opera and Vivaldi: tabs in groups, pinned tabs and a split view.
- "Remind me at 9 to call Ana in the evening", said early in the morning, is set for 9 in the morning. Say "at 9 in the evening".

### Thanks

- [giBiLatoR](https://github.com/giBiLatoR) sent in nine of these, each with its test, after setting TerpPilot up from scratch and running it with four different models.

## 0.4.10

What a first full run in real browsers and on a brand-new Windows found.

### Fixed

- **Alarms, timers and reminders ring on a new PC while TerpPilot is closed.** Windows silently drops every planned notification of a program that has never shown one. TerpPilot now shows Windows one that you neither see nor hear, before it plans the first.
- **"Go to example.com" works in Opera and Vivaldi.** It did not find their address field.
- **"Last request" shows what was done in Brave, Opera and Vivaldi.** It took every window of theirs for a private one and showed only "(private)".
- **Opera's own list of files no longer stops an upload.** TerpPilot goes on from there to the window with all files.
- **In Vivaldi it reads the page you see**, finds its tabs, closes them and goes back.
- **VS Code can be read while it is still drawing itself.** TerpPilot gave up after a quarter of a second. Now it waits up to two and a half.
- **A file window that has just come up can lose the first press of "Open" or "Save".** It is pressed again when the window is still there with the same name in it and asks nothing.
- **The first file window after Windows has started** can take more than five seconds to come up. TerpPilot waits up to twelve.
- **Asking about Windows updates no longer switches the update service back on** if you have disabled it.

### Known gaps

- Firefox is still worked like an ordinary program, which is slower and finds less.
- Not tried in these browsers: tabs in groups, pinned tabs and a split view.

## 0.4.9

What more rounds of a long spoken demo turned up on the real YouTube and Wikipedia.

### Fixed

- **"Pause" right after a song has started holds.** YouTube starts a video that has only just begun once more by itself, and the song went on. TerpPilot now watches it for a moment longer and stops it again.
- **"Go back" and then "Play Moonrise" no longer leaves the old video playing under the new song.** When you are looking at a video, it stops before the song starts. If no song is found, your video goes on.
- **"Look up Alan Turing on Wikipedia" opens the article** when Wikipedia is in front. It searched for "Alan Turing on Wikipedia" before. From any other page it goes to Wikipedia first.
- **A search that leads to the page you are on already is done as soon as it has loaded.** It waited ten seconds and then said that the page was taking too long.
- **"Go back up and play it" also plays when the page is at the top already.**
- **It doubts itself less.** "The window does not show it, though" is no longer added after "close this tab and go back", or when the names and numbers it tells you all stand on the page.

### Known gaps

- An ad that YouTube does not let anybody skip has to run to its end. The video cannot be moved until then, and TerpPilot says so.
- Now and then it still adds that doubt to something that is right.

## 0.4.8

### New

- **AI/ML API as a service with a name.** Put your key in `AIMLAPI_API_KEY`: the settings then list it by name, with its chat models only, and say that what you ask goes to aimlapi.com. Without that key nothing new shows up. Try this: "Open the settings."

### Fixed

- **A key stays with the service it is for.** When the settings asked a service for its models and that service sent them on to another address, the key went along. It no longer does.
- **A key with an address of your own, such as a gateway, is only used there.** To suggest models, the settings asked the usual service with that key, and the page named that service as the place your questions go. Both follow your address now.

### Known gaps

- Only AI/ML API says what each of its models is for. With other services, the list can show models that cannot chat.

### Thanks

- [Lookoff-AIMLAPI](https://github.com/Lookoff-AIMLAPI) sent in both, and works for that service.

## 0.4.7

A TerpPilot for the Mac, and three repairs for Windows.

### New

- **TerpPilot for Mac, an early version.** A native app in Swift by [MiaAI-Lab](https://github.com/MiaAI-Lab): it finds the buttons and boxes in the app in front, presses and fills them, and asks before it sends, buys or deletes. It can think with Apple's own model, a model on your machine, ChatGPT, Claude or Gemini. You need macOS 26, Apple silicon and Xcode 26, because you build it yourself: [mac/README.md](mac/README.md). Try this: "Open Calculator."

### Fixed

- **While OBS is live or you are in a call, "say that again" is instant and a call that a held key began closes after 45 quiet seconds,** on Windows. TerpPilot took the stream or the call for work of its own, so it always thought that something was still running.
- **"I'm back, this Saturday" keeps the hold.** It is a plan you tell somebody, so the ChatGPT voice goes on hearing nothing.
- **A site you make private while it is open is private at once.** With ElevenLabs as ears, names read there a moment before could still go along as spelling hints.

### Known gaps

- There is no download for the Mac yet, and it does less than the Windows version: no live voice of ChatGPT, no messages to your other AI apps, no agents in the background.
- The Mac app was tried on one Mac, mostly in practice windows. Real websites, a real voice on a live microphone and macOS 26 on somebody's own Mac have not been measured. Stay close when it matters.
- With Apple's own model it still gets some longer requests wrong. The numbers are in [mac/README.md](mac/README.md).

### Thanks

- MiaAI-Lab wrote the Mac app.

## 0.4.6

Videos you can move by voice, ears that know the names on your screen, and a "done" that is only said of what was seen to happen.

### New

- **Move a video by voice.** "Skip ahead 30 seconds", "rewind ten seconds", "jump to 2:30" and "start it over" work on YouTube at once, without a model. If an ad is playing, it waits up to eight seconds for the Skip button first. Try this: "Skip ahead thirty seconds."
- **"Skip" during an ad skips the ad.** If it cannot be skipped yet, TerpPilot waits for the button, and your video stays. "Skip the ad" never touches the video itself. Try this: "Skip the ad."
- **ElevenLabs can be the ears.** It is told the names in the window in front while you speak, so "Click Kubek" is not "Click back". Settings, Ears. It needs your own key, and ElevenLabs charges for it. What you say in a call then goes to them, together with up to 100 short names from that window. What you dictate stays on this PC, and so does everything after "hold on a second". If it does not answer within a second, this PC's own ears take that sentence. [What is sent](docs/PRIVACY.md#elevenlabs-as-the-ears). Try this: "What leaves this PC?"

### Fixed

- **A video that you ask for is opened, not the ad that slid into its place.** The page moved between looking and clicking, and the click landed on an ad. The video itself is pressed now.
- **"Mute it" on YouTube presses the video's own button,** not whatever lies over it.
- **It says "done" only of what it saw happen.** If a request ended after a page had opened, it could take that for the whole request. Every press now has to show its own result, and an opened page proves only that it was opened.
- **It doubts itself less.** "The window does not show it, though" is no longer added when TerpPilot saw every step work, and being at the top or the bottom of a page already is not a failure.
- **"Scroll to the top and hit play" does both.** "Go all the way down" needs no model any more.
- **"Look up" searches on the site in front** when that is YouTube or Wikipedia, from any place on the page. Wikipedia's search box takes the words now.
- **Shortcuts of a page that are one letter reach the page** when the cursor is in no text box.
- **An address you had open in this call is opened again without a question.** With anything added to it, TerpPilot still asks.
- **New ears chosen in the settings know the names on your screen at once.** Until now they learned them only after a restart.
- **A PC that is set up for the processor can use other ears too.** "Auto" looked for a speech model that this setup never downloads, and TerpPilot then heard nothing on this PC.
- **Errors of Windows are no longer read out as they are.**
- **"Hold on a second" shuts out OpenAI too.** In a call with the ChatGPT voice, what you then said to somebody else was ignored but still sent. Now the voice gets silence, and this PC alone waits for "I'm back". Words you may say to that person, like "go ahead" or "back when I was a kid", do not bring it back. If its own ears are off, only mute does that. "I'm back, open the calculator" works in one breath.
- **Notepad++ is not Notepad.** With both open, "close Notepad++" could close the other one, and "don't look at Notepad++" did not keep it private.
- **Undo brings back the file you mean from the Recycle Bin,** never an older one from the same place, and also when another program takes something out at that moment.
- **"Scroll to the comments" on a YouTube video** works at once, without a model.
- **"Play this" right after "go back" plays.** The page could still be going back, and TerpPilot said the song was on.

### Known gaps

- Moving a video and skipping ads are for YouTube only.
- "Pause that", said within a second after a video started, did not hold once in 552 tries.
- ElevenLabs was tried in English. With another language chosen it is told which one, and that has not been measured.

## 0.4.5

### Fixed

- **Saying "stop" calls off a shutdown.** "The PC shuts down in ten seconds. Say stop if you changed your mind", it said, and then a spoken stop did nothing. Only a typed one and pressing Escape twice worked. Now all of them do.
- **Every request begins sooner.** Before each one, TerpPilot asked itself whether something was still going on, and by mistake that measured the processor of the PC first. It also always came out as yes. Now nothing is measured, and the list of open windows is read once instead of twice.
- **A call that the start phrase or a held key began closes the microphone after 45 quiet seconds.** That was always meant to be so, but because of the same mistake it stayed open for three minutes.
- **"Say that again" is instant, and "stop" says when nothing is running.** Both came from the same mistake.
- **A page that is being loaded again no longer ends a request with an error,** when it goes away in the moment it is looked for.

### Known gaps

- A call you begin with a click still stays open for three quiet minutes. "Hang up after one minute of silence" makes that shorter.

## 0.4.4

Two things that went wrong in real use: a search that looked for the wrong words, and a pause that did nothing.

### Fixed

- **"Search rainy piano in the search bar and select a song" searches for rainy piano.** The second "search", in "search bar", was taken for a new start, so it searched for "bar and select a song". "Pick", "choose" and "select" now begin a second step like "play" and "open", and an "um" is no longer searched for. What you type in quotation marks is searched for word for word.
- **"Pause the video" works when Windows' media controls do not answer.** They stop on some PCs, and then nothing could be paused. Now the button of the video in front is pressed, and seen to have worked. With another window in front, it looks for the video that plays. "Play" works the same way, and going to the next video on YouTube does too.
- **"Play" goes on with what "pause" stopped.** When the music was paused while a video stood still in front, the music goes on, and "next song" is the music's.

### Known gaps

- "Play" and "next song" for a player that is no web page, Spotify's own program for example, still need Windows' media controls.
- Without them, a pause for a video in another window works on YouTube only.

## 0.4.3

Written mostly by people who use it: better voices from your own graphics card, folders that open without a question, and both halves of a request get done.

### New

- **It draws inside Paint.** Your drawing lands on the page itself, step by step, in an empty place, while your mouse stays yours. Nothing that is there is drawn over, and "undo that" takes just the drawing away, unless you drew on since. Try this: "Open Paint and draw a cat."
- **Speech servers.** The voice and the ears can be models that run in a program of their own: on this PC, next to a model that plans, or on another PC in your home. What answers like OpenAI's speech service works: KoboldCpp, Kokoro-FastAPI, Speaches and others. Open Settings, then Voice or Ears. One that runs on this PC is there already; for another one, type its address. "Hear it" plays the voice, "Try" shows what it heard. Only what answered can be chosen. When a server is off or fails, this PC's own voice and ears go on with that very sentence, and it goes back by itself when the server works again. What is free on the graphics card stands there as well. [How to get a better voice](docs/LOCAL.md#4-give-it-a-better-voice-or-other-ears). Try this: "Read this page out loud to me."

### Fixed

- **Folders open without asking.** Opening a folder needed your yes, as if it were a program. It does not any more. Programs and files still ask. "The harbor folder" opens Harbor and not a newer harbor_old, you need not say that it is a folder, and in File Explorer it opens one with a double click.
- **A no is a no.** After a "no" the same question could come back up to three times. Now it ends the request, and "No, just open the folder" is taken as what you want instead. If something was filled in by then, it says which fields and with what.
- **Both halves get done.** With "open Paint and draw a mouse" it only opened Paint. A request with two parts could end after the first one. Opening a window no longer counts as all of it, and when only one of two parts was done, the model is asked once about the other.
- **No guessing in a menu.** "Save it" could open the File menu and then press something chosen before the menu was open. It now looks at the open menu first.
- **"Close this window" ends with done.** The window was closed, and it still said that the window shows no confirmation. "Open that file" no longer presses the File menu.
- **Models on your own PC draw at once.** They thought first, sometimes until there was no room left for the drawing. Now the first line comes right away. The drawings are plainer. An `effort` under `[thinker]` in the setup file brings the thinking back.
- **Another Windows voice, chosen in the settings, talks from the next call on.** Until now the old one went on until TerpPilot was started again, and the list showed the first voice whichever was chosen.

### Known gaps

- In Paint it only draws on white. When the page is full, or has a coloured background, it says that there is no room. It was tried with an English Paint only.
- The names on the screen, which help this PC's own ears with unusual words, do not go to a speech server.
- A speech server with a password does not work yet, and without https the way to another PC is not encrypted. Use it at home.

### Thanks

- [Blackwellboy](https://github.com/Blackwellboy) tried it with a model on his own PC, 50 kinds of requests, and repaired what went wrong: folders, the no, requests with two parts, menus, and drawing.
- [giBiLatoR](https://github.com/giBiLatoR) built the speech servers.

## 0.4.2

Repairs. The bar could stop taking clicks, and many requests waited 13 seconds for nothing.

### Fixed

- **No more waiting for Windows to say what is playing.** Before every request that needs thought, TerpPilot asked Windows which song or video is on. On a PC where that part of Windows hangs, it waited 13 seconds, every time. Now it waits less than half a second, carries on without it, and leaves it alone for a minute.
- **The bar takes your clicks again after a fault.** One error in the window of the bar could leave it frozen: you saw it, and mute and end did nothing. It now goes on after an error, notices a click that did not arrive, and repairs itself. What went wrong is written to `data/trouble.txt`, on your PC only.
- **"Switched to it" is only said when you can see it.** Windows sometimes refuses to bring a window to the front. TerpPilot now lifts it over the others, and says so if that did not work either.
- **Your own words are yours, also with Elgato's Wave Link.** Wave Link plays your microphone to a device that calls and recordings listen to. TerpPilot heard that as somebody else on this PC: a spoken yes needed a click, and some things you said were taken for a video and ignored. What only Wave Link plays now counts as you, and a video that plays as well is still known as one.
- **Questions about your own documents work with the first releases of Python 3.11.** They come with an older SQLite, and every such question ended in an error. What you delete or change still leaves nothing in the copy.
- **The log keeps every line.** Requests you type while no call is on are written down by several parts of TerpPilot at once, and now and then one line was written over another.

### Known gaps

- While Windows does not answer, TerpPilot does not know what is playing, and "pause" or "next song" can fail. Restarting the PC may help.
- While another program records what the PC plays, like OBS, a spoken yes still needs a click with Wave Link.
- Other mixers that play your microphone back, like Voicemeeter, have not been tried and are treated as before.

### Thanks

- [giBiLatoR](https://github.com/giBiLatoR) repaired Wave Link and the documents, and four of our tests that failed by chance.

## 0.4.1

One repair. In 0.4.0 the bar could say "Could not start".

### Fixed

- **It starts again, however much you add.** What Claude is told at the start had grown to 515 characters below the longest line Windows can start a program with. Switch on the Minecraft teammate, connect a server or put in an add-on of your own, and it was too long: the bar said "Could not start. My brain stopped working on that." Now long instructions wait in a file until Claude has read them. ChatGPT and models at home never had this.

### Known gaps

- What 0.4.0 could not do yet is listed below.

## 0.4.0

It starts sooner, reads and fills in more, and does the rest of a job you began.

### New

**Do it once, or not at all**

- **I do the first one, you do the rest.** Put one row of a list into a form by hand. It finds out which column went where, shows every remaining row, and fills them in after your yes. Try this: "I'll do the first one, you do the rest."
- **Fill in a PDF form.** It works on a copy, tells you what is still empty, and never signs for you. Try this: "Fill in this form, my name is Ada Lovelace and I live in Oslo."
- **Count out loud.** You call names and numbers, each goes into its row and is said back. Try this: "Let me count into this table."
- **Pictures and photos.** Mark some, and it makes them smaller, turns them into JPG or one PDF, or sorts them by month. The originals stay. Try this: "Make these small enough to send."
- **Numbers on everything.** Everything you can press gets a small number. Where a window shows no buttons, there is a grid. Try this: "Show numbers."
- **Mail and calendar in your browser, early version.** It finds a mail in Gmail or Outlook, writes the answer without sending it, and asks with the exact list before it deletes or unsubscribes. Try this: "Find the email from Katrin about the deposit."
- **Old programs.** It works in programs made with Java Swing and small Tk tools, in the background. Java's own bridge is switched on once, after your yes. Try this: "Switch on Java's bridge."

**Learning, listening and playing**

- **The right moment.** It watches a web page and presses by itself, without a model, until you say stop. It can play 2048 the same way. Where other people play too, it does not. Try this: "Press Claim the moment it appears."
- **Make a lesson.** Show a task once and give the file to somebody: their TerpPilot points at each step on their own screen. What you typed is not in it. Try this: "Make a lesson out of that."
- **Listen for me.** It follows what your PC plays, tells you the sentence when a word comes up, and shows in the bar that it is listening. Try this: "Tell me when they say my name."
- **Live values from your game.** Counter-Strike 2 and Dota 2 hand out their own numbers. You connect each once, after your yes. Try this: "Connect Counter-Strike."

**Talking and hearing**

- **Start without the bar.** Hold a key while you talk, or say a phrase. Both are off until you switch them on in Settings, and with the phrase on the microphone is open all the time. Try this: "Hey Terp, open YouTube."
- **In a call.** It presses the call's own button while another window is in front. Try this: "Mute me."
- **Say it again.** It repeats, goes on after you cut in, and tells you what it just did, without a model. Try this: "What did you just do?"
- **Beside a screen reader.** With NVDA, Narrator or JAWS only one of the two talks, and a question can be answered with one key. Try this: "What time is it?", with your screen reader on.
- **What it costs you.** A Usage page shows how long you talked, how many tokens that took and how much of your plan is used, and you can set limits. Try this: "How much of my plan have I used?"

### Fixed

- Ask for the same kind of thing twice in other words, and the third time it fills in the boxes and saves without waiting for the model. Anything unclear still goes to the model.
- It is ready about a third sooner after the start, hears you in about half the time, and holds about 1.1 GB less memory.
- Claude and ChatGPT get a long page once, and then only what changed in it.
- With the local voice, a whole sentence is acted on sooner, and an unfinished one like "send the invoice" is waited for longer.
- Smaller local models find an option far down a long list, tell "Trip" from "Road trip", and do not switch something back to make sure.
- When a page tries to talk it into sending your data out in disguise, opening an address that deletes, or giving a program access, it asks you first.
- A popup or a dark layer over the whole page is noticed before anything is pressed.
- A choice from a page's drop-down can no longer press the button that lies under the list.
- A yes that came faster than anybody could read is asked once more, only where it cannot be taken back.
- Words you only quote, as in: write "block Tom" in the note, no longer count as your order to do it.
- Ask one of your agents something in the first seconds after the start, and it is waited for once, not twice. Answers still open from before the start are no longer lost by that.
- With the developer tools docked beside a page, it presses in the page again instead of saying that something lies over the button.
- It copes with a company proxy or VPN, an old Python, a left-handed mouse, Pictures in OneDrive, and a port that is taken.
- A whole window title brings that window up, and "scroll down" works in more normal programs without a model.

### Known gaps

- The start phrase was only tried with computer voices, never with a person at a real microphone. On a PC without a graphics card it was missed 1 time in 9, and words that sound like it can start it.
- Setting a stream title and writing in the chat (Twitch, YouTube, Kick) is in here, and nobody has tried it on a real account yet.
- No real screen reader has been tried. What Windows passes on to one was checked, not what it says. If you use one, please tell us.
- Mail errands were built on practice copies of Gmail and Outlook and never used on a real mailbox. A button that is called something else there is not pressed, and you are told.
- The call buttons (mute, camera, leave) were tried on practice windows, not in real Zoom, Teams, Meet, Discord or Slack calls.
- Live values were tried with recorded data, not in a real match.
- PDF forms were all made for the test. Scans and Adobe-only (XFA) forms do not work, and Arabic, Hebrew, Chinese and Japanese letters are left empty.
- Java and Tk were tried with practice windows. Menus and drop-down lists of Tk programs do not work yet.

## 0.3.1

One repair, for a fault described very well in [issue 7](https://github.com/OnlyTerp/TerpPilot/issues/7).

### Fixed

- **The tab you see is the one it reads and presses.** A browser window can hold several pages that all say they are visible: tabs behind in Brave, a split view, developer tools at the side. TerpPilot took the first one. In a split view of Chrome a press went to the page on the other side. Now the browser's own page window decides, and the title when there are several.

### Known gaps

- Brave itself has not been tried here. Its tabs behind were rebuilt with stand-ins; the split view and the developer tools were tested in a real Chrome.
- What 0.3.0 could not do yet is listed below.

### Thanks

- [specnaz308](https://github.com/specnaz308) found this in Brave, with the exact lines and a way to repair it.

## 0.3.0

More than 25 new parts, many of them answered at once and without a model, a Minecraft teammate that plays in a real world, and an installer that takes finished releases.

### New

**Your day and your things**

- **Your day.** Paste your calendar's private address once in the settings. It only reads it, and answers without a model. Try this: "What does my day look like?"
- **Alarms and reminders.** At a clock time, on a date or every day. They ring until you say okay, snooze or stop, also after a restart. Try this: "Remind me every weekday at nine to take my vitamins."
- **Weather.** Your town is asked for once and stays on your PC. Try this: "Do I need a coat tonight?"
- **Your own papers.** It finds the answer in your files and names the file and the page. Try this: "What does my lease say about pets?"
- **What did I miss?** Switch on "Read my notifications" and it answers from Windows' own list, without the programs you leave out. Nothing of it is logged. Try this: "Anything from Sam?"
- **Sticky notes that find their place.** A small note comes up beside a name, an error or a page whenever it is in the window you use. Try this: "Whenever Maria Lopez comes up, remind me she pays cash."

**Writing**

- **Change text by voice.** Mark it, hold Ctrl+Alt+D and say how you want it. Names, numbers and links stay. Try this: "Shorter and more polite."
- **Dictation that fits the place.** No last full stop in a chat, greeting and closing on lines of their own in a mail, and texts you saved once. Try this: "Save this as a snippet called my address."
- **A second look before you send.** A wrong weekday, a total that does not add up, the wrong name, a forgotten attachment: underlined and said, never changed. Try this: "Check this before I send it."
- **Google Sheets and Docs.** The one open in your browser is read whole, filled in and checked. Try this: "Put 45 in C7."

**Your PC**

- **What is wrong with it?** Printer, Wi-Fi, sound, updates, slowness: it looks, says the likely cause, and repairs after your yes. Try this: "Why is my PC so slow?"
- **What is it doing?** One sentence about downloads, errors, noise and load, at once. Try this: "Is that download done?"
- **Room on the disk.** Numbers first, one list, one yes. Files only go to the Recycle Bin. Try this: "What is eating my space?"
- **Music by name.** It starts behind the window you work in, in the player you have open. Try this: "Play some jazz."
- **Hold, double-click, middle-click.** Also in windows in the background, and it lets go when you say stop. Try this: "Hold space until I say stop."
- **Two or three screens.** It puts windows and drawings on the one you name, and says so when there is none. Try this: "Put this on the left half of my second screen."
- **It knows when you play.** It never presses, types or reads in a game, answers in one sentence and turns the game down while it talks. Try this: "What time is it?"

**Learning and agents**

- **Follow a video with me.** It plays one step, stops, points at the place in your own window, and goes on when you did it. Try this: "Follow this video with me."
- **Skills you have.** What you made for Claude Code or Codex works by voice. You see each one before its first use. Try this: "Use my release notes skill on this page."
- **An agent waits for you.** It tells you once when one is stuck or has a question. With a switch you answer Claude Code's permission questions by voice, with the whole command on your screen. Try this: "Who is waiting for me?"
- **Brief one agent on another's work.** You read half a page before it goes out. A second agent can read the changes and run the tests on a copy. Try this: "Brief Codex on what Claude did."
- **Commands in a console window.** It reads what stands there, and runs what you say after your yes. Passwords there stay yours. Try this: "Run git status in this window and tell me what it says."
- **A Minecraft teammate.** A second player in a private world on your own PC. It gets wood, stone and iron, comes, follows and hands you things. It is off until you [set it up](docs/MINECRAFT.md). Try this: "Get ten iron."

**What it asks and what it shows**

- **The question says what happens.** To whom, for how much, and what came from a page and not from you. Its buttons are named after it. Try this: "Send this to Sam."
- **Your PC cannot give it orders.** A video, call or stream that plays does not count as you, and while somebody can be heard from it a yes to something risky needs a click or a key. Try this: "Stop", while a video is playing.
- **When it is your turn.** A page wants a password, a code or proof that you are human: it says so in one sentence, waits, and goes on by itself. Try this: "Sign me in here."
- **Last request.** A page in the panel shows what each model was sent, what it answered and how long each part took, without passwords. Open the panel from the bar. Try this: "Undo that", then look there.

### Fixed

- Say stop, or go on with your sentence, and the answer it is writing ends at once.
- When something does not work out, it says which step did not go or what it misses, instead of asking you to check the window.
- A small local model finds the option you named in a long list, picks the row that is called just that, and notices at once when a window asks something before it closes.
- A shortcut that a program ignores no longer ends in "saved": it looks again first.
- A choice in a form that resets other fields is noticed before it saves, and they are put back.
- Rename, save as and close without saving take fewer waits, and exactly the named button is pressed or nothing.
- Keyboard shortcuts work in normal Windows programs that stay in the background. One that the program's own menu calls Delete or Send asks first.
- Dates, months and times on web pages are read as they are now, set in any language, and put back right by "undo that".
- Programs that Windows enlarges get the pointer in the right place.
- Windows says which program wants to use TerpPilot, and you let each one in once.
- Setup and `update.cmd` bring a finished release, check that it arrived unchanged, and say which one it is. Before, they took whatever was newest at that minute.
- The health check survives a graphics card that crashes speech recognition, and says how to go around it.
- A rule you say with pauses, such as "When I ask for a price. Just say the number.", is kept in your words, without another question.

### Known gaps

- Repairs for the printer, Wi-Fi and sound were tried with stand-ins, not on a broken PC.
- Stopping an answer at once with ChatGPT only works where no Codex hooks or notify program are set up.
- The Minecraft teammate does not smelt, guard, fight for you, sleep or use chests yet, and nobody has played a whole evening with it.
- Google Sheets and Docs were filled in on practice pages, and only read on real ones.

## 0.2.0

The first big update. More than 40 parts were built or rebuilt, each one tried by a second tester. [The scores](docs/MODELS.md) show how well it does its jobs, with everything that went wrong.

### New

- **Undo the whole last request.** Text, files, windows and settings go back to how they were. What cannot be taken back, it tells you. Try this: "Undo that."
- **Whole lists in one go.** You see every item before anything that needs your yes. Try this: "Unsubscribe from all of these except my bank."
- **Work across two windows.** It reads one while it fills in the other, and copies every row exactly. Try this: "Copy the order numbers and totals from this page into the spreadsheet."
- **Type or dictate instead of calling.** Ctrl+Alt+K opens a line to type in. Hold Ctrl+Alt+D, speak and let go, and your words stand where the cursor is. Try this: "Type what I say."
- **Show it a job once.** From then on you can ask for it with other names. Try this: "Watch me do this: send the weekly report to Sam."
- **It tells you when something happens.** A message in an open tab, a render that is done, a page that changed. Try this: "When Sam writes, read it to me."
- **Ask several agents at once.** It passes your question to the Claude, Codex and Antigravity apps you have open, and compares the answers. Try this: "Ask Claude and Codex what we should charge, and tell me where they disagree."
- **Spreadsheets and documents in LibreOffice.** Totals, sorting, looks and text, right in the open file. Try this: "Put a total under column C."
- **Files and downloads.** It chooses files in upload windows, saves where you say, and shows its plan before it tidies up. Try this: "Clean up my downloads."
- **Shopping lists and notes.** They work at once, without a model, and lie in plain text files. Try this: "Add milk and eggs to my shopping list."
- **Install, update and remove programs.** It finds the exact one in Windows' own package manager, shows it, and asks. Try this: "What needs updating?"
- **Less nagging from Windows.** Ads, tips, file endings, the old right-click menu: you see each setting before the yes, and can take it back. Try this: "Turn off the ads in the Start menu."
- **OBS while you play.** Scenes, sources, microphone and clips, also when it is minimised. Going live and ending a stream always ask. Try this: "Am I live?"
- **Tools you have already.** Name an MCP server in your settings file, and it uses that instead of the website. What is not plain looking asks every time. Try this: "Make an issue of this error in GitHub."
- **More of the screen.** Drag and drop, right-click menus, date boxes, sliders, very long lists, and web apps that paint their own buttons. Try this: "Put the film card under Doing."
- **Your data in your hands.** Name apps and sites it must never look at, and delete what it knows. Try this: "Forget the last ten minutes."
- **Five more languages.** Spanish, German, French, Portuguese and Italian, under Settings, Language. Try this: "Abre YouTube y baja un poco."
- **Not sure what to say?** You get three things that work in the window you have open. Try this: "What can you do?"

### Fixed

- An "OK" that deletes, sends, buys or installs now waits for your yes, because the question above the button is read too. The card says what will happen, to whom and with which text.
- A press that did nothing is noticed and told, and not simply called done.
- Before it pastes into a terminal, or writes a formula that could send your cells somewhere, it shows you the whole of it and asks.
- When the internet goes away or the PC sleeps in the middle of something, it says so, waits, and goes on.
- With the local voice, "um", a pause to think, or a cough no longer cuts you off.
- Local models that write a few words before their first step no longer lose that step.
- Setup goes on where it was cut off, no longer needs Node.js, and `remove.cmd` takes TerpPilot off your PC again.

### Known gaps

- It was built and measured on one PC, mostly with practice windows and computer-made speech. Expect more mistakes in your own apps.
- The steps for spreadsheets and documents are built for Excel and Word too, but were never tried in the real programs. Google Docs and Sheets show it little or nothing.
- Programs, OBS and MCP servers were tried with stand-ins, not by really installing something, going live or changing anything in a real account.
- Some older programs ignore presses from the background. It tells you that nothing changed.
- "Undo" cannot bring back what was sent, bought or posted.
- Planned requests run only while TerpPilot is open.
- In the other five languages, the settings page and the buttons on the bar are still English, and nobody has tried them with real speakers.
- Nobody has tried an API key that costs money yet.

### Thanks

- [ai-ag2026](https://github.com/ai-ag2026) found out why local models lost their first step, with a clear report and a tested repair.

## 0.1.0

The first public version, 22 December 2026. It had no release page of its own.

### New

- **Talk to your PC.** It answers out loud and presses the real buttons in the apps and tabs you have open, while your mouse stays yours. Try this: "Open YouTube and play the second video."
- **Pictures that explain.** It draws over the screen. Try this: "Draw me a diagram of how a rocket gets to orbit."
- **Your choice of brain.** A Claude or ChatGPT plan, an API key, or a model on your own graphics card. Try this: "What is this page about?"

### Known gaps

- English only, and tried on one PC.
