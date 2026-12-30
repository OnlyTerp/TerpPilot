# Making games by voice

With Godot in front, say what you would otherwise click through docks for. TerpPilot does it inside the editor, in the background, and most of it without an AI model. Tried in the real Godot 4.8 on Windows with one small 2D project; 4.2 is the oldest it is written for. Speak English to it.

## A playable game or a part to try

With a project open in Godot 4, try:

- “Make me a little platformer with three levels and coins.”
- “Add an enemy that patrols.” “Give me a main menu.”
- “Make a maze with five gems.” “Make a game where I dodge falling blocks for thirty seconds.”
- “Build a game where I break bricks with a paddle and a ball.” “Make a runner with spikes.”
- “Give me a level selection screen.” “Add a slime hopping back and forth on a ledge.”
- “Make a guard that patrols and chases me within range.” “Give me a title screen with a high score label.” That score lasts until the game closes.

These are small 2D games with a fixed set of rules, not a way to ask for any game or art style. Try the platformer, maze, road or river crossing, ship, paddle, growing snake, crates or planting games. If a rule isn't available, ask for a simpler version. The title menu has keyboard navigation, settings and credits. Level selection unlocks levels within the current run, not across sessions.

For less familiar combinations the assistant can ask your configured brain to select scenes and settings from your words. The brain can't supply files, scripts or commands. Try “Build a platform game with a guide and a shop.” Press E to talk or spend collected coins for an extra life. Ask for checkpoint saving to store progress in the game's local data folder and press L to restore it. There's also a simple first-person 3D corridor: WASD to walk, Q/E to look.

Review the plan and the new folders before saying yes. **These are new scenes, not edits to your current level.** An enemy or a menu comes with a playable example. A follow-up in the same editor uses the last plan to make a new version, not any changes you made by hand. Say “stop” to interrupt a test, then “make that two levels instead.” A change needs a new yes.

TerpPilot builds each part with ordinary Godot scenes, GDScript and its own drawings. It plays a copy with keys in a separate Godot window off screen, checks pictures and the game state, and saves only the parts that passed. It tries at most three layouts per part. That proves the new scenes on their own, **not** that your startup scripts, input settings or other scenes work with them. No asset downloads, changes to your main scene, Git operations or publishing.

Open the scene it names and press **F6**. With the helper below it can open the scene for you; say “run this scene.” Use the arrows or A and D, Space to jump, P to pause, Enter to retry, R to start over. Collect every pickup to unlock the yellow flag. Use “undo that” for the new folders; it asks before moving each unchanged part to the Recycle Bin. Later parts use the earlier scenes, so keep their folders together.

## The first time

The first edit inside the editor asks: **"Put my small helper into the project and start Godot again?"** After your yes, Godot closes (it asks you about unsaved work itself), a folder `terppilot` goes into the `addons` of your project, and Godot opens again. Without the helper you can still build the new scenes above, run and stop the game, look for files and export.

The helper is one readable script. It opens no port, runs nothing that is sent to it, and only answers TerpPilot on this PC, through files in the project's `.godot` folder. If you share the project with others, leave that folder and its line in `project.godot` out of what you commit. "Take your helper out of this project" removes both.

## What you can say

| | Say |
|---|---|
| **Run** | "Run it." "Just run this scene." "Run it again." "Kill the game." These also work from your code editor: "Run the game." |
| **What went wrong** | "Why did it crash?" "Read me the error." "Take me to that line." |
| **Nodes** | "Add a camera to this." "Give it a timer and call it attack timer." "Put a collision shape on that, a circle." "Add three more coins." "Rename this to boss." "Dupe this one." "Get rid of that one." |
| **Scripts** | "Stick the coin script on this." "Make a new script for this, call it door." |
| **Values** | "Set the speed to 300." "Make it twice as big." "Move it up a bit." "Hide this for now." "Make this guy green." "Set the spawn timer to two and a half seconds and make it autostart." |
| **Several changes** | "Make the leftmost sprite a bit bigger and move it up 5 pixels." "Double Player's speed and halve Enemy's speed." |
| **Match** | "Make Gate the same size as the other sprite." "Copy the material from Wall to Gate." "Apply the Copper material to Door." |
| **Scenes, UI and particles** | "Instantiate the Coin scene." "Create a button called Retry and make it say Try Again." "Make Sparks play twice as fast." "Set the particle count of Sparks to 40." |
| **Find** | "Open the pause menu." "Go to line 20 in the enemy script." "Where's that jump sound?" "Which scenes use the coin?" |
| **Keys** | "Add a dash button, put it on shift." "Let me jump with W too." "What key is jump on?" |
| **Collisions** | "What does this collide with?" "Why does he walk right through the enemies?" "Make it hit the enemies too." |
| **In and out** | "Import the pixel kit folder from my downloads." "Export it for Windows." |
| **Your coding agent** | "Give this error to Claude and have it fix it." It gets the error, the lines around it and the files that belong to it, after your yes. |

"This" and "it" are what you selected in the scene. Say it wrong and mend it in the same breath: "make the jump velocity minus 450, no wait, minus 500."

"Undo that" takes back what TerpPilot did, as long as you changed nothing in Godot since. Several Inspector changes in one sentence, including moves, share one Ctrl+Z. So do several node additions, or a new node or scene instance with its initial settings: "Instantiate the Coin scene as Bonus at 50, 80." Input Map changes use Godot's project history. File operations are separate.

"It" in the next part means the last node you named. Left and right use the scene's horizontal axis, not the view. Red, green and blue use tint, not pixels in a texture. Use unique names for materials and saved scenes. If a description matches more than one node, select the one you mean.

For an older helper, ask to take it out, then approve installation of the new one when prompted. Save the project before restarting.

## Good to know

- **It asks** before it removes a node, before it hands work to an agent, and before the helper goes in or out. Scene edits remain unsaved. Input changes write project settings immediately; undoing them writes the old settings back.
- **Importing** copies. Programs in a folder or zip are left out, and nothing in the project is replaced.
- **Exporting** needs Godot's export templates, about 1.3 GB. If they are missing, it opens Godot's own window for them. The build goes to the folder in your export preset, or else to `build`. It makes a preset when there is none.
- **A new key** in the input map does nothing by itself. A script has to ask for it, and you are told the line.
- **Tested on a small 2D project:** the Godot 4.5.1 Linux editor, including grouped Inspector edits, node creation and undo. **Not tried:** Godot in another language, 3D scenes and C# projects. In Godot 4.2, 4.3 and 4.7 the helper was only seen to load.

## Unity and Unreal

**Not tried in the real editors.** [Unity and Unreal preview: setup, limits and a five-minute check](EDITORS.md). Without the new helpers it can still read errors from the editor logs, find project files and press [known shortcuts](KNOWN.md).
