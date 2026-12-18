#!/usr/bin/env python3
"""Builds the server installers from tools/install_template.sh:
  dist/install.sh                    downloads the packs from the GitHub repo (for `curl ... | sudo bash`)
  dist/install-islam-datapack.sh     self-contained: both zips embedded, works offline
"""
import base64, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from build import VERSION  # noqa: E402

DIST = ROOT / "dist"
REPO = "david112345/muslim"
BRANCH = "main"


def b64(path):
    data = base64.b64encode(path.read_bytes()).decode()
    return "\n".join(data[i:i + 76] for i in range(0, len(data), 76))


def main():
    t = (ROOT / "tools" / "install_template.sh").read_text().replace("__VERSION__", VERSION)
    zips = [f"IslamDatapack-{VERSION}-data.zip", f"IslamDatapack-{VERSION}-resources.zip",
            f"IslamDatapackChat-{VERSION}.jar"]
    gh = t.replace("__MODE__", "github").replace("__RAW__", f"https://raw.githubusercontent.com/{REPO}/{BRANCH}/dist")
    emb = t.replace("__MODE__", "embedded").replace("__RAW__", "")
    emb += "".join(f"__BEGIN_{z}__\n{b64(DIST / z)}\n__END_{z}__\n" for z in zips)
    for name, text in (("install.sh", gh), ("install-islam-datapack.sh", emb)):
        out = DIST / name
        out.write_text(text, newline="\n")
        out.chmod(0o755)
        print(f"wrote {out} ({out.stat().st_size // 1024} KB)")


if __name__ == "__main__":
    main()
