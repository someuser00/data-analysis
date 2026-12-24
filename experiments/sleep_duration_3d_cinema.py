#!/usr/bin/env python3
"""
MovingData Cinema3D Studio v4.2 (Retention Experiment #1) — ep35: BODY TEST #7 — Sleep Duration U-Curve Sim.

Experiment v4.2 Retention Upgrades:
  1. 2.5s Money-Shot Cold Open on Frame 0: Immediately shows ALL 3 elevated bedrooms on the
     glowing 3D U-Curve with pulsing crimson <6h alarm AND glowing amber 9+h X-Ray heart tease!
  2. Zero-Setup Personal Self-Check Hook (0.0s–2.6s): "If you slept nine hours last night,
     your heart risk actually jumped thirty-eight percent." — zero academic preamble!
  3. Snappy 0.85s whip-camera transitions every 4–5 seconds (6 dynamic compositions across ~36s).
  4. Seamless Loop: Finale pullback lands on the exact Frame 0 full U-Curve composition.

Verified primary source:
  Cappuccio et al., Sleep 2010 & EHJ 2011 (n=474,684); Yin et al., JAHA 2017
  experiments/data/sleep_duration_cappuccio.csv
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

DATA_CSV = ROOT / "experiments" / "data" / "sleep_duration_cappuccio.csv"
ASSETS_JS = ROOT / "assets" / "models" / "cardiac_cinema_assets.js"
OUT_VIDEO = ROOT / "output" / "exp_sleep_duration_3d_v1.mp4"
HTML_PATH = ROOT / "output" / "exp_sleep_duration_3d_canvas.html"
QA_DIR = ROOT / "output" / "qa_ep35_sleep_duration_3d"
TTS_CACHE = ROOT / "output" / "_tts_ep35_sleep_3d"

# v4.2 Zero-Setup Personal Hook -> Extreme #1 -> Sweet Spot Valley -> 8h Edge -> 9h+ X-Ray Twist -> 1-Number CTA (~35.5s!)
NARRATION_BEATS = [
    "If you slept nine hours last night, your heart risk jumped thirty-eight percent.",
    "Across nearly half a million tracked adults, under six hours spiked heart disease risk forty-eight percent.",
    "Notice the red alarm cliff — chronic short sleep leaves your heart racing under constant stress.",
    "Drop into the bottom valley: seven hours hit the lowest death risk in almost every single study.",
    "Eight hours stayed steady and safe right near that baseline, keeping your heart cleanly out of danger.",
    "Now the twist: regularly sleeping nine hours or more jumped heart risk thirty-eight percent, often masking silent illness.",
    "How many hours did you sleep last night? Drop your number, save this, and follow for Body Test 8.",
]
BEAT_GAPS = [0.20, 0.22, 0.22, 0.22, 0.22, 0.22]

NUM_ALIASES = {
    "forty-eight": ("forty-eight", "forty", "48"),
    "seven": ("seven", "7"),
    "eight": ("eight", "8"),
    "thirty-eight": ("thirty-eight", "thirty", "38", "masking", "oversleeping"),
}


def load_sleep_dataset() -> dict[str, dict]:
    assert DATA_CSV.exists(), f"Missing verified CSV: {DATA_CSV}"
    rows: dict[str, dict] = {}
    with DATA_CSV.open("r", encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f):
            rows[row["tier_key"].strip()] = {
                "label": row["label"].strip(),
                "hours_mid": float(row["hours_mid"]),
                "risk_pct": int(row["risk_pct"]),
            }
    assert rows["under_6h"]["risk_pct"] == 48
    assert rows["seven_h"]["risk_pct"] == 0
    assert rows["eight_h"]["risk_pct"] == 6
    assert rows["nine_plus"]["risk_pct"] == 38
    return rows


def build_triggers(bw: list[tuple[float, float]], beat_words: list[list[dict]], total_dur: float) -> dict:
    b0, b1, b2, b3, b4, b5, b6 = beat_words
    t_under6 = bw[1][0]
    t_stress = bw[2][0]
    t_seven = bw[3][0]
    t_eight = bw[4][0]
    t_nine = bw[5][0]
    t_xray = c3d.word_time(b5, ("thirty-eight", "masking", "oversleeping"), bw[5][0] + 1.8, min_t=bw[5][0] + 1.1, aliases=NUM_ALIASES)
    t_cta = bw[6][0]
    t_follow = c3d.word_time(b6, ("follow", "body"), bw[6][1] - 1.7, min_t=t_cta + 1.0)
    tr = {
        "t_under6": t_under6,
        "t_stress": t_stress,
        "t_seven": t_seven,
        "t_eight": t_eight,
        "t_nine": t_nine,
        "t_xray": t_xray,
        "t_cta": t_cta,
        "t_follow": t_follow,
        "total_dur": total_dur,
    }
    print(f"[sleep3d-v4.2] Total duration = {total_dur:.2f}s | Final hold after t_follow = {total_dur - t_follow:.2f}s")
    for k, v in tr.items():
        print(f"  {k:12s} = {v:.2f}s")
    assert 34.0 <= total_dur <= 42.5, f"Runtime {total_dur:.2f}s outside 34-42.5s"
    assert total_dur - t_follow <= 3.5, f"Final hold too long: {total_dur - t_follow:.2f}s"
    return tr


def build_html(sim: dict) -> str:
    assert ASSETS_JS.exists(), f"Missing cardiac assets: {ASSETS_JS}"
    three_uri = c3d.THREE_JS_PATH.resolve().as_uri()
    assets_uri = ASSETS_JS.resolve().as_uri()
    sim_json = json.dumps(sim)
    tmpl = f"""<!DOCTYPE html>
<html>
<head>
<meta charset="utf-8" />
<style>
  html, body {{ margin: 0; padding: 0; width: 1080px; height: 1920px; overflow: hidden; background: #040816; }}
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
    bgHex: 0x050918,
    fogDensity: 0.009,
    fov: 41,
    coneLeft: 0xff3b5c,
    coneRight: 0xf59e0b,
  }});
  const {{ ctx, renderer, scene, camera }} = studio;

  // -------------------------------------------------------------------------
  // 1. Giant Luminous 3D U-Curve Risk Track + 3 Elevated Studio Bedrooms!
  //    Left Cliff (-3.4, +3.8): <=5h (+48% Crimson)
  //    Center Valley (0.0, 0.0): 7h (0% Emerald Sweet Spot)
  //    Right Cliff (+3.4, +3.0): 9h+ (+38% Amber Twist!)
  // -------------------------------------------------------------------------
  function uCurveY(x) {{
    const nx = x / 3.4;
    return nx < 0 ? Math.pow(-nx, 2.0) * 3.8 : Math.pow(nx, 2.0) * 3.0;
  }}

  const curvePts = [];
  for (let i = 0; i <= 80; i++) {{
    const x = C.lerp(-4.2, 4.2, i / 80);
    curvePts.push(new THREE.Vector3(x, uCurveY(x) + 0.15, -1.35));
  }}
  const uCurve = new THREE.CatmullRomCurve3(curvePts);
  const tubeGeo = new THREE.TubeGeometry(uCurve, 120, 0.17, 10, false);
  const tPos = tubeGeo.attributes.position;
  const tCols = new Float32Array(tPos.count * 3);
  const cTmp = new THREE.Color();
  const cRed = new THREE.Color(0xff3b5c), cGrn = new THREE.Color(0x22c55e), cCyn = new THREE.Color(0x38eff0), cAmb = new THREE.Color(0xf59e0b);
  for (let i = 0; i < tPos.count; i++) {{
    const x = tPos.getX(i);
    if (x < 0) cTmp.copy(cGrn).lerp(cRed, C.clamp(-x / 3.4, 0, 1));
    else if (x < 1.5) cTmp.copy(cGrn).lerp(cCyn, C.clamp(x / 1.5, 0, 1));
    else cTmp.copy(cCyn).lerp(cAmb, C.clamp((x - 1.5) / 2.2, 0, 1));
    tCols[i * 3] = cTmp.r; tCols[i * 3 + 1] = cTmp.g; tCols[i * 3 + 2] = cTmp.b;
  }}
  tubeGeo.setAttribute("color", new THREE.BufferAttribute(tCols, 3));
  const uCurveMesh = new THREE.Mesh(tubeGeo, new THREE.MeshBasicMaterial({{ vertexColors: true }}));
  scene.add(uCurveMesh);

  // Glowing Emerald "SAFE SWEET SPOT (7-8 HRS)" baseline ring/marker on the valley floor!
  const safeBeacon = new THREE.Mesh(
    new THREE.TorusGeometry(1.95, 0.055, 10, 48),
    new THREE.MeshBasicMaterial({{ color: 0x22c55e, transparent: true, opacity: 0.72, blending: THREE.AdditiveBlending }})
  );
  safeBeacon.rotation.x = Math.PI * 0.5;
  safeBeacon.position.set(0, 0.06, 0);
  scene.add(safeBeacon);

  const obsMat   = C.makeCinemaMetalShader({{ color: 0x0b1324, metalness: 0.78, roughness: 0.30, rimLeft: 0x38eff0, rimRight: 0xf59e0b }});
  const woodMat  = C.makeOrganicFoodShader({{ topColor: 0x5c361d, botColor: 0x3b2110, spec: 0.25, rough: 0.65, grain: 0.08 }});
  const mattMat  = C.makeOrganicFoodShader({{ topColor: 0xe2e8f0, botColor: 0x94a3b8, spec: 0.15, rough: 0.78, grain: 0.04 }});
  const pillMat  = C.makeOrganicFoodShader({{ topColor: 0xffffff, botColor: 0xcbd5e1, spec: 0.18, rough: 0.70, grain: 0.03 }});

  const floor = new THREE.Mesh(new THREE.CircleGeometry(28, 48), obsMat);
  floor.rotation.x = -Math.PI * 0.5;
  floor.position.y = -0.8;
  scene.add(floor);

  function buildBedroomPod(x, colHex, blanketHex) {{
    const y = uCurveY(x);
    const pod = new THREE.Group();
    pod.position.set(x, y, 0);

    const disc = new THREE.Mesh(new THREE.CylinderGeometry(1.55, 1.65, 0.20, 32), obsMat);
    disc.position.y = -0.10;
    const rim = new THREE.Mesh(new THREE.TorusGeometry(1.60, 0.048, 10, 42), new THREE.MeshBasicMaterial({{ color: colHex }}));
    rim.rotation.x = Math.PI * 0.5;
    rim.position.y = 0.01;
    const hCol = y + 0.8;
    const col = new THREE.Mesh(new THREE.CylinderGeometry(0.16, 0.22, Math.max(0.2, hCol), 16), obsMat);
    col.position.y = -0.15 - hCol * 0.5;
    pod.add(disc, rim, col);

    const bed = new THREE.Group();
    bed.position.set(0.0, 0.0, -0.05);
    const frame = new THREE.Mesh(new THREE.BoxGeometry(1.38, 0.24, 1.95), woodMat);
    frame.position.y = 0.16;
    const headb = new THREE.Mesh(new THREE.BoxGeometry(1.42, 0.84, 0.14), woodMat);
    headb.position.set(0, 0.52, -0.92);
    const matt = new THREE.Mesh(new THREE.BoxGeometry(1.30, 0.22, 1.84), mattMat);
    matt.position.y = 0.34;
    const duvet = new THREE.Mesh(
      new THREE.BoxGeometry(1.34, 0.14, 1.18),
      C.makeCharacterShader({{ color: blanketHex, rimColor: colHex, spec: 0.18 }})
    );
    duvet.position.set(0, 0.44, 0.32);
    const pillow = new THREE.Mesh(new THREE.BoxGeometry(0.84, 0.16, 0.40), pillMat);
    pillow.position.set(0, 0.50, -0.62);
    bed.add(frame, headb, matt, duvet, pillow);
    pod.add(bed);

    const stand = new THREE.Mesh(new THREE.BoxGeometry(0.48, 0.46, 0.48), woodMat);
    stand.position.set(1.02, 0.23, -0.56);
    const clockBody = new THREE.Mesh(
      new THREE.CylinderGeometry(0.18, 0.18, 0.12, 20),
      C.makeCinemaMetalShader({{ color: colHex, emissive: colHex, metalness: 0.5, roughness: 0.3 }})
    );
    clockBody.rotation.x = Math.PI * 0.5;
    clockBody.position.set(1.02, 0.65, -0.54);
    const alarmRing = new THREE.Mesh(
      new THREE.TorusGeometry(0.26, 0.028, 8, 28),
      new THREE.MeshBasicMaterial({{ color: colHex, transparent: true, opacity: 0.0, blending: THREE.AdditiveBlending }})
    );
    alarmRing.position.copy(clockBody.position);
    pod.add(stand, clockBody, alarmRing);

    scene.add(pod);
    return {{ pod, x, y, clockBody, alarmRing }};
  }}

  const podShort = buildBedroomPod(-3.4, 0xff3b5c, 0x991b1b);
  const podSweet = buildBedroomPod( 0.0, 0x22c55e, 0x15803d);
  const podLong  = buildBedroomPod( 3.4, 0xf59e0b, 0xb45309);

  const simShort = C.createSimCharacter({{
    shirtColor: 0xe11d48, pantsColor: 0x1e293b, skinColor: 0xf1c29b, accentColor: 0xff3b5c, headband: false, longPants: true,
  }});
  simShort.root.position.set(-3.4, podShort.y + 0.42, -0.14);
  scene.add(simShort.root);

  const simSweet = C.createSimCharacter({{
    shirtColor: 0x16a34a, pantsColor: 0x1e293b, skinColor: 0xf1c29b, accentColor: 0x4ade80, headband: false, longPants: true,
  }});
  simSweet.root.position.set(0.0, podSweet.y, 0.92);
  scene.add(simSweet.root);

  const simLong = C.createSimCharacter({{
    shirtColor: 0xd97706, pantsColor: 0x1e293b, skinColor: 0xf1c29b, accentColor: 0xf59e0b, headband: false, longPants: true,
  }});
  simLong.root.position.set(3.4, podLong.y + 0.42, -0.14);
  scene.add(simLong.root);

  // Sculpted Blender 3D Cardiac Organ tucked inside 9h+ sleeper (teased on Cold Open AND full X-Ray zoomed on Climax!)
  const innerHeart = new THREE.Group();
  innerHeart.visible = false;
  innerHeart.scale.setScalar(0.16);
  simLong.heartSocket.add(innerHeart);
  const hMat = C.makeCardiacOrganShader({{ baseColor: 0x7a0f24, stressColor: 0xf59e0b, rimColor: 0xf59e0b, beatAmp: 0.08 }});
  const vMat = C.makeCardiacOrganShader({{ baseColor: 0x52122a, stressColor: 0xd97706, rimColor: 0xf59e0b, beatAmp: 0.03 }});
  innerHeart.add(
    new THREE.Mesh(C.unpackBlenderMesh(ASSETS.heart), hMat),
    new THREE.Mesh(C.unpackBlenderMesh(ASSETS.vessels), vMat),
    new THREE.Mesh(C.unpackBlenderMesh(ASSETS.ribcage), C.makeXRayShader({{ color: 0xf59e0b, core: 0x2b1404, opacity: 0.36, power: 2.2 }}))
  );

  // Also add pulsing crimson cardiac teaser inside <6h sleeper for extra visual electricity on Beat 1-2!
  const shortHeart = new THREE.Group();
  shortHeart.visible = false;
  shortHeart.scale.setScalar(0.15);
  simShort.heartSocket.add(shortHeart);
  const shMat = C.makeCardiacOrganShader({{ baseColor: 0x9e1b32, stressColor: 0xff2a4d, rimColor: 0xff5c77, beatAmp: 0.10 }});
  shortHeart.add(new THREE.Mesh(C.unpackBlenderMesh(ASSETS.heart), shMat));

  const zOrbs = [];
  const zGeo = new THREE.SphereGeometry(0.12, 12, 10);
  for (let i = 0; i < 6; i++) {{
    const m = new THREE.Mesh(zGeo, new THREE.MeshBasicMaterial({{ color: 0xfde047, transparent: true, opacity: 0.55 }}));
    scene.add(m);
    zOrbs.push(m);
  }}

  const breathShort = C.createBreathAndSweatFX(scene);
  const shardLong = C.createShardBurst(scene, new THREE.Vector3(3.4, podLong.y + 1.4, 0.2), 52, [0xf59e0b, 0xff3b5c, 0xfde047]);

  const mouthPos = new THREE.Vector3();
  const chestPos = new THREE.Vector3();
  const shortChestPos = new THREE.Vector3();
  const fwd = new THREE.Vector3(0, 0, 1);

  window.renderFrame = function(t) {{
    const isColdOpen = t < tr.t_under6;
    const isLong = t >= tr.t_nine;

    // X-Ray intensity: teased briefly on 9h+ sim during Cold Open + full dramatic reveal at t_xray!
    const coldTeaseX = isColdOpen ? 0.65 * (0.5 + 0.5 * Math.sin(t * 5.0)) : 0.0;
    const climaxX = C.easeInOutCubic(C.clamp((t - tr.t_xray) / 0.95, 0, 1)) * (t < tr.t_cta ? 1.0 : 1.0 - C.easeInOutCubic(C.clamp((t - tr.t_cta) / 1.1, 0, 1)));
    const xrayU = Math.max(coldTeaseX, climaxX);

    // Subtle crimson X-Ray flash on <6h sleeper during stress beat (`t_stress -> t_seven`)!
    const shortX = (t >= tr.t_stress && t < tr.t_seven)
      ? C.easeInOutCubic(C.clamp((t - tr.t_stress) / 0.8, 0, 1)) * (1.0 - C.clamp((t - (tr.t_seven - 0.5)) / 0.5, 0, 1))
      : 0.0;

    // 1. Short Sleeper (<6h): already sitting upright clutching temples from Frame 0!
    const sitShort = isColdOpen ? 0.92 : C.easeOutBack(C.clamp((t - tr.t_under6) / 0.85, 0.35, 1));
    C.poseSimCharacter(simShort, "sleep_bed", t * 5.2, {{ sitUp: sitShort, fatigue: 1.0 }});
    simShort.setXRay(shortX * 0.82, 0xff3b5c);
    shortHeart.visible = shortX > 0.12;
    if (shortHeart.visible) {{
      shMat.uniforms.uTime.value = t;
      shMat.uniforms.uBeatPhase.value = (t * 2.65) % 1.0; // Racing 160 BPM alarm heart!
      shMat.uniforms.uStress.value = 1.0;
      shortHeart.scale.setScalar(C.lerp(0.08, 0.16, shortX));
    }}
    const ringCyc = (t * 2.6) % 1.0;
    podShort.alarmRing.scale.setScalar(0.8 + ringCyc * 2.6);
    podShort.alarmRing.material.opacity = (1.0 - ringCyc) * 0.90;
    podShort.clockBody.position.x = 1.02 + Math.sin(t * 54) * 0.05;

    simShort.root.updateMatrixWorld(true);
    simShort.mouthAnchor.getWorldPosition(mouthPos);
    simShort.heartSocket.getWorldPosition(shortChestPos);
    breathShort.update(t, t < tr.t_seven, mouthPos, fwd, 0.95, false);

    // 2. Sweet-Spot 7h Sleeper: cheering triumphantly in the valley!
    C.poseSimCharacter(simSweet, "celebrate", t * 4.2);
    safeBeacon.scale.setScalar(1.0 + Math.sin(t * 4.0) * 0.06);

    // 3. Oversleep 9h+ Sim: slumped groggy + glowing amber X-Ray heart!
    const sitLong = isColdOpen ? 0.82 : C.easeOutCubic(C.clamp((t - tr.t_nine) / 1.1, 0.25, 0.88));
    C.poseSimCharacter(simLong, "sleep_bed", t * 2.6, {{ sitUp: sitLong, fatigue: 0.95 }});
    simLong.setXRay(xrayU, 0xf59e0b);
    innerHeart.visible = xrayU > 0.08;
    if (innerHeart.visible) {{
      const bp = (t * 2.05) % 1.0;
      hMat.uniforms.uTime.value = t; hMat.uniforms.uBeatPhase.value = bp; hMat.uniforms.uStress.value = 0.92;
      vMat.uniforms.uTime.value = t; vMat.uniforms.uBeatPhase.value = bp; vMat.uniforms.uStress.value = 0.92;
      innerHeart.scale.setScalar(C.lerp(0.09, 0.17, xrayU));
    }}
    simLong.root.updateMatrixWorld(true);
    simLong.heartSocket.getWorldPosition(chestPos);

    for (let i = 0; i < zOrbs.length; i++) {{
      const cyc = (t * 0.48 + i / zOrbs.length) % 1.0;
      zOrbs[i].position.set(3.4 + Math.sin(cyc * 5 + i) * 0.35, podLong.y + 1.1 + cyc * 2.1, -0.15);
      zOrbs[i].scale.setScalar(0.5 + cyc * 0.9);
      zOrbs[i].material.opacity = Math.sin(cyc * Math.PI) * 0.50;
      zOrbs[i].visible = climaxX < 0.35;
    }}
    shardLong.update(t, tr.t_xray);

    // 4. v4.2 Money-Shot Cold Open + Snappy 0.85s Whip-Camera Choreography + Seamless Loop!
    let camPos = new THREE.Vector3();
    let camTgt = new THREE.Vector3();
    if (t < tr.t_under6) {{
      // MONEY-SHOT COLD OPEN: Full glowing 3-bedroom U-Curve right on Frame 0 (matches finale for seamless loop!)
      const u = C.easeOutCubic(C.clamp(t / Math.max(0.4, tr.t_under6), 0, 1));
      camPos.set(C.lerp(0.0, 0.9, u), C.lerp(4.8, 4.5, u), C.lerp(25.0, 22.8, u));
      camTgt.set(C.lerp(0.0, 0.5, u), C.lerp(2.2, 2.3, u), 0.0);
    }} else if (t < tr.t_stress) {{
      // Whip-zoom straight into <6 HRS Crimson Alarm Cliff!
      const u = C.easeInOutCubic(C.clamp((t - tr.t_under6) / 0.85, 0, 1));
      camPos.lerpVectors(new THREE.Vector3(0.9, 4.5, 22.8), new THREE.Vector3(-2.5, podShort.y + 1.9, 5.1), u);
      camTgt.lerpVectors(new THREE.Vector3(0.5, 2.3, 0.0), new THREE.Vector3(-3.3, podShort.y + 1.0, -0.1), u);
    }} else if (t < tr.t_seven) {{
      // Tight push onto <6h racing crimson heart X-Ray!
      const u = C.easeInOutCubic(C.clamp((t - tr.t_stress) / 0.85, 0, 1));
      camPos.lerpVectors(new THREE.Vector3(-2.5, podShort.y + 1.9, 5.1), new THREE.Vector3(shortChestPos.x + 0.4, shortChestPos.y + 0.3, shortChestPos.z + 2.6), u);
      camTgt.lerpVectors(new THREE.Vector3(-3.3, podShort.y + 1.0, -0.1), shortChestPos, u);
    }} else if (t < tr.t_eight) {{
      // Whip-glide straight down the U-Curve into the 7h Emerald Valley!
      const u = C.easeInOutCubic(C.clamp((t - tr.t_seven) / 0.95, 0, 1));
      camPos.lerpVectors(new THREE.Vector3(shortChestPos.x + 0.4, shortChestPos.y + 0.3, shortChestPos.z + 2.6), new THREE.Vector3(0.4, 2.15, 5.9), u);
      camTgt.lerpVectors(shortChestPos, new THREE.Vector3(0.0, 1.15, 0.3), u);
    }} else if (t < tr.t_nine) {{
      // Orbit smoothly across 7h -> 8h glowing cyan safe zone toward the right cliff!
      const u = C.easeInOutCubic(C.clamp((t - tr.t_eight) / 1.1, 0, 1));
      camPos.lerpVectors(new THREE.Vector3(0.4, 2.15, 5.9), new THREE.Vector3(2.2, 3.2, 8.8), u);
      camTgt.lerpVectors(new THREE.Vector3(0.0, 1.15, 0.3), new THREE.Vector3(1.6, 1.8, -0.4), u);
    }} else if (t < tr.t_xray) {{
      // Whip up onto 9+ HRS Amber Cliff bedroom!
      const u = C.easeInOutCubic(C.clamp((t - tr.t_nine) / 0.85, 0, 1));
      camPos.lerpVectors(new THREE.Vector3(2.2, 3.2, 8.8), new THREE.Vector3(3.8, podLong.y + 1.95, 5.0), u);
      camTgt.lerpVectors(new THREE.Vector3(1.6, 1.8, -0.4), new THREE.Vector3(3.4, podLong.y + 1.0, -0.1), u);
    }} else if (t < tr.t_cta) {{
      // Dramatic X-Ray Dive straight into 9h+ chest showing pulsing amber heart!
      const u = C.easeInOutCubic(C.clamp((t - tr.t_xray) / 0.95, 0, 1));
      camPos.lerpVectors(new THREE.Vector3(3.8, podLong.y + 1.95, 5.0), new THREE.Vector3(chestPos.x + 0.3, chestPos.y + 0.15, chestPos.z + 2.05), u);
      camTgt.lerpVectors(new THREE.Vector3(3.4, podLong.y + 1.0, -0.1), chestPos, u);
    }} else {{
      // Seamless Loop Pullback -> exact Frame 0 full 3-bedroom U-Curve position (0, 4.8, 25.0)!
      const u = C.easeInOutCubic(C.clamp((t - tr.t_cta) / 1.25, 0, 1));
      camPos.lerpVectors(new THREE.Vector3(chestPos.x + 0.3, chestPos.y + 0.15, chestPos.z + 2.05), new THREE.Vector3(0.0, 4.8, 25.0), u);
      camTgt.lerpVectors(chestPos, new THREE.Vector3(0.0, 2.2, 0.0), u);
    }}
    camera.position.copy(camPos);
    camera.lookAt(camTgt);

    renderer.render(scene, camera);
    C.compositeV3(studio, 0.16, 4);

    // Callouts — Frame 0 Cold Open IMMEDIATELY labels all 3 cliffs so viewer locates themselves in 0.5 seconds!
    const tags = [];
    if (isColdOpen || t >= tr.t_cta) {{
      tags.push({{ pt: C.project3D(new THREE.Vector3(-3.4, podShort.y + 2.2, 0), camera), title: "<6 HRS: +48%", sub: "HIGH RISK", borderCol: "#FF3B5C", fillCol: "rgba(68, 8, 22, 0.86)" }});
      tags.push({{ pt: C.project3D(new THREE.Vector3( 0.0, 2.35, 0.6), camera), title: "7 HRS: 0% BASE", sub: "OPTIMAL SWEET SPOT", borderCol: "#22C55E", fillCol: "rgba(6, 36, 20, 0.86)" }});
      tags.push({{ pt: C.project3D(new THREE.Vector3( 3.4, podLong.y + 2.2, 0), camera), title: "9+ HRS: +38%?!", sub: "SILENT HEART SIGNAL", borderCol: "#F59E0B", fillCol: "rgba(56, 28, 6, 0.88)" }});
    }} else if (t < tr.t_seven) {{
      const p1 = C.project3D(t >= tr.t_stress ? shortChestPos.clone().add(new THREE.Vector3(0, 0.88, 0.1)) : new THREE.Vector3(-3.4, podShort.y + 2.15, 0), camera);
      tags.push({{ pt: p1, title: "UNDER 6 HOURS: +48% RISK", sub: "CORONARY HEART DISEASE SPIKE", borderCol: "#FF3B5C", fillCol: "rgba(68, 8, 22, 0.88)" }});
    }} else if (t < tr.t_nine) {{
      const p2 = C.project3D(new THREE.Vector3(0.0, 2.25, 0.9), camera);
      tags.push({{ pt: p2, title: t >= tr.t_eight ? "7–8 HOURS: SWEET SPOT" : "7 HOURS: 0% BASELINE", sub: t >= tr.t_eight ? "8 HRS STAYS SAFE (+6%)" : "LOWEST DEATH RISK VALLEY", borderCol: "#22C55E", fillCol: "rgba(6, 36, 20, 0.86)" }});
    }} else {{
      const p3 = C.project3D(chestPos.clone().add(new THREE.Vector3(0, 0.88, 0.1)), camera);
      tags.push({{ pt: p3, title: "9+ HOURS: +38% HEART RISK", sub: "OFTEN MASKS SILENT ILLNESS", borderCol: "#F59E0B", fillCol: "rgba(56, 28, 6, 0.88)" }});
    }}
    C.drawCinemaCallouts(ctx, tags);

    C.drawMinimalCinemaHeader(ctx, {{
      seriesBadge: "BODY TEST #7",
      badgeColor: "#22C55E",
      badgeW: 214,
      liveStat: isColdOpen ? "9+ HRS · +38% RISK?!" : (isLong ? "9+ HRS · +38% RISK" : (t >= tr.t_seven ? "7 HRS · 0% BASE" : "<6 HRS · +48% RISK")),
      liveStatColor: (isColdOpen || isLong) ? "#F59E0B" : (t >= tr.t_seven ? "#22C55E" : "#FF3B5C"),
      leftStat: "<6H +48%",
      leftColor: "#FF3B5C",
      rightStat: "9H+ +38%",
      rightColor: "#F59E0B",
      subhead: "WHERE WERE YOU LAST NIGHT? SLEEP U-CURVE (n = 474,684)",
    }});
    C.drawCinemaCaptions(
      ctx, t, subs,
      (isColdOpen || isLong) ? "#F59E0B" : (t >= tr.t_seven ? "#22C55E" : "#FF5C77"),
      t >= tr.t_cta ? "HOW MANY HOURS LAST NIGHT? DROP IT · FOLLOW #8" : null
    );
    C.drawFooter(ctx, "Sources: Cappuccio et al., Sleep 2010 & EHJ 2011; Yin et al., JAHA 2017 | @movingdata_k6q");
  }};
}})();
</script>
</body>
</html>"""
    return tmpl.replace("__SIM_JSON__", sim_json)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--qa", default=None)
    parser.add_argument("--workers", type=int, default=None)
    args = parser.parse_args()

    data = load_sleep_dataset()
    voice_stereo, bw, beat_words, subtitles, total_dur = c3d.build_voice_and_subtitles(
        NARRATION_BEATS, BEAT_GAPS, TTS_CACHE
    )
    tr = build_triggers(bw, beat_words, total_dur)
    html = build_html({"tr": tr, "subtitles": subtitles, "data": data})
    # ALWAYS inspect Frame 0 Cold Open (`t = 0.35s`) as qa_01!
    qa_times = [
        ("qa_01_frame0_cold_open_ucurve.png", 0.35),
        ("qa_02_under6_alarm_xray.png", tr["t_stress"] + 1.2),
        ("qa_03_9h_xray_heart_twist.png", tr["t_xray"] + 1.3),
        ("qa_04_full_ucurve_finale.png", tr["t_cta"] + 1.6),
    ]
    if args.qa:
        c3d.render_cinema3d_video(html, HTML_PATH, OUT_VIDEO, QA_DIR, qa_times, None, total_dur, qa_only=args.qa)
        return

    chime_events = [
        (0.05, 587.33, 0.72),
        (tr["t_under6"], 392.0, 0.86),
        (tr["t_seven"], 659.25, 0.85),
        (tr["t_eight"], 587.33, 0.72),
        (tr["t_nine"], 440.0, 0.86),
        (tr["t_cta"], 698.46, 0.82),
    ]
    audio = c3d.synthesize_cinema_mix(
        voice_stereo, chime_events=chime_events, shatter_times=[tr["t_xray"]], bpm=118.0
    )
    c3d.render_cinema3d_video(html, HTML_PATH, OUT_VIDEO, QA_DIR, qa_times, audio, total_dur, workers=args.workers)


if __name__ == "__main__":
    main()
