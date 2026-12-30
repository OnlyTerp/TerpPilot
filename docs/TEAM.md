# Agents: yours, and its own

TerpPilot is the one you talk to. It can pass work on in two directions.

## Agents of its own

"Have an agent compare these three laptops while I keep working."

It starts a Claude Code agent in the background, and you go on talking about something else. It tells you when the result is there.

| Say | |
|---|---|
| "Spawn an agent to research microphones under 200 dollars." | One job, one agent |
| "Get a team on it." | It cuts the job into parts. Up to six work at once |
| "How are the agents doing?" | Who is working on what, out loud |
| "Tell the laptop one to leave out anything over two thousand." | More instructions, also when it is done already |
| "Show me the result." | Opens what it made |
| "How many tokens have the agents used?" | Time, steps and tokens of those at work and those of the last two hours |
| "Stop the laptop one." "Try again." | Ends it, or goes on with one that was cut off or failed |

A plain "stop" does not end them, because they work beside what you are doing. Say "stop the agents", or press Stop next to one on the Agents page of the panel. One also ends by itself after 60 minutes or 300 steps. Under Limits in the settings you can make the time shorter, and the steps fewer or more.

What they make is in the folder `TerpPilot` in your user folder, in one folder for each job, with the date and the name of the job. After the one-line install the program itself lies there too. If you named a folder for the work, they can change and save files there too.

They can search the web, write documents, web pages and code, and run commands. What they may do is decided by code, not by what they were told:

- Each works in a folder of its own. Anything outside it needs your yes, or that you named the folder yourself. Putting files of yours in the Recycle Bin asks every time, there as well.
- Commands run in a sealed box: no internet, and they can write only in the job's folder. One that needs more waits for your yes to exactly that command.
- Passwords, keys, app data and browser profiles are off limits, always.
- If one changes a file of yours, a copy of the original is kept first, in `before` in the folder of the job. A command that you let out of the sealed box makes no such copy.
- They end when TerpPilot ends. A job that was cut off is shown when it is back. It goes on only when you say "try again", and asks for every yes again.

You need a Claude plan and Claude Code, with Claude chosen for the thinking, and it counts against that plan.

## The AI apps you have open

"Ask Codex what broke the build."

TerpPilot can send a message to **Claude**, **Codex**, **Antigravity**, **[OMP](#omp)**, **[T3 Code](#t3-code)** or an agent in **[Tern](#tern)**. [Hermes Agent](#hermes-agent) uses its own local connection. When TerpPilot can identify the reply to your request, it can read it to you.

In Claude it reaches your Claude Code sessions, not the usual chats. If TerpPilot says it kept a message for a closed chat, it waits up to 12 hours for that chat to open. After ten minutes, or if TerpPilot was restarted, it asks you once more first. It keeps nothing for a closed Tern pane.

| Say | |
|---|---|
| "Ask the website one in Claude if it is done." | By app, by the name of the chat, or both |
| "Tell Claude and Codex that I pushed the fix." | The same to several |
| "Ask Claude and Codex what we should charge, and tell me where they disagree." | Two answers, compared |
| "Give Codex what Claude just said." | Passes an answer on |
| "Who is waiting for me?" "Read me the rest." | Who needs you and what for, and how a long answer goes on |
| "Start a new chat in Codex: write tests for the login page." | A fresh one, in Codex, Antigravity, OMP, Hermes Agent, T3 Code or Tern. Name the folder of your project too, or Codex starts in an empty one |
| "Write Codex a proper prompt to make the login page quicker." | Makes a whole message of your few words: the goal, what has to stay as it is, how the agent can tell that it is done, and what to report. You see all of it before it goes out |
| "No, shorter, and say that it must not touch the tests." | Changes that message and shows it again. If you want it sent after all, say so, and exactly that one goes out |
| "Brief Codex on what Claude did." | Hands work over. You read the briefing before it goes out |
| "Check what Codex did." | An agent of its own reads the changes and runs the tests on a copy. It changes nothing in your project |
| "Let me answer Claude here." | When Claude Code asks for a permission, you can also say yes or no here. You see the lines this adds to its settings file first |
| "What are my agents doing?" | Who is working, finished, or waiting for you |
| "Show me my agents." "Hide my agents." | [The board](#the-board) beside the bar, with all of them |
| "Who needs me?" "Who's asking for permission?" "What did it just ask?" | Checks the connected apps locally. "It" means the one agent just named. "Open that one" brings up a Tern pane or a T3 Code thread |
| "Tell the login agent to run the smoke tests." "The login UI one." | If the title is incomplete, give the full name. You see the destination and the message before it goes |
| "Tell it yes, but only the tests." | Offers to send a tests-only task, not a yes to a permission prompt. Answer a waiting permission in its app |
| "Give the build agent a nudge." "Tell all of them to stop after this." | Asks for progress, or asks each working agent to stop after its current task. You approve each message separately. It cannot guarantee they stop |
| "Start one on the login bug in this repo." | In Cursor or VS Code, when the open folder matches one connected local git project. Check the folder before saying yes to a new OMP chat |
| "Which one finished while I was away and what changed?" | Checks finishes in the last hour and looks in git, without sending chats to its AI. It can't tell how long you were away or who changed a shared file |
| "Read the last hour of my agents' chats and give me a summary." "What did my agents do since lunch?" | What was said there in that time, in two or three sentences. What waits for you comes first |
| "Catch me up on the website one." | The same for one chat, from your own last words there on. You can name a time too, such as since nine, or today |
| "Tell me when Codex is done." | So you can stop looking |
| "What did the login one change?" | Two sentences from git in its folder, not from what it says: files, lines, tests, and what is not committed. Git cannot say who did it, so it tells you that somebody else may have |
| "What did you tell Codex?" | What was sent to it. **History** on the Agents page has the exact words and the answers, until you close TerpPilot |

It also tells you by itself, once, when one of these apps has waited for you for two minutes or has written nothing for twenty, or three times as long if its window is in front. The bar shows it, and in a call you hear it. "Say when an agent waits" in Settings switches that off.

For a summary, what was said in that time goes to the model that you chose for the thinking, from eight chats at most. Chats on your private list are left out.

**Thinking aloud.** A message of 30 words or more, or a shorter one in which you correct yourself, is put in order by the same model and shown to you before it goes. Your meaning, your reasons and your tone stay. What you took back is gone, and a list comes only when you gave several separate things. Names are matched on this PC with the files, functions and branches of the project that chat works in, or of the one open in your editor. While you look at it, say "drop the second one", "put the third one first", "change sixty to ninety", "also say do not touch the tests", "make it shorter" or "just send what I said". Say "word for word" in your message and it is not touched. If no model answers, you see your own words. A message to an agent in Tern always goes as you said it.

For a thought-out message that model gets your words, up to 28 names from your project that sound like something you said, with their paths, and the name of what your mouse was on when you said "this". It gets no code. Check the names on the card: many sound alike.

For a proper prompt that model gets what you asked for and nothing else: no chat, no file and no names from your projects. What it cannot know, it tells the agent to find out, and what can mean two things becomes a question for the agent to ask you. If the message names a file or a number that you did not say, it is written again, and if one is still in it you hear where to look. For an agent in Tern say the message yourself.

For messages that TerpPilot drafts or changes for you, review what will go out. An agent’s reply supplies information. It cannot approve another action.

**Stop** can take a message back before OMP or Tern picks it up. After that, check the session. Even if you ask an agent to stop a particular job, TerpPilot cannot confirm the work stopped.

### Voice requests on Windows

With TerpPilot listening on your PC, name one app and say exactly what to send. When TerpPilot can verify one destination, your request is enough to send that message. You can leave **Let other agents use this PC** off and skip **Manage tools**. Each app still needs its own working account and model.

| Say | What happens |
|---|---|
| “Hey Hermes, draft a test plan.” | Sends your request to Hermes. |
| “What’s going on in Hermes?” | Checks activity during a call without sending a new task. |
| “Hey, use T3 Code and review the tests.” | Looks for a chat or project. If asked, say a listed name or “the second one”. |
| “Hey OMP, check the build.” | Looks for an active session. If one needs to start, it can open a window. |

Outside a call this needs [**Start with a phrase**](HANDSFREE.md), which is off until you switch it on in Settings. Then “Hey” and the app name wake TerpPilot. For a status question from idle, try “Hey Hermes, what are you doing?” A disabled microphone stays off.

“Hey Hermes, what’s the status?” checks activity locally. “Hey Hermes, what’s the status of the build?” asks Hermes about the build. During a local call, a short pause after “Hey Hermes” also works before “Stop” or a status check. Say “Cancel” to drop a project question. A later “second one” cannot select from that canceled question.

On Windows, a direct request can start the standalone T3 server from the selected T3 home’s `bin/t3.exe`. It listens on loopback and uses projects already registered in T3. It does not add a folder. A server started this way closes when TerpPilot exits, which can interrupt work. An existing server remains independent.

**Sent** or **Queued** describes delivery. Wait for the agent’s reply to find out what it did. If TerpPilot cannot verify delivery, check the chat before repeating the request. Say **Stop** to cancel pending work. A message already delivered can still run. Answer any permission prompts in the app that issued them.

### Hermes Agent

Use [Hermes with ACP](https://hermesagent.com/docs/user-guide/features/acp) and choose your model in Hermes. TerpPilot can start the first chat for you. Its default working folder is `data/agents/hermes` in TerpPilot.

- **“Start a new Hermes chat to compare the two options.”** keeps a separate conversation. Hermes has its own tools, account and billing. TerpPilot declines requests from Hermes to grant extra ACP permissions.
- **“Stop Hermes.”** asks to interrupt a running standalone turn. If TerpPilot lists several, say which one. You can also use **Stop** beside the chat in **Agents**. Earlier work can remain.
- **“Start a T3 Code thread with Hermes in the Lamp Shop project to check README.md.”** starts a thread after showing the project, folder and message. Name the exact project or leave it out if only one project fits.
- To message a Hermes thread inside T3 Code, use its exact thread title. A direct request naming both Hermes and T3 Code currently asks you to restate one destination; it does not guess between them. Check the provider shown beside the thread. A title can mention Hermes even when Codex is doing the work.

The **Agents** list shows standalone Hermes chats started through TerpPilot. If there are none, an explicit status question can report when a request or reply last appeared in a visible local terminal session for the active profile. That time alone cannot tell you whether Hermes is still working or let TerpPilot write to that session.

After restarting, you can ask to read or message a chat TerpPilot started. TerpPilot checks that Hermes loaded the same chat. If you switch profiles, switch back to resume a chat from the previous profile.

### OMP

On Windows, a direct request can add TerpPilot’s inbox extension to [OMP](https://omp.sh) (Oh My Pi). It leaves MCP settings alone. If OMP was already running, reopen the session to load the extension.

If you also want OMP to [ask TerpPilot to use your desktop](#the-other-way-round), run this in PowerShell in the TerpPilot folder.

```powershell
.venv\Scripts\python src\terppilot.py connect omp
```

Reopen existing OMP sessions after changing the tools. Review [desktop access](AGENTS.md) before using those tools.

| Say | |
|---|---|
| "Ask the login one in OMP whether the tests pass." | Use the exact title if several sessions sound alike. Your unfinished draft stays put. |
| "Tell OMP to update the readme." | For a single session. While it works, OMP takes this as a follow-up |
| "Start a new OMP chat to review the tests." | Opens a separate session. The new session must be ready before TerpPilot sends the task |
| "What are my agents doing?" | Its sessions are among them, also one that waits for your OK. That OK you give in OMP |

TerpPilot uses OMP’s agent folder (usually `.omp\agent`). It can also read closed sessions from the last two weeks there. If it cannot verify a single active destination, name a connected chat or ask for a new one. After disconnecting and reconnecting, choose the session again.

The command adds `extensions\terppilot.ts` and a TerpPilot entry in `mcp.json`. To remove them, run the same command with `disconnect omp` instead of `connect omp`.

### Tern

[Tern](https://github.com/stencil-hq/tern) is a terminal that runs agents side by side. On Windows, run this in PowerShell in the TerpPilot folder.

```powershell
.venv\Scripts\python src\terppilot.py connect tern
```

| Say | |
|---|---|
| "Tell the login one in Tern to run the tests." | By title. What you have half typed there stays |
| "Ask the Claude one in Tern what is left." | When just one Claude session is open in Tern |
| "Go to the login one in Tern." | Selects the tab without sending a message. With several windows, click the Tern notification to bring the right one forward |
| "Start a new Codex in Tern in my website folder: check the links." | In a new tab. If one of the agents is on your private list, name a non-private one |
| "What are my agents doing?" | Those in Tern are among them |

If several Claude sessions are open in Tern, you can ask for the one that is working. If an agent is waiting for you, answer it in Tern first. TerpPilot refuses the message in the meantime.

**Accepted** or **queued** means Tern took the message. Check that pane to see whether the agent got it and what it answered. You can ask for the latest message, but it may belong to another question. For OMP, TerpPilot can also read back an answer it can match to your question in the session file.

The plugin keeps titles, folders, commands and status in Tern's plugin folder on this PC. The status leaves out the text of replies. Messages and requested replies pass through files there. To remove the plugin, use `disconnect tern` instead of `connect tern`.

### T3 Code

Say **“Start a T3 Code thread to review my changes.”** Name the project if more than one fits. In **Agents**, **Open** takes you to a thread, and **Message** sends directly to the one you chose. T3 Chat is a separate app.

For Hermes inside T3 Code, select the local Hermes ACP provider and model in that project's settings or use them in a thread first. TerpPilot checks the selected provider again after approval. A renamed provider still works when its local command is `hermes-acp.exe` or `hermes.exe acp`. To interrupt a turn in T3 Code, use Stop in that thread.

It works with your threads there, whichever agent is in them, and it knows which one is open and which one you had open before, also when you clicked on it yourself. Opening one takes about a third of a second and needs no model.

| Say | |
|---|---|
| "Go to the login thread." "Switch to the price list one." | Opens it. If two fit, it asks which. When two projects have a thread with that name, say the project as well, or just the project when it asks |
| "Back to the other thread." "Switch back." "Go to the one before that." | Where you were before, and where you were before that |
| "Open the thread that is waiting for me." | Or one that is done, or still working |
| "Which threads are done?" "Which threads are working?" "Is the login thread done yet?" | By name |
| "Go there." "Is it done yet?" | The thread that you were just told about, or just wrote to |
| "Tell the login thread to run the tests." | You said its name, so it goes at once. For the one that is open, say this thread |
| "Tell the other thread to run the tests." | You see which thread it is and what goes there, and it is sent after your yes |
| "Start a new thread in weather notes: check the links." | In that project. Without its name, in the one of the thread you have open. Say the project and the model first and then what to do, or it shows you where it would go |
| "Start a new thread in weather notes with a proper prompt to show the wind as well." | The same, with a message that is worked out for you and shown first |
| "Start a new thread with Opus: review the last change." | With a model or an agent that you have used there before |
| "How are my PRs doing?" "Which of my PRs are failing?" | The pull requests of your threads: failed checks, conflicts and reviews first |
| "Is PR 133 merged yet?" "Are the checks green on PR 133?" "How's the PR for the login thread?" | One of them |
| "Tell me when PR 133 is merged." "Tell me when the checks are done on PR 133." | You hear it when it has happened, also if it was closed or a check failed. T3 Code looks every few minutes. In a call with others you hear it afterwards. After a week it stops and says so, and "Stop waiting for my agents" ends it at once |
| "Go to the thread for PR 133." "Open PR 133." | The thread in T3 Code, or the page in your browser |

In another window say the app as well, for example “Go to the login thread in T3 Code.” For a direct task or status question TerpPilot can start a recognized local T3 Code installation. For thread navigation, open T3 Code first. Resolve T3 Code permission prompts in that app.

If T3 Code refuses access to the list of threads, TerpPilot stops asking until you restart TerpPilot. To keep T3 Code out of future requests, put the app on your private list.

Of pull requests TerpPilot knows what T3 Code shows beside the thread, and asks nobody else. What people wrote there is not part of that. For comments, or to have something repaired, ask the thread: "Ask the thread for PR 133 whether there are new comments."

This uses parts of those apps that are not documented, so an update of theirs can break it.

## The board

Say **"Show me my agents"** or press **Ctrl+Alt+A**. A small board opens beside the bar: whoever waits for you is in front, with the question and a line to answer it. Under it, one line each: what failed, who is at work and since when, what is done.

- **Click a line** to see where it works, its last sign of life, how many files it touched and its tests. "Says the agent" is a run that stands in its chat. "Seen by TerpPilot" is one TerpPilot ran itself. If several work in the same folder, it does not guess whose files those are.
- **Look at the change** tells you in three sentences what is different and where to look first. **Next** goes to the next question. **Stop** is there only where TerpPilot can really stop that agent.
- **Permissions stay where they were:** on the card at the bar, or in the agent's own app.
- **It leaves your keyboard alone.** Ctrl+Alt+Shift+A takes the keyboard to the board; the arrow keys go from line to line, and Escape brings it back to your window.
- **Pull it by its top** to where you want it, also to a second screen. It stays there the next time. If a game fills the screen it is on, it makes room until the game is over, or until you ask for it.
- **It goes by itself** a minute after the last agent is done.

## The other way round

Hermes Agent, T3 Code, Claude Code, Codex, OMP or a script can also ask TerpPilot to work in a window. [Set up desktop tools](AGENTS.md) separately. Desktop access starts off.
