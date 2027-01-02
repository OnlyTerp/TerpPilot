# Where install.sh put TerpPilot, and its logs, as programs of Windows write such paths.
export TERPPILOT_HOME="$(cygpath -m ~/TerpPilot)"
export TERPPILOT_LOGS="$(cygpath -m /logs/agent/terppilot)"
export PYTHONUTF8=1  # or Python would write in Windows' old code page
# Git's bash gives a program of Windows the paths in its variables as Windows writes them; a sentence that
# looks like one must stay as it is.
export MSYS2_ENV_CONV_EXCL=TIDE_INSTRUCTION
