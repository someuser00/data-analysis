#!/usr/bin/env python3
"""
MovingData Cinema3D Studio v4 — ep42: BODY TEST #10 — The 10-Meter Walking Speed Survival Race Sim.

Character-Driven Storytelling Arc:
  - Illuminated 10-meter urban crosswalk track with 5 parallel lanes and 5 articulated
    3D walker sims walking side-by-side at their EXACT real physical speeds:
    0.4 m/s (crimson hunched shuffle, 19% 10-yr survival) -> 0.6 m/s (36%) ->
    0.8 m/s (56%) -> 1.0 m/s (cyan target, 74%) -> 1.4 m/s (emerald brisk walker, 87% men / 91% women)!
  - Watch the brisk emerald walker cruise effortlessly across the 10-meter crosswalk finish
    arch in 7.1 seconds while the 0.4 m/s shuffler barely reaches 3 meters!
  - Finale: Rising glowing 10-year survival pillars behind each walker's finish lane!

Verified primary source:
  Studenski et al., JAMA 2011 (n=34,485 across 9 cohorts, ages 65+)
  experiments/data/walking_speed_jama.csv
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

DATA_CSV = ROOT / "experiments" / "data" / "walking_speed_jama.csv"
OUT_VIDEO = ROOT / "output" / "exp_walking_speed_3d_v1.mp4"
HTML_PATH = ROOT / "output" / "exp_walking_speed_3d_canvas.html"
QA_DIR = ROOT / "output" / "qa_ep42_walking_speed_3d"
TTS_CACHE = ROOT / "output" / "_tts_ep42_walking_3d"

NARRATION_BEATS = [
    "Your walking speed predicts ten-year survival odds.",
    "A JAMA study pooled thirty-four thousand older adults and timed their everyday ten-meter street-crossing pace.",
    "At a slow zero-point-four meter-per-second shuffle, ten-year survival at age seventy-five was just nineteen percent for men.",
    "Hit one meter per second — about two miles an hour — and survival jumped all the way to seventy-four percent.",
    "Brisk walkers above one point four meters per second hit eighty-seven percent in men and ninety-one in women.",
    "Best of all, every tiny speedup of point one meter per second trimmed mortality risk by twelve percent.",
    "Time ten meters at normal pace and drop your seconds below. Save this and follow for more Body Tests.",
]
BEAT_GAPS = [0.26, 0.28, 0.28, 0.30, 0.30, 0.28]

NUM_ALIASES = {
    "nineteen": ("nineteen", "19"),
    "seventy-four": ("seventy-four", "74"),
    "eighty-seven": ("eighty-seven", "87", "brisk"),
    "twelve": ("twelve", "12"),
}


def load_walking_dataset() -> dict[str, dict]:
    assert DATA_CSV.exists(), f"Missing verified CSV: {DATA_CSV}"
    rows: dict[str, dict] = {}
    with DATA_CSV.open("r", encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f):
            rows[row["tier_key"].strip()] = {
                "label": row["label"].strip(),
                "speed_ms": float(row["speed_ms"]),
                "surv10_men_pct": int(row["surv10_men_pct"]),
                "surv10_women_pct": int(row["surv10_women_pct"]),
            }
    assert rows["shuffle"]["surv10_men_pct"] == 19
    assert rows["target"]["surv10_men_pct"] == 74
    assert rows["brisk"]["surv10_men_pct"] == 87 and rows["brisk"]["surv10_women_pct"] == 91
    return rows


def build_triggers(bw: list[tuple[float, float]], beat_words: list[list[dict]], total_dur: float) -> dict:
    b0, b1, b2, b3, b4, b5, b6 = beat_words
    tr = {
        "t_jama": bw[1][0],
        "t_slow": bw[2][0],
        "t_target": bw[3][0],
        "t_brisk": bw[4][0],
        "t_boost": bw[5][0],
        "t_cta": bw[6][0],
        "t_follow": c3d.word_time(b6, ("follow", "body"), bw[6][1] - 1.6, min_t=bw[6][0] + 1.0),
        "total_dur": total_dur,
    }
    print(f"[walk3d-v4] Total duration = {total_dur:.2f}s | Final hold after t_follow = {total_dur - tr['t_follow']:.2f}s")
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
    coneLeft: 0xff3b5c,
    coneRight: 0x22c55e,
  }});
  const {{ ctx, renderer, scene, camera }} = studio;

  const keyL = new THREE.DirectionalLight(0xfff5e4, 1.35); keyL.position.set(8, 20, 14);
  const ambL = new THREE.AmbientLight(0x334155, 0.85);
  scene.add(keyL, ambL);

  const roadMat = C.makeCinemaMetalShader({{ color: 0x0c1426, metalness: 0.72, roughness: 0.34, rimLeft: 0xff3b5c, rimRight: 0x22c55e }});
  const floor = new THREE.Mesh(new THREE.CircleGeometry(32, 48), roadMat);
  floor.rotation.x = -Math.PI * 0.5;
  floor.position.y = -0.05;
  scene.add(floor);

  // Illuminated 10-Meter Crosswalk Zebra Stripes (z = +5.0 -> z = -5.0 = 10.0 METERS!)
  const stripeMat = new THREE.MeshBasicMaterial({{ color: 0x334155 }});
  for (let z = 4.5; z >= -4.5; z -= 1.5) {{
    const st = new THREE.Mesh(new THREE.BoxGeometry(9.4, 0.03, 0.55), stripeMat);
    st.position.set(0, 0.01, z);
    scene.add(st);
  }}
  // Glowing 10-Meter Finish Arch at z = -5.0!
  const finishArch = new THREE.Mesh(
    new THREE.TorusGeometry(4.85, 0.14, 12, 48, Math.PI),
    new THREE.MeshBasicMaterial({{ color: 0x22c55e }})
  );
  finishArch.position.set(0, 0.0, -5.0);
  const startLine = new THREE.Mesh(new THREE.BoxGeometry(9.6, 0.05, 0.14), new THREE.MeshBasicMaterial({{ color: 0x38eff0 }}));
  startLine.position.set(0, 0.02, 5.0);
  const finishLine = new THREE.Mesh(new THREE.BoxGeometry(9.6, 0.05, 0.14), new THREE.MeshBasicMaterial({{ color: 0x22c55e }}));
  finishLine.position.set(0, 0.02, -5.0);
  scene.add(finishArch, startLine, finishLine);

  // 5 Parallel Lanes with Articulated 3D Walkers at EXACT Real Physical Speeds!
  const LANES = [
    {{ x: -3.6, spd: 0.4, surv: 19, col: 0xff3b5c, hex: "#FF3B5C", name: "0.4 M/S", sub: "19% 10-YR SURVIVAL" }},
    {{ x: -1.8, spd: 0.6, surv: 36, col: 0xf97316, hex: "#F97316", name: "0.6 M/S", sub: "36% 10-YR SURVIVAL" }},
    {{ x:  0.0, spd: 0.8, surv: 56, col: 0xf5b82e, hex: "#F5B82E", name: "0.8 M/S", sub: "56% 10-YR SURVIVAL" }},
    {{ x:  1.8, spd: 1.0, surv: 74, col: 0x38eff0, hex: "#38EFF0", name: "1.0 M/S", sub: "74% 10-YR SURVIVAL" }},
    {{ x:  3.6, spd: 1.4, surv: 87, col: 0x22c55e, hex: "#22C55E", name: "1.4 M/S", sub: "87% MEN · 91% WOMEN!" }},
  ];

  const walkers = [];
  for (let i = 0; i < LANES.length; i++) {{
    const ln = LANES[i];
    // Glowing lane runner strip
    const laneGlow = new THREE.Mesh(new THREE.BoxGeometry(0.10, 0.04, 10.2), new THREE.MeshBasicMaterial({{ color: ln.col }}));
    laneGlow.position.set(ln.x, 0.02, 0);
    scene.add(laneGlow);

    const rig = C.createSimCharacter({{
      shirtColor: ln.col,
      pantsColor: 0x0f172a,
      skinColor: 0xf1c29b,
      accentColor: ln.col,
      headband: i >= 3,
      longPants: i < 3,
    }});
    rig.root.rotation.y = Math.PI; // Walking toward -Z finish arch!
    scene.add(rig.root);

    // Rising Glowing 10-Year Survival Pillar behind Finish Line (z = -6.8)!
    const bar = new THREE.Mesh(
      new THREE.BoxGeometry(1.18, 1.0, 0.90),
      C.makeCinemaMetalShader({{ color: ln.col, emissive: ln.col, metalness: 0.65, roughness: 0.25 }})
    );
    bar.material.uniforms.uEmissive.value.multiplyScalar(0.24);
    bar.position.set(ln.x, 0.05, -6.8);
    scene.add(bar);

    walkers.push({{ ln, rig, bar, idx: i }});
  }}

  const shardBrisk = C.createShardBurst(scene, new THREE.Vector3(3.6, 1.6, -5.0), 50, [0x22c55e, 0x38eff0, 0xfde047]);

  window.renderFrame = function(t) {{
    const raceT = Math.min(10.0, t * 0.55); // Real relative speed race across the 10-meter crosswalk!
    const isFinishView = t >= tr.t_boost;

    for (const w of walkers) {{
      const dist = Math.min(10.0, raceT * w.ln.spd * 1.42);
      const z = 5.0 - dist;
      w.rig.root.position.set(w.ln.x, 0.02, z);

      if (dist < 9.95) {{
        const fat = C.clamp((1.0 - w.ln.spd) * 1.35, 0, 0.95);
        const stride = C.lerp(0.35, 1.0, (w.ln.spd - 0.4) / 1.0);
        w.rig.root.rotation.y = Math.PI;
        C.poseSimCharacter(w.rig, "walk", t * (2.6 + w.ln.spd * 4.2) + w.idx, {{ stride, fatigue: fat }});
      }} else {{
        // Crossed 10m finish arch -> turn toward camera immediately and celebrate!
        const finT = 10.0 / (0.55 * w.ln.spd * 1.42);
        w.rig.root.rotation.y = C.lerp(Math.PI, 0.0, C.clamp((t - finT) / 0.8, 0, 1));
        C.poseSimCharacter(w.rig, "celebrate", t * 4.5 + w.idx);
      }}

      // Grow 10-Yr Survival Pillar behind each lane!
      const revealT = w.idx === 0 ? tr.t_slow : (w.idx <= 2 ? tr.t_target - 0.8 : (w.idx === 3 ? tr.t_target : tr.t_brisk));
      const uBar = C.easeOutCubic(C.clamp((t - revealT) / 1.4, 0, 1));
      const bh = Math.max(0.08, (w.ln.surv / 100.0) * 7.6 * uBar);
      w.bar.visible = uBar > 0.02;
      w.bar.scale.y = bh;
      w.bar.position.y = bh * 0.5;
    }}
    shardBrisk.update(t, tr.t_brisk);

    // Snappy Camera Choreography (unobstructed front views + 1.05s pans so each lane centers dead-on right on beat!):
    let camPos = new THREE.Vector3();
    let camTgt = new THREE.Vector3();
    const w0z = walkers[0].rig.root.position.z;
    const w3z = walkers[3].rig.root.position.z;
    const w4z = walkers[4].rig.root.position.z;

    if (t < tr.t_target) {{
      // Front-3/4 view of Slow 0.4 m/s Shuffler struggling off the start line!
      const u = C.easeInOutCubic(C.clamp(t / Math.max(0.5, tr.t_target), 0, 1));
      camPos.set(C.lerp(-1.4, -1.8, u), C.lerp(1.9, 1.8, u), w0z - C.lerp(3.2, 3.0, u));
      camTgt.set(-3.6, 1.05, w0z);
    }} else if (t < tr.t_brisk) {{
      // Snappy pan onto Cyan 1.0 m/s Target Walker from +Z side (clean unobstructed view in front of pillars!)
      const u = C.easeInOutCubic(C.clamp((t - tr.t_target) / 1.05, 0, 1));
      camPos.set(C.lerp(-1.8, 0.9, u), C.lerp(1.8, 2.3, u), C.lerp(w0z - 3.0, w3z + 5.0, u));
      camTgt.set(C.lerp(-3.6, 1.8, u), C.lerp(1.05, 1.5, u), C.lerp(w0z, w3z, u));
    }} else if (t < tr.t_boost) {{
      // Snappy pan to Emerald 1.4 m/s Brisk Winner celebrating right under the Finish Arch!
      const u = C.easeInOutCubic(C.clamp((t - tr.t_brisk) / 1.05, 0, 1));
      camPos.set(C.lerp(0.9, 4.4, u), C.lerp(2.3, 2.6, u), C.lerp(w3z + 5.0, 0.6, u));
      camTgt.set(C.lerp(1.8, 3.6, u), C.lerp(1.5, 1.6, u), C.lerp(w3z, -5.0, u));
    }} else {{
      // Epic Full 5-Lane Crosswalk + Rising Survival Pillars Finale fitting ALL 5 lanes cleanly inside 9:16!
      const u = C.easeInOutCubic(C.clamp((t - tr.t_boost) / 1.35, 0, 1));
      camPos.lerpVectors(new THREE.Vector3(4.4, 2.6, 0.6), new THREE.Vector3(0.0, 6.2, 20.8), u);
      camTgt.lerpVectors(new THREE.Vector3(3.6, 1.6, -5.0), new THREE.Vector3(0.0, 3.0, -4.2), u);
    }}
    camera.position.copy(camPos);
    camera.lookAt(camTgt);

    renderer.render(scene, camera);
    C.compositeV3(studio, 0.16, 4);

    const tags = [];
    if (t < tr.t_target) {{
      tags.push({{ pt: C.project3D(new THREE.Vector3(-3.6, 2.15, w0z), camera), title: "0.4 M/S SHUFFLE: 19%", sub: "10-YEAR SURVIVAL AT AGE 75", borderCol: "#FF3B5C", fillCol: "rgba(68, 8, 22, 0.86)" }});
    }} else if (t < tr.t_brisk) {{
      tags.push({{ pt: C.project3D(new THREE.Vector3(1.8, 2.15, w3z), camera), title: "1.0 M/S PACE: 74%", sub: "2.2 MPH STREET-CROSSING TARGET", borderCol: "#38EFF0" }});
    }} else if (t < tr.t_boost) {{
      tags.push({{ pt: C.project3D(new THREE.Vector3(3.6, 2.45, w4z), camera), title: "1.4 M/S BRISK: 87%", sub: "91% IN WOMEN (3.1 MPH!)", borderCol: "#22C55E", fillCol: "rgba(6, 36, 20, 0.88)" }});
    }} else {{
      tags.push({{ pt: C.project3D(new THREE.Vector3(-3.6, 2.2, -6.8), camera), title: "0.4 m/s: 19%", sub: "SHUFFLE", borderCol: "#FF3B5C" }});
      tags.push({{ pt: C.project3D(new THREE.Vector3( 1.8, 6.2, -6.8), camera), title: "1.0 m/s: 74%", sub: "TARGET", borderCol: "#38EFF0" }});
      tags.push({{ pt: C.project3D(new THREE.Vector3( 3.6, 7.2, -6.8), camera), title: "1.4 m/s: 87%", sub: "+0.1 m/s = -12% RISK!", borderCol: "#22C55E", fillCol: "rgba(6, 36, 20, 0.88)" }});
    }}
    C.drawCinemaCallouts(ctx, tags);

    C.drawMinimalCinemaHeader(ctx, {{
      seriesBadge: "BODY TEST #10",
      badgeColor: "#22C55E",
      badgeW: 226,
      liveStat: isFinishView ? "+0.1 m/s = -12% RISK" : (t >= tr.t_brisk ? "1.4 m/s · 87% SURV" : (t >= tr.t_target ? "1.0 m/s · 74% SURV" : "0.4 m/s · 19% SURV")),
      liveStatColor: t >= tr.t_brisk ? "#22C55E" : (t >= tr.t_target ? "#38EFF0" : "#FF3B5C"),
      leftStat: "19% SLOW",
      leftColor: "#FF3B5C",
      rightStat: "87% BRISK",
      rightColor: "#22C55E",
      subhead: "10-METER WALKING SPEED VS 10-YEAR SURVIVAL (JAMA n=34,485)",
    }});
    C.drawCinemaCaptions(
      ctx, t, subs,
      t >= tr.t_brisk ? "#22C55E" : (t >= tr.t_target ? "#38EFF0" : "#FF5C77"),
      t >= tr.t_cta ? "TIME 10 METERS · DROP YOUR SECONDS · FOLLOW!" : null
    );
    C.drawFooter(ctx, "Source: Studenski et al., JAMA 2011 (n=34,485, ages 65+) | @movingdata_k6q");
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

    data = load_walking_dataset()
    voice_stereo, bw, beat_words, subtitles, total_dur = c3d.build_voice_and_subtitles(
        NARRATION_BEATS, BEAT_GAPS, TTS_CACHE
    )
    tr = build_triggers(bw, beat_words, total_dur)
    html = build_html({"tr": tr, "subtitles": subtitles, "data": data})
    qa_times = [
        ("qa_01_04ms_slow_shuffle.png", tr["t_slow"] + 1.5),
        ("qa_02_10ms_target_walk.png", tr["t_target"] + 1.5),
        ("qa_03_14ms_brisk_finish.png", tr["t_brisk"] + 1.8),
        ("qa_04_5lane_survival_finale.png", tr["t_cta"] + 1.4),
    ]
    if args.qa:
        c3d.render_cinema3d_video(html, HTML_PATH, OUT_VIDEO, QA_DIR, qa_times, None, total_dur, qa_only=args.qa)
        return

    chime_events = [
        (tr["t_slow"], 392.0, 0.85),
        (tr["t_target"], 587.33, 0.82),
        (tr["t_brisk"], 659.25, 0.88),
        (tr["t_boost"], 739.99, 0.86),
        (tr["t_cta"], 783.99, 0.84),
    ]
    audio = c3d.synthesize_cinema_mix(
        voice_stereo, chime_events=chime_events, shatter_times=[tr["t_brisk"]], bpm=122.0
    )
    c3d.render_cinema3d_video(html, HTML_PATH, OUT_VIDEO, QA_DIR, qa_times, audio, total_dur, workers=args.workers)


if __name__ == "__main__":
    main()
