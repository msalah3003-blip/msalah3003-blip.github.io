import os

SLUGS = ["mohamed-mounir-death-aswan", "starship-flight-16-ship-catch",
         "sherine-abdelwahab-8-songs-youtube-dispute"]
lines = []
for s in SLUGS:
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
        if not os.path.exists(local):
            print("MISSING", local)
            continue
        lines.append("%s=%s" % (local, remote))
open("/tmp/repick-map2.txt", "w", encoding="utf-8").write("\n".join(lines) + "\n")
print("map lines:", len(lines))
