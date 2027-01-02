import shutil
import socket
import struct
import sys
import tempfile
import threading
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from terp.core import Rect
from terp.hands import keymap


def _pack_msg(obj: int, op: int, body: bytes = b"") -> bytes:
    return struct.pack("=II", obj, ((len(body) + 8) << 16) | op) + body


def _pack_str(text: str) -> bytes:
    raw = text.encode("utf-8") + b"\0"
    return struct.pack("=I", len(raw)) + raw + b"\0" * (-len(raw) % 4)


def _run_wayland_outputs(monkeypatch, outputs: list[dict]):
    sock_dir = Path(tempfile.mkdtemp(prefix="tp-wl-", dir="/tmp"))
    sock_path = sock_dir / "wayland-0"
    srv = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    srv.bind(str(sock_path))
    srv.listen(1)

    def serve() -> None:
        conn, _ = srv.accept()
        try:
            conn.settimeout(2)
            buf = b""
            reg_id = 0
            mgr_id = 0
            out_specs: dict[int, dict] = {}
            out_names = {i + 1: spec for i, spec in enumerate(outputs)}
            mgr_name = len(outputs) + 1
            while True:
                data = conn.recv(65536)
                if not data:
                    break
                buf += data
                while len(buf) >= 8:
                    obj, word = struct.unpack_from("=II", buf)
                    size, op = word >> 16, word & 0xFFFF
                    if len(buf) < size:
                        break
                    body, buf = buf[8:size], buf[size:]
                    if obj == 1 and op == 1:
                        reg_id = struct.unpack_from("=I", body)[0]
                        for name in out_names:
                            conn.sendall(_pack_msg(reg_id, 0, struct.pack("=I", name) + _pack_str("wl_output") + struct.pack("=I", 2)))
                        if any("size" in spec or "xdg_at" in spec for spec in outputs):
                            conn.sendall(_pack_msg(reg_id, 0, struct.pack("=I", mgr_name) + _pack_str("zxdg_output_manager_v1") + struct.pack("=I", 1)))
                    elif obj == 1 and op == 0:
                        cb_id = struct.unpack_from("=I", body)[0]
                        conn.sendall(_pack_msg(cb_id, 0, struct.pack("=I", 0)))
                    elif obj == reg_id and op == 0:
                        name, str_len = struct.unpack_from("=II", body)
                        iface = body[8:8 + str_len - 1].decode("utf-8")
                        offset = 8 + str_len + (-str_len % 4)
                        _ver, new_id = struct.unpack_from("=II", body, offset)
                        if iface == "wl_output":
                            spec = out_names[name]
                            out_specs[new_id] = spec
                            if "at" in spec:
                                conn.sendall(_pack_msg(new_id, 0, struct.pack("=ii", *spec["at"])))
                            if "real" in spec:
                                conn.sendall(_pack_msg(new_id, 1, struct.pack("=Iii", 1, *spec["real"])))
                            if "scale" in spec:
                                conn.sendall(_pack_msg(new_id, 3, struct.pack("=i", spec["scale"])))
                        elif iface == "zxdg_output_manager_v1":
                            mgr_id = new_id
                    elif mgr_id and obj == mgr_id and op == 1:
                        xdg_id, out_id = struct.unpack_from("=II", body)
                        spec = out_specs[out_id]
                        if "xdg_at" in spec:
                            conn.sendall(_pack_msg(xdg_id, 0, struct.pack("=ii", *spec["xdg_at"])))
                        if "size" in spec:
                            conn.sendall(_pack_msg(xdg_id, 1, struct.pack("=ii", *spec["size"])))
        except OSError:
            pass
        finally:
            conn.close()

    thread = threading.Thread(target=serve, daemon=True)
    thread.start()
    monkeypatch.setenv("XDG_RUNTIME_DIR", str(sock_dir))
    monkeypatch.setenv("WAYLAND_DISPLAY", "wayland-0")
    try:
        return keymap.ask_wayland(timeout=1.5)
    finally:
        thread.join(2)
        srv.close()
        shutil.rmtree(sock_dir, ignore_errors=True)


def test_ask_wayland_survives_zero_scale_and_zero_logical_size(monkeypatch):
    _, screens = _run_wayland_outputs(
        monkeypatch,
        [
            {"at": (0, 0), "real": (1920, 1080), "scale": 0},
            {"at": (1920, 0), "real": (1080, 1920), "size": (0, 1080), "scale": 1},
            {"at": (3000, 0), "size": (0, 0)},
        ],
    )
    assert screens == [
        (Rect(0, 0, 1920, 1080), 1.0),
        (Rect(1920, 0, 1080, 1920), 1.0),
    ]


def test_ask_wayland_computes_fractional_scale_for_rotated_monitor(monkeypatch):
    _, screens = _run_wayland_outputs(
        monkeypatch,
        [
            {"xdg_at": (0, 0), "real": (3840, 2160), "size": (2560, 1440), "scale": 2},
            {"xdg_at": (2560, 0), "real": (3840, 2160), "size": (1440, 2560), "scale": 2},
        ],
    )
    assert screens[0][0] == Rect(0, 0, 2560, 1440)
    assert screens[0][1] == pytest.approx(1.5)
    assert screens[1][0] == Rect(2560, 0, 1440, 2560)
    assert screens[1][1] == pytest.approx(1.5)
