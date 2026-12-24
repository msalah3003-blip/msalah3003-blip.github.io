import glob
import json
import os

os.chdir("/workspace/ala")
lines = []

# engine + site files
for local, remote in [
    ("/tmp/repo_gen.py", "ala-ras-kol-daqiqa/gen.py"),
    ("site/app.js", "ala-ras-kol-daqiqa/app.js"),
    ("site/motion.js", "ala-ras-kol-daqiqa/motion.js"),
    ("site/style.css", "ala-ras-kol-daqiqa/style.css"),
]:
    lines.append("%s=%s" % (local, remote))

# every record that carries a plate, plus the one that got its photograph back
slugs = []
for p in sorted(glob.glob("src/editorial/*.json")):
    r = json.load(open(p, encoding="utf-8"))
    if (r.get("image") or {}).get("fallback") or r["slug"] == "mohamed-mounir-death-aswan":
        slugs.append(r["slug"])

for s in slugs:
    pairs = [
        ("src/editorial/%s.json" % s, "ala-ras-build/editorial/%s.json" % s),
        ("site/img/%s-1200.webp" % s, "ala-ras-kol-daqiqa/img/%s-1200.webp" % s),
        ("site/img/%s-800.webp" % s, "ala-ras-kol-daqiqa/img/%s-800.webp" % s),
        ("site/img/%s-400.webp" % s, "ala-ras-kol-daqiqa/img/%s-400.webp" % s),
        ("site/share/%s-card.jpg" % s, "ala-ras-kol-daqiqa/share/%s-card.jpg" % s),
        ("site/share/%s-story.jpg" % s, "ala-ras-kol-daqiqa/share/%s-story.jpg" % s),
        ("site/img/og/%s.jpg" % s, "ala-ras-kol-daqiqa/img/og/%s.jpg" % s),
    ]
    for local, remote in pairs:
        if os.path.exists(local):
            lines.append("%s=%s" % (local, remote))
        else:
            print("MISSING", local)

open("/tmp/motion-map.txt", "w", encoding="utf-8").write("\n".join(lines) + "\n")
print("records:", len(slugs), "map lines:", len(lines))
