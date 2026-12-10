#!/usr/bin/env python3
"""Generate responsive image variants and refresh the IMG_META block.

Run this after adding or replacing anything under bilder/:

    python3 scripts/gen_variants.py

It does three things:
  1. writes a downscaled copy of every image into bilder-800/ and bilder-1400/
     (mirroring the folder structure, never upscaling)
  2. records every original's pixel dimensions in img-manifest.json
  3. patches the IMG_META constant inside editor.html with that manifest

Afterwards run the publish step to regenerate index.html.

Existing variants are left alone. To force a rebuild, delete bilder-800/ and
bilder-1400/ first.
"""
import json
import os
import re
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = "bilder"
WIDTHS = [800, 1400]
QUALITY = "88"  # photography portfolio — quality over bytes
EXTS = (".jpg", ".jpeg", ".png")

os.chdir(ROOT)


def dimensions(path):
    out = subprocess.run(
        ["sips", "-g", "pixelWidth", "-g", "pixelHeight", path],
        capture_output=True, text=True,
    ).stdout
    w = h = None
    for line in out.splitlines():
        line = line.strip()
        if line.startswith("pixelWidth:"):
            w = int(line.split(":")[1])
        elif line.startswith("pixelHeight:"):
            h = int(line.split(":")[1])
    return w, h


originals = []
for dirpath, _dirs, files in os.walk(SRC):
    for fn in sorted(files):
        if fn.lower().endswith(EXTS) and not fn.startswith("."):
            originals.append(os.path.join(dirpath, fn))
originals.sort()

if not originals:
    sys.exit(f"! keine Bilder unter {SRC}/ gefunden")

manifest = {}
made = skipped = failed = 0

for i, rel in enumerate(originals, 1):
    w, h = dimensions(rel)
    if not w or not h:
        print(f"  ! Maße nicht lesbar: {rel}", file=sys.stderr)
        failed += 1
        continue
    manifest[rel] = [w, h]

    for target in WIDTHS:
        if target >= w:
            continue  # never upscale
        dest = os.path.join(f"{SRC}-{target}", os.path.relpath(rel, SRC))
        os.makedirs(os.path.dirname(dest), exist_ok=True)
        if os.path.exists(dest):
            skipped += 1
            continue
        r = subprocess.run(
            ["sips", "--resampleWidth", str(target),
             "-s", "format", "jpeg", "-s", "formatOptions", QUALITY,
             rel, "--out", dest],
            capture_output=True, text=True,
        )
        if r.returncode != 0 or not os.path.exists(dest):
            print(f"  ! fehlgeschlagen: {dest}\n    {r.stderr.strip()}", file=sys.stderr)
            failed += 1
        else:
            made += 1
    if i % 25 == 0:
        print(f"  … {i}/{len(originals)}")

with open("img-manifest.json", "w") as f:
    json.dump(manifest, f, separators=(",", ":"), sort_keys=True)

# --- patch IMG_META inside editor.html ---
compact = json.dumps(manifest, separators=(",", ":"), sort_keys=True)
with open("editor.html", encoding="utf-8") as f:
    src = f.read()
new_src, n = re.subn(r"const IMG_META = \{.*?\};\n",
                     f"const IMG_META = {compact};\n", src, count=1, flags=re.S)
if n != 1:
    sys.exit("! IMG_META-Block in editor.html nicht gefunden — bitte manuell prüfen")
if new_src != src:
    with open("editor.html", "w", encoding="utf-8") as f:
        f.write(new_src)
    print("IMG_META in editor.html aktualisiert")
else:
    print("IMG_META war schon aktuell")

print(f"\nOriginale: {len(originals)}  Varianten neu: {made}  "
      f"vorhanden: {skipped}  Fehler: {failed}")
print("Jetzt index.html neu veröffentlichen (publish-Schritt).")
