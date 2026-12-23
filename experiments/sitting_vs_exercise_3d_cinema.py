#!/usr/bin/env python3
"""
MovingData Cinema3D Studio v4 — ep37: BODY TEST #8 — Sitting 8 Hours vs 60 Min Walk Sim.

Character-Driven Storytelling Arc:
  - 3 physical studio zones side-by-side:
    1. Left: Office Desk Sim slumped typing 8 hours (+59% risk column rising amber/red!).
    2. Center: Sofa & Giant TV Sim slouched 5+ hrs (+93% crimson danger explosion + X-Ray heart warning!).
    3. Right: Brisk Walker Sim striding 60 min/day on an illuminated treadmill track ->
       on the Twist, a glowing emerald shockwave SHATTERS the red +59% desk risk wall down to 1.04x!

Verified primary source:
  Ekelund et al., The Lancet 2016 (n=1,005,791 across 16 cohorts)
  experiments/data/sitting_vs_exercise_lancet.csv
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

DATA_CSV = ROOT / "experiments" / "data" / "sitting_vs_exercise_lancet.csv"
ASSETS_JS = ROOT / "assets" / "models" / "cardiac_cinema_assets.js"
OUT_VIDEO = ROOT / "output" / "exp_sitting_vs_exercise_3d_v1.mp4"
HTML_PATH = ROOT / "output" / "exp_sitting_vs_exercise_3d_canvas.html"
QA_DIR = ROOT / "output" / "qa_ep37_sitting_vs_exercise_3d"
TTS_CACHE = ROOT / "output" / "_tts_ep37_sitting_3d"

NARRATION_BEATS = [
    "Eight hours at a desk does not doom you.",
    "The Lancet tracked over one million working adults across sixteen major global cohorts.",
    "Desk workers sitting eight hours with zero exercise saw mortality risk jump fifty-nine percent.",
    "Even sitting under four hours still carried a twenty-seven percent penalty if you stayed completely inactive.",
    "Add five hours of nightly TV after an inactive day and death risk exploded ninety-three percent.",
    "Here is the twist: sixty minutes of brisk daily walking virtually erased eight hours of desk sitting.",
    "How many active minutes did you log today? Drop your number, save this, and follow for Body Test 9.",
]
BEAT_GAPS = [0.28, 0.30, 0.30, 0.30, 0.32, 0.32]

NUM_ALIASES = {
    "fifty-nine": ("fifty-nine", "fifty", "59"),
    "ninety-three": ("ninety-three", "ninety", "93"),
    "sixty": ("sixty", "60", "twist", "erased"),
}


def load_sitting_dataset() -> dict[str, dict]:
    assert DATA_CSV.exists(), f"Missing verified CSV: {DATA_CSV}"
    rows: dict[str, dict] = {}
    with DATA_CSV.open("r", encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f):
            rows[row["tier_key"].strip()] = {
                "label": row["label"].strip(),
                "hazard_ratio": float(row["hazard_ratio"]),
                "risk_pct": int(row["risk_pct"]),
            }
    assert abs(rows["fit_8h_desk"]["hazard_ratio"] - 1.04) < 0.01
    assert rows["unfit_low_sit"]["risk_pct"] == 27
    assert rows["unfit_8h_desk"]["risk_pct"] == 59
    assert rows["tv_5h_night"]["risk_pct"] == 93
    return rows


def build_triggers(bw: list[tuple[float, float]], beat_words: list[list[dict]], total_dur: float) -> dict:
    b0, b1, b2, b3, b4, b5, b6 = beat_words
    tr = {
        "t_lancet": bw[1][0],
        "t_desk": bw[2][0],
        "t_lowsit": bw[3][0],
        "t_tv": bw[4][0],
        "t_twist": bw[5][0],
        "t_erase": c3d.word_time(b5, ("erased", "virtually", "sixty"), bw[5][0] + 1.8, min_t=bw[5][0] + 1.0, aliases=NUM_ALIASES),
        "t_cta": bw[6][0],
        "t_follow": c3d.word_time(b6, ("follow", "body"), bw[6][1] - 1.7, min_t=bw[6][0] + 1.0),
        "total_dur": total_dur,
    }
    print(f"[sit3d-v4] Total duration = {total_dur:.2f}s | Final hold after t_follow = {total_dur - tr['t_follow']:.2f}s")
    for k, v in tr.items():
        print(f"  {k:12s} = {v:.2f}s")
    assert 35.0 <= total_dur <= 42.5, f"Runtime {total_dur:.2f}s outside 35-42.5s"
    assert total_dur - tr["t_follow"] <= 3.5, f"Final hold too long"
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
    bgHex: 0x050916,
    fogDensity: 0.009,
    fov: 41,
    coneLeft: 0xf59e0b,
    coneRight: 0x22c55e,
  }});
  const {{ ctx, renderer, scene, camera }} = studio;

  const obsMat   = C.makeCinemaMetalShader({{ color: 0x0b1326, metalness: 0.78, roughness: 0.30, rimLeft: 0x38eff0, rimRight: 0xf59e0b }});
  const deskMat  = C.makeOrganicFoodShader({{ topColor: 0x475569, botColor: 0x1e293b, spec: 0.35, rough: 0.50, grain: 0.05 }});
  const sofaMat  = C.makeOrganicFoodShader({{ topColor: 0x3b1e2e, botColor: 0x1f0e18, spec: 0.18, rough: 0.78, grain: 0.06 }});
  const metalMat = C.makeCinemaMetalShader({{ color: 0x94a3b8, metalness: 0.90, roughness: 0.22 }});

  const floor = new THREE.Mesh(new THREE.CircleGeometry(30, 48), obsMat);
  floor.rotation.x = -Math.PI * 0.5;
  scene.add(floor);

  // -------------------------------------------------------------------------
  // ZONE 1 (LEFT x=-3.1): 8-HOUR DESK WORKER SIM + RISING AMBER RISK PILLAR (+59%)
  // -------------------------------------------------------------------------
  const deskZone = new THREE.Group();
  deskZone.position.set(-3.1, 0, 0);
  scene.add(deskZone);
  const deskPad = new THREE.Mesh(new THREE.CylinderGeometry(1.38, 1.44, 0.12, 32), obsMat);
  deskPad.position.y = 0.06;
  const deskRing = new THREE.Mesh(new THREE.TorusGeometry(1.42, 0.045, 8, 36), new THREE.MeshBasicMaterial({{ color: 0xf59e0b }}));
  deskRing.rotation.x = Math.PI * 0.5; deskRing.position.y = 0.12;
  // Desk + Monitor + Chair
  const deskTop = new THREE.Mesh(new THREE.BoxGeometry(1.50, 0.09, 0.82), deskMat); deskTop.position.set(0, 0.86, -0.58);
  const legL = new THREE.Mesh(new THREE.BoxGeometry(0.08, 0.84, 0.72), metalMat); legL.position.set(-0.68, 0.42, -0.58);
  const legR = legL.clone(); legR.position.x = 0.68;
  const monStand = new THREE.Mesh(new THREE.BoxGeometry(0.14, 0.26, 0.12), metalMat); monStand.position.set(0, 1.02, -0.78);
  const monScreen = new THREE.Mesh(new THREE.BoxGeometry(1.02, 0.60, 0.06), new THREE.MeshBasicMaterial({{ color: 0x38bdf8 }})); monScreen.position.set(0, 1.32, -0.75);
  const chairSeat = new THREE.Mesh(new THREE.BoxGeometry(0.62, 0.10, 0.60), deskMat); chairSeat.position.set(0, 0.52, 0.28);
  const chairBack = new THREE.Mesh(new THREE.BoxGeometry(0.60, 0.68, 0.09), deskMat); chairBack.position.set(0, 0.88, 0.56);
  const chairStem = new THREE.Mesh(new THREE.CylinderGeometry(0.06, 0.28, 0.50, 12), metalMat); chairStem.position.set(0, 0.26, 0.28);
  deskZone.add(deskPad, deskRing, deskTop, legL, legR, monStand, monScreen, chairSeat, chairBack, chairStem);

  const deskSim = C.createSimCharacter({{ shirtColor: 0xf59e0b, pantsColor: 0x1e293b, skinColor: 0xf1c29b, accentColor: 0xfde047, headband: false, longPants: true }});
  deskSim.root.position.set(0, 0.08, 0.22);
  deskSim.root.rotation.y = Math.PI;
  deskZone.add(deskSim.root);

  // Rising Amber Risk Tower behind Desk (+59%) -> SHATTERS on Twist!
  const deskRiskBar = new THREE.Mesh(
    new THREE.BoxGeometry(1.02, 1.0, 0.62),
    C.makeCinemaMetalShader({{ color: 0xf59e0b, emissive: 0xd97706, metalness: 0.55, roughness: 0.25 }})
  );
  deskRiskBar.position.set(-3.1, 2.0, -1.55);
  scene.add(deskRiskBar);

  // -------------------------------------------------------------------------
  // ZONE 2 (CENTER x=0.0): 5+ HRS NIGHTLY TV SOFA SIM (+93% CRIMSON EXPLOSION!)
  // -------------------------------------------------------------------------
  const tvZone = new THREE.Group();
  tvZone.position.set(0.0, 0, 0);
  scene.add(tvZone);
  const tvPad = new THREE.Mesh(new THREE.CylinderGeometry(1.38, 1.44, 0.12, 32), obsMat); tvPad.position.y = 0.06;
  const tvRing = new THREE.Mesh(new THREE.TorusGeometry(1.42, 0.045, 8, 36), new THREE.MeshBasicMaterial({{ color: 0xff3b5c }}));
  tvRing.rotation.x = Math.PI * 0.5; tvRing.position.y = 0.12;
  const sofaBase = new THREE.Mesh(new THREE.BoxGeometry(1.55, 0.44, 0.85), sofaMat); sofaBase.position.set(0, 0.28, 0.35);
  const sofaBack = new THREE.Mesh(new THREE.BoxGeometry(1.55, 0.72, 0.22), sofaMat); sofaBack.position.set(0, 0.68, 0.70);
  const tvScreen = new THREE.Mesh(new THREE.BoxGeometry(1.45, 0.86, 0.07), new THREE.MeshBasicMaterial({{ color: 0x6366f1 }})); tvScreen.position.set(0, 1.02, -0.92);
  const tvStand  = new THREE.Mesh(new THREE.BoxGeometry(1.20, 0.44, 0.44), obsMat); tvStand.position.set(0, 0.30, -0.92);
  tvZone.add(tvPad, tvRing, sofaBase, sofaBack, tvScreen, tvStand);

  const tvSim = C.createSimCharacter({{ shirtColor: 0xe11d48, pantsColor: 0x0f172a, skinColor: 0xf1c29b, accentColor: 0xff3b5c, headband: false, longPants: true }});
  tvSim.root.position.set(0, 0.10, 0.28);
  tvSim.root.rotation.y = Math.PI;
  tvZone.add(tvSim.root);

  // Rising Crimson TV Risk Pillar (+93%!)
  const tvRiskBar = new THREE.Mesh(
    new THREE.BoxGeometry(1.02, 1.0, 0.62),
    C.makeCinemaMetalShader({{ color: 0xff3b5c, emissive: 0xbe123c, metalness: 0.55, roughness: 0.25 }})
  );
  tvRiskBar.position.set(0.0, 2.0, -1.55);
  scene.add(tvRiskBar);

  // -------------------------------------------------------------------------
  // ZONE 3 (RIGHT x=+3.1): 60-MIN BRISK WALKER ON ILLUMINATED TREADMILL (1.04x ERASES RISK!)
  // -------------------------------------------------------------------------
  const walkZone = new THREE.Group();
  walkZone.position.set(3.1, 0, 0);
  scene.add(walkZone);
  const walkPad = new THREE.Mesh(new THREE.CylinderGeometry(1.38, 1.44, 0.12, 32), obsMat); walkPad.position.y = 0.06;
  const walkRing = new THREE.Mesh(new THREE.TorusGeometry(1.42, 0.045, 8, 36), new THREE.MeshBasicMaterial({{ color: 0x22c55e }}));
  walkRing.rotation.x = Math.PI * 0.5; walkRing.position.y = 0.12;
  // Sleek 3D Treadmill Deck + Glowing Moving Belt Bars + Console!
  const tmDeck = new THREE.Mesh(new THREE.BoxGeometry(1.22, 0.18, 2.15), obsMat); tmDeck.position.set(0, 0.18, 0.05);
  const tmEdgeL = new THREE.Mesh(new THREE.BoxGeometry(0.08, 0.20, 2.18), new THREE.MeshBasicMaterial({{ color: 0x22c55e }})); tmEdgeL.position.set(-0.62, 0.18, 0.05);
  const tmEdgeR = tmEdgeL.clone(); tmEdgeR.position.x = 0.62;
  const tmPostL = new THREE.Mesh(new THREE.CylinderGeometry(0.045, 0.05, 1.15, 10), metalMat); tmPostL.position.set(-0.54, 0.72, -0.78);
  const tmPostR = tmPostL.clone(); tmPostR.position.x = 0.54;
  const tmConsole = new THREE.Mesh(new THREE.BoxGeometry(1.14, 0.28, 0.34), obsMat); tmConsole.position.set(0, 1.28, -0.80);
  tmConsole.rotation.x = 0.42;
  walkZone.add(walkPad, walkRing, tmDeck, tmEdgeL, tmEdgeR, tmPostL, tmPostR, tmConsole);

  // Moving treadmill belt strips so walking speed reads visibly on Frame 0!
  const beltStrips = [];
  const bsGeo = new THREE.BoxGeometry(1.04, 0.02, 0.12);
  const bsMat = new THREE.MeshBasicMaterial({{ color: 0x4ade80, transparent: true, opacity: 0.75 }});
  for (let k = 0; k < 7; k++) {{
    const m = new THREE.Mesh(bsGeo, bsMat);
    m.position.set(0, 0.28, -0.88 + k * 0.30);
    walkZone.add(m);
    beltStrips.push(m);
  }}

  const walkSim = C.createSimCharacter({{ shirtColor: 0x16a34a, pantsColor: 0x0f172a, skinColor: 0xf1c29b, accentColor: 0x4ade80, headband: true, longPants: false }});
  walkSim.root.position.set(0, 0.28, 0.15);
  walkSim.root.rotation.y = Math.PI;
  walkZone.add(walkSim.root);

  // Emerald shockwave ring expanding from brisk walker on Twist (`t_erase`)!
  const eraseRing = new THREE.Mesh(
    new THREE.TorusGeometry(1.0, 0.08, 10, 48),
    new THREE.MeshBasicMaterial({{ color: 0x22c55e, transparent: true, opacity: 0.0, blending: THREE.AdditiveBlending }})
  );
  eraseRing.rotation.x = Math.PI * 0.5;
  eraseRing.position.set(3.1, 0.35, 0);
  scene.add(eraseRing);

  const shardErase = C.createShardBurst(scene, new THREE.Vector3(-3.1, 2.4, -1.55), 54, [0x22c55e, 0x38eff0, 0xf59e0b, 0xfde047]);
  const breathDesk = C.createBreathAndSweatFX(scene);
  const mouthW = new THREE.Vector3();

  window.renderFrame = function(t) {{
    const isErased = t >= tr.t_erase;
    const isTwist  = t >= tr.t_twist;

    // 1. Pose all 3 characters dynamically!
    const deskFat = C.clamp((t - tr.t_desk) / 2.2, 0.2, 1.0);
    C.poseSimCharacter(deskSim, "sit_desk", t * 6.5, {{ fatigue: deskFat }});
    C.poseSimCharacter(tvSim, "sit_couch", t * 2.2, {{ fatigue: 1.0 }});
    C.poseSimCharacter(walkSim, "walk", t * 8.2, {{ stride: 0.96, fatigue: 0.0 }});

    // Moving treadmill belt bars
    for (let k = 0; k < beltStrips.length; k++) {{
      beltStrips[k].position.z = -0.90 + (((k * 0.30 + t * 1.9) % 2.0) + 2.0) % 2.0;
    }}
    // Flickering TV screen light
    tvScreen.material.color.setHex(Math.floor(t * 4) % 2 === 0 ? 0x6366f1 : 0x38bdf8);

    // 2. Risk Pillars Rise -> Then Emerald Brisk-Walk Shockwave ERASES the Desk Risk Pillar to 1.04x!
    const deskH_raw = t < tr.t_desk ? 0.3 : C.lerp(0.3, 3.5, C.easeOutCubic(C.clamp((t - tr.t_desk) / 2.2, 0, 1)));
    const eraseDrop = isErased ? C.easeOutCubic(C.clamp((t - tr.t_erase) / 0.85, 0, 1)) : 0;
    const deskH = C.lerp(deskH_raw, 0.36, eraseDrop);
    deskRiskBar.scale.y = deskH;
    deskRiskBar.position.y = deskH * 0.5;
    deskRiskBar.material.uniforms.uColor.value.setHex(isErased ? 0x22c55e : 0xf59e0b);
    deskRiskBar.material.uniforms.uEmissive.value.setHex(isErased ? 0x15803d : 0xd97706);

    const tvH = t < tr.t_tv ? 0.2 : C.lerp(0.2, 5.1, C.easeOutCubic(C.clamp((t - tr.t_tv) / 2.0, 0, 1)));
    tvRiskBar.scale.y = tvH;
    tvRiskBar.position.y = tvH * 0.5;

    // Expanding emerald shockwave from brisk walker sweeping across the studio!
    if (isErased && t < tr.t_erase + 1.5) {{
      const u = (t - tr.t_erase) / 1.5;
      eraseRing.scale.setScalar(1.2 + u * 9.5);
      eraseRing.material.opacity = (1.0 - u) * 0.92;
    }} else {{
      eraseRing.material.opacity = 0.0;
    }}
    shardErase.update(t, tr.t_erase);

    deskSim.root.updateMatrixWorld(true);
    deskSim.mouthAnchor.getWorldPosition(mouthW);
    breathDesk.update(t, t >= tr.t_desk && t < tr.t_tv, mouthW, new THREE.Vector3(0, 0, -1), 0.75, false);

    // 3. Snappy Camera Choreography (1.05s pans so TV Couch & Treadmill Walker land dead-center right on beat!):
    let camPos = new THREE.Vector3();
    let camTgt = new THREE.Vector3();
    if (t < tr.t_tv) {{
      const u = C.easeInOutCubic(C.clamp(t / Math.max(0.5, tr.t_tv), 0, 1));
      camPos.set(C.lerp(-1.2, -2.0, u), C.lerp(2.2, 2.8, u), C.lerp(5.2, 6.2, u));
      camTgt.set(-3.1, C.lerp(1.2, 1.7, u), -0.3);
    }} else if (t < tr.t_twist) {{
      const u = C.easeInOutCubic(C.clamp((t - tr.t_tv) / 1.05, 0, 1));
      camPos.set(C.lerp(-2.0, 1.3, u), C.lerp(2.8, 3.2, u), C.lerp(6.2, 7.6, u));
      camTgt.set(C.lerp(-3.1, 0.0, u), C.lerp(1.7, 2.1, u), -0.35);
    }} else if (t < tr.t_erase + 0.4) {{
      const u = C.easeInOutCubic(C.clamp((t - tr.t_twist) / 1.05, 0, 1));
      camPos.set(C.lerp(1.3, 5.2, u), C.lerp(3.2, 2.2, u), C.lerp(7.6, 5.2, u));
      camTgt.set(C.lerp(0.0, 3.1, u), C.lerp(2.1, 1.25, u), 0.0);
    }} else {{
      // Epic 3-Zone Pullback fitting ALL 3 Zones cleanly side-by-side inside 9:16!
      const u = C.easeInOutCubic(C.clamp((t - (tr.t_erase + 0.4)) / 1.45, 0, 1));
      camPos.lerpVectors(new THREE.Vector3(5.2, 2.2, 5.2), new THREE.Vector3(0.0, 4.6, 23.2), u);
      camTgt.lerpVectors(new THREE.Vector3(3.1, 1.25, 0.0), new THREE.Vector3(0.0, 2.1, -0.3), u);
    }}
    camera.position.copy(camPos);
    camera.lookAt(camTgt);

    renderer.render(scene, camera);
    C.compositeV3(studio, 0.16, 4);

    // Callouts
    const tags = [];
    if (t < tr.t_tv) {{
      tags.push({{ pt: C.project3D(new THREE.Vector3(-3.1, deskH + 0.6, -1.4), camera), title: t >= tr.t_lowsit ? "INACTIVE + <4H SIT: +27%" : "8H DESK + 0 EXERCISE: +59%", sub: "LANCET (n = 1,005,791 ADULTS)", borderCol: "#F59E0B" }});
    }} else if (t < tr.t_twist) {{
      tags.push({{ pt: C.project3D(new THREE.Vector3(0.0, tvH + 0.6, -1.4), camera), title: "5H+ NIGHTLY TV: +93% RISK", sub: "INACTIVE + COUCH DANGER SPIKE", borderCol: "#FF3B5C", fillCol: "rgba(68, 8, 22, 0.88)" }});
    }} else if (t < tr.t_cta) {{
      tags.push({{ pt: C.project3D(new THREE.Vector3(3.1, 2.45, 0.0), camera), title: "60 MIN BRISK WALK / DAY", sub: "ERASES 8H DESK RISK TO 1.04x!", borderCol: "#22C55E", fillCol: "rgba(6, 36, 20, 0.88)" }});
    }} else {{
      tags.push({{ pt: C.project3D(new THREE.Vector3(-3.1, 2.1, -0.8), camera), title: "8H DESK + 60m WALK", sub: "1.04x (RISK ERASED!)", borderCol: "#22C55E" }});
      tags.push({{ pt: C.project3D(new THREE.Vector3( 0.0, tvH + 0.5, -1.5), camera), title: "5H+ TV INACTIVE", sub: "+93% DEATH RISK", borderCol: "#FF3B5C" }});
    }}
    C.drawCinemaCallouts(ctx, tags);

    C.drawMinimalCinemaHeader(ctx, {{
      seriesBadge: "BODY TEST #8",
      badgeColor: "#22C55E",
      badgeW: 214,
      liveStat: isErased ? "60m WALK · 1.04x" : (t >= tr.t_tv ? "5H+ TV · +93% RISK" : "8H DESK · +59% RISK"),
      liveStatColor: isErased ? "#22C55E" : (t >= tr.t_tv ? "#FF3B5C" : "#F59E0B"),
      leftStat: "8 HRS SIT",
      leftColor: "#F59E0B",
      rightStat: isErased ? "60M ERASES" : "+93% RISK",
      rightColor: isErased ? "#22C55E" : "#FF3B5C",
      subhead: "CAN 60 MINUTES OF BRISK WALKING UNDO 8 HOURS AT A DESK?",
    }});
    C.drawCinemaCaptions(
      ctx, t, subs,
      isErased ? "#22C55E" : (t >= tr.t_tv ? "#FF5C77" : "#F59E0B"),
      t >= tr.t_cta ? "DROP YOUR ACTIVE MIN TODAY · FOLLOW #9" : null
    );
    C.drawFooter(ctx, "Source: Ekelund et al., The Lancet 2016 (n=1,005,791) | @movingdata_k6q");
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

    data = load_sitting_dataset()
    voice_stereo, bw, beat_words, subtitles, total_dur = c3d.build_voice_and_subtitles(
        NARRATION_BEATS, BEAT_GAPS, TTS_CACHE
    )
    tr = build_triggers(bw, beat_words, total_dur)
    html = build_html({"tr": tr, "subtitles": subtitles, "data": data})
    qa_times = [
        ("qa_01_desk_slump_59pct.png", tr["t_desk"] + 1.8),
        ("qa_02_tv_couch_93pct.png", tr["t_tv"] + 2.0),
        ("qa_03_brisk_walk_60m.png", tr["t_twist"] + 1.2),
        ("qa_04_risk_erased_pullback.png", tr["t_cta"] + 1.6),
    ]
    if args.qa:
        c3d.render_cinema3d_video(html, HTML_PATH, OUT_VIDEO, QA_DIR, qa_times, None, total_dur, qa_only=args.qa)
        return

    chime_events = [
        (tr["t_desk"], 440.0, 0.84),
        (tr["t_lowsit"], 493.88, 0.78),
        (tr["t_tv"], 349.23, 0.90),
        (tr["t_twist"], 659.25, 0.88),
        (tr["t_cta"], 783.99, 0.85),
    ]
    audio = c3d.synthesize_cinema_mix(
        voice_stereo, chime_events=chime_events, shatter_times=[tr["t_erase"]], bpm=122.0
    )
    c3d.render_cinema3d_video(html, HTML_PATH, OUT_VIDEO, QA_DIR, qa_times, audio, total_dur, workers=args.workers)


if __name__ == "__main__":
    main()
