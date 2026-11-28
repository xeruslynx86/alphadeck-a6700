#!/usr/bin/env python3
"""Read decrypted UDTRFIRM FDAT and write embedded firmware.tar (from OlliV/fx30_fw)."""
import struct
import sys


def extract_tar(src: str, dst: str) -> dict[str, int | str]:
    with open(src, "rb") as f:
        header = f.read(0x40)
    if header[:8] != b"UDTRFIRM":
        raise ValueError("not UDTRFIRM — run decrypt_fdat.py first")
    minor, major = header[0x20], header[0x21]
    model, region = struct.unpack_from("<II", header, 0x24)
    fw_off, fw_size = struct.unpack_from("<II", header, 0x30)
    meta = {
        "version": f"{major}.{minor:02d}",
        "model_hex": f"0x{model:08x}",
        "region_hex": f"0x{region:08x}",
        "tar_offset": fw_off,
        "tar_size": fw_size,
    }
    with open(src, "rb") as f, open(dst, "wb") as out:
        f.seek(fw_off)
        remaining = fw_size
        while remaining:
            chunk = f.read(min(remaining, 1 << 24))
            if not chunk:
                raise ValueError("truncated FDAT while reading firmware.tar")
            out.write(chunk)
            remaining -= len(chunk)
    return meta


def main() -> None:
    if len(sys.argv) < 3:
        print("usage: fdat_to_tar.py fdat.bin firmware.tar", file=sys.stderr)
        sys.exit(2)
    meta = extract_tar(sys.argv[1], sys.argv[2])
    print(
        "version",
        meta["version"],
        "model",
        meta["model_hex"],
        "tar",
        meta["tar_size"],
        "bytes",
    )


if __name__ == "__main__":
    main()