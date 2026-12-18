# Islam Datapack: context for merging with another mod

**Repo:** https://github.com/david112345/muslim (branch `main`). Current version: **1.2.0**.

**Target:** Minecraft Java 26.2 to 26.4.x. The data format range is 107–129. The resource format range is 88–104. 26.2 uses the `legacy_26_2/` overlay.

The pack is made of vanilla data and resource packs, so most of it involves no Java. The one exception is a small companion Paper plugin that reads chat.

## Where things are

| Path | What it is |
|---|---|
| `build.py` | **The source of truth.** One Python script generates every JSON and mcfunction file. Run `python3 build.py` (needs Pillow and nbtlib). Edit this file, not `build/`. |
| `build/` | Generated, unpacked pack (gitignored). Has `data/`, `assets/` and `legacy_26_2/`. |
| `dist/IslamDatapack-1.2.0-data.zip` | The data pack. |
| `dist/IslamDatapack-1.2.0-resources.zip` | The resource pack: textures, item models and lang. |
| `dist/islamdatapack-1.2.0.jar` | Both packs in one jar for Fabric, Quilt, Forge and NeoForge. It has no Java code. |
| `dist/IslamDatapackChat-1.2.0.jar` | The companion Paper plugin. |
| `plugin/src/net/islamdatapack/chat/IslamChat.java` | Plugin source. Build it with `plugin/build_plugin.sh <Paper libs dir>`. |
| `dist/install.sh` | Server installer. It downloads from this repo, installs the data pack and plugin, sets `resource-pack` in `server.properties`, and restarts a systemd service. |
| `dist/install-islam-datapack.sh` | The same installer with all files embedded, for offline use. |
| `tools/install_template.sh`, `tools/make_installer.py` | Generate both installers. |
| `src/mosque.nbt` | The mosque structure. `tools/build_mosque.py` and `tools/export_structure.py` recreate it. |
| `tools/validate_macros.py` | Checks every `$` macro line against a real server. |

## Names it claims (check the other mod for clashes)

- **Namespace:** `islam` covers functions, advancements, dialogs, loot tables, recipes, predicates, tags, worldgen, damage types, item models and textures.
- **Scoreboards:**
  - 62 objectives, all prefixed `isl.` (for example `isl.math`, `isl.bism` and `isl.hamd`).
  - One trigger objective named `islam`. `/trigger islam set N` opens the menus: 1 main, 2 pray, 3 Ramadan, 4 Eid, 5 Zakat, 10 settings, 31 pay zakat.
  - Settings and global state are fake players on `isl.math` (`#adhan`, `#halal`, `#fastrules`, `#blessings`, `#holidays` and `#strictbism`).
- **Storage:** `islam:data` holds `now` (the date and prayer state) and `qibla` (`{x,z}`).
- **Tags on entities:** `islam.imam`, `islam.wudu`, `islam.riding` and `islam.aim` (temporary markers).
- **Function tags:** `minecraft:load` calls `islam:load`, and `minecraft:tick` calls `islam:tick`. Both add to the tag rather than replace it, so they merge fine.
- **Changes to vanilla tags:** `data/minecraft/tags/damage_type/` gets `bypasses_armor`, `bypasses_effects`, `bypasses_enchantments`, `bypasses_invulnerability`, `bypasses_resistance`, `bypasses_shield` and `no_knockback`. Each adds the two `islam:forgot_*` damage types with `"replace": false`.
- **Worldgen:**
  - Structure `islam:mosque` (a jigsaw) and its structure_set use spacing 28, separation 8 and salt 61442917, with an exclusion zone around villages.
  - It spawns in the biomes listed in `#islam:has_mosque`.
  - Worldgen data only loads at server startup.
- **Custom items** are vanilla items carrying the component `minecraft:custom_data {islam:"<key>"}` and an `item_model` of `islam:<key>`. The keys are guide, tasbih, miswak, prayer_mat, dates, maamoul, kufi, thobe and qibla_compass.
- **Possible conflict:** right-click detection uses the `minecraft.used:minecraft.carrot_on_a_stick` statistic (`isl.coas`). Another mod using carrot-on-a-stick clicks works alongside it, as long as it checks its own `custom_data`.
- **Plugin to pack link:**
  - The plugin writes `isl.bism` (600 when you say Bismillah) and `isl.hamd` (1 when you say Alhamdulillah) for the player's name.
  - It also sets `#plugin isl.bism` to 40 every second as a heartbeat. The rule only runs while that value is above 0.
  - The plugin's name is `IslamDatapackChat` and its main class is `net.islamdatapack.chat.IslamChat`.

## How to merge

- **Two data packs on one server:** nothing to do. Put both zips in `world/datapacks`. Only the names above could clash.
- **One combined data pack:** copy `build/data/islam/` (and `build/legacy_26_2/` if you need 26.2) into the other pack. Merge the `minecraft/tags/...` JSON lists instead of overwriting them. Add the overlay entry from `build/pack.mcmeta` to the other pack's `pack.mcmeta`.
- **One combined resource pack:** copy `build/assets/islam/`.
- **Into a Paper plugin:**
  - Either keep `IslamDatapackChat` as its own plugin, or move its single listener into the other plugin.
  - The listener is `AsyncChatEvent`: when the message matches, it sets those scoreboard values on the main thread.
  - Data packs still go in `world/datapacks` (Paper loads them normally). A plugin can't ship a data pack except by copying the zip there at startup.
- **Uninstall:** run `/function islam:uninstall`. It removes the scoreboards and storage.
