#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""space_system.py — نظام تقييم الفراغات كوحدة شغالة.

أربع طبقات فوق بعض، كلها من نفس المرجع:
  1) التصنيف الوظيفي (13 فئة) — حقل إلزامي لكل فراغ.
  2) تدرّج الخصوصية (6 درجات رقمية) + فحص الفرق بين المتجاورين.
  3) مصفوفة التجاور — مربع كامل N×N لكل المشروع.
  4) كارت الـ20 بند لكل فراغ، وكل بند ليه حالة: محسوب / افتراضي / ناقص.

والحفظ: `save_project` بيرفض أي مشروع فيه مانع (blocker).
"""
import json
import math, os, re, sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = HERE if os.path.exists(os.path.join(HERE, "privacy.json")) else os.path.dirname(HERE)

TOUCH = 0.30


def area_of(rects):
    return round(sum((r[2] - r[0]) * (r[3] - r[1]) for r in rects), 3)


def centroid(rects):
    tot = sum((r[2] - r[0]) * (r[3] - r[1]) for r in rects)
    cx = sum((r[2] - r[0]) * (r[3] - r[1]) * (r[0] + r[2]) / 2 for r in rects) / tot
    cy = sum((r[2] - r[0]) * (r[3] - r[1]) * (r[1] + r[3]) / 2 for r in rects) / tot
    return (round(cx, 2), round(cy, 2))


def wall_footprint(w):
    h = w["t"] / 2.0
    if abs(w["y1"] - w["y0"]) < 1e-9:
        return (min(w["x0"], w["x1"]) - h, w["y0"] - h, max(w["x0"], w["x1"]) + h, w["y0"] + h)
    return (w["x0"] - h, min(w["y0"], w["y1"]) - h, w["x0"] + h, max(w["y0"], w["y1"]) + h)


def net_area(space, walls):
    gross = area_of(space["rects"])
    if not walls:
        return gross, 0.0
    fps = [wall_footprint(w) for w in walls]
    cut = 0.0
    for r in space["rects"]:
        for (fx0, fy0, fx1, fy1) in fps:
            w = min(r[2], fx1) - max(r[0], fx0)
            h = min(r[3], fy1) - max(r[1], fy0)
            if w > 0 and h > 0:
                cut += w * h
    return round(gross - cut, 3), round(cut, 3)


def facing_gap(ra, rb, tol=TOUCH):
    """أقصر مسافة بين مستطيلين بيتقابلوا على محور واحد. None = مش متجاورين."""
    best = None
    for a in ra:
        for b in rb:
            dx = max(b[0] - a[2], a[0] - b[2], 0.0)
            dy = max(b[1] - a[3], a[1] - b[3], 0.0)
            if dx > 0 and dy > 0:
                continue
            g = max(dx, dy)
            if g <= tol and (best is None or g < best):
                best = g
    return best


def pair_gap(ra, rb):
    best = 1e9
    for a in ra:
        for b in rb:
            dx = max(b[0] - a[2], a[0] - b[2], 0.0)
            dy = max(b[1] - a[3], a[1] - b[3], 0.0)
            best = min(best, math.hypot(dx, dy))
    return best

CATS = {1: "الفراغات العامة", 2: "الفراغات شبه العامة", 3: "الفراغات الخاصة",
        4: "الفراغات الخدمية", 5: "فراغات الحركة والانتقال", 6: "الفراغات الترفيهية",
        7: "الفراغات الثقافية والتعليمية", 8: "الفراغات الصحية والطبية",
        9: "الفراغات التجارية", 10: "الفراغات الإدارية", 11: "الفراغات الدينية والروحانية",
        12: "الفراغات الصناعية والإنتاجية", 13: "الفراغات الخارجية"}

VERDICT_AR = {"required": "مطلوب", "preferred": "مفضّل", "neutral": "مسموح",
              "forbidden": "ممنوع", "forbidden_door": "ممنوع"}


# ------------------------------------------------------------------ أسماء الحقول
# أسماء بديلة مقبولة. الحقل اللي بييجي باسم مختلف **ما بيتبلعش**: بيتقرا، وبيتسمّى في
# التقرير: «الحقل X موجود باسم Y — المطلوب X». الفرق بين «المسقط مش فيه ظل» و
# «إحنا مش لاقيين الاسم» هو الفرق بين قرار هندسي غلط ورسالة خطأ.
WINDOW_ALIASES = {
    "side": ["facade", "orientation", "wall_side"],
    "sill": ["sill_level", "sill_height", "sill_m", "sill_level_m"],
    "shading_depth_m": ["shading_depth", "shade_depth", "shade_depth_m",
                        "overhang_depth", "shading_depth_level", "shading_depth_m2"],
    "space": ["room", "space_id", "room_id"],
    "h": ["height", "height_m", "h_m"],
    "w": ["width", "width_m", "w_m"],
}
SPACE_ALIASES = {
    "roof_opening_m2": ["roof_opening", "roof_opening_area", "roof_opening_m",
                        "roof_opening_area_m2"],
}


def _num(v):
    """رقم من قيمة ممكن تكون نص فيها وحدة، أو «NOT DRAWN». (value, readable)"""
    if v is None:
        return None, False
    if isinstance(v, bool):
        return None, False
    if isinstance(v, (int, float)):
        return float(v), True
    if isinstance(v, str):
        t = v.strip()
        if t.upper() in ("", "NOT DRAWN", "N/A", "-", "—", "TBD", "NONE"):
            return None, False
        m = re.match(r"^[-+]?\d+(?:\.\d+)?", t)
        if m:
            return float(m.group(0)), True
    return None, False


def normalize_plan(project):
    """يرجّع (نسخة بأسماء موحّدة، قائمة الأسماء البديلة اللي اتقرأت)."""
    proj = json.loads(json.dumps(project))     # نسخة مستقلة
    used = []

    def fix(items, aliases, scope):
        if not isinstance(items, list):
            return
        for it in items:
            if not isinstance(it, dict):
                continue
            for canon, alts in aliases.items():
                if it.get(canon) is not None:
                    continue
                for a in alts:
                    if it.get(a) is not None:
                        it[canon] = it[a]
                        used.append({"scope": scope, "canonical": canon, "found_as": a})
                        break

    fix(proj.get("windows"), WINDOW_ALIASES, "windows")
    fix(proj.get("spaces"), SPACE_ALIASES, "spaces")
    for f in proj.get("floors") or []:
        fix(f.get("windows"), WINDOW_ALIASES, "floors[].windows")
        fix(f.get("spaces"), SPACE_ALIASES, "floors[].spaces")

    env = proj.get("envelope")
    if isinstance(env, dict) and proj.get("construction") is None and env.get("construction") is not None:
        proj["construction"] = env["construction"]
        used.append({"scope": "envelope", "canonical": "construction", "found_as": "envelope.construction"})
    if proj.get("height_clear") is None:
        for a in ("clear_height", "clear_height_m", "floor_height_clear"):
            if proj.get(a) is not None:
                proj["height_clear"] = proj[a]
                used.append({"scope": "project", "canonical": "height_clear", "found_as": a})
                break

    # تجميع التكرارات
    agg, order = {}, []
    for u in used:
        k = (u["scope"], u["canonical"], u["found_as"])
        if k not in agg:
            agg[k] = dict(u, count=0)
            order.append(k)
        agg[k]["count"] += 1
    return proj, [agg[k] for k in order]


def _drawn(v):
    """هل القيمة دي مرسومة فعلًا؟ «NOT DRAWN» مش قيمة."""
    if v is None:
        return False
    if isinstance(v, str):
        return v.strip().upper() not in ("", "NOT DRAWN", "N/A", "-", "—", "TBD")
    if isinstance(v, (list, dict, tuple)):
        return len(v) > 0
    return True


def _construction(project):
    """التركيب ممكن يكون في جذر الملف، أو تحت envelope، أو envelope نفسه قايمة.
    (envelope في مشاريع تانية قايمة أسطح، فلازم نتعامل مع الشكلين.)"""
    c = project.get("construction")
    if isinstance(c, dict) and c:
        return c
    env = project.get("envelope")
    if isinstance(env, dict):
        c = env.get("construction")
        if isinstance(c, dict) and c:
            return c
    elif isinstance(env, list):
        for item in env:
            if isinstance(item, dict) and isinstance(item.get("construction"), dict):
                return item["construction"]
    return {}


def _u_values(c):
    out = {}
    for k in ("wall_ext", "wall_int", "roof"):
        part = c.get(k) or {}
        if isinstance(part, dict):
            out[k] = {"u": _drawn(part.get("u_value_w_m2k")), "layers": _drawn(part.get("layers"))}
    return out



def _clear_height(project):
    """(الارتفاع الصافي, مصدره). مسجّل → من المسقط. مش مسجّل بس فيه منسوبين → محسوب
    من فرق المنسوبين ناقص سماكة السقف. مفيش حاجة → مفترض، والافتراض بيتقال."""
    if project.get("height_clear"):
        return float(project["height_clear"]), "من المسقط"
    lv = project.get("levels")
    if isinstance(lv, list) and len(lv) >= 2:
        try:
            diff = float(lv[1]) - float(lv[0])
        except (TypeError, ValueError):
            diff = None
        if diff and diff > 2.0:
            slab = 0.0
            walls = project.get("walls") or []
            ts = [float(w.get("t") or 0) for w in walls if w.get("kind") == "ext"]
            if ts:
                slab = max(ts)
            if not slab:
                slab = 0.25
            clear = round(diff - slab, 2)
            return clear, ("محسوب من فرق المنسوبين %.2f م ناقص سماكة السقف %.2f م "
                           "— الارتفاع الصافي نفسه مش مسجّل" % (diff, slab))
    return 3.20, "مفترض 3.20 — لا منسوبين ولا ارتفاع صافي مسجّلين"


def load(name, base=ROOT):
    with open(os.path.join(base, name), encoding="utf-8") as f:
        return json.load(f)


class SaveBlocked(Exception):
    pass


class SpaceSystem:
    def __init__(self, root=ROOT):
        self.root = root
        self.taxonomy = load("taxonomy.json", root)
        self.privacy = load("privacy.json", root)
        self.adjacency = load("adjacency.json", root)
        self.daylight = load("daylight.json", root)
        self.program = load("program.villa-residential.json", root)
        self.passive = load("passive.json", root)
        self.site = load("site.json", root)
        if os.path.exists(os.path.join(root, "site-data.json")):
            self.site = load("site-data.json", root)
        self.pairs = {}
        for p in self.adjacency["pairs"]:
            k = tuple(sorted((p["a"], p["b"])))
            self.pairs[k] = p
        for p in self.adjacency.get("preferred", []):
            k = tuple(sorted((p["a"], p["b"])))
            self.pairs.setdefault(k, dict(p, verdict="preferred"))

    # ------------------------------------------------------------ أدوات
    def _spaces(self, project):
        out = {}
        for s in project["spaces"]:
            d = dict(s)
            t = self.privacy["space_types"].get(s["type"], {})
            d["net"] = area_of(s["rects"]) if not project.get("walls") else \
                net_area(s, project["walls"])[0]
            d["centroid"] = centroid(s["rects"])
            d["_type_degree"] = t.get("degree")
            d["_circulation"] = t.get("circulation", False)
            out[s["id"]] = d
        return out

    def _door_between(self, project, a, b):
        for d in project["doors"]:
            if {d["a"], d["b"]} == {a, b}:
                return d
        return None

    def _cell(self, project, A, B):
        if A["id"] == B["id"]:
            return {"verdict": "—", "verdict_ar": "—", "contact": "self", "gap_m": 0.0,
                    "door": None, "violation": False}
        fg = facing_gap(A["rects"], B["rects"])
        contact = "none" if fg is None else ("wall" if fg > 0.02 else "wall")
        gap = fg if fg is not None else pair_gap(A["rects"], B["rects"])
        door = self._door_between(project, A["id"], B["id"])
        rule = self.pairs.get(tuple(sorted((A["type"], B["type"]))))
        verdict = rule["verdict"] if rule else "neutral"
        viol = False
        if fg is not None:
            if verdict == "forbidden":
                viol = True
            elif verdict == "forbidden_door" and door:
                viol = True
        return {"verdict": verdict, "verdict_ar": VERDICT_AR.get(verdict, "مسموح"),
                "contact": "door" if door else ("wall" if fg is not None else "none"),
                "gap_m": round(gap, 2), "door": door["code"] if door else None,
                "violation": viol, "reason": rule["reason"] if rule else ""}

    # ------------------------------------------------------------ الفحص
    def validate(self, project, privacy_scope="room"):
        project, field_aliases = normalize_plan(project)
        """privacy_scope: "all" = أي فراغين متجاورين (المواصفة بالحرف)
                          "room" = الفراغات الوظيفية بس، والحركة-لحركة تعتبر بوابة مش قفزة"""
        blockers, warnings = [], []
        missing = [k for k in ("spaces", "doors") if k not in project]
        if missing:
            raise ValueError("المشروع ناقص حقول إلزامية: %s — شوف project/TEMPLATE.json" % "، ".join(missing))
        for s in project["spaces"]:
            if "rects" not in s or not s["rects"]:
                raise ValueError("الفراغ %s مفيهوش rects — لازم [[x0,y0,x1,y1]]" % s.get("id", "?"))
            if "type" not in s:
                raise ValueError("الفراغ %s مفيهوش type (نوع الفراغ من privacy.json)" % s.get("id", "?"))
        sp = self._spaces(project)

        # 1) التصنيف الإلزامي
        for s in project["spaces"]:
            cat = s.get("category")
            if cat not in CATS:
                blockers.append({"code": "CLASS_MISSING", "space": s["name_ar"], "space_id": s["id"],
                                 "msg": "الفراغ من غير تصنيف وظيفي (13 فئة). التصنيف حقل إلزامي.",
                                 "rule": "تصنيف محمد — أولاً"})
        # 2) درجة الخصوصية رقمية
        for s in project["spaces"]:
            d = s.get("privacy")
            if not isinstance(d, int) or not 1 <= d <= 6:
                blockers.append({"code": "PRIV_MISSING", "space": s["name_ar"], "space_id": s["id"],
                                 "msg": "الفراغ من غير درجة خصوصية رقمية (1–6).",
                                 "rule": "تصنيف محمد — ثالثاً"})
        # 3) تحذير التدرّج: أي فراغين متجاورين فرقهم أكثر من درجة
        ids = sorted(sp)
        for i in range(len(ids)):
            for j in range(i + 1, len(ids)):
                A, B = sp[ids[i]], sp[ids[j]]
                fg = facing_gap(A["rects"], B["rects"])
                if fg is None:
                    continue
                dA, dB = A.get("privacy"), B.get("privacy")
                if privacy_scope == "room" and A["_circulation"] and B["_circulation"]:
                    continue
                exempt = set(self.privacy.get("exempt_from_step") or [])
                if exempt and (A["type"] in exempt or B["type"] in exempt):
                    continue
                if isinstance(dA, int) and isinstance(dB, int) and abs(dA - dB) > 1:
                    warnings.append({"code": "PRIV_STEP", "a": A["name_ar"], "b": B["name_ar"],
                                     "degrees": [dA, dB], "gap_m": round(fg, 2),
                                     "msg": "%s (درجة %d) و%s (درجة %d) متجاورين بفرق %d درجات." % (
                                         A["name_ar"], dA, B["name_ar"], dB, abs(dA - dB)),
                                     "rule": "تدرّج الخصوصية — فرق أكثر من درجة"})

        # 4) مصفوفة التجاور الكاملة + المخالفات
        order = sorted(sp)
        matrix = {"spaces": [{"id": s, "name": sp[s]["name_ar"], "category": sp[s].get("category")}
                             for s in order],
                  "cells": [[self._cell(project, sp[a], sp[b]) for b in order] for a in order]}
        for i, a in enumerate(order):
            for j, b in enumerate(order):
                if i >= j:
                    continue
                cell = matrix["cells"][i][j]
                if cell["violation"]:
                    blockers.append({"code": "ADJ_FORBIDDEN", "a": sp[a]["name_ar"], "b": sp[b]["name_ar"],
                                     "gap_m": cell["gap_m"], "door": cell["door"],
                                     "msg": "%s ↔ %s — %s (المسافة %.2f م%s)" % (
                                         sp[a]["name_ar"], sp[b]["name_ar"], cell["verdict_ar"],
                                         cell["gap_m"], "، باب " + cell["door"] if cell["door"] else ""),
                                     "reason": cell.get("reason", ""), "rule": "مصفوفة التجاور"})
                elif cell["verdict"] == "required" and cell["contact"] == "none":
                    warnings.append({"code": "ADJ_REQUIRED_MISSING", "a": sp[a]["name_ar"],
                                     "b": sp[b]["name_ar"], "gap_m": cell["gap_m"],
                                     "msg": "%s و%s مطلوب يتجاوروا — المسافة %.2f م" % (
                                         sp[a]["name_ar"], sp[b]["name_ar"], cell["gap_m"]),
                                     "rule": "مصفوفة التجاور"})

        # 5) الكود: إضاءة + عروض أبواب
        per_win = {}
        for w in project.get("windows", []):
            per_win[w["space"]] = per_win.get(w["space"], 0.0) + w["area"]
        day = []
        for sid, s in sp.items():
            t = s["type"]
            if t in self.daylight["exempt_types"]:
                continue
            band = "habitable" if t in self.daylight["habitable_types"] else "service"
            need = max(self.daylight["rates"][band] * s["net"], self.daylight["min_area_m2"][band])
            have = per_win.get(sid, 0.0)
            if have + 1e-9 < need:
                cause = "missing" if have <= 1e-9 else "undersized"
                day.append({"space": s["name_ar"], "space_id": sid, "cause": cause,
                            "cause_ar": "الفتحة مش موجودة" if cause == "missing" else "الفتحة أصغر من المطلوب",
                            "have_m2": round(have, 2), "need_m2": round(need, 2)})
                blockers.append({"code": "DAYLIGHT-93", "space": s["name_ar"],
                                 "msg": "%s — %s: %.2f م² والمطلوب %.2f م²" % (
                                     s["name_ar"], day[-1]["cause_ar"], have, need),
                                 "rule": "قانون البناء الموحد 119/2008 م.93"})
        DOOR_MIN = {"kitchen": 0.70, "bath": 0.70, "guest_wc": 0.70, "service": 0.70, "store": 0.70,
                    "living": 0.80, "dining": 0.80, "reception": 0.80, "bedroom": 0.80,
                    "guest_bed": 0.80, "family_hall": 0.80, "bedroom_ground": 0.80,
                    "wardrobe": 0.70}
        doors_bad = []
        for d in project["doors"]:
            if d["a"] == "OUT" or d["b"] == "OUT":
                continue
            need = max(DOOR_MIN.get(sp[d["a"]]["type"], 0.0), DOOR_MIN.get(sp[d["b"]]["type"], 0.0))
            if need and d["width"] + 1e-9 < need:
                doors_bad.append({"door": d["code"], "width": d["width"], "need": need})
                blockers.append({"code": "DOOR-93B", "door": d["code"],
                                 "msg": "باب %s عرض %.2f م والمطلوب %.2f م" % (d["code"], d["width"], need),
                                 "rule": "قانون البناء الموحد 119/2008 م.93/ب"})

        # 6) البرنامج الوظيفي
        have_types = {s["type"] for s in project["spaces"]}
        missing_prog = []
        for item in self.program["required"]:
            alts = [item["type"]] + item.get("alt", [])
            if not any(t in have_types for t in alts):
                missing_prog.append(item)
                warnings.append({"code": "PROG_MISSING", "item": item["ar"],
                                 "msg": "البرنامج المرجعي بيطلب %s — مش موجود" % item["ar"],
                                 "rule": "البرنامج المرجعي (مقترح، مش معتمد)"})

        # 6.5) الفحص السلبي (المناخ والمكان)
        pas = self.passive_checks(project)
        for f in pas["findings"]:
            item = {"code": f["code"], "space": f.get("space", "—"), "msg": f["msg"],
                    "rule": f.get("rule", ""), "metric": f.get("metric"),
                    "value": f.get("value"), "limit": f.get("limit"),
                    "alternative": f.get("alternative", "")}
            (blockers if f["severity"] == "blocker" else warnings).append(item)

        # 7) الكروت
        cards = [self.card(project, sp[sid], sp, matrix, order.index(sid)) for sid in order]
        missing_fields = sum(1 for c in cards for f in c["fields"] if f["status"] == "missing")

        return {
            "project_id": project["project_id"],
            "project_name": project["name_ar"],
            "can_save": len(blockers) == 0,
            "counts": {"blockers": len(blockers), "warnings": len(warnings),
                       "spaces": len(sp), "cards_missing_fields": missing_fields,
                       "adjacency_violations": sum(1 for b in blockers if b["code"] == "ADJ_FORBIDDEN"),
                       "privacy_steps": sum(1 for w in warnings if w["code"] == "PRIV_STEP"),
                       "daylight": len(day), "doors": len(doors_bad),
                       "passive_blockers": sum(1 for f in pas["findings"] if f["severity"] == "blocker"),
                       "passive_warnings": sum(1 for f in pas["findings"] if f["severity"] == "warning"),
                       "passive_not_computed": len(pas["not_computed"]),
                       "site": pas["site"]["status"]},
            "blockers": blockers, "warnings": warnings,
            "matrix": matrix, "cards": cards, "daylight": day, "doors_bad": doors_bad,
            "passive": pas,
            "field_aliases": field_aliases,
            "missing_program": [m["ar"] for m in missing_prog],
        }

    # ------------------------------------------------------------ الموقع والمناخ
    def _site_values(self, site=None):
        site = site if site is not None else self.site
        return site.get("values") or {}

    @staticmethod
    def _sv(path, values):
        cur = values
        for part in path.split("."):
            if not isinstance(cur, dict):
                return None
            cur = cur.get(part)
        return cur

    def site_status(self, site=None):
        v = self._site_values(site)
        city = self._sv("location.city", v)
        lat = self._sv("location.lat", v)
        north = self._sv("orientation.true_north_deg", v)
        ok = bool(city) and lat is not None
        return {"status": "محدد" if ok else "الموقع مش محدد", "location_defined": ok,
                "city": city, "lat": lat, "true_north_deg": north,
                "values_filled": sum(1 for _ in v)}

    # ------------------------------------------------------------ الفحص السلبي
    def passive_checks(self, project, site=None):
        """كل قاعدة في passive.json: تمر / مخالفة / مش محسوبة بسبب مدخل ناقص."""
        sp = self._spaces(project)
        vals = self._site_values(site)
        st = self.site_status(site)
        wins = project.get("windows") or []
        total = round(sum(x["net"] for x in sp.values()), 2)
        findings, not_computed, metrics = [], [], {}
        order = sorted(sp)
        rules = {r["id"]: r for r in self.passive["rules"]}

        if not st["location_defined"]:
            not_computed.append({"rule": "SITE", "code": "PASSIVE-SITE-UNDEFINED",
                                 "msg": "الموقع مش محدد — كل فحص مناخي متوقف لحد ما المدينة وخط العرض يوصلوا",
                                 "missing": "site.location.city · site.location.lat"})

        # ---------- نسبة الزجاج لكل واجهة (هندسي، بيشتغل من غير مناخ)
        per = {k: 0.0 for k in ("N", "E", "S", "W")}
        for w in wins:
            if w.get("side") in per:
                per[w["side"]] += float(w.get("area") or 0)
        limits = rules["PASSIVE-WWR"]["check"]["limits_pct"]
        metrics["wwr"] = {}
        for k in ("N", "E", "S", "W"):
            pct = round(100 * per[k] / total, 2) if total else 0.0
            metrics["wwr"][k] = {"area_m2": round(per[k], 2), "pct": pct, "limit_pct": limits[k]}
            if pct > limits[k]:
                findings.append({"code": "PASSIVE-WWR", "severity": "blocker", "space": "—",
                                 "facade": k,
                                 "msg": "زجاج الواجهة %s %.2f م² = %.1f%% من الأرضية (الحد %d%%)" % (
                                     k, per[k], pct, limits[k]),
                                 "metric": "glazing_ratio_pct", "value": pct, "limit": limits[k],
                                 "rule": "نسبة الزجاج لكل واجهة",
                                 "alternative": rules["PASSIVE-WWR"]["alternative"]})

        # ---------- حماية غربية
        # المانع بيرتفع في حالتين بس: (أ) مفيش أي حقل عمق تظليل على الفتحات الغربية،
        # (ب) الحقل موجود بس قيمته مش مقروءة. لو العمق مرسوم، الكفاية بتروح لـPASSIVE-SHADE
        # (ومحتاجة خط العرض) — مفيش داعي لتكرار نفس الحقيقة في مكانين.
        west = round(per["W"], 2)
        metrics["west_glazing_m2"] = west
        west_wins = [w for w in wins if w.get("side") == "W"]
        west_have_field = [w for w in west_wins if w.get("shading_depth_m") is not None]
        west_readable = [w for w in west_wins if _num(w.get("shading_depth_m"))[1]]
        metrics["west_protection"] = {
            "windows": len(west_wins),
            "field_present": len(west_have_field),
            "readable": len(west_readable),
            "depths_m": sorted({_num(w.get("shading_depth_m"))[0] for w in west_readable}),
            "sufficiency": ("مش محسوبة — محتاجة خط العرض" if west_readable
                            else ("الحقل موجود بس القيمة مش مقروءة" if west_have_field
                                  else "مفيش حقل عمق تظليل على الفتحات الغربية")),
        }
        if west > 0 and west_have_field and not west_readable:
            not_computed.append({"rule": "PASSIVE-WEST-PROTECT", "code": "PASSIVE-WEST-PROTECT-UNREADABLE",
                                 "msg": "تظليل غير مقروء — في حقل عمق تظليل على الفتحات الغربية بس القيمة مش رقم",
                                 "missing": "windows[].shading_depth_m (رقم بالمتر)"})
        elif west > 0 and not west_have_field:
            findings.append({"code": "PASSIVE-WEST-PROTECT", "severity": "blocker", "space": "—",
                             "msg": "زجاج غربي %.2f م² بدون أي تظليل مسجّل في المسقط" % west,
                             "metric": "west_glazing_m2", "value": west, "limit": 0,
                             "rule": "حماية غربية",
                             "alternative": rules["PASSIVE-WEST-PROTECT"]["alternative"]})

        # ---------- تهوية متقاطعة
        targets = set(rules["PASSIVE-CROSSVENT"]["targets"])
        wind = self._sv("seasonal.dominant_wind_summer_deg", vals)
        if wind is None:
            wind = self._sv("climate.dominant_wind_summer_deg", vals)
        if wind is not None:
            metrics["wind_summer_deg"] = wind
        cross = []
        for sid, x in sp.items():
            if x["type"] not in targets:
                continue
            sides = {w.get("side") for w in wins
                     if w.get("space") == sid and w.get("side") in ("N", "E", "S", "W", "LT")}
            cross.append({"space": x["name_ar"], "facades": sorted(sides), "count": len(sides)})
            if len(sides) < 2:
                findings.append({"code": "PASSIVE-CROSSVENT", "severity": "warning",
                                 "space": x["name_ar"],
                                 "msg": "%s: فتحات على %d واجهة بس — مفيش تهوية متقاطعة ممكنة" % (
                                     x["name_ar"], len(sides)),
                                 "metric": "distinct_facades", "value": len(sides), "limit": 2,
                                 "rule": "تهوية متقاطعة",
                                 "alternative": rules["PASSIVE-CROSSVENT"]["alternative"]})
        metrics["cross_ventilation"] = cross
        if wind is None:
            not_computed.append({"rule": "PASSIVE-CROSSVENT", "code": "PASSIVE-CROSSVENT-WIND",
                                 "msg": "اتجاه الرياح السائدة مش محسوب — الفحص اتم على عدد الواجهات بس",
                                 "missing": "site.seasonal.dominant_wind_summer_deg"})

        # ---------- المنور
        roof = [w for w in wins if w.get("side") == "ROOF"]
        well_spaces = [s for s in sp.values() if s.get("type") == "outdoor"]
        declared = {}
        for sid, x in sp.items():
            a, ok = _num(x.get("roof_opening_m2"))
            if ok:
                declared[sid] = a
        metrics["declared_roof_openings"] = [
            {"space": sp[sid]["name_ar"], "opening_m2": a, "space_m2": sp[sid]["net"],
             "pct": round(100 * a / sp[sid]["net"], 2) if sp[sid]["net"] else 0}
            for sid, a in declared.items()]
        metrics["roof_openings"] = []
        for w in roof:
            x = sp.get(w.get("space"))
            if not x:
                continue
            ratio = round(100 * float(w["area"]) / x["net"], 2) if x["net"] else 0
            metrics["roof_openings"].append({"space": x["name_ar"], "area_m2": w["area"], "pct": ratio})
            if ratio < 5:
                findings.append({"code": "PASSIVE-LIGHTWELL", "severity": "warning",
                                 "space": x["name_ar"],
                                 "msg": "%s: منور %.2f م² = %.1f%% من الأرضية (الحد 5%%)" % (
                                     x["name_ar"], w["area"], ratio),
                                 "metric": "roof_opening_pct", "value": ratio, "limit": 5,
                                 "rule": "المنور والفناء", "alternative": rules["PASSIVE-LIGHTWELL"]["alternative"]})

        # ---------- التظليل: المطلوب بيتاخد من shading_required_m المسجّل على الفتحة.
        # مفيش معادلة بتخمّن المطلوب من خط العرض هنا — المطلوب بيتحسب في
        # system/shading_requirements.py (منحنى عمق/حجب على طاقة اليوم كله).
        stored = {w.get("code") or w.get("id"): _num(w.get("shading_required_m"))[0]
                  for w in wins if w.get("shading_required_m") is not None}
        metrics["shade_targets_stored"] = len(stored)
        drawn = [w for w in wins if _num(w.get("shading_depth_m"))[1]]
        compared = 0
        for w in wins:
            sd_v, sd_ok = _num(w.get("shading_depth_m"))
            need = stored.get(w.get("code") or w.get("id"))
            if not sd_ok or need is None:
                continue
            compared += 1
            if need >= 0.30 and sd_v + 1e-9 < need:
                x = sp.get(w.get("space"), {})
                findings.append({"code": "PASSIVE-SHADE", "severity": "blocker",
                                 "space": x.get("name_ar", w.get("space")),
                                 "msg": "%s: بروز مرسوم %.2f م والمطلوب %.2f م لواجهة %s" % (
                                     x.get("name_ar", w.get("space")), sd_v, need, w.get("side")),
                                 "metric": "shade_projection_m", "value": sd_v, "limit": need,
                                 "rule": "تظليل حسب زاوية الشمس",
                                 "alternative": rules["PASSIVE-SHADE"]["alternative"]})
        metrics["shade_compared_windows"] = compared

        # ---------- الهروب الحراري: مدخل سفلي + مخرج علوي (أو مسار ليه)
        has_sill = any(w.get("sill") is not None for w in wins)
        clear, clear_src = _clear_height(project)
        high_min_top = round(clear - 0.60, 2)
        transfers = project.get("transfers") or []
        metrics["stack"] = []
        metrics["stack_criterion"] = {
            "high_opening": "أعلى الفتحة >= %.2f م (آخر 0.60 م من السقف)" % high_min_top,
            "low_opening": "عتبة الفتحة <= 1.20 م",
            "tall_opening": "فتحة واحدة: عتبة <= 1.20 وأعلاها >= %.2f وارتفاعها >= 1.40 م" % high_min_top,
            "transfer": "فتحة نقل علوية (sill >= 1.40 · head >= %.2f) لفراغ عنده مخرج علوي أو منور" % high_min_top,
            "clear_height_m": clear,
            "clear_height_source": clear_src}

        def _top(w):
            s, ok1 = _num(w.get("sill"))
            h, ok2 = _num(w.get("h"))
            return (s + h) if (ok1 and ok2) else None

        def outlets_of(sid, depth=0, seen=None):
            """مخارج الفراغ: فتحة عليا، فتحة طويلة، منور مفتوح، أو مسار نقل
            (لحد خطوتين: فراغ → كوريدور → منور، أو فراغ → فراغ عنده مخرج)."""
            seen = set() if seen is None else seen
            out = {"high": 0, "tall": 0, "transfer": 0, "well": False}
            if sid in seen:
                return out
            seen = seen | {sid}
            x = sp.get(sid)
            if x and x.get("type") == "outdoor":
                out["well"] = True
                return out
            for w in wins:
                if w.get("space") != sid:
                    continue
                s, ok1 = _num(w.get("sill"))
                t = _top(w)
                if not ok1 or t is None:
                    continue
                if t >= high_min_top and s >= 1.40:
                    out["high"] += 1
                elif t >= high_min_top and s <= 1.20 and (t - s) >= 1.40:
                    out["tall"] += 1
            if depth < 2:
                for tr in transfers:
                    if tr.get("from") != sid and tr.get("to") != sid:
                        continue
                    s, ok1 = _num(tr.get("sill"))
                    hd, ok2 = _num(tr.get("head"))
                    if not (ok1 and ok2) or hd < high_min_top or s < 1.40:
                        continue
                    other = tr.get("to") if tr.get("from") == sid else tr.get("from")
                    o2 = outlets_of(other, depth + 1, seen)
                    if o2["high"] or o2["tall"] or o2["well"] or o2["transfer"]:
                        out["transfer"] += 1
            return out

        if has_sill:
            for sid in order:
                x = sp[sid]
                if x.get("type") not in rules["PASSIVE-STACK"]["targets"]:
                    continue
                ws = [w for w in wins if w.get("space") == sid and w.get("sill") is not None]
                if not ws and not transfers:
                    continue
                low = [w for w in ws if (_num(w.get("sill"))[0] is not None
                                         and _num(w.get("sill"))[0] <= 1.20)]
                low += [tr for tr in transfers
                        if sid in (tr.get("from"), tr.get("to"))
                        and _num(tr.get("sill"))[1] and _num(tr.get("sill"))[0] <= 1.20]
                o = outlets_of(sid)
                mode = ("pair" if (low and o["high"]) else
                        "tall" if o["tall"] else
                        "path" if (low and o["transfer"]) else "none")
                metrics["stack"].append({"space": x["name_ar"], "low": len(low),
                                         "high": o["high"], "tall": o["tall"],
                                         "transfer": o["transfer"], "well": o["well"],
                                         "mode": mode})
                if mode == "none":
                    miss = []
                    if not low:
                        miss.append("مفيش فتحة سفلية")
                    if not (o["high"] or o["tall"] or o["transfer"]):
                        miss.append("مفيش مخرج علوي")
                    findings.append({"code": "PASSIVE-STACK", "severity": "warning",
                                     "space": x["name_ar"],
                                     "msg": "%s: %s — الهروب الحراري مش ممكن بالفتحات الحالية" % (
                                         x["name_ar"], " و".join(miss)),
                                     "metric": "high_level_opening",
                                     "value": o["high"] + o["tall"] + o["transfer"], "limit": 1,
                                     "rule": "فتحات علوية للهروب الحراري",
                                     "alternative": rules["PASSIVE-STACK"]["alternative"]})

        # ---------- القواعد اللي محتاجة مدخلات مش في المسقط
        for rid in ("PASSIVE-LIGHTWELL", "PASSIVE-SHADE", "PASSIVE-STACK", "PASSIVE-THERMAL-MASS", "PASSIVE-INSULATION"):
            r = rules[rid]
            missing = []
            if rid == "PASSIVE-LIGHTWELL" and not roof and not declared:
                if well_spaces:
                    missing.append("geometry.roof_opening — في %d منور في المسقط (%s) بس مفيش مساحة فتحة سقف مسجّلة" % (
                        len(well_spaces), "، ".join(s["name_ar"] for s in well_spaces)))
                else:
                    missing.append("geometry.roof_opening")
            if rid == "PASSIVE-SHADE":
                if not stored:
                    missing.append("geometry.shading_required_m — مش مسجّل على الفتحات؛ "
                                   "شغّل system/shading_requirements.py")
                elif not drawn:
                    missing.append("geometry.shading_depth_m — المطلوب مسجّل على %d فتحة "
                                   "(shading_required_m): %s" % (
                                       len(stored), "، ".join("%s %.2f م" % (k, v)
                                                              for k, v in sorted(stored.items()) if v > 0)))
            elif rid == "PASSIVE-STACK":
                if not has_sill:
                    missing.append("geometry.window_sill_m")
            elif rid == "PASSIVE-THERMAL-MASS":
                c = _construction(project)
                if not c:
                    missing.append("geometry.construction")
                elif not any(v["layers"] for v in _u_values(c).values()):
                    missing.append("geometry.construction.layers — التركيب مسجّل بس الطبقات مش مرسومة (NOT DRAWN)")
            elif rid == "PASSIVE-INSULATION":
                c = _construction(project)
                if not c:
                    missing.append("geometry.construction")
                else:
                    undrawn = [k for k, v in _u_values(c).items() if not v["u"]]
                    if undrawn:
                        missing.append("geometry.construction.u_value (%s) — مش مرسوم (NOT DRAWN)" % " · ".join(undrawn))
            if missing:
                not_computed.append({"rule": rid, "code": rid + "-INPUT",
                                     "msg": "%s — مش محسوب" % r["ar"], "missing": " · ".join(missing)})

        # الشدّة من ملف المراجع، مش مكتوبة في الكود
        for f in findings:
            f["severity"] = rules[f["code"]]["check"].get("severity", f["severity"])
        return {"site": st, "findings": findings, "not_computed": not_computed, "metrics": metrics}

    # ------------------------------------------------------------ الكارت
    def card(self, project, s, sp, matrix, idx):
        t = s["type"]
        wins = [w for w in project.get("windows", []) if w["space"] == s["id"]]
        win_a = round(sum(w["area"] for w in wins), 2)
        bb = (min(r[0] for r in s["rects"]), min(r[1] for r in s["rects"]),
              max(r[2] for r in s["rects"]), max(r[3] for r in s["rects"]))
        L, W = round(bb[2] - bb[0], 2), round(bb[3] - bb[1], 2)
        doors = [d for d in project["doors"] if s["id"] in (d["a"], d["b"])]
        inner = [d["width"] for d in doors if d["a"] != "OUT" and d["b"] != "OUT"]
        ext = [(d["x"], d["y"], d["width"]) for d in project["doors"]
               if d["a"] == "OUT" or d["b"] == "OUT"]
        travel = min([math.hypot(s["centroid"][0] - p[0], s["centroid"][1] - p[1]) for p in ext] or [0.0])
        row = matrix["cells"][idx]
        neigh = [{"space": row[j]["verdict_ar"], "name": matrix["spaces"][j]["name"],
                  "door": row[j]["door"], "gap_m": row[j]["gap_m"]}
                 for j in range(len(row)) if j != idx and row[j]["contact"] != "none"]
        deg = s.get("privacy")
        tgt = self._target_rate(t)
        fields = []

        def add(no, name, value, status, note=""):
            fields.append({"no": no, "name": name, "value": value, "status": status, "note": note})

        add(1, "اسم الفراغ", s["name_ar"], "computed")
        add(2, "الوظيفة الأساسية", self.PRIMARY.get(t, "—"), "default", "من نوع الفراغ")
        add(3, "الوظائف الثانوية", self.SECOND.get(t, []), "default")
        add(4, "المستخدمون", self.USERS.get(t, ["سكان"]), "default")
        add(5, "عدد المستخدمين المتوقع",
            max(1, int(round(s["net"] / self.DENS.get(t, 6.0)))), "computed",
            "من المساحة ÷ كثافة %.1f م²/فرد (الكثافة افتراض مني)" % self.DENS.get(t, 6.0))
        add(6, "المساحة المطلوبة", {"net": s["net"], "program_min": self._prog_min(t)}, "computed")
        add(7, "الطول والعرض والارتفاع", {"L": L, "W": W, "H": project.get("height_clear", 3.20)}, "computed")
        add(8, "الأبعاد والحركة البشرية",
            {"doors": inner or [e[2] for e in ext], "clear": min(L, W), "run": max(L, W)}, "computed")
        add(9, "الأثاث والتجهيزات", "—", "missing", "محتاج إدخال المصمم — مفيش أساس نحسبه منه")
        add(10, "الإضاءة الطبيعية والصناعية",
            {"window_m2": win_a, "ratio_pct": round(100 * win_a / s["net"], 1) if s["net"] else 0,
             "code_target_pct": tgt, "points": max(1, math.ceil(s["net"] / 8))}, "computed",
            "الهدف من م.93" if tgt else "مستثنى من م.93 (صالة توزيع/مدخل)")
        add(11, "التهوية والتكييف",
            {"openable_m2": round(win_a * 0.5, 2), "ac_kw": round(s["net"] * 0.12, 2)}, "default",
            "الفتح 50% من الفتحة و120 وات/م² — افتراضات مني")
        add(12, "المتطلبات الصوتية", "—", "missing", "محتاج دراسة صوت — مفيش بيانات")
        add(13, "الخصوصية", {"degree": deg, "name": [l["ar"] for l in self.privacy["levels"]
                                                     if l["degree"] == deg][:1]}, "computed")
        add(14, "السلامة والحريق",
            {"travel_to_exit_m": round(travel, 2), "exit_width_m": max([e[2] for e in ext] or [0])}, "computed",
            "مسافة خط مباشر لباب خارجي، مش مسار هروب معتمد")
        add(15, "الإتاحة لذوي الإعاقة",
            {"clear_door_m": min(inner) if inner else None, "turning_m": 1.50}, "computed",
            "دوران 1.50 م افتراض مني")
        add(16, "التشطيبات والخامات", "—", "missing", "اختيار المصمم — مش من الهندسة")
        add(17, "الأنظمة الكهربائية والميكانيكية",
            {"light_points": max(1, math.ceil(s["net"] / 8)), "sockets": max(2, math.ceil(s["net"] / 6))},
            "default", "نقطة لكل 8 م² ومخرج لكل 6 م² — افتراضات مني")
        add(18, "العلاقة بالفراغات المجاورة", neigh, "computed")
        add(19, "التشغيل والصيانة", "—", "missing", "محتاج مدخلات إدارة المرافق")
        add(20, "قابلية التغيير", {"grid_boundary": any(min(abs(e - g) for g in (0, 5, 10, 15, 6, 12)) < 0.05
                                                        for e in bb)}, "computed",
            "قرب الحد من محاور الشبكة (0/5/10/15 و0/6/12)")
        return {"space_id": s["id"], "name": s["name_ar"], "category": s.get("category"),
                "category_name": CATS.get(s.get("category"), "بدون تصنيف"),
                "fields": fields,
                "missing": [f["no"] for f in fields if f["status"] == "missing"]}

    # ------------------------------------------------------------ جداول مساعدة
    PRIMARY = {"entry": "انتقال من الخارج للداخل وضبط العتبة", "hall": "توزيع الحركة",
               "corridor": "توزيع على الغرف الخاصة", "stair": "الاتصال الرأسي",
               "living": "جلوس الأسرة اليومي", "reception": "استقبال الزوار",
               "dining": "تناول الطعام", "family_hall": "معيشة الأسرة الخاصة",
               "kitchen": "إعداد الطعام", "guest_wc": "قضاء حاجة الزائر",
               "bath": "الاستحمام", "guest_bed": "مبيت ضيف", "bedroom": "نوم",
               "service": "تشغيل الدور", "store": "تخزين",
               "wardrobe": "تخزين ملابس الغرفة والتبديل", "bedroom_ground": "نوم في الدور الأرضي"}
    SECOND = {"wardrobe": ["تبديل", "مرآة"], "bedroom_ground": ["عمل"],
              "entry": ["استقبال أول"], "hall": ["عرض"], "living": ["مشاهدة", "استقبال"],
              "dining": ["أعمال مؤقتة"], "kitchen": ["تخزين جاف"], "guest_bed": ["عمل"],
              "service": ["غسيل"], "store": ["أرشيف"]}
    USERS = {"entry": ["زوار", "سكان"], "hall": ["زوار", "سكان"], "corridor": ["سكان"],
             "stair": ["سكان"], "living": ["سكان"], "reception": ["زوار"],
             "dining": ["سكان", "ضيوف"], "family_hall": ["سكان"], "kitchen": ["سكان", "خدمة"],
             "guest_wc": ["زوار"], "bath": ["سكان"], "guest_bed": ["ضيوف"],
             "bedroom": ["سكان"], "bedroom_ground": ["سكان"], "wardrobe": ["سكان"],
             "service": ["خدمة"], "store": ["سكان"]}
    DENS = {"living": 4.0, "dining": 1.5, "kitchen": 6.0, "guest_wc": 3.0, "bath": 3.0,
            "guest_bed": 12.0, "bedroom": 12.0, "bedroom_ground": 12.0, "wardrobe": 6.0,
            "hall": 6.0, "entry": 4.0, "corridor": 4.0,
            "stair": 2.0, "reception": 3.0, "family_hall": 4.0, "service": 6.0, "store": 8.0}

    def _target_rate(self, t):
        if t in self.daylight["exempt_types"]:
            return 0
        band = "habitable" if t in self.daylight["habitable_types"] else "service"
        return int(self.daylight["rates"][band] * 100)

    def _prog_min(self, t):
        for band in ("required", "recommended"):
            for item in self.program[band]:
                if item["type"] == t:
                    return item["min_area"]
        return None

    # ------------------------------------------------------------ الحفظ
    def save_project(self, project, path):
        r = self.validate(project)
        if not r["can_save"]:
            raise SaveBlocked("مشروع مخالف: %d مانع — %s" % (
                len(r["blockers"]), "؛ ".join(b["msg"] for b in r["blockers"][:3])))
        with open(path, "w", encoding="utf-8") as f:
            json.dump(project, f, ensure_ascii=False, indent=1)
        return path


if __name__ == "__main__":
    args = [x for x in sys.argv[1:] if not x.startswith("--")]
    scope = "all" if "--privacy-scope=all" in sys.argv else "room"
    site_path = None
    for i, x in enumerate(sys.argv):
        if x.startswith("--site="):
            site_path = x.split("=", 1)[1]
        elif x == "--site" and i + 1 < len(sys.argv):
            site_path = sys.argv[i + 1]
            if site_path in args:
                args.remove(site_path)
    sysm = SpaceSystem()
    if site_path:
        site_doc = json.load(open(site_path, encoding="utf-8"))
        sysm.site = {"values": site_doc.get("values", {}),
                     "provenance": site_doc.get("provenance", {}),
                     "meta": site_doc.get("meta", {})}
        print("الموقع:", site_path)
    proj = load(args[0], HERE) if args else load("project/villa-15x12.json", HERE)
    r = sysm.validate(proj, privacy_scope=scope)
    print(json.dumps({k: r[k] for k in ("project_id", "can_save", "counts")}, ensure_ascii=False, indent=1))
    for b in r["blockers"]:
        print("مانع:", b["msg"])
    for w in r["warnings"]:
        print("تحذير:", w["msg"])
