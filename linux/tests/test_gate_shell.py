"""Commands that hide where a shell fills something in."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from terp.gate_shell import WRECK, refuse, wrecks  # noqa: E402


@pytest.mark.parametrize("command", [
    "cat <<EOF\n$(rm -rf ~)\nEOF", "cat <<EOF\n`rm -rf ~`\nEOF", "cat <<-EOF\n\t${x:-$(rm -rf ~)}\n\tEOF", "echo ${x:-$(rm -rf ~)}", 'echo "${x:=$(rm -rf ~)}"', "echo ${HOME:-$(rm -rf ~)}", "echo ${x:+`rm -rf ~`}",
    "echo ${x/$(rm -rf ~)/b}", "echo ${a[$(rm -rf ~)]}", "echo ${x:-${y:-$(rm -rf ~)}}", "echo $((1 + $(rm -rf ~)))", "echo $(( `rm -rf ~` ))", "echo $((1 + $(echo $(rm -rf ~))))", "echo $((1 + ${x:-$(rm -rf ~)}))",
    "echo $((rm -rf ~); (ls))"])
def test_a_hidden_command_is_read(command):
    assert refuse(command) == WRECK and wrecks(command) == WRECK


@pytest.mark.parametrize("command", [
    "cat <<'EOF'\n$(rm -rf ~)\nEOF", 'cat <<"EOF"\n`rm -rf ~`\nEOF', "cat <<\\EOF\n$(rm -rf ~)\nEOF", "cat <<EOF\n\\$(rm -rf ~) costs $5\nEOF", "cat <<EOF\nToday is $(date), it's $HOME\nEOF", "X=5; echo $((X+1))",
    "echo $(( (1 + 2) * (3 + 4) ))", "echo ${x:-$(date)}", 'echo "${name:-you}"', "echo ${file%.txt} ${file##*/} ${#file}", "echo $((1 + $(nproc)))"])
def test_what_only_looks_like_one_still_asks_as_before(command):
    assert refuse(command) is None


def test_a_sum_that_never_ends_stays_refused():
    assert refuse("echo $((ls) )") and refuse("echo $((1 + 2)")


def test_deep_nesting_ends():
    assert refuse("echo " + "${x:-" * 40 + "$(rm -rf ~)" + "}" * 40) == WRECK
