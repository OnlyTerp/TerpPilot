# Making games by voice

With Godot in front, say what you would otherwise click through docks for. TerpPilot does it inside the editor, in the background, and most of it without an AI model. Tried in the real Godot 4.8 on Windows with one small 2D project; 4.2 is the oldest it is written for. Speak English to it.

## A small game from one sentence

With a project open in Godot 4, say what you want to play. Try:

- “Make me a little platformer with three levels and coins.”
- “Make a top-down game where a mouse sneaks past sleeping cats, grabs crumbs and hides under the table.”
- “Build a 3D game where a little boat sails across a lake, collects lanterns and steers around rocks.”
- “Make a clicker game where I bake cookies, buy an oven and hire elves.”
- “Make a puzzle game where a penguin slides across the ice and collects fish.”
- “Make a top-down farm game where I feed chickens, water crops and sell eggs at a market stall.”

It shows what it is going to build and asks. After your yes it builds the game in a new folder, plays it from the title to the end in a separate Godot window off the screen, and only then puts it into your project. Open the scene it names and press **F6**.

Then change it: “Make the jumps higher.” “Add a boss at the end.” “Make it night.” “Add three more coins.” “Five lives.” Each change is played through again and asks first. “Undo that” brings the version before back. If you worked on the game yourself since, your version stays and the changed one goes beside it.

**What it can make**

- **Walking about:** platformers (across, up a tower, or running by itself), top-down games, dungeons with rooms, mazes, mowing a field, races.
- **In 3D:** worlds, islands to jump across, downhill runs, mazes, races, fishing off a pier, and mazes in first person.
- **On one screen:** falling and flying shooters, invaders, brick breaker, pong, snake, road crossing, flappy, whack, stacking, rhythm, tower defence, fishing and farming.
- **Puzzles:** pushing crates, sliding on ice, pipes, connecting dots, mirrors, memory, match three, number tiles, lights, falling blocks, sorting on a conveyor belt, quizzes, connect four and tic tac toe.
- **Clickers** with things to buy, customers and a prestige button.

Ask for extras in the same sentence: a boss, checkpoints, keys and locked doors, a shop, things to do like feeding or mining, a minimap, a hint key, a fuel gauge, rain or snow, day and night, a stopwatch, a high score list, or a hat for the hero. Every game has a title screen, settings, pause, sounds and music.

**What it leaves out it tells you.** “Pirate Cat can be played. Everything but this: the grappling hook.” For a rule it has no ready piece for, it may write a small script from a short list of allowed words. The rule stays only if it was seen working in the test.

**Good to know**

- An unusual wish often comes out with something missing. You hear what it is before you play.
- The pictures are simple figures drawn by the program, and the sounds are made by it too. There are no downloads.
- The scenes and scripts are ordinary Godot files. Levels are separate scenes, and names, numbers and figures are in the Inspector.
- The test shows that the game can be won, lost and started again. It cannot tell you whether it is fun.
- Plain wishes are read on your PC. For others the sentence goes to the AI model you have set up, never your project.
- Speak English to it. It makes its own small games and does not add parts to a game you made yourself.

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

- **It asks** before it builds or changes a game, before it removes a node, before it hands work to an agent, and before the helper goes in or out. Scene edits remain unsaved. Input changes write project settings immediately; undoing them writes the old settings back.
- **Importing** copies. Programs in a folder or zip are left out, and nothing in the project is replaced.
- **Exporting** needs Godot's export templates, about 1.3 GB. If they are missing, it opens Godot's own window for them. The build goes to the folder in your export preset, or else to `build`. It makes a preset when there is none.
- **A new key** in the input map does nothing by itself. A script has to ask for it, and you are told the line.
- **Tested on a small 2D project:** the Godot 4.5.1 Linux editor, including grouped Inspector edits, node creation and undo. **Not tried:** Godot in another language, 3D scenes and C# projects. In Godot 4.2, 4.3 and 4.7 the helper was only seen to load.

## Unity and Unreal

**Not tried in the real editors.** [Unity and Unreal preview: setup, limits and a five-minute check](EDITORS.md). Without the new helpers it can still read errors from the editor logs, find project files and press [known shortcuts](KNOWN.md).
