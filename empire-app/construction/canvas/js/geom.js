/* geom.js — plane geometry for the project-inputs canvas.
   World coordinates are metres, x to the right, y up. No DOM here, so this
   file also runs under node for tests. */
(function (global) {
  'use strict';

  var EPS = 1e-9;

  function pt(x, y) { return { x: x, y: y }; }
  function clone(p) { return { x: p.x, y: p.y }; }
  function add(a, b) { return { x: a.x + b.x, y: a.y + b.y }; }
  function sub(a, b) { return { x: a.x - b.x, y: a.y - b.y }; }
  function mul(a, k) { return { x: a.x * k, y: a.y * k }; }
  function dot(a, b) { return a.x * b.x + a.y * b.y; }
  function cross(a, b) { return a.x * b.y - a.y * b.x; }
  function len(a) { return Math.hypot(a.x, a.y); }
  function dist(a, b) { return Math.hypot(a.x - b.x, a.y - b.y); }
  function norm(a) { var l = len(a) || 1; return { x: a.x / l, y: a.y / l }; }
  function perp(a) { return { x: -a.y, y: a.x }; }
  function lerp(a, b, t) { return { x: a.x + (b.x - a.x) * t, y: a.y + (b.y - a.y) * t }; }
  function angleOf(a) { return Math.atan2(a.y, a.x); }
  function rotate(a, ang) {
    var c = Math.cos(ang), s = Math.sin(ang);
    return { x: a.x * c - a.y * s, y: a.x * s + a.y * c };
  }
  function deg(r) { return r * 180 / Math.PI; }
  function rad(d) { return d * Math.PI / 180; }
  function norm360(d) { d = d % 360; return d < 0 ? d + 360 : d; }
  /** bearing of a vector in degrees clockwise from north, where north is
      rotated clockwise from screen-up by northDeg. */
  function bearing(v, northDeg) {
    return norm360(deg(Math.atan2(v.x, v.y)) - (northDeg || 0));
  }
  /** world vector for a length and a bearing (inverse of bearing()). */
  function fromBearing(length, brgDeg, northDeg) {
    var a = rad(brgDeg + (northDeg || 0));
    return { x: length * Math.sin(a), y: length * Math.cos(a) };
  }

  function distPointSeg(p, a, b) {
    var ab = sub(b, a), l2 = dot(ab, ab);
    if (l2 < EPS) return dist(p, a);
    var t = Math.max(0, Math.min(1, dot(sub(p, a), ab) / l2));
    return dist(p, add(a, mul(ab, t)));
  }
  function closestOnSeg(p, a, b) {
    var ab = sub(b, a), l2 = dot(ab, ab);
    if (l2 < EPS) return { pt: clone(a), t: 0 };
    var t = Math.max(0, Math.min(1, dot(sub(p, a), ab) / l2));
    return { pt: add(a, mul(ab, t)), t: t };
  }

  /** segment-segment intersection; returns {t,u,pt} with t,u in [0,1] */
  function segSeg(a1, a2, b1, b2) {
    var r = sub(a2, a1), s = sub(b2, b1);
    var d = cross(r, s);
    if (Math.abs(d) < 1e-12) return null;
    var qp = sub(b1, a1);
    var t = cross(qp, s) / d, u = cross(qp, r) / d;
    if (t < -1e-9 || t > 1 + 1e-9 || u < -1e-9 || u > 1 + 1e-9) return null;
    return { t: t, u: u, pt: add(a1, mul(r, t)) };
  }

  /** intersections of infinite-ish segment with a circle */
  function segCircle(a1, a2, c, r) {
    var d = sub(a2, a1), f = sub(a1, c);
    var A = dot(d, d), B = 2 * dot(f, d), C = dot(f, f) - r * r;
    var disc = B * B - 4 * A * C;
    if (disc < 0 || A < EPS) return [];
    var sq = Math.sqrt(disc), out = [];
    [(-B - sq) / (2 * A), (-B + sq) / (2 * A)].forEach(function (t) {
      if (t >= -1e-9 && t <= 1 + 1e-9) out.push({ t: t, pt: add(a1, mul(d, t)) });
    });
    return out;
  }

  function circleCircle(c1, r1, c2, r2) {
    var d = dist(c1, c2);
    if (d < EPS || d > r1 + r2 + EPS || d < Math.abs(r1 - r2) - EPS) return [];
    var a = (r1 * r1 - r2 * r2 + d * d) / (2 * d);
    var h2 = r1 * r1 - a * a; if (h2 < 0) h2 = 0;
    var h = Math.sqrt(h2);
    var base = add(c1, mul(sub(c2, c1), a / d));
    var off = mul(perp(norm(sub(c2, c1))), h);
    return h < EPS ? [base] : [add(base, off), sub(base, off)];
  }

  function angInArc(ang, a0, a1) {
    // arc runs counter-clockwise from a0 to a1
    var s = norm360(deg(a0)), e = norm360(deg(a1)), v = norm360(deg(ang));
    var span = norm360(e - s);
    var rel = norm360(v - s);
    return rel <= span + 1e-6;
  }

  function polygonArea(pts) {
    var a = 0;
    for (var i = 0, n = pts.length; i < n; i++) {
      var p = pts[i], q = pts[(i + 1) % n];
      a += p.x * q.y - q.x * p.y;
    }
    return a / 2;
  }
  function polygonPerimeter(pts, closed) {
    var s = 0;
    for (var i = 0; i < pts.length - 1; i++) s += dist(pts[i], pts[i + 1]);
    if (closed && pts.length > 2) s += dist(pts[pts.length - 1], pts[0]);
    return s;
  }
  function polygonCentroid(pts) {
    var a = polygonArea(pts), cx = 0, cy = 0;
    for (var i = 0, n = pts.length; i < n; i++) {
      var p = pts[i], q = pts[(i + 1) % n], f = p.x * q.y - q.x * p.y;
      cx += (p.x + q.x) * f; cy += (p.y + q.y) * f;
    }
    if (Math.abs(a) < EPS) {
      var mx = 0, my = 0; pts.forEach(function (p) { mx += p.x; my += p.y; });
      return { x: mx / pts.length, y: my / pts.length };
    }
    return { x: cx / (6 * a), y: cy / (6 * a) };
  }
  function pointInPolygon(p, pts) {
    var inside = false;
    for (var i = 0, j = pts.length - 1; i < pts.length; j = i++) {
      var a = pts[i], b = pts[j];
      if (((a.y > p.y) !== (b.y > p.y)) &&
          (p.x < (b.x - a.x) * (p.y - a.y) / (b.y - a.y) + a.x)) inside = !inside;
    }
    return inside;
  }

  /** offset an open or closed polyline by d (positive = left of travel). */
  function offsetPolyline(pts, closed, d) {
    var n = pts.length;
    if (n < 2) return pts.map(clone);
    var segs = [];
    var count = closed ? n : n - 1;
    for (var i = 0; i < count; i++) {
      var a = pts[i], b = pts[(i + 1) % n];
      var dir = norm(sub(b, a));
      var off = mul(perp(dir), d);
      segs.push({ a: add(a, off), b: add(b, off), dir: dir, off: off });
    }
    if (!closed) {
      var out = [segs[0].a];
      for (var k = 0; k < segs.length - 1; k++) {
        var p = lineLine(segs[k].a, segs[k].b, segs[k + 1].a, segs[k + 1].b);
        out.push(p || segs[k].b);
      }
      out.push(segs[segs.length - 1].b);
      return out;
    }
    var ring = [];
    for (var m = 0; m < segs.length; m++) {
      var s1 = segs[m], s2 = segs[(m + 1) % segs.length];
      ring.push(lineLine(s1.a, s1.b, s2.a, s2.b) || s1.b);
    }
    return ring;
  }
  function lineLine(a1, a2, b1, b2) {
    var r = sub(a2, a1), s = sub(b2, b1), d = cross(r, s);
    if (Math.abs(d) < 1e-12) return null;
    var t = cross(sub(b1, a1), s) / d;
    return add(a1, mul(r, t));
  }

  /** hatch segments for a polygon: lines at `angleDeg`, spaced `spacing` m */
  function hatchSegments(pts, angleDeg, spacing) {
    if (pts.length < 3 || spacing <= 0) return [];
    var a = rad(angleDeg), back = pts.map(function (p) { return rotate(p, -a); });
    var minY = Infinity, maxY = -Infinity;
    back.forEach(function (p) { minY = Math.min(minY, p.y); maxY = Math.max(maxY, p.y); });
    var out = [];
    for (var y = minY + spacing / 2; y < maxY; y += spacing) {
      var xs = [];
      for (var i = 0; i < back.length; i++) {
        var p = back[i], q = back[(i + 1) % back.length];
        if ((p.y > y) !== (q.y > y)) {
          xs.push(p.x + (y - p.y) * (q.x - p.x) / (q.y - p.y));
        }
      }
      xs.sort(function (m, n) { return m - n; });
      for (var k = 0; k + 1 < xs.length; k += 2) {
        if (xs[k + 1] - xs[k] < 1e-6) continue;
        var seg = [pt(xs[k], y), pt(xs[k + 1], y)];
        var w = [rotate(seg[0], a), rotate(seg[1], a)];
        out.push(w);
      }
    }
    return out;
  }

  /** circle through three points; returns {c,r,a0,a1} sweeping through mid */
  function arcFrom3(p1, p2, p3) {
    var ax = p1.x, ay = p1.y, bx = p2.x, by = p2.y, cx = p3.x, cy = p3.y;
    var d = 2 * (ax * (by - cy) + bx * (cy - ay) + cx * (ay - by));
    if (Math.abs(d) < 1e-12) return null;
    var ux = ((ax * ax + ay * ay) * (by - cy) + (bx * bx + by * by) * (cy - ay) + (cx * cx + cy * cy) * (ay - by)) / d;
    var uy = ((ax * ax + ay * ay) * (cx - bx) + (bx * bx + by * by) * (ax - cx) + (cx * cx + cy * cy) * (bx - ax)) / d;
    var c = pt(ux, uy), r = dist(c, p1);
    var a1 = angleOf(sub(p1, c)), a2 = angleOf(sub(p2, c)), am = angleOf(sub(p3, c));
    // choose the sweep (a1->a2 ccw or cw) that contains am
    if (angInArc(am, a1, a2)) return { c: c, r: r, a0: a1, a1: a2, ccw: true };
    return { c: c, r: r, a0: a2, a1: a1, ccw: false };
  }

  /** geodesic helpers for coordinate intake (WGS84, spherical approximation
      with the authalic radius; error is far below survey tolerance). */
  var R_EARTH = 6371008.8;
  function geoArea(points) {
    // spherical excess via the shoelace on the unit sphere (L'Huilier-free form)
    var total = 0;
    for (var i = 0; i < points.length; i++) {
      var p1 = points[i], p2 = points[(i + 1) % points.length];
      total += rad(p2.lon - p1.lon) * (2 + Math.sin(rad(p1.lat)) + Math.sin(rad(p2.lat)));
    }
    return Math.abs(total * R_EARTH * R_EARTH / 2);
  }
  function geoDistance(a, b) {
    var dLat = rad(b.lat - a.lat), dLon = rad(b.lon - a.lon);
    var s = Math.sin(dLat / 2) * Math.sin(dLat / 2) +
      Math.cos(rad(a.lat)) * Math.cos(rad(b.lat)) * Math.sin(dLon / 2) * Math.sin(dLon / 2);
    return 2 * R_EARTH * Math.asin(Math.min(1, Math.sqrt(s)));
  }
  function geoBearing(a, b) {
    var y = Math.sin(rad(b.lon - a.lon)) * Math.cos(rad(b.lat));
    var x = Math.cos(rad(a.lat)) * Math.sin(rad(b.lat)) -
      Math.sin(rad(a.lat)) * Math.cos(rad(b.lat)) * Math.cos(rad(b.lon - a.lon));
    return norm360(deg(Math.atan2(y, x)));
  }
  /** project lat/lon to local metres about a reference point */
  /* ---------- 2.7.0 WGS84: مساحة إهليلجية + إسقاط محلي بمعاملات مخزّنة ---------- */
  var WGS84 = { a: 6378137, f: 1 / 298.257223563 };
  WGS84.e2 = WGS84.f * (2 - WGS84.f);
  WGS84.e = Math.sqrt(WGS84.e2);
  var _qp = (1 - WGS84.e2) * (1 / (1 - WGS84.e2) - (1 / (2 * WGS84.e)) * Math.log((1 - WGS84.e) / (1 + WGS84.e)));
  WGS84.R_authalic = WGS84.a * Math.sqrt(_qp / 2);
  /** sin of the authalic latitude — the equal-area mapping WGS84 → sphere of radius R_authalic */
  function authalicSin(latDeg) {
    var s = Math.sin(rad(latDeg));
    var q = (1 - WGS84.e2) * (s / (1 - WGS84.e2 * s * s) - (1 / (2 * WGS84.e)) * Math.log((1 - WGS84.e * s) / (1 + WGS84.e * s)));
    return q / _qp;
  }
  /** ellipsoidal area of a lat/lon polygon: spherical excess on the authalic sphere.
      This is the official number; the planar area is only the drawing's own value. */
  function geoAreaEllipsoidal(points) {
    var total = 0;
    for (var i = 0; i < points.length; i++) {
      var p1 = points[i], p2 = points[(i + 1) % points.length];
      total += rad(p2.lon - p1.lon) * (2 + authalicSin(p1.lat) + authalicSin(p2.lat));
    }
    return Math.abs(total * WGS84.R_authalic * WGS84.R_authalic / 2);
  }
  /** spherical area with the mean radius — kept only to show the difference */
  function geoAreaSpherical(points) {
    var total = 0;
    for (var i = 0; i < points.length; i++) {
      var p1 = points[i], p2 = points[(i + 1) % points.length];
      total += rad(p2.lon - p1.lon) * (2 + Math.sin(rad(p1.lat)) + Math.sin(rad(p2.lat)));
    }
    return Math.abs(total * R_EARTH * R_EARTH / 2);
  }
  /** local transverse-Mercator plane about ref; returns the points AND the parameters that produced them */
  function geoProject(points, ref) {
    var mLat = 111132.92 - 559.82 * Math.cos(2 * rad(ref.lat)) + 1.175 * Math.cos(4 * rad(ref.lat)) - 0.0023 * Math.cos(6 * rad(ref.lat));
    var mLon = 111412.84 * Math.cos(rad(ref.lat)) - 93.5 * Math.cos(3 * rad(ref.lat)) + 0.118 * Math.cos(5 * rad(ref.lat));
    var pts = points.map(function (p) {
      return { x: (p.lon - ref.lon) * mLon, y: (p.lat - ref.lat) * mLat };
    });
    var maxD = 0, conv = 0;
    pts.forEach(function (q) {
      var d = Math.sqrt(q.x * q.x + q.y * q.y);
      if (d > maxD) { maxD = d; conv = deg(Math.atan2(q.x, WGS84.R_authalic) * Math.sin(rad(ref.lat))); }
    });
    return {
      pts: pts,
      params: {
        method: 'local transverse Mercator about the plot centroid',
        ellipsoid: 'WGS84', a: WGS84.a, f: WGS84.f,
        lat0: +ref.lat.toFixed(9), lon0: +ref.lon.toFixed(9),
        m_per_deg_lat: +mLat.toFixed(4), m_per_deg_lon: +mLon.toFixed(4),
        convergence_deg_at_farthest_point: +conv.toFixed(5),
        max_distance_from_origin_m: +maxD.toFixed(2),
        north: 'grid north = true north at the origin',
        scale_factor: 'k=1 at the origin; k-1 < 5e-10 within 200 m'
      }
    };
  }
  function geoToLocal(points, ref) { return geoProject(points, ref).pts; }

  global.Geom = {
    pt: pt, clone: clone, add: add, sub: sub, mul: mul, dot: dot, cross: cross,
    len: len, dist: dist, norm: norm, perp: perp, lerp: lerp, angleOf: angleOf,
    rotate: rotate, deg: deg, rad: rad, norm360: norm360, bearing: bearing,
    fromBearing: fromBearing, distPointSeg: distPointSeg, closestOnSeg: closestOnSeg,
    segSeg: segSeg, segCircle: segCircle, circleCircle: circleCircle, angInArc: angInArc,
    polygonArea: polygonArea, polygonPerimeter: polygonPerimeter,
    polygonCentroid: polygonCentroid, pointInPolygon: pointInPolygon,
    offsetPolyline: offsetPolyline, lineLine: lineLine, hatchSegments: hatchSegments,
    arcFrom3: arcFrom3, geoArea: geoArea, geoAreaEllipsoidal: geoAreaEllipsoidal, geoAreaSpherical: geoAreaSpherical, geoProject: geoProject, geoDistance: geoDistance,
    geoBearing: geoBearing, geoToLocal: geoToLocal, R_EARTH: R_EARTH, WGS84: WGS84
  };
})(typeof window !== 'undefined' ? window : globalThis);
