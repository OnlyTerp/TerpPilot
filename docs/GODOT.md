# Making games by voice

With Godot in front, say what you would otherwise click through docks for. Tried with small 2D projects in Godot 4.5 and 4.8 on Windows; 4.2 is the oldest it is written for. Speak English to it.

## A small game from one sentence

With a project open in Godot 4, say what you want to play. Try:

- “Make me a little platformer with three levels and coins.”
- “Make a top-down game where a mouse sneaks past sleeping cats, grabs crumbs and hides under the table.”
- “Build a 3D game where a little boat sails across a lake, collects lanterns and steers around rocks.”
- “Make a clicker game where I bake cookies, buy an oven and hire elves.”
- “Make a puzzle game where a penguin slides across the ice and collects fish.”
- “Make a top-down farm game where I feed chickens, water crops and sell eggs at a market stall.”

It shows what you named and what kind of game it becomes, and asks. After your yes it builds the game in a folder of its own and plays it from the title to the end without a window. If that test stalls twice, your project stays as it was. It takes pictures in a separate short run off screen. If that fails, it tells you and you still get the game. Then it puts the game in your project, opens the scene in your editor and starts it. You hear which folder it is in. Keep the project open. You can give another order meanwhile: it waits its turn and gets its own answer.

You may change your mind in the middle: “Make a platformer with a fox, no wait, a cat, that collects fish.” Only the cat counts.

Then change it, also while the game runs in front: “Make it faster.” “More enemies.” “Make the fox a cat.” “Add a second level.” “Add a boss at the end.” “Make it night and give me five lives.” The changed game comes up in place of the one you play. Each change is played through again and asks first. “Undo that” brings the version before back. If you worked on the game yourself since, your version stays and the changed one goes beside it.

**What it can make**

- **Walking about:** platformers (across, up a tower, or running by itself), top-down games, dungeons with rooms, mazes, mowing a field, races.
- **In 3D:** worlds, islands to jump across, downhill runs, mazes, races, fishing off a pier, and mazes in first person.
- **On one screen:** falling and flying shooters, invaders, brick breaker, pong, snake, road crossing, flappy, whack, stacking, rhythm, tower defence, fishing, farming and soccer (or hockey).
- **Puzzles:** pushing crates, sliding on ice, pipes, connecting dots, mirrors, memory, match three, number tiles, lights, falling blocks, sorting on a conveyor belt, quizzes, connect four and tic tac toe.
- **Clickers** with things to buy, customers and a prestige button.

Ask for extras in the same sentence: a boss, checkpoints, keys and locked doors, a shop, things to do like feeding or mining, a minimap, a hint key, a fuel gauge, rain or snow, day and night, a stopwatch, a high score list, a hat for the hero, a tide or lava that rises, fog that thins as you walk, a ghost of your best time, a pet that comes along, slimes that wander at random, a dungeon with twelve rooms, or a town that grows while you click. Every game has a title screen, settings, pause, sounds and music.

**It tells you what became of everything you named.** “You can play Pirate Cat: parrot, ship masts, coins. Not in it: the grappling hook.” It says “ready” only when each thing you named was seen in the test, doing what you said. A name or a line of text on the screen does not count. If one thing could not be settled, it says “not sure”. If it cannot make out your wish at all, it builds nothing and asks for it again, instead of making some other game. For a rule it has no ready piece for, it may write a small script from a short list of allowed words. The rule stays only if it was seen working in the test.

**Good to know**

- An unusual wish often comes out with something missing. You hear what it is before you play.
- The pictures are simple figures drawn by the program, and the sounds are made by it too. There are no downloads.
- The scenes and scripts are ordinary Godot files. Levels are separate scenes, and names, numbers and figures are in the Inspector.
- The test shows that the game can be won, lost and started again. It cannot tell you whether it is fun.
- Plain wishes are read on your PC. For others the sentence goes to the AI model you have set up. After the test it also gets a log of what the new game did and up to four pictures of it. It never gets your project.
- Speak English to it. It makes its own small games and does not add parts to a game you made yourself.

## The first time

You don't need a helper to make a game as above, open a script or scene, run or stop the game, read a logged error or work with saved files. Try "Read me the player script" or "Set speed in player.gd to 300". A change like that goes straight into the file if there's one matching value. "Undo that" puts the old value back unless the file has changed since.

For work on live nodes and Inspector values, TerpPilot may offer its helper once per project. If you say no, it puts nothing in, tells you so, and works in Godot's own window instead, with its menus, clicks and keys. That is slower, and Godot comes to the front for a moment each time. If you say yes, Godot closes (it asks you about unsaved work itself), a folder `terppilot` goes into the `addons` of your project, and Godot opens again to continue your request.

The helper is one readable script. It opens no port, runs nothing that is sent to it, and only answers TerpPilot on this PC, through files in the project's `.godot` folder. If you share the project with others, leave that folder and its line in `project.godot` out of what you commit. "Take your helper out of this project" removes both.

## What you can say

| | Say |
|---|---|
| **Run** | "Run it." "Just run this scene." "Run it again." "Kill the game." These also work from your code editor: "Run the game." |
| **What went wrong** | "Why did it crash?" "Read me the error." "Take me to that line." |
| **Nodes** | "Add a camera to this." "Give it a timer and call it attack timer." "Put a collision shape on that, a circle." "Add three more coins." "Rename this to boss." "Dupe this one." "Get rid of that one." |
| **Scripts** | "Stick the coin script on this." "Make a new script for this, call it door." |
| **Missing node** | "Run the game, then fix the $Points path in Start.gd to Tally." With the helper, it checks the debugger line against the open scene and asks before changing the script. This is for a single `$Name.` reference in the root script pointing at a direct child. Save and run again to check it. |
| **Values** | "Set the speed to 300." "Make it twice as big." "Move it up a bit." "Hide this for now." "Make this guy green." "Set the spawn timer to two and a half seconds and make it autostart." |
| **Several changes** | "Make the leftmost sprite a bit bigger and move it up 5 pixels." "Double Player's speed and halve Enemy's speed." |
| **Match** | "Make Gate the same size as the other sprite." "Copy the material from Wall to Gate." "Apply the Copper material to Door." |
| **Scenes, UI and particles** | "Instantiate the Coin scene." "Create a button called Retry and make it say Try Again." "Make Sparks play twice as fast." "Set the particle count of Sparks to 40." |
| **Find** | "Open the pause menu." "Go to line 20 in the enemy script." "Where's that jump sound?" "Which scenes use the coin?" |
| **Keys** | "Add a dash button, put it on shift." "Let me jump with W too." "What key is jump on?" |
| **Collisions** | "What does this collide with?" "Why does he walk right through the enemies?" "Make it hit the enemies too." |
| **In and out** | "Import the pixel kit folder from my downloads." "Export it for Windows." |
| **From a sheet, a recording or Blender** | "Cut the fox sheet from my downloads up and let it run on the player, ten frames a second." "Play the boing sound each time the player jumps, a bit quieter." "Put the crate from Blender under Props, one meter tall, on the ground next to the barrel." |
| **Your coding agent** | "Give this error to Claude and have it fix it." It gets the error, the lines around it and the files that belong to it, after your yes. |

"This" and "it" are what you selected in the scene. Say it wrong and mend it in the same breath: "make the jump velocity minus 450, no wait, minus 500."

For changes to nodes in the editor, "Undo that" takes back what TerpPilot did, as long as you changed nothing in Godot since. Several Inspector changes in one sentence, including moves, share one Ctrl+Z. So do several node additions, or a new node or scene instance with its initial settings: "Instantiate the Coin scene as Bonus at 50, 80." Input Map changes use Godot's project history. File operations are separate.

"It" in the next part means the last node you named. Left and right use the scene's horizontal axis, not the view. Red, green and blue use tint, not pixels in a texture. Use unique names for materials and saved scenes. If a description matches more than one node, select the one you mean.

When you change a child of a scene instance, such as a pickup's sound player, the helper turns on **Editable Children** for that instance. Saving the level keeps the change there, not in the original scene. Undo takes back the setting too if the helper turned it on. If several sound files have the same name, give the path from the project folder.

For an older helper, ask to take it out, then approve installation of the new one when prompted. Save the project before restarting.

## From other programs into the game

- **A sprite sheet:** it reads the columns and rows off the picture if the frames have gaps between them, else it asks. Say which frames, how fast, and "back and forth" if you want that.
- **A sound when something happens:** a button, a jump, touching something, a key of the input map, a timer, a signal of your own script, or the start of the scene. Name several files and it takes one at random each time. For a jump, a touch or a key it puts one small script, `plays_when.gd`, on the sound player.
- **A model from Blender** needs the [Blender add-on](APPS.md#game-props-in-blender). It exports a copy and leaves your Blender file as it is. With the level open and Blender in front, try “Put the taxi next to the house.” A name takes priority over the selection. It uses the player’s height to size familiar models, or takes the size you give. Unrecognised objects keep their size. Cars, furniture and trees are solid unless you ask otherwise. Say “Smaller”, “Bigger” or “Solid” within two minutes while the one model is still selected in the unchanged scene. For a character, preview its walk in Blender, then try “The mage should walk when I press W.” Review the proposed key script first.
- Files are copied into the project, next to others of their kind. The originals stay. In such a job it changes only nodes that you named or that it made itself, and it saves only this scene.

## Good to know

- **It asks** before it builds or changes a game, before it removes a node, before it hands work to an agent, and before the helper goes in or out. Scene edits remain unsaved. Input changes write project settings immediately; undoing them writes the old settings back.
- **Importing** copies. Programs in a folder or zip are left out, and nothing in the project is replaced.
- **Exporting** needs Godot's export templates, about 1.3 GB. If they are missing, it opens Godot's own window for them. The build goes to the folder in your export preset, or else to `build`. It makes a preset when there is none.
- **A new key** in the input map does nothing by itself. A script has to ask for it, and you are told the line.
- **Tested on a small 2D project:** the Godot 4.5.1 Linux editor, including grouped Inspector edits, node creation and undo. **Not tried:** Godot in another language, 3D scenes and C# projects. In Godot 4.2, 4.3 and 4.7 the helper was only seen to load.

## Pictures and sounds for the game

This works in File Explorer, for any engine and with none open. Select the files, keep that window in front and say it. The files you selected stay as they are: the new ones go beside them. When there are several, you see the list first.

- **Pictures:** "Turn these into a sprite sheet." "Make all of these 1024 and power of two." "Cut the background out." The last one needs a plain background.
- **Sounds:** "Cut the silence off these sounds." "Make this sound loop." "Convert these to OGG." All three need FFmpeg. If it is missing, say "install ffmpeg" and start TerpPilot again.
- **Looking:** "Which textures are too big for Roblox?" lists those with more than 4096 pixels on a side. "Where is this sound used?" looks through the scripts and scenes in that folder and below it.
- **Names:** "Rename them like the others." makes copies with names that go on from Rock_01, Rock_02.

It was tested with made-up files, not yet by somebody with a real game.

## Unity and Unreal

**Not tried in the real editors.** [Unity and Unreal preview: setup, limits and a five-minute check](EDITORS.md). Without the new helpers it can still read errors from the editor logs, find project files and press [known shortcuts](KNOWN.md).
