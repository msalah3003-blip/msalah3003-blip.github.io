/* exporters.js — the structured outputs of the canvas:
   1. project inputs JSON (the contract the rest of the program reads)
   2. the drawing itself as JSON (round-trips back into the canvas)
   3. DXF R12 so the same drawing opens in AutoCAD/Revit as a CAD file */
(function (global) {
  'use strict';
  var G = global.Geom, M = global.Model;

  function projectInputsJSON(doc, extra) {
    return JSON.stringify(M.projectInputs(doc, extra), null, 2);
  }
  function drawingJSON(doc) {
    return JSON.stringify(doc, null, 2);
  }

  function dxf(doc) {
    var out = [];
    function pair(code, value) { out.push(String(code)); out.push(String(value)); }
    function num(n) { return (Math.round(n * 10000) / 10000).toString(); }
    var layers = Object.keys(M.LAYERS).map(function (k) { return { name: k, color: 7 }; });
    layers.push({ name: '0', color: 7 });

    pair(0, 'SECTION'); pair(2, 'HEADER');
    pair(9, '$ACADVER'); pair(1, 'AC1009');
    pair(9, '$INSUNITS'); pair(70, 6);
    pair(9, '$EXTMIN'); pair(10, 0); pair(20, 0); pair(30, 0);
    pair(0, 'ENDSEC');

    pair(0, 'SECTION'); pair(2, 'TABLES');
    pair(0, 'TABLE'); pair(2, 'LAYER'); pair(70, layers.length);
    layers.forEach(function (l) {
      pair(0, 'LAYER'); pair(2, l.name); pair(70, 0); pair(62, l.color); pair(6, 'CONTINUOUS');
    });
    pair(0, 'ENDTAB');
    pair(0, 'ENDSEC');

    pair(0, 'SECTION'); pair(2, 'ENTITIES');

    function line(a, b, layer) {
      pair(0, 'LINE'); pair(8, layer);
      pair(10, num(a.x)); pair(20, num(a.y)); pair(30, 0);
      pair(11, num(b.x)); pair(21, num(b.y)); pair(31, 0);
    }
    function polyline(pts, closed, layer) {
      pair(0, 'POLYLINE'); pair(8, layer); pair(66, 1);
      pair(10, 0); pair(20, 0); pair(30, 0); pair(70, closed ? 1 : 0);
      pts.forEach(function (p) {
        pair(0, 'VERTEX'); pair(8, layer);
        pair(10, num(p.x)); pair(20, num(p.y)); pair(30, 0);
      });
      pair(0, 'SEQEND'); pair(8, layer);
    }

    doc.entities.forEach(function (e) {
      var layer = e.layer || '0';
      if (e.type === 'line') line(e.p1, e.p2, layer);
      else if (e.type === 'polyline') polyline(e.pts, e.closed, layer);
      else if (e.type === 'hatch') {
        var segs = G.hatchSegments(e.pts, e.pattern.angle, e.pattern.spacing);
        segs.forEach(function (s) { line(s[0], s[1], 'hatch'); });
      } else if (e.type === 'circle') {
        pair(0, 'CIRCLE'); pair(8, layer);
        pair(10, num(e.c.x)); pair(20, num(e.c.y)); pair(30, 0); pair(40, num(e.r));
      } else if (e.type === 'arc') {
        pair(0, 'ARC'); pair(8, layer);
        pair(10, num(e.c.x)); pair(20, num(e.c.y)); pair(30, 0); pair(40, num(e.r));
        pair(50, num(G.deg(e.a0))); pair(51, num(G.deg(e.a1)));
      } else if (e.type === 'text') {
        pair(0, 'TEXT'); pair(8, layer);
        pair(10, num(e.p.x)); pair(20, num(e.p.y)); pair(30, 0);
        pair(40, num(e.height || 0.35)); pair(1, e.text);
        if (e.rot) pair(50, num(G.deg(e.rot)));
      } else if (e.type === 'dimlin') {
        var dir = G.norm(G.sub(e.p2, e.p1)), n = G.perp(dir);
        var q1 = G.add(e.p1, G.mul(n, e.off)), q2 = G.add(e.p2, G.mul(n, e.off));
        line(q1, q2, 'dims');
        line(e.p1, q1, 'dims'); line(e.p2, q2, 'dims');
        var mid = G.lerp(q1, q2, 0.5);
        pair(0, 'TEXT'); pair(8, 'dims');
        pair(10, num(mid.x)); pair(20, num(mid.y)); pair(30, 0);
        pair(40, 0.25); pair(1, G.dist(e.p1, e.p2).toFixed(3) + ' m');
      } else if (e.type === 'north') {
        pair(0, 'CIRCLE'); pair(8, 'text');
        pair(10, num(e.p.x)); pair(20, num(e.p.y)); pair(30, 0); pair(40, num(e.size));
        pair(0, 'TEXT'); pair(8, 'text');
        pair(10, num(e.p.x)); pair(20, num(e.p.y + e.size * 1.3)); pair(30, 0);
        pair(40, num(e.size * 0.6)); pair(1, 'N');
      }
    });

    pair(0, 'ENDSEC');
    pair(0, 'EOF');
    return out.join('\r\n') + '\r\n';
  }

  global.Exporters = {
    projectInputsJSON: projectInputsJSON, drawingJSON: drawingJSON, dxf: dxf
  };
})(typeof window !== 'undefined' ? window : globalThis);
