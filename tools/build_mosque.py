#!/usr/bin/env python3
"""Builds the mosque on a running test server via RCON and saves it with a structure block.

Usage: build_mosque.py <rcon.py> <server dir>   ->  copies the saved file to src/mosque.nbt
Layout (relative coords, x 0..15, y 0..16, z 0..17): prayer hall x1..11 z1..11 with a dome,
mihrab in the north wall (z=1), entrance arch in the south wall, courtyard with a wudu pool and
water cauldrons, a minaret in the south-east corner, and an Imam inside.
"""
import math, shutil, subprocess, sys, time
from pathlib import Path

RCON, SERVER = sys.argv[1], Path(sys.argv[2])
OX, OY, OZ = 100, -61, 100
SX, SY, SZ = 16, 17, 18
cmds = []


def P(x, y, z):
    return f"{OX + x} {OY + y} {OZ + z}"


def fill(x1, y1, z1, x2, y2, z2, block, mode=""):
    cmds.append(f"fill {P(x1, y1, z1)} {P(x2, y2, z2)} {block} {mode}".strip())


def sb(x, y, z, block):
    cmds.append(f"setblock {P(x, y, z)} {block}")


# clear + foundation
fill(-1, 0, -1, SX, SY, SZ, "air")
fill(0, 0, 0, 15, 0, 17, "smooth_sandstone")
# courtyard tiles (z 12..17)
for x in range(0, 16):
    for z in range(12, 18):
        if (x + z) % 2 == 0:
            sb(x, 0, z, "cut_sandstone")
for x in range(0, 16, 3):
    sb(x, 0, 12, "green_terracotta")
# prayer hall shell
fill(1, 1, 1, 11, 5, 11, "cut_sandstone")
fill(2, 1, 2, 10, 5, 10, "air")
for x, z in [(1, 1), (11, 1), (1, 11), (11, 11)]:
    fill(x, 1, z, x, 6, z, "chiseled_sandstone")
fill(1, 4, 1, 11, 4, 11, "cyan_terracotta", "outline")
fill(2, 4, 2, 10, 4, 10, "air")
# windows (east/west walls and qibla wall)
for z in (3, 5, 7, 9):
    fill(1, 2, z, 1, 3, z, "glass_pane")
    fill(11, 2, z, 11, 3, z, "glass_pane")
for x in (3, 9):
    fill(x, 2, 1, x, 3, 1, "glass_pane")
# roof + parapet
fill(1, 6, 1, 11, 6, 11, "smooth_sandstone")
for i in range(1, 12, 2):
    for (x, z) in [(i, 1), (i, 11), (1, i), (11, i)]:
        sb(x, 7, z, "sandstone_wall")
# dome (hemisphere r=4.5 centred on the hall), open ceiling under it
cx, cy, cz, r = 6, 6, 6, 4.5
for x in range(1, 12):
    for z in range(1, 12):
        d2 = (x - cx) ** 2 + (z - cz) ** 2
        if d2 <= 3.2 ** 2:
            sb(x, 6, z, "air")
        for y in range(7, 12):
            d = math.sqrt(d2 + (y - cy) ** 2)
            if r - 1.05 <= d <= r:
                sb(x, y, z, "waxed_oxidized_copper")
sb(6, 11, 6, "waxed_oxidized_copper")
sb(6, 12, 6, "lightning_rod")
# drum ring under the dome
for x in range(2, 11):
    for z in range(2, 11):
        d = math.sqrt((x - cx) ** 2 + (z - cz) ** 2)
        if 3.3 <= d <= 4.4:
            sb(x, 7, z, "cut_sandstone")
fill(6, 8, 6, 6, 9, 6, "iron_chain")
sb(6, 7, 6, "lantern[hanging=true]")
# mihrab (niche in the qibla wall, z=1) with a protruding back
fill(5, 1, 0, 7, 4, 0, "chiseled_sandstone")
fill(6, 1, 1, 6, 3, 1, "air")
fill(5, 1, 1, 5, 3, 1, "chiseled_sandstone")
fill(7, 1, 1, 7, 3, 1, "chiseled_sandstone")
sb(6, 4, 1, "cyan_glazed_terracotta")
sb(6, 0, 1, "green_terracotta")
# minbar (steps beside the mihrab)
sb(8, 1, 2, "sandstone")
sb(8, 2, 2, "sandstone_stairs[facing=south]")
sb(8, 1, 3, "sandstone_stairs[facing=south]")
sb(9, 1, 2, "sandstone_wall")
sb(9, 1, 3, "sandstone_wall")
# prayer rows: red carpet with green row lines, facing the qibla wall
fill(2, 1, 4, 10, 1, 9, "red_carpet")
for z in (4, 6, 8):
    fill(2, 1, z, 10, 1, z, "green_carpet")
# library + chest
fill(2, 1, 10, 3, 2, 10, "bookshelf")
fill(9, 1, 10, 10, 2, 10, "bookshelf")
sb(10, 1, 2, 'chest[facing=west]{LootTable:"islam:chests/mosque"}')
sb(2, 1, 2, "potted_cactus")
# lights
for x, z in [(3, 3), (9, 3), (3, 9), (9, 9)]:
    sb(x, 5, z, "lantern[hanging=true]")
# entrance: pointed arch in the south wall
fill(5, 1, 11, 7, 2, 11, "air")
sb(6, 3, 11, "air")
sb(5, 0, 11, "chiseled_sandstone")
sb(7, 0, 11, "chiseled_sandstone")
# courtyard: wudu pool + cauldrons
fill(5, 0, 14, 8, 0, 16, "chiseled_sandstone")
fill(6, 0, 15, 7, 0, 15, "water")
for x in (1, 2, 3):
    sb(x, 1, 13, "water_cauldron[level=3]")
sb(1, 1, 14, "sandstone_wall")
sb(1, 2, 14, "lantern")
# courtyard lamps
for x, z in [(0, 17), (11, 17)]:
    sb(x, 1, z, "sandstone_wall")
    sb(x, 2, z, "sandstone_wall")
    sb(x, 3, z, "lantern")
# minaret (x 12..14, z 12..14)
fill(12, 1, 12, 14, 9, 14, "cut_sandstone")
fill(13, 1, 13, 13, 10, 13, "air")
for y in range(1, 11):
    sb(13, y, 13, "ladder[facing=north]")
fill(13, 1, 12, 13, 2, 12, "air")
fill(12, 4, 12, 14, 4, 14, "cyan_terracotta", "outline")
fill(12, 8, 12, 14, 8, 14, "cyan_terracotta", "outline")
sb(13, 4, 13, "ladder[facing=north]")
sb(13, 8, 13, "ladder[facing=north]")
fill(12, 10, 12, 14, 10, 14, "smooth_sandstone")
sb(13, 10, 13, "ladder[facing=north]")
for (x, z) in [(12, 12), (13, 12), (14, 12), (12, 13), (14, 13), (12, 14), (14, 14)]:
    sb(x, 11, z, "sandstone_wall")
for (x, z) in [(12, 12), (14, 12), (12, 14), (14, 14)]:
    sb(x, 12, z, "sandstone_wall")
fill(12, 13, 12, 14, 13, 14, "waxed_oxidized_copper")
sb(13, 14, 13, "waxed_oxidized_copper")
sb(13, 15, 13, "lightning_rod")
# the Imam (uses the datapack's own summon so the trades match)
cmds.append(f"execute positioned {OX + 6.5} {OY + 1} {OZ + 4.5} run function islam:imam/summon")
# save with a structure block
pass  # saved by tools/export_structure.py instead

subprocess.run([sys.executable, RCON, "forceload add 90 90 130 130", "kill @e[type=villager]"], capture_output=True)
time.sleep(3)
for i in range(0, len(cmds), 40):
    out = subprocess.run([sys.executable, RCON, *cmds[i:i + 40]], capture_output=True, text=True).stdout
    for line in out.splitlines():
        if any(w in line for w in ("Unknown", "Incorrect", "Expected", "Invalid", "<--", "Could not", "Failed")):
            print("!!", line)
time.sleep(1)
pass
time.sleep(2)
saved = SERVER / "world" / "generated" / "islam" / "structures" / "mosque.nbt"
print("saved:", saved.exists(), saved)
if saved.exists():
    dst = Path(__file__).resolve().parent.parent / "src" / "mosque.nbt"
    dst.parent.mkdir(exist_ok=True)
    shutil.copy(saved, dst)
    print("copied to", dst, dst.stat().st_size, "bytes")
