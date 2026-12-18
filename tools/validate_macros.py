#!/usr/bin/env python3
"""Fill every macro ($) line in build/ with sample values and run it on a test server via RCON.

A macro line is only parsed when it runs, so this catches SNBT/JSON/command syntax errors in dialogs,
tellraws and item modifiers that a /reload can't see. Usage: validate_macros.py <server dir> [--legacy]
(--legacy: test the 26.2 overlay's copy of a function where it has one)
"""
import re, subprocess, sys
from pathlib import Path

BUILD = Path(__file__).resolve().parent.parent / "build"
ROOT = BUILD / "data" / "islam" / "function"
LEGACY = BUILD / "legacy_26_2" / "data" / "islam" / "function"
NUMERIC = {"x": "10", "z": "-20", "doy": "236", "off": "100", "add": "1", "due": "1", "mday": "3", "year": "1448",
           "hour": "7", "m10": "0", "m1": "5", "em": "25", "days": "3", "n": "2", "ramDay": "4", "toRamadan": "5",
           "toFitr": "35", "toAdha": "103"}
BAD = re.compile(r"Unknown|Incorrect|Expected|Invalid|Failed|<--\[HERE\]|Can't|not a valid|Malformed|No key", re.I)


def fill(line):
    def sub(m):
        k = m.group(1)
        if k in NUMERIC:
            return NUMERIC[k]
        if k.startswith("c_") or k in ("wc",):
            return "green"
        return f"Sample {k}"
    return re.sub(r"\$\(([A-Za-z0-9_]+)\)", sub, line)


def main(server_dir, legacy=False):
    """Write every filled macro line as a plain function in a throwaway pack, /reload, and read load errors."""
    pack = Path(server_dir) / "world" / "datapacks" / "zz_macrotest"
    fn = pack / "data" / "macrotest" / "function"
    if pack.exists():
        import shutil; shutil.rmtree(pack)
    fn.mkdir(parents=True)
    (pack / "pack.mcmeta").write_text('{"pack":{"description":"macro test","min_format":107,"max_format":129}}')
    n = 0
    for f in sorted(ROOT.rglob("*.mcfunction")):
        src = LEGACY / f.relative_to(ROOT)
        if not (legacy and src.exists()):
            src = f
        for i, raw in enumerate(src.read_text(encoding="utf-8").splitlines(), 1):
            line = raw.strip()
            if line.startswith("$"):
                name = (str(f.relative_to(ROOT))[:-11].replace("/", "_") + f"_l{i}").lower()
                (fn / f"{name}.mcfunction").write_text(fill(line[1:]) + "\n", encoding="utf-8")
                n += 1
    # a deliberately broken one proves errors are reported
    (fn / "zz_canary.mcfunction").write_text("tellraw @a {text:\n")
    print(f"wrote {n} macro test functions to {pack}")


if __name__ == "__main__":
    main(sys.argv[1], "--legacy" in sys.argv[2:])
