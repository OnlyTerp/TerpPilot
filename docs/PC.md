# Windows, files and clips

## Windows and sound

- "Put Chrome left and Discord right." "Move this to my other monitor." "Hide everything."
- "Keep this window on top."
- "Save this layout as my streaming setup." Later: "Put up my streaming setup."
- "Switch the sound to my headphones." "Turn Discord down to 30." "Mute my mic."
- "Dark mode." "Open the Bluetooth settings." "Why is my PC so slow?"
- "Lock the PC." Restarting and shutting down ask first.

## Files

- "Find the PDF I downloaded yesterday." Then "open it", "show me where it is", "rename it to invoice March" or "move it to Documents".
- "Find the document about the lease I opened yesterday." It looks inside documents as well.
- "Clean up my downloads." It sorts them into folders by kind, or by month if you say so. Second copies, ZIPs that are unpacked already and installers older than a month go into the Recycle Bin. You see the plan first, and nothing is deleted for good. "Put my downloads back" undoes it.
- "Take a screenshot of this window." "Zip this folder." "Unzip it."

Deleting always asks, and goes to the Recycle Bin. Emptying the bin asks too, and that is for good. If a file would replace another one, it asks too.

## Look after the PC

- "My printer is offline." "My Wi-Fi keeps dropping." "No sound." It looks for the cause first. Each repair waits for your yes, and Windows may ask for its permission too. It never deletes or installs anything for this.
- "What's eating my space?" only looks. "Free up space" shows you second copies, old installers and unpacked ZIPs, and puts them in the Recycle Bin after one yes. The space is free once you empty the bin.
- "What starts with Windows?" Then "stop Discord from starting with Windows". The program stays installed.
- "Install VLC." "What needs updating?" "Update everything." "Uninstall VLC." This goes through winget, Windows' own package manager. You see the exact program and version first, and your yes also accepts its licence. "Undo that" does not bring back a program you removed.
- "Turn off the ads in Windows." "Show file endings." "Bring back the old right-click menu." You see each setting as it is and as it will be before you say yes. "Put my Windows settings back" works weeks later too.

## Clips

- "Cut the first ten seconds off my last recording and add subtitles."
- "Make it vertical and small enough for Discord, 10 MB."
- "Take the silent parts out." "Turn the last five seconds into a GIF."
- "Get me a good picture for the thumbnail."
- "Make three short vertical clips of the best parts with small white subtitles." It shows you which parts, and asks first.

Ask for everything in one sentence and it is done in one go, in the background. **The original is never changed**: the result is a new file next to it. This needs [ffmpeg](https://ffmpeg.org).

## Reading and listening

- "Read this page to me." "Skip this part." "Go on where you stopped."
- "Give me the short version of this video." "Jump to where he talks about the price." On YouTube, from the video's own transcript.
- "What did he just say?" about whatever is playing. This is **off** until you turn on "Hear what the PC plays" in Settings, because it hears the other people in a call as well. It keeps the last three minutes in memory during a call, while captions are on, or while you have it listen for a name, and never on disk.
