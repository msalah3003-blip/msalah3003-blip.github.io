#!/usr/bin/env python3
"""يفحص إن كل صفحة /go/sub/<slug>/ بتحوّل على القناة الصح.
السبب: ٣ صفحات اتولدت من قالب alaamaqar والاستبدال ما طابقش الهاندل
(@AlAamaqAR بحروف كبيرة)، فكانت بتحوّل المشترك على قناة تانية.
الفحص بيفشل (exit 1) عشان الغلطة ما تعديش تاني.
"""
import os
import sys

EXPECTED = {
    "alaamaqar": "youtube.com/@AlAamaqAR?sub_confirmation=1",
    "atlaswaterar": "youtube.com/@AtlasWaterAR?sub_confirmation=1",
    "cairo-online": "youtube.com/channel/UCLhKW7lh5FMIum6b0m42J3g?sub_confirmation=1",
    "die-welt-der-zukunft": "youtube.com/channel/UC8IczfO4iR8ExdMYZdBfz2A?sub_confirmation=1",
    "el-mundo-del-futuro": "youtube.com/channel/UCg4XKiWq6ejDjoOROp4GXEA?sub_confirmation=1",
    "gelecegin-dunyasi": "youtube.com/channel/UCho-X62KTMBjgv2keEHR2yg?sub_confirmation=1",
    "le-monde-du-futur": "youtube.com/channel/UCKvRK5kjgwOeOmotrvCTLWg?sub_confirmation=1",
    "lemazanansa": "youtube.com/@LemazaNansa?sub_confirmation=1",
    "loadlogicstudio": "youtube.com/@LoadLogicStudio?sub_confirmation=1",
    "mapevidencefiles": "youtube.com/@MapEvidenceFiles?sub_confirmation=1",
    "riyadhmovesar": "youtube.com/@RiyadhMovesAR?sub_confirmation=1",
    "sharhbebasata": "youtube.com/@SharhBebasata?sub_confirmation=1",
    "theworldexplainedar": "youtube.com/@TheWorldExplainedAr?sub_confirmation=1",
    "ulumbasitascience": "youtube.com/@UlumBasitaScience?sub_confirmation=1",
}


def main():
    bad = []
    for slug, want in sorted(EXPECTED.items()):
        path = os.path.join("go", "sub", slug, "index.html")
        if not os.path.exists(path):
            bad.append(slug); print("%-24s X missing page" % slug); continue
        body = open(path, encoding="utf-8", errors="replace").read()
        problems = []
        if want not in body: problems.append("wrong target")
        if "(alaamaq)" in body: problems.append("template artifact")
        if problems:
            bad.append(slug); print("%-24s X %s" % (slug, " / ".join(problems)))
        else:
            print("%-24s OK" % slug)
    print("\n%d/%d correct" % (len(EXPECTED) - len(bad), len(EXPECTED)))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
