# One row by hand, the rest without a click

An experiment, not a part of TerpPilot. Nothing in `src/` uses it.

You enter one row of a list into a web app. The machine watches what the browser sends, works out how the request follows from the row, and sends the other rows itself. No model is asked, and nothing is clicked.

1. **Watch one.** The request of the row that was entered by hand is taken apart. Every part gets all the explanations that fit: always the same, a column written some way, an id looked up in what the page had read, a one-time value, a new uuid.
2. **Let the app be the judge.** More rows are filled into the real page, and the save is stopped before it leaves the browser. What the app would have sent shows which explanations were luck. The rows asked about are the smallest, largest, longest and oddest ones, then every row for which the explanations left still disagree, then five picked over the list.
3. **One yes.** All requests are made and shown before anything is sent. A name that fits two entries is set aside.
4. **Send,** one at a time. The app's own answer says whether it took the row.

If the learner cannot explain a part, it does not guess: the app itself makes each request, held, and those go out after the yes.

| File | |
|---|---|
| `wire.js` | one tab at the network: `watch` or `hold` |
| `learn.js` | from rows and requests to a recipe |
| `run.js` | one app, start to end, judged by the app's own database |
| `shadow.js` | he just works, and the learner guesses each request before the save |
| `drive.js` | what a hand does in each app |
| `traps.js` | four small apps made to break it |

`node run.js pocketbase 200` runs one, with Django's admin on port 8001, PocketBase on 8002 and Directus on 8055, each with 40 customers and an invoice table, all in `$WIRE_LAB`. The traps need only `node traps.js` first: `node run.js signed 200`. `--every` rehearses every row before the yes.

## Known limits

- **A rare rule goes unseen.** In the trap `rare`, one customer gets an extra field and the server does not complain when it is missing. Without `--every`, 5 of 200 rows went in without it. With it, none.
- **One save, one request.** A job that needs several linked requests is refused.
- **Only new entries were tried,** not changes to old ones, and no files.
- **Messages over a WebSocket are not held.** Neither is a page that changes something with a plain GET.
- **The app's session is used as it is.** A site may forbid this. It is for apps the person chose, never for banks or payments.
- `drive.js` and the apps were set up by the one who wrote the learner. No live site has been tried.
