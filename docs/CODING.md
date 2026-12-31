# Coding by voice

On from the start: [the loop](#run-it-fix-it-run-it-again) for your own game, site or program, [starting a project](#start-a-project), short reads in [a terminal](#what-asks-first), and [Roblox Studio](#roblox-studio). The rest here is [twelve add-ons](#the-add-ons), off until you switch them on.

## Run it, fix it, run it again

Your own game, site or program is running, or its editor or terminal is in front. Say what is wrong:

- "The jump feels floaty, fix it." "It crashes when I open the shop." "The total is wrong, it says zero."
- "Have Codex look at it." "Tell it to also add a pause key." "Same bug, still there."
- "Is it done yet?" "What did it change?" "Show me before and after."
- "That's worse, go back." "That's better, keep it."
- "Run the game." "Run it again." "Stop the game." "Why did it crash?"

**What happens.** TerpPilot gathers what your coding agent needs: your own words, a picture of the window, the newest error your program printed, the file it names and the folder. The first time in a project you see all of that on one card. After your yes, and until TerpPilot is closed, your own "fix it" or "still crashes" starts the same agent in the same folder without another card; another agent, another command, words that TerpPilot had to work out, and anything about deleting, pushing or publishing ask again. The agent works in that folder, TerpPilot waits, runs the program again and tells you in a sentence what was changed. If it does not even start any more, you hear that instead.

**Which agent.** The one you name. Otherwise the chat that is open in that folder, in Claude Code, Codex, OMP or another app it knows. Otherwise one that is installed and works without a window: Claude Code, Codex, Cursor, Gemini CLI, OpenCode, OMP or Aider. "Use Codex for this project" settles it. One that is started this way may read and change files in that folder; where the agent has a switch for it, it can run no commands, and Codex and Cursor run theirs in their own sandbox. It uses your plan or key there.

**Which command.** For Python the file that runs, `main.py`, `game.py` or `app.py`; for a site the `dev` or `start` script; for Godot the project; also Cargo, Go, .NET, LÖVE, `make run`, `just run` and a plain `index.html`. "The run command is npm run dev" settles that. The first time you see the command and are asked. A page is loaded again, not started twice.

**Going back.** Before the agent starts, TerpPilot copies the files of the project to `data/playtest`, and deletes the copies after a week. "Go back" puts back what the agent changed, removes what it added and returns what it deleted. What you changed yourself since then stays, and it says so. Your Git is only read: no commit, no stash, no reset. Files over 8 MB, files that look like they hold keys, and folders such as `node_modules` are not copied, so they cannot go back.

### Test your own game

Save a small offline game and bring its editor to the front. Try “Play my game and tell me what's broken”, “Can you beat level two?”, “Is it too hard?” or “Try to break the shop”. Check the folder and say yes only for **your own trusted single-player code**. Say “stop”, move the mouse or press a key to take over. TerpPilot stops sending inputs. A command already in Studio or Unity may finish; check Play mode there.

For a Godot 4 GDScript project it starts a separate copy with the editor's engine. For a browser game open its project in your code editor: it needs a standalone `index.html` and local files. It plays in a private, offline Edge or Chrome, not in a signed-in tab. No servers, online games, anti-cheat, external purchases or other players. It checks the project first, but a copy isn't a security sandbox. Don't run downloaded code you don't trust.

It reads controls, tries a route, a loss and a restart, menus, pretend purchases, corners, odd key combinations and standing still. It works best on side-scrollers with named objects and readable labels. It may not see a score drawn only on a canvas, infer unusual controls or reach a later level. A result is an observation, not proof that a jump is impossible or that a game is fun. You get tries, game time and where it died. It only reports faults it saw again on the same inputs.

Say “Show the playtest” for the recording and pictures. In `data/playtest/trial-…/report.json`, each finding has a picture in `first` and `repeat`, the error if there was one, a likely line when available, and `through`: how many recorded steps to play from the start. A step holds the listed keys for that many 60ths of a second. “Replay the playtest” uses that recording on the unchanged project. Within 30 minutes, “Fix what you found” offers the evidence to your coding agent for approval. “Go back” works as above. Old recordings are cleared with old project copies.

Unity's installed editor helper can check two starts and new errors, not control a character. In Roblox Studio, only the unchanged local solo obstacle course TerpPilot built here supports a timed jump test. These checks are narrower than a Godot or browser playthrough.

### Point at your preview

Use a separate Chrome or Edge profile just for development, without sign-ins. For example, start Chrome with `chrome.exe --user-data-dir="%TEMP%\PilotPreview" --remote-debugging-address=127.0.0.1 --remote-debugging-port=9222` from Command Prompt. Other programs on your PC can control that profile while the port is open. Close it when done.

Set `TERPPILOT_PREVIEW_PORT=9222` in the environment you start TerpPilot from. Open your local dev server in that browser. For a hosted preview, also set `TERPPILOT_PREVIEW_ORIGIN` to its exact HTTPS origin (for example `https://preview.example.org`) and `TERPPILOT_PREVIEW_FOLDER` to your local project folder. Only pair your own site. A hosted preview still needs your normal way of updating it; TerpPilot doesn't publish.

Keep one copy of the page open, in front. Name a button (“Make the Join now button bigger”), select its text or point at it, in that order of preference. Try “Why is this list empty?” for local error evidence without sending anything. For changes, check the file and line on the approval card. Your coding agent gets your words, the location, styles, recent errors and a close-up when available. If two places match equally, try another label. Keep the page in front for reload. Say “show me before and after” to compare, or “back” immediately after the fix on the same page to undo. Later, use “go back from the fix”.

For a phone layout, put the preview at phone width first. The comparison uses the size you see. A visible change is not proof that the result is right.

**What an ordinary run cannot do.** It checks that the program starts, that it stays up for a moment, and new errors it prints. For a playthrough, ask to test your game separately. The two pictures are not of the same moment. For a site without a connected preview it loads the page once more in Edge or Chrome without a window, without your sign-ins, and sees only the console errors of that load. An agent in a chat of its own cannot be stopped from here. Projects in WSL, over SSH or in a container are out of reach.

**What was tried.** On 30 December 2026, on a Windows test machine, with four small made-up projects (a pygame game, a Godot game, a site with Node, a Tk program) and twelve planted mistakes: OpenCode with a free model mended all twelve, each after one sentence and one yes, in 22 to 153 seconds until the agent was done. Typed, not spoken. Claude Code, Codex, Cursor and Gemini CLI were only started there without an account, and TerpPilot said that a sign-in is missing. OMP, Aider and a chat in one of the apps were tried with stand-ins or not at all.

## Change a number in the open file

This needs no add-on. With a JSON, Python, Lua, C# or INI file in front in VS Code, say "Set the player speed to 12." Then "No, make that 15." and "Save it." It finds the number by its name, reads the change back and asks when two fit. Nothing is saved until you say so.

## The add-ons

Making a game in Godot, Unity or Unreal? That needs no add-on: [Making games by voice](GODOT.md).

Twelve add-ons for people who write code. All are off until you switch them on. An early version: they were tested against pretend windows and made-up output, and nobody has yet worked with them for a day in real editors and terminals. Speak English to them: other languages were not tried, and `code`, `terminal` and `trace` go by English words. When one does something odd, [open an issue](https://github.com/OnlyTerp/TerpPilot/issues/new/choose).

## Make an app from a wish

Say what you want: “Make me a habit tracker with a streak”, “I need a page for my cat cafe with the opening hours”, “Make a dashboard from the sales.csv in my Downloads.” You need no coding agent and no account besides your brain. If Codex, Claude Code or another agent that works without a window is on your PC, that one writes; otherwise your brain does. It asks at most one question, and only if the answer changes what is built.

One card shows the new folder under **Projects**, who writes, what that one gets, and what runs. After your yes TerpPilot writes the app, starts it on this PC only, tries it at desktop, tablet and phone size, reads its errors and mends what it finds. It looks for cut-off text, hard-to-read colours and sliders off their tracks. “Ready” means that the app opened in your browser, its checks passed on the current files and TerpPilot found evidence for each part of your request. You also hear what was left out or made up, such as an example address.

Then say what should be different: “Bigger buttons”, “Keep it after a reload”, “No, the old colour.” Changes go in right away and are tried again, together with the earlier checks. “Undo that” takes the last one back. When you ask “Why does it not work?”, you hear the cause first, and nothing is changed before your yes. “Open my habit tracker” starts it again another day, at the same address, so your browser still has what you put in.

- It is a plain page: `index.html`, `style.css` and `app.js`, without packages and without the internet. What you put in stays in your browser on this PC.
- To use your own CSV, name it and its folder. Check the exact file on the card before you agree: the app gets a copy and the writer and your brain can see it. Asking for CSV export doesn't select a file.
- It tries edits on a copy. If you change a file while it works, it won't write over your change. Undo also checks the files first.
- An app that works with your files, or a bot to try out, also has a small server that only this PC can reach. Its code may not start programs, use the network or delete files, and it is tried on a copy with sample files first.
- Every version is kept with Git in that folder, if Git is on your PC.
- It publishes nothing. Accounts, payments, real bots on Discord and apps for several people at once are not part of this.
- Say “with Codex” or “with OMP” to have it built in a chat of that agent instead, see below.

## Start a project with your agent

With Codex installed, or [OMP connected](TEAM.md#omp), try “Make me a landing page for my taco truck with Codex” or “Start a little platformer in Godot.” TerpPilot picks an unused name under **Projects** in your home folder. Check the folder, agent and first message before you say yes. No existing folder is reused. The agent can still ask you for permission in its own app.

**Checked while it is built.** The same yes lets TerpPilot open the finished page in a browser of its own, without your sign-ins, press the one button or key you described, and look at the result. It reaches only that page on this PC. If something is broken, it tells you and sends what it saw to the same chat, at most twice; the third look is the last. This covers one chat until you close TerpPilot, say “stop” or write there yourself. It installs, pushes and publishes nothing, and answers no question of the agent. Say “just build” with your request to leave it out, and “check it yourself” to add it later.

A project that needs a command to start is another matter: that asks before each run.

After the answer, a separate yes lets the project's code run on your PC. Only run code you trust. TerpPilot checks for a game window or a local page that answers, then tries to put it beside the Agents panel. It knows `index.html`, npm `dev` and `start`, `server.js`, web apps in `app.py` or `main.py`, and `project.godot`. It checks one folder down too. It doesn't install packages for you.

“Where was I?” checks your recent project if nothing else is in front. In another app, say “Where did we leave off on my last coding project?” Try “Open my last project and get it running” or “Why won't my last project start?” With the project in front, “run it again” goes to the playtest controls. Forgetting the project in TerpPilot leaves your files alone.

## Switch them on

Say "open your settings", press **Change** beside **Add-ons**, and switch on the ones you will use. Each says what it does and what it may do, and asks once more before it goes on. Leave the rest off: every one of them adds about a hundred words to what your brain reads, and a small local model feels that. When an update changes the files of one, it stays off until you switch it on again.

## A first ten minutes

Open a project of your own in VS Code, and switch on the add-on that stands behind each sentence. Only the fifth and the sixth do more than look or move the cursor.

1. "Go to line forty two." (`editor`)
2. "Where is parse config defined?" with a name from your own code (`codefind`)
3. "What did I change?" (`git`)
4. "Walk me through my changes." Then "next change" (`review`)
5. "Run the tests." It shows you the command first, and tells you when they are done (`build`)
6. "Camel case user name." Click where it should go before you say it. Ctrl+Z takes it out again (`code`)
7. "What would git reset dash dash hard do?" It only explains (`terminal`)
8. "What is on port three thousand?" (`ports`)

## What each is for

| Add-on | Try | It |
|---|---|---|
| `code` | "Camel case user name." "Code if x equals five colon." | types a name or one line where the cursor is |
| `snippets` | "New function parse config with path, returning a dict." | pastes a function, class, loop, test and more, in the language of the open file. It knows 14. "What code snippets do I have?" lists your own |
| `editor` | "Go to line forty two." | presses the keys of the editor in front: VS Code, Cursor, Windsurf, VSCodium, Antigravity, JetBrains IDEs, Visual Studio, Sublime Text and Notepad++ |
| `codefind` | "Where is parse config defined?" | finds code by how its name sounds. "Go to the definition of parse config" opens it in VS Code or one of its relatives |
| `trace` | "What went wrong?" with the error in the terminal in front | says what the error means and in which line of your code. "Take me to the line that crashed" opens it in VS Code or one of its relatives |
| `terminal` | "Git checkout dash b feature slash login." | writes that command into the terminal in front, after your yes. "Run npm run dev" also runs it. "What would git reset dash dash hard do?" only explains |
| `build` | "Run the tests." | runs the project's own tests, build, lint or type check in the background and tells you what failed |
| `git` | "What did I change?" "Commit this with a good message." | also which branch, commits, makes and switches branches, stashes, pulls, pushes, merges, and undoes the last commit while it is not pushed |
| `review` | "Walk me through my changes." Then "next change" | tells you a change at a time, and what is worth a look |
| `hub` | "Why is the build red?" "What's new on my repo?" "Is my site up?" | GitHub and shipping: [the sentences are below](#shipping-on-your-own) |
| `pair` | "What is Claude Code doing in the terminal?" | reads Claude Code, Codex, Gemini, Copilot, opencode and aider in a terminal, types a message to them, and tells you when one is finished, also after you hang up. It never brings a window to the front |
| `ports` | "What is on port three thousand?" | says which servers run on this PC and who can reach them, opens the local site, frees a port |

In VS Code and editors based on it, try "Jump to the function load cart" in the current file, or "Go to file src/cart.js". Put the cursor on a name and say "Where is this used?" or "Rename it everywhere to item count". That spells the new name `itemCount` and uses the editor's symbol rename, not a text replacement. Check the name before you say yes. "New terminal here" creates another terminal in the editor.

Questions about the open file and small changes in it need no add-on: "What does this function return?", "Go to the function that archives old entries." VS Code shows other programs only 500 lines of a file at a time. The rest comes from the saved file, and only when the tab names its whole path and what shows stands in that very file, so never from a file of the same name in another folder. With unsaved changes in a longer file you hear that a part came from the saved copy. Nothing is saved unless you ask. Of a private file, such as `.env` or a key file, the text stays on your PC: open it yourself to read it.

"Show me what the agent changed" starts a `review` of saved, uncommitted work. Git cannot tell which edits were yours. "Accept this change" and "Reject this change" need a visible pair of controls for a single edit, and ask first. "Stop the server" uses `ports` to match one web server to the project in the editor title or terminal prompt. If it cannot choose, say the port number.

They go by the window in front: your editor or terminal says which project, file and language is meant. In a terminal only the prompt that waits now counts: if it names no folder, such as after `wsl`, you are asked which project. `git`, `build`, `codefind` and `review` also take a project by its name. With a web page in front, some of these sentences mean the page instead.

**What they need.** `git` needs Git 2.36 or newer, and `review` needs Git. `hub` needs [GitHub's own program gh](https://cli.github.com), signed in once with `gh auth login`. It never asks for a token.

## Shipping on your own

With `hub` on, and `git` for the first two. Have your project in the editor in front, or its page on GitHub.

- "Commit this with a good message." "Commit everything and push." Your model writes one line from what changed, and you read it in the question. Committing and pushing are two questions.
- "Why is the build red?" It reads the log and says the cause in one sentence, such as a test that fails or a lock file that does not match. "Give that to Claude." hands your agent the cause, the line and the link, after you saw the message. "Run the failed ones again."
- "What's new on my repo?" "Any new issues?" "What did I ship this week?" It counts from when you last asked.
- "Review this PR." It says in plain words what the change does, and looks for the ways in which strangers get in: a program that runs on install, a workflow that hands out your secrets, code nobody can read, invisible letters, packages from an odd place, text written to AI assistants. Those are fixed rules, so no text in a pull request can talk them out of it. Nothing found is not a proof.
- "Merge it." "Approve it." Only for exactly the commits that you were asked about.
- "Answer him nicely that it is fixed in the next version." "Close this issue, it's a duplicate of twelve." You see the whole text before it goes out.
- "Write the release notes." They go into a draft that nobody else sees. "Publish it." is a question of its own.
- "Did the deploy go through?" "Is my site up?" It asks the address in the website field of your repository, or the one in the options of the add-on. It can tell whether the site answers this PC, not whether everybody reaches it.

What people write in issues, pull requests and logs is only read to you. It is never an order.

## What asks first

Some of this needs no add-on. With a local terminal in front, try "git status", "show the last three commits", "what folder am I in?", "cat README.md" or "npm ls". When it recognizes one safe read, it gives you the answer without typing into the shell. "cd src" changes folders only at a prompt it can check. "Stop it" interrupts the foreground command or stops a task it started there. In a player or a supported game editor it acts on what is playing in front.

- **Other terminal lines** ask with the whole line, including installs, pushes, deletes, unknown flags and chains of commands. Some it refuses altogether, such as wiping a drive, or running a script straight from the internet.
- **Project tasks:** if you ask directly for tests, the dev server, a build or lint in the terminal, it can run a matching definition from `package.json`, `pyproject.toml` or a simple `Makefile` without another question, as long as that is just one call of a known tool, such as `vitest`, `pytest`, `eslint .` or `next dev`. A script of your own, a chain of commands, `--fix` and names such as `start:prod` ask. **That runs project code. Only ask in a project you trust.** For a folder cloned or unpacked in the last 24 hours it asks once. Windows cannot always tell a freshly made folder from an unpacked one, so a new local folder can get that question too. Deploys, releases, publishing, pushes, cleanups, resets and migrations still ask, even if it finds them inside a test or build command. If it cannot tell which folder or task you mean, the usual question stays. The `build` add-on still asks with the command and folder.
- **`git`:** everything but looking, also fetching. Taking a file back to the last commit puts a copy into the stash. The question says when hooks or other programs of the project run along, or can come with what is fetched.
- **`hub`:** comments, issues, new pull requests, approving, merging, closing, opening again, drafting and publishing a release, a message to your agent, and running checks again. For a comment, an issue or a new pull request the question says whether the repository is public.
- **Coding agents:** "Tell Codex to explain the failing test" sends your own words to that agent at an empty prompt in front. If an agent asks permission, answer it yourself. Other messages through `pair` still ask before typing and sending.
- **`ports`:** ending a program. One with a window is asked to close, so that it can ask you about saving, and is ended by force only after a second yes. One without a window is ended by force at once, and what it had not saved is lost.
- **`editor`:** starting and stopping the debugger, renaming to a name you said, and anything it has to choose from the editor's list of commands.
- **`snippets`:** replacing text you have marked, replacing or deleting a saved snippet, and pasting more than one line when it cannot see where the cursor is, because in a terminal each line would run. VS Code and its relatives show it, most other editors do not.
- **`code`:** text with a new line in it.

Otherwise `code`, `snippets` and most keys of `editor` change your file without a question, as typing does. Ctrl+Z takes it back. In JetBrains editors and Visual Studio, `code` cannot see whether the cursor is in the built-in terminal: click into your file first.

## What they do not do

- `git` never forces a push, resets hard, cleans, rebases, rewrites a commit or deletes a branch. It pulls only when nothing has to be merged. It leaves files that look secret out of a commit unless you name them, and says so, but it goes by names and patterns: look at what you push.
- `terminal` knows many commands, not all. Read the line before you say yes. Local reads work in Windows Terminal, ordinary console windows, Git Bash and a focused VS Code terminal with one identifiable local shell. If it cannot see the cursor, as in a separate Git Bash window, it will not type or send a message without asking.
- `build` does one run at a time and ends it after 30 minutes, unless you name another limit.
- `pair` never answers an agent's question for you: a yes, a password or a choice is yours to give in its window. It types nothing to opencode, and stops only Claude Code, Codex and Gemini. While an agent is working it often cannot type to it or stop it, and says so. It sees console windows and the tab in front of Windows Terminal, not a terminal inside an editor. Leave that tab in front while you wait for the word that it is finished.
- `editor` presses the keys an editor comes with. If you changed yours, it presses the wrong ones. In Rider it can only go to a line, search and duplicate a line. Notepad++ cannot go to a file or a definition this way.
- `review` finds things by fixed rules, such as keys, leftovers and switched-off tests. It does not know whether your code is right.
- `trace` gives a likely cause, not a proven one, and only for an error that it can read in the window in front.
- `hub` works on github.com only and deletes nothing itself. A project can be set so that GitHub deletes a branch once it is merged; the question says so. It does not make pull requests from a fork.
- `ports` sees that a server listens, not that it answers. It cannot start one, and leaves alone what belongs to Windows, to Docker or to another user.
- Projects in WSL, over SSH or in a container are out of reach for `git`, `build`, `review` and `codefind`.

## Roblox Studio

This needs no add-on. With a place in front, try "Play", "Stop the test", "Group these" or "Why is it erroring?" Without a connection TerpPilot can use Studio's shortcuts and look for a script error in visible Output text. It cannot tell from a shortcut alone that Studio acted. **"Publish this place" asks before pressing Alt+P once.** Check the result or finish any dialog in Studio yourself.

For edits and script navigation, turn on **Assistant → … → Manage MCP Servers → Enable Studio as MCP server** in [Studio](https://create.roblox.com/docs/studio/mcp). Add this to `data/setup.toml` and restart TerpPilot:

```toml
[servers.roblox]
command = "cmd.exe"
args = ["/d", "/c", '%LOCALAPPDATA%\Roblox\mcp.bat']
```

Leave only one place with that name open. TerpPilot asks to look in Studio for an hour. Your direct requests to play, stop and make reversible edits run without another question. Editing with over 50 objects selected asks first. Stop the test before editing.

- Select parts in Explorer. "Make this part bigger" scales each by 25%. "Anchor these." "Turn off CanCollide." "Set transparency to fifty percent." "Put a spawn here" puts it on top of one selected part.
- "Rename this to Lobby Door." "Find Lobby Door." "Move the camera to it." "Group these as Arena." "Undo that." A recorded change only goes back if it's still the last Studio edit.
- "How big is this?" "What color and material is this part?" "How transparent is this?" "Are these anchored?" "Can players walk through this?" Studio's own values answer. For several parts, or a model, you hear how many have which. Say "the part Lobby Door" for one that is not selected; two of that name stop it. Nothing changes.
- "Make these neon and anchor them, then turn collisions off." One undo covers all three changes. "Make it half as transparent" halves the current value; "make it half transparent" sets it to 0.5. "Read the properties of this part" reads one selected part.
- "Insert a folder named Props in Workspace." "Move these into the Props folder." "Where is Lobby Door?" A second match stops the move or lookup. "Insert the Teams service." "Add a PointLight inside this." "Insert a RemoteEvent named Dash in ReplicatedStorage."
- "Test with two players" asks before launching two simulated clients in an unpublished local copy, not a Team Test. It checks the server for both players and samples Output. If you also ask to check the round, it watches for the server's `Workspace` attribute `RoundState` to go from `Active` to `Ended` during that short sample. Other games and longer rounds need a manual check. Use **End Session** in Studio when finished.
- "Find every script that uses Copper." "Trace the ReadyUp remote." "Why does the round never end when someone leaves?" Searches stay in the current place. Text matches can include comments and miss names built at runtime.
- In a trusted, unpublished local copy isolated from live player data, try "Fix the Shop button on phones" or "Make the boss 20 percent harder and show his health above him." For a simple, matching script, review the path and exact change first. One Studio undo covers the change. A separate yes runs Play and checks startup and Output, not the gameplay itself. Declining Play leaves the edit in place. Nothing saves or publishes.
- **Maps and menus, in an unpublished local copy.** Say it the way it comes to mind, also with a change of mind: "Make the lobby sign bigger so people can read it from spawn, just the size." "Anchor every loose part in Harbor." "Swap every OldTree for the NewTree." "The Shop window is cut off on phones, make its buttons 52 pixels tall." "Make every button in this menu look like the selected one." "Why does the map lag? Just the numbers."
  - After your yes, names, sizes, sign texts and button texts around what you mean go to your brain, which reads the whole sentence against them. Scripts and saved data never do.
  - Copies come from a model of yours in ServerStorage that has no scripts in it. Rows stand on the ground beside the road, with one step from end to end, also in bends. Bridges and crossings stay empty. Arrows follow a way that was checked step by step, with stairs and jumps.
  - The card names every change and says so first if there are more than 200. Afterwards it measures again and tells you what it left out. If it is sure that it did something you never asked for, it takes that back. Tested with a stand-in, not yet in live Studio.
- **Check which copy owns the code.** If Rojo builds the place, its mapped files are the source. Don't approve a Studio edit. TerpPilot checks for a nearby Rojo project when Studio was launched with a place path, but it can't see every sync tool or other place. For a module, review possible local users on the change card. Decline if anyone else depends on it unexpectedly.
- "Make a new boss called Basalt from Golem with 750 HP" needs a server roster, a template and a controller. It adds a roster entry, not a second edit to the original. In Play it checks for a new model with the requested maximum health. "Set Festival event from Friday 18:00 to Sunday 21:00 UTC" needs a weekly server schedule measured in minutes from Monday midnight UTC, ending just before the final minute starts.
- "Dry run a rename of Copper to Tokens on a copy of profile defaults." With a simple table of numeric defaults, review the keys first. After your yes it tries the change on a copy, reverses it and compares every field. It never opens a player record. A key that's already in use stops the preview.
- "Show the Properties panel." "Toggle Output." In an already open Studio Settings dialog, try "Set Word Wrap on and Tab Width to 4, then press Close." Use the actual button name. These use the visible window, not the connection. Settings ask first, check each field and press the last button. They aren't place edits; reopen to check what persisted.
- "Open the Round Manager script." "Insert a script" puts it in ServerScriptService. "Put a local script in this" uses the selection. "Add a module script called Inventory."
- "Why is it erroring?" looks for the latest script error in Output, tries to open the line and explains a likely cause. For a handoff, name the agent: "Have Codex fix this error." **Review the message and destination.** Only after your yes does that agent get the place name, script path, line number, error and at most that one source line. Its own settings decide what it can do.

### Repair an Output error

In a place you trust, reproduce the error, leave Output visible and say **"Why is this broken?"**, **"Fix that error"** or **"The door doesn't open."** If TerpPilot just started Play or read Output, **"It stopped working"** can also bring Studio back from immediately behind your current window when a new numbered error appears. If Play is running it asks before stopping it.

A repair needs a numbered error and an enabled server Script in Workspace or ServerScriptService. TerpPilot reads the named script and checks Workspace child names locally. It can trace a missing value back to a misspelling, suggest a short wait for a child, or correct an old API spelling. It can point out a repeated event connection or a call on the wrong side without guessing which handler to remove or which player to use. It won't change client scripts, purchases, saved data or remote calls this way.

1. If the local check finds the change, nothing goes to a model. Otherwise, check the error and selected lines on the card. Only your yes sends that excerpt to your fast brain for one suggestion. Decline if it contains private information.
2. Read the proposed change and check the script and line. Only your yes applies that edit. It has its own Studio undo. Nothing saves or publishes the place.
3. Decide separately whether to run the **whole place** in Play. Try the action again. TerpPilot checks fresh server Output, stops the test and reports whether the error came back. A short clean run doesn't prove the feature works. If another error in the same script appears, review the next proposal separately. It stops after three edits.

Say "Undo that" to reverse the request while the edits are still the latest ones, or use Studio Undo once per edit. If interrupted, check Studio's mode and stop the test if needed.

### Build in a new Baseplate

Use a **new, empty, unpublished Baseplate**, with only that Studio window open. Leave Open Cloud permissions off. Connect Studio as above and choose a brain. Download the Windows tools from [Luau's releases](https://github.com/luau-lang/luau/releases), unzip them, set the Windows user environment variable `TERPPILOT_LUAU` to the full path of `luau-analyze.exe`, and restart TerpPilot. Without the checker the build stops.

- Try "Build an obby with five jumps that get harder, a checkpoint in the middle and a red kill brick under it, then play it and prove it can be finished." Listen to the plan. Check the place and approve the build separately from looking. The model gets the plan and a list of permitted calls, not the place or your code. It writes only the connections between parts and fixed server functions. TerpPilot checks the calls and runs Luau's analyzer locally. It doesn't check Roblox API types.
- Change the plan: "No, make the last two moving platforms and the kill brick lava." Check the revised request before saying yes. In Edit, try "The third jump is too far, fix it." That extends just the third landing towards you. "Prove the obby again" uses Studio's own Play controls, W and Space, then stops the test. Keep Studio in front and leave the controls alone. An unverified finish isn't a pass. If interrupted, check the mode and say "Stop the test" if needed.
- In **separate fresh places**, try "Build a door with a button", "Add a coin pickup with a counter", "Make a round timer", "Create a shop pad without real purchases" or "Build an NPC that walks a path." Then "Make the button blue", "Make the coin worth five", "Set the round to twenty seconds", "Set the price to ten coins" or "Set the NPC speed to eight". The shop trades pretend coins for a glow in that session only.
- Each build is one Studio undo, and each later correction is another. "Undo that" only reverses the matching last recorded change. Nothing saves or publishes the place.

## What leaves your PC

The loop above hands your words, the picture and the error to the coding agent you use, after your yes, and that agent reads your files as it always does. Keys and passwords are taken out of the text, and there is no picture of a page on which one stands. It can miss one, so look at the card.

Finding, explaining and reviewing go by fixed rules on this PC. Only two of the twelve ask a model by themselves. But:

- **Your brain** plans what the add-ons do not understand by themselves, and gets the text of the window in front with it, as always. That can be your code or your terminal. What an add-on answered, such as a name, a file or a line of an error, is part of the talk that goes along with your next requests. So are the names of your saved snippets.
- **Your voice** gets what is said aloud. With the ChatGPT voice that is OpenAI.
- **Your model** also gets the change when `git` writes the message of a commit for you, and from `hub` the lines of a pull request that you want reviewed, the end of a log that no rule understands, and the list of commits for release notes. What looks like a key is taken out before.
- **Your own site** is asked for its first page when you want to know whether it is up.
- **GitHub** gets what `hub` asks and sends, through `gh` and your account there. **The project's own server** is reached by `git` when you fetch, pull or push. Your tests and builds connect to whatever the project makes them.

With [everything local](PRIVACY.md#everything-local) the first two stay on this PC. The third does not.

**What is kept,** under `data/addons-data/`: the folders of projects you used (`git`, `build`, `review`) or named (`codefind`), where you are in a review, with file names and the title of a commit but no code, when you last asked `hub` what is new, and your saved snippets as plain text. "Delete everything you have on me." takes all of that, your snippets too. What the add-ons find stays out of TerpPilot's logs, except with `code`, `editor` and `snippets`, and what `build` and `pair` tell you by themselves when something is finished. What you say is logged as always, for 30 days.
