# Routines and reminders

Everything here is set up by saying it once. To see, run or remove what you have, click TerpPilot's icon next to the clock and open **Routines**.

## Routines: a name for several things

- "When I say stream mode, open OBS, open Discord and turn the volume to 30."
- "Add mute Discord to stream mode." "Take OBS out of it."
- "Remember what I just did as morning check."

From then on, "stream mode" does all of it, one step after the other. Each step asks as it would if you had said it yourself.

### Rehearse without doing it

Try this: "Show me what stream mode would do", "dry run stream mode", or "rehearse stream mode with this week's update". "Show me what this routine would do" means the last routine you ran, or the only saved routine if there is just one.

It checks the steps against the window that is there now and reads them out: which controls would work, which need your yes, and which it cannot find or cannot check without doing something. It does not press, type, open apps, send messages, write files, wait out delays, or call an add-on or agent. Later screens and closed menus stay closed, so it does not promise that a later step will work. Both sides of an if are shown, with the condition as it stands now. A rehearsal does not change the routine or its saved progress.

Before a run of three or more steps, you hear one short sentence about the plan. Shorter runs start without that sentence or an extra wait. Say "let me do it" or "I'll take over" to stop the work, including while it waits for your yes; neither phrase approves anything.

### When one stops midway

If a step does not work, a routine does the others and tells you at the end. "Try again" then does only what failed. It stops at that step if it was one that [waits, asks or decides](#steps-that-wait-ask-or-decide), if it took too long, or if you showed it by hand. It also stops when you say "stop" or close TerpPilot.

It remembers how far each unfinished job got. For the first ten minutes short words are enough for the selected job. After that, or once you asked for something else, say its name or number, for up to twelve hours. Ask "What is unfinished?" for these alone, or "What was I doing?" for everything at once: also background agents, messages that have not gone out, answers you wait for, watches and what stands in line. Each says why it stopped. Then say "go on with the second one" or "forget the second one". The numbers refer to that list, even when you finish another job first.

- "Where did you stop?" "Try again." "Skip it." "Start over."
- "Go on from step three." "Go on with stream mode."
- "Pause the routine." The step it is at ends first, and one more may still run. "Stop" ends it at once.

The panel shows the same list under **Routines**, **What you were doing**: each goal, why it stopped, how long ago, and its checked steps. **Go on** and **Forget** apply only to that job. After a crash nothing goes on by itself: the bar says so once, with a button to the list. If a step may have been done halfway, have a look before you say "try again".

When you type or click in the window it is working in, it briefly says it will wait. After you stop, it reads the window again before planning another step. Text you changed is left alone; if the job still needs that field, it asks what to change. Say "stop" while it waits to end the job. This pause never counts as approval.

Private jobs and short model requests stay in memory only. Other unfinished jobs expire after twelve hours. "Forget the last ten minutes" and "delete everything" cover the collection too.

A long request that a model works on, such as filling in a big form, is remembered the same way: your words, the steps it checked, those it could not check, and what you said no to. When it stopped, or TerpPilot was closed, say "continue", and later "go on with the task". It looks whether the same window is in front and what stands in it, and starts at the first step that is not checked. What it sent, added or ordered before is not done again unless you say yes to that. A yes from before never counts: whatever needs one is asked again. "Where did you stop?" and "forget that run" work here too. A routine that waits as well stays where it was: say its name, as in "go on with stream mode".

### Change it by voice

- "What are the steps of stream mode?"
- "In stream mode, move step 4 to the start." "Rename stream mode to show time."
- "Add mute Slack to stream mode after the OBS step." "Swap step two and three in stream mode." "Copy stream mode as game night."

If two steps fit your words, it asks which one. It changes the routine without asking for a yes, reads it back, and "undo that" takes the change back.

### Leave something out, once

"Stream mode without Discord", "stream mode, but skip step two". The routine itself stays as it is, and you hear what is left out.

### Teach it step by step

"Let me teach you a routine called podcast setup." Then say one request after the other. Each is really done, and noted if it worked. "Ignore that" takes the last one off the list, but what it did stays, "just note it, don't do it: open Twitch" adds one without doing it, and "done" saves the routine. "Forget the routine" ends it without saving, and so do 15 minutes without a step.

It does not note a step with a password, a code or a card number, nor "click 14", because next time that number can be on something else. A routine has room for 25 steps.

### Steps that wait, ask or decide

A step can also be one of these: "wait 10 seconds", "wait until it says Ready", "if it says Offline, press Connect, otherwise open Twitch", "ask me before you go on", "repeat 3 times: press Refresh", "say: we are live", or the name of another routine. Put them in when you save the routine, or later: "add wait until it says Ready to stream mode".

- **Wait until** gives up after ten minutes and stops the routine there. "Wait until it says Ready, at most 2 minutes" changes that.
- **If** can also ask for a program: "if OBS is open, mute Discord". Without "otherwise", nothing is done when it is not so.
- **Ask me** pauses the routine if you say no.

It looks at the window in front, on your PC and without a model, and never at a private one. The text there only decides which of your own steps is next. What is done is always in your words, and still asks for a yes where it would otherwise.

A routine can have several blanks: with the steps "open the chat with {who}" and "write {topic} is ready", say "send update to Sam about the launch".

### A long request, without saving anything

"First open OBS, then start the recording, after that open Twitch and finally mute Discord." With at least three parts it is done step by step, and it stops where one fails, so you can say "try again". Afterwards you can ask it to remember what it just did as a routine, with a name.

Going on with a run, moving, removing and renaming steps, teaching step by step, and the steps that wait, ask or decide are also understood in German, Spanish, French, Italian and Portuguese, but nobody who grew up with those has checked it. The rest, such as leaving a step out once or a long request done step by step, goes to the AI model there. All of this was tested in code with a made-up PC, not yet by voice on a real one.

## Show it once

"Watch me do this: send the weekly report to Sam." Do it yourself, then say "done". Later, "send the weekly report to Priya" does the same with the other name, and still asks before it sends.

It notes clicks, typing and choices. It does not note right-clicks, drags, double-clicks, terminals, password managers, or what you write in a document, as in Word or the Notepad of Windows 11. A password or a card number is never kept: when it gets there later, it waits for you to fill it in. It stops watching by itself after three minutes without a step, or fifteen in all.

**For somebody else:** say "make a lesson out of that" afterwards. You see every step before you say yes to the file, which goes into `TerpPilot lessons` in your documents. What you typed is not in it. "Copy the lesson", said within ten minutes, lets you paste the file into a mail or a chat. The other person saves it in their downloads and says "open the lesson" to their own TerpPilot. It shows them all the steps and asks, then points at one after the other, and they press.

## Tell me when

- "Tell me when the render is done." "Tell me when the download finishes."
- "Let me know when Bitcoin is above 150 thousand." With the page open.
- "As soon as it says Uploaded, open Twitch."
- "When Sam writes, read it to me." "What are you watching?"

Your words are turned into one exact condition: a text appears or goes away, a number passes a mark, a program ends, a file stops growing. From then on code watches for it, not a model, so waiting costs you nothing. The window has to stay open, and a page has to stay the one its browser window shows. If you ask for something that is so already, it tells you.

## Timers and times

- "Set a timer for ten minutes for the pasta." "How long is left?" With several running, you can name the one to cancel by the time you set: the 10 minute one.
- "Five more minutes on the pasta." "Take two minutes off." "Pause the timer." "Carry on with the timer." When several run it names them and changes nothing until you say which, and "pause all timers" is for all of them. A paused timer does not ring, also after a restart, until you carry on with it. "Pause" alone is for the music or the video. Alarms and reminders at a time cannot be changed this way. Only in English so far. If Windows' own list does not show the change, it tells you. This was tried with a stand-in for that list.
- In another time zone, an alarm for seven rings at seven there, once Windows has changed its clock. A timer for an hour still takes an hour.
- "Remind me at six to take the pizza out." "Remind me every day at nine to take my pills."
- "Wake me at half past six." "What alarms do I have?" "Cancel my 7 am alarm."
- "Remind me every thirty minutes to stretch." "Remind me on March 3 at noon to call the bank."
- "When will my stretch reminder go off the next three times?" You hear the days and the time, and just one day for a one-off.
- "Every weekday at nine, open my calendar."

They ring for up to ten minutes and stay on the bar until you say "okay", "snooze" or "stop", type it, or press one of the two buttons. "Snooze" alone is ten minutes; for another time, say the number of minutes behind it. Without a call the microphone is closed, so then type or press. A time without am or pm is a guess, so listen to what it says back.

While you are in a call with other people, live, recording or presenting, timers and reminders ring without a sound, on the bar only. An alarm still sounds.

Timers and reminders ring even when TerpPilot is closed: Windows shows them. A paused timer does not ring, also after a restart, until you say "carry on with the timer". Changing a timer changes Windows' list as well, and if that cannot be read back it tells you. "Pause" alone is always for the music or the video. These short commands are in English. (The tests use a stand-in for Windows' list.) One that comes back is on Windows' list for the next 14 times. For an alarm to wake the PC from sleep, leave TerpPilot open and allow wake timers in Windows' power settings. Things to **do** at a time, such as opening your calendar, happen only while TerpPilot is open, unless you add "even when you are closed". That works for a time of day: after your yes, Windows starts TerpPilot two minutes before, if the PC is on and you are signed in. If its time went by while the PC slept, TerpPilot was closed or a question stood open, it asks you once about everything that is late ("Should I still do it?"). Only what just shows or reads something is done by itself, up to half an hour late. "What's waiting?", "skip that one" and "do the last one first" work for what stands in line.

## Lists and notes

- "Add milk to my shopping list." Several things at once work too. "What's on my shopping list?" "Take the milk off my shopping list."
- "Add call the plumber to my to-do list." "Add sunscreen to my packing list" starts a new one.
- Tell it to take a note, and what the note is. "Read my notes."
- "Copy my shopping list." Then paste it where you want it. "Clear my shopping list" shows you what is on it and asks.

Each list is a text file in `data/lists` that you can open and change yourself. They are not the lists in your phone or in another app.

## Notes that wait for a name

- "Whenever Maria Lopez comes up, remind me she pays cash."
- For a page: have it in front, and say what to remind you of when this page comes up.
- A note on an error: mark the error or put the mouse on it, and say what to tell you the next time it comes up.

When it comes up in a window in front of you, a small note appears beside it. It stays away from private windows and games, and does not take a password or a code. "What sticky notes do I have?" "Hide my sticky notes." "Forget the note on Maria Lopez" takes it off without asking, and "undo that" brings it back.

While you are live in OBS or share your screen, a reminder still rings, but the bar and the voice only say that there is one. What it is about appears when nobody else sees your screen any more. Your sticky notes are hidden as long, and TerpPilot asks before it shows or reads out your lists, your day or your notifications.

## What it noticed

If you ask TerpPilot to open the same thing, or for the weather, within the same half hour on at least four days, or ask it for the same three things right after each other on four days (two things on five), TerpPilot can offer to do it for you. It never does it by itself and never brings it up. Ask "what have you noticed?", and then tell it to set up the first one, or say no to it. Or look in the panel under **Memory**: **Set it up** makes a routine or a schedule out of it, **No** ends that offer for good. A schedule runs while TerpPilot is open.

It counts from the start, but only what you ask it for, not what you do with the mouse, and only plain requests in English: opening an app, a site or a folder it knows, the sound, dark mode, a window's place, the weather. The counts stay on your PC for 30 days at most. [What it never counts](PRIVACY.md#what-it-learns-from-you). It was tried on made-up days so far, not on months of real use. "Stop noticing" switches it off and deletes what it counted, also which offers you settled. "Start noticing" switches it back on.

## Memory

"Remember that my dog is called Biscuit." It keeps what you tell it to remember, as plain text on your PC. Ask "what do you remember about me?" or "what do you know about my dog?", and take things back with "forget that my dog is called Biscuit" or "forget everything about my dog". [What else it learns, and how to forget all of it](PRIVACY.md#what-it-learns-from-you).

### What it knows after a week

- **Your pages.** "Remember that my board is on Trello", or on a page: "Remember this page as my bug list." Then "open my board" works from anywhere, at once.
- **Your browser.** "No, always in Brave", said after a page came up in another one. It opens there again, and from then on every page does. "Always open my board in Chrome" is about that one only.
- **Your people.** "Message Sam that I'm late." The first time it asks in which app. Name the app yourself once, and it does not ask. "Sam is on Discord now" changes it. Sending still needs your yes.
- **What you had open.** "The pull request from yesterday." An issue, a repo, a Google doc or sheet, an article, a video, a coin or any page works too, also from this morning, last night or Monday. It knows only pages you asked it something on, for as long as the logs stay, and asks if there were several.
- **Like last time.** Say that behind any request, and your AI is told what was done the last time you asked for that.
- **Your usual.** "The usual." The first time it asks what that is. What you ask for next becomes your usual, an ordinary routine.
- **Your windows.** "Remember this as my editing setup", and later "my editing setup". Apps that are closed are opened, and each window goes to its place.

All of this stands in the panel, under Memory, Routines or the saved layouts, where you can delete it. English only for now.

### Your names, and your apps

- "Remember that when I say the studio I mean OBS." "Remember that I call Discord the den."
- "Remember that my browser is Brave." "Remember that I use Spotify for music." "Remember that I prefer Proton Mail for email."

From then on "open the studio", "switch to my music app", "close the den" and "put my editor on the left screen" work at once, without an AI model. The kinds it knows are browser, music, mail, notes, editor, calendar, chat, terminal, video player and files. The app has to be installed, and to move or close it, it has to be open. If it opens the wrong app for a name you never explained, say "no, I meant OBS", and it knows from then on. If you had told it something else before, tell it the new one the same way: that takes the place of the old note.

These are ordinary notes. When you name another browser as yours, that takes the place of the old one, and what you change or delete in the panel under Memory changes this too. If something on the screen or an app is really called that, it goes first. If two notes give one name to different apps, or one is only about work, TerpPilot does not guess, and the AI model decides. This works at once in English; in other languages the AI model takes it. Such a name only opens, shows, moves or closes an app. Anything that sends, buys or deletes asks you as always.
