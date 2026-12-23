#!/usr/bin/env python3
"""
MovingData Cinema3D Studio v4 — ep33: BODY TEST #6 — The 60-Stair Heart Climb Sim.

Character-Driven Storytelling Arc (Zack D. Films x Apple Fitness+ x Medical X-Ray):
  1. NO floating heart at Frame 0! Opens on an articulated 3D sim climber actively
     striding up a monumental 4-flight / 60-step architectural staircase with live
     glowing step LEDs and flight markers.
  2. A translucent emerald "45s ELITE PACE" ghost runner glides ahead up the flights
     to the summit (<45s = 10 METs) while our main climber slows down past 60s.
  3. At >90s, our exhausted climber stops hunched forward with hands braced on his
     knees — chest heaving, brows furrowed, volumetric 3D breath-puff clouds & sweat
     droplets bursting out ("huffing & puffing!").
  4. CLIMAX: Camera zooms straight into his heaving chest -> his torso smoothly
     dissolves into a translucent X-Ray silhouette revealing the Blender-sculpted
     anatomical 3D heart pounding at 156 BPM with live 3D ECG spike waves, amber/crimson
     Stress-Echo wall warning, and the verified 58% abnormal scan / 3x risk reveal!

Verified primary source:
  Peteiro et al., European Society of Cardiology (EACVI 2020, n=165, 4 flights = 60 stairs)
  experiments/data/stair_climb_esc_2020.csv

Usage:
  python3 experiments/stair_climb_3d_cinema.py --qa auto
  python3 experiments/stair_climb_3d_cinema.py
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

DATA_CSV = ROOT / "experiments" / "data" / "stair_climb_esc_2020.csv"
ASSETS_JS = ROOT / "assets" / "models" / "cardiac_cinema_assets.js"
OUT_VIDEO = ROOT / "output" / "exp_stair_climb_3d_v1.mp4"
HTML_PATH = ROOT / "output" / "exp_stair_climb_3d_canvas.html"
QA_DIR = ROOT / "output" / "qa_ep33_stair_climb_3d"
TTS_CACHE = ROOT / "output" / "_tts_ep33_stair_3d"

NARRATION_BEATS = [
    "Sixty stairs can test your heart in one minute.",
    "Spanish cardiologists timed patients climbing four flights without running, then scanned their hearts under stress.",
    "Finishing under forty-five seconds meant elite ten-MET fitness and under one percent yearly mortality risk.",
    "Clearing sixty seconds put patients in the pass zone, where about one in three still showed imaging flags.",
    "Taking longer than ninety seconds left climbers gasping, dropped fitness below eight METs, and tripled ten-year risk.",
    "Zoom inside a racing heart: fifty-eight percent over ninety seconds had abnormal heart scans.",
    "Time four flights safely and drop your seconds below. Follow for Body Test 7 tomorrow.",
]
BEAT_GAPS = [0.28, 0.30, 0.32, 0.32, 0.34, 0.30]

NUM_ALIASES = {
    "forty-five": ("forty-five", "forty", "45"),
    "sixty": ("sixty", "60"),
    "ninety": ("ninety", "90"),
    "fifty-eight": ("fifty-eight", "fifty", "58"),
}


def load_stair_dataset() -> dict[str, dict]:
    assert DATA_CSV.exists(), f"Missing verified CSV: {DATA_CSV}"
    rows: dict[str, dict] = {}
    with DATA_CSV.open("r", encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f):
            rows[row["tier_key"].strip()] = {
                "label": row["label"].strip(),
                "time_sec": int(row["time_sec"]),
                "flights": int(row["flights"]),
                "steps": int(row["steps"]),
                "mets": float(row["mets"]),
                "abnormal_echo_pct": int(row["abnormal_echo_pct"]),
                "annual_mortality_pct": float(row["annual_mortality_pct"]),
            }
    assert rows["elite"]["time_sec"] == 45 and rows["elite"]["steps"] == 60
    assert rows["pass"]["time_sec"] == 60 and rows["pass"]["abnormal_echo_pct"] == 32
    assert rows["slow"]["time_sec"] == 90 and rows["slow"]["abnormal_echo_pct"] == 58
    return rows


def build_triggers(bw: list[tuple[float, float]], beat_words: list[list[dict]], total_dur: float) -> dict:
    b0, b1, b2, b3, b4, b5, b6 = beat_words
    t_study = bw[1][0]
    t_elite = bw[2][0]
    t_pass = bw[3][0]
    t_slow = bw[4][0]
    t_zoom = bw[5][0]
    t_shatter = c3d.word_time(b5, ("fifty-eight", "abnormal", "heart"), bw[5][0] + 1.5, min_t=bw[5][0] + 0.8, aliases=NUM_ALIASES)
    t_cta = bw[6][0]
    t_follow = c3d.word_time(b6, ("follow", "body"), bw[6][1] - 1.7, min_t=t_cta + 1.0)
    tr = {
        "t_study": t_study,
        "t_elite": t_elite,
        "t_pass": t_pass,
        "t_slow": t_slow,
        "t_zoom": t_zoom,
        "t_shatter": t_shatter,
        "t_cta": t_cta,
        "t_follow": t_follow,
        "total_dur": total_dur,
    }
    print(f"[stair3d-v4] Total duration = {total_dur:.2f}s | Final hold after t_follow = {total_dur - t_follow:.2f}s")
    for k, v in tr.items():
        print(f"  {k:12s} = {v:.2f}s")
    assert 35.0 <= total_dur <= 42.5, f"Runtime {total_dur:.2f}s outside 35-42.5s"
    assert total_dur - t_follow <= 3.5, f"Final hold too long: {total_dur - t_follow:.2f}s"
    return tr


def build_html(sim: dict) -> str:
    assert ASSETS_JS.exists(), f"Missing Blender-sculpted cardiac assets: {ASSETS_JS}"
    three_uri = c3d.THREE_JS_PATH.resolve().as_uri()
    assets_uri = ASSETS_JS.resolve().as_uri()
    sim_json = json.dumps(sim)
    tmpl = f"""<!DOCTYPE html>
<html>
<head>
<meta charset="utf-8" />
<style>
  html, body {{ margin: 0; padding: 0; width: 1080px; height: 1920px; overflow: hidden; background: #040814; }}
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
  const ASSETS = window.CARDIAC_ASSETS;

  const studio = C.createCinemaV3("c", {{
    bgHex: 0x050a18,
    fogDensity: 0.011,
    fov: 40,
    coneLeft: 0x38eff0,
    coneRight: 0xff3b5c,
  }});
  const {{ ctx, renderer, scene, camera }} = studio;

  // -------------------------------------------------------------------------
  // 1. Monumental 4-Flight / 60-Step Architectural Glass & Obsidian Staircase!
  //    Ascends straight along -Z (rise=0.26, run=0.44 per step) with 3 flight landings!
  // -------------------------------------------------------------------------
  const TOTAL_STEPS = 60;
  const RISE = 0.26;
  const RUN = 0.44;
  const STAIR_W = 3.4;

  function stepPos(stepFloat, xOff = 0) {{
    const sf = C.clamp(stepFloat, 0, TOTAL_STEPS);
    // Add short visual landing offsets after flights 1, 2, 3 (steps 15, 30, 45)
    let landZ = 0;
    if (sf > 15) landZ += 0.9;
    if (sf > 30) landZ += 0.9;
    if (sf > 45) landZ += 0.9;
    return new THREE.Vector3(xOff, sf * RISE, -sf * RUN - landZ);
  }}

  const stairGroup = new THREE.Group();
  scene.add(stairGroup);

  const treadMat = C.makeCinemaMetalShader({{ color: 0x111e38, metalness: 0.72, roughness: 0.28, rimLeft: 0x38eff0, rimRight: 0x6366f1 }});
  const riserMat = C.makeCinemaMetalShader({{ color: 0x081022, metalness: 0.80, roughness: 0.34, rimLeft: 0x22d3ee, rimRight: 0x1e293b }});
  const chromeMat = C.makeCinemaMetalShader({{ color: 0xcbd5e1, metalness: 0.94, roughness: 0.16, rimLeft: 0x38eff0, rimRight: 0xf8fafc }});
  const glassRailMat = C.makeXRayShader({{ color: 0x38eff0, core: 0x071830, opacity: 0.32, power: 2.2 }});

  const treadGeo = new THREE.BoxGeometry(STAIR_W, 0.12, RUN + 0.08);
  const riserGeo = new THREE.BoxGeometry(STAIR_W, RISE + 0.04, 0.10);
  const stripGeo = new THREE.BoxGeometry(STAIR_W - 0.16, 0.042, 0.06);
  const stairSteps = [];

  for (let i = 0; i <= TOTAL_STEPS; i++) {{
    const p = stepPos(i, 0);
    const isLanding = (i === 15 || i === 30 || i === 45 || i === 60);
    const depth = isLanding ? 1.34 : (RUN + 0.08);

    const g = new THREE.Group();
    g.position.copy(p);

    const tread = new THREE.Mesh(isLanding ? new THREE.BoxGeometry(STAIR_W, 0.14, depth) : treadGeo, treadMat);
    tread.position.set(0, -0.06, isLanding ? -0.45 : 0);
    g.add(tread);

    if (i > 0) {{
      const riser = new THREE.Mesh(riserGeo, riserMat);
      riser.position.set(0, -RISE * 0.5, RUN * 0.5);
      g.add(riser);
    }}

    // Crisp glowing LED step edge strip!
    const ledMat = new THREE.MeshBasicMaterial({{ color: isLanding ? 0x38eff0 : 0x1d3b66 }});
    const led = new THREE.Mesh(stripGeo, ledMat);
    led.position.set(0, 0.015, RUN * 0.5 + 0.01);
    g.add(led);

    // Architectural under-beam support pillars every 15 steps (each flight landing!)
    if (isLanding && i > 0) {{
      for (const sx of [-1.45, 1.45]) {{
        const col = new THREE.Mesh(new THREE.CylinderGeometry(0.11, 0.14, p.y, 12), riserMat);
        col.position.set(sx, -p.y * 0.5, -0.45);
        g.add(col);
      }}
    }}

    stairGroup.add(g);
    stairSteps.push({{ idx: i, ledMat, isLanding, pos: p }});
  }}

  // Sleek Side Chrome Handrails + Frosted Glass Balustrades along both sides of the staircase!
  for (const side of [-1, 1]) {{
    const rx = side * (STAIR_W * 0.5 + 0.08);
    const railPts = [];
    for (let i = 0; i <= 60; i += 5) {{
      const p = stepPos(i, rx);
      railPts.push(new THREE.Vector3(p.x, p.y + 1.05, p.z));
    }}
    const rCurve = new THREE.CatmullRomCurve3(railPts);
    stairGroup.add(new THREE.Mesh(new THREE.TubeGeometry(rCurve, 72, 0.042, 8, false), chromeMat));

    // Balustrade support posts every 10 steps
    for (let i = 0; i <= 60; i += 10) {{
      const p = stepPos(i, rx);
      const post = new THREE.Mesh(new THREE.CylinderGeometry(0.032, 0.036, 1.08, 8), chromeMat);
      post.position.set(p.x, p.y + 0.52, p.z);
      stairGroup.add(post);
    }}
  }}

  // Glowing Summit Finish Arch at Step 60!
  const pTop = stepPos(60, 0);
  const finishArch = new THREE.Mesh(
    new THREE.TorusGeometry(1.75, 0.075, 12, 48, Math.PI),
    new THREE.MeshBasicMaterial({{ color: 0x22c55e }})
  );
  finishArch.position.set(0, pTop.y + 0.05, pTop.z - 0.55);
  stairGroup.add(finishArch);

  // Studio floor beneath staircase + soft ambient glow pool
  const floorDisc = new THREE.Mesh(
    new THREE.CircleGeometry(38, 48),
    C.makeCinemaMetalShader({{ color: 0x050b18, metalness: 0.72, roughness: 0.34 }})
  );
  floorDisc.rotation.x = -Math.PI * 0.5;
  floorDisc.position.set(0, -0.14, -12);
  scene.add(floorDisc);

  // Subtle floating studio atmosphere dust
  const dPos = new Float32Array(110 * 3);
  for (let i = 0; i < 110; i++) {{
    dPos[i * 3]     = ((i * 73 % 100) / 100 - 0.5) * 16;
    dPos[i * 3 + 1] = 0.5 + (i * 41 % 160) * 0.11;
    dPos[i * 3 + 2] = -((i * 59 % 100) / 100) * 32 + 2;
  }}
  const dGeo = new THREE.BufferGeometry();
  dGeo.setAttribute("position", new THREE.BufferAttribute(dPos, 3));
  const dust = new THREE.Points(dGeo, new THREE.PointsMaterial({{
    map: C.makeRadialGlowTexture(150, 235, 255, 0.85), size: 0.22, transparent: true, opacity: 0.30, blending: THREE.AdditiveBlending, depthWrite: false,
  }}));
  scene.add(dust);

  // -------------------------------------------------------------------------
  // 2. Articulated 3D Sim Characters!
  //    - Hero Runner ("YOU"): solid matte sportswear -> climbs -> huffs -> torso turns X-Ray!
  //    - Ghost Runner ("45s ELITE PACE"): translucent emerald pace ghost striding up ahead!
  // -------------------------------------------------------------------------
  const hero = C.createSimCharacter({{
    shirtColor: 0x0284c7,
    pantsColor: 0x0f172a,
    skinColor:  0xf1c29b,
    shoeColor:  0xf8fafc,
    accentColor: 0x38eff0,
    headband: true,
    longPants: false,
  }});
  // Face -Z (climbing UP the stairs!)
  hero.root.rotation.y = Math.PI;
  scene.add(hero.root);

  const eliteGhost = C.createSimCharacter({{
    ghost: true,
    opacity: 0.42,
    shirtColor: 0x22c55e,
    pantsColor: 0x16a34a,
    skinColor:  0x4ade80,
    shoeColor:  0x86efac,
    accentColor: 0x22c55e,
    headband: true,
  }});
  eliteGhost.root.rotation.y = Math.PI;
  scene.add(eliteGhost.root);

  // Volumetric 3D Breath-Puff Clouds + Sweat Droplets for Exhausted Huffing!
  const breathFX = C.createBreathAndSweatFX(scene);

  // -------------------------------------------------------------------------
  // 3. Blender-Sculpted Anatomical 3D Heart + Mini X-Ray Ribcage INSIDE Hero's Chest!
  //    COMPLETELY HIDDEN during climb & huff -> REVEALED ONLY on X-Ray Chest Zoom!
  // -------------------------------------------------------------------------
  const innerCardiacGroup = new THREE.Group();
  innerCardiacGroup.visible = false;
  innerCardiacGroup.scale.setScalar(0.155); // anatomically proportional inside hero's chest!
  // Rotate so anterior heart faces outward toward zooming front-3/4 camera
  innerCardiacGroup.rotation.y = 0.25;
  hero.heartSocket.add(innerCardiacGroup);

  const heartMat = C.makeCardiacOrganShader({{
    baseColor: 0x7a0f24,
    stressColor: 0xf43f5e,
    rimColor: 0xff3b5c,
    beatAmp: 0.085,
  }});
  const heartMesh = new THREE.Mesh(C.unpackBlenderMesh(ASSETS.heart), heartMat);
  const vesselMat = C.makeCardiacOrganShader({{
    baseColor: 0x52122a,
    stressColor: 0xe11d48,
    rimColor: 0xff3b5c,
    beatAmp: 0.028,
  }});
  const vesselMesh = new THREE.Mesh(C.unpackBlenderMesh(ASSETS.vessels), vesselMat);
  const coroMat = C.makeEnergyRibbonShader({{
    color: 0xff3b5c,
    hotColor: 0xfde047,
    speed: 4.5,
    opacity: 0.72,
  }});
  const coroMesh = new THREE.Mesh(C.unpackBlenderMesh(ASSETS.coronaries), coroMat);
  const miniRibMat = C.makeXRayShader({{
    color: 0xff3b5c,
    core: 0x280614,
    opacity: 0.42,
    power: 2.2,
  }});
  const miniRibs = new THREE.Mesh(C.unpackBlenderMesh(ASSETS.ribcage), miniRibMat);
  miniRibs.scale.setScalar(0.95);
  innerCardiacGroup.add(heartMesh, vesselMesh, coroMesh, miniRibs);

  // Live 3D Glowing Crimson ECG Heartbeat Ribbon orbiting right across hero's X-Ray chest!
  const ECG_N = 96;
  const ecgGeo = new THREE.BufferGeometry();
  ecgGeo.setAttribute("position", new THREE.BufferAttribute(new Float32Array(ECG_N * 3), 3));
  const ecgMat = new THREE.LineBasicMaterial({{ color: 0xff3b5c, transparent: true, opacity: 0.96 }});
  const ecgLine = new THREE.Line(ecgGeo, ecgMat);
  ecgLine.visible = false;
  scene.add(ecgLine);

  const ecgGeo2 = new THREE.BufferGeometry();
  ecgGeo2.setAttribute("position", new THREE.BufferAttribute(new Float32Array(ECG_N * 3), 3));
  const ecgLine2 = new THREE.Line(ecgGeo2, new THREE.LineBasicMaterial({{ color: 0xfde047, transparent: true, opacity: 0.78 }}));
  ecgLine2.visible = false;
  scene.add(ecgLine2);

  function evalEcgWave(phase) {{
    const p = ((phase % 1) + 1) % 1;
    let v = 0;
    v += 0.14 * Math.exp(-Math.pow((p - 0.14) / 0.030, 2));
    v -= 0.20 * Math.exp(-Math.pow((p - 0.25) / 0.012, 2));
    v += 1.35 * Math.exp(-Math.pow((p - 0.29) / 0.015, 2));
    v -= 0.40 * Math.exp(-Math.pow((p - 0.33) / 0.014, 2));
    v -= 0.30 * Math.exp(-Math.pow((p - 0.42) / 0.045, 2)); // ischemic ST depression!
    v -= 0.22 * Math.exp(-Math.pow((p - 0.54) / 0.050, 2));
    return v;
  }}

  // Shatter shard burst positioned dynamically at hero's chest on `t_shatter`!
  const huffStep = 49.0;
  const huffBase = stepPos(huffStep, -0.45);
  const shardBurst = C.createShardBurst(scene, new THREE.Vector3(huffBase.x, huffBase.y + 1.05, huffBase.z), 48, [0xff3b5c, 0xf59e0b, 0x38eff0, 0xfde047]);

  // -------------------------------------------------------------------------
  // 4. Simulation Timeline Curves: Climb -> Slow Down -> Stop & Huff -> X-Ray Heart Zoom!
  // -------------------------------------------------------------------------
  function evalHeroStep(t) {{
    if (t < tr.t_study) return C.lerp(2.0, 11.0, C.clamp(t / tr.t_study, 0, 1));
    if (t < tr.t_elite) return C.lerp(11.0, 24.0, C.clamp((t - tr.t_study) / (tr.t_elite - tr.t_study), 0, 1));
    if (t < tr.t_pass)  return C.lerp(24.0, 38.0, C.clamp((t - tr.t_elite) / (tr.t_pass - tr.t_elite), 0, 1));
    if (t < tr.t_slow)  return C.lerp(38.0, 47.0, C.easeOutCubic(C.clamp((t - tr.t_pass) / (tr.t_slow - tr.t_pass), 0, 1)));
    // Slows to a grinding halt at Step 49 right as Beat 4 begins, then drops to hands-on-knees huffing!
    return C.lerp(47.0, huffStep, C.easeOutCubic(C.clamp((t - tr.t_slow) / 1.0, 0, 1)));
  }}

  function evalEliteStep(t) {{
    if (t < tr.t_elite - 0.5) return 22.0;
    const u = C.clamp((t - (tr.t_elite - 0.5)) / 7.8, 0, 1);
    return C.lerp(22.0, 56.0, u);
  }}

  function evalClockSec(t) {{
    if (t < tr.t_elite) return C.lerp(4, 34, C.clamp(t / tr.t_elite, 0, 1));
    if (t < tr.t_pass)  return C.lerp(34, 56, C.clamp((t - tr.t_elite) / (tr.t_pass - tr.t_elite), 0, 1));
    if (t < tr.t_slow)  return C.lerp(56, 86, C.clamp((t - tr.t_pass) / (tr.t_slow - tr.t_pass), 0, 1));
    return C.lerp(86, 98, C.easeOutCubic(C.clamp((t - tr.t_slow) / 2.2, 0, 1)));
  }}

  function evalBpm(t) {{
    if (t < tr.t_elite) return C.lerp(88, 114, C.clamp(t / tr.t_elite, 0, 1));
    if (t < tr.t_slow)  return C.lerp(114, 138, C.clamp((t - tr.t_elite) / (tr.t_slow - tr.t_elite), 0, 1));
    return C.lerp(138, 162, C.easeOutCubic(C.clamp((t - tr.t_slow) / 2.8, 0, 1)));
  }}

  // Pre-compute hero chest world coordinates for crisp X-Ray zoom camera lock!
  const chestWorld = new THREE.Vector3();
  const mouthWorld = new THREE.Vector3();
  const headFwd = new THREE.Vector3();

  window.renderFrame = function(t) {{
    const hStep = evalHeroStep(t);
    const eStep = evalEliteStep(t);
    const clkSec = evalClockSec(t);
    const bpm = evalBpm(t);

    const isHuffing = t >= tr.t_slow + 0.9;
    const zoomU = C.easeInOutCubic(C.clamp((t - tr.t_zoom) / 1.45, 0, 1));
    const isRiskReveal = t >= tr.t_shatter;

    // 1. Place & Pose Hero Climber!
    const hPos = stepPos(hStep, -0.55);
    hero.root.position.copy(hPos);
    // Slightly turn hero 3/4 toward camera when stopping to huff & during X-Ray chest zoom!
    const turnToCam = C.easeInOutCubic(C.clamp((t - (tr.t_slow + 0.5)) / 1.1, 0, 1));
    hero.root.rotation.y = C.lerp(Math.PI, Math.PI * 0.22, turnToCam);

    if (!isHuffing) {{
      const fatigue = C.clamp((t - tr.t_pass) / Math.max(0.5, tr.t_slow - tr.t_pass), 0, 0.85);
      C.poseSimCharacter(hero, "climb", hStep * 1.95, {{ fatigue }});
    }} else {{
      // Heavy hands-on-knees huffing! Slightly upright chest during full X-Ray zoom so heart reads crystal clear!
      C.poseSimCharacter(hero, "huff", t * 7.8, {{ fatigue: 1.0 }});
      if (zoomU > 0.01) {{
        // Gently straighten torso slightly as camera dives into chest so heart sits squarely framed!
        hero.torsoPivot.rotation.x = C.lerp(hero.torsoPivot.rotation.x, 0.22, zoomU * 0.78);
        hero.headPivot.rotation.x  = C.lerp(hero.headPivot.rotation.x,  0.10, zoomU * 0.65);
      }}
    }}

    // Shift Hero's accent color cyan -> amber -> crimson as exertion climbs!
    const accHex = isRiskReveal ? 0xff3b5c : (isHuffing ? 0xf59e0b : 0x38eff0);
    hero.accMat.uniforms.uColor.value.setHex(accHex);
    hero.setXRay(zoomU, isRiskReveal ? 0xff3b5c : 0xf59e0b);

    // 2. Place & Pose Translucent Emerald 45s Elite Ghost Runner!
    const showElite = t >= tr.t_elite - 0.5 && t < tr.t_zoom + 0.3;
    eliteGhost.root.visible = showElite;
    if (showElite) {{
      const ePos = stepPos(eStep, 0.58);
      eliteGhost.root.position.copy(ePos);
      if (eStep < 59.5) {{
        C.poseSimCharacter(eliteGhost, "climb", eStep * 2.2, {{ fatigue: 0 }});
      }} else {{
        C.poseSimCharacter(eliteGhost, "celebrate", t * 5.0);
      }}
    }}

    // Force matrix update so mouth & chest world coordinates are exact!
    hero.root.updateMatrixWorld(true);
    hero.mouthAnchor.getWorldPosition(mouthWorld);
    hero.heartSocket.getWorldPosition(chestWorld);
    headFwd.set(0, -0.22, 1.0).applyQuaternion(hero.headPivot.getWorldQuaternion(new THREE.Quaternion())).normalize();

    // 3. Volumetric 3D Breath-Puff Clouds + Sweat Droplets while Huffing (fades down once inside X-Ray)!
    const breathActive = isHuffing && zoomU < 0.85;
    breathFX.update(t, breathActive, mouthWorld, headFwd, 1.0 - zoomU * 0.75, true);

    // 4. Reveal Blender-Sculpted Beating 3D Heart ONLY during X-Ray Chest Zoom!
    const showHeart = zoomU > 0.08;
    innerCardiacGroup.visible = showHeart;
    ecgLine.visible = showHeart;
    ecgLine2.visible = showHeart;

    if (showHeart) {{
      const beatPhase = (t * (bpm / 60.0)) % 1.0;
      const stress = C.clamp((t - tr.t_zoom) / 1.6, 0.35, 1.0);
      heartMat.uniforms.uTime.value = t;
      heartMat.uniforms.uBeatPhase.value = beatPhase;
      heartMat.uniforms.uStress.value = stress;
      heartMat.uniforms.uEchoAngle.value = isRiskReveal ? (t * 2.8) % (Math.PI * 2) : -99.0;
      heartMat.uniforms.uScanY.value = chestWorld.y + Math.sin(t * 2.8) * 0.26;
      vesselMat.uniforms.uTime.value = t;
      vesselMat.uniforms.uBeatPhase.value = beatPhase;
      vesselMat.uniforms.uStress.value = stress;
      coroMat.uniforms.uTime.value = t;
      miniRibMat.uniforms.uTime.value = t;
      innerCardiacGroup.scale.setScalar(C.lerp(0.08, 0.175, zoomU));

      // Live scrolling crimson ECG ribbon arcing cleanly right below his X-Ray chest!
      const e1 = ecgGeo.attributes.position.array;
      const e2 = ecgGeo2.attributes.position.array;
      for (let i = 0; i < ECG_N; i++) {{
        const u = i / (ECG_N - 1);
        const lx = C.lerp(-0.66, 0.66, u);
        const wv = evalEcgWave(u * 2.3 - t * (bpm / 60.0) * 0.85) * 0.14;
        const wx = chestWorld.x + lx;
        const wy = chestWorld.y - 0.34 + wv;
        const wz = chestWorld.z + 0.32;
        e1[i*3] = wx; e1[i*3+1] = wy; e1[i*3+2] = wz;
        e2[i*3] = wx; e2[i*3+1] = wy + 0.012; e2[i*3+2] = wz + 0.01;
      }}
      ecgGeo.attributes.position.needsUpdate = true;
      ecgGeo2.attributes.position.needsUpdate = true;
    }}

    // 5. Light up 60 stair LED strips as climbers ascend!
    for (const st of stairSteps) {{
      if (st.idx <= Math.floor(hStep)) {{
        st.ledMat.color.setHex(isRiskReveal ? 0xff3b5c : (isHuffing ? 0xf59e0b : 0x38eff0));
      }} else if (showElite && st.idx <= Math.floor(eStep)) {{
        st.ledMat.color.setHex(0x22c55e);
      }} else {{
        st.ledMat.color.setHex(st.isLanding ? 0x264b7a : 0x132645);
      }}
    }}
    finishArch.material.color.setHex(isRiskReveal ? 0xff3b5c : 0x22c55e);
    shardBurst.update(t, tr.t_shatter);
    dust.rotation.y = t * 0.015;

    // -----------------------------------------------------------------------
    // 6. Dynamic Character-Tracking Camera Choreography!
    //    Climb 3/4 Follow -> Wide Race vs Elite Ghost -> Huffing Close-Up -> X-Ray CHEST ZOOM!
    // -----------------------------------------------------------------------
    let camPos = new THREE.Vector3();
    let camTgt = new THREE.Vector3();
    let camRoll = 0;

    if (t < tr.t_elite) {{
      // Act 1: Dynamic 3/4 front-right glide tracking the climber striding up Flight 1 & 2!
      const u = C.clamp(t / tr.t_elite, 0, 1);
      camPos.set(hPos.x + C.lerp(2.7, 3.3, u), hPos.y + 1.55, hPos.z + C.lerp(3.2, 3.6, u));
      camTgt.set(hPos.x + 0.1, hPos.y + 1.05, hPos.z - 0.5);
      camRoll = 0.02;
    }} else if (t < tr.t_pass) {{
      // Act 2: Pull wider to show BOTH Hero & Emerald 45s Elite Ghost climbing side-by-side!
      const u = C.easeInOutCubic(C.clamp((t - tr.t_elite) / (tr.t_pass - tr.t_elite), 0, 1));
      const ePos = stepPos(eStep, 0.58);
      const midY = (hPos.y + ePos.y) * 0.5;
      const midZ = (hPos.z + ePos.z) * 0.5;
      camPos.set(C.lerp(3.6, 4.8, u), midY + 1.45, midZ + C.lerp(7.2, 8.2, u));
      camTgt.set(0.0, midY + 0.90, midZ - 0.2);
      camRoll = -0.02;
    }} else if (t < tr.t_slow + 0.9) {{
      // Act 3: Move in closer as Hero slows down & struggles up Flight 4!
      const u = C.easeInOutCubic(C.clamp((t - tr.t_pass) / (tr.t_slow + 0.9 - tr.t_pass), 0, 1));
      camPos.set(hPos.x + C.lerp(4.4, 2.0, u), hPos.y + C.lerp(2.5, 1.45, u), hPos.z + C.lerp(5.2, 2.75, u));
      camTgt.set(hPos.x + 0.05, hPos.y + C.lerp(1.6, 1.02, u), hPos.z - C.lerp(1.5, 0.0, u));
    }} else if (t < tr.t_zoom) {{
      // Act 4: INTIMATE HUFFING & PUFFING CLOSE-UP (hands on knees, breath clouds + sweat!)
      const u = C.easeInOutCubic(C.clamp((t - (tr.t_slow + 0.9)) / Math.max(0.5, tr.t_zoom - (tr.t_slow + 0.9)), 0, 1));
      camPos.set(hPos.x + C.lerp(2.0, 1.35, u), hPos.y + C.lerp(1.45, 1.25, u), hPos.z + C.lerp(2.75, 2.45, u));
      camTgt.set(hPos.x + 0.05, hPos.y + 1.02, hPos.z + 0.08);
    }} else if (t < tr.t_cta) {{
      // Act 5: DRAMATIC X-RAY ZOOM INTO HIS CHEST -> RACING 162 BPM HEART + LIVE ECG + RISK TAGS!
      const u = C.easeInOutCubic(C.clamp((t - tr.t_zoom) / 1.45, 0, 1));
      const startP = new THREE.Vector3(hPos.x + 1.35, hPos.y + 1.25, hPos.z + 2.45);
      const endP   = new THREE.Vector3(chestWorld.x + 0.36, chestWorld.y + 0.05, chestWorld.z + 1.88);
      camPos.lerpVectors(startP, endP, u);
      camTgt.lerpVectors(new THREE.Vector3(hPos.x + 0.05, hPos.y + 1.02, hPos.z + 0.08), chestWorld.clone().add(new THREE.Vector3(0, -0.04, 0)), u);
    }} else {{
      // Act 6: Slight heroic pull-out showing hunched X-Ray climber + glowing racing heart + ECG!
      const u = C.easeInOutCubic(C.clamp((t - tr.t_cta) / (tr.total_dur - tr.t_cta), 0, 1));
      const pA = new THREE.Vector3(chestWorld.x + 0.36, chestWorld.y + 0.05, chestWorld.z + 1.88);
      const pB = new THREE.Vector3(chestWorld.x + 0.58, chestWorld.y + 0.14, chestWorld.z + 2.15);
      camPos.lerpVectors(pA, pB, u);
      camTgt.copy(chestWorld).add(new THREE.Vector3(0, -0.06, 0));
    }}

    // Subtle heartbeat impact tremor during X-Ray risk reveal!
    if (t >= tr.t_shatter && t < tr.t_shatter + 0.40) {{
      const dec = 1 - (t - tr.t_shatter) / 0.40;
      camPos.x += Math.sin(t * 88) * 0.08 * dec;
      camPos.y += Math.cos(t * 76) * 0.06 * dec;
    }}
    camera.position.copy(camPos);
    camera.lookAt(camTgt);
    if (Math.abs(camRoll) > 0.001) camera.rotateZ(camRoll);

    renderer.render(scene, camera);
    C.compositeV3(studio, showHeart ? 0.18 : 0.12, 4);

    // -----------------------------------------------------------------------
    // 7. Minimal 3D-Tracked Callouts Synced to Character Storytelling!
    // -----------------------------------------------------------------------
    const tags = [];
    if (t < tr.t_elite) {{
      const pHead = C.project3D(new THREE.Vector3(hPos.x, hPos.y + 2.05, hPos.z), camera);
      tags.push({{ pt: pHead, title: `STEP ${{Math.min(60, Math.round(hStep))}} / 60`, sub: "4 FLIGHTS · NO RUNNING", borderCol: "#38EFF0" }});
    }} else if (t < tr.t_pass) {{
      const ePos = stepPos(eStep, 0.58);
      const pElite = C.project3D(new THREE.Vector3(ePos.x, ePos.y + 2.05, ePos.z), camera);
      const pYou   = C.project3D(new THREE.Vector3(hPos.x, hPos.y + 2.05, hPos.z), camera);
      tags.push({{ pt: pElite, title: "UNDER 45 SEC · ELITE", sub: "10 METs (<1%/YR RISK)", borderCol: "#22C55E" }});
      tags.push({{ pt: pYou,   title: `YOU: STEP ${{Math.round(hStep)}}`, sub: "CLIMBING FAST...", borderCol: "#38EFF0" }});
    }} else if (t < tr.t_slow + 0.9) {{
      const pHead = C.project3D(new THREE.Vector3(hPos.x, hPos.y + 2.05, hPos.z), camera);
      tags.push({{ pt: pHead, title: "UNDER 60 SEC · PASS", sub: "32% STILL HAD ECHO FLAGS", borderCol: "#38EFF0" }});
    }} else if (t < tr.t_zoom) {{
      const pHead = C.project3D(new THREE.Vector3(hPos.x, hPos.y + 1.72, hPos.z), camera);
      tags.push({{ pt: pHead, title: `${{Math.round(clkSec)}} SEC · OUT OF BREATH`, sub: "<8 METs · 3x HIGHER 10-YR RISK", borderCol: "#F59E0B", fillCol: "rgba(56, 28, 6, 0.84)" }});
    }} else {{
      const pTopH = C.project3D(chestWorld.clone().add(new THREE.Vector3(0.0, 0.24, 0.12)), camera);
      const pBotH = C.project3D(chestWorld.clone().add(new THREE.Vector3(0.0, -0.34, 0.22)), camera);
      tags.push({{ pt: pTopH, title: `${{Math.round(bpm)}} BPM · RACING HEART`, sub: "58% ABNORMAL HEART SCANS (>90s)", borderCol: "#FF3B5C", fillCol: "rgba(68, 8, 22, 0.88)" }});
      if (isRiskReveal) {{
        tags.push({{ pt: pBotH, title: "3x HIGHER 10-YEAR RISK", sub: "vs 32% UNDER 60 SEC (ESC n=165)", borderCol: "#F59E0B", fillCol: "rgba(44, 18, 6, 0.86)" }});
      }}
    }}
    C.drawCinemaCallouts(ctx, tags);

    // Full-Bleed Minimal Cinema Header
    C.drawMinimalCinemaHeader(ctx, {{
      seriesBadge: "BODY TEST #6",
      badgeColor: "#22C55E",
      badgeW: 214,
      liveStat: showHeart ? `${{Math.round(clkSec)}}s · ${{Math.round(bpm)}} BPM` : `${{Math.round(clkSec)}}s · STEP ${{Math.min(60, Math.round(hStep))}}/60`,
      liveStatColor: isRiskReveal ? "#FF3B5C" : (isHuffing ? "#F59E0B" : "#38EFF0"),
      leftStat: "<60 SEC",
      leftColor: "#38EFF0",
      rightStat: isRiskReveal ? "58% RISK" : ">90 SEC",
      rightColor: "#FF3B5C",
      subhead: isRiskReveal ? "58% OVER 90 SEC HAD ABNORMAL HEART SCANS" : "60 STAIRS TEST YOUR HEART IN ONE MINUTE",
    }});

    C.drawCinemaCaptions(
      ctx, t, subs,
      isRiskReveal ? "#FF5C77" : (isHuffing ? "#F59E0B" : "#38EFF0"),
      t >= tr.t_cta ? "TIME 60 STAIRS · DROP YOUR SECONDS · FOLLOW #7" : null
    );
    C.drawFooter(ctx, "Source: Peteiro et al., European Society of Cardiology (EACVI 2020) | @movingdata_k6q");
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

    data = load_stair_dataset()
    voice_stereo, bw, beat_words, subtitles, total_dur = c3d.build_voice_and_subtitles(
        NARRATION_BEATS, BEAT_GAPS, TTS_CACHE
    )
    tr = build_triggers(bw, beat_words, total_dur)
    sim = {"tr": tr, "subtitles": subtitles, "data": data}
    html = build_html(sim)

    qa_times = [
        ("qa_01_frame0_climber_sim.png", 0.25),
        ("qa_02_elite_ghost_pass.png", tr["t_elite"] + 2.2),
        ("qa_03_huffing_exhausted.png", tr["t_slow"] + 2.6),
        ("qa_04_xray_chest_heart_zoom.png", tr["t_shatter"] + 1.6),
    ]

    if args.qa:
        c3d.render_cinema3d_video(html, HTML_PATH, OUT_VIDEO, QA_DIR, qa_times, None, total_dur, qa_only=args.qa)
        return

    chime_events = [
        (tr["t_study"], 523.25, 0.72),
        (tr["t_elite"], 659.25, 0.85),
        (tr["t_pass"], 587.33, 0.78),
        (tr["t_slow"], 392.00, 0.90),
        (tr["t_cta"], 698.46, 0.85),
    ]
    # Rhythmic racing heartbeat pulses during the X-Ray chest zoom!
    pulse_events = [tr["t_zoom"] + i * 0.38 for i in range(14)]
    audio = c3d.synthesize_cinema_mix(
        voice_stereo,
        chime_events=chime_events,
        shatter_times=[tr["t_shatter"]],
        pulse_events=pulse_events,
        bpm=124.0,
    )
    c3d.render_cinema3d_video(html, HTML_PATH, OUT_VIDEO, QA_DIR, qa_times, audio, total_dur, workers=args.workers)


if __name__ == "__main__":
    main()
