import struct
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class UfuChunk:
    tag: str
    offset: int
    length: int


def parse_ufu(path: Path) -> list[UfuChunk]:
    chunks: list[UfuChunk] = []
    with path.open("rb") as f:
        magic = f.read(8)
        if magic != b"\x89UFU\r\n\x1a\n":
            raise ValueError("invalid UFU magic")
        while True:
            header = f.read(8)
            if len(header) < 8:
                break
            length, tag_bytes = struct.unpack(">I4s", header)
            offset = f.tell()
            chunks.append(UfuChunk(tag=tag_bytes.decode("latin1"), offset=offset, length=length))
            f.seek(offset + length)
    return chunks


def usb_ids_from_udid(path: Path) -> list[str]:
    chunks = parse_ufu(path)
    udid = next((c for c in chunks if c.tag == "UDID"), None)
    if udid is None:
        return []
    with path.open("rb") as f:
        f.seek(udid.offset)
        data = f.read(udid.length)
    ids: list[str] = []
    i = 0
    while i + 6 <= len(data):
        count = int.from_bytes(data[i : i + 4], "big")
        if count == 0:
            break
        i += 4
        for _ in range(count):
            if i + 6 > len(data):
                break
            vid = int.from_bytes(data[i : i + 2], "big")
            pid = int.from_bytes(data[i + 2 : i + 4], "big")
            ids.append(f"{vid:04x}:{pid:04x}")
            i += 6
        if count < 0x1000:
            break
    # Sony packs multiple groups; flatten unique
    seen: set[str] = set()
    ordered: list[str] = []
    for usb_id in ids:
        if usb_id not in seen:
            seen.add(usb_id)
            ordered.append(usb_id)
    return ordered