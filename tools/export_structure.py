#!/usr/bin/env python3
"""Export a box of a saved world (Anvil region files) to a structure .nbt, including block entities and entities.

Usage: export_structure.py <world dir> x1 y1 z1 x2 y2 z2 <out.nbt>
"""
import io, math, struct, sys, zlib
from pathlib import Path
import nbtlib
from nbtlib import Compound, List, Int, Double, String, IntArray

world = Path(sys.argv[1])
x1, y1, z1, x2, y2, z2 = map(int, sys.argv[2:8])
out = Path(sys.argv[8])


def read_chunk(region_dir, cx, cz):
    rf = region_dir / f"r.{cx >> 5}.{cz >> 5}.mca"
    data = rf.read_bytes()
    idx = 4 * ((cx & 31) + (cz & 31) * 32)
    off = int.from_bytes(data[idx:idx + 3], "big")
    if off == 0:
        return None
    start = off * 4096
    length = struct.unpack(">I", data[start:start + 4])[0]
    comp = data[start + 4]
    raw = data[start + 5:start + 4 + length]
    assert comp == 2, f"compression {comp}"
    return nbtlib.File.parse(io.BytesIO(zlib.decompress(raw)))


def state_key(st):
    """palette entry -> (name, props). 26.x uses {id, properties}; plain names may be wrapped as {"": name}."""
    if isinstance(st, str):
        return (str(st), ())
    if "" in st and len(st) == 1:
        return (str(st[""]), ())
    name = st.get("id", st.get("Name"))
    props = st.get("properties", st.get("Properties"))
    return (str(name), tuple(sorted((str(k), str(v)) for k, v in props.items())) if props else ())


blocks = {}       # (x,y,z) -> state key
block_ents = {}   # (x,y,z) -> nbt
data_version = None
for cx in range(x1 >> 4, (x2 >> 4) + 1):
    for cz in range(z1 >> 4, (z2 >> 4) + 1):
        ch = read_chunk(world / "region", cx, cz)
        data_version = int(ch["DataVersion"])
        for sec in ch["sections"]:
            sy = int(sec["Y"])
            bs = sec.get("block_states")
            if bs is None:
                continue
            pal = list(bs["palette"])
            arr = bs.get("data")
            bits = max(4, math.ceil(math.log2(len(pal)))) if len(pal) > 1 else 0
            per = 64 // bits if bits else 0
            for i in range(4096):
                if bits:
                    v = int(arr[i // per]) & ((1 << 64) - 1)
                    pi = (v >> ((i % per) * bits)) & ((1 << bits) - 1)
                else:
                    pi = 0
                lx, lz, ly = i & 15, (i >> 4) & 15, i >> 8
                X, Y, Z = cx * 16 + lx, sy * 16 + ly, cz * 16 + lz
                if x1 <= X <= x2 and y1 <= Y <= y2 and z1 <= Z <= z2:
                    blocks[(X, Y, Z)] = state_key(pal[pi])
        for be in ch.get("block_entities", []):
            X, Y, Z = int(be["x"]), int(be["y"]), int(be["z"])
            if x1 <= X <= x2 and y1 <= Y <= y2 and z1 <= Z <= z2:
                b = Compound({k: v for k, v in be.items() if k not in ("x", "y", "z", "keepPacked")})
                block_ents[(X, Y, Z)] = b

ents = []
seen_ents = set()
for cx in range(x1 >> 4, (x2 >> 4) + 1):
    for cz in range(z1 >> 4, (z2 >> 4) + 1):
        ch = read_chunk(world / "entities", cx, cz)
        if ch is None:
            continue
        for e in ch.get("Entities", []):
            px, py, pz = (float(v) for v in e["Pos"])
            if x1 <= px < x2 + 1 and y1 <= py < y2 + 1 and z1 <= pz < z2 + 1:
                key = (str(e["id"]), round(px, 1), round(py, 1), round(pz, 1))
                if key in seen_ents:
                    continue
                seen_ents.add(key)
                e = Compound(e)
                e.pop("UUID", None)
                ents.append(Compound({
                    "pos": List[Double]([Double(px - x1), Double(py - y1), Double(pz - z1)]),
                    "blockPos": List[Int]([Int(math.floor(px) - x1), Int(math.floor(py) - y1), Int(math.floor(pz) - z1)]),
                    "nbt": e}))

palette, pidx = [], {}
blist = []
for (X, Y, Z), key in sorted(blocks.items(), key=lambda kv: (kv[0][1], kv[0][2], kv[0][0])):
    if key not in pidx:
        pidx[key] = len(palette)
        st = Compound({"id": String(key[0])})
        if key[1]:
            st["properties"] = Compound({k: String(v) for k, v in key[1]})
        palette.append(st)
    b = Compound({"state": Int(pidx[key]), "pos": List[Int]([Int(X - x1), Int(Y - y1), Int(Z - z1)])})
    if (X, Y, Z) in block_ents:
        b["nbt"] = block_ents[(X, Y, Z)]
    blist.append(b)

root = Compound({
    "DataVersion": Int(data_version),
    "size": List[Int]([Int(x2 - x1 + 1), Int(y2 - y1 + 1), Int(z2 - z1 + 1)]),
    "palette": List[Compound](palette),
    "blocks": List[Compound](blist),
    "entities": List[Compound](ents),
})
nbtlib.File(root).save(out, gzipped=True)
print(f"{out}: {len(blist)} blocks, {len(palette)} states, {len(block_ents)} block entities, {len(ents)} entities, DataVersion {data_version}")
