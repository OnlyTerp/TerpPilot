"""Regression test for multi-format buffer negotiation in Wayland._screencopy."""
import os
import shutil
import socket
import struct
import sys
import tempfile
import threading
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from terp.core import Trouble
from terp.desktops import wayland as W


class _ScreencopyServer:
    def __init__(self, folder: str, formats: tuple[int, ...]):
        self.path = f"{folder}/wayland-n36"
        self.formats = formats
        self.created_formats: list[int] = []
        self.alive = True
        self.listen = socket.socket(socket.AF_UNIX)
        self.listen.bind(self.path)
        self.listen.listen()
        threading.Thread(target=self._accept, daemon=True).start()

    def _accept(self) -> None:
        while self.alive:
            try:
                sock, _ = self.listen.accept()
            except OSError:
                return
            threading.Thread(target=self._serve, args=(sock,), daemon=True).start()

    def _packet(self, things: dict[int, str], number: int, event: str, *args) -> bytes:
        n, kinds = next((idx, k) for idx, (e, k) in enumerate(W._TABLE[things[number]][1]) if e == event)
        body = b""
        for k, v in zip(kinds, args):
            if k in "sa":
                raw = v.encode() + b"\0" if k == "s" else v
                body += struct.pack("=I", len(raw)) + raw + bytes(-len(raw) % 4)
            elif k != "h":
                body += struct.pack("=i" if k in "if" else "=I", v)
        return struct.pack("=II", number, (len(body) + 8) << 16 | n) + body

    def _serve(self, sock: socket.socket) -> None:
        things: dict[int, str] = {1: "wl_display"}
        buf, fds = b"", []
        pool_fd = -1
        offers = [("wl_shm", 1), ("zwlr_screencopy_manager_v1", 3), ("wl_output", 4)]
        try:
            while self.alive:
                try:
                    data, new_fds, _, _ = socket.recv_fds(sock, 65536, 28)
                except OSError:
                    return
                if not data:
                    return
                buf += data
                fds += new_fds
                while len(buf) >= 8 and len(buf) >= struct.unpack_from("=I", buf, 4)[0] >> 16:
                    number, word = struct.unpack_from("=II", buf)
                    body, buf = buf[8:word >> 16], buf[word >> 16:]
                    name, kinds = W._TABLE[things[number]][0][word & 0xffff]
                    args, at = [], 0
                    for k in kinds:
                        if k == "h":
                            args.append(fds.pop(0))
                            continue
                        v = struct.unpack_from("=i" if k in "if" else "=I", body, at)[0]
                        at += 4
                        if k == "s":
                            args.append(body[at:at + v - 1].decode())
                            at += v + -v % 4
                            continue
                        if k == "N":
                            kind = body[at:at + v - 1].decode()
                            at += v + -v % 4
                            version, new_id = struct.unpack_from("=II", body, at)
                            things[new_id] = kind
                            args += [kind, version, new_id]
                            continue
                        if k[0] == "n":
                            things[v] = k[2:]
                        args.append(v)

                    kind_name = things[number]
                    if (kind_name, name) == ("wl_display", "get_registry"):
                        for idx, (g_kind, g_ver) in enumerate(offers):
                            sock.sendall(self._packet(things, args[0], "global", idx, g_kind, g_ver))
                    elif (kind_name, name) == ("wl_display", "sync"):
                        sock.sendall(self._packet(things, args[0], "done", 0) + self._packet(things, 1, "delete_id", args[0]))
                    elif (kind_name, name) == ("wl_registry", "bind") and args[1] == "wl_output":
                        out_id = args[3]
                        for ev in (("geometry", 0, 0, 0, 0, 0, "m", "n", 0), ("mode", 1, 2, 1, 60000), ("scale", 1), ("name", "OUT-0"), ("done",)):
                            sock.sendall(self._packet(things, out_id, *ev))
                    elif (kind_name, name) == ("zwlr_screencopy_manager_v1", "capture_output"):
                        frame_id = args[0]
                        for fmt in self.formats:
                            sock.sendall(self._packet(things, frame_id, "buffer", fmt, 2, 1, 8))
                        sock.sendall(self._packet(things, frame_id, "buffer_done"))
                    elif (kind_name, name) == ("wl_shm", "create_pool"):
                        if pool_fd >= 0:
                            os.close(pool_fd)
                        pool_fd = args[1]
                    elif (kind_name, name) == ("wl_shm_pool", "create_buffer"):
                        self.created_formats.append(args[5])
                    elif (kind_name, name) == ("zwlr_screencopy_frame_v1", "copy"):
                        # Two ARGB8888 pixels: (R=10, G=20, B=30) and (R=40, G=50, B=60).
                        os.pwrite(pool_fd, struct.pack("<II", 0xff0a141e, 0xff28323c), 0)
                        sock.sendall(self._packet(things, number, "flags", 0))
                        sock.sendall(self._packet(things, number, "ready", 0, 0, 0))
                    if name in W.ENDS and number < 0xff000000:
                        sock.sendall(self._packet(things, 1, "delete_id", number))
        except OSError:
            return
        finally:
            if pool_fd >= 0:
                os.close(pool_fd)
            for fd in fds:
                os.close(fd)
            sock.close()

    def stop(self) -> None:
        self.alive = False
        self.listen.close()


def test_screencopy_picks_supported_format_after_unsupported():
    folder = tempfile.mkdtemp()
    server = _ScreencopyServer(folder, (0x99999999, 1))
    way = None
    try:
        way = W.Wayland(server.path)
        shot = way.grab(way.layout().outputs[0])
        assert server.created_formats == [1]
        assert (shot.w, shot.h, bytes(shot.rgb)) == (2, 1, bytes([10, 20, 30, 40, 50, 60]))
    finally:
        if way:
            way.close()
        server.stop()
        shutil.rmtree(folder)


def test_screencopy_rejects_only_unsupported_formats_before_allocating():
    folder = tempfile.mkdtemp()
    server = _ScreencopyServer(folder, (0x99999999, 0x88888888))
    way = None
    try:
        way = W.Wayland(server.path)
        with pytest.raises(Trouble, match="don't know"):
            way.grab(way.layout().outputs[0])
        assert server.created_formats == []
    finally:
        if way:
            way.close()
        server.stop()
        shutil.rmtree(folder)
