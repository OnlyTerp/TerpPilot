"""tongue.samples() must handle truncated WAV payloads and stereo downmix without numpy."""
import io
import struct
import sys
import wave
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from terp import core  # noqa: E402
from terp.voice import tongue  # noqa: E402


def make_wav(pcm: bytes, channels: int = 1, rate: int = 22050, extra_chunk: bytes = b"") -> bytes:
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(channels)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(pcm)
    raw = buf.getvalue()
    if not extra_chunk:
        return raw
    # Insert a valid RIFF subchunk (e.g. JUNK) before the data chunk, as ffmpeg/TTS servers do.
    pos = raw.index(b"data")
    body = raw[12:pos] + extra_chunk + raw[pos:]
    return b"RIFF" + struct.pack("<I", 4 + len(body)) + b"WAVE" + body


JUNK = b"JUNK" + struct.pack("<I", 8) + b"\x00" * 8


def test_truncated_odd_byte_stereo_wav_does_not_raise_raw_value_error():
    full = make_wav(struct.pack("<4h", 1000, 3000, -4000, -2000), channels=2, extra_chunk=JUNK)
    truncated = full[:-1]
    raw, rate = tongue.samples(truncated)
    assert rate == 22050
    assert raw == struct.pack("<h", 2000)


def test_truncated_odd_byte_mono_wav_produces_whole_samples_for_loud_and_softer():
    full = make_wav(struct.pack("<3h", 1000, -2000, 3000), channels=1, extra_chunk=JUNK)
    truncated = full[:-1]
    raw, rate = tongue.samples(truncated)
    assert rate == 22050
    assert len(raw) % 2 == 0 and raw == struct.pack("<2h", 1000, -2000)
    assert len(tongue.softer(raw, 80)) == len(raw)
    assert tongue.loud(raw) > 0


def test_partial_single_stereo_frame_raises_down_instead_of_empty_bytes():
    full = make_wav(struct.pack("<2h", 1000, 3000), channels=2, extra_chunk=JUNK)
    partial = full[:-2]
    with pytest.raises(core.Down):
        tongue.samples(partial)


def test_stereo_wav_downmix_works_without_numpy(monkeypatch):
    wav = make_wav(struct.pack("<4h", 1000, 3000, -3, 0), channels=2, rate=16000)
    expected, rate_np = tongue.samples(wav)
    monkeypatch.setattr(tongue, "np", None)
    got, rate_py = tongue.samples(wav)
    assert rate_py == rate_np == 16000
    assert got == expected == struct.pack("<2h", 2000, -1)
