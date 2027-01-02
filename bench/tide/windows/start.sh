# What a person does in TerpPilot's settings, then the start:
#   the brain          the ChatGPT plan, through the Codex CLI, or a key of OpenRouter's
#   the voice          none: sentences come as text
#   "Let other agents use this PC"   on, which is how control.py hands over a sentence
# TerpPilot leaves that switch to whoever uses the PC. Here that is nobody: the machine was made for this episode and
# goes with it. So it is only turned on where install.sh made the machine and Tide's user is there to answer. What
# TerpPilot asks, letting this program in too, still goes to that user every time.
set -eu
if [ ! -f ~/.terppilot-tide.json ] || [ -z "${TIDE_USER:-}" ]; then
  echo "This is not a machine of Tide's, so nothing was changed" >&2
  exit 1
fi
. ./paths.sh
mkdir -p /logs/agent/terppilot
export PATH="$HOME/.local/bin:$PATH"  # where the Codex CLI is
"$TIDE_PYTHON" control.py prepare "$(cygpath -m ~/.terppilot-tide.json)"
(cd ~/TerpPilot && MSYS_NO_PATHCONV=1 cmd.exe /c start.cmd) </dev/null >/logs/agent/terppilot/start-app.log 2>&1
exec "$TIDE_PYTHON" control.py ready
