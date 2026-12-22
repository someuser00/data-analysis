#!/usr/bin/env python3
"""
CINEMA3D #1 — "BODY TEST #6: Can You Climb 4 Flights in 60 Seconds?" [ep33, YouTube + FB Track]
Real Three.js WebGL2 PBR 3D World + Native 1080x1920 HUD | 4-Worker Parallel Renderer

Visual Innovation:
  - Full 4-story, 60-step glowing glass-and-steel 3D architectural skyscraper staircase
  - 3 articulated 3D glowing human climbers racing simultaneously up the 60 real steps
    (Mint Elite <45s, Cyan YOU? 60s pass line, Crimson Slow >90s)
  - Floating 3D sculpted beating holographic heart inside the atrium + 3D glass prism SHATTER
    revealing 58% abnormal stress echo scans (>90s)
  - Multi-shot sweeping 3D camera rig tracking from Step 1 up to Flight 4!

Verified Primary Data (experiments/data/stair_climb_esc_2020.csv):
  - Peteiro et al., European Society of Cardiology (EACVI 2020, n=165, 4 flights = 60 stairs, no running)
  - <40-45s = 9-10 METs (<1%/yr mortality) | <60s = 32% abnormal heart echo | >90s = <8 METs (2-4%/yr, 58% abnormal)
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
OUT_DIR = ROOT / "output"
QA_DIR = OUT_DIR / "qa_ep33_stair_climb_3d"
TTS_CACHE = OUT_DIR / "cache_ep33_stair_3d_tts"
OUT_VIDEO = OUT_DIR / "exp_stair_climb_3d_v1.mp4"

NARRATION_BEATS = [
    "Sixty stairs can test your heart in one minute.",
    "Spanish cardiologists timed patients climbing four flights without running, then scanned their hearts under stress.",
    "Finishing under forty-five seconds meant elite ten-MET fitness and under one percent yearly mortality risk.",
    "Clearing sixty seconds put patients in the pass zone, where about one in three still showed imaging flags.",
    "Taking longer than ninety seconds dropped fitness below eight METs and tripled ten-year risk.",
    "Here is the twist: fifty-eight percent over ninety seconds had abnormal heart scans.",
    "Time four flights safely and drop your seconds below. Follow for Body Test 7 tomorrow.",
]
BEAT_GAPS = [0.30, 0.32, 0.34, 0.36, 0.36, 0.32]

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
    t_shatter = c3d.word_time(b5, ("fifty-eight", "twist"), bw[5][0] + 1.0, min_t=bw[5][0] + 0.3, aliases=NUM_ALIASES)
    t_cta = bw[6][0]
    t_follow = c3d.word_time(b6, ("follow", "body"), bw[6][1] - 1.7, min_t=t_cta + 1.0)
    tr = {
        "t_study": t_study,
        "t_elite": t_elite,
        "t_pass": t_pass,
        "t_slow": t_slow,
        "t_shatter": t_shatter,
        "t_cta": t_cta,
        "t_follow": t_follow,
        "total_dur": total_dur,
    }
    print(f"[stair3d] Total duration = {total_dur:.2f}s | Final hold after t_follow = {total_dur - t_follow:.2f}s")
    for k, v in tr.items():
        print(f"  {k:12s} = {v:.2f}s")
    assert 35.0 <= total_dur <= 42.5, f"Runtime {total_dur:.2f}s outside 35-42.5s"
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
    exposure: 0.96,
    rimColor: 0xff3b5c,
    archCyan: 0x155e75,
    archWarm: 0x6b1c2c,
  }});
  const {{ ctx, glCanvas, renderer, scene, camera, dust, rimWarm, brushedMetalTex, envTex }} = studio;

  // -------------------------------------------------------------------------
  // 1. Furnished 4-Flight, 60-Step Glass & Brushed-Titanium Atrium Staircase
  // -------------------------------------------------------------------------
  const STEPS_PER_FLIGHT = 15;
  const FLIGHTS = 4;
  const TOTAL_STEPS = 60;
  const STEP_RISE = 0.24;
  const STEP_RUN = 0.42;
  const FLIGHT_LEN = STEPS_PER_FLIGHT * STEP_RUN; // 6.3
  const STAIR_W = 4.2;

  const stairGroup = new THREE.Group();
  scene.add(stairGroup);

  const titaniumMat = new THREE.MeshStandardMaterial({{
    color: 0x1b263b, metalness: 0.86, roughness: 0.26,
    roughnessMap: brushedMetalTex, envMap: envTex, envMapIntensity: 1.35,
  }});
  const chromeMat = new THREE.MeshStandardMaterial({{
    color: 0xe2e8f0, metalness: 0.96, roughness: 0.14, envMap: envTex, envMapIntensity: 1.75,
  }});
  const glassRailMat = new THREE.MeshPhongMaterial({{
    color: 0x7dd3fc, emissive: 0x0c4a6e, emissiveIntensity: 0.22,
    specular: 0xe0f2fe, shininess: 95, transparent: true, opacity: 0.20,
    side: THREE.DoubleSide,
  }});

  // Structural cylindrical brushed-titanium atrium columns + beveled footings + floor glow pools!
  const colCoords = [
    [-FLIGHT_LEN*0.5 - 1.4, -3.1], [FLIGHT_LEN*0.5 + 1.4, -3.1],
    [-FLIGHT_LEN*0.5 - 1.4,  3.1], [FLIGHT_LEN*0.5 + 1.4,  3.1],
  ];
  for (const [cx, cz] of colCoords) {{
    const col = new THREE.Mesh(new THREE.CylinderGeometry(0.18, 0.20, 17.2, 20), titaniumMat);
    col.position.set(cx, 8.6, cz);
    stairGroup.add(col);
    const foot = new THREE.Mesh(new THREE.CylinderGeometry(0.36, 0.44, 0.22, 20), chromeMat);
    foot.position.set(cx, 0.11, cz);
    stairGroup.add(foot);
    C.addContactShadow(scene, cx, cz, 1.35, 0.78);
  }}
  C.addFloorGlowPool(scene, 0, 0, 5.2, [56, 239, 240], 0.34);
  C.addFloorGlowPool(scene, 0, 0, 3.0, [255, 59, 92], 0.24);

  function stairPoint(stepF, laneOff = 0) {{
    const s = C.clamp(stepF, 0, TOTAL_STEPS);
    const fIdx = Math.min(FLIGHTS - 1, Math.floor(s / STEPS_PER_FLIGHT));
    const localS = s - fIdx * STEPS_PER_FLIGHT;
    const u = localS / STEPS_PER_FLIGHT;
    const goingRight = (fIdx % 2 === 0);
    const x = goingRight
      ? C.lerp(-FLIGHT_LEN * 0.5, FLIGHT_LEN * 0.5, u)
      : C.lerp( FLIGHT_LEN * 0.5, -FLIGHT_LEN * 0.5, u);
    const y = s * STEP_RISE + 0.16;
    const zBase = goingRight ? 1.55 : -1.55;
    const z = zBase + laneOff * (goingRight ? 1 : -1);
    const yaw = goingRight ? Math.PI * 0.5 : -Math.PI * 0.5;
    return {{ x, y, z, yaw, flight: fIdx }};
  }}

  const stepMeshes = [];
  const stepGeo = new THREE.BoxGeometry(STEP_RUN * 0.94, 0.13, STAIR_W);
  const edgeGeo = new THREE.BoxGeometry(0.055, 0.042, STAIR_W + 0.04);

  for (let i = 0; i < TOTAL_STEPS; i++) {{
    const pt = stairPoint(i + 0.5, 0);
    const stepMat = new THREE.MeshStandardMaterial({{
      color: 0x132038,
      metalness: 0.78,
      roughness: 0.24,
      roughnessMap: brushedMetalTex,
      emissive: 0x081326,
      emissiveIntensity: 0.35,
      envMapIntensity: 1.45,
    }});
    const mesh = new THREE.Mesh(stepGeo, stepMat);
    mesh.position.set(pt.x, pt.y - 0.065, pt.z);
    stairGroup.add(mesh);

    const edgeMat = new THREE.MeshStandardMaterial({{
      color: 0x38eff0,
      emissive: 0x38eff0,
      emissiveIntensity: 0.40,
      metalness: 0.5,
      roughness: 0.18,
    }});
    const edge = new THREE.Mesh(edgeGeo, edgeMat);
    edge.position.set(pt.x, pt.y + 0.008, pt.z);
    stairGroup.add(edge);
    stepMeshes.push({{ mesh, edge, stepMat, edgeMat, idx: i }});
  }}

  // Structural Stringers + Frosted-Glass Balustrades + Stainless Tubular Handrails on EVERY Flight!
  const flightRise = STEPS_PER_FLIGHT * STEP_RISE;
  const diagLen = Math.hypot(FLIGHT_LEN, flightRise);
  const slopeAng = Math.atan2(flightRise, FLIGHT_LEN);
  for (let f = 0; f < FLIGHTS; f++) {{
    const goingRight = (f % 2 === 0);
    const zBase = goingRight ? 1.55 : -1.55;
    const yMid = (f + 0.5) * flightRise + 0.16;
    const tilt = goingRight ? slopeAng : -slopeAng;

    for (const side of [-1, 1]) {{
      const rz = zBase + side * (STAIR_W * 0.5 + 0.05);
      const stringer = new THREE.Mesh(new THREE.BoxGeometry(diagLen + 0.2, 0.24, 0.11), titaniumMat);
      stringer.position.set(0, yMid - 0.14, rz);
      stringer.rotation.z = tilt;
      stairGroup.add(stringer);

      const glassPane = new THREE.Mesh(new THREE.BoxGeometry(diagLen, 0.92, 0.035), glassRailMat);
      glassPane.position.set(0, yMid + 0.50, rz);
      glassPane.rotation.z = tilt;
      stairGroup.add(glassPane);

      const rail = new THREE.Mesh(new THREE.CylinderGeometry(0.056, 0.056, diagLen + 0.24, 12), chromeMat);
      rail.position.set(0, yMid + 0.98, rz);
      rail.rotation.z = Math.PI * 0.5 + tilt;
      stairGroup.add(rail);
    }}
  }}

  // Build 4 furnished beveled glass & titanium floor landings
  const landMat = new THREE.MeshStandardMaterial({{
    color: 0x111d34, metalness: 0.82, roughness: 0.20,
    roughnessMap: brushedMetalTex, emissive: 0x0b1c36, emissiveIntensity: 0.28, envMapIntensity: 1.5,
  }});
  for (let f = 1; f <= FLIGHTS; f++) {{
    const yL = f * STEPS_PER_FLIGHT * STEP_RISE + 0.08;
    const isRightEnd = (f % 2 === 1);
    const lx = isRightEnd ? (FLIGHT_LEN * 0.5 + 1.05) : (-FLIGHT_LEN * 0.5 - 1.05);
    const lw = f === FLIGHTS ? 2.45 : 2.15;
    const ld = 6.45;
    const land = new THREE.Mesh(new THREE.BoxGeometry(lw, 0.20, ld), landMat);
    land.position.set(lx, yL, 0);
    stairGroup.add(land);

    const rim = new THREE.Mesh(
      new THREE.BoxGeometry(lw + 0.06, 0.055, ld + 0.06),
      new THREE.MeshBasicMaterial({{ color: f === 4 ? 0x22c55e : (f === 3 ? 0x38eff0 : 0x3b82f6) }})
    );
    rim.position.set(lx, yL + 0.09, 0);
    stairGroup.add(rim);

    const outerX = isRightEnd ? (lx + lw * 0.5 - 0.04) : (lx - lw * 0.5 + 0.04);
    const lGlass = new THREE.Mesh(new THREE.BoxGeometry(0.04, 0.96, ld), glassRailMat);
    lGlass.position.set(outerX, yL + 0.58, 0);
    stairGroup.add(lGlass);
    const lRail = new THREE.Mesh(new THREE.CylinderGeometry(0.056, 0.056, ld, 12), chromeMat);
    lRail.rotation.x = Math.PI * 0.5;
    lRail.position.set(outerX, yL + 1.08, 0);
    stairGroup.add(lRail);
  }}

  // Glowing Architectural 60-Second PASS Portal Archway at top of Flight 4
  const archGroup = new THREE.Group();
  const archX = -FLIGHT_LEN * 0.5 - 0.1;
  const archY = TOTAL_STEPS * STEP_RISE + 0.15;
  const archMat = new THREE.MeshStandardMaterial({{
    color: 0x38eff0, emissive: 0x38eff0, emissiveIntensity: 1.5, metalness: 0.6, roughness: 0.15,
  }});
  const archL = new THREE.Mesh(new THREE.CylinderGeometry(0.09, 0.11, 2.7, 16), archMat);
  archL.position.set(archX, archY + 1.35, -3.5);
  const archR = new THREE.Mesh(new THREE.CylinderGeometry(0.09, 0.11, 2.7, 16), archMat);
  archR.position.set(archX, archY + 1.35, 0.4);
  const archTop = new THREE.Mesh(new THREE.BoxGeometry(0.20, 0.18, 4.1), archMat);
  archTop.position.set(archX, archY + 2.7, -1.55);
  const archVeil = new THREE.Mesh(
    new THREE.PlaneGeometry(3.8, 2.6),
    new THREE.MeshBasicMaterial({{ color: 0x38eff0, transparent: true, opacity: 0.12, side: THREE.DoubleSide, blending: THREE.AdditiveBlending, depthWrite: false }})
  );
  archVeil.rotation.y = Math.PI * 0.5;
  archVeil.position.set(archX, archY + 1.35, -1.55);
  archGroup.add(archL, archR, archTop, archVeil);
  stairGroup.add(archGroup);

  // -------------------------------------------------------------------------
  // 2. Sculpted Athletic Chrome/Ceramic 3D Runners (Smooth Lathe + Capsule IK!)
  // -------------------------------------------------------------------------
  const torsoPts = [
    new THREE.Vector2(0.00, 0.00),
    new THREE.Vector2(0.15, 0.04),
    new THREE.Vector2(0.14, 0.24),
    new THREE.Vector2(0.22, 0.58),
    new THREE.Vector2(0.18, 0.72),
    new THREE.Vector2(0.08, 0.76),
    new THREE.Vector2(0.00, 0.76),
  ];
  const torsoGeo = new THREE.LatheGeometry(torsoPts, 20);
  const jointGeo = new THREE.SphereGeometry(0.092, 14, 12);
  const headGeo  = new THREE.SphereGeometry(0.175, 20, 16);
  const visorGeo = new THREE.TorusGeometry(0.155, 0.032, 8, 22, Math.PI * 0.75);

  function createClimber(hexCol, laneOff, hasYouRing = false) {{
    const root = new THREE.Group();
    const mat = new THREE.MeshStandardMaterial({{
      color: hexCol,
      emissive: hexCol,
      emissiveIntensity: 0.34,
      metalness: 0.62,
      roughness: 0.18,
      envMapIntensity: 1.65,
    }});
    const ceramicMat = new THREE.MeshStandardMaterial({{
      color: 0xf1f5f9, metalness: 0.35, roughness: 0.14, envMapIntensity: 1.5,
    }});
    const visorMat = new THREE.MeshBasicMaterial({{ color: hexCol }});

    const body = new THREE.Group();
    root.add(body);

    const torso = new THREE.Mesh(torsoGeo, mat);
    torso.position.y = 0.74;
    torso.scale.set(0.90, 1.0, 1.18);
    body.add(torso);

    const core = new THREE.Mesh(new THREE.SphereGeometry(0.07, 12, 10), visorMat);
    core.position.set(0, 1.24, 0.18);
    core.scale.set(1.2, 0.8, 0.5);
    body.add(core);

    const head = new THREE.Mesh(headGeo, ceramicMat);
    head.position.y = 1.68;
    head.scale.set(0.95, 1.08, 1.02);
    body.add(head);
    const visor = new THREE.Mesh(visorGeo, visorMat);
    visor.position.set(0, 1.70, 0.04);
    visor.rotation.x = Math.PI * 0.5;
    visor.rotation.z = -Math.PI * 0.88;
    body.add(visor);

    function makeCapsuleLimb(len, rTop, rBot) {{
      const pivot = new THREE.Group();
      const capTop = new THREE.Mesh(jointGeo, ceramicMat);
      capTop.scale.setScalar(rTop / 0.092);
      pivot.add(capTop);
      const seg = new THREE.Mesh(new THREE.CylinderGeometry(rTop, rBot, len, 14), mat);
      seg.position.y = -len * 0.5;
      pivot.add(seg);
      const capBot = new THREE.Mesh(jointGeo, ceramicMat);
      capBot.scale.setScalar(rBot / 0.092);
      capBot.position.y = -len;
      pivot.add(capBot);
      return pivot;
    }}

    const legL = makeCapsuleLimb(0.72, 0.088, 0.058); legL.position.set(0, 0.76, -0.12);
    const legR = makeCapsuleLimb(0.72, 0.088, 0.058); legR.position.set(0, 0.76,  0.12);
    const armL = makeCapsuleLimb(0.58, 0.068, 0.046); armL.position.set(0, 1.40, -0.27);
    const armR = makeCapsuleLimb(0.58, 0.068, 0.046); armR.position.set(0, 1.40,  0.27);
    body.add(legL, legR, armL, armR);

    let youRing = null;
    if (hasYouRing) {{
      youRing = new THREE.Mesh(
        new THREE.TorusGeometry(0.42, 0.038, 12, 36),
        new THREE.MeshBasicMaterial({{ color: 0x38eff0 }})
      );
      youRing.rotation.x = Math.PI * 0.5;
      youRing.position.y = 2.25;
      root.add(youRing);
    }}

    scene.add(root);
    return {{
      root, body, legL, legR, armL, armR, youRing, laneOff,
      setStep(stepF, t, finished = false) {{
        const pt = stairPoint(stepF, laneOff);
        root.position.set(pt.x, pt.y, pt.z);
        root.rotation.y = pt.yaw;
        const phase = finished ? 0 : stepF * Math.PI * 1.15;
        const swing = finished ? 0 : 0.72;
        legL.rotation.x = Math.sin(phase) * swing;
        legR.rotation.x = -Math.sin(phase) * swing;
        armL.rotation.x = -Math.sin(phase) * swing * 0.85;
        armR.rotation.x = Math.sin(phase) * swing * 0.85;
        body.position.y = finished ? Math.sin(t * 4) * 0.04 : Math.abs(Math.sin(phase)) * 0.14;
        body.rotation.x = finished ? 0 : 0.16;
        if (youRing) {{
          const sc = 1 + 0.11 * Math.sin(t * 7);
          youRing.scale.set(sc, sc, sc);
          youRing.position.y = 2.25 + 0.08 * Math.sin(t * 5);
        }}
      }},
    }};
  }}

  const climberElite = createClimber(0x22c55e, -1.20, false); // Mint <45s
  const climberYou   = createClimber(0x38eff0,  0.00, true);  // Cyan 60s YOU?
  const climberSlow  = createClimber(0xff3b5c,  1.20, false); // Crimson >90s

  // -------------------------------------------------------------------------
  // 3. Glossy Cut-Crystal 3D Beating Heart + Dual Chrome ECG Gyro Rings
  // -------------------------------------------------------------------------
  const heartGroup = new THREE.Group();
  const hShape = new THREE.Shape();
  hShape.moveTo(0, 0.4);
  hShape.bezierCurveTo(0, 0.9, -0.85, 0.9, -0.85, 0.25);
  hShape.bezierCurveTo(-0.85, -0.35, -0.25, -0.75, 0, -1.1);
  hShape.bezierCurveTo(0.25, -0.75, 0.85, -0.35, 0.85, 0.25);
  hShape.bezierCurveTo(0.85, 0.9, 0, 0.9, 0, 0.4);
  const heartGeo = new THREE.ExtrudeGeometry(hShape, {{
    depth: 0.48, bevelEnabled: true, bevelSegments: 8, steps: 2, bevelSize: 0.20, bevelThickness: 0.20,
  }});
  heartGeo.center();
  const heartMat = new THREE.MeshStandardMaterial({{
    color: 0x0ea5e9, emissive: 0x064e7a, emissiveIntensity: 0.35,
    metalness: 0.55, roughness: 0.10, envMap: envTex, envMapIntensity: 2.0,
  }});
  const heartMesh = new THREE.Mesh(heartGeo, heartMat);
  heartMesh.scale.set(1.28, 1.28, 1.28);
  heartGroup.add(heartMesh);

  const haloRing = new THREE.Mesh(
    new THREE.TorusGeometry(2.18, 0.045, 16, 64),
    new THREE.MeshBasicMaterial({{ color: 0x38eff0, transparent: true, opacity: 0.82 }})
  );
  const gyroRing2 = new THREE.Mesh(
    new THREE.TorusGeometry(2.42, 0.032, 12, 64),
    chromeMat
  );
  gyroRing2.rotation.y = Math.PI * 0.4;
  heartGroup.add(haloRing, gyroRing2);

  const prismMat = new THREE.MeshStandardMaterial({{
    color: 0xff5c77, emissive: 0xff2244, emissiveIntensity: 0.28,
    transparent: true, opacity: 0.18, metalness: 0.45, roughness: 0.06, envMapIntensity: 2.0,
  }});
  const prismMesh = new THREE.Mesh(new THREE.OctahedronGeometry(2.70, 0), prismMat);
  const prismWire = new THREE.LineSegments(
    new THREE.EdgesGeometry(new THREE.OctahedronGeometry(2.72, 0)),
    new THREE.LineBasicMaterial({{ color: 0xff6b81, transparent: true, opacity: 0.90 }})
  );
  heartGroup.add(prismMesh, prismWire);
  heartGroup.position.set(0, 8.2, 0);
  scene.add(heartGroup);

  const shardBurst = C.createShardBurst(scene, new THREE.Vector3(0, 8.2, 0), 56, [0xff3b5c, 0xff8fa3, 0x38eff0, 0xfde047]);

  // -------------------------------------------------------------------------
  // 4. Multi-Shot Cinematic 3D Camera Choreography (Blender Crane + Orbit!)
  // -------------------------------------------------------------------------
  const SHOTS = [
    {{ t: 0.0,               pos: [ 6.8,  3.2,  11.0], target: [-0.8,  2.2,  1.2], fov: 42 }},
    {{ t: tr.t_study,        pos: [ 8.8,  5.8,  12.2], target: [ 0.4,  4.4,  0.4], fov: 41 }},
    {{ t: tr.t_elite,        pos: [10.0, 10.6,  14.2], target: [-0.4,  8.5, -0.4], fov: 41 }},
    {{ t: tr.t_pass,         pos: [-11.5, 16.4,  20.6], target: [-1.4, 11.8, -0.4], fov: 42 }},
    {{ t: tr.t_slow,         pos: [10.2,  9.8,  12.6], target: [ 0.4,  7.4,  0.2], fov: 41 }},
    {{ t: tr.t_shatter - 0.4,pos: [ 6.2,  9.4,   9.8], target: [ 0.0,  8.2,  0.0], fov: 38 }},
    {{ t: tr.t_shatter + 1.2,pos: [ 9.4, 10.4,  15.2], target: [ 0.0,  8.2,  0.0], fov: 42 }},
    {{ t: tr.t_cta,          pos: [15.5, 13.2,  28.8], target: [ 0.0,  9.8,  0.0], fov: 44 }},
    {{ t: tr.total_dur,      pos: [13.2, 13.8,  29.5], target: [ 0.0,  9.8,  0.0], fov: 44 }},
  ];

  // -------------------------------------------------------------------------
  // 5. Broadcast Glassmorphic Scorecard + Main Frame Loop
  // -------------------------------------------------------------------------
  function drawScorecard(ctx, t, simSec) {{
    const py = 1316;
    C.drawGlassPanel(ctx, 56, py, 848, 166, 18, t >= tr.t_cta ? "#38EFF0" : "rgba(148, 163, 184, 0.32)");

    const cards = [
      {{ lbl: "ELITE <45s", val: "10 METs", sub: "<1%/YR RISK", col: "#22C55E", on: true }},
      {{ lbl: "PASS <60s",  val: "32%",     sub: "ABNORMAL ECHO", col: "#38EFF0", on: t >= tr.t_pass - 0.5 }},
      {{ lbl: "SLOW >90s",  val: t >= tr.t_shatter ? "58%" : "???", sub: "ABNORMAL ECHO", col: "#FF3B5C", on: true }},
      {{ lbl: "RACE CLOCK", val: `${{Math.round(simSec)}}s`, sub: "4 FLIGHTS = 60", col: "#F5B82E", on: true }},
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
    ctx.fillStyle = t >= tr.t_cta ? `rgba(56, 239, 240, ${{0.24 * pulse}})` : "rgba(30, 41, 59, 0.72)";
    ctx.fill();
    ctx.font = "900 23px 'Liberation Sans', sans-serif";
    ctx.fillStyle = t >= tr.t_cta ? "#38EFF0" : "#E2E8F0";
    ctx.textAlign = "center";
    ctx.fillText(
      t >= tr.t_cta
        ? "TIME 60 STAIRS — DROP YOUR SECONDS · FOLLOW FOR #7"
        : "CAN YOU BEAT THE 60-SECOND CYAN ARCH WITHOUT RUNNING?",
      480, py + 135
    );
  }}

  window.renderFrame = function(t) {{
    // Simulated race clock runs smoothly from 6s (already in motion at Frame 0!) -> 95s by t_slow+3s
    const simSec = C.clamp(6 + (t / Math.max(1, tr.t_shatter - 0.5)) * 90, 6, 98);

    // Step positions for each climber based on real ESC pace (60 steps / target_time)
    const sElite = C.clamp((simSec / 44.0) * TOTAL_STEPS, 0, TOTAL_STEPS);
    const sYou   = C.clamp((simSec / 60.0) * TOTAL_STEPS, 0, TOTAL_STEPS);
    const sSlow  = C.clamp((simSec / 96.0) * TOTAL_STEPS, 0, TOTAL_STEPS);

    climberElite.setStep(sElite, t, sElite >= TOTAL_STEPS - 0.05);
    climberYou.setStep(sYou, t, sYou >= TOTAL_STEPS - 0.05);
    climberSlow.setStep(sSlow, t, false);

    // Illuminate steps dynamically as climbers pass over them!
    const leadStep = Math.floor(sElite);
    const youStep  = Math.floor(sYou);
    const slowStep = Math.floor(sSlow);
    for (const st of stepMeshes) {{
      if (st.idx <= slowStep) {{
        st.edgeMat.color.setHex(0xff3b5c); st.edgeMat.emissive.setHex(0xff3b5c); st.edgeMat.emissiveIntensity = 0.85;
      }} else if (st.idx <= youStep) {{
        st.edgeMat.color.setHex(0x38eff0); st.edgeMat.emissive.setHex(0x38eff0); st.edgeMat.emissiveIntensity = 1.05;
      }} else if (st.idx <= leadStep) {{
        st.edgeMat.color.setHex(0x22c55e); st.edgeMat.emissive.setHex(0x22c55e); st.edgeMat.emissiveIntensity = 0.95;
      }} else {{
        st.edgeMat.color.setHex(0x334155); st.edgeMat.emissive.setHex(0x1e293b); st.edgeMat.emissiveIntensity = 0.30;
      }}
    }}

    // Animate beating 3D Heart + Shattering Containment Prism (rich glossy ruby/cyan PBR!)
    const shattered = t >= tr.t_shatter;
    const bpmFreq = shattered ? 2.35 : 1.35;
    const beatPulse = 1 + 0.16 * Math.pow(Math.max(0, Math.sin(t * Math.PI * 2 * bpmFreq)), 4);
    heartMesh.scale.set(1.25 * beatPulse, 1.25 * beatPulse, 1.25 * beatPulse);
    heartGroup.rotation.y = t * 0.75;
    haloRing.rotation.x = Math.PI * 0.35 + Math.sin(t * 1.4) * 0.2;
    haloRing.rotation.z = t * 0.9;
    gyroRing2.rotation.x = -t * 0.65;
    gyroRing2.rotation.y = t * 0.52;

    const hCol = shattered ? 0xdc143c : (t >= tr.t_slow ? 0xd97706 : 0x0ea5e9);
    const hEm  = shattered ? 0x88081e : (t >= tr.t_slow ? 0x78350f : 0x064e7a);
    heartMat.color.setHex(hCol);
    heartMat.emissive.setHex(hEm);
    heartMat.emissiveIntensity = shattered ? 0.55 : 0.35;
    haloRing.material.color.setHex(shattered ? 0xff3b5c : 0x38eff0);
    rimWarm.intensity = shattered ? 5.8 : 3.4;

    prismMesh.visible = !shattered;
    prismWire.visible = !shattered;
    prismMesh.rotation.y = -t * 0.6;
    prismWire.rotation.y = -t * 0.6;
    shardBurst.update(t, tr.t_shatter);

    dust.rotation.y = t * 0.036;

    // Evaluate cinematic 3D camera rig + impact shake on shatter
    C.evalCameraRig(camera, SHOTS, t, [[tr.t_shatter, 0.34, 0.45]]);

    // 1. Render 3D PBR WebGL2 Scene -> composite with optical bloom onto native 1080x1920 HUD canvas
    renderer.render(scene, camera);
    C.compositeWithBloom(studio, 0.22, 8);
    C.drawVignette(ctx);

    // 2. Project crisp collision-free 3D-tracked callout tags directly onto climbers & beating heart!
    const pElite = C.project3D(climberElite.root.position.clone().add(new THREE.Vector3(0, 2.2, 0)), camera);
    const pYou   = C.project3D(climberYou.root.position.clone().add(new THREE.Vector3(0, 2.7, 0)), camera);
    const pSlow  = C.project3D(climberSlow.root.position.clone().add(new THREE.Vector3(0, 2.2, 0)), camera);
    const pHeart = C.project3D(new THREE.Vector3(0, 10.6, 0), camera);

    const tags = [];
    if (t < tr.t_shatter) {{
      tags.push({{ pt: pElite, title: "ELITE <45s", sub: "10 METs (<1%/yr)", borderCol: "#22C55E" }});
      tags.push({{ pt: pYou,   title: "YOU? 60s PASS", sub: `${{Math.round(sYou)}}/60 STEPS`, borderCol: "#38EFF0" }});
      if (t >= tr.t_slow - 1.2) {{
        tags.push({{ pt: pSlow, title: "SLOW >90s", sub: "UNDER 8 METs", borderCol: "#FF3B5C" }});
      }}
      if (t >= tr.t_slow + 0.5) {{
        tags.push({{ pt: pHeart, title: "TIRED LEGS?", sub: "EXP: NORMAL?", borderCol: "#FF5C77", fillCol: "rgba(42, 10, 20, 0.94)" }});
      }}
    }} else {{
      tags.push({{ pt: pHeart, title: "58% ABNORMAL ECHO", sub: ">90 SEC = 2-4%/YR RISK", borderCol: "#FF3B5C", fillCol: "rgba(76, 8, 22, 0.96)" }});
      if (t >= tr.t_cta - 0.5) {{
        tags.push({{ pt: pElite, title: "TOP: <45s", sub: "10 METs", borderCol: "#22C55E" }});
        tags.push({{ pt: pYou,   title: "PASS: <60s", sub: "32% FLAGS", borderCol: "#38EFF0" }});
      }}
    }}
    C.drawProjectedTags(ctx, tags);

    // 3. Crisp 1080x1920 Top HUD + Scorecard + WordBoundary Subtitles
    C.drawTopHUD(ctx, {{
      seriesBadge: "BODY TEST #6",
      badgeColor: "#22C55E",
      badgeW: 256,
      tagRight: "ESC CARDIOLOGY (n=165)",
      tagRightW: 294,
      leftStat: "<60 SEC",
      leftColor: "#38EFF0",
      rightStat: shattered ? "58% ECHO" : ">90 SEC",
      rightColor: "#FF3B5C",
      subhead: shattered ? "OVER 90 SEC FLAGGED 58% ABNORMAL HEART SCANS" : "CAN YOU CLIMB 4 FLIGHTS (60 STAIRS) IN 60 SEC?",
      telemetryLeft: `LIVE 4-FLIGHT CLIMB  |  STEP ${{Math.min(60, Math.round(sYou))}} OF 60`,
      telemetryRight: `${{Math.round(simSec)}} SEC`,
      telemetryRightColor: shattered ? "#FF5C77" : "#38EFF0",
      telemetryBorder: shattered ? "#FF3B5C" : "rgba(56, 239, 240, 0.42)",
    }});

    drawScorecard(ctx, t, simSec);
    C.drawSubtitlePill(ctx, t, subs, "#38EFF0", "rgba(56, 239, 240, 0.22)");
    C.drawFooter(ctx, "Source: Peteiro et al., European Society of Cardiology (EACVI 2020) | @movingdata_k6q");
  }};
  window.renderFrame(0.0);
}})();
</script>
</body>
</html>"""
    return tmpl.replace("__SIM_JSON__", sim_json)


def main():
    parser = argparse.ArgumentParser(description="Render ep33 Cinema3D — 4-Flight 60-Second Stair Heart Test")
    parser.add_argument("--qa", default=None, help="'auto' for 4 keyframes or comma-separated seconds")
    args = parser.parse_args()

    load_stair_dataset()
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
        ("qa_01_frame0_climb.png", 0.12),
        ("qa_02_elite_flight3.png", round(tr["t_elite"] + 1.4, 2)),
        ("qa_03_pass_arch_60s.png", round(tr["t_pass"] + 1.5, 2)),
        ("qa_04_heart_shatter_finale.png", round(tr["t_cta"] + 0.8, 2)),
    ]

    audio = None
    if not args.qa:
        chimes = [
            (0.06, 523.25, 0.85),
            (tr["t_elite"], 659.25, 0.85),
            (tr["t_pass"], 587.33, 0.90),
            (tr["t_slow"], 392.00, 0.85),
            (tr["t_cta"], 783.99, 0.80),
        ]
        audio = c3d.synthesize_cinema_mix(voice, chimes, shatter_times=[tr["t_shatter"]], bpm=120.0)

    c3d.render_cinema3d_video(
        html_content=html,
        html_path=OUT_DIR / "exp_stair_climb_3d_canvas.html",
        out_video=OUT_VIDEO,
        qa_dir=QA_DIR,
        qa_times=qa_times,
        audio=audio,
        total_dur=total_dur,
        qa_only=args.qa,
    )


if __name__ == "__main__":
    main()
