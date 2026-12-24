import os

SLUGS = """mohamed-mounir-death-aswan
unicef-gaza-387-children-ceasefire-winter
starship-flight-16-ship-catch
musk-spacex-2-8b-trump-accounts
sherine-abdelwahab-8-songs-youtube-dispute
gta6-record-launch-stock-muted
egx30-record-turnover-quarter-august
ai-lab-equipment-270bn-biotech-value
nadella-ai-lowers-cyberattack-barrier
openai-codex-researcher-decisions
openai-eim1-agents-virtual-wedding
roblox-ftc-child-safety-lawsuit
gulf-ai-datacenters-water-energy-cost
ahli-nassr-super-cup-final-1976-record""".split()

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

open("/tmp/band-map.txt", "w", encoding="utf-8").write("\n".join(lines) + "\n")
print("map lines:", len(lines))
