#!/usr/bin/env python3
"""Builds the Islam Datapack (data + resource pack in one mod jar) for Minecraft Java 26.x.

Run:  python3 build.py           -> build/ (unpacked) and dist/islamdatapack-<ver>.jar
"""
import json, os, shutil, textwrap, zipfile
from pathlib import Path

VERSION = "1.2.0"
MODID = "islamdatapack"
NS = "islam"
PACK_FORMAT = (107, 129)  # 26.2 .. 26.4.1 (data formats); see README
RESOURCE_FORMAT = (88, 104)  # 26.2 .. 26.4.1 (resource formats)
ROOT = Path(__file__).resolve().parent
OUT = ROOT / "build"
DIST = ROOT / "dist"
SRC = ROOT / "src"

files = {}  # relative path -> str | bytes


def J(path, obj):
    files[path] = json.dumps(obj, indent=2, ensure_ascii=False) + "\n"


def S(obj):
    """One-line JSON (valid SNBT) for use inside commands."""
    return json.dumps(obj, ensure_ascii=False, separators=(",", ":"))


def F(name, body):
    """A function file: data/islam/function/<name>.mcfunction"""
    body = textwrap.dedent(body).strip("\n") + "\n"
    files[f"data/{NS}/function/{name}.mcfunction"] = body


def M(name, body):
    """Shorthand for scoreboard objective used everywhere."""
    return name


PREFIX = [{"text": "☪ ", "color": "gold"}, {"text": "Islam ", "color": "dark_green", "bold": True}, {"text": "» ", "color": "gray"}]


def msg(*parts, color="white"):
    out = list(PREFIX)
    for p in parts:
        out.append(p if isinstance(p, dict) else {"text": p, "color": color})
    return S(out)


def btn(label, command, color="aqua", hover=None):
    d = {"text": f"[{label}]", "color": color, "underlined": True,
         "click_event": {"action": "run_command", "command": command}}
    if hover:
        d["hover_event"] = {"action": "show_text", "value": hover}
    return d


# ----------------------------------------------------------------------------
# Calendar constants
# ----------------------------------------------------------------------------
MONTHS = ["Muharram", "Safar", "Rabi' al-Awwal", "Rabi' al-Thani", "Jumada al-Ula",
          "Jumada al-Akhirah", "Rajab", "Sha'ban", "Ramadan", "Shawwal",
          "Dhu al-Qa'dah", "Dhu al-Hijjah"]
MONTH_LEN = [30, 29] * 6  # 354-day lunar year
MONTH_START = [sum(MONTH_LEN[:i]) for i in range(12)]
YEAR_LEN = 354
WORLD_DAY0_DOY = MONTH_START[7]   # world day 0 = 1 Sha'ban, so Ramadan comes ~29 days into a new world
BASE_YEAR = 1448
RAMADAN = MONTH_START[8]          # 236
SHAWWAL = MONTH_START[9]          # 266
DHUL_HIJJAH = MONTH_START[11]     # 325
ARAFAH = DHUL_HIJJAH + 8          # 333
ADHA = DHUL_HIJJAH + 9            # 334
ASHURA = 9
WEEKDAYS = ["Sunday", "Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday"]

# daytime ticks (0 = 06:00). Islamic date changes at Maghrib (12000 = 18:00).
FAJR, DHUHR, ASR, MAGHRIB, ISHA = 22000, 6000, 9000, 12000, 14000
PRAYERS = {1: "Fajr", 2: "Dhuhr", 3: "Asr", 4: "Maghrib", 5: "Isha"}

assert RAMADAN == 236 and SHAWWAL == 266 and ADHA == 334

# ----------------------------------------------------------------------------
# Items
# ----------------------------------------------------------------------------
GOLD = "#e8c25a"
ITEMS = {
    "guide": dict(base="carrot_on_a_stick", name="Islam Guide", color=GOLD,
                  lore=["Right-click to open the guide", "Prayer times, Ramadan, Eid, Zakat & more"]),
    "tasbih": dict(base="carrot_on_a_stick", name="Tasbih", color="#9fd39b",
                   lore=["Prayer beads. Right-click to do dhikr:", "33× SubhanAllah, 33× Alhamdulillah, 34× Allahu Akbar"]),
    "miswak": dict(base="carrot_on_a_stick", name="Miswak", color="#d8c49a", model_parent="item/handheld",
                   lore=["A natural toothstick. Use it before", "prayer, a Sunnah of the Prophet ﷺ"]),
    "prayer_mat": dict(base="red_carpet", name="Prayer Mat (Sajjadah)", color="#e06666",
                       lore=["Place it and pray on it", "(any carpet works as a prayer mat)"]),
    "dates": dict(base="apple", name="Dates", color="#c98b4f",
                  lore=["The Sunnah food for breaking the fast"],
                  comps={"minecraft:food": {"nutrition": 3, "saturation": 3.6},
                         "minecraft:consumable": {"consume_seconds": 0.8}}),
    "maamoul": dict(base="cookie", name="Ma'amoul", color="#f0d9a8",
                    lore=["A date-filled Eid cookie"],
                    comps={"minecraft:food": {"nutrition": 4, "saturation": 2.4}}),
    "kufi": dict(base="leather_helmet", name="Kufi", color="white",
                 lore=["A prayer cap. Wear new clothes on Eid!"],
                 comps={"minecraft:dyed_color": 16777215}),
    "thobe": dict(base="leather_chestplate", name="Thobe", color="white",
                  lore=["A long robe. Wear new clothes on Eid!"],
                  comps={"minecraft:dyed_color": 16777215}),
    "qibla_compass": dict(base="compass", name="Qibla Compass", color="green", vanilla_model=True,
                          lore=["Points toward the Qibla", "Face it when you pray"],
                          comps={"minecraft:lodestone_tracker": {"target": {"pos": [0, 64, 0], "dimension": "minecraft:overworld"}, "tracked": False},
                                 "minecraft:enchantment_glint_override": False}),
}


def item_components(key):
    it = ITEMS[key]
    c = {
        "minecraft:custom_data": {"islam": key},
        "minecraft:item_name": {"text": it["name"], "color": it["color"]},
        "minecraft:lore": [{"text": l, "color": "gray", "italic": False} for l in it["lore"]],
    }
    if not it.get("vanilla_model"):
        c["minecraft:item_model"] = f"{NS}:{key}"
    for k, v in it.get("comps", {}).items():
        c[k] = v
    return c


def item_snbt_for_give(key):
    """item[comp=val,...] form for /give"""
    comps = item_components(key)
    parts = [f"{k}={S(v)}" for k, v in comps.items()]
    return f"minecraft:{ITEMS[key]['base']}[{','.join(parts)}]"


def item_stack(key, count=1):
    return {"id": f"minecraft:{ITEMS[key]['base']}", "count": count, "components": item_components(key)}


def match_item(key):
    """item predicate for `if items` checks"""
    return f"minecraft:{ITEMS[key]['base']}[minecraft:custom_data={S({'islam': key})}]"


for key in ITEMS:
    J(f"data/{NS}/loot_table/items/{key}.json", {
        "type": "minecraft:command",
        "pools": [{"rolls": 1, "entries": [{
            "type": "minecraft:item", "name": f"minecraft:{ITEMS[key]['base']}",
            "modifier": [{"type": "minecraft:set_components", "components": item_components(key)}]}]}]})
    if not ITEMS[key].get("vanilla_model"):
        J(f"assets/{NS}/items/{key}.json", {"model": {"type": "minecraft:model", "model": f"{NS}:item/{key}"}})
        J(f"assets/{NS}/models/item/{key}.json", {"parent": ITEMS[key].get("model_parent", "item/generated"),
                                                   "textures": {"layer0": f"{NS}:item/{key}"}})

# ----------------------------------------------------------------------------
# Recipes
# ----------------------------------------------------------------------------
def recipe(name, kind, result_key, count=1, **kw):
    r = {"type": f"minecraft:crafting_{kind}", "category": "misc", **kw,
         "result": {"id": f"minecraft:{ITEMS[result_key]['base']}", "count": count,
                    "components": item_components(result_key)}}
    J(f"data/{NS}/recipe/{name}.json", r)


recipe("prayer_mat", "shaped", "prayer_mat", pattern=["CGC"], key={"C": "minecraft:red_carpet", "G": "minecraft:gold_nugget"})
recipe("tasbih", "shapeless", "tasbih", ingredients=["minecraft:string", "#minecraft:wooden_buttons", "#minecraft:wooden_buttons", "#minecraft:wooden_buttons"])
recipe("miswak", "shapeless", "miswak", ingredients=["minecraft:stick", "#minecraft:leaves"])
recipe("qibla_compass", "shaped", "qibla_compass", pattern=[" G ", "GCG", " G "], key={"G": "minecraft:gold_nugget", "C": "minecraft:compass"})
recipe("kufi", "shaped", "kufi", pattern=["WWW", "W W"], key={"W": "minecraft:white_wool"})
recipe("thobe", "shaped", "thobe", pattern=["W W", "WWW", "WWW"], key={"W": "minecraft:white_wool"})
recipe("guide", "shapeless", "guide", ingredients=["minecraft:book", "minecraft:green_dye", "minecraft:gold_nugget"])
recipe("maamoul", "shapeless", "maamoul", count=4, ingredients=["minecraft:wheat", "minecraft:sugar", "minecraft:apple"])
RECIPES = ["prayer_mat", "tasbih", "miswak", "qibla_compass", "kufi", "thobe", "guide", "maamoul"]

# ----------------------------------------------------------------------------
# Tags & predicates
# ----------------------------------------------------------------------------
J("data/minecraft/tags/function/load.json", {"values": [f"{NS}:load"]})
J("data/minecraft/tags/function/tick.json", {"values": [f"{NS}:tick"]})
J(f"data/{NS}/tags/item/charity_food.json", {"values": [
    "minecraft:bread", "minecraft:apple", "minecraft:cookie", "minecraft:baked_potato", "minecraft:carrot",
    "minecraft:potato", "minecraft:wheat", "minecraft:melon_slice", "minecraft:sweet_berries", "minecraft:pumpkin_pie",
    "minecraft:cooked_beef", "minecraft:cooked_mutton", "minecraft:cooked_chicken", "minecraft:cooked_cod",
    "minecraft:cooked_salmon", "minecraft:beetroot", "minecraft:mushroom_stew", "minecraft:honey_bottle",
    "minecraft:golden_carrot", "minecraft:dried_kelp"]})
J(f"data/{NS}/tags/item/qurbani_meat.json", {"values": [
    "minecraft:mutton", "minecraft:cooked_mutton", "minecraft:beef", "minecraft:cooked_beef"]})
J(f"data/{NS}/tags/item/sweets.json", {"values": [
    "minecraft:cookie", "minecraft:pumpkin_pie", "minecraft:honey_bottle"]})
J(f"data/{NS}/tags/entity_type/qurbani.json", {"values": ["minecraft:sheep", "minecraft:goat", "minecraft:cow"]})
J(f"data/{NS}/tags/worldgen/biome/dry.json", {"values": [
    "minecraft:desert", "minecraft:badlands", "minecraft:eroded_badlands", "minecraft:wooded_badlands",
    "minecraft:savanna", "minecraft:savanna_plateau", "minecraft:windswept_savanna"]})
J(f"data/{NS}/tags/worldgen/biome/has_mosque.json", {"values": [
    "minecraft:desert", "minecraft:savanna", "minecraft:savanna_plateau", "minecraft:plains",
    "minecraft:sunflower_plains", "minecraft:meadow", "minecraft:badlands"]})
J(f"data/{NS}/predicate/sneaking.json", {"type": "minecraft:entity_properties", "entity": "this",
                                          "predicate": {"minecraft:flags": {"is_sneaking": True}}})
J(f"data/{NS}/predicate/baby.json", {"type": "minecraft:entity_properties", "entity": "this",
                                      "predicate": {"minecraft:flags": {"is_baby": True}}})
J(f"data/{NS}/predicate/riding.json", {"type": "minecraft:entity_properties", "entity": "this",
                                        "predicate": {"minecraft:vehicle": {}}})
J(f"data/{NS}/predicate/raining.json", {"type": "minecraft:weather_check", "raining": True})

# ----------------------------------------------------------------------------
# Advancements
# ----------------------------------------------------------------------------
def adv(name, parent, icon, title, desc, frame="task", hidden=False, criteria=None, reward_fn=None, xp=0):
    icon_obj = item_stack(icon) if icon in ITEMS else {"id": icon}
    if isinstance(icon_obj, dict) and "count" in icon_obj:
        icon_obj = {"id": icon_obj["id"], "components": {k: v for k, v in icon_obj["components"].items()
                                                          if k in ("minecraft:item_model", "minecraft:dyed_color")}}
    a = {"display": {"icon": icon_obj, "title": {"text": title}, "description": {"text": desc},
                     "frame": frame, "show_toast": True, "announce_to_chat": True, "hidden": hidden},
         "criteria": criteria or {"done": {"trigger": "minecraft:impossible"}},
         "sends_telemetry_event": False}
    if parent:
        a["parent"] = f"{NS}:{parent}"
    else:
        a["display"]["background"] = "minecraft:block/cut_sandstone"
        a["display"]["announce_to_chat"] = False
        a["display"]["show_toast"] = False
    rw = {}
    if xp:
        rw["experience"] = xp
    if reward_fn:
        rw["function"] = reward_fn
    if rw:
        a["rewards"] = rw
    J(f"data/{NS}/advancement/{name}.json", a)


adv("root", None, "guide", "Islam", "As-salamu alaykum! Pray, fast, give and celebrate",
    criteria={"tick": {"trigger": "minecraft:tick"}})
adv("wudu", "root", "minecraft:water_bucket", "Purity Is Half of Faith", "Perform wudu (crouch in water)", xp=5)
adv("salah", "wudu", "prayer_mat", "The First Prayer", "Pray one of the five daily prayers", xp=10)
adv("five", "salah", "minecraft:clock", "The Five Daily Prayers", "Pray all five prayers in one day", frame="goal", xp=30)
adv("streak", "five", "minecraft:clock", "Steadfast", "Pray all five prayers on 7 different days", frame="challenge", xp=100)
adv("jamaah", "salah", "minecraft:villager_spawn_egg", "Twenty-Seven Times Better", "Pray in congregation with another player or an Imam", xp=15)
adv("jumuah", "jamaah", "minecraft:bell", "Jumu'ah Mubarak", "Pray Dhuhr in congregation on a Friday", frame="goal", xp=25)
adv("mat", "salah", "prayer_mat", "On the Sajjadah", "Pray on a prayer mat (any carpet)", xp=5)
adv("miswak", "salah", "miswak", "The Sunnah of the Miswak", "Use a miswak, then pray", xp=5)
adv("dhikr", "root", "tasbih", "SubhanAllah", "Complete a full tasbih (100 dhikr)", xp=10)
adv("dhikr1000", "dhikr", "tasbih", "Remembrance", "Do 1,000 dhikr with a tasbih", frame="goal", xp=40)
adv("sadaqah", "root", "minecraft:emerald", "Charity Does Not Decrease Wealth", "Give sadaqah: drop emeralds or food next to a villager", xp=10)
adv("zakat", "sadaqah", "minecraft:emerald_block", "Purified Wealth", "Pay your yearly zakat from the guide", frame="goal", xp=30)
adv("mosque", "root", "minecraft:cut_sandstone", "The House of Allah", "Find a mosque (use /locate structure islam:mosque)", xp=20)
adv("fast", "root", "dates", "Sawm", "Fast a day of Ramadan from Fajr to Maghrib", xp=20)
adv("suhoor", "fast", "minecraft:bread", "There Is Blessing in Suhoor", "Eat suhoor between 00:00 and 04:00 in Ramadan", xp=10)
adv("iftar", "fast", "dates", "Iftar", "Break your fast with dates or water", xp=10)
adv("taraweeh", "fast", "minecraft:lantern", "Taraweeh", "Pray again after Isha on a Ramadan night", xp=15)
adv("feed", "fast", "minecraft:bread", "Feeding the Fasting", "Give food to a villager at iftar time", xp=15)
adv("qadr", "taraweeh", "minecraft:nether_star", "Better Than a Thousand Months",
    "Pray on Laylat al-Qadr, one of the odd nights of Ramadan's last ten", frame="challenge", xp=100)
adv("ramadan", "fast", "minecraft:lantern", "Ramadan Complete", "Fast all 30 days of Ramadan", frame="challenge", xp=150)
adv("fitr_zakat", "feed", "minecraft:wheat", "Zakat al-Fitr", "Give food to a villager before the Eid prayer", xp=15)
adv("eid_fitr", "fast", "maamoul", "Eid Mubarak!", "Pray the Eid al-Fitr prayer", frame="goal", xp=30)
adv("eidi", "eid_fitr", "minecraft:emerald", "Eidi", "Give an emerald to a child (baby villager) on Eid", xp=15)
adv("clothes", "eid_fitr", "kufi", "Best Clothes for Eid", "Wear a kufi or a thobe on Eid", xp=10)
adv("arafah", "root", "minecraft:sunflower", "The Day of Arafah", "Fast on the Day of Arafah (9 Dhu al-Hijjah)", xp=30)
adv("eid_adha", "arafah", "minecraft:white_wool", "Eid al-Adha", "Pray the Eid al-Adha prayer", frame="goal", xp=30)
adv("qurbani", "eid_adha", "minecraft:iron_sword", "Qurbani", "Sacrifice a sheep, goat or cow on Eid al-Adha", xp=20)
adv("share", "qurbani", "minecraft:cooked_mutton", "Share the Meat", "Give Qurbani meat to a villager", xp=20)
adv("ashura", "root", "minecraft:water_bucket", "The Day of Ashura", "Fast on the Day of Ashura (10 Muharram)", xp=20)

# Event detectors (hidden, no display)
def detector(name, criteria, fn, requirements=None):
    a = {"criteria": criteria, "rewards": {"function": f"{NS}:{fn}"}, "sends_telemetry_event": False}
    if requirements:
        a["requirements"] = requirements
    J(f"data/{NS}/advancement/detect/{name}.json", a)


detector("eat_any", {"ate": {"trigger": "minecraft:consume_item"}}, "food/flag_any")
detector("eat_pork", {"ate": {"trigger": "minecraft:consume_item", "conditions": {"item": {
    "items": ["minecraft:porkchop", "minecraft:cooked_porkchop"]}}}}, "food/flag_pork")
detector("eat_carrion", {"ate": {"trigger": "minecraft:consume_item", "conditions": {"item": {
    "items": "minecraft:rotten_flesh"}}}}, "food/flag_carrion")
detector("eat_dates", {"ate": {"trigger": "minecraft:consume_item", "conditions": {"item": {
    "items": "minecraft:apple", "components": {"minecraft:custom_data": {"islam": "dates"}}}}}}, "food/flag_dates")
detector("drink_water", {"ate": {"trigger": "minecraft:consume_item", "conditions": {"item": {
    "items": "minecraft:potion", "components": {"minecraft:potion_contents": {"potion": "minecraft:water"}}}}}}, "food/flag_water")
detector("eat_sweet", {"ate": {"trigger": "minecraft:consume_item", "conditions": {"item": {
    "items": "#islam:sweets"}}}}, "food/flag_sweet")
detector("qurbani", {"kill": {"trigger": "minecraft:player_killed_entity", "conditions": {"entity":
    {"type": "minecraft:entity_properties", "entity": "this", "predicate": {"minecraft:entity_type": "#islam:qurbani"}}}}}, "eid/qurbani")
detector("mosque", {"found": {"trigger": "minecraft:location", "conditions": {"player":
    {"type": "minecraft:entity_properties", "entity": "this",
     "predicate": {"minecraft:location": {"structures": f"{NS}:mosque"}}}}}}, "items/found_mosque")

for f in ["any", "pork", "carrion", "dates", "water", "sweet"]:
    key = {"any": "eat_any", "pork": "eat_pork", "carrion": "eat_carrion", "dates": "eat_dates",
           "water": "drink_water", "sweet": "eat_sweet"}[f]
    F(f"food/flag_{f}", f"""
        advancement revoke @s only {NS}:detect/{key}
        scoreboard players set @s isl.ate_{f} 1
    """)

# ----------------------------------------------------------------------------
# Scoreboards / load
# ----------------------------------------------------------------------------
OBJ_DUMMY = ["math", "joined", "wuduT", "prayT", "px", "pz", "pDate", "p1", "p2", "p3", "p4", "p5", "pTar", "pToday",
             "fullDays", "lastFull", "ate_any", "ate_pork", "ate_carrion", "ate_dates", "ate_water", "ate_sweet",
             "foodPrev", "eatCd", "fDate", "fast", "ramDays", "ramYear", "iftar", "tasbih", "tasbihT", "tasbihD",
             "sadaqah", "zakatY", "miswak", "gift", "dropT", "greet", "bism", "forgot", "hamd", "hamdT",
             "cFast", "cSuhoor", "cIftar", "cTaraweeh", "cFeed", "cQadr", "cRamadan", "cFitrZ", "cEidF", "cEidi",
             "cClothes", "cSweet", "cArafah", "cEidA", "cQurbani", "cShare", "cAshura"]
OBJ_CRIT = {"food": "food", "sleep": "minecraft.custom:minecraft.sleep_in_bed", "deaths": "deathCount",
            "coas": "minecraft.used:minecraft.carrot_on_a_stick", "drop": "minecraft.custom:minecraft.drop"}

lines = [f"scoreboard objectives add isl.{o} dummy" for o in OBJ_DUMMY]
lines += [f"scoreboard objectives add isl.{o} {c}" for o, c in OBJ_CRIT.items()]
lines += ["scoreboard objectives add islam trigger"]
consts = [7, 10, 20, 24, 30, 40, 60, 100, 354, 1000, 24000]
lines += [f"scoreboard players set #{c} isl.math {c}" for c in consts]
F("load", "\n".join(lines) + f"""
    execute unless score #init isl.math matches 1 run function {NS}:init
    execute unless score #strictbism isl.math matches 0..1 run scoreboard players set #strictbism isl.math 1
    data modify storage {NS}:data months set value {S(MONTHS)}
    # compute the time once without announcing anything
    scoreboard players set #quiet isl.math 1
    function {NS}:time/update
    scoreboard players set #quiet isl.math 0
    tellraw @a {msg("Islam Datapack loaded. Bismillah! ", btn("Open the Guide", "trigger islam set 1"), " ",
                    btn("Settings", "trigger islam set 10", color="yellow", hover="Settings and time skips (operators only)"))}
""")

F("init", f"""
    scoreboard players set #init isl.math 1
    scoreboard players set #adhan isl.math 1
    scoreboard players set #halal isl.math 1
    scoreboard players set #fastrules isl.math 1
    scoreboard players set #blessings isl.math 1
    scoreboard players set #holidays isl.math 1
    data modify storage {NS}:data qibla set value {{x:0,z:0}}
""")

F("uninstall", "\n".join([f"scoreboard objectives remove isl.{o}" for o in OBJ_DUMMY + list(OBJ_CRIT)]) + f"""
    scoreboard objectives remove islam
    data remove storage {NS}:data qibla
    data remove storage {NS}:data now
    kill @e[type=marker,tag=islam.aim]
    tellraw @a {msg("Islam Datapack data removed. Now delete the mod jar and run /reload.")}
""")

# ----------------------------------------------------------------------------
# Main loops
# ----------------------------------------------------------------------------
F("tick", f"""
    # strict Bismillah: only while the companion Paper plugin (which reads chat) keeps #plugin topped up
    execute if score #plugin isl.bism matches 1.. run scoreboard players remove #plugin isl.bism 1
    execute store success score #bismOn isl.math if score #strictbism isl.math matches 1 if score #plugin isl.bism matches 1..
    scoreboard players add #tick isl.math 1
    execute if score #tick isl.math matches 20.. run function {NS}:slow
    execute as @a at @s run function {NS}:player/tick
""")

F("slow", f"""
    scoreboard players set #tick isl.math 0
    function {NS}:time/update
    scoreboard players enable @a islam
    execute as @a unless score @s isl.joined matches 1 run function {NS}:player/first_join
    execute as @e[type=villager] at @s run function {NS}:charity/check
    execute as @a at @s run function {NS}:player/slow
    execute as @e[type=villager,tag=islam.imam] at @s run function {NS}:imam/tick
    # rain: dua for rain
    execute if predicate {NS}:raining unless score #rain isl.math matches 1 if score #blessings isl.math matches 1 run tellraw @a {msg({"text":"It's raining. Dua: ", "color":"gray"}, {"text":"Allahumma sayyiban nafi'an", "color":"aqua", "italic":True}, {"text":" (O Allah, make it a beneficial rain)", "color":"gray"})}
    execute store success score #rain isl.math if predicate {NS}:raining
""")

F("player/first_join", f"""
    scoreboard players set @s isl.joined 1
    loot give @s loot {NS}:items/guide
    RECIPE_LINES
    tellraw @s {msg("As-salamu alaykum! You received the ", {"text":"Islam Guide","color":GOLD}, ". Right-click it to begin, or ", btn("open it here", "trigger islam set 1"), ".")}
""")
# `recipe give @s *` gives all recipes; restrict to ours instead:
files[f"data/{NS}/function/player/first_join.mcfunction"] = files[f"data/{NS}/function/player/first_join.mcfunction"].replace(
    "RECIPE_LINES", "\n".join(f"recipe give @s {NS}:{r}" for r in RECIPES))

F("player/tick", f"""
    # food: flags set by advancements last tick, foodPrev = hunger before eating
    execute if score @s isl.ate_any matches 1.. run function {NS}:food/process
    execute if score @s isl.forgot matches 1.. run function {NS}:food/forgot_tick
    execute if score @s isl.hamdT matches 1.. run function {NS}:food/hamd_tick
    scoreboard players set @s isl.hamd 0
    execute if score @s isl.bism matches 1.. run scoreboard players remove @s isl.bism 1
    scoreboard players operation @s isl.foodPrev = @s isl.food
    execute if score @s isl.eatCd matches 1.. run scoreboard players remove @s isl.eatCd 1
    execute if score @s isl.dropT matches 1.. run scoreboard players remove @s isl.dropT 1
    execute if score @s isl.drop matches 1.. run function {NS}:charity/tag_drops
    # wudu, sleep, death
    execute if predicate {NS}:sneaking run function {NS}:wudu/check
    execute unless predicate {NS}:sneaking run scoreboard players set @s isl.wuduT 0
    execute if score @s isl.sleep matches 1.. run function {NS}:wudu/slept
    execute if score @s isl.deaths matches 1.. run function {NS}:player/died
    # prayer: crouch + look down (sujood)
    execute if predicate {NS}:sneaking if entity @s[x_rotation=45..90] unless block ~ ~ ~ minecraft:water run function {NS}:prayer/sujood
    execute unless predicate {NS}:sneaking run scoreboard players set @s isl.prayT 0
    execute unless entity @s[x_rotation=45..90] run scoreboard players set @s isl.prayT 0
    # right-click items
    execute if score @s isl.coas matches 1.. run function {NS}:items/use
    # menu trigger
    execute if score @s islam matches 1.. run function {NS}:menu/trigger
""")

F("player/slow", f"""
    # holding a clock or Qibla compass shows the Hijri date and prayer
    execute if items entity @s weapon.* minecraft:clock run function {NS}:ui/clock with storage {NS}:data now
    execute if items entity @s weapon.mainhand {match_item("qibla_compass")} run function {NS}:items/calibrate_main with storage {NS}:data qibla
    execute if items entity @s weapon.offhand {match_item("qibla_compass")} run function {NS}:items/calibrate_off with storage {NS}:data qibla
    # fasting: anyone online when the fast is running is fasting (until they eat)
    execute if score #fastNow isl.math matches 1 unless score @s isl.fDate = #date isl.math run function {NS}:fast/start_player
    # Eid
    execute if score #eidDay isl.math matches 1.. if score #holidays isl.math matches 1 unless score @s isl.gift = #giftKey isl.math run function {NS}:eid/gift
    execute if score #eidDay isl.math matches 1 if items entity @s armor.head {match_item("kufi")} run function {NS}:eid/clothes
    execute if score #eidDay isl.math matches 1 if items entity @s armor.chest {match_item("thobe")} run function {NS}:eid/clothes
    # travel dua when mounting
    execute if predicate {NS}:riding unless entity @s[tag=islam.riding] if score #blessings isl.math matches 1 run tellraw @s {msg({"text":"Travel dua: ","color":"gray"}, {"text":"Subhanalladhi sakhkhara lana hadha wa ma kunna lahu muqrinin","color":"aqua","italic":True}, {"text":" (Glory be to the One who has placed this at our service, 43:13)","color":"gray"})}
    execute if predicate {NS}:riding run tag @s add islam.riding
    execute unless predicate {NS}:riding run tag @s remove islam.riding
""")

F("player/died", f"""
    scoreboard players set @s isl.deaths 0
    tag @s remove islam.wudu
    scoreboard players set @s isl.tasbih 0
    scoreboard players set @s isl.forgot 0
    scoreboard players set @s isl.hamdT 0
""")

# ----------------------------------------------------------------------------
# Time & calendar
# ----------------------------------------------------------------------------
month_lines = []
for i in range(12):
    lo, hi = MONTH_START[i], MONTH_START[i] + MONTH_LEN[i] - 1
    month_lines.append(f"execute if score #doy isl.math matches {lo}..{hi} run scoreboard players set #month isl.math {i + 1}")
    month_lines.append(f"execute if score #doy isl.math matches {lo}..{hi} run scoreboard players set #mstart isl.math {lo}")
    month_lines.append(f'execute if score #doy isl.math matches {lo}..{hi} run data modify storage {NS}:data now.month set value "{MONTHS[i]}"')
wk_lines = [f'execute if score #wk isl.math matches {i} run data modify storage {NS}:data now.weekday set value "{d}"'
            for i, d in enumerate(WEEKDAYS)]

PRAYER_STATUS = [
    # (dt range, current, next)
    ("22000..23999", "Fajr (until 06:00)", "Dhuhr at 12:00"),
    ("0..5999", "No prayer due (sunrise to noon)", "Dhuhr at 12:00"),
    ("6000..8999", "Dhuhr (until 15:00)", "Asr at 15:00"),
    ("9000..11999", "Asr (until 18:00)", "Maghrib at 18:00"),
    ("12000..13999", "Maghrib (until 20:00)", "Isha at 20:00"),
    ("14000..21999", "Isha (until 04:00)", "Fajr at 04:00"),
]
status_lines = []
for rng, cur, nxt in PRAYER_STATUS:
    status_lines.append(f'execute if score #dt isl.math matches {rng} run data modify storage {NS}:data now.current set value "{cur}"')
    status_lines.append(f'execute if score #dt isl.math matches {rng} run data modify storage {NS}:data now.next set value "{nxt}"')
status_lines.append(f'execute if score #prayer isl.math matches 2 if score #wk isl.math matches 5 run data modify storage {NS}:data now.current set value "Jumu\'ah / Dhuhr (until 15:00)"')
status_lines.append(f'execute if score #eidNow isl.math matches 1 run data modify storage {NS}:data now.current set value "Eid prayer (until 12:00)"')

F("time/update", f"""
    execute store result score #dt isl.math run time query day
    execute store result score #wday isl.math run time query day repetition
    # The Islamic day starts at Maghrib (18:00 = 12000 ticks)
    scoreboard players operation #date isl.math = #wday isl.math
    execute if score #dt isl.math matches 12000.. run scoreboard players add #date isl.math 1
    scoreboard players operation #abs isl.math = #date isl.math
    scoreboard players add #abs isl.math {WORLD_DAY0_DOY}
    scoreboard players operation #year isl.math = #abs isl.math
    scoreboard players operation #year isl.math /= #354 isl.math
    scoreboard players add #year isl.math {BASE_YEAR}
    scoreboard players operation #doy isl.math = #abs isl.math
    scoreboard players operation #doy isl.math %= #354 isl.math
""" + "\n".join(month_lines) + f"""
    scoreboard players operation #mday isl.math = #doy isl.math
    scoreboard players operation #mday isl.math -= #mstart isl.math
    scoreboard players add #mday isl.math 1
    # civil weekday (changes at midnight, like the clock): 0 = Sunday, 5 = Friday
    scoreboard players operation #civ isl.math = #wday isl.math
    execute if score #dt isl.math matches 18000.. run scoreboard players add #civ isl.math 1
    scoreboard players operation #wk isl.math = #civ isl.math
    scoreboard players operation #wk isl.math %= #7 isl.math
""" + "\n".join(wk_lines) + f"""
    # clock time
    scoreboard players operation #hour isl.math = #dt isl.math
    scoreboard players operation #hour isl.math /= #1000 isl.math
    scoreboard players add #hour isl.math 6
    execute if score #hour isl.math matches 24.. run scoreboard players remove #hour isl.math 24
    scoreboard players operation #min isl.math = #dt isl.math
    scoreboard players operation #min isl.math %= #1000 isl.math
    scoreboard players operation #min isl.math *= #60 isl.math
    scoreboard players operation #min isl.math /= #1000 isl.math
    scoreboard players operation #m10 isl.math = #min isl.math
    scoreboard players operation #m10 isl.math /= #10 isl.math
    scoreboard players operation #m1 isl.math = #min isl.math
    scoreboard players operation #m1 isl.math %= #10 isl.math
    # prayer windows
    scoreboard players set #prayer isl.math 0
    execute if score #dt isl.math matches {FAJR}..23999 run scoreboard players set #prayer isl.math 1
    execute if score #dt isl.math matches {DHUHR}..{ASR - 1} run scoreboard players set #prayer isl.math 2
    execute if score #dt isl.math matches {ASR}..{MAGHRIB - 1} run scoreboard players set #prayer isl.math 3
    execute if score #dt isl.math matches {MAGHRIB}..{ISHA - 1} run scoreboard players set #prayer isl.math 4
    execute if score #dt isl.math matches {ISHA}..{FAJR - 1} run scoreboard players set #prayer isl.math 5
    # holidays & fasting
    scoreboard players set #fastDay isl.math 0
    execute if score #doy isl.math matches {RAMADAN}..{SHAWWAL - 1} run scoreboard players set #fastDay isl.math 1
    execute if score #doy isl.math matches {ARAFAH} run scoreboard players set #fastDay isl.math 2
    execute if score #doy isl.math matches {ASHURA} run scoreboard players set #fastDay isl.math 2
    execute if score #holidays isl.math matches 0 run scoreboard players set #fastDay isl.math 0
    scoreboard players set #fastNow isl.math 0
    execute if score #fastDay isl.math matches 1.. if score #dt isl.math matches {FAJR}.. run scoreboard players set #fastNow isl.math 1
    execute if score #fastDay isl.math matches 1.. if score #dt isl.math matches ..{MAGHRIB - 1} run scoreboard players set #fastNow isl.math 1
    execute if score #fastNow isl.math matches 1 run scoreboard players operation #lastFastDay isl.math = #fastDay isl.math
    execute if score #fastNow isl.math matches 1 run scoreboard players operation #lastFastDoy isl.math = #doy isl.math
    scoreboard players set #ramNight isl.math 0
    execute if score #doy isl.math matches {RAMADAN}..{SHAWWAL - 1} if score #dt isl.math matches 12000.. run scoreboard players set #ramNight isl.math 1
    scoreboard players set #suhoor isl.math 0
    execute if score #doy isl.math matches {RAMADAN}..{SHAWWAL - 1} if score #dt isl.math matches 18000..{FAJR - 1} run scoreboard players set #suhoor isl.math 1
    scoreboard players set #iftarTime isl.math 0
    execute if score #prayer isl.math matches 4 if score #doy isl.math matches {RAMADAN + 1}..{SHAWWAL} run scoreboard players set #iftarTime isl.math 1
    scoreboard players set #eidDay isl.math 0
    execute if score #doy isl.math matches {SHAWWAL} run scoreboard players set #eidDay isl.math 1
    execute if score #doy isl.math matches {ADHA} run scoreboard players set #eidDay isl.math 2
    execute if score #holidays isl.math matches 0 run scoreboard players set #eidDay isl.math 0
    scoreboard players set #eidNow isl.math 0
    execute if score #eidDay isl.math matches 1.. if score #dt isl.math matches 1000..5999 run scoreboard players set #eidNow isl.math 1
    scoreboard players operation #giftKey isl.math = #year isl.math
    scoreboard players operation #giftKey isl.math *= #10 isl.math
    scoreboard players operation #giftKey isl.math += #eidDay isl.math
    # Laylat al-Qadr: one hidden odd night of the last ten, chosen each Ramadan
    execute if score #doy isl.math matches {RAMADAN}..{SHAWWAL - 1} unless score #qadrYear isl.math = #year isl.math run function {NS}:ramadan/choose_qadr
    scoreboard players set #qadrNow isl.math 0
    scoreboard players operation #qadrDoy isl.math = #qadr isl.math
    scoreboard players add #qadrDoy isl.math {RAMADAN - 1}
    execute if score #qadrYear isl.math = #year isl.math if score #doy isl.math = #qadrDoy isl.math if score #dt isl.math matches 12000.. run scoreboard players set #qadrNow isl.math 1
    # countdowns (days)
    function {NS}:time/countdowns
    # strings for the UI
    execute store result storage {NS}:data now.mday int 1 run scoreboard players get #mday isl.math
    execute store result storage {NS}:data now.year int 1 run scoreboard players get #year isl.math
    execute store result storage {NS}:data now.hour int 1 run scoreboard players get #hour isl.math
    execute store result storage {NS}:data now.m10 int 1 run scoreboard players get #m10 isl.math
    execute store result storage {NS}:data now.m1 int 1 run scoreboard players get #m1 isl.math
""" + "\n".join(status_lines) + f"""
    function {NS}:time/format with storage {NS}:data now
    # changes
    execute unless score #prayer isl.math = #lastPrayer isl.math run function {NS}:prayer/changed
    execute unless score #date isl.math = #lastDate isl.math run function {NS}:time/new_date
    execute unless score #fastNow isl.math = #lastFast isl.math run function {NS}:fast/changed
""")

F("time/format", f"""
    $data modify storage {NS}:data now.date set value "$(month) $(mday), $(year) AH"
    $data modify storage {NS}:data now.time set value "$(hour):$(m10)$(m1)"
""")


def countdown(var, target):
    return f"""
    scoreboard players set #{var} isl.math {target}
    scoreboard players operation #{var} isl.math -= #doy isl.math
    execute if score #{var} isl.math matches ..-1 run scoreboard players add #{var} isl.math {YEAR_LEN}
    execute store result storage {NS}:data now.{var} int 1 run scoreboard players get #{var} isl.math"""


F("time/countdowns", countdown("toRamadan", RAMADAN) + countdown("toFitr", SHAWWAL) + countdown("toAdha", ADHA) + f"""
    scoreboard players operation #ramDay isl.math = #doy isl.math
    scoreboard players remove #ramDay isl.math {RAMADAN - 1}
    execute store result storage {NS}:data now.ramDay int 1 run scoreboard players get #ramDay isl.math
""")

F("ramadan/choose_qadr", f"""
    scoreboard players operation #qadrYear isl.math = #year isl.math
    execute store result score #qadr isl.math run random value 0..4
    scoreboard players operation #qadr isl.math *= #10 isl.math
    scoreboard players operation #qadr isl.math /= #10 isl.math
    scoreboard players add #qadr isl.math 0
    scoreboard players operation #qadr isl.math += #qadr isl.math
    scoreboard players add #qadr isl.math 21
""")
# (r*2 + 21 = 21,23,25,27,29)

F("ui/clock", f"""
    $title @s actionbar [{{"text":"☪ ","color":"gold"}},{{"text":"$(date)","color":"green"}},{{"text":"  •  $(weekday) $(time)  •  ","color":"gray"}},{{"text":"$(current)","color":"white"}}]
""")


def announce(*parts):
    return f"tellraw @a {msg(*parts)}"


def title(t, sub, color="gold"):
    return (f"title @a title {S({'text': t, 'color': color})}\n"
            f"title @a subtitle {S({'text': sub, 'color': 'white'})}")


FIREWORK = ('summon firework_rocket ~ ~2 ~ {LifeTime:30,FireworksItem:{id:"minecraft:firework_rocket",count:1,'
            'components:{"minecraft:fireworks":{flight_duration:1,explosions:[{shape:"large_ball",colors:[I;3066993,15844367],'
            'fade_colors:[I;16777215],has_twinkle:true,has_trail:true}]}}}}')

F("time/new_date", f"""
    scoreboard players operation #lastDate isl.math = #date isl.math
    tag @a remove islam.greeted
    execute if score #quiet isl.math matches 1 run return 0
    execute unless score #holidays isl.math matches 1 run return 0
    execute if score #doy isl.math matches 0 run function {NS}:holiday/new_year
    execute if score #doy isl.math matches {ASHURA} run {announce("Tonight begins the ", {"text":"Day of Ashura","color":"aqua"}, " (10 Muharram). Fasting it is recommended: don't eat from Fajr (04:00) until Maghrib (18:00).")}
    execute if score #doy isl.math matches {RAMADAN} run function {NS}:holiday/ramadan
    execute if score #doy isl.math matches {RAMADAN + 20} run {announce("The ", {"text":"last ten nights","color":"aqua"}, " of Ramadan have begun. Seek ", {"text":"Laylat al-Qadr","color":"gold"}, " by praying in the odd nights!")}
    execute if score #doy isl.math matches {SHAWWAL} run function {NS}:holiday/eid_fitr
    execute if score #doy isl.math matches {DHUL_HIJJAH} run {announce("The first ten days of ", {"text":"Dhu al-Hijjah","color":"aqua"}, " have begun, the best days of the year for good deeds.")}
    execute if score #doy isl.math matches {ARAFAH} run {announce("Tonight begins the ", {"text":"Day of Arafah","color":"aqua"}, ". Pilgrims stand at Arafat, and fasting it is recommended for everyone else.")}
    execute if score #doy isl.math matches {ADHA} run function {NS}:holiday/eid_adha
""")

F("holiday/new_year", f"""
    {title("Happy New Year", "1 Muharram")}
    function {NS}:holiday/new_year_msg with storage {NS}:data now
""")
F("holiday/new_year_msg", f"""
    $tellraw @a {msg("Happy Islamic New Year! Welcome to ", {"text":"$(year) AH","color":"gold"}, ".")}
""")
F("holiday/ramadan", f"""
    {title("Ramadan Mubarak!", "The crescent moon has been sighted")}
    {announce({"text":"Ramadan Mubarak! ","color":"gold"}, "Fasting starts at ", {"text":"Fajr (04:00)","color":"aqua"}, ". Eat suhoor before then, and pray Taraweeh tonight after Isha. ", btn("Ramadan guide", "trigger islam set 3"))}
    {announce({"text":"\"O you who have believed, fasting is prescribed for you as it was prescribed for those before you, that you may become righteous.\" (2:183)","color":"gray","italic":True})}
    execute as @a at @s run playsound minecraft:block.beacon.activate master @s ~ ~ ~ 0.6 1.2
""")
F("holiday/eid_fitr", f"""
    {title("Eid Mubarak!", "Eid al-Fitr")}
    {announce({"text":"Eid Mubarak! ","color":"gold"}, "Ramadan is over. Pray the ", {"text":"Eid prayer","color":"aqua"}, " tomorrow morning (07:00 to 12:00), give ", {"text":"Eidi","color":"aqua"}, " to a child, and wear your best clothes! ", btn("Eid guide", "trigger islam set 4"))}
    execute at @a run {FIREWORK}
    execute as @a at @s run playsound minecraft:ui.toast.challenge_complete master @s ~ ~ ~ 0.8 1
""")
F("holiday/eid_adha", f"""
    {title("Eid Mubarak!", "Eid al-Adha")}
    {announce({"text":"Eid al-Adha Mubarak! ","color":"gold"}, "Pray the Eid prayer tomorrow morning (07:00 to 12:00). For Qurbani, sacrifice a sheep, goat or cow with a sword (days 10 to 13), then share the meat. ", btn("Eid guide", "trigger islam set 4"))}
    execute at @a run {FIREWORK}
    execute as @a at @s run playsound minecraft:ui.toast.challenge_complete master @s ~ ~ ~ 0.8 1
""")

# ----------------------------------------------------------------------------
# Prayer
# ----------------------------------------------------------------------------
F("prayer/changed", f"""
    scoreboard players operation #lastPrayer isl.math = #prayer isl.math
    execute if score #prayer isl.math matches 5 run scoreboard players set @a isl.iftar 0
    execute if score #quiet isl.math matches 1 run return 0
    execute if score #prayer isl.math matches 0 run return 0
    execute if score #adhan isl.math matches 1 run function {NS}:prayer/adhan
""")

adhan_lines = []
for pid, name in PRAYERS.items():
    extra = []
    if pid == 1:
        extra = [{"text": " As-salatu khayrun minan-nawm: prayer is better than sleep.", "color": "gray", "italic": True}]
    adhan_lines.append(
        f"execute if score #prayer isl.math matches {pid} unless score #jumuah isl.math matches 1 run tellraw @a "
        + msg({"text": "Allahu Akbar! ", "color": "gold"}, "It is time for ", {"text": name, "color": "aqua", "bold": True},
              " prayer. ", *extra, " ", btn("How to pray", "trigger islam set 2")))
F("prayer/adhan", f"""
    scoreboard players set #jumuah isl.math 0
    execute if score #prayer isl.math matches 2 if score #wk isl.math matches 5 run scoreboard players set #jumuah isl.math 1
""" + "\n".join(adhan_lines) + f"""
    execute if score #jumuah isl.math matches 1 run tellraw @a {msg({"text":"Allahu Akbar! ","color":"gold"}, "It is ", {"text":"Jumu'ah","color":"aqua","bold":True}, ", the Friday prayer. Gather and pray Dhuhr together (with other players or an Imam). ", btn("How to pray", "trigger islam set 2"))}
    execute as @a at @s run playsound minecraft:block.note_block.flute master @s ~ ~ ~ 0.7 0.8
    schedule function {NS}:prayer/adhan2 8t
    execute as @e[type=villager,tag=islam.imam] at @s run particle minecraft:note ~ ~2.3 ~ 0.3 0.2 0.3 1 4
""")
F("prayer/adhan2", """
    execute as @a at @s run playsound minecraft:block.note_block.flute master @s ~ ~ ~ 0.7 1.0
    schedule function islam:prayer/adhan3 10t
""")
F("prayer/adhan3", """
    execute as @a at @s run playsound minecraft:block.note_block.flute master @s ~ ~ ~ 0.7 0.9
""")

F("prayer/sujood", f"""
    # stand still: compare position with last tick
    execute if score @s isl.wuduT matches 1.. run return 0
    execute store result score #x isl.math run data get entity @s Pos[0] 100
    execute store result score #z isl.math run data get entity @s Pos[2] 100
    scoreboard players operation #dx isl.math = #x isl.math
    scoreboard players operation #dx isl.math -= @s isl.px
    scoreboard players operation #dz isl.math = #z isl.math
    scoreboard players operation #dz isl.math -= @s isl.pz
    scoreboard players operation @s isl.px = #x isl.math
    scoreboard players operation @s isl.pz = #z isl.math
    execute unless score #dx isl.math matches -3..3 run return run scoreboard players set @s isl.prayT 0
    execute unless score #dz isl.math matches -3..3 run return run scoreboard players set @s isl.prayT 0
    scoreboard players add @s isl.prayT 1
    execute if score @s isl.prayT matches ..9 run return 0
    execute if score @s isl.prayT matches 71.. run return 0
    execute unless score @s isl.pDate = #date isl.math run function {NS}:prayer/new_day
    function {NS}:prayer/which
    execute if score #pid isl.math matches 0 run return run function {NS}:prayer/none
    execute if score #pid isl.math matches -1 run return run function {NS}:prayer/already
    function {NS}:prayer/qibla with storage {NS}:data qibla
    execute if score #facing isl.math matches 0 run scoreboard players set @s isl.prayT 10
    execute if score #facing isl.math matches 0 run return run title @s actionbar {S([{"text":"Turn toward the Qibla to pray ","color":"yellow"},{"text":"(a Qibla Compass points to it)","color":"gray"}])}
    execute unless entity @s[tag=islam.wudu] run scoreboard players set @s isl.prayT 10
    execute unless entity @s[tag=islam.wudu] run return run title @s actionbar {S([{"text":"You need wudu first: ","color":"yellow"},{"text":"crouch in water for 2 seconds","color":"gray"}])}
    function {NS}:prayer/progress
    execute if score @s isl.prayT matches 70 run function {NS}:prayer/complete
""")

F("prayer/new_day", """
    scoreboard players operation @s isl.pDate = #date isl.math
    scoreboard players set @s isl.p1 0
    scoreboard players set @s isl.p2 0
    scoreboard players set @s isl.p3 0
    scoreboard players set @s isl.p4 0
    scoreboard players set @s isl.p5 0
    scoreboard players set @s isl.pTar 0
    scoreboard players set @s isl.pToday 0
""")

which = ["scoreboard players operation #pid isl.math = #prayer isl.math",
         "execute if score #pid isl.math matches 0 if score #eidNow isl.math matches 1 run scoreboard players set #pid isl.math 6"]
for i in range(1, 6):
    which.append(f"execute if score #pid isl.math matches {i} if score @s isl.p{i} matches 1 run scoreboard players set #pid isl.math -1")
which += [
    "execute if score #pid isl.math matches -1 if score #prayer isl.math matches 5 if score #ramNight isl.math matches 1 unless score @s isl.pTar matches 1 run scoreboard players set #pid isl.math 7",
    "execute if score #pid isl.math matches 6 if score #eidDay isl.math matches 1 if score @s isl.cEidF = #year isl.math run scoreboard players set #pid isl.math -1",
    "execute if score #pid isl.math matches 6 if score #eidDay isl.math matches 2 if score @s isl.cEidA = #year isl.math run scoreboard players set #pid isl.math -1",
]
F("prayer/which", "\n".join(which))

F("prayer/none", f"""
    scoreboard players set @s isl.prayT 71
    function {NS}:prayer/none_msg with storage {NS}:data now
""")
F("prayer/none_msg", """
    $title @s actionbar [{"text":"No prayer is due right now. ","color":"gray"},{"text":"Next: $(next)","color":"white"}]
""")
F("prayer/already", f"""
    scoreboard players set @s isl.prayT 71
    function {NS}:prayer/none_msg_done with storage {NS}:data now
""")
F("prayer/none_msg_done", """
    $title @s actionbar [{"text":"You already prayed this one. ","color":"green"},{"text":"Next: $(next)","color":"white"}]
""")

F("prayer/qibla", f"""
    scoreboard players set #facing isl.math 0
    $execute positioned $(x) ~ $(z) if entity @s[distance=..8] run return run scoreboard players set #facing isl.math 1
    execute rotated ~ 0 positioned ^ ^ ^4 summon minecraft:marker run tag @s add islam.aim
    $execute facing $(x) ~ $(z) rotated ~ 0 positioned ^ ^ ^4 if entity @e[type=minecraft:marker,tag=islam.aim,distance=..3.1] run scoreboard players set #facing isl.math 1
    kill @e[type=minecraft:marker,tag=islam.aim]
""")

STAGES = [(10, 24, "Qiyam: standing, reciting al-Fatiha"), (25, 39, "Ruku': bowing, SubhanAllah"),
          (40, 54, "Sujood: prostrating, Subhana Rabbiyal-A'la"), (55, 69, "Tashahhud: sitting, salam")]
prog = []
for lo, hi, label in STAGES:
    for t in range(lo, hi + 1, 1):
        pass
    prog.append(f"execute if score @s isl.prayT matches {lo}..{hi} run function {NS}:prayer/bar {{label:\"{label}\"}}")
F("prayer/progress", "\n".join(prog) + """
execute if score @s isl.prayT matches 10 run playsound minecraft:block.amethyst_block.chime player @s ~ ~ ~ 0.5 0.8
execute if score @s isl.prayT matches 40 run playsound minecraft:block.amethyst_block.chime player @s ~ ~ ~ 0.5 1.0
""")
# progress bar: filled squares = (prayT-10)/6
bar_lines = ["scoreboard players operation #b isl.math = @s isl.prayT",
             "scoreboard players remove #b isl.math 10",
             "scoreboard players operation #b isl.math /= #6 isl.math"]
consts.append(6)
files_lines_bar = []
for n in range(0, 11):
    filled = "■" * n
    empty = "□" * (10 - n)
    bar_lines.append(
        f'$execute if score #b isl.math matches {n} run title @s actionbar [{{"text":"$(label)  ","color":"white"}},{{"text":"{filled}","color":"green"}},{{"text":"{empty}","color":"dark_gray"}}]')
F("prayer/bar", "\n".join(bar_lines))

PNAMES = {1: "Fajr", 2: "Dhuhr", 3: "Asr", 4: "Maghrib", 5: "Isha", 6: "the Eid prayer", 7: "Taraweeh"}
done_msgs = []
for pid, name in PNAMES.items():
    done_msgs.append(f'execute if score #pid isl.math matches {pid} run data modify storage {NS}:tmp p.name set value "{name}"')
F("prayer/complete", f"""
    scoreboard players set @s isl.prayT 71
""" + "\n".join(f"execute if score #pid isl.math matches {i} run scoreboard players set @s isl.p{i} 1" for i in range(1, 6)) + f"""
    execute if score #pid isl.math matches 1..5 run scoreboard players add @s isl.pToday 1
    execute if score #pid isl.math matches 7 run scoreboard players set @s isl.pTar 1
    execute if score #pid isl.math matches 7 run scoreboard players operation @s isl.cTaraweeh = #year isl.math
    execute if score #pid isl.math matches 7 run advancement grant @s only {NS}:taraweeh
    execute if score #pid isl.math matches 6 if score #eidDay isl.math matches 1 run scoreboard players operation @s isl.cEidF = #year isl.math
    execute if score #pid isl.math matches 6 if score #eidDay isl.math matches 1 run advancement grant @s only {NS}:eid_fitr
    execute if score #pid isl.math matches 6 if score #eidDay isl.math matches 2 run scoreboard players operation @s isl.cEidA = #year isl.math
    execute if score #pid isl.math matches 6 if score #eidDay isl.math matches 2 run advancement grant @s only {NS}:eid_adha
    advancement grant @s only {NS}:salah
    # congregation: another player praying nearby, or an Imam
    scoreboard players set #jamaah isl.math 0
    execute if entity @a[distance=0.01..7,scores={{isl.prayT=10..}}] run scoreboard players set #jamaah isl.math 1
    execute if entity @e[type=minecraft:villager,tag=islam.imam,distance=..12] run scoreboard players set #jamaah isl.math 1
    execute if score #jamaah isl.math matches 1 run advancement grant @s only {NS}:jamaah
    execute if score #jamaah isl.math matches 1 if score #pid isl.math matches 2 if score #wk isl.math matches 5 run function {NS}:prayer/jumuah
    # rewards
    xp add @s 3 points
    execute if score #jamaah isl.math matches 1 run xp add @s 6 points
    effect give @s minecraft:regeneration 15 0 true
    execute if block ~ ~ ~ #minecraft:wool_carpets run advancement grant @s only {NS}:mat
    execute if score @s isl.miswak matches 1 run function {NS}:prayer/miswak_bonus
    particle minecraft:end_rod ~ ~1 ~ 0.4 0.6 0.4 0.02 12
    playsound minecraft:block.amethyst_block.resonate player @a[distance=..10] ~ ~ ~ 0.6 1.2
""" + "\n".join(done_msgs) + f"""
    execute store result storage {NS}:tmp p.n int 1 run scoreboard players get @s isl.pToday
    data modify storage {NS}:tmp p.j set value ""
    execute if score #jamaah isl.math matches 1 run data modify storage {NS}:tmp p.j set value " in congregation"
    function {NS}:prayer/complete_msg with storage {NS}:tmp p
    execute if score #pid isl.math matches 1..5 if score @s isl.pToday matches 5 run function {NS}:prayer/all_five
    execute if score #qadrNow isl.math matches 1 unless score @s isl.cQadr = #year isl.math run function {NS}:ramadan/qadr_found
""")
F("prayer/complete_msg", """
    $execute if score #pid isl.math matches 1..5 run title @s actionbar [{"text":"✔ You prayed $(name)$(j)","color":"green"},{"text":"  ($(n)/5 today)","color":"gray"}]
    $execute if score #pid isl.math matches 6..7 run title @s actionbar [{"text":"✔ You prayed $(name)$(j)","color":"green"}]
""")
F("prayer/miswak_bonus", f"""
    scoreboard players set @s isl.miswak 0
    xp add @s 2 points
    advancement grant @s only {NS}:miswak
""")
F("prayer/jumuah", f"""
    advancement grant @s only {NS}:jumuah
    effect give @s minecraft:luck 600 0 true
    tellraw @s {msg("Jumu'ah Mubarak! You prayed the Friday prayer in congregation.")}
""")
F("prayer/all_five", f"""
    advancement grant @s only {NS}:five
    effect give @s minecraft:luck 300 0 true
    tellraw @s {msg({"text":"MashaAllah! ","color":"gold"}, "You prayed all five prayers today.")}
    execute unless score @s isl.lastFull = #date isl.math run scoreboard players add @s isl.fullDays 1
    scoreboard players operation @s isl.lastFull = #date isl.math
    execute if score @s isl.fullDays matches 7.. run advancement grant @s only {NS}:streak
""")

F("ramadan/qadr_found", f"""
    scoreboard players operation @s isl.cQadr = #year isl.math
    advancement grant @s only {NS}:qadr
    title @s title {S({"text":"Laylat al-Qadr","color":"gold"})}
    title @s subtitle {S({"text":"Better than a thousand months (97:3)","color":"white"})}
    xp add @s 10 levels
    effect give @s minecraft:regeneration 120 1 true
    effect give @s minecraft:luck 1200 1 true
    particle minecraft:end_rod ~ ~1 ~ 1 1.5 1 0.05 80
    playsound minecraft:ui.toast.challenge_complete player @s ~ ~ ~ 1 1
""")

# ----------------------------------------------------------------------------
# Wudu
# ----------------------------------------------------------------------------
F("wudu/check", f"""
    execute if entity @s[tag=islam.wudu] run return run scoreboard players set @s isl.wuduT 0
    execute if block ~ ~ ~ minecraft:water run return run function {NS}:wudu/progress
    execute if block ^ ^ ^1 minecraft:water_cauldron run return run function {NS}:wudu/progress
    execute if block ~ ~ ~ minecraft:water_cauldron run return run function {NS}:wudu/progress
    execute if biome ~ ~ ~ #{NS}:dry if block ~ ~-0.2 ~ #minecraft:sand run return run function {NS}:wudu/tayammum
    scoreboard players set @s isl.wuduT 0
""")
WUDU_STEPS = [(1, 10, "Bismillah… washing the hands"), (11, 20, "Rinsing the mouth and nose"),
              (21, 30, "Washing the face and arms"), (31, 39, "Wiping the head, washing the feet")]
F("wudu/progress", f"""
    scoreboard players add @s isl.wuduT 1
""" + "\n".join(f'execute if score @s isl.wuduT matches {lo}..{hi} run title @s actionbar {S([{"text":"Wudu: ","color":"aqua"},{"text":label,"color":"white"}])}'
                for lo, hi, label in WUDU_STEPS) + f"""
    execute if score @s isl.wuduT matches 1 run playsound minecraft:entity.player.splash player @s ~ ~ ~ 0.3 1.4
    execute if score @s isl.wuduT matches 40.. run function {NS}:wudu/done
""")
F("wudu/tayammum", f"""
    scoreboard players add @s isl.wuduT 1
    execute if score @s isl.wuduT matches 1..39 run title @s actionbar {S([{"text":"Tayammum ","color":"gold"},{"text":"(dry ablution, no water nearby): wiping the face and hands","color":"white"}])}
    execute if score @s isl.wuduT matches 40.. run function {NS}:wudu/done
""")
F("wudu/done", f"""
    tag @s add islam.wudu
    scoreboard players set @s isl.wuduT 0
    title @s actionbar {S([{"text":"✔ Wudu complete. ","color":"aqua"},{"text":"You are ready to pray.","color":"white"}])}
    particle minecraft:splash ~ ~1 ~ 0.3 0.5 0.3 0.1 20
    playsound minecraft:block.bubble_column.upwards_inside player @s ~ ~ ~ 0.4 1.3
    advancement grant @s only {NS}:wudu
""")
F("wudu/slept", f"""
    scoreboard players set @s isl.sleep 0
    tag @s remove islam.wudu
    execute if score #blessings isl.math matches 1 run tellraw @s {msg({"text":"Bismika Allahumma amutu wa ahya","color":"aqua","italic":True}, {"text":" (In Your name, O Allah, I die and I live). Sleeping breaks wudu.","color":"gray"})}
""")

# ----------------------------------------------------------------------------
# Food, halal & fasting
# ----------------------------------------------------------------------------
F("food/process", f"""
    execute if score #bismOn isl.math matches 1 if entity @s[gamemode=!creative,gamemode=!spectator] run function {NS}:food/strict
    scoreboard players set #need isl.math 0
    execute if score @s isl.foodPrev matches ..6 run scoreboard players set #need isl.math 1
    scoreboard players set #haram isl.math 0
    execute if score @s isl.ate_pork matches 1.. run scoreboard players set #haram isl.math 1
    execute if score @s isl.ate_carrion matches 1.. run scoreboard players set #haram isl.math 2
    execute if score #halal isl.math matches 1 if score #haram isl.math matches 1.. run function {NS}:food/haram
    execute if score #fastNow isl.math matches 1 if score @s isl.fast matches 1 if score @s isl.fDate = #date isl.math run function {NS}:fast/ate
    execute if score #suhoor isl.math matches 1 unless score @s isl.cSuhoor = #year isl.math run function {NS}:fast/suhoor
    execute if score @s isl.iftar matches 1 run function {NS}:fast/iftar
    execute if score @s isl.ate_sweet matches 1.. if score #eidDay isl.math matches 1 unless score @s isl.cSweet = #year isl.math run function {NS}:eid/sweet
    execute if score #bismOn isl.math matches 0 if score #blessings isl.math matches 1 if score #haram isl.math matches 0 unless score @s isl.eatCd matches 1.. run function {NS}:food/bless
    scoreboard players set @s isl.ate_any 0
    scoreboard players set @s isl.ate_pork 0
    scoreboard players set @s isl.ate_carrion 0
    scoreboard players set @s isl.ate_dates 0
    scoreboard players set @s isl.ate_water 0
    scoreboard players set @s isl.ate_sweet 0
""")
F("food/bless", f"""
    scoreboard players set @s isl.eatCd 1200
    tellraw @a[distance=..16] [{{"text":"<","color":"gray"}},{{"selector":"@s","color":"gray"}},{{"text":"> ","color":"gray"}},{{"text":"Bismillah… Alhamdulillah","color":"gray","italic":true}}]
""")
# Strict Bismillah (needs plugin/IslamDatapackChat on Paper, which sets isl.bism when you say it in chat)
F("food/strict", f"""
    function {NS}:food/check_bism
    # Alhamdulillah: due 20 s after the last bite
    scoreboard players set @s isl.hamdT 400
""")
F("food/hamd_tick", f"""
    execute if score @s isl.hamd matches 1.. run return run function {NS}:food/thanked
    scoreboard players remove @s isl.hamdT 1
    execute if score @s isl.hamdT matches 100 run tellraw @s {msg({"text":"You finished eating without saying Alhamdulillah! ","color":"red","bold":True}, {"text":"Type ","color":"white"}, {"text":"Alhamdulillah","color":"aqua","bold":True}, {"text":" in chat within 5 seconds.","color":"white"})}
    execute if score @s isl.hamdT matches 100 run playsound minecraft:block.note_block.bell master @s ~ ~ ~ 1 0.5
    execute if score @s isl.hamdT matches ..100 run scoreboard players operation #s isl.math = @s isl.hamdT
    execute if score @s isl.hamdT matches ..100 run scoreboard players add #s isl.math 19
    execute if score @s isl.hamdT matches ..100 run scoreboard players operation #s isl.math /= #20 isl.math
    execute if score @s isl.hamdT matches 1..100 run title @s actionbar [{{"text":"Say Alhamdulillah in chat! ","color":"red","bold":true}},{{"score":{{"name":"#s","objective":"isl.math"}},"color":"white"}}]
    execute if score @s isl.hamdT matches 0 run function {NS}:food/punish_hamd
""")
F("food/thanked", f"""
    scoreboard players set @s isl.hamdT 0
    title @s actionbar {{"text":"Alhamdulillah","color":"aqua"}}
    tellraw @s {msg({"text":"Alhamdulillah","color":"aqua","italic":True}, {"text":" (All praise is due to Allah) for the meal.","color":"gray"})}
""")
F("food/punish_hamd", f"""
    tellraw @a {msg({"selector":"@s"}, {"text":" ate without saying Alhamdulillah.","color":"red"})}
    damage @s 100000 {NS}:forgot_alhamdulillah
""")
F("food/check_bism", f"""
    # said it in the last 30 s: the meal continues, keep the window open
    execute if score @s isl.bism matches 1.. run return run scoreboard players set @s isl.bism 600
    execute if score @s isl.forgot matches 1.. run return 0
    scoreboard players set @s isl.forgot 100
    playsound minecraft:block.note_block.bell master @s ~ ~ ~ 1 0.5
    tellraw @s {msg({"text":"You ate without saying Bismillah! ","color":"red","bold":True}, {"text":"Type ","color":"white"}, {"text":"Bismillah","color":"aqua","bold":True}, {"text":" in chat within 5 seconds. ","color":"white"}, {"text":"(If you forget at the start of a meal, the Sunnah is to say: Bismillahi awwalahu wa akhirahu)","color":"gray","italic":True})}
""")
F("food/forgot_tick", f"""
    execute if score @s isl.bism matches 1.. run return run function {NS}:food/saved
    scoreboard players remove @s isl.forgot 1
    scoreboard players operation #s isl.math = @s isl.forgot
    scoreboard players add #s isl.math 19
    scoreboard players operation #s isl.math /= #20 isl.math
    title @s actionbar [{{"text":"Say Bismillah in chat! ","color":"red","bold":true}},{{"score":{{"name":"#s","objective":"isl.math"}},"color":"white"}}]
    execute if score @s isl.forgot matches 0 run function {NS}:food/punish
""")
F("food/saved", f"""
    scoreboard players set @s isl.forgot 0
    title @s actionbar {{"text":"Bismillahi awwalahu wa akhirahu","color":"aqua"}}
    tellraw @s {msg({"text":"Bismillahi awwalahu wa akhirahu","color":"aqua","italic":True}, {"text":" (In the name of Allah, at its beginning and at its end). You're safe. Enjoy your meal!","color":"gray"})}
""")
F("food/punish", f"""
    tellraw @a {msg({"selector":"@s"}, {"text":" ate without saying Bismillah.","color":"red"})}
    damage @s 100000 {NS}:forgot_bismillah
""")
DEATHS = {"forgot_bismillah": "%1$s forgot to say Bismillah", "forgot_alhamdulillah": "%1$s forgot to say Alhamdulillah"}
J(f"assets/{NS}/lang/en_us.json", {f"death.attack.{NS}.{k}{suffix}": v for k, v in DEATHS.items() for suffix in ("", ".player")})
for k in DEATHS:
    J(f"data/{NS}/damage_type/{k}.json", {"message_id": f"{NS}.{k}", "scaling": "never", "exhaustion": 0.0})
for tag in ["bypasses_armor", "bypasses_effects", "bypasses_resistance", "bypasses_enchantments",
            "bypasses_invulnerability", "bypasses_shield", "no_knockback"]:
    J(f"data/minecraft/tags/damage_type/{tag}.json", {"replace": False, "values": [f"{NS}:{k}" for k in DEATHS]})

F("food/haram", f"""
    execute if score #need isl.math matches 1 run return run tellraw @s {msg({"text":"You were starving, so eating this was allowed out of necessity (darura). ","color":"white"}, {"text":"\"But whoever is forced by necessity, neither desiring it nor transgressing, there is no sin upon him.\" (2:173)","color":"gray","italic":True})}
    execute if score #haram isl.math matches 1 run tellraw @s {msg({"text":"Pork is haram (forbidden) in Islam (2:173). ","color":"red"}, {"text":"You feel unwell. (It's allowed if you're starving: 3 drumsticks or less.)","color":"gray"})}
    execute if score #haram isl.math matches 2 run tellraw @s {msg({"text":"Carrion (dead meat) is haram in Islam (5:3). ","color":"red"}, {"text":"You feel unwell. (It's allowed if you're starving: 3 drumsticks or less.)","color":"gray"})}
    effect give @s minecraft:nausea 8 0
    effect give @s minecraft:weakness 30 0
    effect give @s minecraft:unluck 60 0
""")

F("fast/changed", f"""
    scoreboard players operation #lastFast isl.math = #fastNow isl.math
    execute if score #quiet isl.math matches 1 run return 0
    execute if score #fastNow isl.math matches 1 run function {NS}:fast/begin
    execute if score #fastNow isl.math matches 0 run function {NS}:fast/end
""")
F("fast/begin", f"""
    execute as @a run function {NS}:fast/start_player
    execute if score #fastDay isl.math matches 1 run title @a actionbar {S([{"text":"Fajr: the fast has begun. ","color":"gold"},{"text":"No food or drink until Maghrib (18:00).","color":"white"}])}
    execute if score #fastDay isl.math matches 2 run tellraw @a {msg("A recommended fast has begun (until Maghrib, 18:00). If you don't eat, you complete it.")}
""")
F("fast/start_player", """
    scoreboard players operation @s isl.fDate = #date isl.math
    scoreboard players set @s isl.fast 1
""")
F("fast/end", f"""
    scoreboard players operation #prevDate isl.math = #date isl.math
    scoreboard players remove #prevDate isl.math 1
    execute as @a if score @s isl.fDate = #prevDate isl.math if score @s isl.fast matches 1 run function {NS}:fast/complete
""")
F("fast/complete", f"""
    scoreboard players set @s isl.fast 5
    scoreboard players set @s isl.iftar 1
    execute if score #lastFastDay isl.math matches 1 unless score @s isl.ramYear = #year isl.math run scoreboard players set @s isl.ramDays 0
    execute if score #lastFastDay isl.math matches 1 run scoreboard players operation @s isl.ramYear = #year isl.math
    execute if score #lastFastDay isl.math matches 1 run scoreboard players add @s isl.ramDays 1
    execute if score #lastFastDay isl.math matches 1 run scoreboard players operation @s isl.cFast = #year isl.math
    execute if score #lastFastDay isl.math matches 1 run advancement grant @s only {NS}:fast
    execute if score #lastFastDay isl.math matches 1 if score @s isl.ramDays matches 30.. run function {NS}:ramadan/complete
    execute if score #lastFastDoy isl.math matches {ARAFAH} run scoreboard players operation @s isl.cArafah = #year isl.math
    execute if score #lastFastDoy isl.math matches {ARAFAH} run advancement grant @s only {NS}:arafah
    execute if score #lastFastDoy isl.math matches {ASHURA} run scoreboard players operation @s isl.cAshura = #year isl.math
    execute if score #lastFastDoy isl.math matches {ASHURA} run advancement grant @s only {NS}:ashura
    xp add @s 10 points
    title @s title {S({"text":"Iftar time!","color":"gold"})}
    title @s subtitle {S({"text":"Your fast is complete. Break it with dates or water.","color":"white"})}
    playsound minecraft:block.note_block.chime master @s ~ ~ ~ 0.8 1.2
""")
F("fast/ate", f"""
    execute if score #fastrules isl.math matches 0 run return 0
    execute if score #fastDay isl.math matches 2 run scoreboard players set @s isl.fast 2
    execute if score #fastDay isl.math matches 2 run return run tellraw @s {msg({"text":"You ate, so today's recommended fast is over. There's no sin in that.","color":"gray"})}
    execute if score #need isl.math matches 1 run scoreboard players set @s isl.fast 3
    execute if score #need isl.math matches 1 run return run tellraw @s {msg("You were starving, so you're excused from today's fast. Make it up after Ramadan. ", {"text":"\"Allah intends for you ease and does not intend for you hardship.\" (2:185)","color":"gray","italic":True})}
    scoreboard players set @s isl.fast 2
    tellraw @s {msg({"text":"You broke your fast! ","color":"red"}, {"text":"In Ramadan, don't eat or drink from Fajr (04:00) until Maghrib (18:00).","color":"gray"})}
    effect give @s minecraft:unluck 120 0
    playsound minecraft:entity.villager.no player @s ~ ~ ~ 0.6 1
""")
F("fast/suhoor", f"""
    scoreboard players operation @s isl.cSuhoor = #year isl.math
    advancement grant @s only {NS}:suhoor
    effect give @s minecraft:saturation 1 0 true
    tellraw @s {msg("Suhoor! ", {"text":"\"Eat suhoor, for in suhoor there is blessing.\" (Bukhari & Muslim)","color":"gray","italic":True})}
""")
F("fast/iftar", f"""
    scoreboard players set @s isl.iftar 0
    scoreboard players set #sunnah isl.math 0
    execute if score @s isl.ate_dates matches 1.. run scoreboard players set #sunnah isl.math 1
    execute if score @s isl.ate_water matches 1.. run scoreboard players set #sunnah isl.math 1
    execute if score #sunnah isl.math matches 1 run scoreboard players operation @s isl.cIftar = #year isl.math
    execute if score #sunnah isl.math matches 1 run advancement grant @s only {NS}:iftar
    execute if score #sunnah isl.math matches 1 run effect give @s minecraft:regeneration 10 1 true
    effect give @s minecraft:saturation 1 0 true
    tellraw @s {msg({"text":"Dhahaba al-zama'u, wabtallatil-'uruqu, wa thabatal-ajru in sha Allah","color":"aqua","italic":True}, {"text":" (The thirst is gone, the veins are moist, and the reward is certain, if Allah wills.)","color":"gray"})}
    execute if score #sunnah isl.math matches 0 run tellraw @s {msg({"text":"Tip: the Sunnah is to break the fast with dates or water.","color":"gray"})}
""")
F("ramadan/complete", f"""
    scoreboard players operation @s isl.cRamadan = #year isl.math
    advancement grant @s only {NS}:ramadan
    tellraw @a {msg({"selector":"@s","color":"gold"}, " fasted all 30 days of Ramadan. MashaAllah!")}
""")

# ----------------------------------------------------------------------------
# Eid
# ----------------------------------------------------------------------------
F("eid/gift", f"""
    scoreboard players operation @s isl.gift = #giftKey isl.math
    loot give @s loot {NS}:items/maamoul
    loot give @s loot {NS}:items/maamoul
    loot give @s loot {NS}:items/maamoul
    execute if score #eidDay isl.math matches 1 run give @s minecraft:emerald 2
    tellraw @s {msg({"text":"Eid Mubarak! ","color":"gold"}, "You received Eid gifts: ma'amoul cookies", {"text":" and Eidi (emeralds). Pass the Eidi on to a child by dropping an emerald next to a baby villager!","color":"white"})}
""")
F("eid/clothes", f"""
    execute if score @s isl.cClothes = #year isl.math run return 0
    scoreboard players operation @s isl.cClothes = #year isl.math
    advancement grant @s only {NS}:clothes
""")
F("eid/sweet", f"""
    scoreboard players operation @s isl.cSweet = #year isl.math
    tellraw @s {msg("Eid sweets! Eid challenge done.")}
""")
F("eid/qurbani", f"""
    advancement revoke @s only {NS}:detect/qurbani
    execute unless score #holidays isl.math matches 1 run return 0
    execute unless score #doy isl.math matches {ADHA}..{ADHA + 3} run return 0
    execute unless items entity @s weapon.mainhand #minecraft:swords run return run tellraw @s {msg({"text":"For Qurbani, use a sharp blade (a sword) for a quick, kind sacrifice.","color":"gray"})}
    scoreboard players operation @s isl.cQurbani = #year isl.math
    advancement grant @s only {NS}:qurbani
    tellraw @s {msg("Bismillah, Allahu Akbar. Your Qurbani is done. ", {"text":"Share the meat: keep a third, give a third to friends, and a third to people in need. Drop meat next to a villager to share it.","color":"gray"})}
    give @s minecraft:mutton 4
""")

# ----------------------------------------------------------------------------
# Charity: items dropped by players next to villagers
# ----------------------------------------------------------------------------
F("charity/tag_drops", f"""
    scoreboard players set @s isl.drop 0
    scoreboard players set @s isl.dropT 200
    tag @e[type=minecraft:item,distance=..3,tag=!islam.seen] add islam.byplayer
    tag @e[type=minecraft:item,distance=..3] add islam.seen
""")
F("charity/check", f"""
    execute as @e[type=minecraft:item,tag=islam.byplayer,distance=..2.5] run function {NS}:charity/item
""")
F("charity/item", f"""
    scoreboard players set #kind isl.math 0
    execute if items entity @s contents minecraft:emerald run scoreboard players set #kind isl.math 1
    execute if items entity @s contents #{NS}:charity_food run scoreboard players set #kind isl.math 2
    execute if score #doy isl.math matches {ADHA}..{ADHA + 3} if items entity @s contents #{NS}:qurbani_meat run scoreboard players set #kind isl.math 3
    execute if score #kind isl.math matches 0 run return 0
    scoreboard players set #baby isl.math 0
    execute if entity @e[type=minecraft:villager,distance=..2.6,predicate={NS}:baby] run scoreboard players set #baby isl.math 1
    execute store result score #n isl.math run data get entity @s Item.count
    execute as @p[distance=..10,scores={{isl.dropT=1..}}] run function {NS}:charity/credit
    particle minecraft:happy_villager ~ ~0.5 ~ 0.4 0.4 0.4 0 10
    playsound minecraft:entity.villager.yes neutral @a[distance=..10] ~ ~ ~ 0.8 1
    kill @s
""")
F("charity/credit", f"""
    scoreboard players operation @s isl.sadaqah += #n isl.math
    advancement grant @s only {NS}:sadaqah
    execute if score #kind isl.math matches 1 if score #baby isl.math matches 1 if score #eidDay isl.math matches 1 run function {NS}:charity/eidi
    execute if score #kind isl.math matches 1 unless score #baby isl.math matches 1 run tellraw @s {msg("Sadaqah given. ", {"text":"\"Charity does not decrease wealth.\" (Muslim)","color":"gray","italic":True})}
    execute if score #kind isl.math matches 1 run effect give @s minecraft:hero_of_the_village 120 0 true
    execute if score #kind isl.math matches 2 run tellraw @s {msg("You fed someone in need. JazakAllahu khayran!")}
    execute if score #kind isl.math matches 2 if score #iftarTime isl.math matches 1 run function {NS}:charity/feed_fasting
    execute if score #kind isl.math matches 2..3 if score #doy isl.math matches {SHAWWAL - 1}..{SHAWWAL} unless score @s isl.cEidF = #year isl.math run function {NS}:charity/fitr_zakat
    execute if score #kind isl.math matches 3 run function {NS}:charity/share
    effect give @s minecraft:luck 120 0 true
""")
F("charity/eidi", f"""
    scoreboard players operation @s isl.cEidi = #year isl.math
    advancement grant @s only {NS}:eidi
    tellraw @s {msg("You gave Eidi to a child. Eid Mubarak!")}
""")
F("charity/feed_fasting", f"""
    scoreboard players operation @s isl.cFeed = #year isl.math
    advancement grant @s only {NS}:feed
    tellraw @s {msg({"text":"\"Whoever gives food for a fasting person to break his fast will have a reward like his.\" (Tirmidhi)","color":"gray","italic":True})}
""")
F("charity/fitr_zakat", f"""
    scoreboard players operation @s isl.cFitrZ = #year isl.math
    advancement grant @s only {NS}:fitr_zakat
    tellraw @s {msg("Zakat al-Fitr given before the Eid prayer.")}
""")
F("charity/share", f"""
    scoreboard players operation @s isl.cShare = #year isl.math
    advancement grant @s only {NS}:share
    tellraw @s {msg("You shared your Qurbani meat. Eid Mubarak!")}
""")

# ----------------------------------------------------------------------------
# Items: tasbih, miswak, guide, qibla compass, dates from leaves
# ----------------------------------------------------------------------------
F("items/use", f"""
    scoreboard players set @s isl.coas 0
    execute if items entity @s weapon.mainhand {match_item("tasbih")} run return run function {NS}:items/tasbih
    execute if items entity @s weapon.mainhand {match_item("guide")} run return run function {NS}:menu/main
    execute if items entity @s weapon.mainhand {match_item("miswak")} run return run function {NS}:items/miswak
    execute if items entity @s weapon.offhand {match_item("tasbih")} run return run function {NS}:items/tasbih
    execute if items entity @s weapon.offhand {match_item("guide")} run return run function {NS}:menu/main
    execute if items entity @s weapon.offhand {match_item("miswak")} run return run function {NS}:items/miswak
""")
F("items/tasbih", f"""
    scoreboard players add @s isl.tasbih 1
    scoreboard players add @s isl.tasbihT 1
    scoreboard players operation @s isl.tasbihD = @s isl.tasbih
    execute if score @s isl.tasbih matches 34..66 run scoreboard players remove @s isl.tasbihD 33
    execute if score @s isl.tasbih matches 67.. run scoreboard players remove @s isl.tasbihD 66
    execute if score @s isl.tasbih matches 1..33 run title @s actionbar [{{"text":"SubhanAllah ","color":"aqua"}},{{"text":"(Glory be to Allah) ","color":"gray"}},{{"score":{{"name":"@s","objective":"isl.tasbihD"}},"color":"white"}},{{"text":"/33","color":"white"}}]
    execute if score @s isl.tasbih matches 34..66 run title @s actionbar [{{"text":"Alhamdulillah ","color":"aqua"}},{{"text":"(All praise is for Allah) ","color":"gray"}},{{"score":{{"name":"@s","objective":"isl.tasbihD"}},"color":"white"}},{{"text":"/33","color":"white"}}]
    execute if score @s isl.tasbih matches 67.. run title @s actionbar [{{"text":"Allahu Akbar ","color":"aqua"}},{{"text":"(Allah is the Greatest) ","color":"gray"}},{{"score":{{"name":"@s","objective":"isl.tasbihD"}},"color":"white"}},{{"text":"/34","color":"white"}}]
    playsound minecraft:block.bamboo_wood_button.click_on player @s ~ ~ ~ 0.4 1.6
    execute if score @s isl.tasbih matches 33 run playsound minecraft:block.amethyst_block.chime player @s ~ ~ ~ 0.6 1
    execute if score @s isl.tasbih matches 66 run playsound minecraft:block.amethyst_block.chime player @s ~ ~ ~ 0.6 1.1
    execute if score @s isl.tasbih matches 100.. run function {NS}:items/tasbih_done
    execute if score @s isl.tasbihT matches 1000.. run advancement grant @s only {NS}:dhikr1000
""")
F("items/tasbih_done", f"""
    scoreboard players set @s isl.tasbih 0
    advancement grant @s only {NS}:dhikr
    effect give @s minecraft:regeneration 10 0 true
    effect give @s minecraft:absorption 60 0 true
    particle minecraft:end_rod ~ ~1.2 ~ 0.3 0.3 0.3 0.02 8
    title @s actionbar {S([{"text":"✔ Tasbih complete (100). ","color":"green"},{"text":"SubhanAllah wa bihamdihi.","color":"aqua","italic":True}])}
""")
F("items/miswak", f"""
    scoreboard players set @s isl.miswak 1
    title @s actionbar {S([{"text":"Miswak used. ","color":"aqua"},{"text":"A Sunnah before prayer: your next prayer gets a bonus.","color":"white"}])}
    playsound minecraft:item.brush.brushing.generic player @s ~ ~ ~ 0.6 1.4
""")
for hand, slot in (("main", "weapon.mainhand"), ("off", "weapon.offhand")):
    F(f"items/calibrate_{hand}", f"""
        $item modify entity @s {slot} {{"type":"minecraft:set_components","components":{{"minecraft:lodestone_tracker":{{"target":{{"pos":[$(x),64,$(z)],"dimension":"minecraft:overworld"}},"tracked":false}}}}}}
    """)
F("items/found_mosque", f"""
    advancement grant @s only {NS}:mosque
""")

# ----------------------------------------------------------------------------
# Imam
# ----------------------------------------------------------------------------
IMAM_TRADES = {"Recipes": [
    {"buy": {"id": "minecraft:emerald", "count": 1}, "sell": item_stack("guide"), "maxUses": 9999, "rewardExp": False},
    {"buy": {"id": "minecraft:emerald", "count": 1}, "sell": item_stack("dates", 6), "maxUses": 9999, "rewardExp": False},
    {"buy": {"id": "minecraft:emerald", "count": 2}, "sell": item_stack("tasbih"), "maxUses": 9999, "rewardExp": False},
    {"buy": {"id": "minecraft:emerald", "count": 2}, "sell": item_stack("prayer_mat"), "maxUses": 9999, "rewardExp": False},
    {"buy": {"id": "minecraft:emerald", "count": 1}, "sell": item_stack("miswak"), "maxUses": 9999, "rewardExp": False},
    {"buy": {"id": "minecraft:emerald", "count": 4}, "sell": item_stack("qibla_compass"), "maxUses": 9999, "rewardExp": False},
    {"buy": {"id": "minecraft:emerald", "count": 3}, "sell": item_stack("kufi"), "maxUses": 9999, "rewardExp": False},
]}
IMAM_NBT = {"VillagerData": {"type": "minecraft:desert", "profession": "minecraft:librarian", "level": 5},
            "Xp": 250, "PersistenceRequired": True, "CustomName": {"text": "Imam", "color": "dark_green"},
            "Tags": ["islam.imam"], "Offers": IMAM_TRADES}
IMAM_SNBT = S(IMAM_NBT)
F("imam/summon", f"summon minecraft:villager ~ ~ ~ {IMAM_SNBT}")
F("imam/tick", f"""
    execute as @a[distance=..5,tag=!islam.greeted] run tellraw @s [{{"text":"<Imam> ","color":"dark_green"}},{{"text":"As-salamu alaykum! Peace be upon you. Come pray with me at prayer time, and praying together is 27 times better.","color":"white"}}]
    tag @a[distance=..5] add islam.greeted
""")

# ----------------------------------------------------------------------------
# Time skipping (forward only)
# ----------------------------------------------------------------------------
F("skip/go", f"""
    # args: doy (day of the Hijri year), off (ticks relative to the start of that world day)
    $scoreboard players set #tT isl.math $(doy)
    $scoreboard players set #tOff isl.math $(off)
    scoreboard players remove #tT isl.math {WORLD_DAY0_DOY}
    execute if score #tT isl.math matches ..-1 run scoreboard players add #tT isl.math {YEAR_LEN}
    # now in ticks
    scoreboard players operation #now isl.math = #wday isl.math
    scoreboard players operation #now isl.math *= #24000 isl.math
    scoreboard players operation #now isl.math += #dt isl.math
    function {NS}:skip/loop
    scoreboard players operation #add isl.math = #tgt isl.math
    scoreboard players operation #add isl.math -= #now isl.math
    execute store result storage {NS}:tmp skip.add int 1 run scoreboard players get #add isl.math
    function {NS}:skip/apply with storage {NS}:tmp skip
""")
F("skip/loop", f"""
    scoreboard players operation #tgt isl.math = #tT isl.math
    scoreboard players operation #tgt isl.math *= #24000 isl.math
    scoreboard players operation #tgt isl.math += #tOff isl.math
    execute if score #tgt isl.math <= #now isl.math run scoreboard players add #tT isl.math {YEAR_LEN}
    execute if score #tgt isl.math <= #now isl.math run function {NS}:skip/loop
""")
F("skip/apply", f"""
    $time add $(add)
    function {NS}:time/update
    function {NS}:skip/report with storage {NS}:data now
""")
F("skip/report", """
    $tellraw @a [{"text":"☪ ","color":"gold"},{"text":"Islam ","color":"dark_green","bold":true},{"text":"» ","color":"gray"},{"text":"Time skipped forward to $(date), $(weekday) $(time).","color":"white"}]
""")
F("skip/friday", f"""
    # next Friday Dhuhr (12:05)
    scoreboard players operation #now isl.math = #wday isl.math
    scoreboard players operation #now isl.math *= #24000 isl.math
    scoreboard players operation #now isl.math += #dt isl.math
    scoreboard players operation #tT isl.math = #wday isl.math
    function {NS}:skip/friday_loop
    scoreboard players operation #add isl.math = #tgt isl.math
    scoreboard players operation #add isl.math -= #now isl.math
    execute store result storage {NS}:tmp skip.add int 1 run scoreboard players get #add isl.math
    function {NS}:skip/apply with storage {NS}:tmp skip
""")
F("skip/friday_loop", f"""
    scoreboard players operation #w isl.math = #tT isl.math
    scoreboard players operation #w isl.math %= #7 isl.math
    scoreboard players operation #tgt isl.math = #tT isl.math
    scoreboard players operation #tgt isl.math *= #24000 isl.math
    scoreboard players add #tgt isl.math 6100
    scoreboard players set #ok isl.math 1
    execute unless score #w isl.math matches 5 run scoreboard players set #ok isl.math 0
    execute if score #tgt isl.math <= #now isl.math run scoreboard players set #ok isl.math 0
    execute if score #ok isl.math matches 0 run scoreboard players add #tT isl.math 1
    execute if score #ok isl.math matches 0 run function {NS}:skip/friday_loop
""")
F("skip/next_prayer", f"""
    scoreboard players set #add isl.math 0
    execute if score #dt isl.math matches 0..{DHUHR - 1} run scoreboard players set #add isl.math {DHUHR + 50}
    execute if score #dt isl.math matches {DHUHR}..{ASR - 1} run scoreboard players set #add isl.math {ASR + 50}
    execute if score #dt isl.math matches {ASR}..{MAGHRIB - 1} run scoreboard players set #add isl.math {MAGHRIB + 50}
    execute if score #dt isl.math matches {MAGHRIB}..{ISHA - 1} run scoreboard players set #add isl.math {ISHA + 50}
    execute if score #dt isl.math matches {ISHA}..{FAJR - 1} run scoreboard players set #add isl.math {FAJR + 50}
    execute if score #dt isl.math matches {FAJR}.. run scoreboard players set #add isl.math {24000 + DHUHR + 50}
    scoreboard players operation #add isl.math -= #dt isl.math
    execute store result storage {NS}:tmp skip.add int 1 run scoreboard players get #add isl.math
    function {NS}:skip/apply with storage {NS}:tmp skip
""")

SKIPS = [
    ("Next prayer time", "skip/next_prayer", None),
    ("Next Friday (Jumu'ah)", "skip/friday", None),
    ("First night of Ramadan", "skip/go", {"doy": RAMADAN, "off": -12000 + 100}),
    ("Suhoor before the first fast", "skip/go", {"doy": RAMADAN, "off": FAJR - 24000 - 900}),
    ("1 Ramadan, 17:00 (1 hour before iftar)", "skip/go", {"doy": RAMADAN, "off": 11000}),
    ("21st night (last ten nights)", "skip/go", {"doy": RAMADAN + 20, "off": -12000 + 100}),
    ("27th night of Ramadan", "skip/go", {"doy": RAMADAN + 26, "off": -12000 + 100}),
    ("Last day of Ramadan, 17:00", "skip/go", {"doy": SHAWWAL - 1, "off": 11000}),
    ("Eid al-Fitr morning", "skip/go", {"doy": SHAWWAL, "off": 1000}),
    ("Day of Arafah (before Fajr)", "skip/go", {"doy": ARAFAH, "off": FAJR - 24000 - 900}),
    ("Eid al-Adha morning", "skip/go", {"doy": ADHA, "off": 1000}),
    ("Day of Ashura (before Fajr)", "skip/go", {"doy": ASHURA, "off": FAJR - 24000 - 900}),
    ("Islamic New Year", "skip/go", {"doy": 0, "off": -12000 + 100}),
]

# ----------------------------------------------------------------------------
# Settings (op only: buttons run /function, which needs permission level 2)
# ----------------------------------------------------------------------------
TOGGLES = [("adhan", "Adhan (prayer time) announcements"), ("halal", "Halal food rules (pork & carrion)"),
           ("fastrules", "Ramadan fasting rules"), ("blessings", "Duas in chat (eating, sleep, rain, travel)"),
           ("holidays", "Holidays, Ramadan & Eid"),
           ("strictbism", "Strict Bismillah & Alhamdulillah: say them in chat or die (Paper plugin)")]
for key, label in TOGGLES:
    F(f"settings/toggle_{key}", f"""
        execute store success score #t isl.math if score #{key} isl.math matches 1
        execute if score #t isl.math matches 1 run scoreboard players set #{key} isl.math 0
        execute if score #t isl.math matches 0 run scoreboard players set #{key} isl.math 1
        execute if score #{key} isl.math matches 1 run tellraw @a {msg(label + ": ", {"text":"ON","color":"green"})}
        execute if score #{key} isl.math matches 0 run tellraw @a {msg(label + ": ", {"text":"OFF","color":"red"})}
        function {NS}:time/update
    """)
F("settings/show", "\n".join(
    f'execute if score #{k} isl.math matches 1 run tellraw @s {msg(l + ": ", {"text":"ON","color":"green"})}\n'
    f'execute if score #{k} isl.math matches 0 run tellraw @s {msg(l + ": ", {"text":"OFF","color":"red"})}'
    for k, l in TOGGLES) + f"""
    function {NS}:settings/show_qibla with storage {NS}:data qibla
""")
F("settings/show_qibla", f"""
    $tellraw @s {msg("Qibla point: x=$(x), z=$(z)")}
""")
F("settings/set_qibla", f"""
    execute store result storage {NS}:data qibla.x int 1 run data get entity @s Pos[0]
    execute store result storage {NS}:data qibla.z int 1 run data get entity @s Pos[2]
    function {NS}:settings/show_qibla with storage {NS}:data qibla
    tellraw @a {msg("The Qibla point was moved. Qibla Compasses update when you hold them.")}
""")
F("settings/give_all", "\n".join(f"loot give @s loot {NS}:items/{k}" for k in ITEMS) + "\n")
F("settings/imam", f"""
    function {NS}:imam/summon
    tellraw @s {msg("An Imam has arrived. Pray near him for congregation, and trade with him for items.")}
""")
F("settings/locate", f"""
    locate structure {NS}:mosque
""")

# ----------------------------------------------------------------------------
# Menus & dialogs
# ----------------------------------------------------------------------------
def body(text, color="white", width=320):
    return {"type": "minecraft:plain_message", "contents": text if isinstance(text, (list, dict)) else {"text": text, "color": color}, "width": width}


def act(label, command=None, dialog=None, width=150, tooltip=None):
    a = {"label": label if isinstance(label, (dict, list)) else {"text": label}, "width": width}
    if tooltip:
        a["tooltip"] = {"text": tooltip}
    if command:
        a["action"] = {"type": "minecraft:run_command", "command": command}
    else:
        a["action"] = {"type": "minecraft:show_dialog", "dialog": dialog}
    return a


def dialog(title_text, bodies, actions, columns=2, exit_label="Close", back=True):
    d = {"type": "minecraft:multi_action", "title": {"text": title_text, "color": GOLD},
         "external_title": {"text": "Islam Guide"}, "can_close_with_escape": True, "pause": False,
         "columns": columns, "body": bodies, "actions": actions}
    if back:
        d["exit_action"] = act("‹ Back to the guide", command="trigger islam set 1", width=200)
    else:
        d["exit_action"] = {"label": {"text": exit_label}, "width": 200}
    return d


def static_dialog(name, title_text, paragraphs, actions=None, columns=2):
    bodies = [body(p) if not isinstance(p, dict) or "type" not in p else p for p in paragraphs]
    if actions:
        d = dialog(title_text, bodies, actions, columns)
    else:  # multi_action needs at least one button: use a notice with a single back button
        d = {"type": "minecraft:notice", "title": {"text": title_text, "color": GOLD},
             "external_title": {"text": "Islam Guide"}, "can_close_with_escape": True, "pause": False,
             "body": bodies, "action": act("‹ Back to the guide", command="trigger islam set 1", width=200)}
    J(f"data/{NS}/dialog/{name}.json", d)


def head(t):
    return {"text": t, "color": "aqua", "bold": True}


static_dialog("pray", "How to Pray (Salah)", [
    [head("1. Wudu. "), {"text": "Crouch in water, or crouch facing a water cauldron, for 2 seconds. In a desert or badlands with no water, crouch on sand for tayammum (dry ablution). Sleeping or dying breaks your wudu."}],
    [head("2. Qibla. "), {"text": "Muslims pray facing the Kaaba in Mecca. Here a Qibla Compass (a compass + 4 gold nuggets) points to the world's Qibla point. You only need to face roughly that way."}],
    [head("3. Prayer times. "), {"text": "Fajr 04:00, Dhuhr 12:00, Asr 15:00, Maghrib 18:00, Isha 20:00 on the in-game clock. Hold a clock to see the time and the Hijri date. You'll get the adhan (call to prayer) in chat."}],
    [head("4. Pray. "), {"text": "Face the Qibla, stand still, crouch and look down (sujood) for about 3 seconds. You'll go through qiyam, ruku', sujood and tashahhud."}],
    [head("5. Together. "), {"text": "Praying near another praying player or an Imam is congregation (jama'ah), \"27 times better than praying alone\" (Bukhari). On Friday, Dhuhr in congregation is Jumu'ah."}],
    [head("Bonuses. "), {"text": "Pray on a prayer mat (any carpet), use a miswak before praying, and finish a tasbih after. In Ramadan nights you can pray Taraweeh after Isha."}],
    {"text": "This is a simplified game version. Real salah includes standing, bowing, prostrating and reciting the Qur'an in Arabic. A local mosque or Muslim friend can teach you more.", "color": "gray", "italic": True},
], [act("Prayer times", dialog=f"{NS}:times"), act("Duas", dialog=f"{NS}:duas")])

static_dialog("times", "Prayer Times", [
    [head("Fajr "), {"text": "(dawn): 04:00 to 06:00"}],
    [head("Dhuhr "), {"text": "(midday): 12:00 to 15:00. On Fridays it's Jumu'ah."}],
    [head("Asr "), {"text": "(afternoon): 15:00 to 18:00"}],
    [head("Maghrib "), {"text": "(sunset): 18:00 to 20:00. In Ramadan, this is iftar time."}],
    [head("Isha "), {"text": "(night): 20:00 to 04:00. In Ramadan nights, pray again for Taraweeh."}],
    {"text": "The Islamic day starts at sunset, so the Hijri date changes at Maghrib (18:00), not at midnight. Real prayer times follow the sun and shift through the year. This calendar uses a 354-day lunar year with 12 months.", "color": "gray"},
], [act("How to pray", dialog=f"{NS}:pray")])

static_dialog("halal", "Halal Food", [
    {"text": "Most food in Minecraft is halal (allowed) here. Two things are haram (forbidden):"},
    [head("Pork "), {"text": "(raw or cooked porkchop), Qur'an 2:173"}],
    [head("Carrion "), {"text": "(rotten flesh: an animal that died by itself), Qur'an 5:3"}],
    {"text": "Eating them makes you feel unwell (nausea, weakness, bad luck). But if you're starving (3 drumsticks or less), it's allowed: \"whoever is forced by necessity... there is no sin upon him.\""},
    {"text": "Say Bismillah (in the name of Allah) before eating and Alhamdulillah (praise be to Allah) after. On servers with the IslamDatapackChat plugin, Strict Bismillah is on: type Bismillah in chat before you eat (or within 5 seconds of eating), and Alhamdulillah within 20 seconds after your last bite, or you die. Ops can turn it off in Settings.", "color": "gray"},
    {"text": "In real life, halal meat must also be slaughtered in a specific, humane way, and alcohol is forbidden too.", "color": "gray", "italic": True},
], [act("Duas", dialog=f"{NS}:duas")])

static_dialog("duas", "Everyday Duas", [
    [head("Before eating: "), {"text": "Bismillah. ", "color": "white", "italic": True}, {"text": "In the name of Allah.", "color": "gray"}],
    [head("After eating: "), {"text": "Alhamdulillah. ", "italic": True}, {"text": "All praise is for Allah.", "color": "gray"}],
    [head("Before sleeping: "), {"text": "Bismika Allahumma amutu wa ahya. ", "italic": True}, {"text": "In Your name, O Allah, I die and I live. (Bukhari)", "color": "gray"}],
    [head("On waking: "), {"text": "Alhamdu lillahil-ladhi ahyana ba'da ma amatana wa ilayhin-nushur. ", "italic": True}, {"text": "Praise be to Allah, who gave us life after death, and to Him is the return. (Bukhari)", "color": "gray"}],
    [head("Breaking the fast: "), {"text": "Dhahaba al-zama'u wabtallatil-'uruqu wa thabatal-ajru in sha Allah. ", "italic": True}, {"text": "The thirst is gone, the veins are moist, and the reward is certain, if Allah wills. (Abu Dawud)", "color": "gray"}],
    [head("When it rains: "), {"text": "Allahumma sayyiban nafi'an. ", "italic": True}, {"text": "O Allah, make it a beneficial rain. (Bukhari)", "color": "gray"}],
    [head("When travelling: "), {"text": "Subhanalladhi sakhkhara lana hadha wa ma kunna lahu muqrinin. ", "italic": True}, {"text": "Glory be to the One who placed this at our service. (43:13)", "color": "gray"}],
    [head("Greeting: "), {"text": "As-salamu alaykum. ", "italic": True}, {"text": "Peace be upon you. The reply: Wa alaykum as-salam.", "color": "gray"}],
], [])

static_dialog("pillars", "The Five Pillars of Islam", [
    [head("1. Shahada: "), {"text": "the declaration of faith, that there is no god but Allah and Muhammad is His messenger."}],
    [head("2. Salah: "), {"text": "praying five times a day, facing the Kaaba in Mecca."}],
    [head("3. Zakat: "), {"text": "giving 2.5% of savings each year to people in need."}],
    [head("4. Sawm: "), {"text": "fasting from dawn to sunset during the month of Ramadan."}],
    [head("5. Hajj: "), {"text": "the pilgrimage to Mecca, once in a lifetime for those who are able."}],
    {"text": "In this datapack you can practise Salah, Zakat and Sawm. Shahada and Hajj are explained here, but out of respect they aren't turned into game mechanics.", "color": "gray"},
], [act("How to pray", dialog=f"{NS}:pray"), act("Zakat", command="trigger islam set 5")])

static_dialog("items", "Items & Recipes", [
    [head("Islam Guide: "), {"text": "book + green dye + gold nugget"}],
    [head("Prayer Mat: "), {"text": "red carpet, gold nugget, red carpet (in a row). Any carpet works as a prayer mat."}],
    [head("Qibla Compass: "), {"text": "compass surrounded by 4 gold nuggets (top, sides, bottom)"}],
    [head("Tasbih: "), {"text": "string + 3 wooden buttons. Right-click: 33 SubhanAllah, 33 Alhamdulillah, 34 Allahu Akbar."}],
    [head("Miswak: "), {"text": "stick + any leaves. Right-click before a prayer for a bonus."}],
    [head("Kufi / Thobe: "), {"text": "white wool in a helmet / chestplate shape. Wear new clothes on Eid!"}],
    [head("Dates: "), {"text": "break acacia or jungle leaves (palms), find them in mosque chests, or trade with an Imam."}],
    [head("Ma'amoul: "), {"text": "wheat + sugar + apple, makes 4. Eid cookies!"}],
    [head("Mosques "), {"text": "appear in deserts, savannas, plains and meadows. Each has an Imam who greets you, trades, and leads prayer. Find one with: /locate structure islam:mosque"}],
], [])

J(f"data/{NS}/dialog/settings.json", {
    "type": "minecraft:multi_action", "title": {"text": "Settings (operators)", "color": GOLD},
    "external_title": {"text": "Settings"}, "can_close_with_escape": True, "pause": True, "columns": 2,
    "body": [body("These buttons need operator permission. Minecraft may ask you to confirm each command.", "gray")],
    "actions": [act(f"Toggle: {label}", command=f"function {NS}:settings/toggle_{key}", width=200) for key, label in TOGGLES] + [
        act("Show current settings", command=f"function {NS}:settings/show", width=200),
        act("Set the Qibla point here", command=f"function {NS}:settings/set_qibla", width=200,
            tooltip="Qibla Compasses will point here and prayers must face here"),
        act("Summon an Imam", command=f"function {NS}:settings/imam", width=200),
        act("Give all items", command=f"function {NS}:settings/give_all", width=200),
        act("Find the nearest mosque", command=f"function {NS}:settings/locate", width=200),
        act("Skip time ahead…", dialog=f"{NS}:skip", width=200),
    ],
    "exit_action": act("‹ Back to the guide", command="trigger islam set 1", width=200)})

J(f"data/{NS}/dialog/skip.json", {
    "type": "minecraft:multi_action", "title": {"text": "Skip time ahead", "color": GOLD},
    "external_title": {"text": "Skip time"}, "can_close_with_escape": True, "pause": True, "columns": 2,
    "body": [body("Time only moves forward, to the next time that date comes around. Skipping makes crops grow and days pass instantly, just like /time add.", "gray")],
    "actions": [act(label, command=(f"function {NS}:{fn}" + (f" {S(args)}" if args else "")), width=200)
                for label, fn, args in SKIPS],
    "exit_action": act("‹ Back to settings", dialog=f"{NS}:settings", width=200)})

# --- dynamic dialogs (macros) ---------------------------------------------
def mark(var, cond_lines_ok):
    """returns lines setting tmp m_<var> / c_<var> ('✔' green or '○' gray) given a condition snippet"""
    return [f'data modify storage {NS}:tmp ui.m_{var} set value "○"',
            f'data modify storage {NS}:tmp ui.c_{var} set value "gray"',
            f'execute {cond_lines_ok} run data modify storage {NS}:tmp ui.m_{var} set value "✔"',
            f'execute {cond_lines_ok} run data modify storage {NS}:tmp ui.c_{var} set value "green"']


def item_line(var, label, hint=""):
    parts = [{"text": f"$(m_{var}) {label}", "color": f"$(c_{var})"}]
    if hint:
        parts.append({"text": f"  {hint}", "color": "gray"})
    return body(parts)


main_lines = [f"data remove storage {NS}:tmp ui", f"data modify storage {NS}:tmp ui set from storage {NS}:data now",
              f"execute unless score @s isl.pDate = #date isl.math run function {NS}:prayer/new_day"]
for i in range(1, 6):
    main_lines += mark(f"p{i}", f"if score @s isl.p{i} matches 1")
main_lines += [f'data modify storage {NS}:tmp ui.wudu set value "No: crouch in water for 2 seconds"',
               f'data modify storage {NS}:tmp ui.wc set value "yellow"',
               f'execute if entity @s[tag=islam.wudu] run data modify storage {NS}:tmp ui.wudu set value "Yes"',
               f'execute if entity @s[tag=islam.wudu] run data modify storage {NS}:tmp ui.wc set value "green"',
               f'data modify storage {NS}:tmp ui.special set value ""',
               f'execute if score #doy isl.math matches {RAMADAN}..{SHAWWAL - 1} run function {NS}:menu/special_ramadan with storage {NS}:data now',
               f'execute unless score #doy isl.math matches {RAMADAN}..{SHAWWAL - 1} run function {NS}:menu/special_other with storage {NS}:data now',
               f"function {NS}:menu/show_main with storage {NS}:tmp ui"]
F("menu/main", "\n".join(main_lines))
F("menu/special_ramadan", f"""
    $data modify storage {NS}:tmp ui.special set value "Ramadan Mubarak! Day $(ramDay) of 30."
""")
F("menu/special_other", f"""
    $data modify storage {NS}:tmp ui.special set value "Ramadan in $(toRamadan) days · Eid al-Fitr in $(toFitr) · Eid al-Adha in $(toAdha)"
""")
main_dialog = {
    "type": "minecraft:multi_action", "title": {"text": "☪ Islam Guide", "color": GOLD},
    "external_title": {"text": "Islam Guide"}, "can_close_with_escape": True, "pause": False, "columns": 2,
    "body": [
        body([{"text": "$(date)", "color": "green", "bold": True}, {"text": "  ·  $(weekday) $(time)", "color": "white"}]),
        body([{"text": "Now: ", "color": "gray"}, {"text": "$(current)", "color": "white"}, {"text": "   Next: ", "color": "gray"}, {"text": "$(next)", "color": "white"}]),
        body([{"text": "Today's prayers:  ", "color": "gray"}] + [
            {"text": f"$(m_p{i}) {PRAYERS[i]}  ", "color": f"$(c_p{i})"} for i in range(1, 6)]),
        body([{"text": "Wudu: ", "color": "gray"}, {"text": "$(wudu)", "color": "$(wc)"}]),
        body({"text": "$(special)", "color": GOLD}),
    ],
    "actions": [
        act("How to pray", dialog=f"{NS}:pray"), act("Prayer times", dialog=f"{NS}:times"),
        act("Ramadan", command="trigger islam set 3"), act("Eid & holidays", command="trigger islam set 4"),
        act("Zakat & Sadaqah", command="trigger islam set 5"), act("Halal food", dialog=f"{NS}:halal"),
        act("Duas", dialog=f"{NS}:duas"), act("The Five Pillars", dialog=f"{NS}:pillars"),
        act("Items & recipes", dialog=f"{NS}:items"), act("Settings", dialog=f"{NS}:settings", tooltip="Operators only"),
    ],
    "exit_action": {"label": {"text": "Close"}, "width": 200}}
F("menu/show_main", "$dialog show @s " + S(main_dialog))

# Ramadan
ram_lines = [f"data remove storage {NS}:tmp ui", f"data modify storage {NS}:tmp ui set from storage {NS}:data now"]
yr = "= #year isl.math"
for var, obj in [("fast", "cFast"), ("suhoor", "cSuhoor"), ("iftar", "cIftar"), ("tar", "cTaraweeh"),
                 ("feed", "cFeed"), ("qadr", "cQadr"), ("fitrz", "cFitrZ"), ("ram", "cRamadan")]:
    ram_lines += mark(var, f"if score @s isl.{obj} {yr}")
ram_lines += [
    f'data modify storage {NS}:tmp ui.status set value ""',
    f'execute if score #doy isl.math matches {RAMADAN}..{SHAWWAL - 1} run function {NS}:menu/special_ramadan with storage {NS}:data now',
    f'execute if score #doy isl.math matches {RAMADAN}..{SHAWWAL - 1} run data modify storage {NS}:tmp ui.status set from storage {NS}:tmp ui.special',
    f'execute unless score #doy isl.math matches {RAMADAN}..{SHAWWAL - 1} run function {NS}:menu/ramadan_countdown with storage {NS}:data now',
    f'data modify storage {NS}:tmp ui.today set value "Not fasting today"',
    f'execute if score #fastDay isl.math matches 1 if score @s isl.fDate = #date isl.math if score @s isl.fast matches 1 run data modify storage {NS}:tmp ui.today set value "Fasting ✔ (until Maghrib, 18:00)"',
    f'execute if score #fastDay isl.math matches 1 if score @s isl.fDate = #date isl.math if score @s isl.fast matches 2 run data modify storage {NS}:tmp ui.today set value "Fast broken ✘"',
    f'execute if score #fastDay isl.math matches 1 if score @s isl.fDate = #date isl.math if score @s isl.fast matches 3 run data modify storage {NS}:tmp ui.today set value "Excused today (make it up later)"',
    f'execute if score #fastDay isl.math matches 1 unless score #fastNow isl.math matches 1 run data modify storage {NS}:tmp ui.today set value "Night: you may eat. Suhoor is 00:00 to 04:00."',
    f'data modify storage {NS}:tmp ui.days set value 0',
    f'execute if score @s isl.ramYear {yr} store result storage {NS}:tmp ui.days int 1 run scoreboard players get @s isl.ramDays',
    f"function {NS}:menu/show_ramadan with storage {NS}:tmp ui",
]
F("menu/ramadan", "\n".join(ram_lines))
F("menu/ramadan_countdown", f"""
    $data modify storage {NS}:tmp ui.status set value "Ramadan begins in $(toRamadan) days. (Operators can skip ahead in Settings.)"
""")
ram_dialog = {
    "type": "minecraft:multi_action", "title": {"text": "Ramadan", "color": GOLD},
    "external_title": {"text": "Ramadan"}, "can_close_with_escape": True, "pause": False, "columns": 1,
    "body": [
        body({"text": "$(status)", "color": GOLD}),
        body([{"text": "Today: ", "color": "gray"}, {"text": "$(today)", "color": "white"}, {"text": "    Days fasted: ", "color": "gray"}, {"text": "$(days)/30", "color": "white"}]),
        body({"text": "Muslims fast from dawn (Fajr, 04:00) to sunset (Maghrib, 18:00): no food or drink. Eating breaks the fast, unless you're starving (3 drumsticks or less), which excuses you. \"Fasting is prescribed for you... that you may become righteous.\" (2:183)", "color": "gray"}),
        body({"text": "Ramadan challenges this year:", "color": "aqua", "bold": True}),
        item_line("fast", "Fast a full day", "(Fajr to Maghrib without eating)"),
        item_line("suhoor", "Suhoor", "(eat between 00:00 and 04:00)"),
        item_line("iftar", "Iftar with dates or water", "(right after Maghrib)"),
        item_line("tar", "Taraweeh", "(pray again after Isha on a Ramadan night)"),
        item_line("feed", "Feed a fasting person", "(drop food by a villager at Maghrib)"),
        item_line("qadr", "Laylat al-Qadr", "(pray on the right odd night of the last ten)"),
        item_line("fitrz", "Zakat al-Fitr", "(drop food by a villager before the Eid prayer)"),
        item_line("ram", "Fast all 30 days"),
    ],
    "actions": [act("Halal food", dialog=f"{NS}:halal", width=200), act("Duas", dialog=f"{NS}:duas", width=200)],
    "exit_action": act("‹ Back to the guide", command="trigger islam set 1", width=200)}
F("menu/show_ramadan", "$dialog show @s " + S(ram_dialog))

# Eid & holidays
eid_lines = [f"data remove storage {NS}:tmp ui", f"data modify storage {NS}:tmp ui set from storage {NS}:data now"]
for var, obj in [("eidf", "cEidF"), ("eidi", "cEidi"), ("cloth", "cClothes"), ("sweet", "cSweet"),
                 ("arafah", "cArafah"), ("eida", "cEidA"), ("qurb", "cQurbani"), ("share", "cShare"), ("ashura", "cAshura")]:
    eid_lines += mark(var, f"if score @s isl.{obj} {yr}")
eid_lines += [f"function {NS}:menu/show_eid with storage {NS}:tmp ui"]
F("menu/eid", "\n".join(eid_lines))
eid_dialog = {
    "type": "minecraft:multi_action", "title": {"text": "Eid & Holidays", "color": GOLD},
    "external_title": {"text": "Eid"}, "can_close_with_escape": True, "pause": False, "columns": 1,
    "body": [
        body({"text": "Eid al-Fitr in $(toFitr) days  ·  Eid al-Adha in $(toAdha) days", "color": GOLD}),
        body({"text": "Eid al-Fitr (1 Shawwal), the festival after Ramadan:", "color": "aqua", "bold": True}),
        item_line("eidf", "Pray the Eid prayer", "(07:00 to 12:00 on Eid)"),
        item_line("eidi", "Give Eidi", "(drop an emerald next to a baby villager)"),
        item_line("cloth", "Wear your best clothes", "(a kufi or thobe)"),
        item_line("sweet", "Eat something sweet", "(ma'amoul or a cookie)"),
        body({"text": "Eid al-Adha (10 Dhu al-Hijjah), the festival of sacrifice:", "color": "aqua", "bold": True}),
        item_line("arafah", "Fast the Day of Arafah", "(9 Dhu al-Hijjah)"),
        item_line("eida", "Pray the Eid prayer", "(07:00 to 12:00 on Eid)"),
        item_line("qurb", "Qurbani", "(a sheep, goat or cow, with a sword, days 10 to 13)"),
        item_line("share", "Share the meat", "(drop meat next to a villager)"),
        body({"text": "Other days:", "color": "aqua", "bold": True}),
        item_line("ashura", "Fast the Day of Ashura", "(10 Muharram)"),
        body({"text": "Every Friday at Dhuhr is Jumu'ah, the Friday congregational prayer. 1 Muharram is the Islamic New Year.", "color": "gray"}),
    ],
    "actions": [act("Ramadan", command="trigger islam set 3", width=200), act("Zakat & Sadaqah", command="trigger islam set 5", width=200)],
    "exit_action": act("‹ Back to the guide", command="trigger islam set 1", width=200)}
F("menu/show_eid", "$dialog show @s " + S(eid_dialog))

# Zakat
F("menu/zakat", f"""
    data remove storage {NS}:tmp ui
    execute store result score #em isl.math run clear @s minecraft:emerald 0
    scoreboard players operation #due isl.math = #em isl.math
    scoreboard players operation #due isl.math /= #40 isl.math
    execute if score #em isl.math matches 20.. if score #due isl.math matches 0 run scoreboard players set #due isl.math 1
    execute store result storage {NS}:tmp ui.em int 1 run scoreboard players get #em isl.math
    execute store result storage {NS}:tmp ui.due int 1 run scoreboard players get #due isl.math
    function {NS}:menu/zakat_state with storage {NS}:tmp ui
    execute if score #em isl.math matches ..19 run data modify storage {NS}:tmp ui.state set value "Below the nisab (20 emeralds): no zakat is due. You can still give sadaqah!"
    execute if score @s isl.zakatY = #year isl.math run data modify storage {NS}:tmp ui.state set value "✔ You already paid zakat this year. MashaAllah!"
    function {NS}:menu/show_zakat with storage {NS}:tmp ui
""")
F("menu/zakat_state", f"""
    $data modify storage {NS}:tmp ui.state set value "Zakat due this year: $(due) emerald(s) (2.5%)"
""")
zakat_dialog = {
    "type": "minecraft:confirmation", "title": {"text": "Zakat & Sadaqah", "color": GOLD},
    "external_title": {"text": "Zakat"}, "can_close_with_escape": True, "pause": False,
    "body": [
        body({"text": "Zakat is the third pillar of Islam: once a year, if your savings are above the nisab, you give 2.5% to people in need. It purifies your wealth.", "color": "gray"}),
        body([{"text": "You are carrying: ", "color": "gray"}, {"text": "$(em) emeralds", "color": "green"}, {"text": "   Nisab: 20", "color": "gray"}]),
        body({"text": "$(state)", "color": GOLD}),
        body({"text": "Sadaqah is voluntary charity, any time: drop emeralds or food next to a villager. Giving emeralds earns Hero of the Village (better prices).", "color": "gray"}),
    ],
    "yes": act("Pay zakat", command="trigger islam set 31", width=150),
    "no": act("‹ Back", command="trigger islam set 1", width=150)}
F("menu/show_zakat", "$dialog show @s " + S(zakat_dialog))
F("menu/zakat_pay", f"""
    execute if score @s isl.zakatY = #year isl.math run return run tellraw @s {msg("You already paid zakat this year.")}
    execute store result score #em isl.math run clear @s minecraft:emerald 0
    execute if score #em isl.math matches ..19 run return run tellraw @s {msg("You have less than the nisab (20 emeralds), so no zakat is due. You can give sadaqah instead!")}
    scoreboard players operation #due isl.math = #em isl.math
    scoreboard players operation #due isl.math /= #40 isl.math
    execute if score #due isl.math matches 0 run scoreboard players set #due isl.math 1
    execute store result storage {NS}:tmp z.due int 1 run scoreboard players get #due isl.math
    function {NS}:menu/zakat_take with storage {NS}:tmp z
    scoreboard players operation @s isl.zakatY = #year isl.math
    advancement grant @s only {NS}:zakat
    effect give @s minecraft:hero_of_the_village 1200 1 true
    effect give @s minecraft:luck 1200 0 true
    playsound minecraft:block.amethyst_block.resonate player @s ~ ~ ~ 1 1
""")
F("menu/zakat_take", f"""
    $clear @s minecraft:emerald $(due)
    $tellraw @s {msg("You paid ", {"text":"$(due) emerald(s)","color":"green"}, " as zakat. Your wealth is purified, and villagers give you better deals for a while (Hero of the Village).")}
""")

F("menu/trigger", f"""
    scoreboard players operation #m isl.math = @s islam
    scoreboard players set @s islam 0
    scoreboard players enable @s islam
    execute if score #m isl.math matches 1 run function {NS}:menu/main
    execute if score #m isl.math matches 2 run dialog show @s {NS}:pray
    execute if score #m isl.math matches 3 run function {NS}:menu/ramadan
    execute if score #m isl.math matches 4 run function {NS}:menu/eid
    execute if score #m isl.math matches 5 run function {NS}:menu/zakat
    execute if score #m isl.math matches 10 run dialog show @s {NS}:settings
    execute if score #m isl.math matches 31 run function {NS}:menu/zakat_pay
""")

# ----------------------------------------------------------------------------
# Dates from palm leaves (acacia & jungle)
# ----------------------------------------------------------------------------
OBJ_CRIT["leafA"] = "minecraft.mined:minecraft.acacia_leaves"
OBJ_CRIT["leafJ"] = "minecraft.mined:minecraft.jungle_leaves"
files[f"data/{NS}/function/load.mcfunction"] = files[f"data/{NS}/function/load.mcfunction"].replace(
    "scoreboard objectives add islam trigger",
    "scoreboard objectives add islam trigger\nscoreboard objectives add isl.leafA minecraft.mined:minecraft.acacia_leaves\n"
    "scoreboard objectives add isl.leafJ minecraft.mined:minecraft.jungle_leaves")
files[f"data/{NS}/function/player/tick.mcfunction"] += (
    f"execute if score @s isl.leafA matches 1.. run function {NS}:items/leaves\n"
    f"execute if score @s isl.leafJ matches 1.. run function {NS}:items/leaves\n")
F("items/leaves", f"""
    scoreboard players set @s isl.leafA 0
    scoreboard players set @s isl.leafJ 0
    execute store result score #r isl.math run random value 1..8
    execute if score #r isl.math matches 1 anchored eyes positioned ^ ^ ^2 run loot spawn ~ ~ ~ loot {NS}:items/dates
""")
files[f"data/{NS}/function/uninstall.mcfunction"] = ("scoreboard objectives remove isl.leafA\nscoreboard objectives remove isl.leafJ\n"
                                                     + files[f"data/{NS}/function/uninstall.mcfunction"])
# constant 6 used by the prayer bar
files[f"data/{NS}/function/load.mcfunction"] = files[f"data/{NS}/function/load.mcfunction"].replace(
    "scoreboard players set #7 isl.math 7", "scoreboard players set #6 isl.math 6\nscoreboard players set #7 isl.math 7")
# fix choose_qadr to a clean r*2+21
F("ramadan/choose_qadr", """
    scoreboard players operation #qadrYear isl.math = #year isl.math
    execute store result score #qadr isl.math run random value 0..4
    scoreboard players operation #qadr isl.math += #qadr isl.math
    scoreboard players add #qadr isl.math 21
""")

# ----------------------------------------------------------------------------
# Mosque structure (worldgen)
# ----------------------------------------------------------------------------
J(f"data/{NS}/worldgen/structure/mosque.json", {
    "type": "minecraft:jigsaw", "biomes": f"#{NS}:has_mosque", "step": "surface_structures",
    "terrain_adaptation": "beard_thin", "spawn_overrides": {}, "start_pool": f"{NS}:mosque", "size": 1,
    "start_height": {"absolute": 0}, "project_start_to_heightmap": "WORLD_SURFACE_WG",
    "max_distance_from_center": 80, "use_expansion_hack": False})
J(f"data/{NS}/worldgen/template_pool/mosque.json", {
    "name": f"{NS}:mosque", "fallback": "minecraft:empty", "elements": [{"weight": 1, "element": {
        "element_type": "minecraft:single_pool_element", "projection": "rigid", "location": f"{NS}:mosque",
        "processors": "minecraft:empty", "override_liquid_settings": "ignore_waterlogging"}}]})
J(f"data/{NS}/worldgen/structure_set/mosque.json", {
    "structures": [{"structure": f"{NS}:mosque", "weight": 1}],
    "placement": {"type": "minecraft:random_spread", "spacing": 28, "separation": 8, "spread_type": "linear",
                  "salt": 61442917, "exclusion_zone": {"other_set": "minecraft:villages", "chunk_count": 4}}})
J(f"data/{NS}/loot_table/chests/mosque.json", {"type": "minecraft:chest", "pools": [
    {"rolls": 1, "entries": [{"type": "minecraft:loot_table", "value": f"{NS}:items/guide"}]},
    {"rolls": {"type": "minecraft:uniform", "min": 3, "max": 5}, "entries": [
        {"type": "minecraft:loot_table", "value": f"{NS}:items/dates", "weight": 4},
        {"type": "minecraft:loot_table", "value": f"{NS}:items/maamoul", "weight": 2},
        {"type": "minecraft:loot_table", "value": f"{NS}:items/tasbih", "weight": 2},
        {"type": "minecraft:loot_table", "value": f"{NS}:items/prayer_mat", "weight": 2},
        {"type": "minecraft:loot_table", "value": f"{NS}:items/miswak", "weight": 2},
        {"type": "minecraft:loot_table", "value": f"{NS}:items/kufi", "weight": 1},
        {"type": "minecraft:loot_table", "value": f"{NS}:items/qibla_compass", "weight": 1},
        {"type": "minecraft:item", "name": "minecraft:candle", "weight": 1}]}]})

# ----------------------------------------------------------------------------
# Textures (16x16 pixel art)
# ----------------------------------------------------------------------------
from PIL import Image, ImageDraw

ART = {
    "guide": ("""
................
..kkkkkkkkkkkk..
.kGGGGGGGGGGGGk.
.kGggggggggggGkW
.kGgggYYggggGGkW
.kGggYYgggggGGkW
.kGgYYgggggYGGkW
.kGgYYggggYYYGkW
.kGgYYgggggYGGkW
.kGggYYgggggGGkW
.kGgggYYggggGGkW
.kGggggggggggGkW
.kGGGGGGGGGGGGkW
.kkkkkkkkkkkkkkW
..WWWWWWWWWWWWW.
................""", {"k": "#1d3b1f", "G": "#2e7d32", "g": "#388e3c", "Y": "#f2c94c", "W": "#efe6cf"}),
    "tasbih": ("""
................
.....bBbBbB.....
....B......b....
...b........B...
..B..........b..
..b..........B..
..B..........b..
..b..........B..
...B........b...
....b......B....
.....BbBbBb.....
.......YY.......
.......yy.......
......yyyy......
......y..y......
................""", {"b": "#2f6b3a", "B": "#4caf50", "Y": "#c9a227", "y": "#e8c25a"}),
    "miswak": ("""
............ww.w
...........wwww.
...........wWww.
..........LWw...
.........LL.....
........Ll......
.......LL.......
......Ll........
.....LL.........
....Ll..........
...LL...........
..Ll............
.LL.............
Ll..............
L...............
................""", {"L": "#a47a4a", "l": "#7a5530", "w": "#f2ead8", "W": "#d8cdb4"}),
    "prayer_mat": ("""
..w.w.w.w.w.w...
..RRRRRRRRRRRR..
..RYYYYYYYYYYR..
..RYrrrrrrrrYR..
..RYrrrYYrrrYR..
..RYrrYrrYrrYR..
..RYrYrrrrYrYR..
..RYrYrGGrYrYR..
..RYrYrGGrYrYR..
..RYrYrrrrYrYR..
..RYrrrrrrrrYR..
..RYrGrGrGrGYR..
..RYYYYYYYYYYR..
..RRRRRRRRRRRR..
..w.w.w.w.w.w...
................""", {"R": "#7a1f1f", "r": "#b3302f", "Y": "#e8c25a", "G": "#2e7d32", "w": "#efe6cf"}),
    "dates": ("""
................
................
.....k..........
....kDDk........
...kDdDDk.......
...kDdDDk..kk...
...kDDDDk.kDDk..
....kDDk.kDdDDk.
.....kk..kDdDDk.
.........kDDDDk.
....kk....kDDk..
...kDDk....kk...
..kDdDDk........
..kDdDDk........
...kDDk.........
....kk..........""", {"k": "#3b1d0e", "D": "#7b3f1d", "d": "#b06a3a"}),
    "maamoul": ("""
................
................
.....kkkkkk.....
...kkBBBBBBkk...
..kBBbBBbBBBBk..
..kBbBwBBwBbBk..
.kBBBBBBBBBBBBk.
.kBbBwBbBwBbBBk.
.kBBBBBBBBBBBBk.
.kBwBbBwBbBwBBk.
..kBBBBBBBBBBk..
..kkBbBBbBBBkk..
....kkkkkkkk....
................
................
................""", {"k": "#8a6a3a", "B": "#e3c28a", "b": "#c9a066", "w": "#fbf7ef"}),
    "kufi": ("""
................
................
................
................
................
.....kkkkkk.....
....kWWWWWWk....
...kWwWWwWWWk...
..kWWWWWWWWWWk..
..kWwWWwWWwWWk..
..kWWWWWWWWWWk..
..kSSSSSSSSSSk..
..kkkkkkkkkkkk..
................
................
................""", {"k": "#9e9e9e", "W": "#ffffff", "w": "#dcdcdc", "S": "#ececec"}),
    "thobe": ("""
................
.....kk..kk.....
...kkWWkkWWkk...
..kWWWWWWWWWWk..
.kWWWWWWWWWWWWk.
.kWWkWWWWWWkWWk.
.kWk.kWWWWk.kWk.
.kk..kWWsWk..kk.
.....kWWWWk.....
.....kWWsWk.....
.....kWWWWk.....
.....kWWsWk.....
.....kWWWWk.....
.....kWWWWk.....
.....kkkkkk.....
................""", {"k": "#9e9e9e", "W": "#ffffff", "s": "#d0d0d0"}),
}


def draw_art(name):
    art, pal = ART[name]
    rows = [r for r in art.strip("\n").split("\n")]
    assert len(rows) == 16 and all(len(r) == 16 for r in rows), (name, [len(r) for r in rows])
    img = Image.new("RGBA", (16, 16), (0, 0, 0, 0))
    for y, row in enumerate(rows):
        for x, ch in enumerate(row):
            if ch != ".":
                c = pal[ch].lstrip("#")
                img.putpixel((x, y), (int(c[0:2], 16), int(c[2:4], 16), int(c[4:6], 16), 255))
    return img


def pack_icon():
    S_ = 128
    img = Image.new("RGBA", (S_, S_), (0, 0, 0, 255))
    d = ImageDraw.Draw(img)
    for y in range(S_):  # sky gradient
        t = y / S_
        d.line([(0, y), (S_, y)], fill=(int(10 + 20 * t), int(40 + 60 * t), int(60 + 40 * t), 255))
    d.ellipse([84, 14, 112, 42], fill=(242, 201, 76, 255))  # crescent
    d.ellipse([92, 12, 118, 38], fill=(20, 58, 72, 255))
    gold = (232, 194, 90, 255)
    white = (245, 240, 228, 255)
    d.rectangle([0, 104, S_, S_], fill=(194, 160, 104, 255))  # sand
    d.rectangle([34, 70, 94, 106], fill=white)  # hall
    d.pieslice([40, 44, 88, 96], 180, 360, fill=(46, 125, 50, 255))  # dome
    d.rectangle([62, 34, 66, 46], fill=gold)  # finial
    d.rectangle([14, 36, 26, 106], fill=white)  # minaret
    d.rectangle([12, 54, 28, 58], fill=gold)
    d.polygon([(14, 36), (20, 22), (26, 36)], fill=(46, 125, 50, 255))
    d.rectangle([102, 36, 114, 106], fill=white)
    d.rectangle([100, 54, 116, 58], fill=gold)
    d.polygon([(102, 36), (108, 22), (114, 36)], fill=(46, 125, 50, 255))
    d.pieslice([56, 84, 72, 100], 180, 360, fill=(60, 50, 40, 255))  # door
    d.rectangle([56, 92, 72, 106], fill=(60, 50, 40, 255))
    return img


# ----------------------------------------------------------------------------
# Metadata & write
# ----------------------------------------------------------------------------
DESC = "Islam in Minecraft: the five daily prayers, wudu, Qibla, Ramadan, Laylat al-Qadr, both Eids, Qurbani, zakat, sadaqah, mosques, an Imam, halal food and a Hijri calendar."


def to_snbt(v):
    """JSON-ish python value -> SNBT that nbtlib can parse (booleans become bytes)."""
    if isinstance(v, bool):
        return "1b" if v else "0b"
    if isinstance(v, dict):
        return "{" + ",".join(f"{json.dumps(k)}:{to_snbt(x)}" for k, x in v.items()) + "}"
    if isinstance(v, list):
        return "[" + ",".join(to_snbt(x) for x in v) + "]"
    if isinstance(v, float):
        return f"{v}f"
    return json.dumps(v, ensure_ascii=False)


def mosque_with_imam(path):
    """The structure's villager is replaced by a clean Imam built from IMAM_NBT (the same data /summon uses)."""
    import io, gzip, nbtlib
    f = nbtlib.load(path)
    imam = nbtlib.parse_nbt(to_snbt({"id": "minecraft:villager", **IMAM_NBT}))
    imam["Pos"] = nbtlib.List[nbtlib.Double]([nbtlib.Double(6.5), nbtlib.Double(1.0), nbtlib.Double(4.5)])
    f["entities"] = nbtlib.List[nbtlib.Compound]([nbtlib.Compound({
        "pos": nbtlib.List[nbtlib.Double]([nbtlib.Double(6.5), nbtlib.Double(1.0), nbtlib.Double(4.5)]),
        "blockPos": nbtlib.List[nbtlib.Int]([nbtlib.Int(6), nbtlib.Int(1), nbtlib.Int(4)]),
        "nbt": imam})])
    buf = io.BytesIO()
    with gzip.GzipFile(fileobj=buf, mode="wb") as gz:
        f.write(gz)
    return buf.getvalue()


LEGACY_DIR = "legacy_26_2"   # overlay for data formats 107..120 (MC 26.2), which used older JSON keys
LEGACY_FORMATS = (107, 120)


def legacy_overlay():
    """26.3 renamed `condition`->`type` (predicates), `functions`/`function`->`modifier`/`type` (loot)
    and made advancement entity/player conditions single objects. Write 26.2-format copies of the
    affected files into an overlay so one jar loads on 26.2 through 26.4."""
    def cond(c):
        c = dict(c)
        c["condition"] = c.pop("type")
        return c

    def mod(m):
        m = dict(m)
        m["function"] = m.pop("type")
        return m

    def loot(o):
        if isinstance(o, dict):
            o = {k: loot(v) for k, v in o.items()}
            if "modifier" in o:
                o["functions"] = [mod(m) for m in o.pop("modifier")]
            return o
        if isinstance(o, list):
            return [loot(v) for v in o]
        return o

    out = {}
    for rel, content in files.items():
        new = None
        if rel.startswith(f"data/{NS}/predicate/"):
            new = json.dumps(cond(json.loads(content)), indent=2, ensure_ascii=False) + "\n"
        elif rel.startswith(f"data/{NS}/advancement/"):
            a = json.loads(content)
            changed = False
            for crit in a.get("criteria", {}).values():
                cs = crit.get("conditions", {})
                for key in ("entity", "player"):
                    if isinstance(cs.get(key), dict) and "type" in cs[key]:
                        cs[key] = [cond(cs[key])]
                        changed = True
            if changed:
                new = json.dumps(a, indent=2, ensure_ascii=False) + "\n"
        elif rel.startswith(f"data/{NS}/loot_table/") and '"modifier"' in content:
            new = json.dumps(loot(json.loads(content)), indent=2, ensure_ascii=False) + "\n"
        elif rel.endswith(".mcfunction") and "item modify" in content:
            new = content.replace('{"type":"minecraft:set_components"', '{"function":"minecraft:set_components"')
        if new is not None and new != content:
            out[f"{LEGACY_DIR}/{rel}"] = new
    return out


def build():
    if OUT.exists():
        shutil.rmtree(OUT)
    J("pack.mcmeta", {"pack": {"description": {"text": "Islam Datapack ☪", "color": "gold"},
                                "min_format": PACK_FORMAT[0], "max_format": PACK_FORMAT[1]},
                       "overlays": {"entries": [{"directory": LEGACY_DIR,
                                                 "min_format": LEGACY_FORMATS[0],
                                                 "max_format": LEGACY_FORMATS[1]}]}})
    files["fabric.mod.json"] = json.dumps({
        "schemaVersion": 1, "id": MODID, "version": VERSION, "name": "Islam Datapack", "description": DESC,
        "authors": ["Islam Datapack"], "license": "All-Rights-Reserved", "icon": "pack.png", "environment": "*",
        "depends": {"fabric-resource-loader-v0": "*"}})
    files["quilt.mod.json"] = json.dumps({"schema_version": 1, "quilt_loader": {
        "group": "net.islamdatapack", "id": MODID, "version": VERSION,
        "metadata": {"name": "Islam Datapack", "description": DESC, "icon": "pack.png"},
        "intermediate_mappings": "net.fabricmc:intermediary",
        "depends": [{"id": "quilt_resource_loader", "versions": "*", "unless": "fabric-resource-loader-v0"}]}})
    toml = lambda loader, ver: (
        f"modLoader = '{loader}'\nloaderVersion = '{ver}'\nlicense = 'All-Rights-Reserved'\nshowAsResourcePack = false\n"
        f"mods = [\n\t{{ modId = '{MODID}', version = '{VERSION}', displayName = 'Islam Datapack', "
        f"description = '{DESC}', logoFile = 'pack.png', authors = 'Islam Datapack' }},\n]\n")
    files["META-INF/mods.toml"] = toml("lowcodefml", "[40,)")
    files["META-INF/neoforge.mods.toml"] = toml("javafml", "[1,)")

    for name in ART:
        p = OUT / f"assets/{NS}/textures/item/{name}.png"
        p.parent.mkdir(parents=True, exist_ok=True)
        draw_art(name).save(p)
    icon = pack_icon()
    icon.save(OUT / "pack.png")
    files.update(legacy_overlay())
    files_bin = {}
    structure = SRC / "mosque.nbt"
    if structure.exists():
        files_bin[f"data/{NS}/structure/mosque.nbt"] = mosque_with_imam(structure)
    else:
        print("WARNING: src/mosque.nbt missing; mosque structure not included")
    for rel, content in list(files.items()) + list(files_bin.items()):
        p = OUT / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        if isinstance(content, bytes):
            p.write_bytes(content)
        else:
            p.write_text(content, encoding="utf-8")
    DIST.mkdir(exist_ok=True)
    jar = DIST / f"{MODID}-{VERSION}.jar"
    if jar.exists():
        jar.unlink()
    with zipfile.ZipFile(jar, "w", zipfile.ZIP_DEFLATED) as z:
        for p in sorted(OUT.rglob("*")):
            if p.is_file():
                z.write(p, p.relative_to(OUT).as_posix())
    # Plain vanilla packs too: a data pack zip for <world>/datapacks and a resource pack zip for the
    # client (without it the custom items show the missing texture).
    def write_zip(name, prefix, mcmeta):
        out = DIST / name
        with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
            z.writestr("pack.mcmeta", json.dumps(mcmeta, indent=2, ensure_ascii=False))
            z.write(OUT / "pack.png", "pack.png")
            for p in sorted(OUT.rglob("*")):
                rel = p.relative_to(OUT).as_posix()
                if p.is_file() and rel.startswith(prefix):
                    z.write(p, rel)
    desc = {"text": "Islam Datapack ☪", "color": "gold"}
    write_zip(f"IslamDatapack-{VERSION}-data.zip", ("data/", f"{LEGACY_DIR}/"),
              json.loads(files["pack.mcmeta"]))
    write_zip(f"IslamDatapack-{VERSION}-resources.zip", ("assets/",),
              {"pack": {"description": desc, "min_format": RESOURCE_FORMAT[0], "max_format": RESOURCE_FORMAT[1]}})
    n_fn = sum(1 for k in files if k.endswith(".mcfunction"))
    print(f"built {jar} ({jar.stat().st_size // 1024} KB): {n_fn} functions, {len(files)} text files")


if __name__ == "__main__":
    build()
