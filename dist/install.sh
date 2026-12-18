#!/bin/bash
# Islam Datapack 1.1.0 installer for a Minecraft Java server (vanilla, Paper, Spigot, Fabric...).
#   sudo bash install.sh            (server folder defaults to /opt/minecraft; override with MC_DIR=...)
# 1. puts the data pack in <world>/datapacks
# 2. sets the texture pack in server.properties so players get it when they join
# 3. restarts the server (worldgen data packs only load at startup)
set -euo pipefail
MC_DIR="${MC_DIR:-/opt/minecraft}"
DATA_ZIP="IslamDatapack-1.1.0-data.zip"
RES_ZIP="IslamDatapack-1.1.0-resources.zip"
PLUGIN_JAR="IslamDatapackChat-1.1.0.jar"
MODE="github"        # github: download from the repo | embedded: zips are inside this script
RAW="https://raw.githubusercontent.com/david112345/muslim/main/dist"          # raw.githubusercontent.com base URL (github mode)
PORT="${RESPACK_PORT:-8999}"
PROPS="$MC_DIR/server.properties"

say()  { printf '\033[1;32m==>\033[0m %s\n' "$*"; }
warn() { printf '\033[1;33m!!\033[0m %s\n' "$*"; }
[ "$(id -u)" = 0 ] || { echo "Run it as root (sudo)."; exit 1; }
[ -f "$PROPS" ] || { echo "No server.properties in $MC_DIR (run with MC_DIR=/path/to/server)"; exit 1; }
prop() { grep -E "^$1=" "$PROPS" | head -1 | cut -d= -f2- | sed 's/\\:/:/g'; }
setprop() {  # value escaped the way Minecraft writes it
    local v="${2//:/\\:}"
    if grep -qE "^$1=" "$PROPS"; then sed -i "s|^$1=.*|$1=${v//|/\\|}|" "$PROPS"; else echo "$1=$v" >> "$PROPS"; fi
}
fetch() {  # fetch <file> <dest>
    if [ "$MODE" = github ]; then
        if command -v curl >/dev/null; then curl -fsSL "$RAW/$1" -o "$2"; else wget -qO "$2" "$RAW/$1"; fi
    else
        sed -n "/^__BEGIN_$1__\$/,/^__END_$1__\$/p" "$0" | sed '1d;$d' | base64 -d > "$2"
    fi
}
OWNER="$(stat -c %U:%G "$MC_DIR")"

# 1. Data pack ---------------------------------------------------------------------------------
LEVEL="$(prop level-name)"; LEVEL="${LEVEL:-world}"
PACKS="$MC_DIR/$LEVEL/datapacks"
mkdir -p "$PACKS"
rm -f "$PACKS"/IslamDatapack-*-data.zip
fetch "$DATA_ZIP" "$PACKS/$DATA_ZIP"
chown -R "$OWNER" "$PACKS"
say "Data pack installed: $PACKS/$DATA_ZIP"

# 1b. Chat plugin (Paper/Spigot servers): lets the pack hear "Bismillah" in chat ----------------------------
if [ -d "$MC_DIR/plugins" ] || ls "$MC_DIR"/paper*.jar >/dev/null 2>&1; then
    mkdir -p "$MC_DIR/plugins"
    rm -f "$MC_DIR/plugins"/IslamDatapackChat-*.jar
    fetch "$PLUGIN_JAR" "$MC_DIR/plugins/$PLUGIN_JAR"
    chown "$OWNER" "$MC_DIR/plugins" "$MC_DIR/plugins/$PLUGIN_JAR"
    say "Chat plugin installed: $MC_DIR/plugins/$PLUGIN_JAR (Strict Bismillah)"
fi

# 2. Texture pack -------------------------------------------------------------------------------
RES_DIR="$MC_DIR/islam-resources"
mkdir -p "$RES_DIR"; chmod 755 "$RES_DIR"
fetch "$RES_ZIP" "$RES_DIR/$RES_ZIP"; chmod 644 "$RES_DIR/$RES_ZIP"
SHA1="$(sha1sum "$RES_DIR/$RES_ZIP" | cut -d' ' -f1)"
URL=""
if [ "$MODE" = github ]; then
    URL="$RAW/$RES_ZIP"
elif command -v python3 >/dev/null && [ -d /run/systemd/system ]; then
    # no public host for the zip: serve it from this machine
    HOST="${1:-$(hostname -I 2>/dev/null | awk '{print $1}')}"
    cat > /etc/systemd/system/islam-respack.service <<EOF
[Unit]
Description=Serves the Islam Datapack texture pack to Minecraft players
After=network-online.target
[Service]
DynamicUser=yes
ExecStart=$(command -v python3) -m http.server $PORT --bind 0.0.0.0 --directory $RES_DIR
Restart=always
[Install]
WantedBy=multi-user.target
EOF
    systemctl daemon-reload; systemctl enable --now islam-respack.service >/dev/null 2>&1; systemctl restart islam-respack.service
    sleep 1; systemctl is-active --quiet islam-respack.service && URL="http://$HOST:$PORT/$RES_ZIP"
fi
CURRENT="$(prop resource-pack)"
if [ -z "$URL" ]; then
    warn "No way to host the texture pack here; players can add $RES_DIR/$RES_ZIP themselves."
elif [ -n "$CURRENT" ] && [[ "$CURRENT" != *IslamDatapack* ]]; then
    warn "server.properties already has a resource pack ($CURRENT), so I left it alone."
else
    cp "$PROPS" "$PROPS.bak-islam"
    setprop resource-pack "$URL"
    setprop resource-pack-sha1 "$SHA1"
    grep -qE '^require-resource-pack=' "$PROPS" || setprop require-resource-pack false
    say "Texture pack set: $URL  (backup: server.properties.bak-islam)"
fi

# 3. Restart ------------------------------------------------------------------------------------------
UNIT=""
for f in /etc/systemd/system/*.service /lib/systemd/system/*.service; do
    [ -f "$f" ] && grep -qE "^WorkingDirectory=$MC_DIR/?\$" "$f" && { UNIT="$(basename "$f")"; break; }
done
if [ -n "$UNIT" ]; then
    say "Restarting $UNIT ..."
    systemctl restart "$UNIT"
    say "Done. The Islam Datapack loads as the server starts. Players: right-click the Islam Guide, or /trigger islam set 1"
else
    say "Done. Now restart your Minecraft server (stop it, then start it). The pack has worldgen,"
    say "so it only loads at startup; '/reload' alone won't turn it on."
fi
exit 0
