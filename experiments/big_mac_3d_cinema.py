#!/usr/bin/env python3
"""
MovingData Cinema3D Studio v3 — YOU vs 8 BILLION #8: The Global Wage Chronograph (ep34).
Topic: Work Minutes Required to Earn 1 Big Mac (UBS Prices & Earnings).

Innovative Non-Bar-Chart 3D Cinema (Game of Thrones Clockwork x Apple Keynote x Vox):
  - Giant working skeletonized obsidian & brushed-brass 3D mechanical chronograph
    with 3 real Blender-sculpted interlocking involute-tooth gears counter-rotating
    at mathematically exact gear ratios beneath a chamfered 60-minute bezel
  - Frame 0 Apple-Keynote Exploded-View 3D Big Mac (Blender-sculpted gourmet layers
    floating apart mid-air -> SLAMMING together with elastic squash & shockwave!)
  - Luminous sweeping chronograph hand extruding a rising 3D glowing spiral time-helix
    that literally SMASHES through a ruby glass "1 HOUR" gate at 60m and coils 2.23
    full 360-deg loops skyward for Nairobi (133.8 min)!
  - Game-of-Thrones miniature 3D city landmarks (Tokyo Tower, Empire State, Oriental
    Pearl, Gateway of India, KICC Nairobi) mechanically rising out of the spinning gears
  - UNFORGETTABLE CLIMAX: 11 sculpted 3D Big Macs rain from above with bouncy physics
    into a sky-high Tokyo stack right beside Nairobi's 1 single Big Mac (11x ratio!)
  - Full-bleed minimal cinema typography (zero bulky dashboard boxes)
  - 720x1280 4x-MSAA Custom GLSL Shaders -> fast CPU CI rendering!

Usage:
    python3 experiments/big_mac_3d_cinema.py --qa auto
    python3 experiments/big_mac_3d_cinema.py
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
ASSETS_JS = ROOT / "assets" / "models" / "chronograph_cinema_assets.js"
OUT_VIDEO = ROOT / "output" / "exp_big_mac_3d_v1.mp4"
HTML_PATH = ROOT / "output" / "exp_big_mac_3d_canvas.html"
QA_DIR = ROOT / "output" / "qa_ep34_big_mac_3d"
TTS_CACHE = ROOT / "output" / "_tts_ep34_big_mac_3d"

NARRATION_BEATS = [
    "One burger costs twelve minutes or two hours.",
    "UBS timed how many minutes an average city worker must work to afford one identical Big Mac.",
    "In Tokyo, Zurich, and New York, you earn that burger in just twelve to fifteen minutes.",
    "Jump over to Shanghai and the exact same meal eats fifty-three minutes off your clock.",
    "In Mumbai and New Delhi, skilled workers trade nearly ninety full minutes for one sandwich.",
    "Now the shock: in Nairobi it takes over two full hours — meaning a Tokyo worker earns eleven burgers before Nairobi earns just one.",
    "How many minutes of work buys your lunch? Drop your number and city, save this, and follow for part 9.",
]
BEAT_GAPS = [0.28, 0.30, 0.32, 0.34, 0.34, 0.30]

NUM_ALIASES = {
    "twelve": ("twelve", "12"),
    "fifteen": ("fifteen", "15"),
    "fifty-three": ("fifty-three", "fifty", "53"),
    "ninety": ("ninety", "90"),
    "eleven": ("eleven", "11", "nairobi"),
}


def load_big_mac_dataset() -> dict[str, dict]:
    assert DATA_CSV.exists(), f"Missing verified CSV: {DATA_CSV}"
    rows: dict[str, dict] = {}
    with DATA_CSV.open("r", encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f):
            rows[row["city_key"].strip()] = {
                "city": row["city"].strip(),
                "code": row["code"].strip(),
                "work_minutes": float(row["work_minutes"]),
                "ratio_vs_tokyo": float(row["ratio_vs_tokyo"]),
            }
    assert abs(rows["tokyo"]["work_minutes"] - 12.2) < 0.05
    assert abs(rows["new_york"]["work_minutes"] - 15.2) < 0.05
    assert abs(rows["shanghai"]["work_minutes"] - 53.4) < 0.05
    assert abs(rows["mumbai"]["work_minutes"] - 88.1) < 0.05
    assert abs(rows["nairobi"]["work_minutes"] - 133.8) < 0.05
    return rows


def build_triggers(bw: list[tuple[float, float]], beat_words: list[list[dict]], total_dur: float) -> dict:
    b0, b1, b2, b3, b4, b5, b6 = beat_words
    t_ubs = bw[1][0]
    t_tyo_nyc = bw[2][0]
    t_shanghai = bw[3][0]
    t_mumbai = bw[4][0]
    t_shatter = c3d.word_time(b5, ("nairobi", "eleven", "two"), bw[5][0] + 1.1, min_t=bw[5][0] + 0.3, aliases=NUM_ALIASES)
    t_cta = bw[6][0]
    t_follow = c3d.word_time(b6, ("follow", "part"), bw[6][1] - 1.6, min_t=t_cta + 1.2)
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
    print(f"[bigmac3d-v3] Total duration = {total_dur:.2f}s | Final hold after t_follow = {total_dur - t_follow:.2f}s")
    for k, v in tr.items():
        print(f"  {k:12s} = {v:.2f}s")
    assert 35.0 <= total_dur <= 42.5, f"Runtime {total_dur:.2f}s outside 35-42.5s"
    assert total_dur - t_follow <= 3.5, f"Final hold too long: {total_dur - t_follow:.2f}s"
    return tr


def build_html(sim: dict) -> str:
    assert ASSETS_JS.exists(), f"Missing Blender-sculpted assets: {ASSETS_JS}"
    three_uri = c3d.THREE_JS_PATH.resolve().as_uri()
    assets_uri = ASSETS_JS.resolve().as_uri()
    sim_json = json.dumps(sim)
    tmpl = f"""<!DOCTYPE html>
<html>
<head>
<meta charset="utf-8" />
<style>
  html, body {{ margin: 0; padding: 0; width: 1080px; height: 1920px; overflow: hidden; background: #03060f; }}
  canvas {{ display: block; width: 1080px; height: 1920px; }}
</style>
</head>
<body>
<canvas id="c" width="1080" height="1920"></canvas>
<script src="{three_uri}"></script>
<script src="{assets_uri}"></script>
<script>
{c3d.CINEMA3D_RUNTIME_JS}
</script>
<script>
(() => {{
  const SIM = __SIM_JSON__;
  const tr = SIM.tr;
  const subs = SIM.subtitles;
  const C = window.Cinema3D;
  const ASSETS = window.CHRONO_ASSETS;

  const studio = C.createCinemaV3("c", {{
    bgHex: 0x030610,
    fogDensity: 0.011,
    fov: 42,
    coneLeft: 0x38eff0,
    coneRight: 0xf59e0b,
  }});
  const {{ ctx, renderer, scene, camera }} = studio;

  // -------------------------------------------------------------------------
  // 1. Giant Skeletonized Obsidian & Brushed-Brass 3D Mechanical Chronograph!
  //    3 Blender-sculpted interlocking involute-tooth gears + 60 raised indices!
  // -------------------------------------------------------------------------
  const chronoGroup = new THREE.Group();
  scene.add(chronoGroup);

  const brassMat    = C.makeCinemaMetalShader({{ color: 0xd49c3d, metalness: 0.92, roughness: 0.22, rimLeft: 0x38eff0, rimRight: 0xffb347 }});
  const copperMat   = C.makeCinemaMetalShader({{ color: 0xb86b35, metalness: 0.90, roughness: 0.26, rimLeft: 0x38eff0, rimRight: 0xff6b81 }});
  const steelMat    = C.makeCinemaMetalShader({{ color: 0x94a3b8, metalness: 0.95, roughness: 0.16, rimLeft: 0x38eff0, rimRight: 0xfde047 }});
  const obsidianMat = C.makeCinemaMetalShader({{ color: 0x0b1224, metalness: 0.80, roughness: 0.28, rimLeft: 0x22d3ee, rimRight: 0xf59e0b }});

  // Outer stepped luxury watch case bezel (R = 6.2)
  const bezelOuter = new THREE.Mesh(new THREE.TorusGeometry(6.35, 0.32, 16, 72), obsidianMat);
  bezelOuter.rotation.x = Math.PI * 0.5;
  bezelOuter.position.y = 0.08;
  chronoGroup.add(bezelOuter);

  const bezelGold = new THREE.Mesh(new THREE.TorusGeometry(6.02, 0.10, 12, 72), brassMat);
  bezelGold.rotation.x = Math.PI * 0.5;
  bezelGold.position.y = 0.26;
  chronoGroup.add(bezelGold);

  // Recessed dark obsidian watch movement floor
  const watchFloor = new THREE.Mesh(new THREE.CylinderGeometry(6.2, 6.5, 0.24, 64), obsidianMat);
  watchFloor.position.y = -0.42;
  chronoGroup.add(watchFloor);
  C.addFloorGlowPool(scene, 0, 0, 8.2, [245, 184, 46], 0.28);

  // 3 Real Blender-Sculpted Interlocking Precision Brass Clockwork Gears!
  const gear24 = new THREE.Mesh(C.unpackBlenderMesh(ASSETS.gear24), brassMat);
  gear24.position.set(0.0, -0.14, 0.0);
  const gear16 = new THREE.Mesh(C.unpackBlenderMesh(ASSETS.gear16), copperMat);
  gear16.position.set(3.20 + 2.13 - 0.12, -0.14, 0.0); // mathematically meshed pitch circles!
  const gear12 = new THREE.Mesh(C.unpackBlenderMesh(ASSETS.gear12), steelMat);
  gear12.position.set(-3.20 - 1.60 + 0.10, -0.14, 0.0);
  // Secondary balance wheel gear at rear
  const gear12b = new THREE.Mesh(C.unpackBlenderMesh(ASSETS.gear12), brassMat);
  gear12b.position.set(0.0, -0.14, -3.20 - 1.60 + 0.10);
  chronoGroup.add(gear24, gear16, gear12, gear12b);

  // Smoked translucent sapphire watch crystal over the gears!
  const crystalDial = new THREE.Mesh(
    new THREE.CircleGeometry(5.95, 64),
    new THREE.MeshBasicMaterial({{ color: 0x071226, transparent: true, opacity: 0.42 }})
  );
  crystalDial.rotation.x = -Math.PI * 0.5;
  crystalDial.position.y = 0.04;
  chronoGroup.add(crystalDial);

  // 60 Raised Metallic Chronograph Minute Indices (12 o'clock = -Z, sweeping clockwise!)
  const tickSmallGeo = new THREE.BoxGeometry(0.055, 0.08, 0.34);
  const tickMajorGeo = new THREE.BoxGeometry(0.11,  0.12, 0.62);
  for (let m = 0; m < 60; m++) {{
    const ang = (m / 60) * Math.PI * 2;
    const isMajor = (m % 5 === 0);
    const r = isMajor ? 5.42 : 5.56;
    const tk = new THREE.Mesh(isMajor ? tickMajorGeo : tickSmallGeo, isMajor ? brassMat : steelMat);
    tk.position.set(Math.sin(ang) * r, 0.12, -Math.cos(ang) * r);
    tk.rotation.y = -ang;
    chronoGroup.add(tk);
  }}

  // Luminous Chronograph Sweep Hand (rotates smoothly around center pinion!)
  const handGroup = new THREE.Group();
  handGroup.position.y = 0.24;
  const handBlade = new THREE.Mesh(new THREE.BoxGeometry(0.11, 0.06, 5.4), new THREE.MeshBasicMaterial({{ color: 0xfde047 }}));
  handBlade.position.z = -2.5;
  const handPinion = new THREE.Mesh(new THREE.CylinderGeometry(0.32, 0.36, 0.26, 20), brassMat);
  handGroup.add(handBlade, handPinion);
  chronoGroup.add(handGroup);

  // Expanding golden shockwave ring when exploded Big Mac slams together at Frame 0!
  const shockRing = new THREE.Mesh(
    new THREE.TorusGeometry(1.0, 0.055, 10, 48),
    new THREE.MeshBasicMaterial({{ color: 0xf5b82e, transparent: true, opacity: 0.0, blending: THREE.AdditiveBlending }})
  );
  shockRing.rotation.x = Math.PI * 0.5;
  shockRing.position.y = 0.25;
  scene.add(shockRing);

  // -------------------------------------------------------------------------
  // 2. Glowing Ruby Glass "1 HOUR (60 MIN) BARRIER GATE" at 12 O'Clock -> SHATTERS!
  // -------------------------------------------------------------------------
  const gateGroup = new THREE.Group();
  const gateGeo = new THREE.BoxGeometry(0.16, 2.2, 4.2);
  const gateMesh = new THREE.Mesh(
    gateGeo,
    C.makeXRayShader({{ color: 0xff3b5c, core: 0x450615, opacity: 0.85, power: 1.6 }})
  );
  const gateWire = new THREE.LineSegments(
    new THREE.EdgesGeometry(gateGeo),
    new THREE.LineBasicMaterial({{ color: 0xff6b81, transparent: true, opacity: 0.95 }})
  );
  gateGroup.add(gateMesh, gateWire);
  gateGroup.position.set(0.0, 1.25, -3.55);
  scene.add(gateGroup);

  const shardBurst60 = C.createShardBurst(scene, new THREE.Vector3(0.0, 1.4, -3.55), 52, [0xff3b5c, 0xfde047, 0xff8fa3, 0xf97316]);
  const shardBurst11x = C.createShardBurst(scene, new THREE.Vector3(-2.4, 4.0, 0.5), 54, [0xf5b82e, 0x22c55e, 0x38eff0, 0xff3b5c]);

  // -------------------------------------------------------------------------
  // 3. Silky-Smooth Rising 3D Luminous Time-Helix Tube (0 -> 133.8 MIN = 2.23 VERTICAL LOOPS!)
  //    Single TubeGeometry with vertex color gradient + setDrawRange reveal (zero stair-stepping!)
  // -------------------------------------------------------------------------
  const MAX_MIN = 133.8;
  const HELIX_R = 4.65;
  const LOOP_RISE = 2.05; // vertical climb per 60-minute revolution!
  const HELIX_TUBULAR = 240;
  const HELIX_RADIAL = 8;

  const helixPts = [];
  for (let i = 0; i <= HELIX_TUBULAR; i++) {{
    const minVal = (i / HELIX_TUBULAR) * MAX_MIN;
    const ang = (minVal / 60.0) * Math.PI * 2;
    const y = 0.24 + (minVal / 60.0) * LOOP_RISE;
    helixPts.push(new THREE.Vector3(Math.sin(ang) * HELIX_R, y, -Math.cos(ang) * HELIX_R));
  }}
  const helixCurve = new THREE.CatmullRomCurve3(helixPts);
  const helixGeo = new THREE.TubeGeometry(helixCurve, HELIX_TUBULAR, 0.105, HELIX_RADIAL, false);
  // Assign smooth vertex colors along the helical time curve (emerald -> cyan -> gold -> orange -> crimson!)
  const hPos = helixGeo.attributes.position;
  const hColors = new Float32Array(hPos.count * 3);
  const cTmp = new THREE.Color();
  const cEm = new THREE.Color(0x22c55e), cCy = new THREE.Color(0x38eff0),
        cGd = new THREE.Color(0xf5b82e), cOr = new THREE.Color(0xf97316), cCr = new THREE.Color(0xff3b5c);
  const ringVerts = HELIX_RADIAL + 1;
  for (let i = 0; i <= HELIX_TUBULAR; i++) {{
    const minVal = (i / HELIX_TUBULAR) * MAX_MIN;
    if (minVal < 12.2) cTmp.copy(cEm);
    else if (minVal < 15.2) cTmp.copy(cEm).lerp(cCy, (minVal - 12.2) / 3.0);
    else if (minVal < 53.4) cTmp.copy(cCy).lerp(cGd, (minVal - 15.2) / 38.2);
    else if (minVal < 88.1) cTmp.copy(cGd).lerp(cOr, (minVal - 53.4) / 34.7);
    else cTmp.copy(cOr).lerp(cCr, Math.min(1, (minVal - 88.1) / 36.0));
    for (let j = 0; j < ringVerts; j++) {{
      const idx = (i * ringVerts + j) * 3;
      if (idx + 2 < hColors.length) {{
        hColors[idx] = cTmp.r; hColors[idx + 1] = cTmp.g; hColors[idx + 2] = cTmp.b;
      }}
    }}
  }}
  helixGeo.setAttribute("color", new THREE.BufferAttribute(hColors, 3));
  const helixMesh = new THREE.Mesh(
    helixGeo,
    new THREE.MeshBasicMaterial({{ vertexColors: true, transparent: true, opacity: 0.94 }})
  );
  scene.add(helixMesh);

  // -------------------------------------------------------------------------
  // 4. Game-of-Thrones Mechanical Pop-Up 3D Landmarks on Telescopic Brass Pillars!
  // -------------------------------------------------------------------------
  function helixPos(minVal, radOff = 0) {{
    const ang = (minVal / 60.0) * Math.PI * 2;
    const r = HELIX_R + radOff;
    return new THREE.Vector3(Math.sin(ang) * r, 0.24 + (minVal / 60.0) * LOOP_RISE, -Math.cos(ang) * r);
  }}

  const landmarkDefs = [
    {{ key: "tokyo",    name: "TOKYO",    min:  12.2, sub: "12.2 MIN",  asset: "tokyoTower",    col: 0x22c55e, hex: "#22C55E", revealT: tr.t_tyo_nyc - 0.5 }},
    {{ key: "new_york", name: "NEW YORK", min:  15.2, sub: "15.2m · YOU?", asset: "empireState", col: 0x38eff0, hex: "#38EFF0", revealT: tr.t_tyo_nyc + 0.6 }},
    {{ key: "shanghai", name: "SHANGHAI", min:  53.4, sub: "53.4 MIN",  asset: "orientalPearl", col: 0xf5b82e, hex: "#F5B82E", revealT: tr.t_shanghai - 0.3 }},
    {{ key: "mumbai",   name: "MUMBAI",   min:  88.1, sub: "88.1 MIN",  asset: "gatewayIndia",  col: 0xf97316, hex: "#F97316", revealT: tr.t_mumbai - 0.3 }},
    {{ key: "nairobi",  name: "NAIROBI",  min: 133.8, sub: "133.8 MIN (11x!)", asset: "kiccNairobi", col: 0xff3b5c, hex: "#FF3B5C", revealT: tr.t_shatter }},
  ];
  const landmarks = [];
  const pinMat = C.makeCinemaMetalShader({{ color: 0xd49c3d, metalness: 0.92, roughness: 0.22 }});
  for (const ld of landmarkDefs) {{
    const mat = C.makeCinemaMetalShader({{ color: ld.col, emissive: ld.col, metalness: 0.72, roughness: 0.24 }});
    mat.uniforms.uEmissive.value.multiplyScalar(0.18);
    const group = new THREE.Group();
    const pos = helixPos(ld.min, -0.78);
    const dialY = 0.08;
    const hLift = Math.max(0.25, pos.y - dialY);
    // Mechanical brass telescopic clockwork support pin + base collar rising right out of the dial!
    const pin = new THREE.Mesh(new THREE.CylinderGeometry(0.065, 0.11, hLift, 12), pinMat);
    pin.position.set(pos.x, dialY + hLift * 0.5, pos.z);
    const collar = new THREE.Mesh(new THREE.CylinderGeometry(0.46, 0.52, 0.12, 20), obsidianMat);
    collar.position.set(pos.x, pos.y, pos.z);
    const collarRing = new THREE.Mesh(new THREE.TorusGeometry(0.48, 0.035, 8, 24), new THREE.MeshBasicMaterial({{ color: ld.col }}));
    collarRing.rotation.x = Math.PI * 0.5;
    collarRing.position.set(pos.x, pos.y + 0.06, pos.z);

    const mesh = new THREE.Mesh(C.unpackBlenderMesh(ASSETS[ld.asset]), mat);
    mesh.position.set(pos.x, pos.y + 0.06, pos.z);
    group.add(pin, collar, collarRing, mesh);
    group.visible = false;
    scene.add(group);
    landmarks.push({{ ...ld, group, mesh, pin, collar, collarRing, basePos: pos, dialY, hLift }});
  }}

  // -------------------------------------------------------------------------
  // 5. Blender-Sculpted Gourmet Big Mac Factory:
  //    (A) Hero Exploded-View Big Mac at Frame 0 -> slams together on center dial!
  //    (B) Climax 11-vs-1 Gravity-Drop Big Mac Stack (11 Tokyo Burgers vs 1 Nairobi!)
  // -------------------------------------------------------------------------
  const bunGeo     = C.unpackBlenderMesh(ASSETS.bunTop);
  const pattyGeo   = C.unpackBlenderMesh(ASSETS.patty);
  const cheeseGeo  = C.unpackBlenderMesh(ASSETS.cheese);
  const lettuceGeo = C.unpackBlenderMesh(ASSETS.lettuce);
  const botBunGeo  = new THREE.CylinderGeometry(0.95, 0.88, 0.24, 24);
  const midBunGeo  = new THREE.CylinderGeometry(0.92, 0.92, 0.14, 24);
  const seedGeo    = new THREE.SphereGeometry(0.042, 6, 5);

  const bunShader     = C.makeOrganicFoodShader({{ topColor: 0x8a3d0a, botColor: 0xd9923b, spec: 0.52, rough: 0.36, grain: 0.09 }});
  const pattyShader   = C.makeOrganicFoodShader({{ topColor: 0x3b180b, botColor: 0x5c2b16, spec: 0.26, rough: 0.68, grain: 0.14 }});
  const cheeseShader  = C.makeOrganicFoodShader({{ topColor: 0xffb703, botColor: 0xe68a00, spec: 0.68, rough: 0.22, grain: 0.03 }});
  const lettuceShader = C.makeOrganicFoodShader({{ topColor: 0x2ec449, botColor: 0x168030, spec: 0.35, rough: 0.45, grain: 0.06 }});
  const seedMat       = new THREE.MeshBasicMaterial({{ color: 0xfef3c7 }});

  function buildGourmetBurger(scale = 1.0, trackLayers = false) {{
    const g = new THREE.Group();
    const layers = [];
    const addL = (mesh, restY, rotY = 0) => {{
      mesh.position.y = restY;
      mesh.rotation.y = rotY;
      g.add(mesh);
      if (trackLayers) layers.push({{ mesh, restY }});
    }};
    addL(new THREE.Mesh(botBunGeo, bunShader), 0.12);
    addL(new THREE.Mesh(pattyGeo, pattyShader), 0.34);
    addL(new THREE.Mesh(cheeseGeo, cheeseShader), 0.48, 0.42);
    addL(new THREE.Mesh(lettuceGeo, lettuceShader), 0.56, 0.2);
    addL(new THREE.Mesh(midBunGeo, bunShader), 0.68);
    addL(new THREE.Mesh(pattyGeo, pattyShader), 0.88, 0.9);
    addL(new THREE.Mesh(cheeseGeo, cheeseShader), 1.02, 1.15);
    addL(new THREE.Mesh(lettuceGeo, lettuceShader), 1.10, 1.7);

    const crownGroup = new THREE.Group();
    crownGroup.add(new THREE.Mesh(bunGeo, bunShader));
    for (let s = 0; s < 14; s++) {{
      const phi = 0.26 + (s % 3) * 0.24, theta = s * 2.39996;
      const sd = new THREE.Mesh(seedGeo, seedMat);
      sd.position.set(Math.sin(phi)*Math.cos(theta)*0.96, Math.cos(phi)*0.64, Math.sin(phi)*Math.sin(theta)*0.96);
      sd.scale.set(1.2, 0.5, 0.8);
      crownGroup.add(sd);
    }}
    addL(crownGroup, 1.24);
    g.scale.setScalar(scale);
    return {{ group: g, layers }};
  }}

  // Hero Center Exploded-View Big Mac (starts exploded cleanly above brass gears at Frame 0 -> slams together!)
  const heroBurger = buildGourmetBurger(1.28, true);
  heroBurger.group.position.set(0, 0.40, 0);
  scene.add(heroBurger.group);

  // CLIMAX 11-vs-1 SHOWDOWN: 11 Tokyo Big Macs dropping into a towering column vs 1 Nairobi Big Mac!
  const showdownGroup = new THREE.Group();
  showdownGroup.visible = false;
  scene.add(showdownGroup);

  const tokyoStack = [];
  const BURGER_H = 0.72;
  const TYO_SCALE = 0.58;
  for (let k = 0; k < 11; k++) {{
    const b = buildGourmetBurger(TYO_SCALE, false);
    b.group.position.set(-2.05, 0.32 + k * BURGER_H, 0.45);
    showdownGroup.add(b.group);
    tokyoStack.push({{ group: b.group, restY: 0.32 + k * BURGER_H, idx: k }});
  }}
  // Single lone Nairobi Big Mac on the right!
  const nairobiBurger = buildGourmetBurger(0.64, false);
  nairobiBurger.group.position.set(2.05, 0.32, 0.45);
  showdownGroup.add(nairobiBurger.group);

  // Glowing pedestal rings under the 11-vs-1 showdown burgers
  const tyoRing = new THREE.Mesh(new THREE.TorusGeometry(0.98, 0.042, 10, 42), new THREE.MeshBasicMaterial({{ color: 0x22c55e }}));
  tyoRing.rotation.x = Math.PI * 0.5; tyoRing.position.set(-2.05, 0.28, 0.45);
  const nboRing = new THREE.Mesh(new THREE.TorusGeometry(0.98, 0.042, 10, 42), new THREE.MeshBasicMaterial({{ color: 0xff3b5c }}));
  nboRing.rotation.x = Math.PI * 0.5; nboRing.position.set( 2.05, 0.28, 0.45);
  showdownGroup.add(tyoRing, nboRing);

  // Subtle floating dust particles for depth
  const dPos = new Float32Array(120 * 3);
  for (let i = 0; i < 120; i++) {{
    const a = i * 2.39996, r = 3.5 + (i * 19 % 14);
    dPos[i*3] = Math.cos(a) * r; dPos[i*3+1] = 0.6 + (i * 29 % 140) * 0.1; dPos[i*3+2] = Math.sin(a) * r;
  }}
  const dGeo = new THREE.BufferGeometry();
  dGeo.setAttribute("position", new THREE.BufferAttribute(dPos, 3));
  const dust = new THREE.Points(dGeo, new THREE.PointsMaterial({{
    map: C.makeRadialGlowTexture(255, 225, 150, 0.9), size: 0.22, transparent: true, opacity: 0.34, blending: THREE.AdditiveBlending, depthWrite: false,
  }}));
  scene.add(dust);

  // -------------------------------------------------------------------------
  // 6. Multi-Shot Cinema Camera Rig: Exploded Macro -> Gear Sweep -> 60m Smash -> 11-vs-1 Stack!
  // -------------------------------------------------------------------------
  const tBreak60 = tr.t_mumbai + 0.9;
  const SHOTS = [
    {{ t: 0.0,               pos: [ 0.0,  5.0, 11.4], target: [ 0.0,  2.1,  0.0], fov: 42, roll:  0.00 }}, // Frame 0: Full Exploded Big Mac hovering cleanly over spinning brass gears!
    {{ t: tr.t_ubs,          pos: [ 3.0,  5.8,  9.2], target: [ 0.0,  1.2,  0.0], fov: 42, roll:  0.03 }}, // Rise above spinning chronograph as burger slams together!
    {{ t: tr.t_tyo_nyc,      pos: [ 4.2,  7.4,  9.4], target: [ 1.4,  0.7, -2.2], fov: 41, roll: -0.04 }}, // Track Tokyo (12.2m) & NYC (15.2m) slices + landmarks!
    {{ t: tr.t_shanghai,     pos: [-6.6,  8.0, 10.6], target: [-0.8,  1.2, -1.0], fov: 42, roll:  0.04 }}, // Dynamic Dutch-angle orbit across Shanghai 320-deg sweep!
    {{ t: tr.t_mumbai,       pos: [ 2.2,  5.0,  8.4], target: [ 0.0,  1.6, -3.2], fov: 41, roll: -0.03 }}, // Lock on 12 o'clock Ruby Glass 60-MIN Barrier Gate!
    {{ t: tBreak60 + 1.4,    pos: [ 6.8,  8.6, 12.6], target: [ 0.0,  2.4,  0.0], fov: 43, roll:  0.04 }}, // Spiral crane UP to Level 2 (Mumbai 88.1m)!
    {{ t: tr.t_shatter,      pos: [ 0.4,  6.2, 16.4], target: [ 0.0,  4.0,  0.0], fov: 44, roll:  0.00 }}, // Pull back as Nairobi spirals 2.23 loops + 11 BURGERS DROP!
    {{ t: tr.t_cta,          pos: [ 0.0,  5.8, 17.8], target: [ 0.0,  4.1,  0.0], fov: 44, roll:  0.00 }}, // Monumental 11-vs-1 Big Mac Stack cleanly below header!
    {{ t: tr.total_dur,      pos: [-1.8,  6.1, 18.0], target: [ 0.0,  4.1,  0.0], fov: 44, roll:  0.00 }},
  ];

  // Smooth chronological minute progress synced to voiceover beats!
  function evalCurrentMinutes(t) {{
    if (t < tr.t_tyo_nyc) return C.lerp(0.0, 12.2, C.easeOutCubic(C.clamp(t / tr.t_tyo_nyc, 0, 1)));
    if (t < tr.t_shanghai) return C.lerp(12.2, 15.2, C.easeOutCubic(C.clamp((t - tr.t_tyo_nyc) / 2.2, 0, 1)));
    if (t < tr.t_mumbai) return C.lerp(15.2, 53.4, C.easeInOutCubic(C.clamp((t - tr.t_shanghai) / 2.8, 0, 1)));
    if (t < tr.t_shatter) return C.lerp(53.4, 88.1, C.easeInOutCubic(C.clamp((t - tr.t_mumbai) / 2.8, 0, 1)));
    return C.lerp(88.1, 133.8, C.easeOutCubic(C.clamp((t - tr.t_shatter) / 2.4, 0, 1)));
  }}

  window.renderFrame = function(t) {{
    const curMin = evalCurrentMinutes(t);
    const broke60 = curMin >= 60.0;
    const isClimax = t >= tr.t_shatter;

    // 1. Interlocking mechanical gears counter-rotate at EXACT pitch ratios!
    const masterAng = (curMin / 60.0) * Math.PI * 2 + t * 0.25;
    gear24.rotation.y = -masterAng;
    gear16.rotation.y =  masterAng * (24 / 16) + 0.12;
    gear12.rotation.y =  masterAng * (24 / 12) + 0.18;
    gear12b.rotation.y = masterAng * (24 / 12) + 0.08;

    // Luminous chronograph sweep hand
    const handAng = (curMin / 60.0) * Math.PI * 2;
    handGroup.rotation.y = -handAng;
    handBlade.material.color.setHex(isClimax ? 0xff3b5c : (broke60 ? 0xf97316 : 0xfde047));

    // 2. Frame 0 Exploded-View Gourmet Big Mac -> Elastic Slam Assembly at t=0.55..1.35s!
    const slamU = C.clamp((t - 0.55) / 0.72, 0, 1);
    const explodeAmt = 1.0 - C.easeOutBack(slamU);
    for (let i = 0; i < heroBurger.layers.length; i++) {{
      const ly = heroBurger.layers[i];
      ly.mesh.position.y = ly.restY + explodeAmt * (0.14 + i * 0.21);
    }}
    // Elastic squash-and-stretch on impact!
    const impDt = t - 1.24;
    let sqY = 1.0, sqXZ = 1.0;
    if (impDt >= 0 && impDt < 0.6) {{
      const osc = Math.exp(-impDt * 9.0) * Math.sin(impDt * 24.0);
      sqY = 1.0 - osc * 0.18;
      sqXZ = 1.0 + osc * 0.12;
    }}
    heroBurger.group.scale.set(1.28 * sqXZ, 1.28 * sqY, 1.28 * sqXZ);
    heroBurger.group.rotation.y = t * 0.85;
    // Fade center burger out cleanly when the 11-vs-1 showdown erupts so stage stays crisp!
    heroBurger.group.visible = !isClimax;

    // Golden impact shockwave ring across the brass clock face!
    if (impDt >= 0 && impDt < 1.2) {{
      const uS = impDt / 1.2;
      shockRing.scale.setScalar(1.2 + uS * 5.2);
      shockRing.material.opacity = (1.0 - uS) * 0.85;
    }} else {{
      shockRing.material.opacity = 0.0;
    }}

    // 3. 1-Hour Ruby Glass Barrier Gate -> SHATTERS the instant clock crosses 60.0m!
    gateGroup.visible = !broke60;
    gateMesh.material.uniforms.uTime.value = t;
    shardBurst60.update(t, tBreak60);
    shardBurst11x.update(t, tr.t_shatter);

    // 4. Silky-Smooth Rising 3D Spiral Time-Helix Tube (continuous setDrawRange reveal!)
    const activeSegs = Math.max(0, Math.min(HELIX_TUBULAR, Math.floor((curMin / MAX_MIN) * HELIX_TUBULAR)));
    helixGeo.setDrawRange(0, activeSegs * HELIX_RADIAL * 6);
    helixMesh.visible = activeSegs > 0;

    // 5. Game-of-Thrones Mechanical Pop-Up City Landmarks on Brass Telescopic Pillars!
    for (const lm of landmarks) {{
      const p = C.clamp((t - lm.revealT) / 0.85, 0, 1);
      const show = p > 0.01 && !isClimax;
      lm.group.visible = show;
      if (show) {{
        const sc = C.easeOutBack(p) * 0.82;
        lm.mesh.scale.set(sc, sc, sc);
        lm.mesh.rotation.y = t * 0.45;
        const pRise = C.easeOutCubic(p);
        lm.pin.scale.y = Math.max(0.01, pRise);
        lm.pin.position.y = lm.dialY + (lm.hLift * pRise) * 0.5;
      }}
    }}

    // 6. CLIMAX 11-vs-1 BIG MAC GRAVITY DROP! (11 Tokyo burgers rain down beside 1 Nairobi burger!)
    let droppedCount = 0;
    if (isClimax) {{
      showdownGroup.visible = true;
      const cDt = t - tr.t_shatter;
      for (const tb of tokyoStack) {{
        const bStart = 0.12 + tb.idx * 0.24; // rapid rhythmic cascade!
        const bDt = cDt - bStart;
        if (bDt < 0) {{
          tb.group.visible = false;
        }} else {{
          tb.group.visible = true;
          const fallU = C.clamp(bDt / 0.34, 0, 1);
          const fallEase = fallU * fallU; // real gravity acceleration!
          const startY = tb.restY + 7.5;
          let y = C.lerp(startY, tb.restY, fallEase);
          let sy = 1.0, sxz = 1.0;
          if (bDt >= 0.34) {{
            droppedCount++;
            const bounceDt = bDt - 0.34;
            if (bounceDt < 0.45) {{
              const bo = Math.exp(-bounceDt * 11.0) * Math.sin(bounceDt * 28.0);
              sy = 1.0 - bo * 0.22;
              sxz = 1.0 + bo * 0.14;
            }}
          }}
          tb.group.position.y = y;
          tb.group.scale.set(TYO_SCALE * sxz, TYO_SCALE * sy, TYO_SCALE * sxz);
          tb.group.rotation.y = t * 0.75 + tb.idx * 0.35;
        }}
      }}
      nairobiBurger.group.rotation.y = -t * 0.75;
    }} else {{
      showdownGroup.visible = false;
    }}

    dust.rotation.y = t * 0.03;

    // Cinematic camera rig with banking roll + 60m shatter & 11x drop shakes!
    C.evalCameraRigV3(camera, SHOTS, t, [[tBreak60, 0.34, 0.34], [tr.t_shatter, 0.28, 0.26]]);

    renderer.render(scene, camera);
    C.compositeV3(studio, 0.22, 4);

    // Minimal Hairline 3D-Tracked Callouts (ZERO bulky dashboard boxes!)
    const tags = [];
    if (!isClimax) {{
      if (t < tr.t_tyo_nyc) {{
        const pCenter = C.project3D(new THREE.Vector3(0, 4.0, 0), camera);
        tags.push({{ pt: pCenter, title: "1 IDENTICAL BIG MAC", sub: "SAME SANDWICH · DIFFERENT WORLD", borderCol: "#F5B82E" }});
      }} else {{
        for (const lm of landmarks) {{
          if (t < lm.revealT + 0.15) continue;
          const pt = C.project3D(lm.basePos.clone().add(new THREE.Vector3(0, 1.95, 0)), camera);
          tags.push({{ pt, title: lm.name, sub: lm.sub, borderCol: lm.hex }});
        }}
        if (!broke60 && t >= tr.t_shanghai + 0.5) {{
          const pGate = C.project3D(new THREE.Vector3(0, 2.3, -3.55), camera);
          tags.push({{ pt: pGate, title: "1 FULL HOUR (60m)", sub: "BARRIER ABOUT TO BREAK", borderCol: "#FF3B5C", fillCol: "rgba(64, 8, 22, 0.84)" }});
        }}
      }}
    }} else {{
      const topIdx = Math.max(0, droppedCount - 1);
      const topY = 0.85 + Math.min(10, topIdx) * BURGER_H;
      const pTyo = C.project3D(new THREE.Vector3(-0.35, topY - 0.10, 0.45), camera);
      const pNbo = C.project3D(new THREE.Vector3( 2.05, 1.65, 0.45), camera);
      tags.push({{ pt: pTyo, title: `TOKYO: ${{Math.max(1, droppedCount)}} BIG MACS`, sub: "12.2 MIN EACH (IN 134 MIN)", borderCol: "#22C55E", fillCol: "rgba(6, 36, 20, 0.88)" }});
      tags.push({{ pt: pNbo, title: "NAIROBI: 1 BIG MAC", sub: "133.8 MIN (2.23 FULL HOURS!)", borderCol: "#FF3B5C", fillCol: "rgba(68, 8, 22, 0.88)" }});
    }}
    C.drawCinemaCallouts(ctx, tags);

    // Full-Bleed Minimal Cinema Header (ZERO clunky telemetry box or bottom 4-card dashboard!)
    C.drawMinimalCinemaHeader(ctx, {{
      seriesBadge: "YOU vs 8 BILLION #8",
      badgeColor: "#F5B82E",
      badgeW: 292,
      liveStat: `${{curMin.toFixed(1)}} MIN`,
      liveStatColor: isClimax ? "#FF3B5C" : "#F5B82E",
      leftStat: isClimax ? "11 BURGERS" : "12.2 MIN",
      leftColor: "#22C55E",
      rightStat: isClimax ? "1 BURGER" : "2+ HRS",
      rightColor: "#FF3B5C",
      subhead: isClimax ? "IN 134 MINUTES: 11 BIG MACS IN TOKYO vs 1 IN NAIROBI" : "HOW MANY MINUTES OF WORK BUYS ONE BIG MAC?",
    }});

    C.drawCinemaCaptions(
      ctx, t, subs,
      isClimax ? "#FF5C77" : "#F5B82E",
      t >= tr.t_cta ? "DROP YOUR CITY + WORK MINUTES · FOLLOW FOR #9" : null
    );
    C.drawFooter(ctx, "Source: UBS Prices & Earnings Purchasing Power Index | @movingdata_k6q");
  }};
}})();
</script>
</body>
</html>"""
    return tmpl.replace("__SIM_JSON__", sim_json)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--qa", default=None, help="'auto' or comma timestamps e.g. 0.1,16,22,35")
    parser.add_argument("--workers", type=int, default=None)
    args = parser.parse_args()

    data = load_big_mac_dataset()
    voice_stereo, bw, beat_words, subtitles, total_dur = c3d.build_voice_and_subtitles(
        NARRATION_BEATS, BEAT_GAPS, TTS_CACHE
    )
    tr = build_triggers(bw, beat_words, total_dur)
    sim = {"tr": tr, "subtitles": subtitles, "data": data}
    html = build_html(sim)

    qa_times = [
        ("qa_01_frame0_exploded_mac.png", 0.15),
        ("qa_02_chronograph_shanghai.png", tr["t_shanghai"] + 1.8),
        ("qa_03_mumbai_break_60m.png", tr["t_mumbai"] + 2.0),
        ("qa_04_nairobi_11vs1_stack.png", tr["t_cta"] + 1.2),
    ]

    if args.qa:
        c3d.render_cinema3d_video(html, HTML_PATH, OUT_VIDEO, QA_DIR, qa_times, None, total_dur, qa_only=args.qa)
        return

    t_break_60 = tr["t_mumbai"] + 0.9
    chime_events = [
        (1.24, 523.25, 0.95),
        (tr["t_tyo_nyc"], 587.33, 0.80),
        (tr["t_shanghai"], 659.25, 0.85),
        (tr["t_mumbai"], 493.88, 0.88),
        (tr["t_cta"], 783.99, 0.88),
    ]
    # Rhythmic frame-exact impact clicks as each of the 11 Tokyo Big Macs lands on the stack!
    pulse_events = [tr["t_shatter"] + 0.46 + k * 0.24 for k in range(11)]
    audio = c3d.synthesize_cinema_mix(
        voice_stereo,
        chime_events=chime_events,
        shatter_times=[t_break_60, tr["t_shatter"]],
        pulse_events=pulse_events,
        bpm=120.0,
    )
    c3d.render_cinema3d_video(html, HTML_PATH, OUT_VIDEO, QA_DIR, qa_times, audio, total_dur, workers=args.workers)


if __name__ == "__main__":
    main()
