# Drawing and teaching

<p align="center"><img src="media/diagram.png" alt="A diagram drawn by TerpPilot: orbit is about sideways, not up" width="860"></p>
<p align="center"><sub>One sentence, about 15 seconds, no touch-up: "Draw me a diagram of how a rocket gets to orbit."</sub></p>

## Draw on what you are looking at

- "Circle the subscribe button." "Underline the second paragraph." "Cross that out."
- "Draw an arrow to the export button and write: start here."
- "Draw a cat."

A mark sticks to its thing: scroll, and it goes along. "Undo that", "make it red" and "clear the drawings" work as you would think.

## Whole diagrams

- "Draw me a flowchart of how a refund works."
- "Make a timeline of the space race." "Make a pie chart of these numbers."
- "Make it simpler." "Take the last one away." "Add a cache in front of the database."

The model decides what the picture says. Code does the layout, so boxes do not overlap and arrows go around things. If [Excalidraw](https://excalidraw.com) is in front, it draws there, with real shapes that you can move afterwards. Otherwise you get a board over the screen.

In Paint it draws things and plain shapes, not whole diagrams: say "Open Paint and draw a cat", or have Paint in front. The drawing is pasted onto the page step by step, clear wherever nothing is drawn, in a place where the page is white.

## Explain it to me

"Explain how a heat pump works, draw it." It talks and draws at the same time, step by step. Cut in with a question whenever you like.

<p align="center"><img src="media/explain.png" alt="Photosynthesis: sunlight, carbon dioxide and water go into a leaf, sugar and oxygen come out" width="760"></p>

The picture takes the form that fits the question:

| Ask | You get |
|---|---|
| "How does the heart pump blood?" "What are the parts of a cell?" | The thing itself, drawn large, with its parts named |
| "Why is the sky blue?" "Explain photosynthesis." | A scene: things in their places, and what goes from one to the other |
| "How does a vaccine work?" "Explain the water cycle." | Steps in a row, or in a circle when it starts again |
| "What is a DNS lookup?" | Who asks whom, from top to bottom |
| "How does a mortgage pay down?" "Explain supply and demand." | Bars, curves or shares, with the point that matters marked |
| "Draw a plan of my living room, 5 by 4 metres." | The room from above, to scale, with a door that opens |
| "Draw me a train trip through Italy." | A map with the way drawn in |
| "Explain the offside rule." "Show me what a fork in chess is." | A pitch, or a board with the moves |
| "Draw why a lamp lights up." "How does a neural network learn?" | A circuit, or a network |
| "Make a timeline of the space race." "Draw me tea or coffee, side by side." | A timeline, or two sides point by point |

White is what is there. Lime is what to follow: what moves, or the answer. Red and blue stand for a real difference, such as hot and cold. The one line in handwriting at the bottom is the one to remember.

The AI model only says what is in the picture. Places, sizes and spacing are worked out on your PC, so also a small local model gets words that never overlap. What it says can still be wrong or thin: a model of 4B often is, so ask a bigger one for what matters.

## Show me how

"Show me how to turn on dark mode here." This time you do the clicking. It points at the next button, says one line, notices that you pressed it and goes on.

| Say | |
|---|---|
| "Where is the export button?" | Only points at it |
| "Again." "Why?" "Back." "Skip this." | As with a patient friend |
| "Do this one for me." "Do the rest." | It takes over |
| "Do it for me, slowly, turn on auto save." | It shows each step, says it, then does it. What sends, buys or deletes still asks first |
| "What does this button do?" with your mouse on it | One or two sentences about that control. If it cannot tell, it says so |
| "I'm lost, what now?" | What is open in front of you, and the way back |

It also works in programs that draw their own window, such as Blender and Godot, if your AI model sees pictures. There it can take one icon for another, so read the line before you click. If you click something else, it tells you what that was and goes on from there.

### With the keyboard alone

"Show me how to change the theme with the keyboard." You get one key or shortcut at a time, all in words: which control has the focus, what to press, and where you landed. It goes on only when the window says that the focus moved or the step is done, and it presses nothing itself. While a guide is open, ask for the same with the keyboard and it starts over that way.

A shortcut comes from the window if the window names one for that control. One that only the AI model knows is called a guess. Otherwise it is Tab and the arrows, and always so for a control that deletes, sends or buys. If the step itself is a shortcut that can do that, it warns you first. A window that does not name its controls cannot be done this way, and it says so.

Tried with a stand-in for the window and the model, not yet in real programs, and with no screen reader. A screen reader has keys of its own, which may change what a key does.

## Follow a video

"Follow this video with me." It stops a YouTube video after each step. If you do it in a program, it points at the place there and goes on when you did it. With cooking or a guitar, say "next". "Again", "go back a step", "skip this one" and "which step is this?" work too, and "let it play" ends the stops. It needs a video with captions.

## Test me

"Cover the important words and test me." On a web page it covers up to 12 words, reads you each sentence with a gap, and takes the cover off when you say the word. "Give me a hint" and "skip it" help, "stop the quiz" ends it. In a PDF it cannot cover anything, so it only asks. The text goes to your brain.

What you missed is kept on your PC. Another day, say "test me on what I missed". It does not remind you by itself.

## Good to know

- Whole diagrams are the hardest thing it does. With a small local model they can come out odd or empty: give hard questions a bigger one, see [LOCAL.md](LOCAL.md#fine-tuning-the-settings).
- Drawing over the screen needs TerpPilot's own window (Electron). If setup could not get it and TerpPilot opened in Edge, that part is missing.
- Streaming? Switch off "Show in recordings and streams" in Settings. That hides the bar and all drawings from OBS and screen shares. You still see them.
