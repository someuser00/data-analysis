#!/usr/bin/env python3
"""
MovingData Cinema3D Studio v4 — ep40: YOU vs 8 BILLION #11 — Earth's Language Arena (Total -> Native Flip!).

Character-Driven Storytelling Arc:
  - 5 sculpted rising Speaker Stadium Podiums (Arabic, Spanish, Hindi, Mandarin, English)
    with hundreds of stylized 3D mini-humans standing atop each language podium!
  - Every language podium is built from TWO unmistakably distinct layers:
      * SOLID GOLD BASE = Native (L1) Speakers
      * TRANSLUCENT CYAN TOP = Second-Language (L2) Learners
    with an articulated 3D Presenter Sim striding along the front runway!
  - CLIMAX FLIP: On "Now flip to birth languages!", EVERY translucent cyan L2 learner stack
    SHATTERS & VANISHES in one huge shockwave -> English's #1 skyscraper PLUMMETS to #3
    (390M native) while Mandarin's colossal solid-gold podium (990M) towers undisputed at #1!

Verified primary source:
  Ethnologue 2025/2026 Top Spoken Languages (L1 + L2)
  experiments/data/top_languages_ethnologue.csv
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

DATA_CSV = ROOT / "experiments" / "data" / "top_languages_ethnologue.csv"
OUT_VIDEO = ROOT / "output" / "exp_top_languages_3d_v1.mp4"
HTML_PATH = ROOT / "output" / "exp_top_languages_3d_canvas.html"
QA_DIR = ROOT / "output" / "qa_ep40_top_languages_3d"
TTS_CACHE = ROOT / "output" / "_tts_ep40_languages_3d"

NARRATION_BEATS = [
    "English is number one worldwide, yet third natively.",
    "Standard Arabic opens Earth's global top five with over three hundred thirty-five million total speakers.",
    "Spanish climbs past half a billion and holds second place worldwide in native birth speakers.",
    "Hindi rises past six hundred million across India and the global diaspora.",
    "Mandarin crosses one point one billion, before English tops total speakers near one point five billion.",
    "Now flip to birth languages: second-language learners vanish and Mandarin rules near one billion native — over double English.",
    "How many languages can you hold a conversation in? Drop your number and follow for our 2026 Wrapped tomorrow.",
]
BEAT_GAPS = [0.26, 0.28, 0.28, 0.28, 0.30, 0.30]

NUM_ALIASES = {
    "mandarin": ("mandarin", "billion", "vanish", "flip"),
}


def load_languages_dataset() -> dict[str, dict]:
    assert DATA_CSV.exists(), f"Missing verified CSV: {DATA_CSV}"
    rows: dict[str, dict] = {}
    with DATA_CSV.open("r", encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f):
            rows[row["lang_key"].strip()] = {
                "language": row["language"].strip(),
                "total_m": int(row["total_m"]),
                "native_m": int(row["native_m"]),
                "l2_m": int(row["l2_m"]),
            }
    assert rows["english"]["total_m"] == 1490 and rows["english"]["native_m"] == 390
    assert rows["mandarin"]["total_m"] == 1180 and rows["mandarin"]["native_m"] == 990
    assert rows["spanish"]["native_m"] == 484
    assert rows["hindi"]["total_m"] == 611
    return rows


def build_triggers(bw: list[tuple[float, float]], beat_words: list[list[dict]], total_dur: float) -> dict:
    b0, b1, b2, b3, b4, b5, b6 = beat_words
    tr = {
        "t_ara": bw[1][0],
        "t_spa": bw[2][0],
        "t_hin": bw[3][0],
        "t_man_eng": bw[4][0],
        "t_flip": c3d.word_time(b5, ("vanish", "flip", "mandarin"), bw[5][0] + 1.4, min_t=bw[5][0] + 0.6, aliases=NUM_ALIASES),
        "t_cta": bw[6][0],
        "t_follow": c3d.word_time(b6, ("follow", "wrapped"), bw[6][1] - 1.8, min_t=bw[6][0] + 1.0),
        "total_dur": total_dur,
    }
    print(f"[lang3d-v4] Total duration = {total_dur:.2f}s | Final hold after t_follow = {total_dur - tr['t_follow']:.2f}s")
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
    fogDensity: 0.0085,
    fov: 42,
    coneLeft: 0xf5b82e,
    coneRight: 0x38eff0,
  }});
  const {{ ctx, renderer, scene, camera }} = studio;

  const keyL = new THREE.DirectionalLight(0xfff5e4, 1.35); keyL.position.set(8, 20, 14);
  const ambL = new THREE.AmbientLight(0x334155, 0.85);
  scene.add(keyL, ambL);

  const obsMat = C.makeCinemaMetalShader({{ color: 0x0b1224, metalness: 0.80, roughness: 0.28, rimLeft: 0xf5b82e, rimRight: 0x38eff0 }});
  const floor = new THREE.Mesh(new THREE.CircleGeometry(30, 48), obsMat);
  floor.rotation.x = -Math.PI * 0.5;
  scene.add(floor);

  // 5 Language Podiums: SOLID GOLD = NATIVE (L1) + TRANSLUCENT CYAN = LEARNERS (L2)!
  const H_SCALE = 0.0078; // 1490M -> 11.6 units tall!
  const LANGS = [
    {{ key: "arabic",   name: "ARABIC",   x: -4.4, nat: 274, l2:   61, tot:  335, t: tr.t_ara,     col: 0xf59e0b, hex: "#F59E0B" }},
    {{ key: "spanish",  name: "SPANISH",  x: -2.2, nat: 484, l2:   77, tot:  561, t: tr.t_spa,     col: 0xfacc15, hex: "#FACC15" }},
    {{ key: "hindi",    name: "HINDI",    x:  0.0, nat: 345, l2:  266, tot:  611, t: tr.t_hin,     col: 0x22c55e, hex: "#22C55E" }},
    {{ key: "mandarin", name: "MANDARIN", x:  2.2, nat: 990, l2:  190, tot: 1180, t: tr.t_man_eng, col: 0xff3b5c, hex: "#FF3B5C" }},
    {{ key: "english",  name: "ENGLISH",  x:  4.4, nat: 390, l2: 1100, tot: 1490, t: tr.t_man_eng + 1.8, col: 0x38eff0, hex: "#38EFF0" }},
  ];

  const goldMat = C.makeCinemaMetalShader({{ color: 0xd49c3d, metalness: 0.88, roughness: 0.22, rimLeft: 0xfde047, rimRight: 0xff6b81 }});
  const l2Mat   = C.makeXRayShader({{ color: 0x38eff0, core: 0x062542, opacity: 0.72, power: 1.7 }});

  const podiums = [];
  for (const lg of LANGS) {{
    const g = new THREE.Group();
    g.position.set(lg.x, 0, 0);

    const baseRim = new THREE.Mesh(new THREE.BoxGeometry(1.78, 0.14, 1.58), obsMat);
    baseRim.position.y = 0.07;
    const led = new THREE.Mesh(new THREE.BoxGeometry(1.82, 0.04, 1.62), new THREE.MeshBasicMaterial({{ color: lg.col }}));
    led.position.y = 0.03;

    // Solid Gold Native L1 Core
    const natMesh = new THREE.Mesh(new THREE.BoxGeometry(1.52, 1.0, 1.32), goldMat);
    // Translucent Cyan L2 Learner Crown (SHATTERS on flip!)
    const l2Mesh = new THREE.Mesh(new THREE.BoxGeometry(1.48, 1.0, 1.28), l2Mat);

    // Crowd of 12 stylized mini-humans standing right on top of each podium's summit!
    const crowd = new THREE.Group();
    const bGeo = new THREE.CylinderGeometry(0.065, 0.08, 0.38, 8);
    const hGeo = new THREE.SphereGeometry(0.07, 8, 6);
    const cm = new THREE.MeshPhongMaterial({{ color: lg.col, shininess: 40 }});
    const hm = new THREE.MeshPhongMaterial({{ color: 0xf8fafc, shininess: 30 }});
    for (let k = 0; k < 12; k++) {{
      const cx = ((k % 4) - 1.5) * 0.34;
      const cz = (Math.floor(k / 4) - 1.0) * 0.36;
      const bm = new THREE.Mesh(bGeo, cm); bm.position.set(cx, 0.19, cz);
      const hmsh = new THREE.Mesh(hGeo, hm); hmsh.position.set(cx, 0.46, cz);
      crowd.add(bm, hmsh);
    }}

    g.add(baseRim, led, natMesh, l2Mesh, crowd);
    scene.add(g);
    podiums.push({{ lg, g, natMesh, l2Mesh, crowd }});
  }}

  // Articulated 3D Presenter Sim walking along the front stage pointing up at each rising language crowd!
  const host = C.createSimCharacter({{
    shirtColor: 0x0284c7, pantsColor: 0x0f172a, skinColor: 0xf1c29b, accentColor: 0xf5b82e, headband: false, longPants: true,
  }});
  host.root.position.set(-4.4, 0.0, 2.35);
  scene.add(host.root);

  // Giant Shatter Burst over English's 1.1B L2 Learner Tower when Flip hits!
  const shardEng = C.createShardBurst(scene, new THREE.Vector3(4.4, 7.6, 0.2), 64, [0x38eff0, 0x7dd3fc, 0xffffff, 0xf5b82e]);

  window.renderFrame = function(t) {{
    const isFlipped = t >= tr.t_flip;
    const flipU = isFlipped ? C.easeInOutCubic(C.clamp((t - tr.t_flip) / 0.85, 0, 1)) : 0;

    let actIdx = 0;
    if (t >= tr.t_man_eng + 1.8) actIdx = 4;
    else if (t >= tr.t_man_eng) actIdx = 3;
    else if (t >= tr.t_hin) actIdx = 2;
    else if (t >= tr.t_spa) actIdx = 1;

    // 1. Grow each podium's Native Gold Base + Cyan L2 Learner Crown -> Drop L2 on Flip!
    for (let i = 0; i < podiums.length; i++) {{
      const p = podiums[i];
      const u = C.easeOutCubic(C.clamp((t - p.lg.t) / 1.4, 0, 1));
      const natH = Math.max(0.05, p.lg.nat * H_SCALE * u);
      const l2H  = Math.max(0.01, p.lg.l2  * H_SCALE * u * (1.0 - flipU));

      p.natMesh.visible = u > 0.02;
      p.natMesh.scale.y = natH;
      p.natMesh.position.y = 0.14 + natH * 0.5;

      p.l2Mesh.visible = u > 0.02 && (1.0 - flipU) > 0.03;
      p.l2Mesh.scale.y = l2H;
      p.l2Mesh.position.y = 0.14 + natH + l2H * 0.5;

      p.crowd.visible = u > 0.15;
      p.crowd.position.y = 0.14 + natH + (p.l2Mesh.visible ? l2H : 0) + Math.abs(Math.sin(t * 4.5 + i)) * 0.06;
    }}
    l2Mat.uniforms.uTime.value = t;
    shardEng.update(t, tr.t_flip);

    // 2. Host Sim walks smoothly along front stage & gestures toward active/winning language!
    const targetX = isFlipped ? 2.2 : LANGS[actIdx].x;
    host.root.position.x = C.lerp(-4.4, targetX, C.easeInOutCubic(C.clamp(t / Math.max(0.5, tr.t_flip), 0, 1)));
    if (isFlipped) host.root.position.x = C.lerp(4.4, 2.2, flipU);
    host.root.rotation.y = isFlipped ? -0.35 : 0.25;
    C.poseSimCharacter(host, isFlipped ? "celebrate" : "present", t * 4.2);

    // 3. Camera Choreography: Pan Arabic -> Spanish -> Hindi -> English #1 Skyscraper -> Full 5-Podium FLIP Finale!
    let camPos = new THREE.Vector3();
    let camTgt = new THREE.Vector3();
    if (t < tr.t_man_eng) {{
      const u = C.easeInOutCubic(C.clamp(t / tr.t_man_eng, 0, 1));
      camPos.set(C.lerp(-4.0, 0.0, u), C.lerp(3.2, 4.4, u), C.lerp(12.0, 14.8, u));
      camTgt.set(C.lerp(-3.8, -0.4, u), C.lerp(1.8, 2.8, u), 0);
    }} else if (t < tr.t_flip) {{
      const u = C.easeInOutCubic(C.clamp((t - tr.t_man_eng) / 1.4, 0, 1));
      camPos.set(C.lerp(0.0, 0.4, u), C.lerp(4.4, 7.2, u), C.lerp(14.8, 27.6, u));
      camTgt.set(C.lerp(-0.4, 0.2, u), C.lerp(2.8, 5.4, u), 0);
    }} else {{
      // Epic Full-Arena 5-Podium Flip Reveal cleanly framing Arabic -> English inside 9:16!
      const u = C.easeInOutCubic(C.clamp((t - tr.t_flip) / 1.25, 0, 1));
      camPos.lerpVectors(new THREE.Vector3(0.4, 7.2, 27.6), new THREE.Vector3(0.0, 6.0, 28.4), u);
      camTgt.lerpVectors(new THREE.Vector3(0.2, 5.4, 0), new THREE.Vector3(0.0, 4.2, 0), u);
    }}
    if (t >= tr.t_flip && t < tr.t_flip + 0.38) {{
      const dec = 1 - (t - tr.t_flip) / 0.38;
      camPos.x += Math.sin(t * 90) * 0.24 * dec;
      camPos.y += Math.cos(t * 76) * 0.20 * dec;
    }}
    camera.position.copy(camPos);
    camera.lookAt(camTgt);

    renderer.render(scene, camera);
    C.compositeV3(studio, 0.16, 4);

    const tags = [];
    if (!isFlipped) {{
      const al = LANGS[actIdx];
      const topH = 0.14 + al.tot * H_SCALE + 0.9;
      tags.push({{ pt: C.project3D(new THREE.Vector3(al.x, topH, 0), camera), title: `${{al.name}}: ${{(al.tot >= 1000 ? (al.tot/1000).toFixed(2)+"B" : al.tot+"M")}}`, sub: `TOTAL (${{al.nat}}M NATIVE + ${{al.l2}}M L2)`, borderCol: al.hex }});
    }} else {{
      tags.push({{ pt: C.project3D(new THREE.Vector3(2.2, 0.14 + 990 * H_SCALE + 0.9, 0), camera), title: "#1 MANDARIN: 990M", sub: "OVER 2.5x ENGLISH NATIVE!", borderCol: "#FF3B5C", fillCol: "rgba(68, 8, 22, 0.88)" }});
      tags.push({{ pt: C.project3D(new THREE.Vector3(-2.2, 0.14 + 484 * H_SCALE + 0.9, 0), camera), title: "#2 SPANISH: 484M", sub: "NATIVE BIRTH SPEAKERS", borderCol: "#FACC15" }});
      tags.push({{ pt: C.project3D(new THREE.Vector3(4.4, 0.14 + 390 * H_SCALE + 0.9, 0), camera), title: "#3 ENGLISH: 390M", sub: "DROPS FROM #1 TO #3!", borderCol: "#38EFF0" }});
    }}
    C.drawCinemaCallouts(ctx, tags);

    C.drawMinimalCinemaHeader(ctx, {{
      seriesBadge: "YOU vs 8 BILLION #11",
      badgeColor: "#F5B82E",
      badgeW: 304,
      liveStat: isFlipped ? "NATIVE ONLY: MANDARIN #1" : "TOTAL SPEAKERS: ENGLISH #1",
      liveStatColor: isFlipped ? "#FF3B5C" : "#38EFF0",
      leftStat: isFlipped ? "990M MAN" : "1.49B ENG",
      leftColor: isFlipped ? "#FF3B5C" : "#38EFF0",
      rightStat: isFlipped ? "390M ENG" : "#3 NATIVE",
      rightColor: isFlipped ? "#38EFF0" : "#F5B82E",
      subhead: isFlipped ? "GOLD = NATIVE SPEAKERS (L2 LEARNERS REMOVED!)" : "GOLD = NATIVE (L1) · CYAN = SECOND-LANGUAGE LEARNERS (L2)",
    }});
    C.drawCinemaCaptions(
      ctx, t, subs,
      isFlipped ? "#FF5C77" : "#38EFF0",
      t >= tr.t_cta ? "HOW MANY LANGUAGES DO YOU SPEAK? FOLLOW!" : null
    );
    C.drawFooter(ctx, "Source: Ethnologue 2025/2026 Top Spoken Languages | @movingdata_k6q");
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

    data = load_languages_dataset()
    voice_stereo, bw, beat_words, subtitles, total_dur = c3d.build_voice_and_subtitles(
        NARRATION_BEATS, BEAT_GAPS, TTS_CACHE
    )
    tr = build_triggers(bw, beat_words, total_dur)
    html = build_html({"tr": tr, "subtitles": subtitles, "data": data})
    qa_times = [
        ("qa_01_arabic_spanish_rise.png", tr["t_spa"] + 1.5),
        ("qa_02_english_149b_top.png", tr["t_man_eng"] + 3.0),
        ("qa_03_l2_shatter_flip.png", tr["t_flip"] + 0.6),
        ("qa_04_mandarin_1_finale.png", tr["t_cta"] + 1.4),
    ]
    if args.qa:
        c3d.render_cinema3d_video(html, HTML_PATH, OUT_VIDEO, QA_DIR, qa_times, None, total_dur, qa_only=args.qa)
        return

    chime_events = [
        (tr["t_ara"], 523.25, 0.78),
        (tr["t_spa"], 587.33, 0.80),
        (tr["t_hin"], 659.25, 0.82),
        (tr["t_man_eng"], 739.99, 0.86),
        (tr["t_cta"], 783.99, 0.85),
    ]
    audio = c3d.synthesize_cinema_mix(
        voice_stereo, chime_events=chime_events, shatter_times=[tr["t_flip"]], bpm=122.0
    )
    c3d.render_cinema3d_video(html, HTML_PATH, OUT_VIDEO, QA_DIR, qa_times, audio, total_dur, workers=args.workers)


if __name__ == "__main__":
    main()
