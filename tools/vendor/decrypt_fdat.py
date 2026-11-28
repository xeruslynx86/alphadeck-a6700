#!/usr/bin/env python3
"""Minimal decryptor for Sony gen-4 (CXD90057) FDAT payloads inside UFU BODYDATA.DAT.
Vendored from OlliV/fx30_fw (algorithm from DavidBuchanan314/fwtool.py a7iv branch)."""
import struct
import sys

from Cryptodome.Cipher import AES

KEY_AES = bytes.fromhex("E3B0C44298FC1C149AFBF4C8996FB924")
KEYS = {
    "CXD90057_k8": bytes.fromhex(
        "43458943"
        "2D319010"
        "F1132727"
        "353286CE"
        "4D7EDE8B"
        "9C4F7217"
        "A0E0226E"
        "0F0EDC69"
    ),
}


def iter_ufu_chunks(path: str):
    with open(path, "rb") as f:
        magic = f.read(8)
        if magic != b"\x89UFU\r\n\x1a\n":
            raise ValueError(f"not a UFU file (magic {magic!r})")
        while True:
            header = f.read(8)
            if len(header) < 8:
                return
            length, tag = struct.unpack(">I4s", header)
            offset = f.tell()
            yield tag, offset, length
            f.seek(offset + length)


def fdat_region(path: str) -> tuple[int, int]:
    for tag, offset, length in iter_ufu_chunks(path):
        if tag == b"FDAT":
            payload_size = length - 0x110
            return offset, payload_size
    raise ValueError("FDAT chunk not found")


def decrypt_block(blob: bytes, *, first: bool, ecb, cbc) -> bytes:
    if first:
        return ecb.decrypt(blob[:512]) + cbc.decrypt(blob[512:])
    return cbc.decrypt(blob)


def decrypt_blocks(
    src: str,
    *,
    keyname: str = "CXD90057_k8",
    max_blocks: int | None = None,
) -> bytes:
    offset, size = fdat_region(src)
    trailer_offset = offset + size
    with open(src, "rb") as f:
        f.seek(trailer_offset)
        iv = f.read(16)
        ecb = AES.new(KEY_AES, AES.MODE_ECB)
        cbc = AES.new(KEYS[keyname], AES.MODE_CBC, iv)
        f.seek(offset)
        pos = 0
        first = True
        out = bytearray()
        blocks = 0
        while pos < size:
            if max_blocks is not None and blocks >= max_blocks:
                break
            chunk = f.read(min(1024, size - pos))
            pos += len(chunk)
            decrypted = decrypt_block(chunk, first=first, ecb=ecb, cbc=cbc)
            calc = sum(struct.unpack("<%dH" % ((len(decrypted) - 2) // 2), decrypted[2:])) & 0xFFFF
            stored = struct.unpack("<H", decrypted[:2])[0]
            if calc != stored:
                raise ValueError(f"checksum mismatch at block {blocks}")
            size_flag = struct.unpack("<H", decrypted[2:4])[0]
            payload = decrypted[4 : 4 + (size_flag & 0x7FFF)]
            out.extend(payload)
            first = False
            blocks += 1
        return bytes(out)


def decrypt_file(src: str, dst: str, keyname: str = "CXD90057_k8") -> None:
    offset, size = fdat_region(src)
    with open(src, "rb") as f, open(dst, "wb") as out:
        f.seek(offset + size)
        iv = f.read(16)
        ecb = AES.new(KEY_AES, AES.MODE_ECB)
        cbc = AES.new(KEYS[keyname], AES.MODE_CBC, iv)
        f.seek(offset)
        pos = 0
        first = True
        while pos < size:
            block = f.read(min(1024, size - pos))
            pos += len(block)
            decrypted = decrypt_block(block, first=first, ecb=ecb, cbc=cbc)
            calc = sum(struct.unpack("<%dH" % ((len(decrypted) - 2) // 2), decrypted[2:])) & 0xFFFF
            stored = struct.unpack("<H", decrypted[:2])[0]
            if calc != stored:
                sys.exit(f"checksum mismatch at byte offset {pos}")
            size_flag = struct.unpack("<H", decrypted[2:4])[0]
            out.write(decrypted[4 : 4 + (size_flag & 0x7FFF)])
            if first:
                print("header magic:", decrypted[4:12])
            first = False
        print("ok, wrote", out.tell(), "bytes to", dst)


def main() -> None:
    if len(sys.argv) < 3:
        print("usage: decrypt_fdat.py BODYDATA.DAT fdat.bin", file=sys.stderr)
        sys.exit(2)
    decrypt_file(sys.argv[1], sys.argv[2])


if __name__ == "__main__":
    main()