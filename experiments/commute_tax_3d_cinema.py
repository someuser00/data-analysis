#!/usr/bin/env python3
"""
MovingData Cinema3D Studio v4 — ep36: YOU vs 8 BILLION #9 — The Daily Commute Tax Sim.

Character-Driven Storytelling Arc:
  - 5 illuminated highway lanes (Finland 42m, USA 54m, Mexico 72m, Japan 80m, South Korea 116m)
    with articulated 3D commuter sims driving sleek miniature glowing commuter cars while
    a physical 3D Calendar-Day Block Tower (1 block = 1 FULL 24-HOUR DAY lost per year!)
    stacks sky-high behind each commuter's lane!
  - Climax: South Korea commuter exits bumper-to-bumper crimson gridlock exhausted & huffing
    beside a towering 20-DAY calendar skyscraper, pulling back to compare all 5 nations!

Verified primary source:
  OECD Time Use / Work-Life Index 2025 & US Census ACS
  experiments/data/commute_tax_oecd.csv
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

DATA_CSV = ROOT / "experiments" / "data" / "commute_tax_oecd.csv"
OUT_VIDEO = ROOT / "output" / "exp_commute_tax_3d_v1.mp4"
HTML_PATH = ROOT / "output" / "exp_commute_tax_3d_canvas.html"
QA_DIR = ROOT / "output" / "qa_ep36_commute_tax_3d"
TTS_CACHE = ROOT / "output" / "_tts_ep36_commute_3d"

NARRATION_BEATS = [
    "Your commute silently steals weeks of your life.",
    "OECD time-use surveys measured how many minutes workers burn commuting round-trip every workday.",
    "Finland keeps the daily commute short at just forty-two minutes round-trip — about seven full days a year.",
    "Americans average fifty-four minutes a day, losing over two hundred unpaid hours every year.",
    "Mexico crosses an hour at seventy-two minutes every workday, and Japan climbs all the way to eighty minutes.",
    "Here is the shock: South Korea averages nearly two hours a day — twenty full twenty-four-hour days lost every single year.",
    "What is your daily round-trip commute in minutes? Drop it or zero if remote, and follow for part 10.",
]
BEAT_GAPS = [0.30, 0.30, 0.32, 0.32, 0.32, 0.32]

NUM_ALIASES = {
    "forty-two": ("forty-two", "forty", "42"),
    "fifty-four": ("fifty-four", "fifty", "54"),
    "seventy-two": ("seventy-two", "seventy", "72"),
    "twenty": ("twenty", "20", "korea"),
}


def load_commute_dataset() -> dict[str, dict]:
    assert DATA_CSV.exists(), f"Missing verified CSV: {DATA_CSV}"
    rows: dict[str, dict] = {}
    with DATA_CSV.open("r", encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f):
            rows[row["country_key"].strip()] = {
                "country": row["country"].strip(),
                "code": row["code"].strip(),
                "daily_min": int(row["daily_min"]),
                "hours_per_yr": int(row["hours_per_yr"]),
                "full_days_yr": float(row["full_days_yr"]),
            }
    assert rows["finland"]["daily_min"] == 42
    assert rows["usa"]["daily_min"] == 54
    assert rows["mexico"]["daily_min"] == 72
    assert rows["japan"]["daily_min"] == 80
    assert rows["south_korea"]["daily_min"] == 116
    return rows


def build_triggers(bw: list[tuple[float, float]], beat_words: list[list[dict]], total_dur: float) -> dict:
    b0, b1, b2, b3, b4, b5, b6 = beat_words
    tr = {
        "t_oecd": bw[1][0],
        "t_fin": bw[2][0],
        "t_usa": bw[3][0],
        "t_mex_jpn": bw[4][0],
        "t_kor": bw[5][0],
        "t_shatter": c3d.word_time(b5, ("twenty", "korea", "shock"), bw[5][0] + 1.8, min_t=bw[5][0] + 1.0, aliases=NUM_ALIASES),
        "t_cta": bw[6][0],
        "t_follow": c3d.word_time(b6, ("follow", "part"), bw[6][1] - 1.6, min_t=bw[6][0] + 1.0),
        "total_dur": total_dur,
    }
    print(f"[commute3d-v4] Total duration = {total_dur:.2f}s | Final hold after t_follow = {total_dur - tr['t_follow']:.2f}s")
    for k, v in tr.items():
        print(f"  {k:12s} = {v:.2f}s")
    assert 35.0 <= total_dur <= 42.5, f"Runtime {total_dur:.2f}s outside 35-42.5s"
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

  const LANES = [
    {{ key: "finland",     name: "FINLAND",     min:  42, days:  7, x: -4.2, col: 0x22c55e, hex: "#22C55E", sub: "42m/DAY · 7.3 DAYS/YR" }},
    {{ key: "usa",         name: "USA",         min:  54, days:  9, x: -2.1, col: 0x38eff0, hex: "#38EFF0", sub: "54m/DAY · 225 HRS/YR" }},
    {{ key: "mexico",      name: "MEXICO",      min:  72, days: 13, x:  0.0, col: 0xf5b82e, hex: "#F5B82E", sub: "72m/DAY · 300 HRS/YR" }},
    {{ key: "japan",       name: "JAPAN",       min:  80, days: 14, x:  2.1, col: 0xf97316, hex: "#F97316", sub: "80m/DAY · 333 HRS/YR" }},
    {{ key: "south_korea", name: "SOUTH KOREA", min: 116, days: 20, x:  4.2, col: 0xff3b5c, hex: "#FF3B5C", sub: "116m/DAY · 20 FULL DAYS/YR!" }},
  ];

  const roadMat = C.makeCinemaMetalShader({{ color: 0x0c1324, metalness: 0.65, roughness: 0.36, rimLeft: 0x38eff0, rimRight: 0xff3b5c }});
  const dashMat = new THREE.MeshBasicMaterial({{ color: 0x334155 }});
  const floor = new THREE.Mesh(new THREE.CircleGeometry(32, 48), roadMat);
  floor.rotation.x = -Math.PI * 0.5;
  floor.position.y = -0.10;
  scene.add(floor);

  const keyL = new THREE.DirectionalLight(0xfff5e4, 1.3); keyL.position.set(8, 22, 14);
  const ambL = new THREE.AmbientLight(0x334155, 0.8);
  scene.add(keyL, ambL);

  // Build 5 Parallel Glowing Highway Lanes + Sculpted Open-Top Commuter Cars + Driving Sims!
  const carUnits = [];
  const wheelGeo = new THREE.CylinderGeometry(0.20, 0.20, 0.14, 14);
  const wheelMat = C.makeCinemaMetalShader({{ color: 0x0f172a, metalness: 0.4, roughness: 0.6 }});
  const headLMat = new THREE.MeshBasicMaterial({{ color: 0xfef08a }});
  const tailLMat = new THREE.MeshBasicMaterial({{ color: 0xff2a4d }});

  for (let i = 0; i < LANES.length; i++) {{
    const ln = LANES[i];
    // Highway strip + neon shoulder borders
    const strip = new THREE.Mesh(new THREE.BoxGeometry(1.88, 0.08, 22.0), roadMat);
    strip.position.set(ln.x, 0.0, 2.0);
    const borderL = new THREE.Mesh(new THREE.BoxGeometry(0.06, 0.10, 22.0), new THREE.MeshBasicMaterial({{ color: ln.col }}));
    borderL.position.set(ln.x - 0.91, 0.03, 2.0);
    const borderR = borderL.clone(); borderR.position.x = ln.x + 0.91;
    scene.add(strip, borderL, borderR);
    for (let d = -8; d <= 12; d += 2.2) {{
      const dash = new THREE.Mesh(new THREE.BoxGeometry(0.09, 0.09, 0.9), dashMat);
      dash.position.set(ln.x, 0.02, d);
      scene.add(dash);
    }}

    // Sleek Open-Cockpit Commuter Car + Seated Articulated 3D Commuter Sim!
    const car = new THREE.Group();
    const bodyMat = C.makeCinemaMetalShader({{ color: ln.col, metalness: 0.78, roughness: 0.22, rimLeft: 0x38eff0, rimRight: 0xfde047 }});
    const chassis = new THREE.Mesh(new THREE.BoxGeometry(1.12, 0.42, 2.20), bodyMat);
    chassis.position.y = 0.36;
    const hood = new THREE.Mesh(new THREE.BoxGeometry(1.04, 0.18, 0.72), bodyMat);
    hood.position.set(0, 0.62, -0.70);
    const windshield = new THREE.Mesh(
      new THREE.BoxGeometry(1.00, 0.46, 0.06),
      C.makeXRayShader({{ color: 0x38eff0, core: 0x0b2545, opacity: 0.52, power: 1.8 }})
    );
    windshield.position.set(0, 0.80, -0.38);
    windshield.rotation.x = 0.42;
    const steerWheel = new THREE.Mesh(new THREE.TorusGeometry(0.16, 0.028, 8, 18), wheelMat);
    steerWheel.position.set(0, 0.86, -0.22);
    steerWheel.rotation.x = 0.45;
    const hl1 = new THREE.Mesh(new THREE.BoxGeometry(0.24, 0.12, 0.08), headLMat); hl1.position.set(-0.36, 0.42, -1.12);
    const hl2 = hl1.clone(); hl2.position.x = 0.36;
    const tl1 = new THREE.Mesh(new THREE.BoxGeometry(0.28, 0.12, 0.08), tailLMat); tl1.position.set(-0.36, 0.42, 1.12);
    const tl2 = tl1.clone(); tl2.position.x = 0.36;
    car.add(chassis, hood, windshield, steerWheel, hl1, hl2, tl1, tl2);
    for (const wx of [-0.58, 0.58]) {{
      for (const wz of [-0.68, 0.68]) {{
        const w = new THREE.Mesh(wheelGeo, wheelMat);
        w.rotation.z = Math.PI * 0.5;
        w.position.set(wx, 0.20, wz);
        car.add(w);
      }}
    }}

    // Seated Commuter Sim inside open-cockpit car facing -Z (down the highway)!
    const driver = C.createSimCharacter({{
      shirtColor: i === 4 ? 0xe11d48 : (i === 0 ? 0x16a34a : 0x0284c7),
      pantsColor: 0x0f172a,
      skinColor: 0xf1c29b,
      accentColor: ln.col,
      headband: false,
      longPants: true,
    }});
    driver.root.scale.setScalar(0.84);
    driver.root.position.set(0, 0.30, 0.22);
    driver.root.rotation.y = Math.PI;
    car.add(driver.root);

    car.position.set(ln.x, 0.04, 4.2);
    scene.add(car);
    carUnits.push({{ car, driver, ln, idx: i }});
  }}

  // Exhausted South Korea Commuter who steps OUT beside the 20-Day Calendar Skyscraper at Climax!
  const korHuffer = C.createSimCharacter({{
    shirtColor: 0xe11d48, pantsColor: 0x0f172a, skinColor: 0xf1c29b, accentColor: 0xff3b5c, headband: false, longPants: true,
  }});
  korHuffer.root.position.set(5.25, 0.04, 1.6);
  korHuffer.root.rotation.y = -0.35;
  korHuffer.root.visible = false;
  scene.add(korHuffer.root);
  const breathFX = C.createBreathAndSweatFX(scene);

  // -------------------------------------------------------------------------
  // 2. Physical 3D "STOLEN CALENDAR DAYS / YEAR" Block Towers (1 Block = 1 Full 24h Day!)
  //    Single InstancedMesh stacked right behind each commuter's lane!
  // -------------------------------------------------------------------------
  const BLOCK_H = 0.52;
  const blockEntries = [];
  for (let li = 0; li < LANES.length; li++) {{
    const ln = LANES[li];
    for (let d = 0; d < ln.days; d++) {{
      blockEntries.push({{ li, d, x: ln.x, y: 0.08 + d * BLOCK_H + BLOCK_H * 0.5, z: -2.4, col: ln.col }});
    }}
  }}
  const blkGeo = new THREE.BoxGeometry(1.52, BLOCK_H * 0.86, 1.28);
  const blkMat = new THREE.MeshPhongMaterial({{ color: 0xffffff, specular: 0x555555, shininess: 36 }});
  const blkInst = new THREE.InstancedMesh(blkGeo, blkMat, blockEntries.length);
  const dummy = new THREE.Object3D();
  const cTmp = new THREE.Color();
  for (let i = 0; i < blockEntries.length; i++) {{
    const b = blockEntries[i];
    cTmp.setHex(b.col).multiplyScalar(0.84 + (b.d % 2) * 0.16);
    blkInst.setColorAt(i, cTmp);
    dummy.position.set(b.x, -40, b.z);
    dummy.scale.set(0.001, 0.001, 0.001);
    dummy.updateMatrix();
    blkInst.setMatrixAt(i, dummy.matrix);
  }}
  blkInst.instanceColor.needsUpdate = true;
  blkInst.instanceMatrix.needsUpdate = true;
  scene.add(blkInst);

  // Red brake-light traffic jam cars packed ahead of South Korea's lane!
  for (let k = 0; k < 3; k++) {{
    const jam = new THREE.Mesh(new THREE.BoxGeometry(1.10, 0.52, 1.95), roadMat);
    jam.position.set(4.2, 0.34, 0.2 - k * 2.8);
    const tl = new THREE.Mesh(new THREE.BoxGeometry(0.92, 0.14, 0.08), tailLMat);
    tl.position.set(4.2, 0.42, 1.20 - k * 2.8);
    scene.add(jam, tl);
  }}

  const shardKor = C.createShardBurst(scene, new THREE.Vector3(4.2, 0.08 + 20 * BLOCK_H, -2.4), 52, [0xff3b5c, 0xfde047, 0xf97316]);
  const mouthW = new THREE.Vector3();
  const fwd = new THREE.Vector3(-0.3, -0.2, 1.0).normalize();

  function evalBuiltDays(t) {{
    const d0 = C.lerp(2.0, 7.0, C.easeOutCubic(C.clamp(t / (tr.t_usa - 0.3), 0, 1)));
    const d1 = t < tr.t_usa - 0.2 ? 0 : C.lerp(0.0, 9.0, C.easeOutCubic(C.clamp((t - (tr.t_usa - 0.2)) / 2.6, 0, 1)));
    const d2 = t < tr.t_mex_jpn - 0.2 ? 0 : C.lerp(0.0, 13.0, C.easeOutCubic(C.clamp((t - (tr.t_mex_jpn - 0.2)) / 2.2, 0, 1)));
    const d3 = t < tr.t_mex_jpn + 1.4 ? 0 : C.lerp(0.0, 14.0, C.easeOutCubic(C.clamp((t - (tr.t_mex_jpn + 1.4)) / 2.2, 0, 1)));
    const d4 = t < tr.t_kor - 0.2 ? 0 : C.lerp(0.0, 20.0, C.easeOutCubic(C.clamp((t - (tr.t_kor - 0.2)) / 2.6, 0, 1)));
    return [d0, d1, d2, d3, d4];
  }}

  window.renderFrame = function(t) {{
    const built = evalBuiltDays(t);
    const isClimax = t >= tr.t_shatter;

    // 1. Animate 5 Commuter Cars + Seated Drivers!
    for (const u of carUnits) {{
      const jamVib = u.idx >= 2 ? Math.sin(t * 24 + u.idx) * 0.025 : 0;
      const glide = u.idx === 0 ? Math.sin(t * 1.4) * 0.6 : (u.idx === 4 ? 0.0 : Math.sin(t * 0.9 + u.idx) * 0.3);
      u.car.position.z = 3.8 + glide + jamVib;
      const fat = u.idx === 4 ? 1.0 : (u.idx >= 2 ? 0.65 : 0.0);
      C.poseSimCharacter(u.driver, "drive", t * (3.2 - fat * 1.5) + u.idx, {{ fatigue: fat }});
      // Hide driver inside South Korea car once he steps out huffing beside the 20-day skyscraper!
      if (u.idx === 4) u.driver.root.visible = !isClimax;
    }}

    // Exhausted South Korea commuter huffing beside his 20-day skyscraper!
    korHuffer.root.visible = isClimax;
    if (isClimax) {{
      C.poseSimCharacter(korHuffer, "huff", t * 7.5, {{ fatigue: 1.0 }});
      korHuffer.root.updateMatrixWorld(true);
      korHuffer.mouthAnchor.getWorldPosition(mouthW);
      breathFX.update(t, t < tr.t_cta, mouthW, fwd, 0.95, true);
    }} else {{
      breathFX.update(t, false, mouthW, fwd, 0, false);
    }}

    // 2. Stack Physical Calendar-Day Blocks!
    for (let i = 0; i < blockEntries.length; i++) {{
      const b = blockEntries[i];
      const bv = built[b.li];
      if (b.d < Math.floor(bv)) {{
        dummy.position.set(b.x, b.y, b.z);
        dummy.scale.set(1, 1, 1);
      }} else if (b.d === Math.floor(bv) && (bv % 1) > 0.05) {{
        const f = C.easeOutCubic(bv % 1);
        dummy.position.set(b.x, b.y + (1 - f) * 1.2, b.z);
        dummy.scale.set(0.6 + 0.4 * f, 1, 0.6 + 0.4 * f);
      }} else {{
        dummy.position.set(b.x, -40, b.z);
        dummy.scale.set(0.001, 0.001, 0.001);
      }}
      dummy.updateMatrix();
      blkInst.setMatrixAt(i, dummy.matrix);
    }}
    blkInst.instanceMatrix.needsUpdate = true;
    shardKor.update(t, tr.t_shatter);

    // 3. Snappy Camera Choreography (1.1s pans so each subject lands dead-center right on beat!):
    let camPos = new THREE.Vector3();
    let camTgt = new THREE.Vector3();
    if (t < tr.t_usa) {{
      const u = C.easeInOutCubic(C.clamp(t / Math.max(0.5, tr.t_usa), 0, 1));
      camPos.set(C.lerp(-2.2, -2.8, u), C.lerp(2.5, 3.4, u), C.lerp(8.6, 9.6, u));
      camTgt.set(-4.2, C.lerp(1.4, 2.2, u), 0.6);
    }} else if (t < tr.t_mex_jpn) {{
      const u = C.easeInOutCubic(C.clamp((t - tr.t_usa) / 1.15, 0, 1));
      camPos.set(C.lerp(-2.8, -0.5, u), C.lerp(3.4, 4.2, u), C.lerp(9.6, 10.6, u));
      camTgt.set(C.lerp(-4.2, -2.1, u), C.lerp(2.2, 2.8, u), 0.2);
    }} else if (t < tr.t_kor) {{
      const u = C.easeInOutCubic(C.clamp((t - tr.t_mex_jpn) / 1.15, 0, 1));
      camPos.set(C.lerp(-0.5, 1.8, u), C.lerp(4.2, 5.4, u), C.lerp(10.6, 12.6, u));
      camTgt.set(C.lerp(-2.1, 0.9, u), C.lerp(2.8, 3.9, u), -0.4);
    }} else if (t < tr.t_cta) {{
      const u = C.easeInOutCubic(C.clamp((t - tr.t_kor) / 1.15, 0, 1));
      camPos.set(C.lerp(1.8, 5.4, u), C.lerp(5.4, 6.8, u), C.lerp(12.6, 15.2, u));
      camTgt.set(C.lerp(0.9, 4.4, u), C.lerp(3.9, 5.0, u), -0.6);
    }} else {{
      // Epic 5-Nation Pullback fitting ALL 5 Cars + 7-Day Finland vs 20-Day South Korea Skyscraper inside 9:16!
      const u = C.easeInOutCubic(C.clamp((t - tr.t_cta) / 1.45, 0, 1));
      camPos.lerpVectors(new THREE.Vector3(5.4, 6.8, 15.2), new THREE.Vector3(0.0, 7.2, 29.8), u);
      camTgt.lerpVectors(new THREE.Vector3(4.4, 5.0, -0.6), new THREE.Vector3(0.0, 5.0, -1.0), u);
    }}
    camera.position.copy(camPos);
    camera.lookAt(camTgt);

    renderer.render(scene, camera);
    C.compositeV3(studio, 0.16, 4);

    // Callouts
    let actIdx = 0;
    if (t >= tr.t_kor) actIdx = 4;
    else if (t >= tr.t_mex_jpn + 1.4) actIdx = 3;
    else if (t >= tr.t_mex_jpn) actIdx = 2;
    else if (t >= tr.t_usa) actIdx = 1;
    const al = LANES[actIdx];

    const tags = [];
    if (t < tr.t_cta) {{
      const topY = 0.08 + built[actIdx] * BLOCK_H + 0.6;
      tags.push({{ pt: C.project3D(new THREE.Vector3(al.x, topY, -2.2), camera), title: `${{al.name}}: ${{al.min}} MIN/DAY`, sub: al.sub, borderCol: al.hex }});
    }} else {{
      tags.push({{ pt: C.project3D(new THREE.Vector3(-4.2, 0.08 + 7 * BLOCK_H + 0.7, -2.4), camera), title: "FINLAND: 42m", sub: "7.3 DAYS/YR", borderCol: "#22C55E" }});
      tags.push({{ pt: C.project3D(new THREE.Vector3(-2.1, 0.08 + 9 * BLOCK_H + 0.7, -2.4), camera), title: "USA: 54m", sub: "9.4 DAYS/YR", borderCol: "#38EFF0" }});
      tags.push({{ pt: C.project3D(new THREE.Vector3( 3.2, 0.08 + 20 * BLOCK_H + 0.5, -2.4), camera), title: "SOUTH KOREA: 116m", sub: "20 FULL 24H DAYS/YR!", borderCol: "#FF3B5C", fillCol: "rgba(68, 8, 22, 0.88)" }});
    }}
    C.drawCinemaCallouts(ctx, tags);

    C.drawMinimalCinemaHeader(ctx, {{
      seriesBadge: "YOU vs 8 BILLION #9",
      badgeColor: "#F5B82E",
      badgeW: 292,
      liveStat: `${{al.min}} MIN · ${{Math.round(built[actIdx])}} DAYS/YR`,
      liveStatColor: al.hex,
      leftStat: "42 MIN",
      leftColor: "#22C55E",
      rightStat: "116 MIN",
      rightColor: "#FF3B5C",
      subhead: "1 BLOCK = 1 FULL 24-HOUR DAY LOST COMMUTING EVERY YEAR",
    }});
    C.drawCinemaCaptions(
      ctx, t, subs,
      isClimax ? "#FF5C77" : "#F5B82E",
      t >= tr.t_cta ? "DROP YOUR COMMUTE MIN (OR 0 REMOTE) · FOLLOW #10" : null
    );
    C.drawFooter(ctx, "Source: OECD Time Use / Work-Life Index 2025 & US Census ACS | @movingdata_k6q");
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

    data = load_commute_dataset()
    voice_stereo, bw, beat_words, subtitles, total_dur = c3d.build_voice_and_subtitles(
        NARRATION_BEATS, BEAT_GAPS, TTS_CACHE
    )
    tr = build_triggers(bw, beat_words, total_dur)
    html = build_html({"tr": tr, "subtitles": subtitles, "data": data})
    qa_times = [
        ("qa_01_frame0_finland_car.png", tr["t_fin"] + 1.0),
        ("qa_02_usa_mexico_lanes.png", tr["t_mex_jpn"] + 1.0),
        ("qa_03_korea_20day_huff.png", tr["t_shatter"] + 1.2),
        ("qa_04_5nation_pullback.png", tr["t_cta"] + 1.8),
    ]
    if args.qa:
        c3d.render_cinema3d_video(html, HTML_PATH, OUT_VIDEO, QA_DIR, qa_times, None, total_dur, qa_only=args.qa)
        return

    chime_events = [
        (tr["t_fin"], 523.25, 0.78),
        (tr["t_usa"], 587.33, 0.80),
        (tr["t_mex_jpn"], 659.25, 0.84),
        (tr["t_kor"], 440.0, 0.90),
        (tr["t_cta"], 783.99, 0.85),
    ]
    audio = c3d.synthesize_cinema_mix(
        voice_stereo, chime_events=chime_events, shatter_times=[tr["t_shatter"]], bpm=122.0
    )
    c3d.render_cinema3d_video(html, HTML_PATH, OUT_VIDEO, QA_DIR, qa_times, audio, total_dur, workers=args.workers)


if __name__ == "__main__":
    main()
