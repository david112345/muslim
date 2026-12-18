#!/bin/bash
# Compiles the companion Paper plugin -> ../dist/IslamDatapackChat-<version>.jar
# usage: build_plugin.sh <folder of Paper's bundled library jars> (from paper.jar's META-INF/libraries)
set -euo pipefail
cd "$(dirname "$0")"
LIBS="$1"
VERSION="$(python3 -c 'import sys; sys.path.insert(0, ".."); from build import VERSION; print(VERSION)')"
JAVAC=/usr/lib/jvm/java-25-openjdk-amd64/bin/javac
JAR=/usr/lib/jvm/java-25-openjdk-amd64/bin/jar
rm -rf out && mkdir -p out
"$JAVAC" --release 25 -nowarn -cp "$(find "$LIBS" -name '*.jar' | tr '\n' ':')" -d out $(find src -name '*.java')
sed "s/__VERSION__/$VERSION/" plugin.yml > out/plugin.yml
mkdir -p ../dist && rm -f ../dist/IslamDatapackChat-*.jar
"$JAR" --create --file "../dist/IslamDatapackChat-$VERSION.jar" -C out .
rm -rf out
echo "built dist/IslamDatapackChat-$VERSION.jar"
