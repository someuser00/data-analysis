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
    bgHex: 0x040712,
    fogDensity: 0.012,
    exposure: 0.94,
    rimColor: 0xf59e0b,
    envRight: 0xffb347,
    archWarm: 0x7a480c,
    coneRight: 0xf59e0b,
  }});
  const {{ ctx, glCanvas, renderer, scene, camera, dust, rimWarm, brushedMetalTex, envTex }} = studio;

  // -------------------------------------------------------------------------
  // 1. Gourmet Procedural Textured Sculpted 3D Big Mac Burger Factory
  // -------------------------------------------------------------------------
  function makeBunTexture() {{
    const c = document.createElement("canvas");
    c.width = 256; c.height = 256;
    const g = c.getContext("2d");
    const gr = g.createLinearGradient(0, 0, 0, 256);
    gr.addColorStop(0.0, "#7c3808"); // rich caramelized toasted brioche crown
    gr.addColorStop(0.42, "#b56218");
    gr.addColorStop(0.82, "#d89a44"); // warm baked lower rim
    gr.addColorStop(1.0, "#b87628");
    g.fillStyle = gr;
    g.fillRect(0, 0, 256, 256);
    for (let i = 0; i < 900; i++) {{
      const x = (i * 53) % 256, y = (i * 97) % 256;
      g.fillStyle = i % 2 ? "rgba(70,28,5,0.16)" : "rgba(255,220,160,0.09)";
      g.fillRect(x, y, 3, 2);
    }}
    const tx = new THREE.CanvasTexture(c);
    tx.encoding = THREE.sRGBEncoding;
    return tx;
  }}

  function makePattyTexture() {{
    const c = document.createElement("canvas");
    c.width = 256; c.height = 256;
    const g = c.getContext("2d");
    g.fillStyle = "#4a2212";
    g.fillRect(0, 0, 256, 256);
    for (let i = 0; i < 1200; i++) {{
      const x = (i * 41) % 256, y = (i * 83) % 256;
      g.fillStyle = i % 3 === 0 ? "rgba(24,10,5,0.45)" : "rgba(115,62,36,0.28)";
      g.fillRect(x, y, 4, 3);
    }}
    g.strokeStyle = "rgba(20, 8, 4, 0.55)";
    g.lineWidth = 7;
    for (let y = 16; y < 256; y += 36) {{
      g.beginPath(); g.moveTo(0, y); g.lineTo(256, y + 18); g.stroke();
    }}
    const tx = new THREE.CanvasTexture(c);
    tx.encoding = THREE.sRGBEncoding;
    return tx;
  }}

  const bunTex = makeBunTexture();
  const pattyTex = makePattyTexture();
  const bunMat = new THREE.MeshStandardMaterial({{
    map: bunTex, bumpMap: bunTex, bumpScale: 0.03,
    roughness: 0.36, metalness: 0.04, envMapIntensity: 0.9,
  }});
  const pattyMat = new THREE.MeshStandardMaterial({{
    map: pattyTex, bumpMap: pattyTex, bumpScale: 0.06,
    roughness: 0.68, metalness: 0.08, envMapIntensity: 0.7,
  }});
  const cheeseMat = new THREE.MeshStandardMaterial({{
    color: 0xffb81c, emissive: 0x5c3000, emissiveIntensity: 0.16,
    roughness: 0.24, metalness: 0.05, envMapIntensity: 1.2,
  }});
  const lettuceMat = new THREE.MeshStandardMaterial({{
    color: 0x34d349, roughness: 0.42, metalness: 0.02, envMapIntensity: 0.85,
  }});
  const sauceMat = new THREE.MeshStandardMaterial({{
    color: 0xf4a261, roughness: 0.18, metalness: 0.04, envMapIntensity: 1.2,
  }});
  const seedMat = new THREE.MeshStandardMaterial({{
    color: 0xfff8dc, roughness: 0.32, metalness: 0.05,
  }});

  // Sculpted organic wavy lettuce geometry (displaced vertices for real leaf ruffles!)
  function makeRuffledLettuceGeo(radius) {{
    const geo = new THREE.CylinderGeometry(radius, radius * 0.94, 0.09, 32, 2);
    const pos = geo.attributes.position;
    for (let i = 0; i < pos.count; i++) {{
      const vx = pos.getX(i), vy = pos.getY(i), vz = pos.getZ(i);
      const r = Math.hypot(vx, vz);
      if (r > radius * 0.45) {{
        const a = Math.atan2(vz, vx);
        const wave = Math.sin(a * 9) * 0.065 + Math.cos(a * 5) * 0.035;
        const radial = 1.0 + Math.sin(a * 7) * 0.085;
        pos.setXYZ(i, vx * radial, vy + wave, vz * radial);
      }}
    }}
    geo.computeVertexNormals();
    return geo;
  }}

  // Draped melted cheddar square with softly sagging molten corners!
  function makeMeltedCheeseGeo(size) {{
    const geo = new THREE.BoxGeometry(size, 0.055, size, 6, 1, 6);
    const pos = geo.attributes.position;
    for (let i = 0; i < pos.count; i++) {{
      const vx = pos.getX(i), vy = pos.getY(i), vz = pos.getZ(i);
      const d = Math.hypot(vx, vz) / (size * 0.71);
      const droop = Math.max(0, d - 0.62) * 0.34;
      pos.setY(i, vy - droop * droop * 1.4);
    }}
    geo.computeVertexNormals();
    return geo;
  }}

  // Beveled bun & patty profiles via LatheGeometry
  function makeBeveledDiscGeo(r, h, bevel = 0.06, segs = 28) {{
    const pts = [
      new THREE.Vector2(0.0, -h * 0.5),
      new THREE.Vector2(r - bevel, -h * 0.5),
      new THREE.Vector2(r, -h * 0.5 + bevel),
      new THREE.Vector2(r,  h * 0.5 - bevel),
      new THREE.Vector2(r - bevel,  h * 0.5),
      new THREE.Vector2(0.0,  h * 0.5),
    ];
    return new THREE.LatheGeometry(pts, segs);
  }}

  const lettuceGeo1 = makeRuffledLettuceGeo(0.98);
  const lettuceGeo2 = makeRuffledLettuceGeo(0.95);
  const cheeseGeo = makeMeltedCheeseGeo(1.58);
  const botBunGeo = makeBeveledDiscGeo(0.92, 0.26, 0.09, 26);
  const midBunGeo = makeBeveledDiscGeo(0.90, 0.16, 0.05, 26);
  const pattyGeo  = makeBeveledDiscGeo(0.96, 0.21, 0.07, 26);
  const topBunGeo = new THREE.SphereGeometry(0.95, 26, 16, 0, Math.PI * 2, 0, Math.PI * 0.52);
  const seedGeo   = new THREE.SphereGeometry(0.044, 6, 5);
  const sauceGeo  = new THREE.TorusGeometry(0.84, 0.05, 8, 24);

  function createBigMacMesh(scale = 1.0) {{
    const g = new THREE.Group();
    const bBot = new THREE.Mesh(botBunGeo, bunMat); bBot.position.y = 0.13; g.add(bBot);
    const p1 = new THREE.Mesh(pattyGeo, pattyMat); p1.position.y = 0.36; g.add(p1);
    const ch1 = new THREE.Mesh(cheeseGeo, cheeseMat); ch1.position.y = 0.49; ch1.rotation.y = 0.45; g.add(ch1);
    const s1 = new THREE.Mesh(sauceGeo, sauceMat); s1.rotation.x = Math.PI * 0.5; s1.position.y = 0.54; g.add(s1);
    const let1 = new THREE.Mesh(lettuceGeo1, lettuceMat); let1.position.y = 0.60; g.add(let1);
    const bMid = new THREE.Mesh(midBunGeo, bunMat); bMid.position.y = 0.74; g.add(bMid);
    const p2 = new THREE.Mesh(pattyGeo, pattyMat); p2.position.y = 0.93; g.add(p2);
    const ch2 = new THREE.Mesh(cheeseGeo, cheeseMat); ch2.position.y = 1.06; ch2.rotation.y = 1.15; g.add(ch2);
    const let2 = new THREE.Mesh(lettuceGeo2, lettuceMat); let2.position.y = 1.16; g.add(let2);
    const bTop = new THREE.Mesh(topBunGeo, bunMat);
    bTop.scale.set(1, 0.68, 1); bTop.position.y = 1.18; g.add(bTop);
    for (let s = 0; s < 14; s++) {{
      const phi = 0.24 + (s % 3) * 0.25;
      const theta = s * 2.39996;
      const sd = new THREE.Mesh(seedGeo, seedMat);
      sd.position.set(
        Math.sin(phi) * Math.cos(theta) * 0.93,
        1.18 + Math.cos(phi) * 0.65,
        Math.sin(phi) * Math.sin(theta) * 0.93
      );
      sd.lookAt(0, 1.18, 0);
      sd.scale.set(1.25, 0.65, 0.45);
      g.add(sd);
    }}
    g.scale.setScalar(scale);
    return g;
  }}

  // -------------------------------------------------------------------------
  // 2. Five Furnished Luxury Plinths + Beveled Liquid-Metal Coin Towers (Instanced!)
  // -------------------------------------------------------------------------
  const SCALE_Y = 0.115; // 133.8 min -> 15.39 units tall! 12.2 min -> 1.40 units tall!
  const CITIES = [
    {{ key: "tokyo",    name: "TOKYO",    min:  12.2, sub: "12.2 MIN",  x: -5.6, col: 0x22c55e, rgb: [34,197,94],  hex: "#22C55E", startT: 0.0,             dur: 1.4 }},
    {{ key: "new_york", name: "NEW YORK", min:  15.2, sub: "15.2 MIN",  x: -2.8, col: 0x38eff0, rgb: [56,239,240], hex: "#38EFF0", startT: tr.t_tyo_nyc-0.3, dur: 1.5, you: true }},
    {{ key: "shanghai", name: "SHANGHAI", min:  53.4, sub: "53.4 MIN",  x:  0.0, col: 0xf5b82e, rgb: [245,184,46], hex: "#F5B82E", startT: tr.t_shanghai-0.2,dur: 2.0 }},
    {{ key: "mumbai",   name: "MUMBAI",   min:  88.1, sub: "88.1 MIN",  x:  2.8, col: 0xf97316, rgb: [249,115,22], hex: "#F97316", startT: tr.t_mumbai-0.2,  dur: 2.2 }},
    {{ key: "nairobi",  name: "NAIROBI",  min: 133.8, sub: "133.8 MIN", x:  5.6, col: 0xff3b5c, rgb: [255,59,92],  hex: "#FF3B5C", startT: tr.t_shatter,     dur: 2.0, mystery: true }},
  ];

  // Beveled Milled-Edge Medallion Coin Geometry (matches Blender EEVEE beveled highlights!)
  function makeBeveledCoinGeo(r = 0.98, h = 0.38) {{
    const b = 0.075;
    const pts = [
      new THREE.Vector2(0.0,      -h * 0.5),
      new THREE.Vector2(r - b,    -h * 0.5),
      new THREE.Vector2(r - b*0.3,-h * 0.5 + b*0.35),
      new THREE.Vector2(r,        -h * 0.5 + b),
      new THREE.Vector2(r,         h * 0.5 - b),
      new THREE.Vector2(r - b*0.3, h * 0.5 - b*0.35),
      new THREE.Vector2(r - b,     h * 0.5),
      new THREE.Vector2(r - 0.16,  h * 0.5),
      new THREE.Vector2(r - 0.20,  h * 0.5 - 0.028),
      new THREE.Vector2(0.0,       h * 0.5 - 0.028),
    ];
    return new THREE.LatheGeometry(pts, 32);
  }}
  const coinGeo = makeBeveledCoinGeo(0.98, 0.38);
  const plinthMat = new THREE.MeshStandardMaterial({{
    color: 0x162036, metalness: 0.88, roughness: 0.24,
    roughnessMap: brushedMetalTex, envMap: envTex, envMapIntensity: 1.5,
  }});
  const plinthLowerGeo = makeBeveledDiscGeo(1.36, 0.14, 0.04, 32);
  const plinthUpperGeo = makeBeveledDiscGeo(1.18, 0.10, 0.03, 32);
  const towers = [];
  const dummyObj = new THREE.Object3D();

  for (const c of CITIES) {{
    const tGroup = new THREE.Group();
    tGroup.position.set(c.x, 0, 0);
    scene.add(tGroup);

    // Grounded soft contact shadow + glowing reflection pool right on the slate studio floor!
    C.addContactShadow(scene, c.x, 0, 2.1, 0.80);
    C.addFloorGlowPool(scene, c.x, 0, 2.35, c.rgb, 0.52);

    // 2-tier beveled brushed-titanium exhibition plinth
    const pLow = new THREE.Mesh(plinthLowerGeo, plinthMat); pLow.position.y = 0.07; tGroup.add(pLow);
    const pTop = new THREE.Mesh(plinthUpperGeo, plinthMat); pTop.position.y = 0.18; tGroup.add(pTop);

    // Glowing recessed neon halo ring around plinth
    const baseGlow = new THREE.Mesh(
      new THREE.TorusGeometry(1.28, 0.042, 12, 42),
      new THREE.MeshBasicMaterial({{ color: c.col }})
    );
    baseGlow.rotation.x = Math.PI * 0.5;
    baseGlow.position.y = 0.15;
    tGroup.add(baseGlow);

    const targetH = c.min * SCALE_Y;
    const nDiscs = Math.max(3, Math.round(targetH / 0.43));
    const discMat = new THREE.MeshStandardMaterial({{
      color: c.col,
      emissive: c.col,
      emissiveIntensity: 0.04,
      metalness: 0.92,
      roughness: 0.22,
      roughnessMap: brushedMetalTex,
      envMap: envTex,
      envMapIntensity: 1.55,
    }});

    // Single InstancedMesh draw call for all beveled coins in this tower!
    const inst = new THREE.InstancedMesh(coinGeo, discMat, nDiscs);
    inst.instanceMatrix.setUsage(THREE.DynamicDrawUsage);
    tGroup.add(inst);

    const burger = createBigMacMesh(0.92);
    burger.position.y = 0.40;
    tGroup.add(burger);

    let youRing = null;
    if (c.you) {{
      youRing = new THREE.Mesh(
        new THREE.TorusGeometry(1.38, 0.048, 12, 42),
        new THREE.MeshBasicMaterial({{ color: 0x38eff0 }})
      );
      youRing.rotation.x = Math.PI * 0.5;
      tGroup.add(youRing);
    }}

    towers.push({{ ...c, tGroup, inst, nDiscs, targetH, burger, youRing, curH: 0.40 }});
  }}

  // -------------------------------------------------------------------------
  // 3. Furnished Crimson "60-MIN" Laser Emitter Stanchions + Scale Ruler + Vault
  // -------------------------------------------------------------------------
  const hrY = 60.0 * SCALE_Y + 0.22;
  const hrPlane = new THREE.Mesh(
    new THREE.PlaneGeometry(16.2, 3.6),
    new THREE.MeshBasicMaterial({{ color: 0xff3b5c, transparent: true, opacity: 0.14, side: THREE.DoubleSide, blending: THREE.AdditiveBlending, depthWrite: false }})
  );
  hrPlane.rotation.x = -Math.PI * 0.5;
  hrPlane.position.set(0, hrY, 0);
  scene.add(hrPlane);

  const hrBeamFront = new THREE.Mesh(
    new THREE.CylinderGeometry(0.045, 0.045, 16.4, 12),
    new THREE.MeshBasicMaterial({{ color: 0xff6b81 }})
  );
  hrBeamFront.rotation.z = Math.PI * 0.5;
  hrBeamFront.position.set(0, hrY, 1.8);
  scene.add(hrBeamFront);

  // Twin brushed-titanium laser emitter stanchions flanking the stage!
  for (const sx of [-8.2, 8.2]) {{
    const post = new THREE.Mesh(new THREE.CylinderGeometry(0.11, 0.14, hrY + 1.2, 16), plinthMat);
    post.position.set(sx, (hrY + 1.2) * 0.5, 1.8);
    scene.add(post);
    const emitter = new THREE.Mesh(
      new THREE.CylinderGeometry(0.22, 0.22, 0.36, 16),
      new THREE.MeshStandardMaterial({{ color: 0xff3b5c, emissive: 0xff3b5c, emissiveIntensity: 1.4, metalness: 0.6, roughness: 0.2 }})
    );
    emitter.position.set(sx, hrY, 1.8);
    scene.add(emitter);
    C.addContactShadow(scene, sx, 1.8, 0.6, 0.65);
  }}

  // Sleek architectural horizontal measurement bars behind the towers (30m, 60m, 90m, 120m)
  const tickMat = new THREE.MeshBasicMaterial({{ color: 0x38bdf8, transparent: true, opacity: 0.22 }});
  for (const mins of [30, 60, 90, 120]) {{
    const ty = mins * SCALE_Y + 0.22;
    const bar = new THREE.Mesh(new THREE.BoxGeometry(15.2, 0.03, 0.03), tickMat);
    bar.position.set(0, ty, -2.6);
    scene.add(bar);
  }}

  // Frosted ruby glass containment vault over Nairobi until the 11x shatter reveal!
  const cageGroup = new THREE.Group();
  const cageGeo = new THREE.BoxGeometry(2.65, 10.2, 2.65);
  const cageMesh = new THREE.Mesh(
    cageGeo,
    new THREE.MeshStandardMaterial({{
      color: 0xff3b5c, emissive: 0xff2244, emissiveIntensity: 0.28,
      transparent: true, opacity: 0.16, roughness: 0.08, metalness: 0.25, envMapIntensity: 1.8,
    }})
  );
  const cageWire = new THREE.LineSegments(
    new THREE.EdgesGeometry(cageGeo),
    new THREE.LineBasicMaterial({{ color: 0xff6b81, transparent: true, opacity: 0.92 }})
  );
  cageGroup.add(cageMesh, cageWire);
  cageGroup.position.set(5.6, 5.3, 0);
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
    {{ t: tr.t_shatter - 0.3, pos: [  5.2, 10.8, 20.6], target: [ 5.0,  8.6, 0.0], fov: 41 }}, // Lock onto Nairobi mystery vault
    {{ t: tr.t_shatter + 1.8, pos: [  4.4, 15.2, 31.0], target: [ 2.4, 10.4, 0.0], fov: 43 }}, // Crane SKY-HIGH as 133.8m tower erupts!
    {{ t: tr.t_cta,           pos: [  0.2, 12.0, 40.8], target: [ 0.0,  8.2, 0.0], fov: 44 }}, // ALL 5 TOWERS framed edge-to-edge cleanly between HUD & scorecard!
    {{ t: tr.total_dur,       pos: [ -1.4, 12.4, 41.4], target: [ 0.0,  8.2, 0.0], fov: 44 }},
  ];

  function drawScorecard(ctx, t) {{
    const py = 1316;
    C.drawGlassPanel(ctx, 56, py, 848, 166, 18, t >= tr.t_cta ? "#F5B82E" : "rgba(148, 163, 184, 0.32)");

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
      C.drawGlassPanel(ctx, cx, py + 14, cw, 90, 12, cd.on ? cd.col : "rgba(148,163,184,0.22)", "rgba(8,14,28,0.88)", "rgba(4,7,18,0.94)");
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
    ctx.fillStyle = t >= tr.t_cta ? `rgba(245, 184, 46, ${{0.24 * pulse}})` : "rgba(30, 41, 59, 0.72)";
    ctx.fill();
    ctx.font = "900 23px 'Liberation Sans', sans-serif";
    ctx.fillStyle = t >= tr.t_cta ? "#FDE047" : "#E2E8F0";
    ctx.textAlign = "center";
    ctx.fillText(
      t >= tr.t_cta
        ? "HOW MANY MIN FOR YOUR LUNCH? DROP CITY + MIN · FOLLOW"
        : "1 MILLED COIN = 4 MINUTES OF HUMAN LABOR FOR 1 BIG MAC",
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
        if (d < visibleCount) {{
          const restY = 0.24 + (d + 0.5) * discStep;
          const isTop = (d === visibleCount - 1) && p < 0.99;
          dummyObj.position.set(0, restY + (isTop ? 0.44 * (1 - (tw.nDiscs * p % 1)) : 0), 0);
          dummyObj.rotation.set(0, d * 0.22, 0);
          dummyObj.scale.set(1, 1, 1);
        }} else {{
          dummyObj.position.set(0, -50, 0);
          dummyObj.scale.set(0.0001, 0.0001, 0.0001);
        }}
        dummyObj.updateMatrix();
        tw.inst.setMatrixAt(d, dummyObj.matrix);
      }}
      tw.inst.instanceMatrix.needsUpdate = true;

      const topH = 0.24 + visibleCount * discStep;
      tw.curH = topH;
      tw.burger.position.y = topH + 0.18 + Math.sin(t * 2.8 + tw.x) * 0.07;
      tw.burger.rotation.y = t * 1.15 + tw.x * 0.4;
      tw.burger.visible = (!tw.mystery) || shattered;
      if (tw.youRing) {{
        tw.youRing.position.y = topH + 0.94 + Math.sin(t * 4) * 0.10;
        const sc = 1 + 0.08 * Math.sin(t * 6);
        tw.youRing.scale.set(sc, sc, sc);
      }}
    }}

    cageGroup.visible = !shattered;
    cageWire.rotation.y = t * 0.45;
    cageMesh.rotation.y = t * 0.45;
    shardBurst.update(t, tr.t_shatter);
    rimWarm.intensity = shattered ? 6.4 : 4.0;

    hrPlane.material.opacity = 0.11 + 0.06 * Math.sin(t * 4.5);
    dust.rotation.y = t * 0.032;

    C.evalCameraRig(camera, SHOTS, t, [[tr.t_shatter, 0.34, 0.45]]);

    renderer.render(scene, camera);
    C.compositeWithBloom(studio, 0.20, 8);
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
