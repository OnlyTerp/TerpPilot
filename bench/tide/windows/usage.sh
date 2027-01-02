# Tide counts a ChatGPT plan's calls by itself, through the Codex CLI. This is for the other accounts.
. ./paths.sh
exec "$TIDE_PYTHON" control.py usage
