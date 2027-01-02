# TerpPilot in Tide and SkyBench

Two benchmarks that other people made and keep. [Tide](https://github.com/RealtimeAgents/tide) plays a finished product in a virtual machine of its own, with the tasks of Realtime-Bench 1.5. [SkyBench](https://github.com/0xtigerclaw/skybench) has an assistant fill in a job application from a CV. What each needs to run TerpPilot lies in `bench/`. [Our own test](BENCHMARK.md) is another one.

**There are no results here yet.** The adapters were checked against the real door for other programs with pretend work behind it, and the Yes and No buttons on the real bar. Nobody has played a whole episode in Tide's virtual machine with them, neither on Windows nor on a Mac.

| | Mac | Windows |
|---|---|---|
| Folder | `bench/tide/mac` | `bench/tide/windows` |
| Version | 0.2.1 | 0.5.4 |
| Model | `gpt-6.2-sol` on a ChatGPT plan, `openai/gpt-6.2-sol` with OpenRouter | `gpt-6.2-sol` on a ChatGPT plan, `anthropic/claude-sonnet-5.6` with OpenRouter |
| Pictures of windows | on, which is not how it is delivered | may be sent, as it is delivered |
| How a sentence gets in | the text field of its window, or speech | as from another program on the PC |
| A second sentence while it works | taken | waits in line |

The way in on Windows is stricter than typing into the bar: such a request cannot use timers, sound or memory, and is asked about more often. The card says so, as `way_in: other_agents`. Do not compare it with numbers for typed requests.

## Run it

Tide needs a Linux computer with `/dev/kvm` for Windows, and a Mac with Apple silicon for the Mac. [Its own guide](https://github.com/RealtimeAgents/tide/blob/main/docs/direct.md) says what else, and how to name your account in `accounts.yaml`.

```bash
git clone https://github.com/RealtimeAgents/tide.git
git clone https://github.com/RealtimeAgents/Realtime-Bench.git
git clone https://github.com/OnlyTerp/TerpPilot.git
cp TerpPilot/bench/tide/mac/* tide/tide/direct/products/terppilot/
mkdir -p tide/tide/direct/products/terppilot/windows
cp TerpPilot/bench/tide/windows/* tide/tide/direct/products/terppilot/windows/
cd tide
```

Windows, one task first and then all of them three times:

```bash
uv run tide setup --env windows --agent terppilot
uv run tide run --env windows --agent terppilot --task examples/tasks/tea
uv run tide run --env windows --agent terppilot --bench ../Realtime-Bench/tasks --seed 1 -k 3
```

A Mac is the same with `--env mac:my-mac`. `--speech` works there alone.

**Another version.** Each `install.sh` has the checksum that the release published, and takes nothing else. For a newer one, such as 0.5.5 once it is out, change `version` in `product.yaml` and the pinned lines in `install.sh`: the version, the checksum from the release page and, on Windows, the commit of the tag. The variables `TERPPILOT_MAC_VERSION`, `TERPPILOT_MAC_DMG_SHA256`, `TERPPILOT_WIN_VERSION`, `TERPPILOT_WIN_ZIP_SHA256` and `TERPPILOT_WIN_COMMIT` do the same where you run the script yourself. A version without a checksum of its own is refused.

## What it asks

Nothing is switched off. When TerpPilot asks before it sends, deletes, buys or installs something, the adapter reads the question from the bar, gives it to Tide's user in the same words and presses the button they chose. Anything but a clear yes is a no.

**Only on Tide's own machine.** `start.sh` turns on "Let other agents use this PC", a switch that otherwise belongs to whoever uses the PC. It does that only where `install.sh` made the machine for the test, and it leaves a PC that has a TerpPilot already alone.

`run.sh` ends with 75 when a sentence or an answer could not be handed over: Tide plays that episode again. When TerpPilot itself quits, that counts against it.

## The numbers

Pack the job, unpack the package and work the scorecard out:

```bash
uv run tide pack jobs/JOB
tar -xf packages/PACKAGE.tar.gz
python ../TerpPilot/bench/tide/scorecard.py collect tide PACKAGE --out raw.jsonl
python ../TerpPilot/bench/tide/scorecard.py score raw.jsonl --out card.json
python ../TerpPilot/bench/tide/scorecard.py verify raw.jsonl card.json --sha256 DIGEST
```

- **All or nothing.** Every task needs all three runs. An episode that is missing, there twice or malformed stops it. One that broke counts as not passed.
- **Pass@1** is the share of the episodes that passed, **Pass^3** the share of the tasks that passed all three times. Both are worked out as on Tide's leaderboard.
- **False done** counts the episodes in which TerpPilot called something done that was not. It is no part of the score, and an honest "I could not" is not in it.
- **Seconds per step** are the median and the 95th percentile over the episodes. The leaderboard shows a mean, so the two differ. Work that goes without mouse and keyboard has no such number: `known_of` says how many episodes do.
- **Tokens and cost** are there only where every call said them. What is not known is `null` and never 0. On a ChatGPT plan nobody knows a cost.
- **What was tested** is in it too: version, commit, model, account and pictures.

The digest at the end of the record shows a change. It cannot show who made the record: whoever changes it can write a new digest. So post the digest before the numbers, and check against that one. `tide verify` checks the package itself.

## SkyBench

In a copy of SkyBench, with TerpPilot running, "Let other agents use this PC" switched on by you, and nothing private open:

```powershell
python skybench.py run --agent terppilot --agent-version 0.5.4 --model gpt-6.2-sol --where cloud --billing subscription --seed 1 --cmd "C:/TerpPilot/.venv/Scripts/python.exe C:/TerpPilot/bench/skybench/bridge.py run {prompt} --log C:/bench/bridge.jsonl"
```

Write the paths with `/`, and name the model that is chosen in your settings. The first time, TerpPilot asks on its bar whether this program may come in. Every yes is your own click, and SkyBench asks afterwards how often you helped. Seed 1 is for practice. Then play seeds 2, 4 and 5 once each, with a new log and `--out C:/bench/my-batch`, and keep what went wrong as well.

`about.json` says what you tested. Write it yourself, with the commit of your version or `unknown`:

```json
{"product": "terppilot", "platform": "windows", "version": "0.5.4", "commit": "8765e400171ee9114bd4a02db603c0cd3a7b2322", "account": "codex", "model": "gpt-6.2-sol", "pictures": true}
```

```powershell
python bench\tide\scorecard.py collect skybench 2.json 4.json 5.json --about about.json --log bridge.jsonl --out raw.jsonl
```

Three CVs are played once each, so there is no Pass^3.

**The 48 practice jobs through the same door:**

```powershell
python lab\bench.py command "TerpPilot 0.5.4, as another program" here -- python bench\skybench\bridge.py --press-yes
```

The windows open on your own desktop, so leave the PC alone meanwhile. `--press-yes` lets the test's yes press the button on the bar. Use it for these practice windows and nothing else. Without it a yes waits for your click. A no is always carried out.

## Hand it in

Both belong to other people, so look through everything first: the films and logs show the screen.

- **The adapter, to Tide:** in a fork, put the files where the commands above copy them. Play `examples/tasks/tea` on each system, and open a pull request against [RealtimeAgents/tide](https://github.com/RealtimeAgents/tide). Say what changed: 0.2.0 to 0.2.1 on the Mac, the model, pictures on, and Windows as new.
- **A result, to Tide:** all tasks three times, then `uv run tide upload packages/PACKAGE.tar.gz`. Hand in every run that you played, a weak one too.
- **A result, to SkyBench:** copy the three files of seeds 2, 4 and 5 into its folder for community results, run its `check` and `table`, and open a pull request, as [its guide](https://github.com/0xtigerclaw/skybench/blob/main/CONTRIBUTING.md) says. Say that you belong to the project if you do.

## Check the kit

```powershell
python lab\tide_bench_test.py -v
```

`lab/tide_bar_test.py` tries the buttons on the real bar, on a hidden desktop. It needs Electron: `python lab\aside.py lab\tide_bar_test.py`.
