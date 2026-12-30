# Check who takes a request

In the isolated Linux lab (Python 3.12+, lab dependencies, no network, no accounts or user data), run from the checkout:

```sh
python lab/routes.py BASE NEW
```

Use two local git revisions, or two unpacked build directories. A build needs `src`, `VERSION`, `addons/{build,trace,codefind}`, `lab/here.py`, `lab/handsfree_guide_test.py`, and `lab/testpc.py` if present. Use the gate's `lab/elsewhere`, `route_edits.py`, `route_answers.json` and `routes.tsv` with **both** builds. Run only trusted builds. The subprocess guards are not a sandbox.

Each row is a fresh spoken request with the named app in front, no active job or prior conversation. `--godot-helper` supplies a read-only scene with Player selected instead of an absent helper. The same clock is used for relative timers. This is dispatch coverage, not a Windows, live-helper, approval or completion test.

Only changed rows go to stdout, worst first. Fields are tab-separated: verdict, row number, work category, ordinary (`R`) or near neighbour (`N`), app, request, expected route, old first taker and step, old end, new first taker and step, new end. `--save map.tsv` includes unchanged rows. `-` means no downstream execution was probed. The counts go to stderr.

* **1**: a changed route is wrong, refused or falsely claimed completion, or more than 1% of all requests spent a model question before handing back untouched. A safe return to the general planner is not a wrong action. An explicit clarification is shown separately.
* **2**: missing test-brain evidence or invalid arguments. Resolve missing evidence even if wrong rows already produced exit 1. A traceback or timeout is not a verdict.
* **0**: no gate failure among changes. An unchanged bad match is not a new regression.

`routes.tsv` contains 3,000 test-brain requests across 30 work categories (1,000 requested as near neighbours), then 298 distinct follow-up cases for Studio, Blender and Terminal. The last column is the accepted specialist signature or `brain` for requests left to general planning. Review both the wording and the step, including arguments: signatures distinguish taker, action, editor operation, Godot setting and tab target, not every argument. New correct specializations need a reviewed expectation, not an automatic rebaseline.

For open-code edits the gate replays test-brain on in-memory Python, GDScript and Lua documents through the build's edit code. No real clipboard, file, game or editor receives a change. `changed` is a synthetic buffer change, not proof that the edit solves the task. `handed back untouched` costs one model call; `asked` is a clarification. Answers are keyed by SHA-256 of the exact prompt. `--prompts missing.json` exports unmatched synthetic prompts. Inspect them, run those exact prompts individually through the authorized test-brain service at its rate limit, and store the raw answer strings under their matching keys in `route_answers.json`. Never substitute an empty answer to simulate a handback.
