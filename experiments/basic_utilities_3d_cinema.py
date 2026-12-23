#!/usr/bin/env python3
"""
MovingData Cinema3D Studio v4 — ep38: YOU vs 8 BILLION #10 — 100-Human Modern Home Gauntlet.

Character-Driven Storytelling Arc:
  - Hero articulated 3D sim ("YOU") walks straight through 4 illuminated Modern Home
    Utility Portals (Electricity 92% -> Clean Cooking 74% -> Safe Tap Water 73% ->
    Safe Sanitation 57%) accompanied by a crowd of 100 stylized 3D human figures!
  - At every portal, the exact fraction of humanity lacking that utility dims to dark
    shadow & drops away (100 -> 92 -> 74 -> 73 -> 57) until nearly HALF the runway is
    dark and only 57 glowing humans remain standing with YOU at the finish podium!

Verified primary source:
  WHO/UNICEF JMP & World Bank Tracking SDG7 (~8.2B global population)
  experiments/data/basic_utilities_who_wb.csv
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

DATA_CSV = ROOT / "experiments" / "data" / "basic_utilities_who_wb.csv"
OUT_VIDEO = ROOT / "output" / "exp_basic_utilities_3d_v1.mp4"
HTML_PATH = ROOT / "output" / "exp_basic_utilities_3d_canvas.html"
QA_DIR = ROOT / "output" / "qa_ep38_basic_utilities_3d"
TTS_CACHE = ROOT / "output" / "_tts_ep38_utilities_3d"

NARRATION_BEATS = [
    "Flipping a light switch beats millions of humans.",
    "Watch one hundred humans walk four home utility gates: ninety-two percent have electricity, leaving nearly seven hundred million off-grid.",
    "Filter for clean cooking stoves and two billion people drop away, leaving seventy-four percent.",
    "Check safely managed drinking water at home and over two billion fail, shrinking us to seventy-three percent.",
    "Add safe sanitation and only fifty-seven percent of humanity clears all four basic home utilities.",
    "Over three billion humans still lack what a modern kitchen and bathroom provide silently every day.",
    "Comment four of four if you passed all four. Save this reality check and follow for part 11 tomorrow.",
]
BEAT_GAPS = [0.26, 0.28, 0.28, 0.28, 0.30, 0.28]

NUM_ALIASES = {
    "ninety-two": ("ninety-two", "ninety", "92"),
    "seventy-four": ("seventy-four", "74"),
    "fifty-seven": ("fifty-seven", "fifty", "57"),
}


def load_utilities_dataset() -> dict[str, dict]:
    assert DATA_CSV.exists(), f"Missing verified CSV: {DATA_CSV}"
    rows: dict[str, dict] = {}
    with DATA_CSV.open("r", encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f):
            rows[row["stage_key"].strip()] = {
                "label": row["label"].strip(),
                "pass_pct": float(row["pass_pct"]),
                "lack_millions": int(row["lack_millions"]),
            }
    assert abs(rows["power"]["pass_pct"] - 92.0) < 0.1
    assert abs(rows["cooking"]["pass_pct"] - 74.0) < 0.1
    assert abs(rows["water"]["pass_pct"] - 73.0) < 0.1
    assert abs(rows["sanitation"]["pass_pct"] - 57.0) < 0.1
    return rows


def build_triggers(bw: list[tuple[float, float]], beat_words: list[list[dict]], total_dur: float) -> dict:
    b0, b1, b2, b3, b4, b5, b6 = beat_words
    tr = {
        "t_power": bw[1][0],
        "t_cook": bw[2][0],
        "t_water": bw[3][0],
        "t_san": bw[4][0],
        "t_twist": bw[5][0],
        "t_cta": bw[6][0],
        "t_follow": c3d.word_time(b6, ("follow", "part"), bw[6][1] - 1.6, min_t=bw[6][0] + 1.0),
        "total_dur": total_dur,
    }
    print(f"[util3d-v4] Total duration = {total_dur:.2f}s | Final hold after t_follow = {total_dur - tr['t_follow']:.2f}s")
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
    fogDensity: 0.008,
    fov: 42,
    coneLeft: 0x38eff0,
    coneRight: 0xff3b5c,
  }});
  const {{ ctx, renderer, scene, camera }} = studio;

  const keyL = new THREE.DirectionalLight(0xfff5e4, 1.3); keyL.position.set(6, 20, 12);
  const ambL = new THREE.AmbientLight(0x334155, 0.85);
  scene.add(keyL, ambL);

  const obsMat = C.makeCinemaMetalShader({{ color: 0x0b1224, metalness: 0.78, roughness: 0.30, rimLeft: 0x38eff0, rimRight: 0xf59e0b }});
  const runway = new THREE.Mesh(new THREE.BoxGeometry(10.5, 0.24, 34.0), obsMat);
  runway.position.set(0, -0.12, -5.0);
  scene.add(runway);

  // 4 Glowing Modern Home Utility Checkpoint Gates along -Z!
  const GATES = [
    {{ z:  4.0, pct: 92, col: 0x38eff0, hex: "#38EFF0", title: "1. ELECTRICITY: 92%",      sub: "685M STILL OFF-GRID",         t: tr.t_power }},
    {{ z: -1.5, pct: 74, col: 0x22c55e, hex: "#22C55E", title: "2. CLEAN COOKING: 74%",    sub: "2.1B STILL BURN WOOD/COAL",   t: tr.t_cook }},
    {{ z: -7.0, pct: 73, col: 0xf5b82e, hex: "#F5B82E", title: "3. SAFE TAP WATER: 73%",   sub: "2.2B LACK SAFE WATER",        t: tr.t_water }},
    {{ z:-12.5, pct: 57, col: 0xff3b5c, hex: "#FF3B5C", title: "4. ALL 4 UTILITIES: 57%",  sub: "3.5B LACK SAFE SANITATION!",  t: tr.t_san }},
  ];
  for (const g of GATES) {{
    const arch = new THREE.Mesh(
      new THREE.TorusGeometry(4.9, 0.14, 12, 48, Math.PI),
      new THREE.MeshBasicMaterial({{ color: g.col }})
    );
    arch.position.set(0, 0.0, g.z);
    const bar = new THREE.Mesh(new THREE.BoxGeometry(10.2, 0.06, 0.14), new THREE.MeshBasicMaterial({{ color: g.col }}));
    bar.position.set(0, 0.02, g.z);
    scene.add(arch, bar);
  }}

  // -------------------------------------------------------------------------
  // 1. Hero Articulated 3D Sim ("YOU") Walking Cleanly Through All 4 Home Gates!
  // -------------------------------------------------------------------------
  const hero = C.createSimCharacter({{
    shirtColor: 0x0284c7, pantsColor: 0x0f172a, skinColor: 0xf1c29b, accentColor: 0x38eff0, headband: false, longPants: true,
  }});
  hero.root.rotation.y = Math.PI; // Walking along -Z!
  scene.add(hero.root);

  // -------------------------------------------------------------------------
  // 2. 100 Stylized 3D Mini-Humans (2 InstancedMeshes = Bodies + Heads!)
  //    Arranged in a 10x10 cohort marching WITH Hero -> 43 drop into shadow!
  // -------------------------------------------------------------------------
  const N_HUM = 100;
  const bodyGeo = new THREE.CylinderGeometry(0.11, 0.14, 0.62, 10);
  const headGeo = new THREE.SphereGeometry(0.115, 10, 8);
  const crowdMat = new THREE.MeshPhongMaterial({{ color: 0xffffff, specular: 0x333333, shininess: 32 }});
  const bodies = new THREE.InstancedMesh(bodyGeo, crowdMat, N_HUM);
  const heads  = new THREE.InstancedMesh(headGeo, crowdMat, N_HUM);
  const dummy = new THREE.Object3D();
  const cCol = new THREE.Color();

  // Deterministic drop-out ranks (0..56 survive all 4, 57..72 drop at San, 73 drops at Water, 74..91 drop at Cook, 92..99 drop at Power!)
  const humMeta = [];
  for (let i = 0; i < N_HUM; i++) {{
    const col = i % 10;
    const row = Math.floor(i / 10);
    // Leave clean center aisle open for Hero!
    let gx = (col - 4.5) * 0.88;
    if (Math.abs(gx) < 0.72) gx += gx >= 0 ? 0.55 : -0.55;
    const gzOff = (row - 4.5) * 0.72;
    // Shuffle dropout rank cleanly across grid so dropouts visibly thin the whole crowd!
    const rank = (i * 37 + 13) % 100;
    humMeta.push({{ gx, gzOff, rank }});
  }}
  scene.add(bodies, heads);

  const shardSan = C.createShardBurst(scene, new THREE.Vector3(0, 2.2, -12.5), 54, [0xff3b5c, 0xf5b82e, 0x38eff0]);

  function evalHeroZ(t) {{
    if (t < tr.t_power) return C.lerp(7.5, 4.4, C.clamp(t / tr.t_power, 0, 1));
    if (t < tr.t_cook)  return C.lerp(4.4, -1.0, C.clamp((t - tr.t_power) / (tr.t_cook - tr.t_power), 0, 1));
    if (t < tr.t_water) return C.lerp(-1.0, -6.5, C.clamp((t - tr.t_cook) / (tr.t_water - tr.t_cook), 0, 1));
    if (t < tr.t_san)   return C.lerp(-6.5, -12.0, C.clamp((t - tr.t_water) / (tr.t_san - tr.t_water), 0, 1));
    return C.lerp(-12.0, -15.2, C.easeOutCubic(C.clamp((t - tr.t_san) / 2.2, 0, 1)));
  }}

  window.renderFrame = function(t) {{
    const hz = evalHeroZ(t);
    let surviveTarget = 100;
    let actCol = 0x38eff0;
    let actHex = "#38EFF0";
    if (t >= tr.t_san) {{ surviveTarget = 57; actCol = 0xff3b5c; actHex = "#FF3B5C"; }}
    else if (t >= tr.t_water) {{ surviveTarget = 73; actCol = 0xf5b82e; actHex = "#F5B82E"; }}
    else if (t >= tr.t_cook)  {{ surviveTarget = 74; actCol = 0x22c55e; actHex = "#22C55E"; }}
    else if (t >= tr.t_power) {{ surviveTarget = 92; actCol = 0x38eff0; actHex = "#38EFF0"; }}

    const atFinish = t >= tr.t_san + 2.0;
    hero.root.position.set(0, 0.0, hz);
    if (!atFinish) {{
      hero.root.rotation.y = Math.PI;
      C.poseSimCharacter(hero, "walk", t * 6.8, {{ stride: 0.80 }});
    }} else {{
      // Turns back around to face camera & look out over the 57 surviving humans!
      const turnU = C.easeInOutCubic(C.clamp((t - (tr.t_san + 2.0)) / 1.0, 0, 1));
      hero.root.rotation.y = C.lerp(Math.PI, 0.0, turnU);
      C.poseSimCharacter(hero, "present", t * 3.2);
    }}
    hero.accMat.uniforms.uColor.value.setHex(actCol);

    // Update 100 Mini-Humans: Survivors march brightly forward; Dropouts sink & dim into dark silhouettes!
    for (let i = 0; i < N_HUM; i++) {{
      const hm = humMeta[i];
      const alive = hm.rank < surviveTarget;
      const dropY = alive ? 0.0 : -0.32;
      const bob = alive && !atFinish ? Math.abs(Math.sin(t * 6.8 + i)) * 0.06 : 0.0;
      const mz = alive ? (hz + 1.8 + hm.gzOff) : (hz + 3.4 + hm.gzOff);

      dummy.position.set(hm.gx, 0.34 + dropY + bob, mz);
      dummy.scale.set(alive ? 1.0 : 0.72, alive ? 1.0 : 0.55, alive ? 1.0 : 0.72);
      dummy.updateMatrix();
      bodies.setMatrixAt(i, dummy.matrix);

      dummy.position.set(hm.gx, 0.78 + dropY + bob, mz);
      dummy.scale.setScalar(alive ? 1.0 : 0.72);
      dummy.updateMatrix();
      heads.setMatrixAt(i, dummy.matrix);

      cCol.setHex(alive ? actCol : 0x1e293b);
      bodies.setColorAt(i, cCol);
      heads.setColorAt(i, alive ? new THREE.Color(0xf8fafc) : cCol);
    }}
    bodies.instanceMatrix.needsUpdate = true;
    heads.instanceMatrix.needsUpdate = true;
    bodies.instanceColor.needsUpdate = true;
    heads.instanceColor.needsUpdate = true;
    shardSan.update(t, tr.t_san);

    // Camera glides smoothly ahead of Hero & cranes high at Finale to reveal the 57 vs 43 human grid!
    let camPos = new THREE.Vector3();
    let camTgt = new THREE.Vector3();
    if (t < tr.t_twist) {{
      camPos.set(C.lerp(3.2, -3.4, C.clamp(t / tr.t_twist, 0, 1)), 4.6, hz + 7.6);
      camTgt.set(0, 1.1, hz - 1.2);
    }} else {{
      const u = C.easeInOutCubic(C.clamp((t - tr.t_twist) / 2.2, 0, 1));
      camPos.lerpVectors(new THREE.Vector3(-3.4, 4.6, hz + 7.6), new THREE.Vector3(0.0, 9.8, hz + 11.4), u);
      camTgt.lerpVectors(new THREE.Vector3(0, 1.1, hz - 1.2), new THREE.Vector3(0, 0.6, hz + 1.6), u);
    }}
    camera.position.copy(camPos);
    camera.lookAt(camTgt);

    renderer.render(scene, camera);
    C.compositeV3(studio, 0.16, 4);

    // Callouts
    const tags = [];
    let curGate = GATES[0];
    if (t >= tr.t_san) curGate = GATES[3];
    else if (t >= tr.t_water) curGate = GATES[2];
    else if (t >= tr.t_cook) curGate = GATES[1];
    tags.push({{
      pt: C.project3D(new THREE.Vector3(0, 2.25, hz), camera),
      title: curGate.title,
      sub: curGate.sub,
      borderCol: curGate.hex,
      fillCol: t >= tr.t_san ? "rgba(68, 8, 22, 0.88)" : "rgba(5, 10, 24, 0.82)",
    }});
    if (t >= tr.t_twist) {{
      tags.push({{
        pt: C.project3D(new THREE.Vector3(3.4, 0.8, hz + 3.6), camera),
        title: "43 OF 100 DROP OUT",
        sub: "3.5 BILLION LACK ALL 4",
        borderCol: "#94A3B8",
      }});
    }}
    C.drawCinemaCallouts(ctx, tags);

    C.drawMinimalCinemaHeader(ctx, {{
      seriesBadge: "YOU vs 8 BILLION #10",
      badgeColor: "#F5B82E",
      badgeW: 304,
      liveStat: `${{surviveTarget}} / 100 HUMANS`,
      liveStatColor: actHex,
      leftStat: "92% POWER",
      leftColor: "#38EFF0",
      rightStat: "57% ALL 4",
      rightColor: "#FF3B5C",
      subhead: "HOW MANY OF 100 HUMANS PASS ALL 4 BASIC HOME UTILITIES?",
    }});
    C.drawCinemaCaptions(
      ctx, t, subs,
      actHex,
      t >= tr.t_cta ? "COMMENT 4/4 IF YOU PASSED · SAVE · FOLLOW #11" : null
    );
    C.drawFooter(ctx, "Source: WHO/UNICEF JMP & World Bank Tracking SDG7 (~8.2B) | @movingdata_k6q");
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

    data = load_utilities_dataset()
    voice_stereo, bw, beat_words, subtitles, total_dur = c3d.build_voice_and_subtitles(
        NARRATION_BEATS, BEAT_GAPS, TTS_CACHE
    )
    tr = build_triggers(bw, beat_words, total_dur)
    html = build_html({"tr": tr, "subtitles": subtitles, "data": data})
    qa_times = [
        ("qa_01_power_gate_92pct.png", tr["t_power"] + 1.8),
        ("qa_02_cooking_gate_74pct.png", tr["t_cook"] + 1.8),
        ("qa_03_sanitation_57pct_drop.png", tr["t_san"] + 1.8),
        ("qa_04_57_of_100_overhead.png", tr["t_cta"] + 1.6),
    ]
    if args.qa:
        c3d.render_cinema3d_video(html, HTML_PATH, OUT_VIDEO, QA_DIR, qa_times, None, total_dur, qa_only=args.qa)
        return

    chime_events = [
        (tr["t_power"], 587.33, 0.80),
        (tr["t_cook"], 523.25, 0.82),
        (tr["t_water"], 493.88, 0.82),
        (tr["t_san"], 392.0, 0.90),
        (tr["t_cta"], 698.46, 0.84),
    ]
    audio = c3d.synthesize_cinema_mix(
        voice_stereo, chime_events=chime_events, shatter_times=[tr["t_san"]], bpm=120.0
    )
    c3d.render_cinema3d_video(html, HTML_PATH, OUT_VIDEO, QA_DIR, qa_times, audio, total_dur, workers=args.workers)


if __name__ == "__main__":
    main()
