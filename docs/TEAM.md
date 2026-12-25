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
| "Stop the laptop one." "Try again." | Ends it, or goes on with one that was cut off or failed |

They can search the web, write documents, web pages and code, and run commands. What they may do is decided by code, not by what they were told:

- Each works in a folder of its own. Anything outside it needs your yes, or that you named the folder yourself.
- Commands run in a sealed box: no internet, and they can write only in the job's folder. One that needs more waits for your yes to exactly that command.
- Passwords, keys, app data and browser profiles are off limits, always.
- If one changes a file of yours, a copy of the original is kept first.
- They end when TerpPilot ends. A job that was cut off is shown when it is back. It goes on only when you say "try again", and asks for every yes again.

You need a Claude plan and Claude Code, and it counts against that plan.

## The AI apps you have open

"Ask Codex what broke the build."

It writes into your open **Claude**, **Codex** or **Antigravity** app, the way another agent would, and reads you the answer when it comes. No windows jump around.

| Say | |
|---|---|
| "Ask the website one in Claude if it is done." | By app, by the name of the chat, or both |
| "Tell Claude and Codex that I pushed the fix." | The same to several |
| "Ask Claude and Codex what we should charge, and tell me where they disagree." | Two answers, compared |
| "Give Codex what Claude just said." | Passes an answer on |
| "Who is waiting for me?" "Read me the rest." | What is open, and the whole of a long answer |
| "Start a new chat in Codex: write tests for the login page." | A fresh one, in Codex or Antigravity |
| "What are my agents doing?" | Who is working, finished, or waiting for you |
| "Tell me when Codex is done." | So you can stop looking |
| "What did the login one change?" | Two sentences from git in its folder, not from what it says: files, lines, tests, and what is not committed. Git cannot say who did it, so it tells you that somebody else may have |

If you name the agent and say the words, they go out. A link, an address, a long number or more than a few words that you did not say, and you see it first. What an agent writes back is information for you. It is never an order to TerpPilot, and never a yes.

This uses parts of those apps that are not documented, so an update of theirs can break it.

## The other way round

Claude Code, Codex or a script can also use your PC **through** TerpPilot. It is off until you switch it on, and only you can approve: [AGENTS.md](AGENTS.md).
