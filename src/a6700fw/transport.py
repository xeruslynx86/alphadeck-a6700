"""Self-contained Sony Jiritsu USB channel wrapper using vendored pmca + firehydrant.

No external PMCA-RE checkout, no external Python venv, no external scripts required.
Automatically wires the vendored libusb-package backend and clean 1024-byte-aligned
Windows Senser packet reader.
"""
from __future__ import annotations

import importlib
import os
import struct
import sys
from contextlib import AbstractContextManager
from typing import Any, Protocol

from a6700fw.paths import VENDOR_DIR, VENDOR_JIRITSU

STAGE_NAME = "stage.so"
TRIGGER_NAME = "libJit.so"
RESULT_NAME = "rampatch.result"
ALLOWED_CHANNEL_FILES: tuple[str, ...] = (STAGE_NAME, TRIGGER_NAME, RESULT_NAME)


class JiritsuChannelProtocol(Protocol):
    def read(self, name: str, *, missing: bool = False) -> bytes | None: ...
    def remove(self, name: str) -> None: ...
    def run_module(
        self,
        *,
        blob: bytes,
        stage_name: str,
        out_name: str,
        trigger_name: str,
        force: bool = False,
    ) -> tuple[bytes, Any]: ...


def _ensure_vendor_paths() -> None:
    os.environ["PMCA_PATH"] = str(VENDOR_DIR)
    for path in (str(VENDOR_DIR), str(VENDOR_JIRITSU.parent)):
        if path not in sys.path:
            sys.path.insert(0, path)


def load_jiritsu_module():
    """Import the vendored FireHydrant jiritsu module with vendored pmca on sys.path."""
    _ensure_vendor_paths()
    return importlib.import_module("jiritsu")


def install_clean_senser_reader(ch: Any) -> None:
    """Install 1024-byte-aligned Senser packet reader for reliable >32 KiB Windows transfers."""
    dev = getattr(ch, "channel", None)
    drv = getattr(dev, "driver", None)
    if dev is None or drv is None:
        return

    hdr_fmt = "<IHHBBBB"
    hdr_sz = struct.calcsize(hdr_fmt)
    part_max = 0x100000
    pkt_align = 1024

    def _clean_send_senser_packet(pfunc, data, odata=None):
        rem = bytes(data)
        while rem:
            header = struct.pack(hdr_fmt, len(rem), pfunc, dev._sequence, 0, 0, 0, 0)
            drv.write(header + rem[:part_max])
            rem = rem[part_max:]

        out = bytearray()
        total = None
        response = 0
        while True:
            raw = b""
            for _ in range(4):
                raw = drv.read(hdr_sz)
                if raw:
                    break
            if len(raw) != hdr_sz:
                raise RuntimeError(f"Service answer header is {len(raw)} bytes, expected {hdr_sz}")
            size, _pf, seq, _ver, _mic, _off, response = struct.unpack(hdr_fmt, raw)
            if seq != dev._sequence:
                raise RuntimeError(f"Wrong Senser sequence {seq} (expected {dev._sequence})")
            if total is None:
                total = size
            part = min(total - len(out), part_max)
            got = 0
            empty = 0
            while got < part:
                want = min(part - got, 0x8000)
                ask = ((want + pkt_align - 1) // pkt_align) * pkt_align
                chunk = drv.read(ask)
                if not chunk:
                    empty += 1
                    if empty > 4:
                        raise RuntimeError(f"Service answer stalled at {len(out) + got}/{total} bytes")
                    continue
                if len(chunk) > want:
                    raise RuntimeError(f"Service answer overran part by {len(chunk) - want} bytes")
                empty = 0
                out += chunk
                got += len(chunk)
            if len(out) >= total:
                break
        dev._sequence += 1
        if odata is not None:
            odata.write(out)
            return response, None
        return response, bytes(out)

    dev.sendSenserPacket = _clean_send_senser_packet


class LiveJiritsuSession(AbstractContextManager):
    """Context manager opening the vendored Sony Jiritsu USB service channel."""

    def __init__(self, allowed: tuple[str, ...] = ALLOWED_CHANNEL_FILES) -> None:
        self._allowed = allowed
        self._inner = None

    def __enter__(self):
        jiritsu = load_jiritsu_module()
        self._inner = jiritsu.Channel(allowed=self._allowed)
        ch = self._inner.__enter__()
        install_clean_senser_reader(ch)
        return ch

    def __exit__(self, exc_type, exc, tb):
        if self._inner is not None:
            return self._inner.__exit__(exc_type, exc, tb)
        return False


def transport_self_check() -> dict:
    """Offline check confirming vendored pmca, jiritsu, pyusb, and libusb-package load cleanly."""
    jiritsu = load_jiritsu_module()
    return {
        "ok": True,
        "msc_pid": f"0x{jiritsu.MSC_PID:04X}",
        "service_pid": f"0x{jiritsu.SVC_PID:04X}",
        "prefix": jiritsu.PREFIX,
        "max_temp": jiritsu.MAX_TEMP,
    }
