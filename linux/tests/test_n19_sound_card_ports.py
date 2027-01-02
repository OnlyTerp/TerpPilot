"""Pulse.other_plugs() must match card ports to profiles by port name, not positional zip()."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from terp.services import sound  # noqa: E402

CARDS_OUTPUT = """Card #0
\tName: alsa_card.pci-0000_00_1f.3
\tActive Profile: output:analog-stereo+input:analog-stereo
\tPorts:
\t\tanalog-output-unused: Unused Output (type: Unknown, priority: 100, available)
\t\tanalog-input-mic: Internal Microphone (type: Mic, priority: 8900, available)
\t\t\tPart of profile(s): input:analog-stereo, output:analog-stereo+input:analog-stereo
\t\thdmi-output-0: HDMI / DisplayPort (type: HDMI, priority: 5900, available)
\t\t\tPart of profile(s): output:hdmi-stereo, output:hdmi-stereo+input:analog-stereo
"""


def test_other_plugs_matches_profiles_by_port_name(monkeypatch):
    def fake_tool(*args, **kwargs):
        if args == ("pactl", "info"):
            return "Server Name: PulseAudio"
        if args == ("pactl", "list", "cards"):
            return CARDS_OUTPUT
        raise AssertionError(f"unexpected tool call: {args}")

    monkeypatch.setattr(sound, "tool", fake_tool)
    pulse = sound.Pulse()
    plugs = pulse.other_plugs(mic=False)
    assert plugs == [
        ("HDMI / DisplayPort", "alsa_card.pci-0000_00_1f.3", "output:hdmi-stereo+input:analog-stereo"),
    ]
    assert pulse.other_plugs(mic=True) == []
