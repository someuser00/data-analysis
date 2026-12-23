#!/usr/bin/env python3
"""
MovingData Cinema3D Studio v4 — ep34: YOU vs 8 BILLION #8 — Brick-Tower Big Mac Climb Sim.

Character-Driven Storytelling Arc (Pixar x Zack D. Films x Vox Physical Scale):
  - EVERY WORK MINUTE = 1 PHYSICAL 3D BRICK that an articulated hard-hat worker sim
    must hoist, stack, and climb to reach a giant Blender-sculpted Gourmet Big Mac!
  - Frame 0 -> Beat 2: Close-up on Tokyo (12 bricks) & New York (15 bricks) — worker
    casually slaps down the last few bricks onto a tiny waist-high stack and effortlessly
    reaches right up to grab the gleaming Big Mac.
  - Beat 3 (Shanghai, 53 bricks): Worker piles & climbs up a 2-story 53-brick tower.
  - Beat 4 (Mumbai, 88 bricks): Worker stacks straight THROUGH the glowing ruby
    "60 BRICKS = 1 FULL HOUR" laser glass ceiling (shattering shards!) while sweating.
  - Climax (Nairobi, 134 bricks): Exhausted worker huffing & sweating at the dizzying
    134-brick skyscraper summit slams brick #134 and stretches on tiptoes to reach
    1 lone Big Mac — then camera pulls back revealing Tokyo's tiny 12-brick stool
    where a celebrating worker has already stacked 11 Big Macs in the exact same time!

Verified primary source:
  UBS Prices and Earnings Purchasing Power Index (Work Minutes for 1 Big Mac)
  experiments/data/big_mac_work_minutes_ubs.csv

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
    "One burger costs twelve minutes of work — or over two full hours.",
    "Imagine stacking one brick for every minute you must work just to reach one Big Mac, using UBS city wage data.",
    "In Tokyo and New York, you only pile twelve to fifteen bricks before grabbing your burger.",
    "In Shanghai, the exact same meal forces you to build a fifty-three-brick tower.",
    "In Mumbai and New Delhi, workers stack nearly ninety bricks straight through the one-hour line.",
    "Now look at Nairobi: one hundred thirty-four bricks just to reach one burger — while Tokyo already earned eleven.",
    "How many bricks of work buys your lunch? Drop your minutes and city, save this, and follow for part 9.",
]
BEAT_GAPS = [0.26, 0.28, 0.30, 0.30, 0.32, 0.32]

NUM_ALIASES = {
    "twelve": ("twelve", "12"),
    "fifteen": ("fifteen", "15"),
    "fifty-three": ("fifty-three", "fifty", "53"),
    "ninety": ("ninety", "90"),
    "nairobi": ("nairobi", "hundred", "eleven", "134"),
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
    t_nairobi = bw[5][0]
    t_pullback = c3d.word_time(b5, ("while", "tokyo", "eleven"), bw[5][0] + 3.4, min_t=bw[5][0] + 2.2, aliases=NUM_ALIASES)
    t_cta = bw[6][0]
    t_follow = c3d.word_time(b6, ("follow", "part"), bw[6][1] - 1.6, min_t=t_cta + 1.2)
    tr = {
        "t_ubs": t_ubs,
        "t_tyo_nyc": t_tyo_nyc,
        "t_shanghai": t_shanghai,
        "t_mumbai": t_mumbai,
        "t_nairobi": t_nairobi,
        "t_pullback": t_pullback,
        "t_cta": t_cta,
        "t_follow": t_follow,
        "total_dur": total_dur,
    }
    print(f"[bigmac3d-v4] Total duration = {total_dur:.2f}s | Final hold after t_follow = {total_dur - t_follow:.2f}s")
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
  html, body {{ margin: 0; padding: 0; width: 1080px; height: 1920px; overflow: hidden; background: #050814; }}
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
    bgHex: 0x050916,
    fogDensity: 0.0085,
    fov: 42,
    coneLeft: 0x38eff0,
    coneRight: 0xf59e0b,
  }});
  const {{ ctx, renderer, scene, camera }} = studio;

  // -------------------------------------------------------------------------
  // 1. Studio Architectural Plaza + 5 City Brick Towers (1 COURSE = 1 WORK MINUTE!)
  //    Single blazing-fast InstancedMesh for ALL ~606 interlocking masonry bricks!
  // -------------------------------------------------------------------------
  const COURSE_H = 0.145;
  const CITIES = [
    {{ key: "tokyo",    name: "TOKYO",    min:  12.2, courses:  12, x: -4.8, col: 0x22c55e, hex: "#22C55E", sub: "12 BRICKS (12.2m)" }},
    {{ key: "new_york", name: "NEW YORK", min:  15.2, courses:  15, x: -2.4, col: 0x38eff0, hex: "#38EFF0", sub: "15 BRICKS (15.2m)" }},
    {{ key: "shanghai", name: "SHANGHAI", min:  53.4, courses:  53, x:  0.0, col: 0xf5b82e, hex: "#F5B82E", sub: "53 BRICKS (53.4m)" }},
    {{ key: "mumbai",   name: "MUMBAI",   min:  88.1, courses:  88, x:  2.4, col: 0xf97316, hex: "#F97316", sub: "88 BRICKS (88.1m)" }},
    {{ key: "nairobi",  name: "NAIROBI",  min: 133.8, courses: 134, x:  4.8, col: 0xff3b5c, hex: "#FF3B5C", sub: "134 BRICKS (2.23 HRS!)" }},
  ];

  // Sleek dark obsidian studio floor + architectural grid lines
  const obsidianMat = C.makeCinemaMetalShader({{ color: 0x0b1222, metalness: 0.78, roughness: 0.30, rimLeft: 0x38eff0, rimRight: 0xf59e0b }});
  const brassMat    = C.makeCinemaMetalShader({{ color: 0xd49c3d, metalness: 0.90, roughness: 0.22, rimLeft: 0x38eff0, rimRight: 0xfde047 }});
  const floorDisc = new THREE.Mesh(new THREE.CylinderGeometry(28, 30, 0.3, 64), obsidianMat);
  floorDisc.position.y = -0.15;
  scene.add(floorDisc);
  C.addFloorGlowPool(scene, 0, 0, 12.0, [245, 184, 46], 0.20);

  // Sculpted stone plinth base + glowing city trim ring under each of the 5 towers!
  for (const c of CITIES) {{
    const base = new THREE.Mesh(new THREE.BoxGeometry(1.98, 0.16, 1.50), obsidianMat);
    base.position.set(c.x, 0.08, 0);
    const trim = new THREE.Mesh(new THREE.BoxGeometry(2.05, 0.045, 1.56), new THREE.MeshBasicMaterial({{ color: c.col }}));
    trim.position.set(c.x, 0.025, 0);
    scene.add(base, trim);
  }}

  // Pre-build Brick Instance Metadata (2 interlocking running-bond bricks per course!)
  const brickEntries = [];
  for (let ci = 0; ci < CITIES.length; ci++) {{
    const c = CITIES[ci];
    for (let lv = 0; lv < c.courses; lv++) {{
      const y = 0.16 + lv * COURSE_H + COURSE_H * 0.5;
      const even = (lv % 2 === 0);
      if (even) {{
        brickEntries.push({{ ci, lv, x: c.x - 0.37, y, z: 0, sx: 0.68, sz: 0.92, col: c.col }});
        brickEntries.push({{ ci, lv, x: c.x + 0.37, y, z: 0, sx: 0.68, sz: 0.92, col: c.col }});
      }} else {{
        brickEntries.push({{ ci, lv, x: c.x - 0.47, y, z: 0, sx: 0.45, sz: 0.92, col: c.col }});
        brickEntries.push({{ ci, lv, x: c.x + 0.02, y, z: 0, sx: 0.45, sz: 0.92, col: c.col }});
        brickEntries.push({{ ci, lv, x: c.x + 0.49, y, z: 0, sx: 0.42, sz: 0.92, col: c.col }});
      }}
    }}
  }}

  // Single InstancedMesh for ALL bricks (blazing fast WebGL2 draw call!)
  const brickGeo = new THREE.BoxGeometry(1.0, COURSE_H * 0.88, 1.0);
  const keyLight = new THREE.DirectionalLight(0xfff5e4, 1.35);
  keyLight.position.set(8, 22, 14);
  const rimLightL = new THREE.DirectionalLight(0x38eff0, 0.55);
  rimLightL.position.set(-14, 10, -8);
  const rimLightR = new THREE.DirectionalLight(0xf59e0b, 0.65);
  rimLightR.position.set(14, 14, -6);
  const ambLight = new THREE.AmbientLight(0x334155, 0.75);
  scene.add(keyLight, rimLightL, rimLightR, ambLight);

  const instBrickMat = new THREE.MeshPhongMaterial({{
    color: 0xffffff,
    specular: 0x444444,
    shininess: 28,
  }});
  const brickInst = new THREE.InstancedMesh(brickGeo, instBrickMat, brickEntries.length);
  const dummy = new THREE.Object3D();
  const colObj = new THREE.Color();
  const baseClay = new THREE.Color(0xc2592c);

  for (let i = 0; i < brickEntries.length; i++) {{
    const be = brickEntries[i];
    colObj.copy(baseClay).lerp(new THREE.Color(be.col), 0.36);
    const shade = 0.88 + ((be.lv * 7 + i * 3) % 5) * 0.055;
    colObj.multiplyScalar(shade);
    brickInst.setColorAt(i, colObj);
    dummy.position.set(be.x, -50, be.z);
    dummy.scale.set(0.001, 0.001, 0.001);
    dummy.updateMatrix();
    brickInst.setMatrixAt(i, dummy.matrix);
  }}
  brickInst.instanceColor.needsUpdate = true;
  brickInst.instanceMatrix.needsUpdate = true;
  scene.add(brickInst);

  // Glowing Ruby "60 BRICKS = 1 FULL HOUR" Laser Glass Barrier Ceiling across Mumbai & Nairobi!
  const Y_HOUR = 0.16 + 60 * COURSE_H; // 8.86 units high!
  const hourBarrierGroup = new THREE.Group();
  const hourGlass = new THREE.Mesh(
    new THREE.BoxGeometry(13.2, 0.14, 2.2),
    C.makeXRayShader({{ color: 0xff3b5c, core: 0x480818, opacity: 0.78, power: 1.5 }})
  );
  const hourEdge = new THREE.Mesh(
    new THREE.BoxGeometry(13.25, 0.055, 2.25),
    new THREE.MeshBasicMaterial({{ color: 0xff4d6d, wireframe: true }})
  );
  hourBarrierGroup.add(hourGlass, hourEdge);
  hourBarrierGroup.position.set(0.0, Y_HOUR, 0.0);
  scene.add(hourBarrierGroup);

  const tBreak60 = tr.t_mumbai + 1.55;
  const shardBurst60 = C.createShardBurst(scene, new THREE.Vector3(2.4, Y_HOUR, 0.2), 54, [0xff3b5c, 0xf97316, 0xfde047, 0xff8fa3]);
  const shardBurst11x = C.createShardBurst(scene, new THREE.Vector3(-4.8, 3.6, 0.2), 52, [0x22c55e, 0xf5b82e, 0x38eff0, 0xfde047]);

  // -------------------------------------------------------------------------
  // 2. Blender-Sculpted Gourmet Big Mac Factory!
  // -------------------------------------------------------------------------
  const bunGeo     = C.unpackBlenderMesh(ASSETS.bunTop);
  const pattyGeo   = C.unpackBlenderMesh(ASSETS.patty);
  const cheeseGeo  = C.unpackBlenderMesh(ASSETS.cheese);
  const lettuceGeo = C.unpackBlenderMesh(ASSETS.lettuce);
  const botBunGeo  = new THREE.CylinderGeometry(0.95, 0.88, 0.24, 22);
  const midBunGeo  = new THREE.CylinderGeometry(0.92, 0.92, 0.14, 22);
  const seedGeo    = new THREE.SphereGeometry(0.042, 6, 5);

  const bunShader     = C.makeOrganicFoodShader({{ topColor: 0x8a3d0a, botColor: 0xd9923b, spec: 0.52, rough: 0.36, grain: 0.09 }});
  const pattyShader   = C.makeOrganicFoodShader({{ topColor: 0x3b180b, botColor: 0x5c2b16, spec: 0.26, rough: 0.68, grain: 0.14 }});
  const cheeseShader  = C.makeOrganicFoodShader({{ topColor: 0xffb703, botColor: 0xe68a00, spec: 0.68, rough: 0.22, grain: 0.03 }});
  const lettuceShader = C.makeOrganicFoodShader({{ topColor: 0x2ec449, botColor: 0x168030, spec: 0.35, rough: 0.45, grain: 0.06 }});
  const seedMat       = new THREE.MeshBasicMaterial({{ color: 0xfef3c7 }});

  function buildGourmetBurger(scale = 1.0) {{
    const g = new THREE.Group();
    const addL = (mesh, y, rotY = 0) => {{ mesh.position.y = y; mesh.rotation.y = rotY; g.add(mesh); }};
    addL(new THREE.Mesh(botBunGeo, bunShader), 0.12);
    addL(new THREE.Mesh(pattyGeo, pattyShader), 0.34);
    addL(new THREE.Mesh(cheeseGeo, cheeseShader), 0.48, 0.42);
    addL(new THREE.Mesh(lettuceGeo, lettuceShader), 0.56, 0.2);
    addL(new THREE.Mesh(midBunGeo, bunShader), 0.68);
    addL(new THREE.Mesh(pattyGeo, pattyShader), 0.88, 0.9);
    addL(new THREE.Mesh(cheeseGeo, cheeseShader), 1.02, 1.15);
    addL(new THREE.Mesh(lettuceGeo, lettuceShader), 1.10, 1.7);
    const crown = new THREE.Group();
    crown.add(new THREE.Mesh(bunGeo, bunShader));
    for (let s = 0; s < 12; s++) {{
      const phi = 0.26 + (s % 3) * 0.24, theta = s * 2.39996;
      const sd = new THREE.Mesh(seedGeo, seedMat);
      sd.position.set(Math.sin(phi)*Math.cos(theta)*0.96, Math.cos(phi)*0.64, Math.sin(phi)*Math.sin(theta)*0.96);
      sd.scale.set(1.2, 0.5, 0.8);
      crown.add(sd);
    }}
    addL(crown, 1.24);
    g.scale.setScalar(scale);
    return g;
  }}

  // Mount 1 Gourmet Big Mac hovering cleanly right above reach height of each brick tower!
  const summitBurgers = [];
  for (const c of CITIES) {{
    const topBrickY = 0.16 + c.courses * COURSE_H;
    const holder = new THREE.Group();
    const b = buildGourmetBurger(0.74);
    const halo = new THREE.Mesh(
      new THREE.TorusGeometry(0.88, 0.042, 10, 36),
      new THREE.MeshBasicMaterial({{ color: c.col }})
    );
    halo.rotation.x = Math.PI * 0.5;
    halo.position.y = -0.05;
    holder.add(b, halo);
    holder.position.set(c.x, topBrickY + 2.08, 0.0);
    scene.add(holder);
    summitBurgers.push({{ holder, baseY: topBrickY + 2.08, topBrickY, c }});
  }}

  // CLIMAX 11-BURGER TOKYO STACK! Drops with gravity right onto Tokyo's tiny 12-brick stack!
  const tokyo11Group = new THREE.Group();
  tokyo11Group.visible = false;
  scene.add(tokyo11Group);
  const tokyo11Stack = [];
  const TYO_TOP_Y = 0.16 + 12 * COURSE_H; // 1.90
  const STACK_H = 1.02;
  for (let k = 0; k < 11; k++) {{
    const bg = buildGourmetBurger(0.80);
    const ry = TYO_TOP_Y + 0.16 + k * STACK_H;
    bg.position.set(-4.8, ry, 0.0);
    tokyo11Group.add(bg);
    tokyo11Stack.push({{ mesh: bg, restY: ry, idx: k }});
  }}

  // -------------------------------------------------------------------------
  // 3. Articulated 3D Hard-Hat Worker Sim + Second Tokyo Celebrator Sim!
  // -------------------------------------------------------------------------
  const worker = C.createSimCharacter({{
    shirtColor: 0xf59e0b,
    pantsColor: 0x1e3a5f,
    skinColor:  0xf1c29b,
    shoeColor:  0x451a03,
    accentColor: 0xfef08a,
    hardHat: true,
    hatColor: 0xfacc15,
    longPants: true,
  }});
  scene.add(worker.root);

  // Carried 3D glowing brick held cleanly at left & right edges by worker's hands!
  const carriedBrick = new THREE.Mesh(
    new THREE.BoxGeometry(0.64, 0.22, 0.34),
    C.makeOrganicFoodShader({{ topColor: 0xd96b38, botColor: 0x9a3412, spec: 0.32, rough: 0.55, grain: 0.12 }})
  );
  worker.carrySocket.add(carriedBrick);

  const hoistPad = new THREE.Mesh(new THREE.BoxGeometry(1.05, 0.10, 1.05), brassMat);
  const hoistTrim = new THREE.Mesh(new THREE.BoxGeometry(1.10, 0.04, 1.10), new THREE.MeshBasicMaterial({{ color: 0xf5b82e }}));
  hoistTrim.position.y = -0.04;
  const hoistGroup = new THREE.Group();
  hoistGroup.add(hoistPad, hoistTrim);
  scene.add(hoistGroup);

  // Celebratory Tokyo Worker Sim standing clearly inside left frame beside Tokyo's 11-burger stack!
  const tokyoWorker = C.createSimCharacter({{
    shirtColor: 0x16a34a,
    pantsColor: 0x1e293b,
    skinColor:  0xf1c29b,
    shoeColor:  0xf8fafc,
    accentColor: 0x4ade80,
    hardHat: true,
    hatColor: 0x22c55e,
    longPants: true,
  }});
  tokyoWorker.root.position.set(-6.15, 0.0, 1.05);
  tokyoWorker.root.rotation.y = 0.42;
  tokyoWorker.root.visible = false;
  scene.add(tokyoWorker.root);

  const breathFX = C.createBreathAndSweatFX(scene);

  const dPos = new Float32Array(120 * 3);
  for (let i = 0; i < 120; i++) {{
    dPos[i * 3]     = ((i * 67 % 100) / 100 - 0.5) * 24;
    dPos[i * 3 + 1] = 0.6 + (i * 37 % 220) * 0.11;
    dPos[i * 3 + 2] = ((i * 53 % 100) / 100 - 0.5) * 14;
  }}
  const dGeo = new THREE.BufferGeometry();
  dGeo.setAttribute("position", new THREE.BufferAttribute(dPos, 3));
  const dust = new THREE.Points(dGeo, new THREE.PointsMaterial({{
    map: C.makeRadialGlowTexture(255, 225, 150, 0.9), size: 0.24, transparent: true, opacity: 0.30, blending: THREE.AdditiveBlending, depthWrite: false,
  }}));
  scene.add(dust);

  function evalBuiltCourses(t) {{
    const c0 = C.lerp(5.0, 12.0, C.easeOutCubic(C.clamp(t / (tr.t_tyo_nyc + 1.0), 0, 1)));
    const c1 = t < tr.t_tyo_nyc + 0.4 ? 0 : C.lerp(0.0, 15.0, C.easeOutCubic(C.clamp((t - (tr.t_tyo_nyc + 0.4)) / 2.6, 0, 1)));
    const c2 = t < tr.t_shanghai - 0.2 ? 0 : C.lerp(0.0, 53.0, C.easeInOutCubic(C.clamp((t - (tr.t_shanghai - 0.2)) / 3.4, 0, 1)));
    const c3 = t < tr.t_mumbai - 0.2 ? 0 : C.lerp(0.0, 88.0, C.easeInOutCubic(C.clamp((t - (tr.t_mumbai - 0.2)) / 3.6, 0, 1)));
    const c4 = t < tr.t_nairobi - 0.2 ? 0 : C.lerp(0.0, 134.0, C.easeOutCubic(C.clamp((t - (tr.t_nairobi - 0.2)) / 2.6, 0, 1)));
    return [c0, c1, c2, c3, c4];
  }}

  const mouthWorld = new THREE.Vector3();
  const headFwd = new THREE.Vector3();

  window.renderFrame = function(t) {{
    const built = evalBuiltCourses(t);
    const broke60 = built[3] >= 60.0 || built[4] >= 60.0;
    const isPullback = t >= tr.t_pullback;

    for (let i = 0; i < brickEntries.length; i++) {{
      const be = brickEntries[i];
      const bVal = built[be.ci];
      if (be.lv < Math.floor(bVal)) {{
        dummy.position.set(be.x, be.y, be.z);
        dummy.scale.set(be.sx, 1.0, be.sz);
      }} else if (be.lv === Math.floor(bVal) && (bVal % 1) > 0.05) {{
        const frac = C.easeOutCubic(bVal % 1);
        dummy.position.set(be.x, be.y + (1.0 - frac) * 0.65, be.z);
        dummy.scale.set(be.sx * (0.5 + 0.5 * frac), 1.0, be.sz * (0.5 + 0.5 * frac));
      }} else {{
        dummy.position.set(be.x, -50, be.z);
        dummy.scale.set(0.001, 0.001, 0.001);
      }}
      dummy.updateMatrix();
      brickInst.setMatrixAt(i, dummy.matrix);
    }}
    brickInst.instanceMatrix.needsUpdate = true;

    let activeIdx = 0;
    if (t >= tr.t_nairobi - 0.2) activeIdx = 4;
    else if (t >= tr.t_mumbai - 0.2) activeIdx = 3;
    else if (t >= tr.t_shanghai - 0.2) activeIdx = 2;
    else if (t >= tr.t_tyo_nyc + 0.8) activeIdx = 1;

    const ac = CITIES[activeIdx];
    const acBuilt = built[activeIdx];
    const acTopY = 0.16 + acBuilt * COURSE_H;
    const isFinishedCity = acBuilt >= ac.courses - 0.35;

    if (!isFinishedCity) {{
      hoistGroup.visible = acTopY > 1.2;
      const wx = ac.x - 1.22;
      const wy = Math.max(0.0, acTopY - 0.95);
      worker.root.position.set(wx, wy, 0.28);
      worker.root.rotation.y = Math.PI * 0.42;
      hoistGroup.position.set(wx, wy - 0.05, 0.28);
      carriedBrick.visible = true;
      const fat = activeIdx >= 3 ? 0.85 : (activeIdx === 2 ? 0.45 : 0.0);
      C.poseSimCharacter(worker, "brick_stack", t * 2.8, {{ fatigue: fat }});
    }} else {{
      hoistGroup.visible = false;
      worker.root.position.set(ac.x, acTopY, 0.08);
      worker.root.rotation.y = 0.12;
      carriedBrick.visible = false;
      const fat = activeIdx >= 3 ? 0.90 : 0.0;
      C.poseSimCharacter(worker, "reach_burger", t * 4.5, {{ fatigue: fat }});
    }}

    // Crisp sweat droplets during tall towers (no face-obscuring breath blob when reaching straight up!)
    worker.root.updateMatrixWorld(true);
    worker.mouthAnchor.getWorldPosition(mouthWorld);
    headFwd.set(0, -0.15, 1.0).applyQuaternion(worker.headPivot.getWorldQuaternion(new THREE.Quaternion())).normalize();
    const sweating = activeIdx >= 3 && !isPullback;
    breathFX.update(t, sweating, mouthWorld, headFwd, 0.95, !isFinishedCity);

    for (let ci = 0; ci < summitBurgers.length; ci++) {{
      const sb = summitBurgers[ci];
      const show = (ci === 0 ? !isPullback : built[ci] > 1.0);
      sb.holder.visible = show;
      sb.holder.position.y = sb.baseY + Math.sin(t * 2.6 + ci) * 0.12;
      sb.holder.rotation.y = t * 0.85 + ci;
    }}

    hourBarrierGroup.visible = !broke60 && (t >= tr.t_shanghai + 1.0);
    hourGlass.material.uniforms.uTime.value = t;
    shardBurst60.update(t, tBreak60);
    shardBurst11x.update(t, tr.t_pullback);

    let droppedCount = 0;
    if (isPullback) {{
      tokyo11Group.visible = true;
      tokyoWorker.root.visible = true;
      C.poseSimCharacter(tokyoWorker, "celebrate", t * 5.2);
      const cDt = t - tr.t_pullback;
      for (const tb of tokyo11Stack) {{
        const bStart = 0.06 + tb.idx * 0.18;
        const bDt = cDt - bStart;
        if (bDt < 0) {{
          tb.mesh.visible = false;
        }} else {{
          tb.mesh.visible = true;
          const fallU = C.clamp(bDt / 0.30, 0, 1);
          const y = C.lerp(tb.restY + 8.5, tb.restY, fallU * fallU);
          let sy = 1.0, sxz = 1.0;
          if (bDt >= 0.30) {{
            droppedCount++;
            const bnc = bDt - 0.30;
            if (bnc < 0.42) {{
              const osc = Math.exp(-bnc * 11.0) * Math.sin(bnc * 28.0);
              sy = 1.0 - osc * 0.22;
              sxz = 1.0 + osc * 0.14;
            }}
          }}
          tb.mesh.position.y = y;
          tb.mesh.scale.set(0.80 * sxz, 0.80 * sy, 0.80 * sxz);
          tb.mesh.rotation.y = t * 0.75 + tb.idx * 0.35;
        }}
      }}
    }} else {{
      tokyo11Group.visible = false;
      tokyoWorker.root.visible = false;
    }}

    dust.rotation.y = t * 0.02;

    // -----------------------------------------------------------------------
    // 4. Dynamic Storytelling Camera Rig (Every Hero & Burger Cleanly Below Header!)
    // -----------------------------------------------------------------------
    let camPos = new THREE.Vector3();
    let camTgt = new THREE.Vector3();
    let camRoll = 0;

    if (t < tr.t_tyo_nyc + 0.8) {{
      // Frame 0 & Beat 1: Hard-hat worker piling Tokyo's 12 bricks + FULL gleaming Big Mac cleanly visible!
      const u = C.easeInOutCubic(C.clamp(t / (tr.t_tyo_nyc + 0.8), 0, 1));
      camPos.set(C.lerp(-2.5, -2.0, u), C.lerp(3.2, 3.5, u), C.lerp(9.6, 9.2, u));
      camTgt.set(-5.0, C.lerp(2.4, 2.5, u), 0.0);
    }} else if (t < tr.t_shanghai - 0.2) {{
      // Beat 2: Smooth lateral reveal of Tokyo (12) + New York (15) right side-by-side!
      const u = C.easeInOutCubic(C.clamp((t - (tr.t_tyo_nyc + 0.8)) / Math.max(0.5, tr.t_shanghai - 0.2 - (tr.t_tyo_nyc + 0.8)), 0, 1));
      camPos.set(C.lerp(-2.0, -1.2, u), C.lerp(3.5, 3.8, u), C.lerp(9.2, 9.8, u));
      camTgt.set(C.lerp(-5.0, -3.2, u), C.lerp(2.5, 2.7, u), 0.0);
    }} else if (t < tr.t_mumbai - 0.2) {{
      // Beat 3: Crane UP along Shanghai's 53-brick tower as worker stacks higher & reaches Big Mac!
      const u = C.easeInOutCubic(C.clamp((t - (tr.t_shanghai - 0.2)) / Math.max(0.5, tr.t_mumbai - tr.t_shanghai), 0, 1));
      const sy = 0.16 + built[2] * COURSE_H;
      camPos.set(C.lerp(-1.2, 1.4, u), Math.max(3.8, sy + 2.0), C.lerp(9.8, 11.4, u));
      camTgt.set(C.lerp(-3.2, 0.0, u), Math.max(2.7, sy + 1.0), 0.0);
      camRoll = 0.02;
    }} else if (t < tr.t_nairobi - 0.2) {{
      // Beat 4: Rocket UP Mumbai's 88-brick tower SMASHING straight through the 60-brick 1-Hour ruby line!
      const u = C.easeInOutCubic(C.clamp((t - (tr.t_mumbai - 0.2)) / Math.max(0.5, tr.t_nairobi - tr.t_mumbai), 0, 1));
      const my = 0.16 + built[3] * COURSE_H;
      camPos.set(C.lerp(1.4, 3.4, u), Math.max(6.5, my + 2.0), C.lerp(11.4, 12.6, u));
      camTgt.set(C.lerp(0.0, 2.4, u), Math.max(5.5, my + 1.0), 0.0);
      camRoll = -0.02;
    }} else if (t < tr.t_pullback) {{
      // Beat 5A: Dizzying close-up summit shot as Nairobi worker stacks Brick #134 & stretches for 1 Big Mac!
      const u = C.easeOutCubic(C.clamp((t - (tr.t_nairobi - 0.2)) / Math.max(0.5, tr.t_pullback - (tr.t_nairobi - 0.2)), 0, 1));
      const ny = 0.16 + built[4] * COURSE_H;
      camPos.set(C.lerp(3.4, 5.2, u), Math.max(12.0, ny + 2.1), C.lerp(12.6, 10.6, u));
      camTgt.set(C.lerp(2.4, 4.7, u), Math.max(11.0, ny + 1.45), 0.0);
    }} else {{
      // Beat 5B & Finale: EPIC MONUMENTAL PULLBACK — ALL 5 TOWERS + BOTH CALLOUTS CLEANLY BELOW HEADER!
      const u = C.easeInOutCubic(C.clamp((t - tr.t_pullback) / 1.9, 0, 1));
      const ny = 0.16 + 134 * COURSE_H;
      const startP = new THREE.Vector3(5.2, ny + 2.1, 10.6);
      const endP   = new THREE.Vector3(-0.3, 13.5, 42.5);
      const driftX = t > tr.t_cta ? Math.sin((t - tr.t_cta) * 0.5) * 1.2 : 0;
      camPos.lerpVectors(startP, endP, u);
      camPos.x += driftX;
      camTgt.lerpVectors(new THREE.Vector3(4.7, ny + 1.45, 0.0), new THREE.Vector3(-0.3, 12.6, 0.0), u);
    }}

    for (const [ts, dur, amp] of [[tBreak60, 0.36, 0.32], [tr.t_pullback, 0.28, 0.22]]) {{
      if (t >= ts && t < ts + dur) {{
        const dec = 1 - (t - ts) / dur;
        camPos.x += Math.sin(t * 88) * amp * dec;
        camPos.y += Math.cos(t * 76) * amp * 0.75 * dec;
      }}
    }}
    camera.position.copy(camPos);
    camera.lookAt(camTgt);
    if (Math.abs(camRoll) > 0.001) camera.rotateZ(camRoll);

    renderer.render(scene, camera);
    C.compositeV3(studio, 0.16, 4);

    // -----------------------------------------------------------------------
    // 5. Minimal 3D-Tracked Callouts Synced to Brick Tower Scale!
    // -----------------------------------------------------------------------
    const tags = [];
    if (!isPullback) {{
      const pTopW = C.project3D(new THREE.Vector3(ac.x, acTopY + 3.40, 0.0), camera);
      tags.push({{
        pt: pTopW,
        title: `${{ac.name}}: ${{Math.round(acBuilt)}} BRICKS`,
        sub: `${{ac.min.toFixed(1)}} MIN WORK FOR 1 BIG MAC`,
        borderCol: ac.hex,
      }});
      if (activeIdx === 1) {{
        const pTyo = C.project3D(new THREE.Vector3(-4.8, 0.16 + 12 * COURSE_H + 3.3, 0), camera);
        tags.push({{ pt: pTyo, title: "TOKYO: 12 BRICKS", sub: "12.2 MIN", borderCol: "#22C55E" }});
      }}
      if (activeIdx === 3 && !broke60) {{
        const pLine = C.project3D(new THREE.Vector3(2.4, Y_HOUR + 0.3, 0.5), camera);
        tags.push({{ pt: pLine, title: "60 BRICKS = 1 FULL HOUR", sub: "BARRIER ABOUT TO BREAK", borderCol: "#FF3B5C", fillCol: "rgba(68, 8, 22, 0.86)" }});
      }}
    }} else {{
      const top11Y = TYO_TOP_Y + Math.max(1, droppedCount) * STACK_H + 0.9;
      const pTyo = C.project3D(new THREE.Vector3(-4.8, top11Y, 0.0), camera);
      const pNbo = C.project3D(new THREE.Vector3( 1.6, 0.16 + 134 * COURSE_H + 1.2, 0.0), camera);
      tags.push({{
        pt: pTyo,
        title: `TOKYO: ${{Math.max(1, droppedCount)}} BIG MACS`,
        sub: "12 BRICKS EACH (12.2m)",
        borderCol: "#22C55E",
        fillCol: "rgba(6, 36, 20, 0.88)",
      }});
      tags.push({{
        pt: pNbo,
        title: "NAIROBI: 1 BIG MAC",
        sub: "134 BRICKS (2.23 FULL HOURS!)",
        borderCol: "#FF3B5C",
        fillCol: "rgba(68, 8, 22, 0.88)",
      }});
    }}
    C.drawCinemaCallouts(ctx, tags);

    // Full-Bleed Minimal Cinema Header
    const curBricks = Math.round(built[activeIdx]);
    C.drawMinimalCinemaHeader(ctx, {{
      seriesBadge: "YOU vs 8 BILLION #8",
      badgeColor: "#F5B82E",
      badgeW: 292,
      liveStat: isPullback ? "134 BRICKS · 11x" : `${{curBricks}} BRICKS (${{ac.min.toFixed(1)}}m)`,
      liveStatColor: isPullback ? "#FF3B5C" : ac.hex,
      leftStat: isPullback ? "11 BURGERS" : "12 BRICKS",
      leftColor: "#22C55E",
      rightStat: isPullback ? "1 BURGER" : "134 BRICKS",
      rightColor: "#FF3B5C",
      subhead: isPullback ? "12 BRICKS = 11 BIG MACS (TOKYO) vs 134 BRICKS = 1 (NAIROBI)" : "1 BRICK = 1 MINUTE OF WORK TO REACH ONE BIG MAC",
    }});

    C.drawCinemaCaptions(
      ctx, t, subs,
      isPullback ? "#FF5C77" : "#F5B82E",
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
    parser.add_argument("--qa", default=None, help="'auto' or comma timestamps")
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
        ("qa_01_frame0_tokyo_bricks.png", 0.45),
        ("qa_02_shanghai_tower_climb.png", tr["t_shanghai"] + 2.4),
        ("qa_03_nairobi_134_summit_reach.png", tr["t_nairobi"] + 2.4),
        ("qa_04_pullback_134_vs_12_bricks.png", tr["t_cta"] + 1.2),
    ]

    if args.qa:
        c3d.render_cinema3d_video(html, HTML_PATH, OUT_VIDEO, QA_DIR, qa_times, None, total_dur, qa_only=args.qa)
        return

    t_break_60 = tr["t_mumbai"] + 1.55
    chime_events = [
        (tr["t_ubs"], 523.25, 0.75),
        (tr["t_tyo_nyc"], 587.33, 0.80),
        (tr["t_shanghai"], 659.25, 0.85),
        (tr["t_mumbai"], 493.88, 0.88),
        (tr["t_cta"], 783.99, 0.88),
    ]
    # Rhythmic brick-clink & 11-burger drop hits!
    pulse_events = [tr["t_pullback"] + 0.36 + k * 0.18 for k in range(11)]
    audio = c3d.synthesize_cinema_mix(
        voice_stereo,
        chime_events=chime_events,
        shatter_times=[t_break_60, tr["t_pullback"]],
        pulse_events=pulse_events,
        bpm=122.0,
    )
    c3d.render_cinema3d_video(html, HTML_PATH, OUT_VIDEO, QA_DIR, qa_times, audio, total_dur, workers=args.workers)


if __name__ == "__main__":
    main()
