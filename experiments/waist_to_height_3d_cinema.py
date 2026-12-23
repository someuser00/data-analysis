#!/usr/bin/env python3
"""
MovingData Cinema3D Studio v4 — ep39: BODY TEST #9 — The Waist-to-Height 0.5 String Test Sim.

Character-Driven Storytelling Arc:
  - Articulated 3D sim stands on an Apple-Fitness measurement turntable while a glowing
    emerald measuring string stretches head-to-toe (1.0x height), physically folds in HALF
    (0.5x height), and wraps around his waist!
  - As ratio rises (<0.50 -> 0.60 -> 0.70 -> 0.80+), the character's midsection visibly
    expands, the string turns amber -> crimson & SNAPS, and a glowing 20-year Lifespan
    Block Tower beside him physically crumbles away (-4, -14, -20 years)!
  - Twist: Camera X-Ray dissolves his abdomen revealing glowing amber VISCERAL ORGAN FAT
    wrapping around internal organs — even inside normal-weight silhouettes!

Verified primary source:
  Ashwell et al., PLoS One 2014 (UK HALS 20-year follow-up)
  experiments/data/waist_to_height_ashwell.csv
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

DATA_CSV = ROOT / "experiments" / "data" / "waist_to_height_ashwell.csv"
OUT_VIDEO = ROOT / "output" / "exp_waist_to_height_3d_v1.mp4"
HTML_PATH = ROOT / "output" / "exp_waist_to_height_3d_canvas.html"
QA_DIR = ROOT / "output" / "qa_ep39_waist_to_height_3d"
TTS_CACHE = ROOT / "output" / "_tts_ep39_waist_3d"

NARRATION_BEATS = [
    "A piece of string beats your bathroom scale.",
    "A twenty-year UK study tracked waist-to-height ratio against real years of life lost across thousands of adults.",
    "Fold a string matching your height cleanly in half: if it wraps your waist under point five, estimated years lost stay at zero.",
    "Once your ratio hits point six zero, middle-aged men lose around four full years of life.",
    "Push to point seven zero and fourteen years disappear — past point eight, up to twenty years vanish.",
    "Unlike BMI, this five-second string test catches dangerous visceral organ fat even on normal-weight bodies.",
    "Divide your waist by your height and drop your ratio. Save this and follow for Body Test 10.",
]
BEAT_GAPS = [0.26, 0.28, 0.28, 0.30, 0.30, 0.30]

NUM_ALIASES = {
    "fourteen": ("fourteen", "14", "twenty", "20"),
    "visceral": ("visceral", "organ", "bmi"),
}


def load_waist_dataset() -> dict[str, dict]:
    assert DATA_CSV.exists(), f"Missing verified CSV: {DATA_CSV}"
    rows: dict[str, dict] = {}
    with DATA_CSV.open("r", encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f):
            rows[row["tier_key"].strip()] = {
                "label": row["label"].strip(),
                "ratio": float(row["ratio"]),
                "years_lost_men": float(row["years_lost_men"]),
            }
    assert rows["healthy"]["years_lost_men"] == 0.0
    assert abs(rows["elevated"]["years_lost_men"] - 4.2) < 0.1
    assert abs(rows["high"]["years_lost_men"] - 14.0) < 0.1
    assert abs(rows["extreme"]["years_lost_men"] - 20.0) < 0.1
    return rows


def build_triggers(bw: list[tuple[float, float]], beat_words: list[list[dict]], total_dur: float) -> dict:
    b0, b1, b2, b3, b4, b5, b6 = beat_words
    tr = {
        "t_study": bw[1][0],
        "t_half": bw[2][0],
        "t_r60": bw[3][0],
        "t_r70": bw[4][0],
        "t_snap": c3d.word_time(b4, ("twenty", "fourteen", "vanish"), bw[4][0] + 2.2, min_t=bw[4][0] + 1.2, aliases=NUM_ALIASES),
        "t_xray": bw[5][0],
        "t_cta": bw[6][0],
        "t_follow": c3d.word_time(b6, ("follow", "body"), bw[6][1] - 1.6, min_t=bw[6][0] + 1.0),
        "total_dur": total_dur,
    }
    print(f"[waist3d-v4] Total duration = {total_dur:.2f}s | Final hold after t_follow = {total_dur - tr['t_follow']:.2f}s")
    for k, v in tr.items():
        print(f"  {k:12s} = {v:.2f}s")
    assert 35.0 <= total_dur <= 43.0, f"Runtime {total_dur:.2f}s outside 35-43s"
    assert total_dur - tr["t_follow"] <= 3.5, f"Final hold too long"
    return tr


def build_html(sim: dict) -> str:
    three_uri = c3d.THREE_JS_PATH.resolve().as_uri()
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
<script>
{c3d.CINEMA3D_RUNTIME_JS}
</script>
<script>
(() => {{
  const SIM = __SIM_JSON__;
  const tr = SIM.tr;
  const subs = SIM.subtitles;
  const C = window.Cinema3D;

  const studio = C.createCinemaV3("c", {{
    bgHex: 0x050916,
    fogDensity: 0.010,
    fov: 40,
    coneLeft: 0x22c55e,
    coneRight: 0xff3b5c,
  }});
  const {{ ctx, renderer, scene, camera }} = studio;

  const keyL = new THREE.DirectionalLight(0xfff5e4, 1.3); keyL.position.set(6, 16, 10);
  const ambL = new THREE.AmbientLight(0x334155, 0.85);
  scene.add(keyL, ambL);

  const obsMat = C.makeCinemaMetalShader({{ color: 0x0b1324, metalness: 0.80, roughness: 0.28, rimLeft: 0x22c55e, rimRight: 0xff3b5c }});
  const floor = new THREE.Mesh(new THREE.CircleGeometry(24, 48), obsMat);
  floor.rotation.x = -Math.PI * 0.5;
  scene.add(floor);

  // Sculpted Measurement Turntable Platform
  const pad = new THREE.Mesh(new THREE.CylinderGeometry(1.35, 1.48, 0.14, 36), obsMat);
  pad.position.set(-0.55, 0.07, 0);
  const padRing = new THREE.Mesh(new THREE.TorusGeometry(1.40, 0.04, 10, 42), new THREE.MeshBasicMaterial({{ color: 0x22c55e }}));
  padRing.rotation.x = Math.PI * 0.5; padRing.position.set(-0.55, 0.14, 0);
  scene.add(pad, padRing);

  // 1. Articulated 3D Sim Character on Measurement Turntable!
  const hero = C.createSimCharacter({{
    shirtColor: 0x0284c7, pantsColor: 0x0f172a, skinColor: 0xf1c29b, accentColor: 0x22c55e, headband: true, longPants: false,
  }});
  hero.root.position.set(-0.55, 0.14, 0);
  scene.add(hero.root);

  // Glowing Amber Visceral Organ Fat Core tucked INSIDE hero's abdomen (revealed on X-Ray Twist!)
  const visceralGroup = new THREE.Group();
  visceralGroup.position.set(0, 0.20, 0.02);
  visceralGroup.visible = false;
  const vFatMat = C.makeOrganicFoodShader({{ topColor: 0xf59e0b, botColor: 0xd97706, spec: 0.65, rough: 0.22, grain: 0.12 }});
  const vCoreMat = C.makeCardiacOrganShader({{ baseColor: 0x9e1b32, stressColor: 0xff3b5c, rimColor: 0xf59e0b, beatAmp: 0.04 }});
  const vOrgan = new THREE.Mesh(new THREE.SphereGeometry(0.14, 16, 12), vCoreMat);
  vOrgan.scale.set(1.1, 1.25, 0.85);
  visceralGroup.add(vOrgan);
  // Lobulated visceral fat globules wrapping the internal organs!
  for (let k = 0; k < 10; k++) {{
    const ang = (k / 10) * Math.PI * 2;
    const blob = new THREE.Mesh(new THREE.SphereGeometry(0.065, 10, 8), vFatMat);
    blob.position.set(Math.cos(ang) * 0.14, Math.sin(k * 1.7) * 0.08, Math.sin(ang) * 0.11);
    visceralGroup.add(blob);
  }}
  hero.torsoPivot.add(visceralGroup);

  // 2. Physical Glowing Height-to-Waist Measuring String!
  //    (A) Vertical Height String (0 -> 1.88m beside sim) that folds in half!
  const heightStringMat = new THREE.MeshBasicMaterial({{ color: 0x22c55e }});
  const heightString = new THREE.Mesh(new THREE.CylinderGeometry(0.024, 0.024, 1.86, 10), heightStringMat);
  heightString.position.set(-1.35, 1.07, 0.12);
  scene.add(heightString);

  //    (B) Glowing Waist Belt String wrapping dynamically around hero's expanding waist!
  const waistStringMat = new THREE.MeshBasicMaterial({{ color: 0x22c55e }});
  const waistString = new THREE.Mesh(new THREE.TorusGeometry(0.24, 0.028, 10, 42), waistStringMat);
  waistString.rotation.x = Math.PI * 0.5;
  waistString.position.set(-0.55, 1.26, 0.0);
  scene.add(waistString);

  // 3. Physical 20-Year Lifespan Block Column beside Hero (1 block = 1 Year of Life -> CRUMBLES AWAY!)
  const YR_N = 20;
  const yrBlocks = [];
  const yrGeo = new THREE.BoxGeometry(0.68, 0.095, 0.68);
  for (let i = 0; i < YR_N; i++) {{
    const m = new THREE.Mesh(yrGeo, new THREE.MeshPhongMaterial({{ color: 0x22c55e, specular: 0x555555, shininess: 40 }}));
    const ry = 0.14 + i * 0.115;
    m.position.set(1.15, ry, 0.0);
    scene.add(m);
    yrBlocks.push({{ mesh: m, restY: ry, idx: i }});
  }}

  const shardSnap = C.createShardBurst(scene, new THREE.Vector3(-0.55, 1.26, 0.28), 52, [0xff3b5c, 0xf59e0b, 0xfde047]);

  function evalRatio(t) {{
    if (t < tr.t_r60) return 0.46;
    if (t < tr.t_r70) return C.lerp(0.46, 0.60, C.easeInOutCubic(C.clamp((t - tr.t_r60) / 1.8, 0, 1)));
    if (t < tr.t_snap) return C.lerp(0.60, 0.72, C.easeInOutCubic(C.clamp((t - tr.t_r70) / 1.4, 0, 1)));
    if (t < tr.t_xray) return C.lerp(0.72, 0.80, C.easeOutCubic(C.clamp((t - tr.t_snap) / 1.0, 0, 1)));
    return 0.62; // Normal-looking silhouette hiding visceral organ fat on X-Ray twist!
  }}

  function evalYearsLost(r) {{
    if (r <= 0.50) return 0;
    if (r <= 0.60) return C.lerp(0, 4.2, (r - 0.50) / 0.10);
    if (r <= 0.70) return C.lerp(4.2, 14.0, (r - 0.60) / 0.10);
    return C.lerp(14.0, 20.0, C.clamp((r - 0.70) / 0.10, 0, 1));
  }}

  window.renderFrame = function(t) {{
    const ratio = evalRatio(t);
    const yrsLost = evalYearsLost(ratio);
    const xrayU = t >= tr.t_xray ? C.easeInOutCubic(C.clamp((t - tr.t_xray) / 1.1, 0, 1)) : 0;
    const isDanger = ratio >= 0.68;
    const isWarn = ratio >= 0.55;
    const colHex = isDanger ? 0xff3b5c : (isWarn ? 0xf59e0b : 0x22c55e);
    const hexStr = isDanger ? "#FF3B5C" : (isWarn ? "#F59E0B" : "#22C55E");

    // 1. Scale character waist organically with ratio!
    const bellyS = 1.0 + Math.max(0, ratio - 0.46) * 1.48;
    hero.setBellyScale(bellyS);
    C.poseSimCharacter(hero, "stand_measure", t * 3.0, {{ fatigue: C.clamp((ratio - 0.52) * 3.5, 0, 1) }});
    hero.root.rotation.y = Math.sin(t * 0.55) * 0.35;
    hero.setXRay(xrayU, 0xf59e0b);
    hero.accMat.uniforms.uColor.value.setHex(colHex);
    padRing.material.color.setHex(colHex);

    // Visceral Organ Fat X-Ray Reveal!
    visceralGroup.visible = xrayU > 0.10;
    if (visceralGroup.visible) {{
      visceralGroup.scale.setScalar(C.lerp(0.4, 1.32, xrayU));
      vCoreMat.uniforms.uTime.value = t;
      vCoreMat.uniforms.uBeatPhase.value = (t * 1.4) % 1.0;
      vCoreMat.uniforms.uStress.value = 0.85;
    }}

    // 2. Fold Height String in HALF at t_half, then wrap Waist String tightly!
    const foldU = C.easeInOutCubic(C.clamp((t - tr.t_half) / 1.0, 0, 1));
    heightString.scale.y = C.lerp(1.0, 0.5, foldU);
    heightString.position.y = C.lerp(1.07, 0.62, foldU);
    heightStringMat.color.setHex(colHex);

    waistString.visible = t >= tr.t_half + 0.3;
    waistString.scale.set(bellyS * 1.05, bellyS * 0.94, 1.0);
    waistStringMat.color.setHex(colHex);
    shardSnap.update(t, tr.t_snap);

    // 3. 20-Year Lifespan Tower: blocks tumble & vanish from the top as years lost climb!
    const kept = Math.round(20 - yrsLost);
    for (const yb of yrBlocks) {{
      if (yb.idx < kept) {{
        yb.mesh.visible = true;
        yb.mesh.position.set(1.05, yb.restY, 0);
        yb.mesh.rotation.set(0, 0, 0);
        yb.mesh.material.color.setHex(colHex);
      }} else {{
        // Tumble away dramatically!
        const dtDrop = C.clamp((t - tr.t_r60) * 1.4 - (20 - yb.idx) * 0.08, 0, 1.5);
        yb.mesh.visible = dtDrop < 1.2;
        yb.mesh.position.set(1.05 + dtDrop * 1.2, Math.max(0.06, yb.restY - dtDrop * dtDrop * 3.2), dtDrop * 0.6);
        yb.mesh.rotation.set(dtDrop * 3, dtDrop * 2, dtDrop * 2.5);
        yb.mesh.material.color.setHex(0xff3b5c);
      }}
    }}

    // Camera choreography: Full Measurement Studio -> Tight Abdomen X-Ray Zoom -> Pullback Finale!
    let camPos = new THREE.Vector3();
    let camTgt = new THREE.Vector3();
    if (t < tr.t_xray) {{
      camPos.set(0.18 + Math.sin(t * 0.4) * 0.28, 1.62, 6.4);
      camTgt.set(0.05, 1.25, 0.0);
    }} else if (t < tr.t_cta) {{
      const u = C.easeInOutCubic(C.clamp((t - tr.t_xray) / 1.15, 0, 1));
      camPos.lerpVectors(new THREE.Vector3(0.18, 1.62, 6.4), new THREE.Vector3(-0.35, 1.38, 2.25), u);
      camTgt.lerpVectors(new THREE.Vector3(0.05, 1.25, 0.0), new THREE.Vector3(-0.55, 1.25, 0.0), u);
    }} else {{
      const u = C.easeInOutCubic(C.clamp((t - tr.t_cta) / 1.25, 0, 1));
      camPos.lerpVectors(new THREE.Vector3(-0.35, 1.38, 2.25), new THREE.Vector3(0.15, 1.64, 6.5), u);
      camTgt.lerpVectors(new THREE.Vector3(-0.55, 1.25, 0.0), new THREE.Vector3(0.05, 1.25, 0.0), u);
    }}
    camera.position.copy(camPos);
    camera.lookAt(camTgt);

    renderer.render(scene, camera);
    C.compositeV3(studio, 0.16, 4);

    const tags = [];
    if (xrayU > 0.35 && t < tr.t_cta) {{
      tags.push({{ pt: C.project3D(new THREE.Vector3(-0.55, 1.48, 0.25), camera), title: "HIDDEN VISCERAL ORGAN FAT", sub: "CAUGHT EVEN AT NORMAL BMI!", borderCol: "#F59E0B", fillCol: "rgba(56, 28, 6, 0.88)" }});
    }} else {{
      tags.push({{
        pt: C.project3D(new THREE.Vector3(-0.55, 2.15, 0.0), camera),
        title: `WAIST / HEIGHT: ${{ratio.toFixed(2)}}`,
        sub: ratio <= 0.50 ? "UNDER 0.50 · 0 YRS LOST" : `-${{Math.round(yrsLost)}} YRS LIFE EXPECTANCY`,
        borderCol: hexStr,
      }});
      tags.push({{
        pt: C.project3D(new THREE.Vector3(1.15, Math.max(0.6, kept * 0.115 + 0.35), 0.0), camera),
        title: yrsLost < 0.5 ? "20 / 20 YEARS INTACT" : `-${{Math.round(yrsLost)}} YEARS LOST`,
        sub: "20-YR UK HALS STUDY",
        borderCol: hexStr,
      }});
    }}
    C.drawCinemaCallouts(ctx, tags);

    C.drawMinimalCinemaHeader(ctx, {{
      seriesBadge: "BODY TEST #9",
      badgeColor: "#22C55E",
      badgeW: 214,
      liveStat: `RATIO ${{ratio.toFixed(2)}} · -${{Math.round(yrsLost)}} YRS`,
      liveStatColor: hexStr,
      leftStat: "< 0.50",
      leftColor: "#22C55E",
      rightStat: "-20 YRS",
      rightColor: "#FF3B5C",
      subhead: "KEEP YOUR WAIST UNDER HALF YOUR HEIGHT (0.5 STRING TEST)",
    }});
    C.drawCinemaCaptions(
      ctx, t, subs,
      hexStr,
      t >= tr.t_cta ? "DROP YOUR WAIST/HEIGHT RATIO · SAVE · FOLLOW #10" : null
    );
    C.drawFooter(ctx, "Source: Ashwell et al., PLoS One 2014 (UK HALS 20-year follow-up) | @movingdata_k6q");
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

    data = load_waist_dataset()
    voice_stereo, bw, beat_words, subtitles, total_dur = c3d.build_voice_and_subtitles(
        NARRATION_BEATS, BEAT_GAPS, TTS_CACHE
    )
    tr = build_triggers(bw, beat_words, total_dur)
    html = build_html({"tr": tr, "subtitles": subtitles, "data": data})
    qa_times = [
        ("qa_01_healthy_half_string.png", tr["t_half"] + 1.8),
        ("qa_02_ratio_080_20yrs_lost.png", tr["t_snap"] + 1.0),
        ("qa_03_xray_visceral_fat.png", tr["t_xray"] + 1.8),
        ("qa_04_finale_string_test.png", tr["t_cta"] + 1.6),
    ]
    if args.qa:
        c3d.render_cinema3d_video(html, HTML_PATH, OUT_VIDEO, QA_DIR, qa_times, None, total_dur, qa_only=args.qa)
        return

    chime_events = [
        (tr["t_half"], 659.25, 0.80),
        (tr["t_r60"], 523.25, 0.82),
        (tr["t_r70"], 440.0, 0.85),
        (tr["t_xray"], 587.33, 0.86),
        (tr["t_cta"], 698.46, 0.84),
    ]
    audio = c3d.synthesize_cinema_mix(
        voice_stereo, chime_events=chime_events, shatter_times=[tr["t_snap"]], bpm=120.0
    )
    c3d.render_cinema3d_video(html, HTML_PATH, OUT_VIDEO, QA_DIR, qa_times, audio, total_dur, workers=args.workers)


if __name__ == "__main__":
    main()
