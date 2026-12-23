#!/usr/bin/env python3
"""
MovingData Cinema3D Studio v3 — BODY TEST #6: The X-Ray Cardiac Dive (ep33).
Topic: 60-Second 4-Flight (60-Step) Stair Climb Heart Test (ESC EACVI 2020).

Innovative 3D Medical Cinema (Zack D. Films x Apple Health x Vox):
  - Blender-sculpted real anatomical 3D heart (ventricles, atria, aortic arch +
    3 branches, pulmonary bifurcation, vena cava, surface coronary artery tree)
  - Blender-sculpted translucent X-Ray anatomical ribcage + thoracic spine + sternum
  - Custom GLSL living myocardial contraction wave + subsurface ruby scatter +
    sweeping CT-Scan laser slice plane + Stress-Echo ultrasound thermal heatmap
  - 180 glowing 3D blood/oxygen particles streaming through the aortic arch & coronaries
  - Live scrolling 3D volumetric ECG waveform ribbon wrapping the heart
  - Guggenheim-style 60-step spiral glass stairwell surrounding the X-Ray chest
  - Camera physically dives BETWEEN the translucent X-Ray ribs into the beating heart!
  - Full-bleed minimal cinema typography (zero bulky dashboard overlays)
  - 720x1280 4x-MSAA Custom GLSL -> ~200-300ms/frame on CPU runners!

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
    print(f"[stair3d-v3] Total duration = {total_dur:.2f}s | Final hold after t_follow = {total_dur - t_follow:.2f}s")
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
  html, body {{ margin: 0; padding: 0; width: 1080px; height: 1920px; overflow: hidden; background: #02050d; }}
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
    bgHex: 0x020611,
    fogDensity: 0.016,
    fov: 42,
    coneLeft: 0x22d3ee,
    coneRight: 0xff3b5c,
  }});
  const {{ ctx, renderer, scene, camera }} = studio;

  // -------------------------------------------------------------------------
  // 1. Central Living Anatomical Atrium (Blender-Sculpted Heart + X-Ray Ribcage!)
  //    Centered at (0, 6.2, 0) surrounded by a rising 60-step Guggenheim glass helix
  // -------------------------------------------------------------------------
  const CENTER_Y = 6.2;
  const anatomyGroup = new THREE.Group();
  anatomyGroup.position.set(0, CENTER_Y, 0);
  scene.add(anatomyGroup);

  // Real Blender-sculpted anatomical human heart (ventricles + atria + apex!)
  const heartGeo = C.unpackBlenderMesh(ASSETS.heart);
  const heartMat = C.makeCardiacOrganShader({{
    baseColor: 0x7a0f24,
    stressColor: 0xe61c38,
    rimColor: 0x22d3ee,
    beatAmp: 0.062,
  }});
  const heartMesh = new THREE.Mesh(heartGeo, heartMat);
  heartMesh.scale.setScalar(1.38);
  heartMesh.position.set(0.18, -0.05, 0.08);
  anatomyGroup.add(heartMesh);

  // Great Vessels (Ascending Aortic Arch + 3 Superior Branches + Pulmonary Bifurcation + Vena Cava!)
  const vesselGeo = C.unpackBlenderMesh(ASSETS.vessels);
  const vesselMat = C.makeCardiacOrganShader({{
    baseColor: 0x52122a,
    stressColor: 0xc21e3e,
    rimColor: 0x22d3ee,
    beatAmp: 0.022,
  }});
  const vesselMesh = new THREE.Mesh(vesselGeo, vesselMat);
  vesselMesh.scale.setScalar(1.38);
  vesselMesh.position.copy(heartMesh.position);
  anatomyGroup.add(vesselMesh);

  // Branching Surface Coronary Artery Tree (LAD, Diagonal, LCx, RCA) — tightly snapped epicardial vessels!
  const coroGeo = C.unpackBlenderMesh(ASSETS.coronaries);
  const coroMat = C.makeEnergyRibbonShader({{
    color: 0x0ea5e9,
    hotColor: 0x7dd3fc,
    speed: 2.8,
    opacity: 0.62,
  }});
  const coroMesh = new THREE.Mesh(coroGeo, coroMat);
  coroMesh.scale.setScalar(1.38);
  coroMesh.position.copy(heartMesh.position);
  anatomyGroup.add(coroMesh);

  // Coronary Stenosis Constriction Ring on LAD (appears during >90s stress test!)
  const stenosisRing = new THREE.Mesh(
    new THREE.TorusGeometry(0.22, 0.036, 12, 32),
    new THREE.MeshBasicMaterial({{ color: 0xff2a4d, transparent: true, opacity: 0.0, blending: THREE.AdditiveBlending }})
  );
  stenosisRing.position.set(0.42, 0.05, 0.78);
  stenosisRing.rotation.set(0.4, 0.3, 0.2);
  anatomyGroup.add(stenosisRing);

  // Translucent Medical X-Ray Ribcage + Thoracic Spine + Sternum + Clavicles!
  const ribGeo = C.unpackBlenderMesh(ASSETS.ribcage);
  const ribMat = C.makeXRayShader({{
    color: 0x22d3ee,
    core: 0x05162c,
    opacity: 0.62,
    power: 2.1,
  }});
  const ribMesh = new THREE.Mesh(ribGeo, ribMat);
  ribMesh.scale.setScalar(1.44);
  anatomyGroup.add(ribMesh);

  // Subtle X-Ray diagnostic orbital calibration rings framing the chest cavity
  const diagRingMat = C.makeEnergyRibbonShader({{ color: 0x22d3ee, hotColor: 0x7dd3fc, speed: 1.4, opacity: 0.38 }});
  const diagRing1 = new THREE.Mesh(new THREE.TorusGeometry(3.85, 0.020, 8, 72), diagRingMat);
  diagRing1.rotation.x = Math.PI * 0.5;
  diagRing1.position.y = -0.4;
  const diagRing2 = new THREE.Mesh(new THREE.TorusGeometry(4.15, 0.016, 8, 72), diagRingMat);
  diagRing2.rotation.x = Math.PI * 0.42;
  diagRing2.rotation.y = 0.35;
  anatomyGroup.add(diagRing1, diagRing2);

  // -------------------------------------------------------------------------
  // 2. 180 Real 3D Luminous Blood / Oxygen Particles Streaming Through Vessels!
  // -------------------------------------------------------------------------
  const flowPaths = [
    new THREE.CatmullRomCurve3([
      new THREE.Vector3(0.22,  0.35, 0.14),
      new THREE.Vector3(0.20,  1.15, 0.18),
      new THREE.Vector3(0.32,  1.80, 0.02),
      new THREE.Vector3(0.62,  1.94, -0.26),
      new THREE.Vector3(0.80,  1.52, -0.52),
      new THREE.Vector3(0.68,  0.52, -0.60),
      new THREE.Vector3(0.60, -0.92, -0.62),
    ]),
    new THREE.CatmullRomCurve3([
      new THREE.Vector3(0.42,  0.56, 0.54),
      new THREE.Vector3(0.38,  0.12, 0.76),
      new THREE.Vector3(0.42, -0.35, 0.86),
      new THREE.Vector3(0.62, -0.84, 0.78),
      new THREE.Vector3(0.88, -1.26, 0.58),
    ]),
    new THREE.CatmullRomCurve3([
      new THREE.Vector3(-0.04,  0.48, 0.62),
      new THREE.Vector3(-0.48,  0.14, 0.65),
      new THREE.Vector3(-0.75, -0.26, 0.42),
      new THREE.Vector3(-0.58, -0.70, 0.50),
      new THREE.Vector3(-0.14, -1.00, 0.68),
    ]),
    new THREE.CatmullRomCurve3([
      new THREE.Vector3(-0.02,  0.34, 0.48),
      new THREE.Vector3( 0.20,  1.02, 0.42),
      new THREE.Vector3( 0.48,  1.28, 0.14),
      new THREE.Vector3( 1.02,  1.24, -0.05),
      new THREE.Vector3( 1.50,  1.16, -0.14),
    ]),
  ];

  const P_COUNT = 180;
  const pPos = new Float32Array(P_COUNT * 3);
  const pMeta = [];
  for (let i = 0; i < P_COUNT; i++) {{
    pMeta.push({{
      pathIdx: i % flowPaths.length,
      offset: (i / P_COUNT) + ((i * 37) % 19) * 0.013,
      jitter: [((i * 13 % 11) - 5) * 0.015, ((i * 29 % 11) - 5) * 0.015, ((i * 17 % 11) - 5) * 0.015],
    }});
  }}
  const bloodGeo = new THREE.BufferGeometry();
  bloodGeo.setAttribute("position", new THREE.BufferAttribute(pPos, 3));
  const bloodMat = new THREE.PointsMaterial({{
    map: C.makeRadialGlowTexture(110, 245, 255, 1.0),
    color: 0x38eff0,
    size: 0.22,
    transparent: true,
    opacity: 0.90,
    blending: THREE.AdditiveBlending,
    depthWrite: false,
  }});
  const bloodPoints = new THREE.Points(bloodGeo, bloodMat);
  anatomyGroup.add(bloodPoints);

  // -------------------------------------------------------------------------
  // 3. Sweeping 3D CT-Scan Laser Slice Plane + Volumetric Stress-Echo Ultrasound Cone!
  // -------------------------------------------------------------------------
  const scanRing = new THREE.Mesh(
    new THREE.RingGeometry(0.1, 4.35, 64),
    new THREE.MeshBasicMaterial({{ color: 0x38eff0, transparent: true, opacity: 0.05, side: THREE.DoubleSide, blending: THREE.AdditiveBlending, depthWrite: false }})
  );
  scanRing.rotation.x = -Math.PI * 0.5;
  const scanEdge = new THREE.Mesh(
    new THREE.TorusGeometry(4.35, 0.024, 8, 64),
    new THREE.MeshBasicMaterial({{ color: 0x7dd3fc, transparent: true, opacity: 0.55, blending: THREE.AdditiveBlending }})
  );
  scanEdge.rotation.x = Math.PI * 0.5;
  const scanGroup = new THREE.Group();
  scanGroup.add(scanRing, scanEdge);
  scanGroup.visible = false;
  scene.add(scanGroup);

  const echoConeGeo = new THREE.ConeGeometry(2.35, 4.2, 24, 1, true, 0, Math.PI * 0.55);
  const echoConeMat = new THREE.MeshBasicMaterial({{
    color: 0xf59e0b,
    transparent: true,
    opacity: 0.0,
    side: THREE.DoubleSide,
    blending: THREE.AdditiveBlending,
    depthWrite: false,
  }});
  const echoCone = new THREE.Mesh(echoConeGeo, echoConeMat);
  echoCone.position.set(0.3, 0.0, 0.4);
  echoCone.rotation.z = Math.PI * 0.5;
  anatomyGroup.add(echoCone);

  const shardBurst = C.createShardBurst(scene, new THREE.Vector3(0, CENTER_Y, 0.6), 54, [0xff2a4d, 0xff8fa3, 0x38eff0, 0xfde047]);

  // -------------------------------------------------------------------------
  // 4. Live Scrolling 3D Volumetric ECG Heartbeat Waveform Ribbon in 3D Space!
  // -------------------------------------------------------------------------
  const ECG_N = 96;
  const ecgPos = new Float32Array(ECG_N * 3);
  const ecgGeo = new THREE.BufferGeometry();
  ecgGeo.setAttribute("position", new THREE.BufferAttribute(ecgPos, 3));
  const ecgMat = new THREE.LineBasicMaterial({{ color: 0x38eff0, transparent: true, opacity: 0.95 }});
  const ecgLine = new THREE.Line(ecgGeo, ecgMat);
  anatomyGroup.add(ecgLine);

  const ecgPos2 = new Float32Array(ECG_N * 3);
  const ecgGeo2 = new THREE.BufferGeometry();
  ecgGeo2.setAttribute("position", new THREE.BufferAttribute(ecgPos2, 3));
  const ecgLine2 = new THREE.Line(ecgGeo2, new THREE.LineBasicMaterial({{ color: 0xffffff, transparent: true, opacity: 0.72 }}));
  anatomyGroup.add(ecgLine2);

  function evalEcgWave(phase, stress) {{
    const p = ((phase % 1) + 1) % 1;
    let v = 0;
    v += 0.14 * Math.exp(-Math.pow((p - 0.14) / 0.032, 2));
    v -= 0.18 * Math.exp(-Math.pow((p - 0.25) / 0.012, 2));
    v += (1.05 + stress * 0.25) * Math.exp(-Math.pow((p - 0.29) / 0.016, 2));
    v -= 0.34 * Math.exp(-Math.pow((p - 0.33) / 0.015, 2));
    v -= stress * 0.28 * Math.exp(-Math.pow((p - 0.42) / 0.045, 2));
    v += (0.28 - stress * 0.45) * Math.exp(-Math.pow((p - 0.54) / 0.055, 2));
    return v;
  }}

  // -------------------------------------------------------------------------
  // 5. Guggenheim-Style Sculptural 60-Step Amphitheater Stairwell (Open Front Sightline!)
  //    Sweeps gracefully 250 deg behind/around the X-Ray chest -> zero rail blocking camera!
  // -------------------------------------------------------------------------
  const TOTAL_STEPS = 60;
  const HELIX_R = 7.6;
  const stairGroup = new THREE.Group();
  scene.add(stairGroup);

  const treadGeo = new THREE.BoxGeometry(2.35, 0.11, 0.52);
  const treadRimGeo = new THREE.BoxGeometry(2.40, 0.045, 0.08);
  const darkMetalMat = C.makeCinemaMetalShader({{ color: 0x101c34, metalness: 0.85, roughness: 0.26 }});
  const stairSteps = [];

  for (let i = 0; i < TOTAL_STEPS; i++) {{
    const u = i / TOTAL_STEPS;
    // Strictly in -Z hemisphere (-0.94*PI to -0.06*PI -> sin(ang) < 0 everywhere!)
    const ang = -Math.PI * 0.94 + u * Math.PI * 0.88;
    const y = 0.8 + u * 11.4;
    const x = Math.cos(ang) * HELIX_R;
    const z = Math.sin(ang) * HELIX_R - 1.2;

    const st = new THREE.Group();
    st.position.set(x, y, z);
    st.rotation.y = -ang;

    const tread = new THREE.Mesh(treadGeo, darkMetalMat);
    st.add(tread);

    const rimMat = new THREE.MeshBasicMaterial({{ color: 0x1e3a5f }});
    const rim = new THREE.Mesh(treadRimGeo, rimMat);
    rim.position.set(0, 0.06, 0.24);
    st.add(rim);

    stairGroup.add(st);
    stairSteps.push({{ group: st, rimMat, idx: i, x, y, z, ang }});
  }}

  const railPts = [];
  for (let i = 0; i <= 90; i++) {{
    const u = i / 90;
    const ang = -Math.PI * 0.94 + u * Math.PI * 0.88;
    railPts.push(new THREE.Vector3(Math.cos(ang) * (HELIX_R - 1.12), 1.65 + u * 11.4, Math.sin(ang) * (HELIX_R - 1.12) - 1.2));
  }}
  const railCurve = new THREE.CatmullRomCurve3(railPts);
  const chromeShader = C.makeCinemaMetalShader({{ color: 0x94a3b8, metalness: 0.94, roughness: 0.18 }});
  stairGroup.add(new THREE.Mesh(new THREE.TubeGeometry(railCurve, 120, 0.045, 8, false), chromeShader));

  const topSt = stairSteps[TOTAL_STEPS - 1];
  const portalArch = new THREE.Mesh(
    new THREE.TorusGeometry(1.55, 0.065, 10, 42, Math.PI),
    new THREE.MeshBasicMaterial({{ color: 0x38eff0 }})
  );
  portalArch.position.set(topSt.x, topSt.y + 0.1, topSt.z);
  portalArch.rotation.y = -topSt.ang;
  stairGroup.add(portalArch);

  const floorDisc = new THREE.Mesh(
    new THREE.CircleGeometry(24, 48),
    C.makeCinemaMetalShader({{ color: 0x060c1a, metalness: 0.72, roughness: 0.30 }})
  );
  floorDisc.rotation.x = -Math.PI * 0.5;
  scene.add(floorDisc);
  C.addFloorGlowPool(scene, 0, 0, 7.8, [34, 211, 238], 0.32);

  const dPos = new Float32Array(130 * 3);
  for (let i = 0; i < 130; i++) {{
    const a = i * 2.39996, r = 3.2 + (i * 17 % 14);
    dPos[i*3] = Math.cos(a) * r; dPos[i*3+1] = 0.8 + (i * 31 % 150) * 0.1; dPos[i*3+2] = Math.sin(a) * r;
  }}
  const dGeo = new THREE.BufferGeometry();
  dGeo.setAttribute("position", new THREE.BufferAttribute(dPos, 3));
  const dust = new THREE.Points(dGeo, new THREE.PointsMaterial({{
    map: C.makeRadialGlowTexture(160, 235, 255, 0.9), size: 0.24, transparent: true, opacity: 0.34, blending: THREE.AdditiveBlending, depthWrite: false,
  }}));
  scene.add(dust);

  // -------------------------------------------------------------------------
  // 6. Cinematic Camera Choreography: Full X-Ray Chest -> Stair Sweep -> Dive Inside -> Echo Twist!
  // -------------------------------------------------------------------------
  const SHOTS = [
    {{ t: 0.0,               pos: [ 0.4,  6.5, 10.6], target: [ 0.0,  6.1,  0.0], fov: 42, roll:  0.00 }}, // Frame 0: Full X-Ray Ribcage + Deep Ruby Heart + ECG!
    {{ t: tr.t_study,        pos: [ 7.6,  5.2, 11.4], target: [-0.4,  5.8, -0.8], fov: 44, roll: -0.04 }}, // Sweep showing 60-step spiral amphitheater behind chest
    {{ t: tr.t_elite - 0.6,  pos: [ 3.4,  6.5,  8.6], target: [ 0.1,  6.2,  0.1], fov: 41, roll:  0.02 }}, // Align toward sternum gap
    {{ t: tr.t_elite + 1.2,  pos: [ 0.4,  6.4,  5.8], target: [ 0.1,  6.1,  0.1], fov: 41, roll:  0.00 }}, // DIVE THROUGH RIBCAGE -> Hero close-up on full anatomical heart!
    {{ t: tr.t_pass,         pos: [-3.4,  7.1,  5.6], target: [ 0.1,  6.2,  0.1], fov: 40, roll: -0.04 }}, // Orbit Aortic Arch & LAD as CT laser sweeps!
    {{ t: tr.t_slow,         pos: [ 3.2,  5.9,  5.4], target: [ 0.2,  6.0,  0.2], fov: 39, roll:  0.04 }}, // Tight hero angle on coronary stenosis + thermal stress
    {{ t: tr.t_shatter - 0.2,pos: [ 1.4,  6.3,  5.9], target: [ 0.1,  6.1,  0.1], fov: 40, roll:  0.00 }}, // Lock on heart for 58% Stress-Echo twist!
    {{ t: tr.t_shatter + 1.5,pos: [-2.2,  6.6,  6.8], target: [ 0.1,  6.1,  0.1], fov: 42, roll: -0.03 }}, // Frame 3D Ultrasound Echo Cone sweeping across LV!
    {{ t: tr.t_cta,          pos: [ 0.6,  7.4, 13.4], target: [ 0.0,  6.4,  0.0], fov: 44, roll:  0.00 }}, // Epic pull-out -> full X-Ray chest + glowing 60-step amphitheater!
    {{ t: tr.total_dur,      pos: [-0.8,  7.6, 13.6], target: [ 0.0,  6.4,  0.0], fov: 44, roll:  0.00 }},
  ];

  window.renderFrame = function(t) {{
    const simSec = C.clamp(6 + (t / Math.max(1, tr.t_shatter - 0.5)) * 90, 6, 98);
    const sYou = C.clamp((simSec / 60.0) * TOTAL_STEPS, 0, TOTAL_STEPS);
    const sElite = C.clamp((simSec / 44.0) * TOTAL_STEPS, 0, TOTAL_STEPS);
    const shattered = t >= tr.t_shatter;

    // Stress transition ramps smoothly from 0 (healthy <45s) -> 0.35 (60s) -> 1.0 (>90s / 58% echo twist!)
    const stress = C.clamp((t - tr.t_slow + 0.5) / 4.2, 0, 1);
    const bpm = C.lerp(82, 148, stress);
    const beatPhase = t * (bpm / 60.0);

    // Update Living Organ Shader (systolic contraction + CT scan slice + thermal stress!)
    heartMat.uniforms.uTime.value = t;
    heartMat.uniforms.uBeatPhase.value = beatPhase;
    heartMat.uniforms.uStress.value = stress;
    vesselMat.uniforms.uTime.value = t;
    vesselMat.uniforms.uBeatPhase.value = beatPhase;
    vesselMat.uniforms.uStress.value = stress;

    // Sweeping CT-Scan Laser Slice Plane sweeps smoothly across chest during Pass -> Slow -> Shatter!
    let scanY = 99.0;
    if (t >= tr.t_pass - 0.5 && t <= tr.t_shatter + 2.5) {{
      scanGroup.visible = true;
      scanY = CENTER_Y + Math.sin((t - tr.t_pass) * 1.15) * 2.4;
      scanGroup.position.set(0, scanY, 0);
      const scCol = stress > 0.5 ? 0xff3b5c : 0x38eff0;
      scanRing.material.color.setHex(scCol);
      scanEdge.material.color.setHex(scCol);
    }} else {{
      scanGroup.visible = false;
    }}
    heartMat.uniforms.uScanY.value = scanY;
    vesselMat.uniforms.uScanY.value = scanY;
    ribMat.uniforms.uScanY.value = scanY;
    ribMat.uniforms.uTime.value = t;
    // Fade ribcage opacity gently when camera dives right inside so view of beating heart is crystal clear!
    const insideDive = C.clamp(1.0 - Math.abs(t - (tr.t_pass + 2.5)) / 9.5, 0, 1);
    ribMat.uniforms.uOpacity.value = C.lerp(0.74, 0.24, insideDive);
    ribMat.uniforms.uColor.value.setHex(shattered ? 0xff4d6d : 0x38eff0);

    // Coronary artery pulse color shifts Cyan -> Amber -> Crimson stenosis!
    coroMat.uniforms.uTime.value = t;
    coroMat.uniforms.uSpeed.value = C.lerp(3.6, 1.3, stress); // flow slows under stenosis!
    coroMat.uniforms.uColor.value.setHex(shattered ? 0xff2a4d : (t >= tr.t_slow ? 0xf59e0b : 0x38eff0));
    stenosisRing.material.opacity = stress * (0.65 + 0.35 * Math.sin(t * 11));
    stenosisRing.scale.setScalar(1.0 + 0.14 * Math.sin(t * 11));

    // Stress-Echo 3D Ultrasound Cone sweeps across heart during 58% twist!
    if (shattered) {{
      const echoSweep = -0.7 + Math.sin((t - tr.t_shatter) * 2.6) * 0.85;
      heartMat.uniforms.uEchoAngle.value = echoSweep;
      echoCone.rotation.y = echoSweep;
      echoConeMat.opacity = 0.22 + 0.08 * Math.sin(t * 9);
    }} else {{
      heartMat.uniforms.uEchoAngle.value = -99.0;
      echoConeMat.opacity = 0.0;
    }}

    // Gentle living breathing motion of thoracic cavity + gyro calibration rings
    anatomyGroup.rotation.y = Math.sin(t * 0.38) * 0.24;
    diagRing1.rotation.z = t * 0.4;
    diagRing2.rotation.z = -t * 0.32;
    diagRingMat.uniforms.uTime.value = t;
    diagRingMat.uniforms.uColor.value.setHex(shattered ? 0xff3b5c : 0x22d3ee);

    // Animate 180 3D luminous blood/O2 particles along real anatomical vessel curves!
    const posArr = bloodGeo.attributes.position.array;
    const flowSpeed = C.lerp(0.55, 0.18, stress); // dramatic slowdown during coronary stress!
    for (let i = 0; i < P_COUNT; i++) {{
      const pm = pMeta[i];
      let u = (pm.offset + t * flowSpeed) % 1.0;
      if (stress > 0.5 && pm.pathIdx === 1 && u > 0.35 && u < 0.65) {{
        // Visible coronary bottleneck stalling at LAD stenosis!
        u = 0.35 + (u - 0.35) * 0.45;
      }}
      const pt = flowPaths[pm.pathIdx].getPointAt(u);
      posArr[i * 3]     = pt.x + pm.jitter[0];
      posArr[i * 3 + 1] = pt.y + pm.jitter[1];
      posArr[i * 3 + 2] = pt.z + pm.jitter[2];
    }}
    bloodGeo.attributes.position.needsUpdate = true;
    bloodMat.color.setHex(shattered ? 0xff4d6d : (t >= tr.t_slow ? 0xf5b82e : 0x38eff0));

    // Animate Live 3D Volumetric ECG Heartbeat Ribbon wrapping cleanly below the heart!
    const e1 = ecgGeo.attributes.position.array;
    const e2 = ecgGeo2.attributes.position.array;
    for (let i = 0; i < ECG_N; i++) {{
      const u = i / (ECG_N - 1);
      const ang = C.lerp(-1.15, 1.15, u);
      const r = 2.65;
      const wv = evalEcgWave(u * 2.2 - beatPhase * 0.65, stress) * 0.72;
      const ex = Math.sin(ang) * r;
      const ey = -1.75 + wv;
      const ez = Math.cos(ang) * r - 0.4;
      e1[i*3] = ex; e1[i*3+1] = ey; e1[i*3+2] = ez;
      e2[i*3] = ex; e2[i*3+1] = ey + 0.03; e2[i*3+2] = ez + 0.02;
    }}
    ecgGeo.attributes.position.needsUpdate = true;
    ecgGeo2.attributes.position.needsUpdate = true;
    ecgMat.color.setHex(shattered ? 0xff3b5c : (t >= tr.t_slow ? 0xf59e0b : 0x22d3ee));

    // Illuminate 60 spiral glass steps as race clock climbs!
    for (const st of stairSteps) {{
      if (st.idx <= sYou) st.rimMat.color.setHex(shattered ? 0xff3b5c : 0x38eff0);
      else if (st.idx <= sElite) st.rimMat.color.setHex(0x22c55e);
      else st.rimMat.color.setHex(0x162b4a);
    }}
    portalArch.material.color.setHex(shattered ? 0xff3b5c : 0x38eff0);
    shardBurst.update(t, tr.t_shatter);
    dust.rotation.y = t * 0.03;

    // Cinematic camera rig with banking roll + shatter impact shake!
    C.evalCameraRigV3(camera, SHOTS, t, [[tr.t_shatter, 0.34, 0.32]]);

    renderer.render(scene, camera);
    C.compositeV3(studio, 0.16, 4);

    // Minimal Hairline 3D-Tracked Medical Callouts (ZERO dashboard spreadsheet clutter!)
    const tags = [];
    if (t < tr.t_elite) {{
      const pStair = C.project3D(new THREE.Vector3(HELIX_R * 0.75, 4.2, 2.2), camera);
      const pHeart = C.project3D(new THREE.Vector3(0.2, CENTER_Y + 0.6, 0.8), camera);
      tags.push({{ pt: pHeart, title: "4 FLIGHTS = 60 STAIRS", sub: "CARDIAC STRESS TEST", borderCol: "#38EFF0" }});
      if (t >= tr.t_study) tags.push({{ pt: pStair, title: `STEP ${{Math.min(60, Math.round(sYou))}} / 60`, sub: "NO RUNNING · BRISK WALK", borderCol: "#22C55E" }});
    }} else if (t < tr.t_pass) {{
      const pAorta = C.project3D(new THREE.Vector3(0.4, CENTER_Y + 1.8, 0.2), camera);
      const pLad   = C.project3D(new THREE.Vector3(0.5, CENTER_Y - 0.5, 0.8), camera);
      tags.push({{ pt: pAorta, title: "UNDER 45 SEC · ELITE", sub: "10 METs (<1%/YR RISK)", borderCol: "#22C55E" }});
      tags.push({{ pt: pLad,   title: "HIGH O2 ARTERIAL FLOW", sub: "SMOOTH LAMINAR SURGE", borderCol: "#38EFF0" }});
    }} else if (t < tr.t_slow) {{
      const pHeart = C.project3D(new THREE.Vector3(0.2, CENTER_Y + 1.1, 0.4), camera);
      tags.push({{ pt: pHeart, title: "UNDER 60 SEC · PASS", sub: "32% STILL SHOWED ECHO FLAGS", borderCol: "#38EFF0" }});
    }} else if (t < tr.t_shatter) {{
      const pSten = C.project3D(new THREE.Vector3(0.42, CENTER_Y + 0.05, 0.82), camera);
      tags.push({{ pt: pSten, title: "OVER 90 SEC · <8 METs", sub: "3x HIGHER 10-YEAR RISK", borderCol: "#F59E0B" }});
    }} else {{
      const pEcho = C.project3D(new THREE.Vector3(0.35, CENTER_Y + 0.9, 0.6), camera);
      const pCmp  = C.project3D(new THREE.Vector3(-1.6, CENTER_Y - 1.4, 0.6), camera);
      tags.push({{ pt: pEcho, title: "58% ABNORMAL HEART SCANS", sub: "STRESS ECHO (>90 SEC)", borderCol: "#FF3B5C", fillCol: "rgba(68, 8, 22, 0.84)" }});
      tags.push({{ pt: pCmp,  title: "vs 32% UNDER 60 SEC", sub: "ESC CARDIOLOGY (n=165)", borderCol: "#38EFF0" }});
    }}
    C.drawCinemaCallouts(ctx, tags);

    // Full-Bleed Minimal Cinema Header (Zero boxy telemetry cards!)
    C.drawMinimalCinemaHeader(ctx, {{
      seriesBadge: "BODY TEST #6",
      badgeColor: "#22C55E",
      badgeW: 214,
      liveStat: `${{Math.round(simSec)}}s · ${{Math.round(bpm)}} BPM`,
      liveStatColor: shattered ? "#FF3B5C" : "#38EFF0",
      leftStat: "<60 SEC",
      leftColor: "#38EFF0",
      rightStat: shattered ? "58% ECHO" : ">90 SEC",
      rightColor: "#FF3B5C",
      subhead: shattered ? "58% OVER 90 SEC HAD ABNORMAL HEART SCANS" : "60 STAIRS REVEAL WHAT'S INSIDE YOUR CHEST",
    }});

    C.drawCinemaCaptions(
      ctx, t, subs,
      shattered ? "#FF5C77" : "#38EFF0",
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
    parser.add_argument("--qa", default=None, help="'auto' or comma timestamps e.g. 0.1,10,16,31")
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
        ("qa_01_frame0_xray_chest.png", 0.12),
        ("qa_02_inside_ribcage_heart.png", tr["t_elite"] + 1.8),
        ("qa_03_ct_laser_stress_echo.png", tr["t_shatter"] + 1.4),
        ("qa_04_pullout_finale.png", tr["t_cta"] + 1.2),
    ]

    if args.qa:
        c3d.render_cinema3d_video(html, HTML_PATH, OUT_VIDEO, QA_DIR, qa_times, None, total_dur, qa_only=args.qa)
        return

    chime_events = [
        (tr["t_study"], 523.25, 0.75),
        (tr["t_elite"], 659.25, 0.85),
        (tr["t_pass"], 587.33, 0.80),
        (tr["t_slow"], 440.00, 0.90),
        (tr["t_cta"], 698.46, 0.85),
    ]
    pulse_events = [tr["t_elite"] + i * 0.72 for i in range(6)] + [tr["t_slow"] + i * 0.46 for i in range(8)]
    audio = c3d.synthesize_cinema_mix(
        voice_stereo,
        chime_events=chime_events,
        shatter_times=[tr["t_shatter"]],
        pulse_events=pulse_events,
        bpm=122.0,
    )
    c3d.render_cinema3d_video(html, HTML_PATH, OUT_VIDEO, QA_DIR, qa_times, audio, total_dur, workers=args.workers)


if __name__ == "__main__":
    main()
