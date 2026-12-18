# Islam Datapack ☪ (v1.2.0)

Islam in Minecraft Java Edition **26.2, 26.3 and 26.4.x**. It covers the five daily prayers with wudu and the Qibla, a Hijri calendar, Ramadan with fasting, suhoor, iftar, Taraweeh and Laylat al-Qadr, both Eids with Qurbani, zakat and sadaqah, halal food, duas, mosques that generate in the world, and an Imam villager.

Everything is in vanilla commands and JSON, so there is no Java code. The same jar works as a mod on Fabric, Quilt, Forge and NeoForge.

## Install

**On a server (one command).** Run this on the server machine. It installs the data pack, sets the texture pack so players get it automatically when they join, and restarts the server:

```bash
curl -fsSL https://raw.githubusercontent.com/david112345/muslim/main/dist/install.sh | sudo bash
```

Your server folder (where `server.properties` is) is assumed to be `/opt/minecraft`. If it's somewhere else, put `MC_DIR=/path/to/server` before `bash`. The installer restarts the server if it runs as a systemd service; otherwise, restart it yourself. The pack generates mosques, so it only loads at startup. **Players don't install anything.**

On Paper or Spigot it also installs `IslamDatapackChat-1.2.0.jar` into `plugins/`. Data packs can't read chat, so this small companion plugin is what lets the game hear you say Bismillah and Alhamdulillah. Without it (vanilla, Fabric, single-player), the rule stays off automatically.

`dist/install-islam-datapack.sh` is the same installer with both packs built in, for machines without internet access.

**As a mod.** Put `dist/islamdatapack-1.2.0.jar` in your `mods` folder. It works on Fabric or Quilt (with Fabric API), Forge and NeoForge, and holds both the data and the textures.

**Single-player vanilla:**
- Put `dist/IslamDatapack-1.2.0-data.zip` in `<world>/datapacks/`.
- Turn on `dist/IslamDatapack-1.2.0-resources.zip` as a resource pack.

When it loads, every player gets the **Islam Guide** (a green book on a stick). Right-click it to open the menu. Typing `/trigger islam set 1` opens the menu too.

## How to play

| Action | How |
|---|---|
| **Wudu** (ablution) | Crouch in water, in a water cauldron, or while looking at one, for 2 seconds. With no water nearby in a dry biome, you can do **tayammum** by crouching on sand. Sleeping or dying breaks wudu. |
| **Pray** | You need wudu. Face the Qibla, crouch, look down and keep still for about 3 seconds. Each prayer counts once, inside its own time window. |
| **Qibla** | Point the Qibla Compass at the Qibla. By default the Qibla is the world origin (0, 0). An op can move it from the Settings menu with "Set Qibla here". Within 8 blocks of the Qibla you can face any direction. |
| Prayer times | Fajr 04:00 · Dhuhr 12:00 · Asr 15:00 · Maghrib 18:00 · Isha 20:00 (in Minecraft time). The adhan plays at each one. |
| Bonuses | Praying with another player within 7 blocks, or near an Imam, counts as congregation. Praying on a carpet (prayer mat) or after using the miswak also gives a bonus. |
| **Jumu'ah** | Every 7th day (Friday) the Dhuhr prayer is the Friday congregational prayer. |
| **Fasting** | In Ramadan, eating between Fajr and Maghrib breaks the fast. If you're starving (3 drumsticks or less), eating is excused. Arafah and Ashura are voluntary fasts. |
| Suhoor / Iftar | Eat between 00:00 and 04:00 for suhoor. Break the fast with dates or water after Maghrib. |
| **Taraweeh** | Pray again after Isha on a Ramadan night. |
| **Laylat al-Qadr** | One random odd night among the last ten. Pray on that night to find it. |
| **Eid al-Fitr** | Pray the Eid prayer between 07:00 and 12:00. Give Eidi by dropping an emerald next to a baby villager. Wear the kufi or thobe, and eat something sweet. |
| **Eid al-Adha** | Qurbani: on days 10–13 of Dhu al-Hijjah, use a sword on a sheep, goat or cow. Then share the meat by dropping it next to a villager. |
| **Sadaqah** | Drop emeralds or food next to a villager. |
| **Zakat** | Once each Hijri year, if you carry more than 20 emeralds (the nisab), you can pay 2.5% from the Zakat menu. |
| Halal | Pork and rotten flesh are haram unless you're starving. You say "Bismillah" before eating and "Alhamdulillah" after. |
| **Strict Bismillah & Alhamdulillah** (Paper servers) | Type **Bismillah** in chat before you eat. Eat without it and you get 5 seconds to say it (the Sunnah dua for forgetting is *Bismillahi awwalahu wa akhirahu*), or you die. One Bismillah covers a meal: you have 30 seconds to start eating, and each bite keeps it open. After your **last bite**, type **Alhamdulillah** within 20 seconds (a countdown appears for the final 5), or you die. Creative and spectator are exempt. Ops can turn it off in Settings. |
| Dhikr | Right-click the tasbih to count 33/33/34. |

**Items:**

| Item | Recipe |
|---|---|
| Prayer Mat | carpet + gold nuggets |
| Tasbih | string + 3 buttons |
| Miswak | stick + leaves |
| Qibla Compass | compass + 4 gold nuggets |
| Kufi | white wool, in a helmet shape |
| Thobe | white wool, in a chestplate shape |
| Islam Guide | book + green dye + gold nugget |
| Ma'amoul | wheat + sugar + apple |
| Dates | drop from acacia and jungle leaves |

The Imam sells most of them (not the thobe or ma'amoul).

**Mosques** generate in desert, savanna, plains, meadow and badlands. Each one has a dome, a minaret, a wudu pool, a mihrab and minbar, a loot chest, and an Imam. To find one, type `/locate structure islam:mosque`.

**Advancements:** there is a whole "Islam" advancement tab.

## Calendar

A Hijri year is 354 days (12 months of 30 and 29 days). One Minecraft day is one Islamic day, and the date changes at Maghrib (sunset), as it does in Islam. A new world starts on **1 Sha'ban 1448 AH**, so Ramadan begins about 29 days in.

## Ops / testing

Open **Settings** from the Guide menu (you need to be op). From there you can:
- toggle the adhan, halal rules, fasting rules, food blessings and holiday announcements;
- set the Qibla;
- summon an Imam;
- give yourself all the items;
- locate a mosque;
- **skip time**.

Time skips only move forward. You can skip to:
- the next prayer or the next Friday;
- the first night of Ramadan or the suhoor before the first fast;
- 17:00 on 1 Ramadan;
- the 21st or 27th night;
- Eid al-Fitr morning;
- Arafah, Eid al-Adha morning, Ashura, or the Islamic New Year.

You can also run the skips directly, for example:

```
/function islam:skip/go {doy:236,off:-11900}   # first night of Ramadan
/function islam:skip/go {doy:266,off:1000}     # Eid al-Fitr morning
/function islam:skip/next_prayer
```

To remove the pack's scoreboards before you delete it, run `/function islam:uninstall`.

## Design notes

The pack teaches and celebrates real practice without any caricature. It deliberately leaves some things out:
- there is no Quran item;
- there is no depiction of the Prophet ﷺ or other prophets;
- there is no Shahada "conversion" button and no Hajj minigame, since these are too sacred to gamify;
- there are no stereotypes or villains.

Quotes are short and cited (for example, 2:183 on fasting).

## Building from source

```
python3 build.py            # needs Pillow + nbtlib -> build/ and dist/
```

`plugin/build_plugin.sh <folder of Paper's bundled library jars>` compiles the chat plugin. `tools/build_mosque.py` and `tools/export_structure.py` regenerate `src/mosque.nbt` from a test server. `tools/validate_macros.py` checks every macro command against a real server.

26.3 changed several JSON formats. The data pack therefore includes an overlay, `legacy_26_2/`, with older-format copies of the predicates, advancements and loot tables that 26.2 needs. Minecraft applies it automatically.
