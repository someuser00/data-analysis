#!/usr/bin/env python3
"""
CINEMA3D #2 — "YOU vs 8 BILLION #8: How Many Minutes Do You Work for 1 Big Mac?" [ep34, Instagram Track]
Real Three.js WebGL2 PBR 3D World + Native 1080x1920 HUD | 4-Worker Parallel Renderer

Visual Innovation (MetaBallStudios-style 3D scale comparison):
  - Reflective obsidian 3D stage with overhead spotlights and perspective grid
  - 5 monumental 3D towers built out of gleaming stacked metallic labor-minute discs (1 disc = 5 min)
  - A real 3D multi-layered sculpted Big Mac burger (brioche dome bun + 3D sesame seeds, lettuce ruffle,
    double seared beef patties, melted cheddar cheese slice, club middle bun, bottom bun) rotating on top
    of EVERY tower!
  - Glowing crimson 3D "1 FULL HOUR (60 MIN)" laser plane cutting across the entire 3D stage
  - Holographic 3D "SAME BURGER?" containment cage over Nairobi SHATTERING into 60 spinning 3D shards
    as the camera cranes dramatically upward to reveal the 11x taller Nairobi tower (133.8 min)!

Verified Primary Data (experiments/data/big_mac_work_minutes_ubs.csv):
  - UBS Prices & Earnings Purchasing Power Index:
    Tokyo 12.2m | New York 15.2m (Zurich 13.4m) | Shanghai 53.4m | Mumbai 88.1m (Delhi 90.5m) | Nairobi 133.8m (11x Tokyo!)
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import cinema3d_engine as c3d

DATA_CSV = ROOT / "experiments" / "data" / "big_mac_work_minutes_ubs.csv"
OUT_DIR = ROOT / "output"
QA_DIR = OUT_DIR / "qa_ep34_big_mac_3d"
TTS_CACHE = OUT_DIR / "cache_ep34_big_mac_3d_tts"
OUT_VIDEO = OUT_DIR / "exp_big_mac_3d_v1.mp4"

NARRATION_BEATS = [
    "One burger costs twelve minutes or two hours.",
    "UBS timed how many minutes an average skilled city worker must work to afford one identical Big Mac.",
    "In Tokyo, Zurich, and New York, you earn that exact burger in just twelve to fifteen minutes — a short coffee break.",
    "Jump across to Shanghai and the exact same meal eats fifty-three full minutes off your clock, four times longer.",
    "In Mumbai and New Delhi, skilled workers trade nearly ninety full minutes — one and a half hours — for one sandwich.",
    "Now the shock: in Nairobi it takes over two full hours — eleven times longer than Tokyo for the identical burger.",
    "How many minutes of work buys your lunch? Drop your number and city, save this, and follow for part 9.",
]
BEAT_GAPS = [0.26, 0.28, 0.30, 0.30, 0.32, 0.28]

NUM_ALIASES = {
    "twelve": ("twelve", "12"),
    "fifty-three": ("fifty-three", "fifty", "53"),
    "ninety": ("ninety", "90"),
    "eleven": ("eleven", "11"),
}


def load_big_mac_dataset() -> list[dict]:
    assert DATA_CSV.exists(), f"Missing verified CSV: {DATA_CSV}"
    rows: list[dict] = []
    with DATA_CSV.open("r", encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f):
            rows.append(
                {
                    "city_key": row["city_key"].strip(),
                    "city": row["city"].strip(),
                    "code": row["code"].strip(),
                    "work_minutes": float(row["work_minutes"]),
                    "ratio_vs_tokyo": float(row["ratio_vs_tokyo"]),
                }
            )
    by_k = {r["city_key"]: r for r in rows}
    assert by_k["tokyo"]["work_minutes"] == 12.2
    assert by_k["new_york"]["work_minutes"] == 15.2
    assert by_k["shanghai"]["work_minutes"] == 53.4
    assert by_k["mumbai"]["work_minutes"] == 88.1
    assert by_k["nairobi"]["work_minutes"] == 133.8
    return rows


def build_triggers(bw: list[tuple[float, float]], beat_words: list[list[dict]], total_dur: float) -> dict:
    b0, b1, b2, b3, b4, b5, b6 = beat_words
    t_ubs = bw[1][0]
    t_tyo_nyc = bw[2][0]
    t_shanghai = bw[3][0]
    t_mumbai = bw[4][0]
    t_shatter = c3d.word_time(b5, ("nairobi", "shock", "eleven"), bw[5][0] + 0.9, min_t=bw[5][0] + 0.3, aliases=NUM_ALIASES)
    t_cta = bw[6][0]
    t_follow = c3d.word_time(b6, ("follow", "part"), bw[6][1] - 1.6, min_t=t_cta + 1.0)
    tr = {
        "t_ubs": t_ubs,
        "t_tyo_nyc": t_tyo_nyc,
        "t_shanghai": t_shanghai,
        "t_mumbai": t_mumbai,
        "t_shatter": t_shatter,
        "t_cta": t_cta,
        "t_follow": t_follow,
        "total_dur": total_dur,
    }
    print(f"[bigmac3d] Total duration = {total_dur:.2f}s | Final hold after t_follow = {total_dur - t_follow:.2f}s")
    for k, v in tr.items():
        print(f"  {k:12s} = {v:.2f}s")
    assert 34.0 <= total_dur <= 43.0, f"Runtime {total_dur:.2f}s outside 34-43s"
    assert total_dur - t_follow <= 3.5, f"Final hold too long: {total_dur - t_follow:.2f}s"
    return tr


def build_html(sim: dict) -> str:
    three_uri = c3d.THREE_JS_PATH.resolve().as_uri()
    sim_json = json.dumps(sim)
    tmpl = f"""<!DOCTYPE html>
<html>
<head>
<meta charset="utf-8" />
<style>
  html, body {{ margin: 0; padding: 0; width: 1080px; height: 1920px; overflow: hidden; background: #050814; }}
  canvas {{ display: block; width: 1080px; height: 1920px; }}
</style>
</head>
<body>
<canvas id="c" width="1080" height="1920"></canvas>
<script src="{three_uri}"></script>
<script>
{c3d.CINEMA3D_RUNTIME_JS}
</script>
<script>
(() => {{
  const SIM = __SIM_JSON__;
  const tr = SIM.tr;
  const subs = SIM.subtitles;
  const C = window.Cinema3D;

  const studio = C.createStudio("c", {{
    bgHex: 0x050814,
    fogDensity: 0.010,
    exposure: 1.26,
    rimColor: 0xf5b82e,
    shadowExtent: 26,
  }});
  const {{ ctx, glCanvas, renderer, scene, camera, dust, rimWarm }} = studio;

  // -------------------------------------------------------------------------
  // 1. Procedural 3D Sculpted Multi-Layer Big Mac Burger Factory (PBR!)
  // -------------------------------------------------------------------------
  const bunMat = new THREE.MeshStandardMaterial({{ color: 0xd98a2b, roughness: 0.42, metalness: 0.05 }});
  const pattyMat = new THREE.MeshStandardMaterial({{ color: 0x4b2416, roughness: 0.72, metalness: 0.05 }});
  const cheeseMat = new THREE.MeshStandardMaterial({{ color: 0xffc414, emissive: 0x5c3900, emissiveIntensity: 0.25, roughness: 0.35 }});
  const lettuceMat = new THREE.MeshStandardMaterial({{ color: 0x2ecc40, roughness: 0.55 }});
  const seedMat = new THREE.MeshStandardMaterial({{ color: 0xfef3c7, roughness: 0.35 }});

  function createBigMacMesh(scale = 1.0) {{
    const g = new THREE.Group();
    // Bottom bun
    const bBot = new THREE.Mesh(new THREE.CylinderGeometry(0.92, 0.86, 0.26, 24), bunMat);
    bBot.position.y = 0.13; bBot.castShadow = true; g.add(bBot);
    // Patty 1
    const p1 = new THREE.Mesh(new THREE.CylinderGeometry(0.96, 0.96, 0.20, 24), pattyMat);
    p1.position.y = 0.36; p1.castShadow = true; g.add(p1);
    // Melted cheddar cheese square slightly overhanging!
    const ch1 = new THREE.Mesh(new THREE.BoxGeometry(1.52, 0.07, 1.52), cheeseMat);
    ch1.position.y = 0.49; ch1.rotation.y = 0.45; g.add(ch1);
    // Lettuce ruffle ring 1
    const let1 = new THREE.Mesh(new THREE.TorusGeometry(0.74, 0.16, 10, 20), lettuceMat);
    let1.rotation.x = Math.PI * 0.5; let1.position.y = 0.59; g.add(let1);
    // Middle club bun
    const bMid = new THREE.Mesh(new THREE.CylinderGeometry(0.90, 0.90, 0.16, 24), bunMat);
    bMid.position.y = 0.74; g.add(bMid);
    // Patty 2
    const p2 = new THREE.Mesh(new THREE.CylinderGeometry(0.96, 0.96, 0.20, 24), pattyMat);
    p2.position.y = 0.92; p2.castShadow = true; g.add(p2);
    // Cheese 2
    const ch2 = new THREE.Mesh(new THREE.BoxGeometry(1.50, 0.07, 1.50), cheeseMat);
    ch2.position.y = 1.05; ch2.rotation.y = 1.1; g.add(ch2);
    // Lettuce 2
    const let2 = new THREE.Mesh(new THREE.TorusGeometry(0.72, 0.15, 10, 20), lettuceMat);
    let2.rotation.x = Math.PI * 0.5; let2.position.y = 1.14; g.add(let2);
    // Domed sesame top bun (hemisphere)
    const bTop = new THREE.Mesh(
      new THREE.SphereGeometry(0.94, 24, 16, 0, Math.PI * 2, 0, Math.PI * 0.52),
      bunMat
    );
    bTop.scale.set(1, 0.68, 1);
    bTop.position.y = 1.18; bTop.castShadow = true; g.add(bTop);
    // Sesame seeds
    const seedGeo = new THREE.SphereGeometry(0.045, 8, 8);
    for (let s = 0; s < 14; s++) {{
      const phi = 0.28 + (s % 3) * 0.28;
      const theta = s * 2.39996;
      const sd = new THREE.Mesh(seedGeo, seedMat);
      sd.position.set(
        Math.sin(phi) * Math.cos(theta) * 0.92,
        1.18 + Math.cos(phi) * 0.64,
        Math.sin(phi) * Math.sin(theta) * 0.92
      );
      sd.scale.set(1.3, 0.5, 0.8);
      g.add(sd);
    }}
    g.scale.setScalar(scale);
    return g;
  }}

  // -------------------------------------------------------------------------
  // 2. Five Monumental 3D Labor-Minute Coin Towers (TRUE 11x 3D SCALE!)
  //    Spacing x = -5.6..+5.6 so ALL 5 towers frame cleanly in 9:16 vertical!
  // -------------------------------------------------------------------------
  const SCALE_Y = 0.115; // 133.8 min -> 15.39 units tall! 12.2 min -> 1.40 units tall!
  const CITIES = [
    {{ key: "tokyo",    name: "TOKYO",    min:  12.2, sub: "12.2 MIN",  x: -5.6, col: 0x22c55e, hex: "#22C55E", startT: 0.0,             dur: 1.4 }},
    {{ key: "new_york", name: "NEW YORK", min:  15.2, sub: "15.2 MIN",  x: -2.8, col: 0x38eff0, hex: "#38EFF0", startT: tr.t_tyo_nyc-0.3, dur: 1.5, you: true }},
    {{ key: "shanghai", name: "SHANGHAI", min:  53.4, sub: "53.4 MIN",  x:  0.0, col: 0xf5b82e, hex: "#F5B82E", startT: tr.t_shanghai-0.2,dur: 2.0 }},
    {{ key: "mumbai",   name: "MUMBAI",   min:  88.1, sub: "88.1 MIN",  x:  2.8, col: 0xf97316, hex: "#F97316", startT: tr.t_mumbai-0.2,  dur: 2.2 }},
    {{ key: "nairobi",  name: "NAIROBI",  min: 133.8, sub: "133.8 MIN", x:  5.6, col: 0xff3b5c, hex: "#FF3B5C", startT: tr.t_shatter,     dur: 2.0, mystery: true }},
  ];

  const discGeo = new THREE.CylinderGeometry(0.96, 1.00, 0.42, 28);
  const towers = [];

  for (const c of CITIES) {{
    const tGroup = new THREE.Group();
    tGroup.position.set(c.x, 0, 0);
    scene.add(tGroup);

    const basePad = new THREE.Mesh(
      new THREE.CylinderGeometry(1.22, 1.30, 0.16, 32),
      new THREE.MeshStandardMaterial({{ color: 0x111a2e, metalness: 0.85, roughness: 0.25 }})
    );
    basePad.position.y = 0.08;
    basePad.receiveShadow = true;
    tGroup.add(basePad);

    const baseGlow = new THREE.Mesh(
      new THREE.TorusGeometry(1.24, 0.045, 12, 40),
      new THREE.MeshBasicMaterial({{ color: c.col }})
    );
    baseGlow.rotation.x = Math.PI * 0.5;
    baseGlow.position.y = 0.16;
    tGroup.add(baseGlow);

    const targetH = c.min * SCALE_Y;
    const nDiscs = Math.max(3, Math.round(targetH / 0.46));
    const discMat = new THREE.MeshStandardMaterial({{
      color: c.col,
      emissive: c.col,
      emissiveIntensity: 0.22,
      metalness: 0.72,
      roughness: 0.22,
    }});
    const discs = [];
    for (let d = 0; d < nDiscs; d++) {{
      const dm = new THREE.Mesh(discGeo, discMat);
      dm.position.y = 0.16 + (d + 0.5) * (targetH / nDiscs);
      dm.castShadow = true;
      dm.receiveShadow = true;
      dm.visible = false;
      tGroup.add(dm);
      discs.push(dm);
    }}

    const burger = createBigMacMesh(0.92);
    burger.position.y = 0.35;
    tGroup.add(burger);

    let youRing = null;
    if (c.you) {{
      youRing = new THREE.Mesh(
        new THREE.TorusGeometry(1.36, 0.055, 14, 42),
        new THREE.MeshBasicMaterial({{ color: 0x38eff0 }})
      );
      youRing.rotation.x = Math.PI * 0.5;
      tGroup.add(youRing);
    }}

    towers.push({{ ...c, tGroup, discs, nDiscs, targetH, burger, youRing, curH: 0.35 }});
  }}

  // -------------------------------------------------------------------------
  // 3. Glowing Crimson "1 FULL HOUR (60 MIN)" Laser Plane + Nairobi Mystery Cage
  // -------------------------------------------------------------------------
  const hrY = 60.0 * SCALE_Y + 0.16;
  const hrPlane = new THREE.Mesh(
    new THREE.PlaneGeometry(16.5, 4.0),
    new THREE.MeshBasicMaterial({{ color: 0xff3b5c, transparent: true, opacity: 0.14, side: THREE.DoubleSide }})
  );
  hrPlane.rotation.x = -Math.PI * 0.5;
  hrPlane.position.set(0, hrY, 0);
  scene.add(hrPlane);

  const hrBeamFront = new THREE.Mesh(
    new THREE.BoxGeometry(16.5, 0.08, 0.08),
    new THREE.MeshBasicMaterial({{ color: 0xff5c77 }})
  );
  hrBeamFront.position.set(0, hrY, 2.0);
  scene.add(hrBeamFront);

  const cageGroup = new THREE.Group();
  const cageGeo = new THREE.BoxGeometry(2.6, 10.0, 2.6);
  const cageMesh = new THREE.Mesh(
    cageGeo,
    new THREE.MeshStandardMaterial({{
      color: 0xff3b5c, emissive: 0xff3b5c, emissiveIntensity: 0.35,
      transparent: true, opacity: 0.18, roughness: 0.1,
    }})
  );
  const cageWire = new THREE.LineSegments(
    new THREE.EdgesGeometry(cageGeo),
    new THREE.LineBasicMaterial({{ color: 0xff5c77, transparent: true, opacity: 0.90 }})
  );
  cageGroup.add(cageMesh, cageWire);
  cageGroup.position.set(5.6, 5.2, 0);
  scene.add(cageGroup);

  const shardBurst = C.createShardBurst(scene, new THREE.Vector3(5.6, 8.6, 0), 60, [0xff3b5c, 0xfde047, 0x38eff0, 0xf97316]);

  // -------------------------------------------------------------------------
  // 4. Sweeping MetaBallStudios-Style 3D Camera Rig (Perfect 9:16 Framing!)
  // -------------------------------------------------------------------------
  const SHOTS = [
    {{ t: 0.0,                pos: [ -6.6,  3.2,  9.2], target: [-4.2,  2.1, 0.0], fov: 41 }}, // Frame 0 hero close-up on Tokyo + NYC 3D Big Macs!
    {{ t: tr.t_tyo_nyc,       pos: [ -5.2,  3.6, 10.6], target: [-3.8,  2.2, 0.0], fov: 41 }}, // Glide across Tokyo + New York
    {{ t: tr.t_shanghai,      pos: [ -1.4,  6.2, 16.5], target: [ 0.0,  4.8, 0.0], fov: 42 }}, // Pull back & climb Shanghai cleanly below HUD
    {{ t: tr.t_mumbai,        pos: [  2.4, 10.8, 24.4], target: [ 2.6,  9.4, 0.0], fov: 42 }}, // Pierce through 60-min laser plane with Mumbai!
    {{ t: tr.t_shatter - 0.3, pos: [  5.2, 10.8, 20.6], target: [ 5.0,  8.6, 0.0], fov: 41 }}, // Lock onto Nairobi mystery cage
    {{ t: tr.t_shatter + 1.8, pos: [  4.4, 15.2, 31.0], target: [ 2.4, 10.4, 0.0], fov: 43 }}, // Crane SKY-HIGH as 133.8m tower erupts!
    {{ t: tr.t_cta,           pos: [  0.2, 12.0, 40.8], target: [ 0.0,  8.2, 0.0], fov: 44 }}, // ALL 5 TOWERS framed edge-to-edge cleanly between HUD & scorecard!
    {{ t: tr.total_dur,       pos: [ -1.4, 12.4, 41.4], target: [ 0.0,  8.2, 0.0], fov: 44 }},
  ];

  function drawScorecard(ctx, t) {{
    const py = 1316;
    C.rrect(ctx, 56, py, 848, 166, 18);
    ctx.fillStyle = "rgba(8, 14, 28, 0.90)";
    ctx.fill();
    ctx.strokeStyle = t >= tr.t_cta ? "#F5B82E" : "rgba(148, 163, 184, 0.30)";
    ctx.lineWidth = t >= tr.t_cta ? 3.0 : 2.0;
    ctx.stroke();

    const cards = [
      {{ lbl: "TOKYO / NYC", val: "12-15m", sub: "COFFEE BREAK", col: "#22C55E", on: true }},
      {{ lbl: "SHANGHAI",    val: "53.4m",  sub: "4.4x TOKYO",   col: "#F5B82E", on: t >= tr.t_shanghai - 0.3 }},
      {{ lbl: "MUMBAI",      val: "88.1m",  sub: "DELHI 90.5m",  col: "#F97316", on: t >= tr.t_mumbai - 0.3 }},
      {{ lbl: "NAIROBI",     val: t >= tr.t_shatter ? "133.8m" : "???", sub: "11x TOKYO!", col: "#FF3B5C", on: true }},
    ];
    const cw = 194, gap = 14, sx = 72;
    for (let i = 0; i < cards.length; i++) {{
      const cd = cards[i];
      const cx = sx + i * (cw + gap);
      C.rrect(ctx, cx, py + 14, cw, 90, 12);
      ctx.fillStyle = "rgba(5, 9, 20, 0.88)";
      ctx.fill();
      ctx.strokeStyle = cd.on ? cd.col : "rgba(148,163,184,0.22)";
      ctx.lineWidth = 2;
      ctx.stroke();
      ctx.textAlign = "center";
      ctx.textBaseline = "middle";
      ctx.font = "800 18px 'Liberation Sans', sans-serif";
      ctx.fillStyle = "#94A3B8";
      ctx.fillText(cd.lbl, cx + cw * 0.5, py + 32);
      ctx.font = "900 32px 'Liberation Sans', sans-serif";
      ctx.fillStyle = cd.on ? cd.col : "#475569";
      ctx.fillText(cd.on ? cd.val : "---", cx + cw * 0.5, py + 64);
      ctx.font = "700 16px 'Liberation Sans', sans-serif";
      ctx.fillStyle = "#CBD5E1";
      ctx.fillText(cd.sub, cx + cw * 0.5, py + 90);
    }}

    const pulse = t >= tr.t_cta ? (0.85 + 0.15 * Math.sin(t * 8)) : 0.72;
    C.rrect(ctx, 72, py + 114, 816, 40, 10);
    ctx.fillStyle = t >= tr.t_cta ? `rgba(245, 184, 46, ${{0.22 * pulse}})` : "rgba(30, 41, 59, 0.74)";
    ctx.fill();
    ctx.font = "900 23px 'Liberation Sans', sans-serif";
    ctx.fillStyle = t >= tr.t_cta ? "#FDE047" : "#E2E8F0";
    ctx.textAlign = "center";
    ctx.fillText(
      t >= tr.t_cta
        ? "HOW MANY MIN FOR YOUR LUNCH? DROP CITY + MIN · FOLLOW"
        : "1 GOLDEN DISC = 4 MINUTES OF HUMAN LABOR FOR 1 BIG MAC",
      480, py + 135
    );
  }}

  window.renderFrame = function(t) {{
    const shattered = t >= tr.t_shatter;
    for (const tw of towers) {{
      let p = 0;
      if (tw.key === "tokyo") {{
        p = C.easeOutCubic(C.clamp((t + 0.45) / 1.4, 0.35, 1));
      }} else if (tw.mystery) {{
        p = shattered ? C.easeOutCubic(C.clamp((t - tr.t_shatter) / 1.8, 0, 1)) : 0.14;
      }} else {{
        p = C.easeOutCubic(C.clamp((t - tw.startT) / tw.dur, 0.12, 1));
      }}
      const visibleCount = Math.max(1, Math.round(tw.nDiscs * p));
      const discStep = tw.targetH / tw.nDiscs;
      for (let d = 0; d < tw.nDiscs; d++) {{
        const dm = tw.discs[d];
        if (d < visibleCount) {{
          dm.visible = true;
          const restY = 0.16 + (d + 0.5) * discStep;
          const isTop = (d === visibleCount - 1) && p < 0.99;
          dm.position.y = restY + (isTop ? 0.42 * (1 - (tw.nDiscs * p % 1)) : 0);
        }} else {{
          dm.visible = false;
        }}
      }}
      const topH = 0.16 + visibleCount * discStep;
      tw.curH = topH;
      tw.burger.position.y = topH + 0.16 + Math.sin(t * 2.8 + tw.x) * 0.07;
      tw.burger.rotation.y = t * 1.15 + tw.x * 0.4;
      tw.burger.visible = (!tw.mystery) || shattered;
      if (tw.youRing) {{
        tw.youRing.position.y = topH + 0.92 + Math.sin(t * 4) * 0.10;
        const sc = 1 + 0.08 * Math.sin(t * 6);
        tw.youRing.scale.set(sc, sc, sc);
      }}
    }}

    cageGroup.visible = !shattered;
    cageWire.rotation.y = t * 0.45;
    cageMesh.rotation.y = t * 0.45;
    shardBurst.update(t, tr.t_shatter);
    rimWarm.intensity = shattered ? 6.2 : 3.6;

    hrPlane.material.opacity = 0.10 + 0.06 * Math.sin(t * 4.5);
    dust.rotation.y = t * 0.035;

    C.evalCameraRig(camera, SHOTS, t, [[tr.t_shatter, 0.34, 0.45]]);

    renderer.render(scene, camera);
    ctx.drawImage(glCanvas, 0, 0, C.W, C.H);
    C.drawVignette(ctx);

    // Collision-free 3D-tracked callout pins above each sculpted Big Mac tower!
    const tags = [];
    for (const tw of towers) {{
      if (tw.mystery && !shattered) {{
        if (t >= tr.t_mumbai + 0.4) {{
          const ptC = C.project3D(new THREE.Vector3(tw.x, 10.6, 0), camera);
          tags.push({{ pt: ptC, title: "SAME BURGER?", sub: "EXP: ??? MIN", borderCol: "#FF5C77", fillCol: "rgba(48, 10, 22, 0.94)" }});
        }}
        continue;
      }}
      const show = (tw.key === "tokyo")
        || (tw.key === "new_york" && t >= tr.t_tyo_nyc - 0.6)
        || (tw.key === "shanghai" && t >= tr.t_shanghai - 0.4)
        || (tw.key === "mumbai" && t >= tr.t_mumbai - 0.4)
        || (tw.mystery && shattered);
      if (!show) continue;
      const yAnchor = tw.curH + 1.95;
      const pt = C.project3D(new THREE.Vector3(tw.x, yAnchor, 0), camera);
      const subLbl = tw.mystery ? "133.8 MIN (11x!)" : (tw.you ? "15.2m · YOU?" : tw.sub);
      tags.push({{ pt, title: tw.name, sub: subLbl, borderCol: tw.hex }});
    }}

    if (t >= tr.t_shanghai && t < tr.t_cta) {{
      const ptHr = C.project3D(new THREE.Vector3(-6.4, hrY + 0.3, 2.0), camera);
      tags.push({{ pt: ptHr, title: "1 FULL HOUR (60 MIN)", sub: null, borderCol: "#FF5C77", fillCol: "rgba(56, 8, 22, 0.92)" }});
    }}
    C.drawProjectedTags(ctx, tags);

    C.drawTopHUD(ctx, {{
      seriesBadge: "YOU vs 8 BILLION #8",
      badgeColor: "#F5B82E",
      badgeW: 326,
      tagRight: "UBS WAGE INDEX",
      tagRightW: 224,
      leftStat: "12.2 MIN",
      leftColor: "#22C55E",
      rightStat: shattered ? "133.8 MIN" : "2+ HRS",
      rightColor: "#FF3B5C",
      subhead: shattered ? "NAIROBI WORKS 11x LONGER FOR THE EXACT SAME BURGER" : "WORK MINUTES REQUIRED TO BUY 1 IDENTICAL BIG MAC",
      telemetryLeft: shattered ? "11x GLOBAL WAGE GAP  |  SAME SANDWICH" : "TOKYO 12.2m  |  NYC 15.2m  |  MUMBAI 88.1m",
      telemetryRight: shattered ? "11.0x" : "1 BURGER",
      telemetryRightColor: shattered ? "#FF5C77" : "#F5B82E",
      telemetryBorder: shattered ? "#FF3B5C" : "rgba(245, 184, 46, 0.42)",
    }});

    drawScorecard(ctx, t);
    C.drawSubtitlePill(ctx, t, subs, "#F5B82E", "rgba(245, 184, 46, 0.22)");
    C.drawFooter(ctx, "Source: UBS Prices & Earnings Purchasing Power Index | @movingdata_k6q");
  }};
  window.renderFrame(0.0);
}})();
</script>
</body>
</html>"""
    return tmpl.replace("__SIM_JSON__", sim_json)


def main():
    parser = argparse.ArgumentParser(description="Render ep34 Cinema3D — Work Minutes for 1 Big Mac")
    parser.add_argument("--qa", default=None, help="'auto' for 4 keyframes or comma-separated seconds")
    args = parser.parse_args()

    load_big_mac_dataset()
    voice, bw, beat_words, subtitles, total_dur = c3d.build_voice_and_subtitles(
        NARRATION_BEATS, BEAT_GAPS, TTS_CACHE
    )
    tr = build_triggers(bw, beat_words, total_dur)

    sim = {
        "totalDur": total_dur,
        "tr": {k: round(v, 4) for k, v in tr.items()},
        "subtitles": subtitles,
    }
    html = build_html(sim)
    qa_times = [
        ("qa_01_frame0_tokyo_burger.png", 0.12),
        ("qa_02_shanghai_climb.png", round(tr["t_shanghai"] + 1.6, 2)),
        ("qa_03_mumbai_laser_pierce.png", round(tr["t_mumbai"] + 1.7, 2)),
        ("qa_04_nairobi_11x_finale.png", round(tr["t_cta"] + 0.9, 2)),
    ]

    audio = None
    if not args.qa:
        chimes = [
            (0.06, 440.00, 0.85),
            (tr["t_tyo_nyc"], 523.25, 0.80),
            (tr["t_shanghai"], 587.33, 0.85),
            (tr["t_mumbai"], 659.25, 0.90),
            (tr["t_cta"], 783.99, 0.80),
        ]
        audio = c3d.synthesize_cinema_mix(voice, chimes, shatter_times=[tr["t_shatter"]], bpm=116.0)

    c3d.render_cinema3d_video(
        html_content=html,
        html_path=OUT_DIR / "exp_big_mac_3d_canvas.html",
        out_video=OUT_VIDEO,
        qa_dir=QA_DIR,
        qa_times=qa_times,
        audio=audio,
        total_dur=total_dur,
        qa_only=args.qa,
    )


if __name__ == "__main__":
    main()
