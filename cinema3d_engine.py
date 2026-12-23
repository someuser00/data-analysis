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
RENDER_W, RENDER_H = 540, 960  # 540x960 with 4x MSAA = exact 1080x1920 subpixel coverage under crisp 1080x1920 HUD
FPS = 24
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
# 3. Shared Cinema3D Studio v2 JS Runtime (HDR IBL + Architectural Stage + Bloom)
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

  // --- Procedural HDR Studio Softbox IBL Environment (Blender-style reflections!) ---
  function buildStudioEnvMap(renderer, opts = {}) {
    const pmrem = new THREE.PMREMGenerator(renderer);
    pmrem.compileEquirectangularShader();
    const envScene = new THREE.Scene();
    envScene.background = new THREE.Color(opts.envBg || 0x050914);

    // Overhead studio softbox (creates crisp top-edge liquid-metal highlights)
    const addBox = (col, pos, scale, rot = [0, 0, 0]) => {
      const m = new THREE.Mesh(
        new THREE.BoxGeometry(1, 1, 1),
        new THREE.MeshBasicMaterial({ color: col })
      );
      m.position.set(...pos);
      m.scale.set(...scale);
      m.rotation.set(...rot);
      envScene.add(m);
    };

    // Main bright warm-white ceiling softbox + double highlight strips
    addBox(0xfffaf0, [0, 18, 4], [18, 0.5, 14]);
    addBox(0xffffff, [4, 15, 10], [8, 0.4, 3]);
    // Tall cool-cyan architectural left studio light strip (mirrors Blender EEVEE cyan rim!)
    addBox(opts.envLeft || 0x45f0ff, [-16, 7, 2], [0.6, 20, 9], [0, 0.25, 0]);
    // Tall warm-coral/gold right studio rim strip
    addBox(opts.envRight || 0xff627a, [16, 7, 1], [0.6, 18, 8], [0, -0.25, 0]);
    // Front subtle fill diffuser so faces facing camera always catch specular sheen
    addBox(0xdbeafe, [0, 6, 18], [16, 8, 0.5]);
    // Subtle dark architectural floor bounce
    addBox(0x0c1730, [0, -10, 0], [36, 0.5, 36]);

    const rt = pmrem.fromScene(envScene, 0.038);
    pmrem.dispose();
    return rt.texture;
  }

  // --- Procedural High-Craft Canvas PBR Textures ---
  function makeSlateFloorTextures() {
    const sz = 512;
    const cCol = document.createElement("canvas");
    cCol.width = cCol.height = sz;
    const ctxC = cCol.getContext("2d");

    const cRough = document.createElement("canvas");
    cRough.width = cRough.height = sz;
    const ctxR = cRough.getContext("2d");

    // Deep brushed slate base
    ctxC.fillStyle = "#0b1224";
    ctxC.fillRect(0, 0, sz, sz);
    ctxR.fillStyle = "#3a3a3a"; // ~0.23 satin reflective roughness
    ctxR.fillRect(0, 0, sz, sz);

    // Subtle organic stone/brushed grain variation
    for (let i = 0; i < 420; i++) {
      const x = ((i * 73) % sz);
      const y = ((i * 137) % sz);
      const w = 18 + (i * 29 % 64);
      const h = 4 + (i * 17 % 14);
      ctxC.fillStyle = i % 2 === 0 ? "rgba(255,255,255,0.018)" : "rgba(0,0,0,0.04)";
      ctxC.fillRect(x, y, w, h);
      ctxR.fillStyle = i % 2 === 0 ? "rgba(255,255,255,0.06)" : "rgba(0,0,0,0.07)";
      ctxR.fillRect(x, y, w, h);
    }

    // Large architectural slate tile grout seams (2x2 per repeat)
    const step = sz / 2;
    ctxC.strokeStyle = "rgba(56, 189, 248, 0.13)";
    ctxC.lineWidth = 2;
    ctxR.strokeStyle = "#d4d4d4"; // matte seams contrast with glossy tiles!
    ctxR.lineWidth = 4;
    for (let p = 0; p <= sz; p += step) {
      ctxC.beginPath(); ctxC.moveTo(p, 0); ctxC.lineTo(p, sz); ctxC.stroke();
      ctxC.beginPath(); ctxC.moveTo(0, p); ctxC.lineTo(sz, p); ctxC.stroke();
      ctxR.beginPath(); ctxR.moveTo(p, 0); ctxR.lineTo(p, sz); ctxR.stroke();
      ctxR.beginPath(); ctxR.moveTo(0, p); ctxR.lineTo(sz, p); ctxR.stroke();
    }

    const colTex = new THREE.CanvasTexture(cCol);
    const roughTex = new THREE.CanvasTexture(cRough);
    for (const tx of [colTex, roughTex]) {
      tx.wrapS = tx.wrapT = THREE.RepeatWrapping;
      tx.repeat.set(22, 22);
    }
    colTex.encoding = THREE.sRGBEncoding;
    return { map: colTex, roughnessMap: roughTex };
  }

  function makeBrushedMetalTexture(vertical = false) {
    const sz = 256;
    const c = document.createElement("canvas");
    c.width = c.height = sz;
    const ctx = c.getContext("2d");
    ctx.fillStyle = "#525252";
    ctx.fillRect(0, 0, sz, sz);
    for (let i = 0; i < 650; i++) {
      const p = (i * 19) % sz;
      const v = 55 + ((i * 37) % 60);
      ctx.fillStyle = `rgba(${v},${v},${v},0.35)`;
      if (vertical) ctx.fillRect(p, 0, 1 + (i % 2), sz);
      else ctx.fillRect(0, p, sz, 1 + (i % 2));
    }
    const tx = new THREE.CanvasTexture(c);
    tx.wrapS = tx.wrapT = THREE.RepeatWrapping;
    return tx;
  }

  function makeRadialGlowTexture(r, g, b, innerAlpha = 0.85) {
    const sz = 256;
    const c = document.createElement("canvas");
    c.width = c.height = sz;
    const ctx = c.getContext("2d");
    const gr = ctx.createRadialGradient(sz/2, sz/2, 4, sz/2, sz/2, sz/2);
    gr.addColorStop(0.0, `rgba(${r},${g},${b},${innerAlpha})`);
    gr.addColorStop(0.32, `rgba(${r},${g},${b},${innerAlpha * 0.48})`);
    gr.addColorStop(0.68, `rgba(${r},${g},${b},${innerAlpha * 0.14})`);
    gr.addColorStop(1.0, `rgba(${r},${g},${b},0)`);
    ctx.fillStyle = gr;
    ctx.fillRect(0, 0, sz, sz);
    const tx = new THREE.CanvasTexture(c);
    tx.encoding = THREE.sRGBEncoding;
    return tx;
  }

  function makeContactShadowTexture() {
    const sz = 256;
    const c = document.createElement("canvas");
    c.width = c.height = sz;
    const ctx = c.getContext("2d");
    const gr = ctx.createRadialGradient(sz/2, sz/2, 8, sz/2, sz/2, sz/2);
    gr.addColorStop(0.0, "rgba(0,0,0,0.86)");
    gr.addColorStop(0.48, "rgba(0,0,0,0.48)");
    gr.addColorStop(0.80, "rgba(0,0,0,0.12)");
    gr.addColorStop(1.0, "rgba(0,0,0,0)");
    ctx.fillStyle = gr;
    ctx.fillRect(0, 0, sz, sz);
    return new THREE.CanvasTexture(c);
  }

  function addFloorGlowPool(scene, x, z, radius, rgb, opacity = 0.65) {
    const tex = makeRadialGlowTexture(rgb[0], rgb[1], rgb[2], 0.92);
    const mesh = new THREE.Mesh(
      new THREE.PlaneGeometry(radius * 2, radius * 2),
      new THREE.MeshBasicMaterial({
        map: tex,
        transparent: true,
        opacity,
        blending: THREE.AdditiveBlending,
        depthWrite: false,
      })
    );
    mesh.rotation.x = -Math.PI * 0.5;
    mesh.position.set(x, 0.018, z);
    scene.add(mesh);
    return mesh;
  }

  function addContactShadow(scene, x, z, radius, opacity = 0.78) {
    const mesh = new THREE.Mesh(
      new THREE.PlaneGeometry(radius * 2, radius * 2),
      new THREE.MeshBasicMaterial({
        map: makeContactShadowTexture(),
        transparent: true,
        opacity,
        depthWrite: false,
      })
    );
    mesh.rotation.x = -Math.PI * 0.5;
    mesh.position.set(x, 0.012, z);
    scene.add(mesh);
    return mesh;
  }

  function addVolumetricCone(scene, x, y, z, topR, botR, h, color, opacity = 0.06) {
    const c = document.createElement("canvas");
    c.width = 64; c.height = 256;
    const ctx = c.getContext("2d");
    const gr = ctx.createLinearGradient(0, 0, 0, 256);
    gr.addColorStop(0.0, "rgba(255,255,255,0.75)");
    gr.addColorStop(0.5, "rgba(255,255,255,0.22)");
    gr.addColorStop(1.0, "rgba(255,255,255,0)");
    ctx.fillStyle = gr;
    ctx.fillRect(0, 0, 64, 256);
    const alphaTex = new THREE.CanvasTexture(c);
    const geo = new THREE.CylinderGeometry(topR, botR, h, 24, 1, true);
    const mat = new THREE.MeshBasicMaterial({
      color,
      alphaMap: alphaTex,
      transparent: true,
      opacity,
      side: THREE.DoubleSide,
      blending: THREE.AdditiveBlending,
      depthWrite: false,
    });
    const m = new THREE.Mesh(geo, mat);
    m.position.set(x, y, z);
    scene.add(m);
    return m;
  }

  function createStudio(outCanvasId, opts = {}) {
    const outCanvas = document.getElementById(outCanvasId);
    const ctx = outCanvas.getContext("2d", { willReadFrequently: true });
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
    renderer.outputEncoding = THREE.sRGBEncoding;
    renderer.toneMapping = THREE.ACESFilmicToneMapping;
    renderer.toneMappingExposure = opts.exposure || 0.96;
    renderer.shadowMap.enabled = !!opts.shadows;
    renderer.shadowMap.type = THREE.BasicShadowMap;

    // Reusable low-res bloom scratch canvas for true optical glare/bloom!
    const bloomCanvas = document.createElement("canvas");
    bloomCanvas.width = 180;
    bloomCanvas.height = 320;
    const bloomCtx = bloomCanvas.getContext("2d", { willReadFrequently: true });

    const scene = new THREE.Scene();
    const bgHex = opts.bgHex !== undefined ? opts.bgHex : 0x040712;
    scene.background = new THREE.Color(bgHex);
    scene.fog = new THREE.FogExp2(bgHex, opts.fogDensity || 0.0135);

    // Bake HDR Studio Softbox Environment Map once at startup (applied to hero metals/crystal so background floor stays fast!)
    const envTex = buildStudioEnvMap(renderer, opts);

    const camera = new THREE.PerspectiveCamera(opts.fov || 40, W / H, 0.1, 260);

    // 3-point cinema studio lighting + architectural rim accents
    const hemi = new THREE.HemisphereLight(0x94beff, 0x091126, 0.72);
    scene.add(hemi);

    const key = new THREE.DirectionalLight(0xfff2dc, 2.25);
    key.position.set(16, 30, 18);
    key.castShadow = !!opts.shadows;
    scene.add(key);

    const rimCyan = new THREE.PointLight(opts.rimCyanColor || 0x38eff0, 4.4, 72, 1.35);
    rimCyan.position.set(-15, 14, -8);
    scene.add(rimCyan);

    const rimWarm = new THREE.PointLight(opts.rimColor || 0xff3b5c, 4.0, 72, 1.35);
    rimWarm.position.set(15, 11, -10);
    scene.add(rimWarm);

    // Furnished Architectural Slate Studio Floor (fast specular MeshPhongMaterial + brushed seams!)
    const floorTex = makeSlateFloorTextures();
    const floor = new THREE.Mesh(
      new THREE.PlaneGeometry(180, 180),
      new THREE.MeshPhongMaterial({
        map: floorTex.map,
        specular: 0x3b6088,
        shininess: 55,
      })
    );
    floor.rotation.x = -Math.PI / 2;
    scene.add(floor);

    // Furnished Architectural Studio Backdrop: Moody recessed colonnade of obsidian fins!
    const archGroup = new THREE.Group();
    const finMat = new THREE.MeshPhongMaterial({
      color: 0x0c152b,
      specular: 0x385880,
      shininess: 48,
    });
    const stripCyan = new THREE.MeshBasicMaterial({ color: opts.archCyan || 0x155e75 });
    const stripWarm = new THREE.MeshBasicMaterial({ color: opts.archWarm || 0x78440e });
    const finGeo = new THREE.BoxGeometry(1.15, 34, 2.2);
    const stripGeo = new THREE.BoxGeometry(0.085, 29, 0.12);
    const archR = opts.archRadius || 36;
    for (let i = 0; i < 14; i++) {
      const ang = -Math.PI * 0.88 + (i / 13) * Math.PI * 0.76;
      const fx = Math.cos(ang) * archR;
      const fz = Math.sin(ang) * archR - 4;
      const fin = new THREE.Mesh(finGeo, finMat);
      fin.position.set(fx, 17, fz);
      fin.lookAt(0, 17, 0);
      archGroup.add(fin);

      const st = new THREE.Mesh(stripGeo, i % 3 === 0 ? stripWarm : stripCyan);
      st.position.set(fx * 0.96, 15.5, fz * 0.96);
      st.lookAt(0, 15.5, 0);
      archGroup.add(st);
    }
    const ceilingRing = new THREE.Mesh(
      new THREE.TorusGeometry(19, 0.20, 10, 48),
      new THREE.MeshPhongMaterial({ color: 0x162036, specular: 0x64748b, shininess: 70 })
    );
    ceilingRing.rotation.x = Math.PI * 0.5;
    ceilingRing.position.set(0, 26, -2);
    archGroup.add(ceilingRing);
    scene.add(archGroup);

    // Ambient floating soft bokeh motes for cinema depth parallax
    const pCount = 160;
    const pPos = new Float32Array(pCount * 3);
    for (let i = 0; i < pCount; i++) {
      const a = i * 2.39996;
      const r = 4.5 + (i * 19 % 32);
      pPos[i * 3]     = Math.cos(a) * r;
      pPos[i * 3 + 1] = 1.2 + ((i * 37) % 260) * 0.1;
      pPos[i * 3 + 2] = Math.sin(a) * r;
    }
    const pGeo = new THREE.BufferGeometry();
    pGeo.setAttribute("position", new THREE.BufferAttribute(pPos, 3));
    const dust = new THREE.Points(
      pGeo,
      new THREE.PointsMaterial({
        map: makeRadialGlowTexture(180, 240, 255, 0.95),
        size: 0.34,
        transparent: true,
        opacity: 0.45,
        blending: THREE.AdditiveBlending,
        depthWrite: false,
      })
    );
    scene.add(dust);

    const brushedMetalTex = makeBrushedMetalTexture(false);
    return {
      outCanvas, ctx, glCanvas, bloomCanvas, bloomCtx,
      renderer, scene, camera, dust, rimCyan, rimWarm, key,
      archGroup, brushedMetalTex, envTex,
      coneLeftCol: opts.coneLeft || 0x38eff0,
      coneRightCol: opts.coneRight || 0xff6b81,
    };
  }

  function _hexToRgbStr(hex) {
    return `${(hex >> 16) & 255}, ${(hex >> 8) & 255}, ${hex & 255}`;
  }

  function compositeWithBloom(studio, bloomAlpha = 0.22, blurPx = 5) {
    const { outCanvas, ctx, glCanvas, bloomCanvas, bloomCtx } = studio;
    ctx.save();
    ctx.drawImage(glCanvas, 0, 0, W, H);

    // Smooth optical overhead studio spotlight shafts (0.2ms 2D gradient vs full-screen 3D overdraw!)
    ctx.globalCompositeOperation = "lighter";
    const gL = ctx.createLinearGradient(120, 0, 560, 1280);
    gL.addColorStop(0.0, `rgba(${_hexToRgbStr(studio.coneLeftCol)}, 0.085)`);
    gL.addColorStop(0.55, `rgba(${_hexToRgbStr(studio.coneLeftCol)}, 0.025)`);
    gL.addColorStop(1.0, `rgba(${_hexToRgbStr(studio.coneLeftCol)}, 0)`);
    ctx.fillStyle = gL;
    ctx.beginPath(); ctx.moveTo(60, 0); ctx.lineTo(420, 0); ctx.lineTo(780, 1340); ctx.lineTo(0, 1340); ctx.closePath(); ctx.fill();

    const gR = ctx.createLinearGradient(960, 0, 520, 1280);
    gR.addColorStop(0.0, `rgba(${_hexToRgbStr(studio.coneRightCol)}, 0.075)`);
    gR.addColorStop(0.55, `rgba(${_hexToRgbStr(studio.coneRightCol)}, 0.022)`);
    gR.addColorStop(1.0, `rgba(${_hexToRgbStr(studio.coneRightCol)}, 0)`);
    ctx.fillStyle = gR;
    ctx.beginPath(); ctx.moveTo(660, 0); ctx.lineTo(1020, 0); ctx.lineTo(1080, 1340); ctx.lineTo(300, 1340); ctx.closePath(); ctx.fill();

    // Sample optical bloom from outCanvas (already in CPU RAM!) -> zero second WebGL readback!
    bloomCtx.clearRect(0, 0, bloomCanvas.width, bloomCanvas.height);
    bloomCtx.filter = `brightness(1.22) contrast(1.45) blur(${Math.min(6, blurPx)}px)`;
    bloomCtx.drawImage(outCanvas, 0, 0, bloomCanvas.width, bloomCanvas.height);
    bloomCtx.filter = "none";
    ctx.globalAlpha = bloomAlpha * 0.72;
    ctx.drawImage(bloomCanvas, 0, 0, W, H);
    ctx.restore();
  }

  function evalCameraRig(camera, shots, t, shakeEvents = []) {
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
    let px = lerp(a.pos[0], b.pos[0], u) + Math.sin(t * 0.85) * 0.12;
    let py = lerp(a.pos[1], b.pos[1], u) + Math.cos(t * 0.65) * 0.08;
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
    const geo = new THREE.OctahedronGeometry(0.28, 0);
    for (let i = 0; i < count; i++) {
      const mat = new THREE.MeshStandardMaterial({
        color: colors[i % colors.length],
        emissive: colors[i % colors.length],
        emissiveIntensity: 0.9,
        metalness: 0.85,
        roughness: 0.12,
        transparent: true,
        opacity: 0.96,
      });
      const m = new THREE.Mesh(geo, mat);
      m.scale.set(0.6 + (i % 3) * 0.35, 1.3 + (i % 4) * 0.25, 0.32);
      const ang = (i / count) * Math.PI * 2 + (i % 5) * 0.21;
      const spd = 3.0 + ((i * 37) % 55) * 0.12;
      shards.push({
        mesh: m,
        ox: centerVec3.x + ((i * 23 % 20) - 10) * 0.14,
        oy: centerVec3.y + ((i * 17 % 20) - 10) * 0.14,
        oz: centerVec3.z + ((i * 31 % 20) - 10) * 0.14,
        vx: Math.cos(ang) * spd,
        vy: 1.8 + ((i * 29) % 40) * 0.12,
        vz: Math.sin(ang) * spd,
        rx: (i % 2 ? 1 : -1) * (4.5 + i % 6),
        ry: (i % 3 ? 1 : -1) * (3.5 + i % 5),
      });
      group.add(m);
    }
    group.visible = false;
    scene.add(group);

    return {
      update(t, shatterT) {
        const dt = t - shatterT;
        if (dt < 0 || dt > 2.4) { group.visible = false; return; }
        group.visible = true;
        const fade = clamp(1 - dt / 2.4, 0, 1);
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

  // Broadcast frosted obsidian glass panel with top specular bevel + fast layered drop shadow
  function drawGlassPanel(ctx, x, y, w, h, r, borderCol, bgTop = "rgba(10, 17, 34, 0.88)", bgBot = "rgba(5, 9, 20, 0.94)") {
    // Fast layered obsidian shadow (0ms vs 45px CPU Gaussian shadowBlur!)
    rrect(ctx, x - 3, y + 6, w + 6, h + 6, r + 3);
    ctx.fillStyle = "rgba(0, 0, 0, 0.28)";
    ctx.fill();
    rrect(ctx, x - 1, y + 3, w + 2, h + 3, r + 1);
    ctx.fillStyle = "rgba(0, 0, 0, 0.36)";
    ctx.fill();

    rrect(ctx, x, y, w, h, r);
    const g = ctx.createLinearGradient(x, y, x, y + h);
    g.addColorStop(0, bgTop);
    g.addColorStop(1, bgBot);
    ctx.fillStyle = g;
    ctx.fill();

    rrect(ctx, x, y, w, h, r);
    ctx.strokeStyle = borderCol;
    ctx.lineWidth = 2.0;
    ctx.stroke();

    // Specular 1px top highlight sheen (Apple/Broadcast glass craft!)
    ctx.beginPath();
    ctx.moveTo(x + r, y + 1.2);
    ctx.lineTo(x + w - r, y + 1.2);
    ctx.strokeStyle = "rgba(255, 255, 255, 0.24)";
    ctx.lineWidth = 1.5;
    ctx.stroke();
  }

  function drawVignette(ctx) {
    const topG = ctx.createLinearGradient(0, 0, 0, 410);
    topG.addColorStop(0, "rgba(3, 6, 15, 0.88)");
    topG.addColorStop(0.62, "rgba(3, 6, 15, 0.44)");
    topG.addColorStop(1, "rgba(3, 6, 15, 0)");
    ctx.fillStyle = topG;
    ctx.fillRect(0, 0, W, 410);

    const botG = ctx.createLinearGradient(0, 1300, 0, H);
    botG.addColorStop(0, "rgba(3, 6, 15, 0)");
    botG.addColorStop(0.32, "rgba(3, 6, 15, 0.56)");
    botG.addColorStop(1, "rgba(3, 6, 15, 0.94)");
    ctx.fillStyle = botG;
    ctx.fillRect(0, 1300, W, H - 1300);
  }

  function drawTopHUD(ctx, cfg) {
    const badgeCol = cfg.badgeColor || "#38EFF0";
    drawGlassPanel(ctx, 56, 74, cfg.badgeW || 268, 52, 13, badgeCol);
    ctx.font = "900 26px 'Liberation Sans', sans-serif";
    ctx.fillStyle = badgeCol;
    ctx.textAlign = "left";
    ctx.textBaseline = "middle";
    ctx.fillText(cfg.seriesBadge, 76, 101);

    if (cfg.tagRight) {
      const rw = cfg.tagRightW || 276;
      drawGlassPanel(ctx, 904 - rw, 74, rw, 52, 13, "rgba(148, 163, 184, 0.36)");
      ctx.font = "700 20px 'Liberation Sans', sans-serif";
      ctx.fillStyle = "#CBD5E1";
      ctx.textAlign = "center";
      ctx.fillText(cfg.tagRight, 904 - rw * 0.5, 101);
    }

    // 2-tier contrast hook stat with crisp dark drop offset
    ctx.textAlign = "left";
    ctx.font = "900 66px 'Liberation Sans', sans-serif";
    const lw = ctx.measureText(cfg.leftStat).width;
    ctx.fillStyle = "rgba(0, 0, 0, 0.72)";
    ctx.fillText(cfg.leftStat, 58, 191);
    ctx.fillStyle = cfg.leftColor || "#FFFFFF";
    ctx.fillText(cfg.leftStat, 56, 188);

    ctx.font = "800 38px 'Liberation Sans', sans-serif";
    ctx.fillStyle = "#94A3B8";
    ctx.fillText("vs", 56 + lw + 18, 190);
    const vw = ctx.measureText("vs").width;

    ctx.font = "900 66px 'Liberation Sans', sans-serif";
    ctx.fillStyle = "rgba(0, 0, 0, 0.72)";
    ctx.fillText(cfg.rightStat, 58 + lw + 18 + vw + 18, 191);
    ctx.fillStyle = cfg.rightColor || "#FF3B5C";
    ctx.fillText(cfg.rightStat, 56 + lw + 18 + vw + 18, 188);

    ctx.font = "800 30px 'Liberation Sans', sans-serif";
    ctx.fillStyle = "rgba(0, 0, 0, 0.65)";
    ctx.fillText(cfg.subhead, 58, 248);
    ctx.fillStyle = "#F1F5F9";
    ctx.fillText(cfg.subhead, 56, 246);

    if (cfg.telemetryLeft || cfg.telemetryRight) {
      drawGlassPanel(ctx, 56, 282, 848, 60, 14, cfg.telemetryBorder || "rgba(56, 239, 240, 0.42)");
      ctx.font = "800 22px 'Liberation Sans', sans-serif";
      ctx.fillStyle = "#CBD5E1";
      ctx.textAlign = "left";
      ctx.fillText(cfg.telemetryLeft || "", 78, 313);
      ctx.font = "900 29px 'Liberation Mono', monospace";
      ctx.fillStyle = cfg.telemetryRightColor || "#38EFF0";
      ctx.textAlign = "right";
      ctx.fillText(cfg.telemetryRight || "", 882, 313);
      ctx.textAlign = "left";
    }
  }

  function drawSubtitlePill(ctx, t, subs, accent = "#38EFF0", accentBg = "rgba(56, 239, 240, 0.24)") {
    let sub = subs[subs.length - 1];
    for (const s of subs) { if (t >= s.t0 && t <= s.t1) { sub = s; break; } }
    if (!sub) return;
    const yCenter = 1566;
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
    drawGlassPanel(ctx, 56, boxY, 848, boxH, 18, accent);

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
          rrect(ctx, x - 7, ly - 22, ww + 14, 44, 9);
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

  function drawProjectedTag(ctx, pt, title, sub, borderCol, fillCol = "rgba(8, 14, 28, 0.90)") {
    drawProjectedTags(ctx, [{ pt, title, sub, borderCol, fillCol }]);
  }

  function drawProjectedTags(ctx, items) {
    const placed = [];
    for (const it of items) {
      const pt = it.pt;
      if (!pt || !pt.visible || pt.x < -40 || pt.x > W + 40 || pt.y < 180 || pt.y > 1420) continue;
      ctx.font = "900 24px 'Liberation Sans', sans-serif";
      const w1 = ctx.measureText(it.title).width;
      ctx.font = "700 18px 'Liberation Sans', sans-serif";
      const w2 = it.sub ? ctx.measureText(it.sub).width : 0;
      const bw = Math.max(132, Math.max(w1, w2) + 32);
      const bh = it.sub ? 64 : 42;
      const bx = clamp(pt.x - bw * 0.5, 56, 904 - bw);
      const by = clamp(pt.y - bh - 20, 362, 1272 - bh);
      placed.push({ ...it, bw, bh, bx, by, ax: clamp(pt.x, 56, 904), ay: clamp(pt.y, 370, 1298) });
    }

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
      const lx = clamp(p.ax, p.bx + 14, p.bx + p.bw - 14);
      const ly = p.ay >= p.by + p.bh ? p.by + p.bh : p.by;
      // Sleek hairline leader + glowing pinpoint anchor
      ctx.strokeStyle = p.borderCol;
      ctx.lineWidth = 2.0;
      ctx.beginPath();
      ctx.moveTo(lx, ly);
      ctx.lineTo(p.ax, p.ay);
      ctx.stroke();

      ctx.beginPath();
      ctx.arc(p.ax, p.ay, 8.5, 0, Math.PI * 2);
      ctx.fillStyle = "rgba(255,255,255,0.18)";
      ctx.fill();
      ctx.beginPath();
      ctx.arc(p.ax, p.ay, 4.8, 0, Math.PI * 2);
      ctx.fillStyle = p.borderCol;
      ctx.fill();

      drawGlassPanel(
        ctx, p.bx, p.by, p.bw, p.bh, 12, p.borderCol,
        p.fillCol || "rgba(10, 18, 36, 0.92)",
        p.fillCol || "rgba(5, 9, 22, 0.95)"
      );

      ctx.textAlign = "center";
      ctx.textBaseline = "middle";
      ctx.font = "900 24px 'Liberation Sans', sans-serif";
      ctx.fillStyle = "#FFFFFF";
      ctx.fillText(p.title, p.bx + p.bw * 0.5, p.sub ? p.by + 23 : p.by + p.bh * 0.5);
      if (p.sub) {
        ctx.font = "800 18px 'Liberation Sans', sans-serif";
        ctx.fillStyle = p.borderCol;
        ctx.fillText(p.sub, p.bx + p.bw * 0.5, p.by + 48);
      }
      ctx.restore();
    }
  }

  // =========================================================================
  // STUDIO v3: 720x1280 4x-MSAA Custom GLSL Shaders + Blender Mesh Decoder + Full-Bleed Minimal Cinema UI
  // =========================================================================
  function _b64ToBytes(b64) {
    const bin = atob(b64);
    const arr = new Uint8Array(bin.length);
    for (let i = 0; i < bin.length; i++) arr[i] = bin.charCodeAt(i);
    return arr;
  }

  function unpackBlenderMesh(m) {
    const pRaw = _b64ToBytes(m.pos);
    const pU16 = new Uint16Array(pRaw.buffer, pRaw.byteOffset, m.vCount * 3);
    const pos = new Float32Array(m.vCount * 3);
    const sx = (m.bmax[0] - m.bmin[0]) / 65535.0;
    const sy = (m.bmax[1] - m.bmin[1]) / 65535.0;
    const sz = (m.bmax[2] - m.bmin[2]) / 65535.0;
    for (let i = 0; i < m.vCount; i++) {
      const k = i * 3;
      pos[k]     = m.bmin[0] + pU16[k] * sx;
      pos[k + 1] = m.bmin[1] + pU16[k + 1] * sy;
      pos[k + 2] = m.bmin[2] + pU16[k + 2] * sz;
    }
    const nRaw = _b64ToBytes(m.norm);
    const nI8 = new Int8Array(nRaw.buffer, nRaw.byteOffset, m.vCount * 3);
    const norm = new Float32Array(m.vCount * 3);
    for (let i = 0; i < m.vCount * 3; i++) norm[i] = nI8[i] / 127.0;

    const iRaw = _b64ToBytes(m.idx);
    const idx = m.u32
      ? new Uint32Array(iRaw.buffer, iRaw.byteOffset, m.iCount)
      : new Uint16Array(iRaw.buffer, iRaw.byteOffset, m.iCount);

    const geo = new THREE.BufferGeometry();
    geo.setAttribute("position", new THREE.BufferAttribute(pos, 3));
    geo.setAttribute("normal", new THREE.BufferAttribute(norm, 3));
    geo.setIndex(new THREE.BufferAttribute(idx, 1));
    return geo;
  }

  // Fast 720x1280 4x-MSAA Cinema Studio (runs ~200ms/frame with Custom GLSL shaders!)
  function createCinemaV3(outCanvasId, opts = {}) {
    const outCanvas = document.getElementById(outCanvasId);
    const ctx = outCanvas.getContext("2d", { willReadFrequently: true });
    ctx.imageSmoothingEnabled = true;
    ctx.imageSmoothingQuality = "high";

    const v3W = opts.rw || 576, v3H = opts.rh || 1024;
    const glCanvas = document.createElement("canvas");
    glCanvas.width = v3W;
    glCanvas.height = v3H;
    const renderer = new THREE.WebGLRenderer({
      canvas: glCanvas,
      antialias: true,
      preserveDrawingBuffer: true,
      powerPreference: "high-performance",
    });
    renderer.setSize(v3W, v3H, false);

    const bloomCanvas = document.createElement("canvas");
    bloomCanvas.width = 180;
    bloomCanvas.height = 320;
    const bloomCtx = bloomCanvas.getContext("2d", { willReadFrequently: true });

    const scene = new THREE.Scene();
    const bgHex = opts.bgHex !== undefined ? opts.bgHex : 0x03060f;
    scene.background = new THREE.Color(bgHex);
    scene.fog = new THREE.FogExp2(bgHex, opts.fogDensity || 0.012);

    const camera = new THREE.PerspectiveCamera(opts.fov || 40, W / H, 0.08, 220);

    return {
      outCanvas, ctx, glCanvas, bloomCanvas, bloomCtx,
      renderer, scene, camera,
      coneLeftCol: opts.coneLeft || 0x38eff0,
      coneRightCol: opts.coneRight || 0xff3b5c,
    };
  }

  // Custom GLSL 1: Medical X-Ray / MRI Fresnel Hologram Shader (Iron Man / Zack D. Films look!)
  function makeXRayShader(opts = {}) {
    return new THREE.ShaderMaterial({
      uniforms: {
        uColor:   { value: new THREE.Color(opts.color !== undefined ? opts.color : 0x38eff0) },
        uCore:    { value: new THREE.Color(opts.core  !== undefined ? opts.core  : 0x08203e) },
        uTime:    { value: 0 },
        uOpacity: { value: opts.opacity !== undefined ? opts.opacity : 0.72 },
        uScanY:   { value: 99.0 },
        uPower:   { value: opts.power !== undefined ? opts.power : 2.1 },
      },
      vertexShader: `
        varying vec3 vNorm; varying vec3 vViewPos; varying vec3 vWorldPos;
        void main() {
          vec4 wp = modelMatrix * vec4(position, 1.0);
          vWorldPos = wp.xyz;
          vNorm = normalize(normalMatrix * normal);
          vec4 mv = viewMatrix * wp;
          vViewPos = -mv.xyz;
          gl_Position = projectionMatrix * mv;
        }
      `,
      fragmentShader: `
        uniform vec3 uColor; uniform vec3 uCore; uniform float uTime;
        uniform float uOpacity; uniform float uScanY; uniform float uPower;
        varying vec3 vNorm; varying vec3 vViewPos; varying vec3 vWorldPos;
        void main() {
          vec3 N = normalize(vNorm);
          vec3 V = normalize(vViewPos);
          float ndv = abs(dot(N, V));
          float fres = pow(1.0 - ndv, uPower);
          float scanlines = 0.84 + 0.16 * sin(vWorldPos.y * 42.0 - uTime * 5.0);
          float slice = exp(-pow((vWorldPos.y - uScanY) * 6.5, 2.0));
          vec3 col = mix(uCore, uColor * 1.45, fres) * scanlines;
          col += vec3(0.55, 0.92, 1.0) * slice * 0.65;
          float alpha = clamp((0.10 + fres * 0.88) * uOpacity + slice * 0.25, 0.0, 1.0);
          gl_FragColor = vec4(col, alpha);
        }
      `,
      transparent: true,
      depthWrite: false,
      blending: THREE.AdditiveBlending,
      side: THREE.DoubleSide,
    });
  }

  // Custom GLSL 2: Living Anatomical Heart Organ Shader (Real Systolic Wave + SSS + CT Laser Slice + Stress-Echo Heatmap!)
  function makeCardiacOrganShader(opts = {}) {
    return new THREE.ShaderMaterial({
      uniforms: {
        uBaseCol:   { value: new THREE.Color(opts.baseColor   !== undefined ? opts.baseColor   : 0x9e1b32) },
        uStressCol: { value: new THREE.Color(opts.stressColor !== undefined ? opts.stressColor : 0xff2a4d) },
        uRimCol:    { value: new THREE.Color(opts.rimColor    !== undefined ? opts.rimColor    : 0x38eff0) },
        uTime:      { value: 0 },
        uBeatPhase: { value: 0 },
        uBeatAmp:   { value: opts.beatAmp !== undefined ? opts.beatAmp : 0.075 },
        uStress:    { value: 0 },
        uScanY:     { value: 99.0 },
        uEchoAngle: { value: -99.0 },
      },
      vertexShader: `
        uniform float uBeatPhase; uniform float uBeatAmp;
        varying vec3 vNorm; varying vec3 vViewPos; varying vec3 vWorldPos; varying vec3 vLocalPos;
        void main() {
          vLocalPos = position;
          // Physiological lub-dub propagation wave from upper atria down to ventricular apex!
          float waveDelay = (1.0 - position.y) * 0.45;
          float lub = pow(max(0.0, sin((uBeatPhase - waveDelay) * 6.28318)), 4.0);
          float dub = 0.45 * pow(max(0.0, sin((uBeatPhase - waveDelay - 0.28) * 6.28318)), 6.0);
          float disp = (lub + dub) * uBeatAmp;
          vec3 p = position + normal * disp;
          vec4 wp = modelMatrix * vec4(p, 1.0);
          vWorldPos = wp.xyz;
          vNorm = normalize(normalMatrix * normal);
          vec4 mv = viewMatrix * wp;
          vViewPos = -mv.xyz;
          gl_Position = projectionMatrix * mv;
        }
      `,
      fragmentShader: `
        uniform vec3 uBaseCol; uniform vec3 uStressCol; uniform vec3 uRimCol;
        uniform float uTime; uniform float uStress; uniform float uScanY; uniform float uEchoAngle;
        varying vec3 vNorm; varying vec3 vViewPos; varying vec3 vWorldPos; varying vec3 vLocalPos;
        void main() {
          vec3 N = normalize(vNorm);
          vec3 V = normalize(vViewPos);
          vec3 L1 = normalize(vec3(0.55, 0.85, 0.70));
          vec3 L2 = normalize(vec3(-0.85, 0.25, -0.35));
          float diff1 = max(dot(N, L1), 0.0);
          float diff2 = max(dot(N, L2), 0.0);
          float wrap = max(0.0, (dot(N, L1) + 0.45) / 1.45);
          // Controlled wet myocardial dual-lobe specular sheen (rich ruby, zero blown white blob!)
          vec3 H1 = normalize(L1 + V);
          float spec = pow(max(dot(N, H1), 0.0), 48.0) * 0.56 + pow(max(dot(N, H1), 0.0), 12.0) * 0.16;
          float fres = pow(1.0 - max(dot(N, V), 0.0), 2.6);

          // Subtle organic muscle-fiber micro-striation
          float fiber = 0.92 + 0.08 * sin(vLocalPos.x * 22.0 + vLocalPos.y * 14.0 + sin(vLocalPos.z * 12.0));

          // Convert sRGB color uniforms to linear before PBR lighting (prevents double-gamma pastel wash!)
          vec3 baseLin = pow(uBaseCol, vec3(2.2));
          vec3 stressLin = pow(uStressCol, vec3(2.2));
          vec3 rimLin = pow(uRimCol, vec3(2.2));

          // Ischemic stress-echo thermal wall hotspot on anterior-left ventricle during >90s twist!
          float ischMask = smoothstep(0.05, 0.65, vLocalPos.x - vLocalPos.y * 0.35) * uStress;
          vec3 tissue = mix(baseLin, stressLin * 1.35, ischMask * 0.80) * fiber;

          // Deep arterial ruby subsurface scatter + crisp diagnostic rim
          vec3 sss = tissue * wrap * 0.42 + vec3(0.24, 0.012, 0.025) * fres * (1.0 - uStress * 0.4);
          vec3 rimGlow = mix(rimLin, vec3(1.0, 0.14, 0.24), uStress) * fres * (0.38 + 0.48 * uStress);

          // Razor-sharp sweeping CT-Scan laser slice plane!
          float scan = exp(-pow((vWorldPos.y - uScanY) * 16.0, 2.0));
          vec3 scanCol = mix(vec3(0.18, 0.92, 1.0), vec3(1.0, 0.18, 0.32), uStress) * scan * 0.95;

          // Stress-echo ultrasound sweep wedge highlight
          float echoHit = 0.0;
          if (uEchoAngle > -50.0) {
            float ang = atan(vLocalPos.x, vLocalPos.z);
            float dAng = abs(sin((ang - uEchoAngle) * 0.5));
            echoHit = exp(-dAng * dAng * 48.0) * uStress;
          }
          vec3 echoCol = vec3(1.0, 0.62, 0.08) * echoHit * 1.15 * (0.7 + 0.3 * sin(vLocalPos.y * 36.0 - uTime * 14.0));

          vec3 col = tissue * (0.12 + 0.95 * diff1 + 0.25 * diff2) + sss * 0.35 + vec3(1.0, 0.88, 0.90) * spec * 0.44 + rimGlow + scanCol + echoCol;
          col = (col * (2.51 * col + 0.03)) / (col * (2.43 * col + 0.59) + 0.14);
          gl_FragColor = vec4(pow(clamp(col, 0.0, 1.0), vec3(1.0 / 2.2)), 1.0);
        }
      `,
    });
  }

  // Custom GLSL 3: Analytical 3-Softbox Liquid-Metal & Studio Material Shader (10x faster than MeshStandardMaterial!)
  function makeCinemaMetalShader(opts = {}) {
    return new THREE.ShaderMaterial({
      uniforms: {
        uColor:     { value: new THREE.Color(opts.color !== undefined ? opts.color : 0xd4a24c) },
        uEmissive:  { value: new THREE.Color(opts.emissive !== undefined ? opts.emissive : 0x000000) },
        uRimLeft:   { value: new THREE.Color(opts.rimLeft !== undefined ? opts.rimLeft : 0x38eff0) },
        uRimRight:  { value: new THREE.Color(opts.rimRight !== undefined ? opts.rimRight : 0xff6b81) },
        uMetal:     { value: opts.metalness !== undefined ? opts.metalness : 0.88 },
        uRough:     { value: opts.roughness !== undefined ? opts.roughness : 0.22 },
        uOpacity:   { value: opts.opacity !== undefined ? opts.opacity : 1.0 },
      },
      vertexShader: `
        varying vec3 vNorm; varying vec3 vViewPos; varying vec3 vWorldPos;
        void main() {
          vec4 wp = modelMatrix * vec4(position, 1.0);
          vWorldPos = wp.xyz;
          vNorm = normalize(normalMatrix * normal);
          vec4 mv = viewMatrix * wp;
          vViewPos = -mv.xyz;
          gl_Position = projectionMatrix * mv;
        }
      `,
      fragmentShader: `
        uniform vec3 uColor; uniform vec3 uEmissive; uniform vec3 uRimLeft; uniform vec3 uRimRight;
        uniform float uMetal; uniform float uRough; uniform float uOpacity;
        varying vec3 vNorm; varying vec3 vViewPos; varying vec3 vWorldPos;
        void main() {
          vec3 N = normalize(vNorm);
          vec3 V = normalize(vViewPos);
          vec3 R = reflect(-V, N);

          vec3 baseLin = pow(uColor, vec3(2.2));
          vec3 emLin   = pow(uEmissive, vec3(2.2));
          vec3 rlLin   = pow(uRimLeft, vec3(2.2));
          vec3 rrLin   = pow(uRimRight, vec3(2.2));

          // Analytical 3-softbox studio reflection (mirrors Blender EEVEE softboxes at 0.1ms!)
          float topSoft  = smoothstep(0.35, 0.90, R.y) * 1.45;
          float leftStrip = pow(max(0.0, -R.x * 0.85 + R.y * 0.35), 4.0) * 1.25;
          float rightStrip = pow(max(0.0, R.x * 0.85 + R.y * 0.30), 4.0) * 1.15;
          float frontFill = max(0.0, dot(N, normalize(vec3(0.35, 0.85, 0.65))));
          float shininess = mix(96.0, 14.0, uRough);
          vec3 H = normalize(normalize(vec3(0.45, 0.90, 0.55)) + V);
          float spec = pow(max(dot(N, H), 0.0), shininess) * (1.2 - uRough * 0.65);
          float fres = pow(1.0 - max(dot(N, V), 0.0), 3.0);

          float grain = 0.94 + 0.06 * sin(vWorldPos.x * 38.0 + vWorldPos.z * 38.0 + vWorldPos.y * 12.0);
          vec3 base = baseLin * grain;
          vec3 envSpec = vec3(1.0, 0.95, 0.88) * topSoft + rlLin * leftStrip + rrLin * rightStrip;

          vec3 diffCol = base * (1.0 - uMetal * 0.72) * (0.14 + 0.86 * frontFill);
          vec3 metalCol = mix(vec3(1.0), base * 1.45, uMetal) * (envSpec * 0.55 + spec * 0.85);
          vec3 col = diffCol + metalCol + mix(rlLin, rrLin, 0.5) * fres * 0.25 + emLin;

          col = (col * (2.51 * col + 0.03)) / (col * (2.43 * col + 0.59) + 0.14);
          gl_FragColor = vec4(pow(clamp(col, 0.0, 1.0), vec3(1.0 / 2.2)), uOpacity);
        }
      `,
      transparent: (opts.opacity !== undefined && opts.opacity < 0.99),
      side: opts.doubleSide ? THREE.DoubleSide : THREE.FrontSide,
    });
  }

  // Custom GLSL 4: Warm Organic Gourmet Shader (Brioche Bun Gradient / Seared Patty / Melted Cheese / Crisp Lettuce)
  function makeOrganicFoodShader(opts = {}) {
    return new THREE.ShaderMaterial({
      uniforms: {
        uTopCol:  { value: new THREE.Color(opts.topColor !== undefined ? opts.topColor : 0x9c4a12) },
        uBotCol:  { value: new THREE.Color(opts.botColor !== undefined ? opts.botColor : 0xe0a24a) },
        uSpec:    { value: opts.spec !== undefined ? opts.spec : 0.45 },
        uRough:   { value: opts.rough !== undefined ? opts.rough : 0.42 },
        uGrain:   { value: opts.grain !== undefined ? opts.grain : 0.08 },
      },
      vertexShader: `
        varying vec3 vNorm; varying vec3 vViewPos; varying vec3 vLocal;
        void main() {
          vLocal = position;
          vNorm = normalize(normalMatrix * normal);
          vec4 mv = modelViewMatrix * vec4(position, 1.0);
          vViewPos = -mv.xyz;
          gl_Position = projectionMatrix * mv;
        }
      `,
      fragmentShader: `
        uniform vec3 uTopCol; uniform vec3 uBotCol; uniform float uSpec; uniform float uRough; uniform float uGrain;
        varying vec3 vNorm; varying vec3 vViewPos; varying vec3 vLocal;
        void main() {
          vec3 N = normalize(vNorm);
          vec3 V = normalize(vViewPos);
          vec3 L1 = normalize(vec3(0.55, 0.92, 0.65));
          vec3 L2 = normalize(vec3(-0.75, 0.35, -0.45));
          float diff = max(dot(N, L1), 0.0);
          float wrap = max(0.0, (dot(N, L1) + 0.45) / 1.45);
          float back = max(dot(N, L2), 0.0);
          vec3 H = normalize(L1 + V);
          float sp = pow(max(dot(N, H), 0.0), mix(52.0, 10.0, uRough)) * uSpec;
          float fres = pow(1.0 - max(dot(N, V), 0.0), 2.8);
          float g = 1.0 + uGrain * sin(vLocal.x * 28.0 + vLocal.z * 23.0) * cos(vLocal.y * 19.0);
          vec3 topLin = pow(uTopCol, vec3(2.2));
          vec3 botLin = pow(uBotCol, vec3(2.2));
          vec3 base = mix(botLin, topLin, smoothstep(-0.15, 0.55, vLocal.y)) * g;
          vec3 col = base * (0.16 + 0.88 * diff + 0.20 * wrap + 0.22 * back) + vec3(1.0, 0.94, 0.82) * sp * 0.72 + vec3(1.0, 0.75, 0.40) * fres * 0.16;
          col = (col * (2.51 * col + 0.03)) / (col * (2.43 * col + 0.59) + 0.14);
          gl_FragColor = vec4(pow(clamp(col, 0.0, 1.0), vec3(1.0 / 2.2)), 1.0);
        }
      `,
    });
  }

  // Custom GLSL 5: Luminous Traveling Energy Pulse Ribbon Shader (3D ECG / Flowing Arteries / Time Helix!)
  function makeEnergyRibbonShader(opts = {}) {
    return new THREE.ShaderMaterial({
      uniforms: {
        uColor:   { value: new THREE.Color(opts.color !== undefined ? opts.color : 0x38eff0) },
        uHotCol:  { value: new THREE.Color(opts.hotColor !== undefined ? opts.hotColor : 0xffffff) },
        uTime:    { value: 0 },
        uSpeed:   { value: opts.speed !== undefined ? opts.speed : 2.8 },
        uOpacity: { value: opts.opacity !== undefined ? opts.opacity : 0.92 },
      },
      vertexShader: `
        varying vec2 vUv; varying vec3 vNorm; varying vec3 vViewPos;
        void main() {
          vUv = uv;
          vNorm = normalize(normalMatrix * normal);
          vec4 mv = modelViewMatrix * vec4(position, 1.0);
          vViewPos = -mv.xyz;
          gl_Position = projectionMatrix * mv;
        }
      `,
      fragmentShader: `
        uniform vec3 uColor; uniform vec3 uHotCol; uniform float uTime; uniform float uSpeed; uniform float uOpacity;
        varying vec2 vUv; varying vec3 vNorm; varying vec3 vViewPos;
        void main() {
          float pulse = pow(0.5 + 0.5 * sin(vUv.x * 18.0 - uTime * uSpeed * 3.14159), 6.0);
          float core = 0.65 + 0.35 * abs(dot(normalize(vNorm), normalize(vViewPos)));
          vec3 col = mix(uColor * (0.95 + core * 0.45), uHotCol * 1.45, pulse * 0.72);
          gl_FragColor = vec4(col, uOpacity);
        }
      `,
      transparent: true,
      blending: THREE.AdditiveBlending,
      depthWrite: false,
      side: THREE.DoubleSide,
    });
  }

  // Camera rig with cinema banking roll support (`roll` in radians)
  function evalCameraRigV3(camera, shots, t, shakeEvents = []) {
    let a = shots[0], b = shots[shots.length - 1];
    for (let i = 0; i < shots.length - 1; i++) {
      if (t >= shots[i].t && t <= shots[i + 1].t) { a = shots[i]; b = shots[i + 1]; break; }
      if (t < shots[0].t) { a = b = shots[0]; break; }
    }
    const span = Math.max(0.001, b.t - a.t);
    const u = a === b ? 0 : easeInOutCubic(clamp((t - a.t) / span, 0, 1));
    let px = lerp(a.pos[0], b.pos[0], u) + Math.sin(t * 0.75) * 0.08;
    let py = lerp(a.pos[1], b.pos[1], u) + Math.cos(t * 0.58) * 0.05;
    let pz = lerp(a.pos[2], b.pos[2], u);
    let tx = lerp(a.target[0], b.target[0], u);
    let ty = lerp(a.target[1], b.target[1], u);
    let tz = lerp(a.target[2], b.target[2], u);
    let fov = lerp(a.fov || 40, b.fov || 40, u);
    let roll = lerp(a.roll || 0, b.roll || 0, u);

    for (const [ts, dur, amp] of shakeEvents) {
      if (t >= ts && t < ts + dur) {
        const dec = 1 - (t - ts) / dur;
        px += Math.sin(t * 92) * amp * dec;
        py += Math.cos(t * 78) * amp * 0.75 * dec;
        roll += Math.sin(t * 64) * amp * 0.08 * dec;
      }
    }
    camera.fov = fov;
    camera.position.set(px, py, pz);
    camera.up.set(Math.sin(roll), Math.cos(roll), 0);
    camera.lookAt(tx, ty, tz);
    camera.updateProjectionMatrix();
    camera.updateMatrixWorld();
  }

  // Full-Bleed Cinema V3 Compositor (720x1280 4x-MSAA -> 1080x1920 + Optical Bloom + Subtle Light Shafts + Soft Edge Vignette)
  function compositeV3(studio, bloomAlpha = 0.28, blurPx = 5) {
    const { outCanvas, ctx, glCanvas, bloomCanvas, bloomCtx } = studio;
    ctx.save();
    ctx.drawImage(glCanvas, 0, 0, W, H);

    // Subtle cinema studio light shafts
    ctx.globalCompositeOperation = "lighter";
    const gL = ctx.createLinearGradient(80, 0, 520, 1180);
    gL.addColorStop(0.0, `rgba(${_hexToRgbStr(studio.coneLeftCol)}, 0.065)`);
    gL.addColorStop(0.55, `rgba(${_hexToRgbStr(studio.coneLeftCol)}, 0.018)`);
    gL.addColorStop(1.0, `rgba(${_hexToRgbStr(studio.coneLeftCol)}, 0)`);
    ctx.fillStyle = gL;
    ctx.beginPath(); ctx.moveTo(40, 0); ctx.lineTo(390, 0); ctx.lineTo(740, 1280); ctx.lineTo(0, 1280); ctx.closePath(); ctx.fill();

    const gR = ctx.createLinearGradient(1000, 0, 560, 1180);
    gR.addColorStop(0.0, `rgba(${_hexToRgbStr(studio.coneRightCol)}, 0.060)`);
    gR.addColorStop(0.55, `rgba(${_hexToRgbStr(studio.coneRightCol)}, 0.016)`);
    gR.addColorStop(1.0, `rgba(${_hexToRgbStr(studio.coneRightCol)}, 0)`);
    ctx.fillStyle = gR;
    ctx.beginPath(); ctx.moveTo(690, 0); ctx.lineTo(1040, 0); ctx.lineTo(1080, 1280); ctx.lineTo(340, 1280); ctx.closePath(); ctx.fill();

    // True optical glare/bloom from CPU outCanvas (zero double GL readback!)
    bloomCtx.clearRect(0, 0, bloomCanvas.width, bloomCanvas.height);
    bloomCtx.filter = `brightness(1.24) contrast(1.48) blur(${blurPx}px)`;
    bloomCtx.drawImage(outCanvas, 0, 0, bloomCanvas.width, bloomCanvas.height);
    bloomCtx.filter = "none";
    ctx.globalAlpha = bloomAlpha;
    ctx.drawImage(bloomCanvas, 0, 0, W, H);
    ctx.restore();

    // Feather-light cinema top/bottom scrims ONLY (leaves 82% of vertical frame open!)
    const topG = ctx.createLinearGradient(0, 0, 0, 310);
    topG.addColorStop(0, "rgba(2, 4, 12, 0.78)");
    topG.addColorStop(0.65, "rgba(2, 4, 12, 0.24)");
    topG.addColorStop(1, "rgba(2, 4, 12, 0)");
    ctx.fillStyle = topG;
    ctx.fillRect(0, 0, W, 310);

    const botG = ctx.createLinearGradient(0, 1440, 0, H);
    botG.addColorStop(0, "rgba(2, 4, 12, 0)");
    botG.addColorStop(0.42, "rgba(2, 4, 12, 0.48)");
    botG.addColorStop(1, "rgba(2, 4, 12, 0.88)");
    ctx.fillStyle = botG;
    ctx.fillRect(0, 1440, W, H - 1440);
  }

  // FULL-BLEED MINIMAL CINEMA HEADER (Apple Keynote / Vox style — ZERO dashboard boxes!)
  function drawMinimalCinemaHeader(ctx, cfg) {
    const badgeCol = cfg.badgeColor || "#38EFF0";
    // Tiny sleek floating pill badge
    rrect(ctx, 56, 76, cfg.badgeW || 242, 42, 21);
    ctx.fillStyle = "rgba(5, 10, 22, 0.62)";
    ctx.fill();
    ctx.strokeStyle = badgeCol;
    ctx.lineWidth = 1.8;
    ctx.stroke();
    ctx.font = "900 22px 'Liberation Sans', sans-serif";
    ctx.fillStyle = badgeCol;
    ctx.textAlign = "left";
    ctx.textBaseline = "middle";
    ctx.fillText(cfg.seriesBadge, 76, 98);

    // Optional clean right-aligned micro-counter (pure floating typography, NO box!)
    if (cfg.liveStat) {
      ctx.textAlign = "right";
      ctx.font = "900 34px 'Liberation Mono', monospace";
      ctx.fillStyle = "rgba(0,0,0,0.72)";
      ctx.fillText(cfg.liveStat, 906, 100);
      ctx.fillStyle = cfg.liveStatColor || "#38EFF0";
      ctx.fillText(cfg.liveStat, 904, 98);
    }

    // Bold editorial 2-tier contrast hook floating directly over open 3D space!
    ctx.textAlign = "left";
    ctx.font = "900 64px 'Liberation Sans', sans-serif";
    const lw = ctx.measureText(cfg.leftStat).width;
    ctx.fillStyle = "rgba(0, 0, 0, 0.78)";
    ctx.fillText(cfg.leftStat, 59, 177);
    ctx.fillStyle = cfg.leftColor || "#FFFFFF";
    ctx.fillText(cfg.leftStat, 56, 174);

    ctx.font = "800 34px 'Liberation Sans', sans-serif";
    ctx.fillStyle = "rgba(203, 213, 225, 0.85)";
    ctx.fillText("vs", 56 + lw + 16, 176);
    const vw = ctx.measureText("vs").width;

    ctx.font = "900 64px 'Liberation Sans', sans-serif";
    ctx.fillStyle = "rgba(0, 0, 0, 0.78)";
    ctx.fillText(cfg.rightStat, 59 + lw + 16 + vw + 16, 177);
    ctx.fillStyle = cfg.rightColor || "#FF3B5C";
    ctx.fillText(cfg.rightStat, 56 + lw + 16 + vw + 16, 174);

    if (cfg.subhead) {
      ctx.font = "800 27px 'Liberation Sans', sans-serif";
      ctx.fillStyle = "rgba(0, 0, 0, 0.75)";
      ctx.fillText(cfg.subhead, 58, 228);
      ctx.fillStyle = "rgba(241, 245, 249, 0.94)";
      ctx.fillText(cfg.subhead, 56, 226);
    }
  }

  // Editorial Vox/Apple Hairline 3D Callouts (minimal floating labels, zero heavy boxes!)
  function drawCinemaCallouts(ctx, items) {
    const placed = [];
    for (const it of items) {
      const pt = it.pt;
      if (!pt || !pt.visible || pt.x < -30 || pt.x > W + 30 || pt.y < 245 || pt.y > 1480) continue;
      ctx.font = "900 26px 'Liberation Sans', sans-serif";
      const w1 = ctx.measureText(it.title).width;
      ctx.font = "800 19px 'Liberation Sans', sans-serif";
      const w2 = it.sub ? ctx.measureText(it.sub).width : 0;
      const bw = Math.max(124, Math.max(w1, w2) + 28);
      const bh = it.sub ? 62 : 40;
      const bx = clamp(pt.x - bw * 0.5, 56, 904 - bw);
      const by = clamp(pt.y - bh - 22, 268, 1420 - bh);
      placed.push({ ...it, bw, bh, bx, by, ax: clamp(pt.x, 56, 904), ay: clamp(pt.y, 275, 1450) });
    }
    for (let iter = 0; iter < 8; iter++) {
      for (let i = 0; i < placed.length; i++) {
        for (let j = i + 1; j < placed.length; j++) {
          const a = placed[i], b = placed[j];
          const pad = 12;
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
            a.bx = clamp(a.bx, 56, 904 - a.bw); b.bx = clamp(b.bx, 56, 904 - b.bw);
            a.by = clamp(a.by, 268, 1420 - a.bh); b.by = clamp(b.by, 268, 1420 - b.bh);
          }
        }
      }
    }
    for (const p of placed) {
      ctx.save();
      const lx = clamp(p.ax, p.bx + 14, p.bx + p.bw - 14);
      const ly = p.ay >= p.by + p.bh ? p.by + p.bh : p.by;
      ctx.strokeStyle = p.borderCol;
      ctx.lineWidth = 1.8;
      ctx.beginPath(); ctx.moveTo(lx, ly); ctx.lineTo(p.ax, p.ay); ctx.stroke();

      ctx.beginPath(); ctx.arc(p.ax, p.ay, 8, 0, Math.PI * 2);
      ctx.fillStyle = "rgba(255,255,255,0.20)"; ctx.fill();
      ctx.beginPath(); ctx.arc(p.ax, p.ay, 4.2, 0, Math.PI * 2);
      ctx.fillStyle = p.borderCol; ctx.fill();

      // Ultra-sleek translucent glass pill (only left accent bar + dark frost!)
      rrect(ctx, p.bx, p.by, p.bw, p.bh, 10);
      ctx.fillStyle = p.fillCol || "rgba(5, 10, 24, 0.74)";
      ctx.fill();
      ctx.strokeStyle = "rgba(255, 255, 255, 0.14)";
      ctx.lineWidth = 1.2;
      ctx.stroke();
      // Left glowing accent strip
      rrect(ctx, p.bx, p.by + 6, 4.5, p.bh - 12, 2.2);
      ctx.fillStyle = p.borderCol;
      ctx.fill();

      ctx.textAlign = "left";
      ctx.textBaseline = "middle";
      ctx.font = "900 24px 'Liberation Sans', sans-serif";
      ctx.fillStyle = "#FFFFFF";
      ctx.fillText(p.title, p.bx + 16, p.sub ? p.by + 22 : p.by + p.bh * 0.5);
      if (p.sub) {
        ctx.font = "800 18px 'Liberation Sans', sans-serif";
        ctx.fillStyle = p.borderCol;
        ctx.fillText(p.sub, p.bx + 16, p.by + 46);
      }
      ctx.restore();
    }
  }

  // FULL-BLEED FLOATING CINEMA KARAOKE CAPTIONS (Zero bulky subtitle box or bottom dashboard!)
  function drawCinemaCaptions(ctx, t, subs, accent = "#38EFF0", ctaBanner = null) {
    // Optional sleek floating CTA micro-pill right above captions during final beat
    if (ctaBanner) {
      const cw = Math.min(820, ctx.measureText(ctaBanner).width + 64);
      ctx.font = "900 24px 'Liberation Sans', sans-serif";
      const tw = ctx.measureText(ctaBanner).width + 44;
      const bx = 480 - tw * 0.5;
      rrect(ctx, bx, 1468, tw, 44, 22);
      ctx.fillStyle = "rgba(6, 12, 28, 0.80)";
      ctx.fill();
      ctx.strokeStyle = accent;
      ctx.lineWidth = 2.0;
      ctx.stroke();
      ctx.textAlign = "center";
      ctx.textBaseline = "middle";
      ctx.fillStyle = accent;
      ctx.fillText(ctaBanner, 480, 1491);
    }

    let sub = subs[subs.length - 1];
    for (const s of subs) { if (t >= s.t0 && t <= s.t1) { sub = s; break; } }
    if (!sub) return;
    const yCenter = 1580;
    const words = sub.words || [];
    ctx.font = "900 44px 'Liberation Sans', sans-serif";
    const maxW = 810;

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

    const lineH = 54;
    const startY = yCenter - ((lines.length - 1) * lineH) * 0.5;
    ctx.textBaseline = "middle";
    ctx.textAlign = "left";
    for (let li = 0; li < lines.length; li++) {
      const ln = lines[li];
      const fullW = ctx.measureText(ln.map(x => x.word).join(" ")).width;
      let x = 480 - fullW * 0.5;
      const ly = startY + li * lineH;
      for (const item of ln) {
        const isNow = t >= item.t0 - 0.03 && t <= item.t1 + 0.06;
        const ww = ctx.measureText(item.word).width;
        if (isNow) {
          rrect(ctx, x - 9, ly - 25, ww + 18, 50, 11);
          ctx.fillStyle = accent;
          ctx.fill();
          ctx.fillStyle = "#040814";
          ctx.fillText(item.word, x, ly);
        } else {
          ctx.fillStyle = "rgba(0, 0, 0, 0.86)";
          ctx.fillText(item.word, x + 3, ly + 3);
          ctx.fillStyle = "#FFFFFF";
          ctx.fillText(item.word, x, ly);
        }
        x += ww + spW;
      }
    }
  }

  // =========================================================================
  // STUDIO v4: Articulated 3D Sim Character Rig + X-Ray Dissolve + Procedural Poses + Breath/Sweat FX
  // =========================================================================
  function makeCharacterShader(opts = {}) {
    return new THREE.ShaderMaterial({
      uniforms: {
        uColor:   { value: new THREE.Color(opts.color !== undefined ? opts.color : 0x38bdf8) },
        uRimCol:  { value: new THREE.Color(opts.rimColor !== undefined ? opts.rimColor : 0x38eff0) },
        uXRay:    { value: 0.0 },
        uXRayCol: { value: new THREE.Color(opts.xrayColor !== undefined ? opts.xrayColor : 0x22d3ee) },
        uSpec:    { value: opts.spec !== undefined ? opts.spec : 0.34 },
        uOpacity: { value: opts.opacity !== undefined ? opts.opacity : 1.0 },
      },
      vertexShader: `
        varying vec3 vNorm; varying vec3 vViewPos; varying vec3 vWorldPos;
        void main() {
          vec4 wp = modelMatrix * vec4(position, 1.0);
          vWorldPos = wp.xyz;
          vNorm = normalize(normalMatrix * normal);
          vec4 mv = viewMatrix * wp;
          vViewPos = -mv.xyz;
          gl_Position = projectionMatrix * mv;
        }
      `,
      fragmentShader: `
        uniform vec3 uColor; uniform vec3 uRimCol; uniform float uXRay;
        uniform vec3 uXRayCol; uniform float uSpec; uniform float uOpacity;
        varying vec3 vNorm; varying vec3 vViewPos; varying vec3 vWorldPos;
        void main() {
          vec3 N = normalize(vNorm);
          vec3 V = normalize(vViewPos);
          vec3 L1 = normalize(vec3(0.55, 0.90, 0.72));
          vec3 L2 = normalize(vec3(-0.75, 0.35, -0.45));
          float diff = max(dot(N, L1), 0.0);
          float wrap = max(0.0, (dot(N, L1) + 0.42) / 1.42);
          float fill = max(dot(N, L2), 0.0);
          vec3 H = normalize(L1 + V);
          float sp = pow(max(dot(N, H), 0.0), 34.0) * uSpec;
          float fres = pow(1.0 - abs(dot(N, V)), 2.4);

          vec3 baseLin = pow(uColor, vec3(2.2));
          vec3 rimLin  = pow(uRimCol, vec3(2.2));
          vec3 solid = baseLin * (0.20 + 0.85 * diff + 0.22 * wrap + 0.22 * fill)
                     + vec3(1.0, 0.97, 0.94) * sp * 0.55
                     + rimLin * fres * 0.35;
          solid = (solid * (2.51 * solid + 0.03)) / (solid * (2.43 * solid + 0.59) + 0.14);
          solid = pow(clamp(solid, 0.0, 1.0), vec3(1.0 / 2.2));

          // Seamless holographic X-Ray silhouette mode when camera dives into chest!
          vec3 xray = uXRayCol * (0.28 + fres * 1.45);
          float xrayAlpha = clamp(0.05 + fres * 0.68, 0.0, 0.82);

          vec3 col = mix(solid, xray, uXRay);
          float alpha = mix(uOpacity, xrayAlpha * uOpacity, uXRay);
          gl_FragColor = vec4(col, alpha);
        }
      `,
      transparent: (opts.opacity !== undefined && opts.opacity < 0.99),
      depthWrite: !(opts.opacity !== undefined && opts.opacity < 0.99),
      side: THREE.FrontSide,
    });
  }

  function createSimCharacter(opts = {}) {
    const isGhost = !!opts.ghost;
    const baseOp = isGhost ? (opts.opacity || 0.42) : 1.0;
    const shirtCol = opts.shirtColor !== undefined ? opts.shirtColor : 0x0ea5e9;
    const pantsCol = opts.pantsColor !== undefined ? opts.pantsColor : 0x1e293b;
    const skinCol  = opts.skinColor  !== undefined ? opts.skinColor  : 0xf2c29b;
    const shoeCol  = opts.shoeColor  !== undefined ? opts.shoeColor  : 0xf8fafc;
    const accentCol = opts.accentColor !== undefined ? opts.accentColor : 0x38eff0;

    const torsoMat = makeCharacterShader({ color: shirtCol, rimColor: accentCol, opacity: baseOp, spec: 0.32 });
    const limbMat  = makeCharacterShader({ color: skinCol,  rimColor: accentCol, opacity: baseOp, spec: 0.24 });
    const pantsMat = makeCharacterShader({ color: pantsCol, rimColor: accentCol, opacity: baseOp, spec: 0.20 });
    const shoeMat  = makeCharacterShader({ color: shoeCol,  rimColor: accentCol, opacity: baseOp, spec: 0.42 });
    const darkMat  = makeCharacterShader({ color: 0x090f1d, rimColor: accentCol, opacity: baseOp, spec: 0.60 });
    const accMat   = makeCharacterShader({ color: accentCol, rimColor: 0xffffff, opacity: baseOp, spec: 0.55 });

    const root = new THREE.Group();
    const hips = new THREE.Group();
    hips.position.y = 0.94;
    root.add(hips);

    // Pelvis
    const pelvis = new THREE.Mesh(new THREE.SphereGeometry(0.18, 16, 12), pantsMat);
    pelvis.scale.set(1.18, 0.72, 0.85);
    hips.add(pelvis);

    // Spine / Torso (pivots at waist so runner can lean forward or hunch on knees!)
    const torsoPivot = new THREE.Group();
    torsoPivot.position.y = 0.06;
    hips.add(torsoPivot);

    // Tapered athletic torso shell (dissolves cleanly to X-Ray when uXRay -> 1!)
    const torsoMesh = new THREE.Mesh(new THREE.CylinderGeometry(0.22, 0.165, 0.48, 18), torsoMat);
    torsoMesh.position.y = 0.25;
    torsoMesh.scale.set(1.06, 1.0, 0.78);
    torsoPivot.add(torsoMesh);

    const chestCap = new THREE.Mesh(new THREE.SphereGeometry(0.22, 16, 12), torsoMat);
    chestCap.position.y = 0.48;
    chestCap.scale.set(1.06, 0.52, 0.78);
    torsoPivot.add(chestCap);

    // Sleek athletic chest stripe or builder high-vis vest stripes
    const chestStripe = new THREE.Mesh(new THREE.CylinderGeometry(0.228, 0.205, 0.075, 18), accMat);
    chestStripe.position.y = 0.34;
    chestStripe.scale.set(1.06, 1.0, 0.80);
    torsoPivot.add(chestStripe);

    // Internal Heart Socket inside chest cavity (for X-Ray zoom reveal in ep33!)
    const heartSocket = new THREE.Group();
    heartSocket.position.set(0.03, 0.34, 0.02);
    torsoPivot.add(heartSocket);

    // Neck & Head
    const headPivot = new THREE.Group();
    headPivot.position.y = 0.56;
    torsoPivot.add(headPivot);

    const neck = new THREE.Mesh(new THREE.CylinderGeometry(0.068, 0.08, 0.11, 12), limbMat);
    neck.position.y = 0.04;
    headPivot.add(neck);

    const headMesh = new THREE.Mesh(new THREE.SphereGeometry(0.185, 20, 16), limbMat);
    headMesh.position.y = 0.20;
    headMesh.scale.set(0.94, 1.04, 0.98);
    headPivot.add(headMesh);

    // Expressive stylized face visor + bright eyes + brow (instantly shows direction & exhaustion!)
    const eyeMat = new THREE.MeshBasicMaterial({ color: isGhost ? accentCol : 0x0b1224 });
    const lEye = new THREE.Mesh(new THREE.SphereGeometry(0.024, 10, 8), eyeMat);
    lEye.position.set(-0.062, 0.21, 0.165);
    const rEye = new THREE.Mesh(new THREE.SphereGeometry(0.024, 10, 8), eyeMat);
    rEye.position.set( 0.062, 0.21, 0.165);
    const lBrow = new THREE.Mesh(new THREE.BoxGeometry(0.062, 0.015, 0.018), darkMat);
    lBrow.position.set(-0.062, 0.258, 0.168);
    const rBrow = new THREE.Mesh(new THREE.BoxGeometry(0.062, 0.015, 0.018), darkMat);
    rBrow.position.set( 0.062, 0.258, 0.168);
    // Expressive open-mouth gasp ring (scales up when huffing!)
    const mouth = new THREE.Mesh(new THREE.SphereGeometry(0.032, 10, 8), darkMat);
    mouth.position.set(0, 0.132, 0.162);
    mouth.scale.set(1.1, 0.25, 0.5);
    headPivot.add(lEye, rEye, lBrow, rBrow, mouth);

    // Mouth emitter anchor in local head space for 3D breath-puff clouds!
    const mouthAnchor = new THREE.Object3D();
    mouthAnchor.position.set(0, 0.13, 0.21);
    headPivot.add(mouthAnchor);

    // Headgear: Athletic headband (runner) OR sculpted yellow safety hard hat (brick worker)!
    if (opts.hardHat) {
      const hatMat = makeCharacterShader({ color: opts.hatColor || 0xf5b82e, rimColor: 0xfef08a, spec: 0.62, opacity: baseOp });
      const dome = new THREE.Mesh(new THREE.SphereGeometry(0.205, 20, 14, 0, Math.PI * 2, 0, Math.PI * 0.56), hatMat);
      dome.position.y = 0.22;
      const brim = new THREE.Mesh(new THREE.CylinderGeometry(0.225, 0.235, 0.028, 20), hatMat);
      brim.position.set(0, 0.225, 0.045);
      brim.scale.set(1.0, 1.0, 1.18);
      const ridge = new THREE.Mesh(new THREE.BoxGeometry(0.052, 0.048, 0.34), hatMat);
      ridge.position.set(0, 0.41, 0.0);
      headPivot.add(dome, brim, ridge);
    } else if (opts.headband !== false) {
      const band = new THREE.Mesh(new THREE.TorusGeometry(0.178, 0.024, 8, 24), accMat);
      band.rotation.x = Math.PI * 0.5 - 0.16;
      band.position.y = 0.28;
      headPivot.add(band);
      // Sleek sculpted hair cap above band
      const hair = new THREE.Mesh(new THREE.SphereGeometry(0.175, 16, 12, 0, Math.PI * 2, 0, Math.PI * 0.48), darkMat);
      hair.position.y = 0.24;
      headPivot.add(hair);
    }

    // Helper: articulated arm (shoulder -> upperArm -> elbow -> forearm -> hand)
    function makeArm(side) {
      const shoulder = new THREE.Group();
      shoulder.position.set(side * 0.275, 0.46, 0);
      torsoPivot.add(shoulder);

      const sBall = new THREE.Mesh(new THREE.SphereGeometry(0.078, 12, 10), torsoMat);
      shoulder.add(sBall);
      const upper = new THREE.Mesh(new THREE.CylinderGeometry(0.062, 0.054, 0.28, 12), limbMat);
      upper.position.y = -0.15;
      shoulder.add(upper);

      const elbow = new THREE.Group();
      elbow.position.y = -0.29;
      shoulder.add(elbow);
      const eBall = new THREE.Mesh(new THREE.SphereGeometry(0.056, 10, 8), limbMat);
      elbow.add(eBall);
      const fore = new THREE.Mesh(new THREE.CylinderGeometry(0.052, 0.044, 0.26, 12), limbMat);
      fore.position.y = -0.14;
      elbow.add(fore);

      const hand = new THREE.Mesh(new THREE.SphereGeometry(0.062, 12, 10), limbMat);
      hand.position.y = -0.29;
      elbow.add(hand);
      return { shoulder, elbow, hand };
    }

    // Helper: articulated leg (hip -> thigh -> knee -> shin -> shoe)
    function makeLeg(side) {
      const hip = new THREE.Group();
      hip.position.set(side * 0.115, -0.02, 0);
      hips.add(hip);

      const thigh = new THREE.Mesh(new THREE.CylinderGeometry(0.088, 0.072, 0.40, 12), pantsMat);
      thigh.position.y = -0.21;
      hip.add(thigh);

      const knee = new THREE.Group();
      knee.position.y = -0.42;
      hip.add(knee);
      const kBall = new THREE.Mesh(new THREE.SphereGeometry(0.068, 10, 8), opts.longPants ? pantsMat : limbMat);
      knee.add(kBall);
      const shin = new THREE.Mesh(new THREE.CylinderGeometry(0.066, 0.052, 0.40, 12), opts.longPants ? pantsMat : limbMat);
      shin.position.y = -0.21;
      knee.add(shin);

      const foot = new THREE.Group();
      foot.position.y = -0.42;
      knee.add(foot);
      const shoe = new THREE.Mesh(new THREE.BoxGeometry(0.125, 0.095, 0.24), shoeMat);
      shoe.position.set(0, -0.035, 0.045);
      const sole = new THREE.Mesh(new THREE.BoxGeometry(0.132, 0.030, 0.25), accMat);
      sole.position.set(0, -0.075, 0.045);
      foot.add(shoe, sole);
      return { hip, knee, foot };
    }

    const leftArm = makeArm(-1), rightArm = makeArm(1);
    const leftLeg = makeLeg(-1), rightLeg = makeLeg(1);

    // Carried-object anchor attached to torsoPivot (hands grip left/right sides cleanly!)
    const carrySocket = new THREE.Group();
    carrySocket.position.set(0, 0.22, 0.44);
    torsoPivot.add(carrySocket);

    return {
      root, hips, torsoPivot, headPivot, heartSocket, mouthAnchor, carrySocket,
      torsoMesh, chestCap,
      leftArm, rightArm, leftLeg, rightLeg,
      lBrow, rBrow, mouth,
      chestStripe,
      torsoMat, limbMat, pantsMat, shoeMat, accMat,
      allMats: [torsoMat, limbMat, pantsMat, shoeMat, darkMat, accMat],
      setBellyScale(s) {
        // Expands waist/abdomen organically for Waist-to-Height test!
        const w = 1.06 * s, d = 0.78 * (1.0 + (s - 1.0) * 1.35);
        torsoMesh.scale.set(w, 1.0, d);
        chestCap.scale.set(1.06 * (1.0 + (s - 1.0) * 0.88), 0.52, 0.78 * (1.0 + (s - 1.0) * 1.15));
        chestStripe.scale.set(w, 1.0, d * 1.02);
        pelvis.scale.set(1.18 * (1.0 + (s - 1.0) * 0.65), 0.72, 0.85 * (1.0 + (s - 1.0) * 0.9));
      },
      setXRay(v, colHex = 0x22d3ee) {
        const isTr = v > 0.02 || isGhost;
        torsoMat.uniforms.uXRay.value = v;
        torsoMat.uniforms.uXRayCol.value.setHex(colHex);
        torsoMat.transparent = isTr;
        torsoMat.depthWrite = !isTr;
        chestStripe.visible = v < 0.15;
        const lFade = v * 0.48;
        for (const m of [limbMat, pantsMat, accMat]) {
          m.uniforms.uXRay.value = lFade;
          m.uniforms.uXRayCol.value.setHex(colHex);
          m.transparent = (lFade > 0.02) || isGhost;
          m.depthWrite = !((lFade > 0.02) || isGhost);
        }
      },
    };
  }

  function poseSimCharacter(rig, mode, phase, opts = {}) {
    const fatigue = opts.fatigue || 0;
    // Reset defaults (negative Z on left arm / positive Z on right arm spreads outward!)
    rig.hips.position.set(0, 0.94, 0);
    rig.hips.rotation.set(0, 0, 0);
    rig.torsoPivot.rotation.set(0, 0, 0);
    rig.headPivot.rotation.set(0, 0, 0);
    rig.leftArm.shoulder.rotation.set(0, 0, -0.08);
    rig.rightArm.shoulder.rotation.set(0, 0, 0.08);
    rig.leftArm.elbow.rotation.set(-0.25, 0, 0);
    rig.rightArm.elbow.rotation.set(-0.25, 0, 0);
    rig.leftLeg.hip.rotation.set(0, 0, 0);
    rig.rightLeg.hip.rotation.set(0, 0, 0);
    rig.leftLeg.knee.rotation.set(0, 0, 0);
    rig.rightLeg.knee.rotation.set(0, 0, 0);
    rig.lBrow.rotation.z = 0;
    rig.rBrow.rotation.z = 0;
    rig.mouth.scale.set(1.1, 0.24, 0.5);

    if (mode === "climb") {
      const sL = Math.sin(phase);
      const sR = Math.sin(phase + Math.PI);
      const liftL = Math.max(0, sL);
      const liftR = Math.max(0, sR);

      rig.hips.position.y = 0.89 + Math.abs(Math.sin(phase)) * 0.055 - fatigue * 0.04;
      rig.hips.rotation.y = sL * 0.14;
      rig.torsoPivot.rotation.x = 0.24 + fatigue * 0.26 + Math.abs(sL) * 0.05;
      rig.headPivot.rotation.x = -0.14 + fatigue * 0.22;

      rig.leftLeg.hip.rotation.x   = -0.22 - liftL * 0.88 + Math.max(0, -sL) * 0.36;
      rig.leftLeg.knee.rotation.x  =  0.18 + liftL * 1.05;
      rig.rightLeg.hip.rotation.x  = -0.22 - liftR * 0.88 + Math.max(0, -sR) * 0.36;
      rig.rightLeg.knee.rotation.x =  0.18 + liftR * 1.05;

      const armAmp = 0.85 - fatigue * 0.30;
      rig.leftArm.shoulder.rotation.x  =  sL * armAmp;
      rig.leftArm.elbow.rotation.x     = -0.95 - Math.max(0, -sL) * 0.45;
      rig.rightArm.shoulder.rotation.x =  sR * armAmp;
      rig.rightArm.elbow.rotation.x    = -0.95 - Math.max(0, -sR) * 0.45;

      if (fatigue > 0.3) {
        rig.lBrow.rotation.z =  0.22 * fatigue;
        rig.rBrow.rotation.z = -0.22 * fatigue;
        rig.mouth.scale.set(1.1, 0.35 + fatigue * 0.55, 0.6);
      }
    } else if (mode === "walk") {
      // Natural brisk or shuffling flat-ground walking gait (`opts.stride` scales energy!)
      const stride = opts.stride !== undefined ? opts.stride : 0.72;
      const sL = Math.sin(phase);
      const sR = Math.sin(phase + Math.PI);
      rig.hips.position.y = 0.92 + Math.abs(sL) * 0.045 * stride - fatigue * 0.06;
      rig.hips.rotation.y = sL * 0.10 * stride;
      rig.torsoPivot.rotation.x = 0.08 + fatigue * 0.38;
      rig.headPivot.rotation.x  = -0.04 + fatigue * 0.20;

      rig.leftLeg.hip.rotation.x   = -sL * 0.62 * stride;
      rig.leftLeg.knee.rotation.x  = Math.max(0, sL) * 0.55 * stride + fatigue * 0.22;
      rig.rightLeg.hip.rotation.x  = -sR * 0.62 * stride;
      rig.rightLeg.knee.rotation.x = Math.max(0, sR) * 0.55 * stride + fatigue * 0.22;

      rig.leftArm.shoulder.rotation.x  =  sL * 0.68 * stride;
      rig.leftArm.elbow.rotation.x     = -0.35 - Math.max(0, -sL) * 0.48 * stride;
      rig.rightArm.shoulder.rotation.x =  sR * 0.68 * stride;
      rig.rightArm.elbow.rotation.x    = -0.35 - Math.max(0, -sR) * 0.48 * stride;
      if (fatigue > 0.3) {
        rig.lBrow.rotation.z =  0.24 * fatigue;
        rig.rBrow.rotation.z = -0.24 * fatigue;
      }
    } else if (mode === "huff") {
      const pant = Math.sin(phase);
      const heave = 0.5 + 0.5 * pant;
      rig.hips.position.y = 0.80 + heave * 0.035;
      rig.torsoPivot.rotation.x = 0.86 - heave * 0.12;
      rig.headPivot.rotation.x  = 0.18 + heave * 0.16;

      rig.leftLeg.hip.rotation.x   = -0.58;
      rig.leftLeg.knee.rotation.x  =  0.76;
      rig.rightLeg.hip.rotation.x  = -0.44;
      rig.rightLeg.knee.rotation.x =  0.62;

      rig.leftArm.shoulder.rotation.set(-0.56 - heave * 0.08, 0, 0.16);
      rig.leftArm.elbow.rotation.x  = -0.28;
      rig.rightArm.shoulder.rotation.set(-0.56 - heave * 0.08, 0, -0.16);
      rig.rightArm.elbow.rotation.x = -0.28;

      rig.lBrow.rotation.z =  0.34;
      rig.rBrow.rotation.z = -0.34;
      rig.mouth.scale.set(1.25, 0.65 + heave * 0.65, 0.7);
    } else if (mode === "sit_desk") {
      // Hunched office desk worker typing on keyboard (`fatigue` deepens slump!)
      const typ = Math.sin(phase);
      rig.hips.position.y = 0.58;
      rig.torsoPivot.rotation.x = 0.14 + fatigue * 0.34;
      rig.headPivot.rotation.x  = 0.08 + fatigue * 0.24;
      rig.leftLeg.hip.rotation.x = -1.48;  rig.leftLeg.knee.rotation.x = 1.48;
      rig.rightLeg.hip.rotation.x = -1.48; rig.rightLeg.knee.rotation.x = 1.48;
      rig.leftArm.shoulder.rotation.set(-0.78 + typ * 0.06, 0.14, 0.08);
      rig.rightArm.shoulder.rotation.set(-0.78 - typ * 0.06, -0.14, -0.08);
      rig.leftArm.elbow.rotation.x  = -0.92 + typ * 0.12;
      rig.rightArm.elbow.rotation.x = -0.92 - typ * 0.12;
      if (fatigue > 0.3) {
        rig.lBrow.rotation.z = 0.26 * fatigue; rig.rBrow.rotation.z = -0.26 * fatigue;
      }
    } else if (mode === "sit_couch") {
      // Slouched back deeply on TV sofa!
      const bob = Math.sin(phase);
      rig.hips.position.y = 0.50;
      rig.torsoPivot.rotation.x = -0.32;
      rig.headPivot.rotation.x  = 0.26 + bob * 0.04;
      rig.leftLeg.hip.rotation.x = -1.15;  rig.leftLeg.knee.rotation.x = 0.85;
      rig.rightLeg.hip.rotation.x = -1.10; rig.rightLeg.knee.rotation.x = 0.80;
      rig.leftArm.shoulder.rotation.set(-0.35, 0.1, -0.22);
      rig.rightArm.shoulder.rotation.set(-0.55, -0.15, 0.18);
      rig.leftArm.elbow.rotation.x = -0.65;
      rig.rightArm.elbow.rotation.x = -0.85;
      rig.lBrow.rotation.z = 0.22; rig.rBrow.rotation.z = -0.22;
    } else if (mode === "drive") {
      // Sitting inside commuter car gripping steering wheel!
      const steer = Math.sin(phase) * 0.14;
      rig.hips.position.y = 0.56;
      rig.torsoPivot.rotation.x = 0.08 + fatigue * 0.28;
      rig.headPivot.rotation.x  = fatigue * 0.20 + Math.sin(phase * 0.7) * 0.05;
      rig.leftLeg.hip.rotation.x = -1.38;  rig.leftLeg.knee.rotation.x = 1.25;
      rig.rightLeg.hip.rotation.x = -1.35; rig.rightLeg.knee.rotation.x = 1.20;
      rig.leftArm.shoulder.rotation.set(-1.12 + steer, 0.18, 0.08);
      rig.rightArm.shoulder.rotation.set(-1.12 - steer, -0.18, -0.08);
      rig.leftArm.elbow.rotation.x  = -0.52;
      rig.rightArm.elbow.rotation.x = -0.52;
      if (fatigue > 0.35) {
        rig.lBrow.rotation.z = 0.28 * fatigue; rig.rBrow.rotation.z = -0.28 * fatigue;
        rig.mouth.scale.set(1.15, 0.38 + fatigue * 0.45, 0.6);
      }
    } else if (mode === "sleep_bed") {
      // Lying flat in bed (`opts.sitUp` 0=asleep flat, 1=bolted upright groggy!)
      const sit = opts.sitUp || 0;
      const breath = Math.sin(phase);
      rig.hips.position.y = 0.24;
      rig.hips.rotation.x = lerp(-Math.PI * 0.48, 0.0, sit);
      rig.torsoPivot.rotation.x = lerp(0.0, 0.22 + fatigue * 0.25, sit) + breath * 0.025;
      rig.headPivot.rotation.x  = lerp(0.10, 0.18 * fatigue, sit);
      rig.leftLeg.hip.rotation.x  = lerp(0.04, -1.45, sit);
      rig.rightLeg.hip.rotation.x = lerp(-0.04, -1.40, sit);
      rig.leftLeg.knee.rotation.x = lerp(0.12, 0.35, sit);
      rig.rightLeg.knee.rotation.x = lerp(0.08, 0.30, sit);
      if (sit > 0.4 && fatigue > 0.4) {
        // Exhausted hands rubbing head/temples!
        rig.leftArm.shoulder.rotation.set(-2.05, 0.32, 0.35);
        rig.rightArm.shoulder.rotation.set(-2.05, -0.32, -0.35);
        rig.leftArm.elbow.rotation.x = -1.65;
        rig.rightArm.elbow.rotation.x = -1.65;
        rig.lBrow.rotation.z = 0.32; rig.rBrow.rotation.z = -0.32;
        rig.mouth.scale.set(1.2, 0.65, 0.6);
      } else {
        rig.leftArm.shoulder.rotation.set(-0.25, 0, -0.18);
        rig.rightArm.shoulder.rotation.set(-0.35, 0, 0.18);
        rig.leftArm.elbow.rotation.x = -0.55;
        rig.rightArm.elbow.rotation.x = -0.65;
      }
    } else if (mode === "stand_measure") {
      // Standing tall with arms opened cleanly outward while glowing 0.5 string wraps around waist!
      const bob = Math.sin(phase) * 0.02;
      rig.hips.position.y = 0.94 + bob;
      rig.leftArm.shoulder.rotation.set(-0.10, 0, -0.46 - fatigue * 0.14);
      rig.rightArm.shoulder.rotation.set(-0.10, 0,  0.46 + fatigue * 0.14);
      rig.leftArm.elbow.rotation.x = -0.18;
      rig.rightArm.elbow.rotation.x = -0.18;
      if (fatigue > 0.3) {
        rig.lBrow.rotation.z = 0.28 * fatigue; rig.rBrow.rotation.z = -0.28 * fatigue;
        rig.mouth.scale.set(1.15, 0.45 + fatigue * 0.35, 0.6);
      }
    } else if (mode === "present") {
      // Confident presenter gesturing outward toward rising 3D crowds/towers!
      const g = Math.sin(phase);
      rig.hips.position.y = 0.94 + Math.abs(g) * 0.03;
      rig.torsoPivot.rotation.y = g * 0.18;
      rig.leftArm.shoulder.rotation.set(-0.45, 0.12, -0.24);
      rig.rightArm.shoulder.rotation.set(-1.35 - g * 0.28, -0.25, 0.34);
      rig.leftArm.elbow.rotation.x = -0.55;
      rig.rightArm.elbow.rotation.x = -0.40;
    } else if (mode === "brick_stack") {
      const cyc = ((phase % 1) + 1) % 1;
      const lift = Math.sin(cyc * Math.PI);
      const slam = cyc > 0.55 ? Math.sin(((cyc - 0.55) / 0.45) * Math.PI) : 0;

      rig.hips.position.y = 0.88 - (1 - lift) * 0.10 + slam * 0.04;
      rig.torsoPivot.rotation.x = 0.42 - lift * 0.34 + slam * 0.38;
      rig.headPivot.rotation.x  = -0.18 + slam * 0.15;

      rig.leftLeg.hip.rotation.x   = -0.32 + lift * 0.18;
      rig.leftLeg.knee.rotation.x  =  0.48 - lift * 0.28;
      rig.rightLeg.hip.rotation.x  = -0.18 - lift * 0.12;
      rig.rightLeg.knee.rotation.x =  0.32 + lift * 0.16;

      const armPitch = -0.68 - lift * 0.62 + slam * 0.42;
      rig.leftArm.shoulder.rotation.set(armPitch,  0.08,  0.10);
      rig.rightArm.shoulder.rotation.set(armPitch, -0.08, -0.10);
      rig.leftArm.elbow.rotation.x  = -0.58;
      rig.rightArm.elbow.rotation.x = -0.58;

      rig.carrySocket.position.set(0, 0.18 + lift * 0.28 - slam * 0.14, 0.47 + slam * 0.10);
      if (fatigue > 0.25) {
        rig.lBrow.rotation.z =  0.25 * fatigue;
        rig.rBrow.rotation.z = -0.25 * fatigue;
        rig.mouth.scale.set(1.15, 0.35 + fatigue * 0.55, 0.6);
      }
    } else if (mode === "reach_burger") {
      const bob = Math.sin(phase);
      rig.hips.position.y = 0.99 + Math.max(0, bob) * 0.06;
      rig.torsoPivot.rotation.x = -0.12 - Math.max(0, bob) * 0.06;
      rig.headPivot.rotation.x  = -0.42;

      rig.leftLeg.hip.rotation.x  = -0.06;
      rig.rightLeg.hip.rotation.x =  0.08;
      rig.leftArm.shoulder.rotation.set(-2.78 - bob * 0.12, 0.10,  0.18);
      rig.rightArm.shoulder.rotation.set(-2.66 + bob * 0.12, -0.10, -0.18);
      rig.leftArm.elbow.rotation.x  = -0.18;
      rig.rightArm.elbow.rotation.x = -0.22;
      if (fatigue > 0.3) {
        rig.mouth.scale.set(1.2, 0.65, 0.6);
      }
    } else if (mode === "celebrate") {
      // Triumphant wide V-arms cheer cleanly clear of face!
      const bob = Math.sin(phase);
      rig.hips.position.y = 0.94 + Math.abs(bob) * 0.08;
      rig.torsoPivot.rotation.x = -0.06;
      rig.headPivot.rotation.x  = -0.12;
      rig.leftArm.shoulder.rotation.set(-2.62, 0, -0.46 - bob * 0.14);
      rig.rightArm.shoulder.rotation.set(-2.62, 0,  0.46 + bob * 0.14);
      rig.leftArm.elbow.rotation.x  = -0.18;
      rig.rightArm.elbow.rotation.x = -0.18;
    }
  }

  // 3D Volumetric Breath-Puff Clouds + Flying Sweat Droplets for Exhausted Huffing!
  function createBreathAndSweatFX(scene) {
    const breathGroup = new THREE.Group();
    scene.add(breathGroup);
    const puffGeo = new THREE.SphereGeometry(0.062, 12, 10);
    const puffs = [];
    for (let i = 0; i < 12; i++) {
      const mat = new THREE.MeshBasicMaterial({ color: 0xdff6ff, transparent: true, opacity: 0.0, depthWrite: false });
      const m = new THREE.Mesh(puffGeo, mat);
      breathGroup.add(m);
      puffs.push({ mesh: m, mat, idx: i });
    }
    const sweatGeo = new THREE.SphereGeometry(0.028, 8, 6);
    const sweats = [];
    for (let i = 0; i < 10; i++) {
      const mat = new THREE.MeshBasicMaterial({ color: 0x38eff0, transparent: true, opacity: 0.0 });
      const m = new THREE.Mesh(sweatGeo, mat);
      m.scale.set(0.78, 1.45, 0.78);
      breathGroup.add(m);
      sweats.push({ mesh: m, mat, idx: i });
    }
    return {
      update(t, active, originWorld, forwardVec, intensity = 1.0, showBreath = true) {
        breathGroup.visible = active;
        if (!active) return;
        for (const p of puffs) {
          p.mesh.visible = showBreath;
          if (!showBreath) continue;
          const cycle = ((t * 1.25 + p.idx * 0.083) % 1.0);
          const dist = 0.06 + cycle * 0.72 * intensity;
          const spreadX = (0.14 + Math.sin(p.idx * 2.4) * 0.10) * cycle;
          const riseY   = -0.14 * cycle + Math.cos(p.idx * 1.9) * 0.07 * cycle;
          p.mesh.position.set(
            originWorld.x + forwardVec.x * dist + spreadX,
            originWorld.y + forwardVec.y * dist + riseY,
            originWorld.z + forwardVec.z * dist
          );
          const sc = 0.42 + cycle * 1.45;
          p.mesh.scale.setScalar(sc);
          p.mat.opacity = Math.sin(cycle * Math.PI) * 0.36 * intensity;
        }
        for (const s of sweats) {
          const cyc = ((t * 1.65 + s.idx * 0.13) % 1.0);
          const ang = (s.idx / 10) * Math.PI * 2;
          const r = 0.22 + cyc * 0.38;
          s.mesh.position.set(
            originWorld.x + Math.cos(ang) * r,
            originWorld.y + 0.18 + cyc * 0.24 - cyc * cyc * 0.62,
            originWorld.z + Math.sin(ang) * r
          );
          s.mat.opacity = (1.0 - cyc) * 0.90 * intensity;
        }
      },
    };
  }

  return {
    W, H, RW, RH,
    clamp, lerp, easeOutCubic, easeInOutCubic, easeOutBack,
    createStudio, compositeWithBloom, addFloorGlowPool, addContactShadow, addVolumetricCone,
    makeRadialGlowTexture, makeBrushedMetalTexture,
    evalCameraRig, project3D, createShardBurst,
    rrect, drawGlassPanel, drawVignette, drawTopHUD, drawSubtitlePill, drawFooter, drawProjectedTag, drawProjectedTags,
    // Studio v3 Exports
    unpackBlenderMesh, createCinemaV3, compositeV3, evalCameraRigV3,
    makeXRayShader, makeCardiacOrganShader, makeCinemaMetalShader, makeOrganicFoodShader, makeEnergyRibbonShader,
    drawMinimalCinemaHeader, drawCinemaCallouts, drawCinemaCaptions,
    // Studio v4 Articulated Sim Character Exports
    makeCharacterShader, createSimCharacter, poseSimCharacter, createBreathAndSweatFX,
  };
})();
"""


# ---------------------------------------------------------------------------
# 4. Multi-Worker Parallel Headless Chrome WebGL2 + PyAV Video Renderer
# ---------------------------------------------------------------------------
def _render_chunk_worker(args: tuple[str, int, int, int, str | None, dict[int, str], str]) -> str:
    html_uri, start_f, end_f, fps, qa_dir_str, qa_map, chunk_file = args
    chunk_path = Path(chunk_file)
    if chunk_path.exists() and chunk_path.stat().st_size > 1024:
        print(f"  [worker {start_f}-{end_f}] cached chunk hit", flush=True)
        return chunk_file
    qa_dir = Path(qa_dir_str) if qa_dir_str else None
    frames_bytes: list[bytes] = []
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
            frames_bytes.append(base64.b64decode(jpg_url.split(",", 1)[1]))
            if (idx_i + 1) % 60 == 0 or (idx_i + 1) == (end_f - start_f):
                print(f"  [worker {start_f}-{end_f}] {idx_i + 1}/{end_f - start_f} frames", flush=True)
        browser.close()
    tmp_path = chunk_path.with_suffix(".tmp")
    with tmp_path.open("wb") as f:
        for jb in frames_bytes:
            f.write(len(jb).to_bytes(4, "little"))
            f.write(jb)
    tmp_path.replace(chunk_path)
    return chunk_file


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
    n_workers = workers or min(3, max(1, (os.cpu_count() or 2) - 1))
    t0 = time.time()
    print(
        f"[cinema3d] Rendering {total_frames} frames ({total_dur:.2f}s @ {FPS}fps) "
        f"across {n_workers} parallel WebGL2 workers...",
        flush=True,
    )

    hkey = hashlib.sha256(f"{html_content}|{FPS}|{total_frames}".encode("utf-8")).hexdigest()[:12]
    chunk_dir = html_path.parent / f"_chunks_{html_path.stem}_{hkey}"
    chunk_dir.mkdir(parents=True, exist_ok=True)

    qa_frame_map = {int(round(ts * FPS)): fname for fname, ts in qa_times}
    chunk_size = 120
    tasks = []
    for s_f in range(0, total_frames, chunk_size):
        e_f = min(total_frames, s_f + chunk_size)
        cfile = str(chunk_dir / f"chunk_{s_f:05d}_{e_f:05d}.bin")
        tasks.append((html_uri, s_f, e_f, FPS, str(qa_dir), qa_frame_map, cfile))

    chunk_files: list[str] = []
    with ProcessPoolExecutor(max_workers=n_workers) as pool:
        for res in pool.map(_render_chunk_worker, tasks):
            chunk_files.append(res)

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

    for cfile in chunk_files:
        with open(cfile, "rb") as f:
            while True:
                hdr = f.read(4)
                if not hdr:
                    break
                sz = int.from_bytes(hdr, "little")
                jpg_bytes = f.read(sz)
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
