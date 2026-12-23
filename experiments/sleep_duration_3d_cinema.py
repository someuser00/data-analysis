#!/usr/bin/env python3
"""
MovingData Cinema3D Studio v4 — ep35: BODY TEST #7 — The Sleep Duration U-Curve Sim.

Character-Driven Storytelling Arc:
  - 3 studio bedrooms perched right on a giant glowing 3D U-Curve Risk Track:
    1. Left Cliff (<=5h, +48% risk): Alarm blares crimson -> sleeper sim bolts upright
       clutching his head groggily with sweat droplets.
    2. Center Valley (7h, 0% baseline): Calm emerald morning -> sleeper sim jumps up
       stretching happily right at the bottom sweet spot of the U-Curve!
    3. Right Cliff (9h+, +38% twist): Heavy amber oversleep haze -> sleeper sim slumped
       groggily -> camera X-Ray zooms into his chest revealing cardiac warning pulse,
       then pulls back showing the full U-Curve with all 3 bedrooms side-by-side!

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

NARRATION_BEATS = [
    "Sleeping nine hours can look riskier than six.",
    "Researchers pooled nearly half a million adults and uncovered a sharp U-shaped sleep curve.",
    "Sleeping under six hours spiked coronary heart disease risk by nearly fifty percent and left hearts racing under stress.",
    "Right at the bottom of the valley, seven hours hit the lowest death risk across almost every cohort study.",
    "Eight hours stayed steady and safe right near that baseline, keeping your body cleanly out of danger.",
    "Now the twist: regularly sleeping nine hours or more jumped heart risk thirty-eight percent, often masking silent illness.",
    "How many hours did you sleep last night? Drop your number, save this, and follow for Body Test 8.",
]
BEAT_GAPS = [0.30, 0.32, 0.32, 0.34, 0.32, 0.34]

NUM_ALIASES = {
    "fifty": ("fifty", "48", "forty-eight"),
    "seven": ("seven", "7"),
    "eight": ("eight", "8"),
    "thirty-eight": ("thirty-eight", "thirty", "38", "nine"),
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
    t_study = bw[1][0]
    t_under6 = bw[2][0]
    t_seven = bw[3][0]
    t_eight = bw[4][0]
    t_nine = bw[5][0]
    t_xray = c3d.word_time(b5, ("thirty-eight", "masking", "heart"), bw[5][0] + 2.2, min_t=bw[5][0] + 1.4, aliases=NUM_ALIASES)
    t_cta = bw[6][0]
    t_follow = c3d.word_time(b6, ("follow", "body"), bw[6][1] - 1.7, min_t=t_cta + 1.0)
    tr = {
        "t_study": t_study,
        "t_under6": t_under6,
        "t_seven": t_seven,
        "t_eight": t_eight,
        "t_nine": t_nine,
        "t_xray": t_xray,
        "t_cta": t_cta,
        "t_follow": t_follow,
        "total_dur": total_dur,
    }
    print(f"[sleep3d-v4] Total duration = {total_dur:.2f}s | Final hold after t_follow = {total_dur - t_follow:.2f}s")
    for k, v in tr.items():
        print(f"  {k:12s} = {v:.2f}s")
    assert 35.0 <= total_dur <= 42.5, f"Runtime {total_dur:.2f}s outside 35-42.5s"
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
  // 1. Giant Luminous 3D U-Curve Risk Track + 3 Sculpted Studio Bedrooms!
  //    Left Cliff (-5.2, +3.6): <=5h (+48% Crimson)
  //    Center Valley (0.0, 0.0): 7h (0% Emerald Sweet Spot)
  //    Right Cliff (+5.2, +2.85): 9h+ (+38% Amber Twist!)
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
  const tubeGeo = new THREE.TubeGeometry(uCurve, 120, 0.15, 10, false);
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
    const rim = new THREE.Mesh(new THREE.TorusGeometry(1.60, 0.045, 10, 42), new THREE.MeshBasicMaterial({{ color: colHex }}));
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
      new THREE.TorusGeometry(0.26, 0.024, 8, 28),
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

  const zOrbs = [];
  const zGeo = new THREE.SphereGeometry(0.12, 12, 10);
  for (let i = 0; i < 6; i++) {{
    const m = new THREE.Mesh(zGeo, new THREE.MeshBasicMaterial({{ color: 0xfde047, transparent: true, opacity: 0.55 }}));
    scene.add(m);
    zOrbs.push(m);
  }}

  const breathShort = C.createBreathAndSweatFX(scene);
  const shardLong = C.createShardBurst(scene, new THREE.Vector3(3.4, podLong.y + 1.4, 0.2), 48, [0xf59e0b, 0xff3b5c, 0xfde047]);

  const mouthPos = new THREE.Vector3();
  const chestPos = new THREE.Vector3();
  const fwd = new THREE.Vector3(0, 0, 1);

  window.renderFrame = function(t) {{
    const isLong  = t >= tr.t_nine;
    const xrayU   = C.easeInOutCubic(C.clamp((t - tr.t_xray) / 1.1, 0, 1)) * (t < tr.t_cta ? 1.0 : 1.0 - C.easeInOutCubic(C.clamp((t - tr.t_cta) / 1.2, 0, 1)));

    const sitShort = C.easeOutBack(C.clamp((t - 0.5) / 1.2, 0, 1));
    C.poseSimCharacter(simShort, "sleep_bed", t * 4.5, {{ sitUp: sitShort, fatigue: 1.0 }});
    const ringCyc = (t * 2.2) % 1.0;
    podShort.alarmRing.scale.setScalar(0.8 + ringCyc * 2.4);
    podShort.alarmRing.material.opacity = (1.0 - ringCyc) * 0.85;
    podShort.clockBody.position.x = 1.02 + Math.sin(t * 48) * 0.04;

    simShort.root.updateMatrixWorld(true);
    simShort.mouthAnchor.getWorldPosition(mouthPos);
    breathShort.update(t, t < tr.t_seven, mouthPos, fwd, 0.9, false);

    C.poseSimCharacter(simSweet, "celebrate", t * 3.8);

    const sitLong = C.easeOutCubic(C.clamp((t - tr.t_nine) / 1.6, 0.15, 0.88));
    C.poseSimCharacter(simLong, "sleep_bed", t * 2.4, {{ sitUp: sitLong, fatigue: 0.92 }});
    simLong.setXRay(xrayU, 0xf59e0b);
    innerHeart.visible = xrayU > 0.08;
    if (innerHeart.visible) {{
      const bp = (t * 1.95) % 1.0;
      hMat.uniforms.uTime.value = t; hMat.uniforms.uBeatPhase.value = bp; hMat.uniforms.uStress.value = 0.88;
      vMat.uniforms.uTime.value = t; vMat.uniforms.uBeatPhase.value = bp; vMat.uniforms.uStress.value = 0.88;
      innerHeart.scale.setScalar(C.lerp(0.08, 0.165, xrayU));
    }}
    simLong.root.updateMatrixWorld(true);
    simLong.heartSocket.getWorldPosition(chestPos);

    for (let i = 0; i < zOrbs.length; i++) {{
      const cyc = (t * 0.45 + i / zOrbs.length) % 1.0;
      zOrbs[i].position.set(3.4 + Math.sin(cyc * 5 + i) * 0.35, podLong.y + 1.1 + cyc * 2.1, -0.15);
      zOrbs[i].scale.setScalar(0.5 + cyc * 0.9);
      zOrbs[i].material.opacity = Math.sin(cyc * Math.PI) * 0.48;
      zOrbs[i].visible = xrayU < 0.4;
    }}
    shardLong.update(t, tr.t_xray);

    let camPos = new THREE.Vector3();
    let camTgt = new THREE.Vector3();
    if (t < tr.t_under6) {{
      const u = C.easeInOutCubic(C.clamp(t / tr.t_under6, 0, 1));
      camPos.set(C.lerp(-0.8, -2.8, u), C.lerp(4.4, podShort.y + 2.0, u), C.lerp(18.5, 5.2, u));
      camTgt.set(C.lerp(0.0, -3.3, u), C.lerp(2.2, podShort.y + 1.0, u), 0);
    }} else if (t < tr.t_seven) {{
      const u = C.easeInOutCubic(C.clamp((t - tr.t_under6) / Math.max(0.5, tr.t_seven - tr.t_under6), 0, 1));
      camPos.set(C.lerp(-2.8, -2.0, u), podShort.y + 1.9, C.lerp(5.2, 5.5, u));
      camTgt.set(-3.3, podShort.y + 1.0, -0.1);
    }} else if (t < tr.t_nine) {{
      // Swift 1.2s glide straight into the calm 7h emerald bottom valley!
      const u = C.easeInOutCubic(C.clamp((t - tr.t_seven) / 1.35, 0, 1));
      camPos.set(C.lerp(-2.0, 0.5, u), C.lerp(podShort.y + 1.9, 2.2, u), C.lerp(5.5, 6.2, u));
      camTgt.set(C.lerp(-3.3, 0.0, u), C.lerp(podShort.y + 1.0, 1.15, u), 0.3);
    }} else if (t < tr.t_xray) {{
      const u = C.easeInOutCubic(C.clamp((t - tr.t_nine) / Math.max(0.5, tr.t_xray - tr.t_nine), 0, 1));
      camPos.set(C.lerp(0.5, 3.8, u), C.lerp(2.2, podLong.y + 2.0, u), C.lerp(6.2, 5.2, u));
      camTgt.set(C.lerp(0.0, 3.4, u), C.lerp(1.15, podLong.y + 1.0, u), -0.1);
    }} else if (t < tr.t_cta) {{
      const u = C.easeInOutCubic(C.clamp((t - tr.t_xray) / 1.2, 0, 1));
      camPos.lerpVectors(new THREE.Vector3(3.8, podLong.y + 2.0, 5.2), new THREE.Vector3(chestPos.x + 0.3, chestPos.y + 0.15, chestPos.z + 2.05), u);
      camTgt.lerpVectors(new THREE.Vector3(3.4, podLong.y + 1.0, -0.1), chestPos, u);
    }} else {{
      // Epic pullback framing ALL 3 BEDROOMS + THE ENTIRE GLOWING 3D U-CURVE INSIDE 9:16!
      const u = C.easeInOutCubic(C.clamp((t - tr.t_cta) / 1.4, 0, 1));
      camPos.lerpVectors(new THREE.Vector3(chestPos.x + 0.3, chestPos.y + 0.15, chestPos.z + 2.05), new THREE.Vector3(0.0, 4.8, 25.0), u);
      camTgt.lerpVectors(chestPos, new THREE.Vector3(0.0, 2.2, 0.0), u);
    }}
    camera.position.copy(camPos);
    camera.lookAt(camTgt);

    renderer.render(scene, camera);
    C.compositeV3(studio, 0.16, 4);

    const tags = [];
    if (t < tr.t_seven) {{
      const p1 = C.project3D(new THREE.Vector3(-3.4, podShort.y + 2.15, 0), camera);
      tags.push({{ pt: p1, title: "UNDER 6 HOURS: +48% RISK", sub: "CORONARY HEART DISEASE SPIKE", borderCol: "#FF3B5C", fillCol: "rgba(68, 8, 22, 0.86)" }});
    }} else if (t < tr.t_nine) {{
      const p2 = C.project3D(new THREE.Vector3(0.0, 2.25, 0.9), camera);
      tags.push({{ pt: p2, title: t >= tr.t_eight ? "7–8 HOURS: SWEET SPOT" : "7 HOURS: 0% BASELINE", sub: t >= tr.t_eight ? "8 HRS STAYS SAFE (+6%)" : "LOWEST DEATH RISK VALLEY", borderCol: "#22C55E", fillCol: "rgba(6, 36, 20, 0.86)" }});
    }} else if (t < tr.t_cta) {{
      const p3 = C.project3D(chestPos.clone().add(new THREE.Vector3(0, 0.35, 0.1)), camera);
      tags.push({{ pt: p3, title: "9+ HOURS: +38% HEART RISK", sub: "OFTEN MASKS SILENT ILLNESS", borderCol: "#F59E0B", fillCol: "rgba(56, 28, 6, 0.88)" }});
    }} else {{
      tags.push({{ pt: C.project3D(new THREE.Vector3(-3.4, podShort.y + 2.2, 0), camera), title: "<6 HRS: +48%", sub: "HIGH RISK", borderCol: "#FF3B5C" }});
      tags.push({{ pt: C.project3D(new THREE.Vector3( 0.0, 2.3, 0.6), camera), title: "7 HRS: 0% BASE", sub: "OPTIMAL", borderCol: "#22C55E" }});
      tags.push({{ pt: C.project3D(new THREE.Vector3( 3.4, podLong.y + 2.2, 0), camera), title: "9+ HRS: +38%", sub: "SILENT SIGNAL", borderCol: "#F59E0B" }});
    }}
    C.drawCinemaCallouts(ctx, tags);

    C.drawMinimalCinemaHeader(ctx, {{
      seriesBadge: "BODY TEST #7",
      badgeColor: "#22C55E",
      badgeW: 214,
      liveStat: isLong ? "9+ HRS · +38% RISK" : (t >= tr.t_seven ? "7 HRS · 0% BASE" : "<6 HRS · +48% RISK"),
      liveStatColor: isLong ? "#F59E0B" : (t >= tr.t_seven ? "#22C55E" : "#FF3B5C"),
      leftStat: "7 HOURS",
      leftColor: "#22C55E",
      rightStat: "9+ HOURS",
      rightColor: "#F59E0B",
      subhead: "THE SLEEP DURATION U-CURVE (n = 474,684 ADULTS)",
    }});
    C.drawCinemaCaptions(
      ctx, t, subs,
      isLong ? "#F59E0B" : (t >= tr.t_seven ? "#22C55E" : "#FF5C77"),
      t >= tr.t_cta ? "DROP YOUR SLEEP HOURS · SAVE · FOLLOW #8" : null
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
    qa_times = [
        ("qa_01_frame0_under6_alarm.png", tr["t_under6"] + 1.2),
        ("qa_02_7h_emerald_valley.png", tr["t_seven"] + 2.0),
        ("qa_03_9h_xray_heart_twist.png", tr["t_xray"] + 1.4),
        ("qa_04_full_ucurve_finale.png", tr["t_cta"] + 1.6),
    ]
    if args.qa:
        c3d.render_cinema3d_video(html, HTML_PATH, OUT_VIDEO, QA_DIR, qa_times, None, total_dur, qa_only=args.qa)
        return

    chime_events = [
        (tr["t_under6"], 392.0, 0.85),
        (tr["t_seven"], 659.25, 0.85),
        (tr["t_eight"], 587.33, 0.72),
        (tr["t_nine"], 440.0, 0.85),
        (tr["t_cta"], 698.46, 0.82),
    ]
    audio = c3d.synthesize_cinema_mix(
        voice_stereo, chime_events=chime_events, shatter_times=[tr["t_xray"]], bpm=116.0
    )
    c3d.render_cinema3d_video(html, HTML_PATH, OUT_VIDEO, QA_DIR, qa_times, audio, total_dur, workers=args.workers)


if __name__ == "__main__":
    main()
