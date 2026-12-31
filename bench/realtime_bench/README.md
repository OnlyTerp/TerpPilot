# TerpPilot Live Reflex on Realtime-Bench 1.5

TerpPilot Live Reflex (`src/live_page.py` + `src/live_reflex.py`) is TerpPilot's general-purpose dual-system real-time browser & canvas engine:

- **System 2 (Strategist — Claude Opus 5.6):** inspects live structured DOM + ARIA + `<canvas>` frames, runs batched actions, and synthesizes concise, AST-sandboxed Python reflex controllers (`def run(api): ...`).
- **System 1 (Air-Gapped Sandbox + Fast Semantic Oracle — Claude Sonnet 5.6):** executes DOM watchers (sub-15 ms) and pure-numpy visual/canvas controllers (15–30 Hz via `api.cv.*`: color/HSV masks, connected components, motion diff, grid stats, BFS pathfinding, bouncing raycast, template matching) with zero LLM latency while waiting or steering.
- **Safety enforced in code:** password inputs are never read; risky actions (`send`, `pay`, `buy`, `book`, `delete`, `cancel`, `publish`) are blocked by TerpPilot's `src/effects.py` rules unless explicitly run with `--yes` against a fresh isolated profile created by `live_reflex.py --stay`.
- **Zero OS mouse/keyboard takeover:** all actions dispatch directly over Chrome DevTools Protocol (CDP) into the isolated tab.

## Reproducing a Realtime-Bench 1.5 Run

1. Start an isolated Chrome instance managed by TerpPilot:

   ```bash
   python src/live_reflex.py --stay --headed --profile U:/scratch/terppilot/rtb-chrome --port 9333
   ```

2. Open `https://realtimeagents.org/test/web/` in that Chrome window, enter your agent metadata (`TerpPilot`, model `Claude Opus 5.6 + Sonnet 5.6`, commit SHA), open the test site, share the tab once, and copy the launcher command shown on the page.

3. Update the script path in `bench/realtime_bench/terppilot_live.toml` if needed, then run Realtime-Bench's official launcher:

   ```bash
   uv run examples/desktop_agents/launch.py "<run-url>#watch=<key>" --agent bench/realtime_bench/terppilot_live.toml
   ```

4. Repeat for 3 consecutive runs (as required by the leaderboard for Pass@1 and Pass^3) and submit on the results page.

## Verification

Run the focused unit, sandbox-escape negative control, safety-gate, and real headless Chrome E2E suite:

```bash
python lab/live_reflex_test.py
```
