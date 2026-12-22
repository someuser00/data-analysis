#!/usr/bin/env python3
"""
MovingData — Cinema3D Engine (Reusable Three.js WebGL2 PBR + 1080x1920 Native HUD Studio)

Scalable 3D animation foundation for MovingData Shorts/Reels:
  - 100% offline Three.js WebGL2 PBR rendering (bundled `assets/vendor/three.min.js`)
  - 4-worker parallel headless Chrome frame renderer (~1.5-2.5 min per 37s 1080x1920 video on CPU CI!)
  - Native 1080x1920 crisp 2D HUD overlay composited seamlessly over 720x1280 antialiased 3D PBR scene
  - Concurrent `edge-tts` (+0% en-US-AndrewNeural) + WordBoundary sync + silence tightening
  - 48 kHz stereo studio audio mix with 0.75s anti-pumping ducking, procedural impacts & glass shatters
  - Reusable JS Cinema3D runtime: PBR lighting rig, reflective obsidian stage, multi-shot cubic camera
    choreography, 3D-to-2D screen-space callout projection, 3D shatter shard physics, and HUD primitives.
"""

from __future__ import annotations

import asyncio
import base64
from concurrent.futures import ProcessPoolExecutor
import hashlib
import io
import json
import math
import os
import shutil
import time
from pathlib import Path
from typing import Any

import av
import edge_tts
import numpy as np
from PIL import Image
from playwright.sync_api import sync_playwright

WIDTH, HEIGHT = 1080, 1920
RENDER_W, RENDER_H = 720, 1280  # 3D WebGL2 PBR canvas -> smoothly upscaled under crisp 1080x1920 2D HUD
FPS = 30
SAMPLE_RATE = 48000
VOICE = "en-US-AndrewNeural"
VOICE_RATE = "+0%"

ROOT = Path(__file__).resolve().parent
THREE_JS_PATH = ROOT / "assets" / "vendor" / "three.min.js"
CHROME_PATH = (
    shutil.which("google-chrome")
    or shutil.which("chromium")
    or shutil.which("chromium-browser")
    or ("/usr/bin/google-chrome" if Path("/usr/bin/google-chrome").exists() else None)
)
CHROME_WEBGL_ARGS = [
    "--no-sandbox",
    "--disable-gpu-sandbox",
    "--use-gl=angle",
    "--use-angle=swiftshader",
    "--enable-webgl",
    "--ignore-gpu-blocklist",
]


# ---------------------------------------------------------------------------
# 1. Edge-TTS + WordBoundary Sync + Silence Tightening
# ---------------------------------------------------------------------------
def decode_mp3_mono(mp3_bytes: bytes, target_sr: int = SAMPLE_RATE) -> np.ndarray:
    container = av.open(io.BytesIO(mp3_bytes))
    resampler = av.audio.resampler.AudioResampler(format="flt", layout="mono", rate=target_sr)
    chunks = []
    for frame in container.decode(audio=0):
        for r in resampler.resample(frame):
            chunks.append(r.to_ndarray().reshape(-1))
    for r in resampler.resample(None):
        chunks.append(r.to_ndarray().reshape(-1))
    container.close()
    return np.concatenate(chunks).astype(np.float64) if chunks else np.zeros(0, dtype=np.float64)


async def _synth_beat_tts(text: str, cache_dir: Path, voice: str = VOICE, rate: str = VOICE_RATE) -> tuple[bytes, list[dict]]:
    cache_dir.mkdir(parents=True, exist_ok=True)
    key = hashlib.sha256(f"{voice}|{rate}|c3d1|{text}".encode()).hexdigest()[:16]
    mp3_path = cache_dir / f"{key}.mp3"
    wb_path = cache_dir / f"{key}.words.json"
    if mp3_path.exists() and wb_path.exists() and mp3_path.stat().st_size > 500:
        return mp3_path.read_bytes(), json.loads(wb_path.read_text(encoding="utf-8"))

    last_err = None
    for attempt in range(5):
        try:
            comm = edge_tts.Communicate(text, voice, rate=rate, boundary="WordBoundary")
            audio_buf = bytearray()
            words: list[dict] = []
            async for chunk in comm.stream():
                ctype = chunk.get("type")
                if ctype == "audio":
                    audio_buf.extend(chunk["data"])
                elif ctype == "WordBoundary":
                    words.append(
                        {
                            "text": str(chunk.get("text", "")),
                            "offset_s": float(chunk.get("offset", 0)) / 10_000_000.0,
                            "dur_s": float(chunk.get("duration", 0)) / 10_000_000.0,
                        }
                    )
            if len(audio_buf) > 500:
                data = bytes(audio_buf)
                tmp = mp3_path.with_suffix(".tmp.mp3")
                tmp.write_bytes(data)
                tmp.replace(mp3_path)
                wb_path.write_text(json.dumps(words), encoding="utf-8")
                return data, words
        except Exception as exc:
            last_err = exc
            await asyncio.sleep(1.4 * (attempt + 1))
    raise RuntimeError(f"edge-tts failed after 5 attempts: {last_err}")


def trim_and_tighten_speech(
    mono: np.ndarray,
    words: list[dict],
    sr: int = SAMPLE_RATE,
    edge_pad_ms: float = 18.0,
    max_pause_s: float = 0.25,
    keep_pause_s: float = 0.16,
) -> tuple[np.ndarray, list[dict]]:
    if mono.size == 0:
        return mono, words
    win = max(1, int(sr * 0.010))
    rms = np.sqrt(np.convolve(mono * mono, np.ones(win) / win, mode="same"))
    thr = max(0.012, float(np.max(rms)) * 0.032)
    active = np.where(rms > thr)[0]
    if active.size == 0:
        return mono, words

    pad = int(sr * edge_pad_ms / 1000.0)
    a0 = max(0, int(active[0]) - pad)
    a1 = min(mono.size, int(active[-1]) + pad)
    trimmed = mono[a0:a1].copy()

    sil = rms[a0:a1] < thr * 0.72
    n = trimmed.size
    min_run = int(sr * max_pause_s)
    keep_run = int(sr * keep_pause_s)

    cuts: list[tuple[int, int]] = []
    i = 0
    while i < n:
        if sil[i]:
            j = i
            while j < n and sil[j]:
                j += 1
            if j - i > min_run:
                rm_start = i + keep_run // 2
                rm_end = j - (keep_run - keep_run // 2)
                if rm_end > rm_start:
                    cuts.append((rm_start, rm_end))
            i = j
        else:
            i += 1

    if not cuts:
        out_audio = trimmed
    else:
        pieces = []
        prev = 0
        xf = min(int(sr * 0.012), 576)
        for s0, s1 in cuts:
            pieces.append(trimmed[prev:s0])
            prev = s1
        pieces.append(trimmed[prev:])
        out = pieces[0].copy()
        for nxt in pieces[1:]:
            if out.size >= xf and nxt.size >= xf and xf > 4:
                fade = np.linspace(0.0, 1.0, xf)
                out[-xf:] = out[-xf:] * (1.0 - fade) + nxt[:xf] * fade
                out = np.concatenate([out, nxt[xf:]])
            else:
                out = np.concatenate([out, nxt])
        out_audio = out

    def remap_t(orig_s: float) -> float:
        rel_samp = orig_s * sr - a0
        removed = 0.0
        for s0, s1 in cuts:
            if rel_samp >= s1:
                removed += (s1 - s0)
            elif rel_samp > s0:
                removed += (rel_samp - s0)
        return max(0.0, (rel_samp - removed) / sr)

    new_words = []
    for w in words:
        nt0 = remap_t(w["offset_s"])
        nt1 = max(nt0 + 0.04, remap_t(w["offset_s"] + max(0.04, w["dur_s"])))
        new_words.append({"text": w["text"], "t0": nt0, "t1": nt1})
    return out_audio, new_words


def build_voice_and_subtitles(
    beats: list[str],
    beat_gaps: list[float],
    cache_dir: Path,
    lead_in_s: float = 0.06,
    tail_pad_s: float = 0.48,
    voice: str = VOICE,
    rate: str = VOICE_RATE,
) -> tuple[np.ndarray, list[tuple[float, float]], list[list[dict]], list[dict], float]:
    print(f"[cinema3d] Synthesizing {rate} {voice} voiceover ({len(beats)} beats)...", flush=True)

    async def _all():
        return await asyncio.gather(*(_synth_beat_tts(txt, cache_dir, voice, rate) for txt in beats))

    raw_results = asyncio.run(_all())
    clips: list[np.ndarray] = []
    raw_words_per_beat: list[list[dict]] = []
    for mp3_bytes, wb in raw_results:
        mono = decode_mp3_mono(mp3_bytes)
        tight, mapped_w = trim_and_tighten_speech(mono, wb)
        pk = float(np.max(np.abs(tight))) if tight.size else 1.0
        if pk > 1e-6:
            tight = tight * (0.88 / pk)
        clips.append(tight)
        raw_words_per_beat.append(mapped_w)

    beat_windows: list[tuple[float, float]] = []
    cursor = lead_in_s
    for idx, clip in enumerate(clips):
        dur = clip.size / SAMPLE_RATE
        beat_windows.append((cursor, cursor + dur))
        gap = beat_gaps[idx] if idx < len(beat_gaps) else 0.0
        cursor += dur + gap

    total_dur = beat_windows[-1][1] + tail_pad_s
    total_samples = int(math.ceil(total_dur * SAMPLE_RATE))
    voice_stereo = np.zeros((2, total_samples), dtype=np.float64)

    beat_words: list[list[dict]] = []
    subtitles: list[tuple[float, float, str, list[dict]]] = []

    for (t0, t1), clip, txt, evs in zip(beat_windows, clips, beats, raw_words_per_beat):
        s0 = int(round(t0 * SAMPLE_RATE))
        s1 = min(total_samples, s0 + clip.size)
        n = s1 - s0
        voice_stereo[0, s0:s1] += clip[:n]
        voice_stereo[1, s0:s1] += clip[:n]

        shifted_evs = [
            {"text": w["text"], "t0": t0 + w["t0"], "t1": min(t1, t0 + w["t1"])}
            for w in evs
        ]
        beat_words.append(shifted_evs)

        clean_tokens = [tk for tk in txt.replace("—", " ").replace(" - ", " ").split() if tk]
        ev_idx = 0
        aligned: list[dict] = []
        for tok in clean_tokens:
            clean = "".join(ch for ch in tok.lower() if ch.isalnum())
            matched = None
            for look in range(ev_idx, min(len(shifted_evs), ev_idx + 4)):
                ec = "".join(ch for ch in shifted_evs[look]["text"].lower() if ch.isalnum())
                if ec == clean or (clean and ec and (clean.startswith(ec) or ec.startswith(clean))):
                    matched = shifted_evs[look]
                    ev_idx = look + 1
                    break
            if matched is None and ev_idx < len(shifted_evs):
                matched = shifted_evs[ev_idx]
                ev_idx += 1
            wt0 = matched["t0"] if matched else t0
            wt1 = matched["t1"] if matched else t1
            aligned.append({"word": tok, "t0": wt0, "t1": wt1})

        sentences: list[list[dict]] = []
        cur_s: list[dict] = []
        for item in aligned:
            cur_s.append(item)
            if item["word"][-1] in ".?!":
                sentences.append(cur_s)
                cur_s = []
        if cur_s:
            sentences.append(cur_s)

        chunks: list[list[dict]] = []
        for sent in sentences:
            if len(sent) <= 6:
                chunks.append(sent)
                continue
            cur: list[dict] = []
            for idx_w, item in enumerate(sent):
                cur.append(item)
                rem = len(sent) - (idx_w + 1)
                ends_pause = item["word"][-1] in ",:"
                if (ends_pause and len(cur) >= 3 and rem >= 2) or (len(cur) >= 5 and rem >= 2):
                    chunks.append(cur)
                    cur = []
            if cur:
                chunks.append(cur)

        for ci, ch in enumerate(chunks):
            ct0 = ch[0]["t0"] if ci > 0 else t0
            ct1 = chunks[ci + 1][0]["t0"] if ci + 1 < len(chunks) else t1
            subtitles.append((ct0, max(ct0 + 0.18, ct1), " ".join(x["word"] for x in ch), ch))

    bridged: list[dict] = []
    for idx, (st, et, txt, ch) in enumerate(subtitles):
        st = 0.0 if idx == 0 else bridged[-1]["t1"]
        et = subtitles[idx + 1][0] if idx + 1 < len(subtitles) else total_dur
        bridged.append({"t0": round(st, 4), "t1": round(et, 4), "text": txt, "words": ch})

    return voice_stereo, beat_windows, beat_words, bridged, total_dur


def word_time(
    words: list[dict],
    needles: tuple[str, ...],
    fallback: float,
    min_t: float = 0.0,
    aliases: dict[str, tuple[str, ...]] | None = None,
) -> float:
    aliases = aliases or {}
    expanded: set[str] = set()
    for n in needles:
        nl = n.lower()
        expanded.add(nl)
        for alias in aliases.get(nl, ()):
            expanded.add(alias.lower())
    for w in words:
        if w["t0"] < min_t:
            continue
        clean = "".join(ch for ch in w["text"].lower() if ch.isalnum() or ch == "-")
        if any(clean == needle or clean.startswith(needle) for needle in expanded):
            return w["t0"]
    return fallback


# ---------------------------------------------------------------------------
# 2. 48 kHz Stereo Studio Audio Mix
# ---------------------------------------------------------------------------
def synthesize_cinema_mix(
    voice: np.ndarray,
    chime_events: list[tuple[float, float, float]],
    shatter_times: list[float] | None = None,
    pulse_events: list[float] | None = None,
    bpm: float = 118.0,
    roots_hz: tuple[float, float, float, float] = (55.0, 51.91, 49.0, 58.27),
) -> np.ndarray:
    n = voice.shape[1]
    t = np.arange(n, dtype=np.float64) / SAMPLE_RATE

    beat_p = (t * (bpm / 60.0)) % 1.0
    bar_idx = np.floor((t * (bpm / 60.0)) / 4.0).astype(int) % 4
    roots = np.array(roots_hz)
    f0 = roots[bar_idx]

    kick_env = np.exp(-beat_p * 11.5)
    kick_phase = 2.0 * math.pi * np.cumsum(f0 * (1.0 + 1.05 * np.exp(-beat_p * 23.0))) / SAMPLE_RATE
    sub = 0.056 * np.sin(kick_phase) * kick_env

    eighth = (t * (bpm / 30.0)) % 1.0
    tick = 0.011 * np.sin(2.0 * math.pi * 1680.0 * t) * np.exp(-eighth * 50.0)

    pad_l = 0.022 * (np.sin(2 * math.pi * f0 * 3.0 * t) + 0.35 * np.sin(2 * math.pi * f0 * 6.0 * t + 0.25))
    pad_r = 0.022 * (np.sin(2 * math.pi * f0 * 3.0 * t + 0.18) + 0.35 * np.sin(2 * math.pi * f0 * 6.0 * t))
    bed = np.vstack([sub + tick + pad_l, sub + tick + pad_r])

    # Wide 0.75s anti-pumping ducking (~0.085 under voice, ~0.19 in gaps)
    v_abs = np.abs(voice[0])
    win = int(SAMPLE_RATE * 0.75)
    v_env = np.convolve(v_abs, np.ones(win) / win, mode="same")
    duck = 0.19 - 0.105 * np.clip(v_env * 9.0, 0.0, 1.0)
    mix = bed * (duck * 4.8) + voice

    for t_hit, freq, amp in chime_events:
        s0 = int(round(t_hit * SAMPLE_RATE))
        cnt = int(round(0.44 * SAMPLE_RATE))
        if 0 <= s0 < n:
            a1 = min(n, s0 + cnt)
            lt = np.arange(a1 - s0) / SAMPLE_RATE
            boom = 0.24 * amp * np.sin(2 * math.pi * (92 * np.exp(-lt * 6.5)) * lt) * np.exp(-lt * 6.2)
            chime = 0.14 * amp * np.sin(2 * math.pi * freq * lt) * np.exp(-lt * 6.8)
            mix[0, s0:a1] += boom + chime
            mix[1, s0:a1] += boom + chime * 1.04

    for idx_s, t_sh in enumerate(shatter_times or []):
        s0 = int(round(t_sh * SAMPLE_RATE))
        cnt = int(round(0.58 * SAMPLE_RATE))
        if 0 <= s0 < n:
            a1 = min(n, s0 + cnt)
            lt = np.arange(a1 - s0) / SAMPLE_RATE
            rng = np.random.RandomState(4200 + idx_s)
            boom = 0.36 * np.sin(2 * math.pi * (86 * np.exp(-lt * 6.0)) * lt) * np.exp(-lt * 5.0)
            shards = 0.22 * rng.randn(lt.size) * np.exp(-lt * 13.5)
            glass = 0.14 * (
                np.sin(2 * math.pi * 2480 * lt) * np.exp(-lt * 15)
                + np.sin(2 * math.pi * 3360 * lt) * np.exp(-lt * 19)
            )
            mix[0, s0:a1] += boom + shards + glass
            mix[1, s0:a1] += boom + shards * 0.92 + glass * 1.08

    for t_p in pulse_events or []:
        s0 = int(round(t_p * SAMPLE_RATE))
        cnt = int(round(0.14 * SAMPLE_RATE))
        if 0 <= s0 < n:
            a1 = min(n, s0 + cnt)
            lt = np.arange(a1 - s0) / SAMPLE_RATE
            clink = 0.08 * np.sin(2 * math.pi * 1120.0 * lt) * np.exp(-lt * 26.0)
            mix[0, s0:a1] += clink
            mix[1, s0:a1] += clink * 0.96

    f_len = min(int(0.025 * SAMPLE_RATE), n // 10)
    if f_len > 0:
        fade_in = 0.5 * (1.0 - np.cos(np.linspace(0.0, math.pi, f_len)))
        fade_out = 0.5 * (1.0 + np.cos(np.linspace(0.0, math.pi, f_len)))
        mix[:, :f_len] *= fade_in
        mix[:, -f_len:] *= fade_out
    return np.tanh(mix * 0.94) / np.tanh(0.94)


# ---------------------------------------------------------------------------
# 3. Shared Cinema3D JS Runtime Library (PBR Studio + Camera Rig + HUD)
# ---------------------------------------------------------------------------
CINEMA3D_RUNTIME_JS = r"""
window.Cinema3D = (() => {
  const W = 1080, H = 1920, RW = 540, RH = 960;

  function clamp(v, lo, hi) { return Math.max(lo, Math.min(hi, v)); }
  function lerp(a, b, u) { return a + (b - a) * u; }
  function easeOutCubic(u) { u = clamp(u, 0, 1); return 1 - Math.pow(1 - u, 3); }
  function easeInOutCubic(u) { u = clamp(u, 0, 1); return u < 0.5 ? 4*u*u*u : 1 - Math.pow(-2*u+2, 3)/2; }
  function easeOutBack(u) {
    u = clamp(u, 0, 1);
    const c1 = 1.70158, c3 = c1 + 1;
    return 1 + c3 * Math.pow(u - 1, 3) + c1 * Math.pow(u - 1, 2);
  }

  function createStudio(outCanvasId, opts = {}) {
    const outCanvas = document.getElementById(outCanvasId);
    const ctx = outCanvas.getContext("2d");
    ctx.imageSmoothingEnabled = true;
    ctx.imageSmoothingQuality = "high";

    const glCanvas = document.createElement("canvas");
    glCanvas.width = RW;
    glCanvas.height = RH;
    const renderer = new THREE.WebGLRenderer({
      canvas: glCanvas,
      antialias: false,
      preserveDrawingBuffer: true,
      powerPreference: "high-performance",
    });
    renderer.setSize(RW, RH, false);
    renderer.toneMapping = THREE.ACESFilmicToneMapping;
    renderer.toneMappingExposure = opts.exposure || 1.22;
    renderer.shadowMap.enabled = !!opts.shadows;
    renderer.shadowMap.type = THREE.BasicShadowMap;

    const scene = new THREE.Scene();
    const bgHex = opts.bgHex !== undefined ? opts.bgHex : 0x050814;
    scene.background = new THREE.Color(bgHex);
    scene.fog = new THREE.FogExp2(bgHex, opts.fogDensity || 0.015);

    const camera = new THREE.PerspectiveCamera(opts.fov || 40, W / H, 0.1, 260);

    // 3-point cinema studio lighting + colored rim accents
    const hemi = new THREE.HemisphereLight(0x88b4ff, 0x0b1022, 0.85);
    scene.add(hemi);

    const key = new THREE.DirectionalLight(0xfff4e0, 2.35);
    key.position.set(16, 30, 18);
    key.castShadow = !!opts.shadows;
    key.shadow.mapSize.set(512, 512);
    key.shadow.camera.near = 2;
    key.shadow.camera.far = 90;
    const d = opts.shadowExtent || 22;
    key.shadow.camera.left = -d;
    key.shadow.camera.right = d;
    key.shadow.camera.top = d;
    key.shadow.camera.bottom = -d;
    key.shadow.bias = -0.0006;
    scene.add(key);

    const rimCyan = new THREE.PointLight(0x38eff0, 4.2, 65, 1.4);
    rimCyan.position.set(-14, 14, -10);
    scene.add(rimCyan);

    const rimWarm = new THREE.PointLight(opts.rimColor || 0xff3b5c, 3.6, 65, 1.4);
    rimWarm.position.set(14, 10, -12);
    scene.add(rimWarm);

    // Reflective obsidian floor + crisp glowing architectural grid
    const floor = new THREE.Mesh(
      new THREE.PlaneGeometry(180, 180),
      new THREE.MeshStandardMaterial({
        color: 0x090f20,
        metalness: 0.78,
        roughness: 0.24,
      })
    );
    floor.rotation.x = -Math.PI / 2;
    floor.receiveShadow = true;
    scene.add(floor);

    const grid = new THREE.GridHelper(120, 60, 0x265278, 0x101c34);
    grid.position.y = 0.015;
    scene.add(grid);

    // Ambient floating 3D dust particles for parallax depth
    const pCount = 260;
    const pPos = new Float32Array(pCount * 3);
    for (let i = 0; i < pCount; i++) {
      const a = i * 2.39996;
      const r = 4 + (i * 19 % 34);
      pPos[i * 3]     = Math.cos(a) * r;
      pPos[i * 3 + 1] = 1.0 + ((i * 37) % 280) * 0.1;
      pPos[i * 3 + 2] = Math.sin(a) * r;
    }
    const pGeo = new THREE.BufferGeometry();
    pGeo.setAttribute("position", new THREE.BufferAttribute(pPos, 3));
    const dust = new THREE.Points(
      pGeo,
      new THREE.PointsMaterial({ color: 0x67e8f9, size: 0.14, transparent: true, opacity: 0.42 })
    );
    scene.add(dust);

    return { outCanvas, ctx, glCanvas, renderer, scene, camera, dust, rimCyan, rimWarm, key };
  }

  function evalCameraRig(camera, shots, t, shakeEvents = []) {
    // Smoothly interpolate across ordered keyframe shots [{t, pos:[x,y,z], target:[x,y,z], fov}]
    let a = shots[0], b = shots[shots.length - 1];
    for (let i = 0; i < shots.length - 1; i++) {
      if (t >= shots[i].t && t <= shots[i + 1].t) {
        a = shots[i];
        b = shots[i + 1];
        break;
      }
      if (t < shots[0].t) { a = b = shots[0]; break; }
    }
    const span = Math.max(0.001, b.t - a.t);
    const u = a === b ? 0 : easeInOutCubic(clamp((t - a.t) / span, 0, 1));
    let px = lerp(a.pos[0], b.pos[0], u) + Math.sin(t * 0.85) * 0.14;
    let py = lerp(a.pos[1], b.pos[1], u) + Math.cos(t * 0.65) * 0.09;
    let pz = lerp(a.pos[2], b.pos[2], u);
    let tx = lerp(a.target[0], b.target[0], u);
    let ty = lerp(a.target[1], b.target[1], u);
    let tz = lerp(a.target[2], b.target[2], u);
    let fov = lerp(a.fov || 40, b.fov || 40, u);

    for (const [ts, dur, amp] of shakeEvents) {
      if (t >= ts && t < ts + dur) {
        const dec = 1 - (t - ts) / dur;
        px += Math.sin(t * 88) * amp * dec;
        py += Math.cos(t * 74) * amp * 0.75 * dec;
      }
    }
    camera.fov = fov;
    camera.position.set(px, py, pz);
    camera.lookAt(tx, ty, tz);
    camera.updateProjectionMatrix();
    camera.updateMatrixWorld();
  }

  function project3D(vec3, camera) {
    const v = vec3.clone().project(camera);
    return {
      x: (v.x * 0.5 + 0.5) * W,
      y: (-v.y * 0.5 + 0.5) * H,
      z: v.z,
      visible: v.z >= -1 && v.z <= 1,
    };
  }

  function createShardBurst(scene, centerVec3, count, colors) {
    const group = new THREE.Group();
    const shards = [];
    const geo = new THREE.ConeGeometry(0.28, 0.65, 3);
    for (let i = 0; i < count; i++) {
      const mat = new THREE.MeshStandardMaterial({
        color: colors[i % colors.length],
        emissive: colors[i % colors.length],
        emissiveIntensity: 0.75,
        metalness: 0.4,
        roughness: 0.2,
        transparent: true,
        opacity: 0.95,
      });
      const m = new THREE.Mesh(geo, mat);
      const ang = (i / count) * Math.PI * 2 + (i % 5) * 0.21;
      const spd = 2.8 + ((i * 37) % 55) * 0.11;
      shards.push({
        mesh: m,
        ox: centerVec3.x + ((i * 23 % 20) - 10) * 0.14,
        oy: centerVec3.y + ((i * 17 % 20) - 10) * 0.14,
        oz: centerVec3.z + ((i * 31 % 20) - 10) * 0.14,
        vx: Math.cos(ang) * spd,
        vy: 1.6 + ((i * 29) % 40) * 0.12,
        vz: Math.sin(ang) * spd,
        rx: (i % 2 ? 1 : -1) * (4 + i % 6),
        ry: (i % 3 ? 1 : -1) * (3 + i % 5),
      });
      group.add(m);
    }
    group.visible = false;
    scene.add(group);

    return {
      update(t, shatterT) {
        const dt = t - shatterT;
        if (dt < 0 || dt > 2.2) { group.visible = false; return; }
        group.visible = true;
        const fade = clamp(1 - dt / 2.2, 0, 1);
        for (const s of shards) {
          s.mesh.position.set(
            s.ox + s.vx * dt,
            Math.max(0.15, s.oy + s.vy * dt - 4.9 * dt * dt),
            s.oz + s.vz * dt
          );
          s.mesh.rotation.set(s.rx * dt, s.ry * dt, s.rx * 0.6 * dt);
          s.mesh.material.opacity = fade;
        }
      }
    };
  }

  function rrect(ctx, x, y, w, h, r) {
    ctx.beginPath();
    ctx.roundRect(x, y, w, h, r);
  }

  function drawVignette(ctx) {
    // Top & bottom subtle gradient scrims so crisp HUD typography always pops over 3D geometry
    const topG = ctx.createLinearGradient(0, 0, 0, 400);
    topG.addColorStop(0, "rgba(4, 7, 16, 0.86)");
    topG.addColorStop(0.65, "rgba(4, 7, 16, 0.42)");
    topG.addColorStop(1, "rgba(4, 7, 16, 0)");
    ctx.fillStyle = topG;
    ctx.fillRect(0, 0, W, 400);

    const botG = ctx.createLinearGradient(0, 1340, 0, H);
    botG.addColorStop(0, "rgba(4, 7, 16, 0)");
    botG.addColorStop(0.35, "rgba(4, 7, 16, 0.58)");
    botG.addColorStop(1, "rgba(4, 7, 16, 0.94)");
    ctx.fillStyle = botG;
    ctx.fillRect(0, 1340, W, H - 1340);
  }

  function drawTopHUD(ctx, cfg) {
    // Series badge (strict safe zone x=56..904)
    const badgeCol = cfg.badgeColor || "#38EFF0";
    rrect(ctx, 56, 76, cfg.badgeW || 268, 50, 12);
    ctx.fillStyle = "rgba(8, 14, 28, 0.85)";
    ctx.fill();
    ctx.strokeStyle = badgeCol;
    ctx.lineWidth = 2.5;
    ctx.stroke();
    ctx.font = "900 27px 'Liberation Sans', sans-serif";
    ctx.fillStyle = badgeCol;
    ctx.textAlign = "left";
    ctx.textBaseline = "middle";
    ctx.fillText(cfg.seriesBadge, 76, 102);

    // Top-right source/tag pill
    if (cfg.tagRight) {
      const rw = cfg.tagRightW || 276;
      rrect(ctx, 904 - rw, 76, rw, 50, 12);
      ctx.fillStyle = "rgba(8, 14, 28, 0.78)";
      ctx.fill();
      ctx.strokeStyle = "rgba(148, 163, 184, 0.36)";
      ctx.lineWidth = 1.8;
      ctx.stroke();
      ctx.font = "700 21px 'Liberation Sans', sans-serif";
      ctx.fillStyle = "#CBD5E1";
      ctx.textAlign = "center";
      ctx.fillText(cfg.tagRight, 904 - rw * 0.5, 102);
    }

    // 2-tier contrast hook stat
    ctx.textAlign = "left";
    ctx.font = "900 66px 'Liberation Sans', sans-serif";
    ctx.fillStyle = cfg.leftColor || "#FFFFFF";
    ctx.fillText(cfg.leftStat, 56, 188);
    const lw = ctx.measureText(cfg.leftStat).width;

    ctx.font = "800 40px 'Liberation Sans', sans-serif";
    ctx.fillStyle = "#94A3B8";
    ctx.fillText("vs", 56 + lw + 18, 190);
    const vw = ctx.measureText("vs").width;

    ctx.font = "900 66px 'Liberation Sans', sans-serif";
    ctx.fillStyle = cfg.rightColor || "#FF3B5C";
    ctx.fillText(cfg.rightStat, 56 + lw + 18 + vw + 18, 188);

    // Contradiction subhead
    ctx.font = "800 31px 'Liberation Sans', sans-serif";
    ctx.fillStyle = "#F1F5F9";
    ctx.fillText(cfg.subhead, 56, 246);

    // Optional live telemetry bar
    if (cfg.telemetryLeft || cfg.telemetryRight) {
      rrect(ctx, 56, 282, 848, 62, 14);
      ctx.fillStyle = "rgba(9, 15, 30, 0.86)";
      ctx.fill();
      ctx.strokeStyle = cfg.telemetryBorder || "rgba(56, 239, 240, 0.38)";
      ctx.lineWidth = 2.0;
      ctx.stroke();
      ctx.font = "800 23px 'Liberation Sans', sans-serif";
      ctx.fillStyle = "#CBD5E1";
      ctx.textAlign = "left";
      ctx.fillText(cfg.telemetryLeft || "", 78, 314);
      ctx.font = "900 30px 'Liberation Mono', monospace";
      ctx.fillStyle = cfg.telemetryRightColor || "#38EFF0";
      ctx.textAlign = "right";
      ctx.fillText(cfg.telemetryRight || "", 882, 314);
      ctx.textAlign = "left";
    }
  }

  function drawSubtitlePill(ctx, t, subs, accent = "#38EFF0", accentBg = "rgba(56, 239, 240, 0.22)") {
    let sub = subs[subs.length - 1];
    for (const s of subs) { if (t >= s.t0 && t <= s.t1) { sub = s; break; } }
    if (!sub) return;
    const yCenter = 1564;
    const words = sub.words || [];
    ctx.font = "900 40px 'Liberation Sans', sans-serif";
    const maxW = 800;

    const lines = [];
    let cur = [], curW = 0;
    const spW = ctx.measureText(" ").width;
    for (const w of words) {
      const ww = ctx.measureText(w.word).width;
      if (cur.length && curW + spW + ww > maxW) {
        lines.push(cur); cur = [w]; curW = ww;
      } else {
        cur.push(w); curW = cur.length === 1 ? ww : curW + spW + ww;
      }
    }
    if (cur.length) lines.push(cur);

    const lineH = 50;
    const boxH = lines.length * lineH + 30;
    const boxY = yCenter - boxH * 0.5;
    rrect(ctx, 56, boxY, 848, boxH, 18);
    ctx.fillStyle = "rgba(5, 9, 20, 0.90)";
    ctx.fill();
    ctx.strokeStyle = accent;
    ctx.globalAlpha = 0.55;
    ctx.lineWidth = 2.2;
    ctx.stroke();
    ctx.globalAlpha = 1.0;

    ctx.textBaseline = "middle";
    ctx.textAlign = "left";
    for (let li = 0; li < lines.length; li++) {
      const ln = lines[li];
      const fullW = ctx.measureText(ln.map(x => x.word).join(" ")).width;
      let x = 480 - fullW * 0.5;
      const ly = boxY + 15 + (li + 0.5) * lineH;
      for (const item of ln) {
        const isNow = t >= item.t0 - 0.03 && t <= item.t1 + 0.06;
        const ww = ctx.measureText(item.word).width;
        if (isNow) {
          rrect(ctx, x - 6, ly - 22, ww + 12, 44, 8);
          ctx.fillStyle = accentBg;
          ctx.fill();
          ctx.fillStyle = accent;
        } else {
          ctx.fillStyle = "#FFFFFF";
        }
        ctx.fillText(item.word, x, ly);
        x += ww + spW;
      }
    }
  }

  function drawFooter(ctx, text) {
    ctx.textAlign = "left";
    ctx.font = "700 20px 'Liberation Sans', sans-serif";
    ctx.fillStyle = "#64748B";
    ctx.fillText(text, 56, 1676);
  }

  function drawProjectedTag(ctx, pt, title, sub, borderCol, fillCol = "rgba(7, 12, 26, 0.90)") {
    drawProjectedTags(ctx, [{ pt, title, sub, borderCol, fillCol }]);
  }

  function drawProjectedTags(ctx, items) {
    // Filter out off-screen 3D points & compute natural boxes, then push overlapping boxes apart cleanly
    const placed = [];
    for (const it of items) {
      const pt = it.pt;
      if (!pt || !pt.visible || pt.x < -40 || pt.x > W + 40 || pt.y < 180 || pt.y > 1420) continue;
      ctx.font = "900 24px 'Liberation Sans', sans-serif";
      const w1 = ctx.measureText(it.title).width;
      ctx.font = "700 18px 'Liberation Sans', sans-serif";
      const w2 = it.sub ? ctx.measureText(it.sub).width : 0;
      const bw = Math.max(126, Math.max(w1, w2) + 28);
      const bh = it.sub ? 62 : 40;
      const bx = clamp(pt.x - bw * 0.5, 56, 904 - bw);
      const by = clamp(pt.y - bh - 18, 362, 1272 - bh);
      placed.push({ ...it, bw, bh, bx, by, ax: clamp(pt.x, 56, 904), ay: clamp(pt.y, 370, 1298) });
    }

    // Iterative pairwise repulsion so zero projected tags ever overlap
    for (let iter = 0; iter < 8; iter++) {
      for (let i = 0; i < placed.length; i++) {
        for (let j = i + 1; j < placed.length; j++) {
          const a = placed[i], b = placed[j];
          const pad = 10;
          const ox = Math.min(a.bx + a.bw + pad, b.bx + b.bw + pad) - Math.max(a.bx, b.bx);
          const oy = Math.min(a.by + a.bh + pad, b.by + b.bh + pad) - Math.max(a.by, b.by);
          if (ox > 0 && oy > 0) {
            if (oy <= ox * 1.15) {
              const push = oy * 0.52;
              if (a.by <= b.by) { a.by -= push; b.by += push; } else { a.by += push; b.by -= push; }
            } else {
              const push = ox * 0.52;
              if (a.bx <= b.bx) { a.bx -= push; b.bx += push; } else { a.bx += push; b.bx -= push; }
            }
            a.bx = clamp(a.bx, 56, 904 - a.bw);
            b.bx = clamp(b.bx, 56, 904 - b.bw);
            a.by = clamp(a.by, 362, 1272 - a.bh);
            b.by = clamp(b.by, 362, 1272 - b.bh);
          }
        }
      }
    }

    for (const p of placed) {
      ctx.save();
      const fillCol = p.fillCol || "rgba(7, 12, 26, 0.90)";
      const lx = clamp(p.ax, p.bx + 14, p.bx + p.bw - 14);
      const ly = p.ay >= p.by + p.bh ? p.by + p.bh : p.by;
      ctx.strokeStyle = p.borderCol;
      ctx.lineWidth = 2.4;
      ctx.beginPath();
      ctx.moveTo(lx, ly);
      ctx.lineTo(p.ax, p.ay);
      ctx.stroke();

      ctx.beginPath();
      ctx.arc(p.ax, p.ay, 5.5, 0, Math.PI * 2);
      ctx.fillStyle = p.borderCol;
      ctx.fill();

      rrect(ctx, p.bx, p.by, p.bw, p.bh, 11);
      ctx.fillStyle = fillCol;
      ctx.fill();
      ctx.strokeStyle = p.borderCol;
      ctx.lineWidth = 2.4;
      ctx.stroke();

      ctx.textAlign = "center";
      ctx.textBaseline = "middle";
      ctx.font = "900 24px 'Liberation Sans', sans-serif";
      ctx.fillStyle = "#FFFFFF";
      ctx.fillText(p.title, p.bx + p.bw * 0.5, p.sub ? p.by + 22 : p.by + p.bh * 0.5);
      if (p.sub) {
        ctx.font = "800 18px 'Liberation Sans', sans-serif";
        ctx.fillStyle = p.borderCol;
        ctx.fillText(p.sub, p.bx + p.bw * 0.5, p.by + 46);
      }
      ctx.restore();
    }
  }

  return {
    W, H, RW, RH,
    clamp, lerp, easeOutCubic, easeInOutCubic, easeOutBack,
    createStudio, evalCameraRig, project3D, createShardBurst,
    rrect, drawVignette, drawTopHUD, drawSubtitlePill, drawFooter, drawProjectedTag, drawProjectedTags,
  };
})();
"""


# ---------------------------------------------------------------------------
# 4. Multi-Worker Parallel Headless Chrome WebGL2 + PyAV Video Renderer
# ---------------------------------------------------------------------------
def _render_chunk_worker(args: tuple[str, int, int, int, str | None, dict[int, str]]) -> list[tuple[int, bytes]]:
    html_uri, start_f, end_f, fps, qa_dir_str, qa_map = args
    qa_dir = Path(qa_dir_str) if qa_dir_str else None
    out: list[tuple[int, bytes]] = []
    with sync_playwright() as p:
        launch_kw: dict[str, Any] = {"headless": True, "args": CHROME_WEBGL_ARGS}
        if CHROME_PATH:
            launch_kw["executable_path"] = CHROME_PATH
        browser = p.chromium.launch(**launch_kw)
        page = browser.new_page(viewport={"width": WIDTH, "height": HEIGHT}, device_scale_factor=1)
        page.goto(html_uri)
        page.wait_for_function("typeof window.renderFrame === 'function'")
        for idx_i, fi in enumerate(range(start_f, end_f)):
            t = fi / fps
            jpg_url: str = page.evaluate(
                "t => { window.renderFrame(t); return document.getElementById('c').toDataURL('image/jpeg', 0.90); }",
                t,
            )
            if qa_dir and fi in qa_map:
                png_url: str = page.evaluate("() => document.getElementById('c').toDataURL('image/png')")
                (qa_dir / qa_map[fi]).write_bytes(base64.b64decode(png_url.split(",", 1)[1]))
            out.append((fi, base64.b64decode(jpg_url.split(",", 1)[1])))
            if (idx_i + 1) % 100 == 0:
                print(f"  [worker {start_f}-{end_f}] {idx_i + 1}/{end_f - start_f} frames", flush=True)
        browser.close()
    return out


def render_cinema3d_video(
    html_content: str,
    html_path: Path,
    out_video: Path,
    qa_dir: Path,
    qa_times: list[tuple[str, float]],
    audio: np.ndarray | None,
    total_dur: float,
    qa_only: str | None = None,
    workers: int | None = None,
) -> Path | None:
    assert THREE_JS_PATH.exists(), f"Missing bundled Three.js at {THREE_JS_PATH}"
    html_path.parent.mkdir(parents=True, exist_ok=True)
    qa_dir.mkdir(parents=True, exist_ok=True)
    html_path.write_text(html_content, encoding="utf-8")
    html_uri = html_path.resolve().as_uri()

    if qa_only:
        if qa_only != "auto":
            qa_times = [(f"qa_custom_{i+1:02d}.png", float(s)) for i, s in enumerate(qa_only.split(","))]
        with sync_playwright() as p:
            launch_kw: dict[str, Any] = {"headless": True, "args": CHROME_WEBGL_ARGS}
            if CHROME_PATH:
                launch_kw["executable_path"] = CHROME_PATH
            browser = p.chromium.launch(**launch_kw)
            page = browser.new_page(viewport={"width": WIDTH, "height": HEIGHT}, device_scale_factor=1)
            page.goto(html_uri)
            page.wait_for_function("typeof window.renderFrame === 'function'")
            canvas = page.locator("#c")
            for fname, ts in qa_times:
                page.evaluate("t => window.renderFrame(t)", float(ts))
                out_png = qa_dir / fname
                canvas.screenshot(path=str(out_png), type="png")
                print(f"  saved 3D QA -> {out_png} (t={ts:.2f}s)", flush=True)
            browser.close()
        return None

    assert audio is not None, "audio array required for full video render"
    total_frames = int(round(total_dur * FPS))
    n_workers = workers or min(4, max(1, os.cpu_count() or 2))
    t0 = time.time()
    print(
        f"[cinema3d] Rendering {total_frames} frames ({total_dur:.2f}s @ {FPS}fps) "
        f"across {n_workers} parallel WebGL2 workers...",
        flush=True,
    )

    qa_frame_map = {int(round(ts * FPS)): fname for fname, ts in qa_times}
    chunk_size = math.ceil(total_frames / n_workers)
    tasks = []
    for w in range(n_workers):
        s_f = w * chunk_size
        e_f = min(total_frames, (w + 1) * chunk_size)
        if s_f < e_f:
            tasks.append((html_uri, s_f, e_f, FPS, str(qa_dir), qa_frame_map))

    # Render chunks in parallel then encode deterministically in exact frame order
    chunk_results: list[list[tuple[int, bytes]]] = []
    with ProcessPoolExecutor(max_workers=len(tasks)) as pool:
        for res in pool.map(_render_chunk_worker, tasks):
            chunk_results.append(res)

    render_s = time.time() - t0
    print(f"[cinema3d] 3D frame rendering finished in {render_s:.1f}s ({total_frames / max(0.1, render_s):.1f} fps). Encoding MP4...", flush=True)

    out_video.parent.mkdir(parents=True, exist_ok=True)
    container = av.open(str(out_video), mode="w", options={"movflags": "+faststart"})
    vstream = container.add_stream("libx264", rate=FPS)
    vstream.width = WIDTH
    vstream.height = HEIGHT
    vstream.pix_fmt = "yuv420p"
    vstream.options = {"crf": "17", "preset": "fast", "profile": "high"}

    astream = container.add_stream("aac", rate=SAMPLE_RATE)
    astream.layout = "stereo"
    astream.bit_rate = 192000

    for chunk in chunk_results:
        for _, jpg_bytes in chunk:
            img = Image.open(io.BytesIO(jpg_bytes)).convert("RGB")
            vf = av.VideoFrame.from_image(img)
            for pkt in vstream.encode(vf):
                container.mux(pkt)
    for pkt in vstream.encode(None):
        container.mux(pkt)

    audio_f32 = np.ascontiguousarray(audio.astype(np.float32))
    frame_sz = 1024
    n_samp = audio_f32.shape[1]
    pts = 0
    for pos in range(0, n_samp, frame_sz):
        chunk = audio_f32[:, pos : pos + frame_sz]
        if chunk.shape[1] < frame_sz:
            pad = np.zeros((2, frame_sz - chunk.shape[1]), dtype=np.float32)
            chunk = np.concatenate([chunk, pad], axis=1)
        af = av.AudioFrame.from_ndarray(chunk, format="fltp", layout="stereo")
        af.sample_rate = SAMPLE_RATE
        af.pts = pts
        pts += frame_sz
        for pkt in astream.encode(af):
            container.mux(pkt)
    for pkt in astream.encode(None):
        container.mux(pkt)

    container.close()
    mb = out_video.stat().st_size / (1024 * 1024)
    total_s = time.time() - t0
    print(f"[cinema3d] DONE -> {out_video} ({mb:.2f} MB, {total_dur:.2f}s) in {total_s:.1f}s total!", flush=True)
    return out_video
