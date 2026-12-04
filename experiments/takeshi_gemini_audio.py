#!/usr/bin/env python3
"""
Experiment: Multi-speaker Regional Comedy Audio Samples via Gemini TTS
--------------------------------------------------------------------
Generates audio-only (.mp3) commentary tracks for Takeshi's Traffic Arena
in 4 Indian regional varieties:
  - bhojpuri
  - hyderabadi
  - telugu
  - kannada

Features:
- Loads GEMINI_API_KEY from env (or local gitignored gemini_api_key.json fallback).
- Queries GET /v1beta/models dynamically to discover available *-tts* models
  and selects in priority order:
    1. gemini-3.8-flash-tts
    2. gemini-3.8-flash-lite-tts
    3. gemini-2.5-flash-preview-tts
- Dual-schema multi-speaker TTS support:
    * Ustad -> Puck, Chotu -> Sadachbia (both male voices)
    * Gemini 3.8: structured parts[].speechMetadata with 1x fallback on HTTP 400
      to clean "Ustad: ...\nChotu: ..." transcript (no stage directions).
    * Gemini 2.5: Audio Profile + Director's Notes prompt + transcript.
- Free-tier friendly pacing (21s between languages) + 429 retry (24s / retryDelay)
  + immediate failover on limit:0 / 400 / 403 / 404.
- Decodes audio/wav (RIFF) or audio/L16 PCM -> resamples to 48kHz stereo ->
  peak-normalizes to 0.89 -> writes 192 kbps MP3 via PyAV + manifest.json.
"""

from __future__ import annotations

import argparse
import base64
import io
import json
import math
import os
import re
import time
import wave
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import av
import numpy as np
import requests


REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_OUT_DIR = REPO_ROOT / "output" / "audio_samples"
GEMINI_MODELS_URL = "https://generativelanguage.googleapis.com/v1beta/models"
GEMINI_GENERATE_URL_TMPL = (
    "https://generativelanguage.googleapis.com/v1beta/models/{model_id}:generateContent"
)

PRIORITY_TTS_MODELS = [
    "gemini-3.8-flash-tts",
    "gemini-3.8-flash-lite-tts",
    "gemini-2.5-flash-preview-tts",
]

SPEAKER_VOICES = {
    "Ustad": "Puck",
    "Chotu": "Sadachbia",
}

TARGET_SAMPLE_RATE = 48000
TARGET_PEAK = 0.89
TARGET_MP3_BITRATE = 192000


SCRIPTS: dict[str, dict[str, Any]] = {
    "bhojpuri": {
        "language_name": "Bhojpuri (Bihar / Eastern UP)",
        "director_profile": (
            "Ustad is a booming, hyper-energetic Bhojpuri street-cricket announcer; "
            "Chotu is his cheeky, giggling younger sidekick from Patna."
        ),
        "director_notes": (
            "Perform in fast, vibrant rural Bhojpuri comedic commentary style like "
            "classic Takeshi's Castle Hindi dub. Emphasize exclamation beats and "
            "natural belly laughs without rushing over punchlines. Output ONLY the "
            "dialogue spoken in authentic Bhojpuri."
        ),
        "turns": [
            (
                "Ustad",
                "boisterous high-energy sports announcer opening",
                "अरे दादा रे दादा! ताकेशी ट्रैफिक अखाड़ा में चारों गाड़ी एक साथे कूद गइल! ऑटो राजा, नीली कैब, लाल बस आउर ई-रिक्शा में गर्दा टक्कर चालू बा!",
            ),
            (
                "Chotu",
                "playful giggling comic sidekick teasing",
                "हाहाहा! उस्ताद ई लाल बस तऽ पूरा बारात लेके बिना ब्रेक के कूद गइल बा, एकरा तऽ आज खैर नइखे!",
            ),
            (
                "Ustad",
                "dramatic shocked play-by-play exclamation",
                "ओ बाप रे! ऊपर से गिरल बड़का हथौड़ा सीधा लाल बस के कपार पर! बस सीधा चालान वाला गड्ढा में धड़ाम से गिर गइल हो!",
            ),
            (
                "Chotu",
                "roaring laughter mocking the wipeout",
                "हाहाहा! लाल बस के तऽ सवारी के भाड़ा डूब गइल गुरु, सीधा ट्रैफिक हवलदार के चालान कटल!",
            ),
            (
                "Ustad",
                "urgent suspenseful buildup",
                "आउर ई देखा! नीली कैब हीरो बनके वीआईपी कट मारत आगे भागत रहल, बाकी टोल नाका के पिस्टन सामने खड़ा बा!",
            ),
            (
                "Chotu",
                "delighted astonished comic reaction",
                "ओ तेरी के! पिस्टन एक धक्का मारलस आउर कैब भइया सीधा हवा में उड़के गड्ढा में साफ! टाटा बाय बाय हो गइल!",
            ),
            (
                "Ustad",
                "triumphant championship victory call",
                "अंतिम मोड़ पर आपन पीला ऑटो राजा तीन चक्का ड्रिफ्ट मारके बाजी मार लेहलस हो! पूरा मोहल्ला ताली बजावत बा!",
            ),
            (
                "Chotu",
                "warm upbeat closing question to listeners",
                "जय हो ऑटो राजा के! रउआ कवना गाड़ी पर दांव लगवनी हऽ भाई, जल्दी कमेंट में बताईं!",
            ),
        ],
    },
    "hyderabadi": {
        "language_name": "Hyderabadi Dakhini Hindi",
        "director_profile": (
            "Ustad is an animated Old City Hyderabad commentator; Chotu is his "
            "witty Charminar buddy cracking dry Deccani one-liners and laughs."
        ),
        "director_notes": (
            "Perform in unmistakable Hyderabadi Dakhini cadence, elongated vowels on "
            "'arre baawa' and 'nakko', lively Javed Jaffrey Takeshi's Castle comedy "
            "banter, crisp timing and natural laughter. Output ONLY the spoken dialogue."
        ),
        "turns": [
            (
                "Ustad",
                "boisterous high-energy sports announcer opening",
                "अरे बाप रे बाप! ताकेशी ट्रैफिक लफड़े में चारों गाड़ियां एक साथ कूद गए भाई! ऑटो उस्ताद, वीआईपी कैब, लाल बस और टिर्री में खतरनाक जंग शुरू!",
            ),
            (
                "Chotu",
                "playful giggling Deccani sidekick",
                "हाहाहा! मियां वो लाल बस वाले को देखो, चारमीनार के पास भी इतनी स्लो नहीं चलाता जितना हवा में लटक रहा!",
            ),
            (
                "Ustad",
                "dramatic shocked play-by-play exclamation",
                "अरे नक्को रे भाई! बड़ा हथौड़ा सीधा लाल बस के खोपड़ी पे धड़ाम से पड़ा! बस तो सीधा गड्ढे में जाके पलटी खा गई!",
            ),
            (
                "Chotu",
                "roaring laughter mocking the wipeout",
                "हाहाहा! इसके तो पूरे पैसे डूब गए उस्ताद! अब बस वाले का चालान सीधा ऊपर वाला काटेगा, खेल खतम पैसा हजम!",
            ),
            (
                "Ustad",
                "urgent suspenseful buildup",
                "उधर देखो पिल्ला क्या कर रहा! नीली वीआईपी कैब कायकू इतना उछल रही थी, आगे टोल नाका का पिस्टन तैयार खड़ा है!",
            ),
            (
                "Chotu",
                "delighted astonished comic reaction",
                "अरे अम्मा! पिस्टन ने एक झटका दिया और कैब वाला सीधा बिरयानी के प्लेट जैसा पलटके बाहर फेंका गया रे बावा!",
            ),
            (
                "Ustad",
                "triumphant championship victory call",
                "आखिर में अपना पीला ऑटो उस्ताद रॉकेट के जैसा तीन चक्का कट मारके ट्रॉफी जीत गया भाई! क्या गजब चलाया मियां!",
            ),
            (
                "Chotu",
                "warm upbeat closing question to listeners",
                "माशाअल्लाह क्या ड्राइविंग थी! तुम लोग कौनसी गाड़ी पे शर्त लगाए थे यारो, कमेंट में बोलो जल्दी!",
            ),
        ],
    },
    "telugu": {
        "language_name": "Telugu (Mass Comedy Commentary)",
        "director_profile": (
            "Ustad is a fiery Telugu mass-entertainer sports announcer; Chotu is "
            "his cheeky Hyderabadi-Telugu comic partner with infectious laughs."
        ),
        "director_notes": (
            "Perform in punchy, natural spoken Telugu mass comedy style like a crazy "
            "obstacle-show commentary duo. Keep delivery brisk, expressive, and full "
            "of genuine laughter without robotic pauses. Output ONLY the Telugu dialogue."
        ),
        "turns": [
            (
                "Ustad",
                "boisterous high-energy sports announcer opening",
                "అరె బాబోయ్! తకేషి ట్రాఫిక్ సమరంలో నాలుగు బండ్లు ఒక్కసారిగా దూకేశాయి గురూ! ఆటో రాజా, బ్లూ క్యాబ్, ఎర్ర బస్సు, ఈ-రిక్షా మధ్య రచ్చ రంబోలా మొదలైంది!",
            ),
            (
                "Chotu",
                "playful giggling comic sidekick teasing",
                "హహహా! గురూ ఆ ఎర్ర బస్సు చూడండి, బ్రేకులు లేకుండా సినిమా స్టంట్ వేస్తున్నట్టు ఎగిరి వస్తోంది!",
            ),
            (
                "Ustad",
                "dramatic shocked play-by-play exclamation",
                "అయ్యో దేవుడా! పెద్ద సుత్తి దెబ్బకు ఎర్ర బస్సు సీదా గుంతలో ఢమాల్ అని పడిపోయింది రా భయ్యా!",
            ),
            (
                "Chotu",
                "roaring laughter mocking the wipeout",
                "హహహా! బస్సు ఖేల్ ఖతం, దుకాణం బంద్ గురూ! టికెట్ డబ్బులు అన్నీ గంగలో కలిశాయి, ఫుల్ కామెడీ!",
            ),
            (
                "Ustad",
                "urgent suspenseful buildup",
                "ఇటు చూడండి! నీలం క్యాబ్ హీరోలాగా ఓవర్ టేక్ కొట్టి ముందుకు ఉరికింది కానీ, ఎదురుగా టోల్ గేట్ పిస్టన్ రెడీగా ఉంది!",
            ),
            (
                "Chotu",
                "delighted astonished comic reaction",
                "అమ్మ బాబోయ్! పిస్టన్ ఒక్క దెబ్బ కొట్టగానే క్యాబ్ గాల్లో పల్టీలు కొట్టి సీదా అవుట్ అయిపోయింది మావా!",
            ),
            (
                "Ustad",
                "triumphant championship victory call",
                "చివరికి మన పసుపు ఆటో రాజా మెరుపు కట్ కొట్టి ట్రోఫీ కొట్టేశాడు గురూ! అది మన ఆటో పవర్ అంటే!",
            ),
            (
                "Chotu",
                "warm upbeat closing question to listeners",
                "సూపర్ రా భయ్యా! మరి మీరు ఏ బండి గెలుస్తుందని బెట్ కట్టారో వెంటనే కామెంట్ చేయండి!",
            ),
        ],
    },
    "kannada": {
        "language_name": "Kannada (Bengaluru Auto-Stand Comedy)",
        "director_profile": (
            "Ustad is an energetic Bengaluru stadium announcer; Chotu is his "
            "mischievous local auto-stand friend cracking Silk Board jokes."
        ),
        "director_notes": (
            "Perform in natural colloquial Bengaluru Kannada comedy commentary style. "
            "Vibrant sports excitement mixed with teasing laughter on 'Silk Board' and "
            "'guru' exclamations. Output ONLY the Kannada spoken dialogue."
        ),
        "turns": [
            (
                "Ustad",
                "boisterous high-energy sports announcer opening",
                "ಅರೆ ಬಾಪ್ ರೇ! ತಕೇಶಿ ಟ್ರಾಫಿಕ್ ಅಖಾಡದಲ್ಲಿ ನಾಲ್ಕು ಗಾಡಿ ಒಟ್ಟಿಗೆ ಧುಮುಕಿದೆ ಗುರು! ಆಟೋ ರಾಜ, ಬ್ಲೂ ಕ್ಯಾಬ್, ಕೆಂಪು ಬಸ್ಸು ಮತ್ತೆ ಇ-ರಿಕ್ಷಾ ನಡುವೆ ಫುಲ್ ಟಕ್ಕರ್ ಶುರು!",
            ),
            (
                "Chotu",
                "playful giggling comic sidekick teasing",
                "ಹಹಹಾ! ಗುರು ಆ ಕೆಂಪು ಬಸ್ಸು ನೋಡು, ಸಿಲ್ಕ್ ಬೋರ್ಡ್ ಟ್ರಾಫಿಕ್ ಬಿಟ್ಟು ಇಲ್ಲಿ ಹಾರಾಡೋಕೆ ಬಂದಿದೆ!",
            ),
            (
                "Ustad",
                "dramatic shocked play-by-play exclamation",
                "ಅಯ್ಯೋ ಶಿವನೇ! ದೊಡ್ಡ ಸುತ್ತಿಗೆ ಏಟಿಗೆ ಕೆಂಪು ಬಸ್ಸು ಸೀದಾ ಗುಂಡಿ ಒಳಗೆ ಧಡಾರ್ ಅಂತ ಬಿದ್ದೋಯ್ತು ಗುರು!",
            ),
            (
                "Chotu",
                "roaring laughter mocking the wipeout",
                "ಹಹಹಾ! ಬಸ್ಸಿನ ಕಥೆ ಇಲ್ಲೇ ಕ್ಲೋಸ್ ಗುರು! ಕಂಡಕ್ಟರ್ ಚಿಲ್ಲರೆ ಎಲ್ಲಾ ಗುಂಡಿಗೆ ಬಿದ್ದು ಹೋಯ್ತು, ಸೂಪರ್ ಕಾಮಿಡಿ!",
            ),
            (
                "Ustad",
                "urgent suspenseful buildup",
                "ಇಲ್ಲಿ ನೋಡಿ! ನೀಲಿ ಕ್ಯಾಬ್ ಫುಲ್ ಸ್ಪೀಡಲ್ಲಿ ಹೀರೋ ತರ ಮುಂದೆ ನುಗ್ಗಿತ್ತು, ಆದ್ರೆ ಮುಂದೆ ಪಿಸ್ಟನ್ ಕಾಯ್ತಾ ಇದೆ!",
            ),
            (
                "Chotu",
                "delighted astonished comic reaction",
                "ಅಬ್ಬಬ್ಬಾ! ಪಿಸ್ಟನ್ ಒಂದೇ ಏಟಿಗೆ ಕ್ಯಾಬ್ ಕೂಡ ಗಾಳಿಯಲ್ಲಿ ಹಾರಿ ಗುಂಡಿಗೆ ಬಿದ್ದು ಔಟ್ ಆಯ್ತು ಮಗಾ!",
            ),
            (
                "Ustad",
                "triumphant championship victory call",
                "ಕೊನೆಗೂ ನಮ್ಮ ಹಳದಿ ಆಟೋ ರಾಜ ಸೂಪರ್ ಕಟ್ ಹೊಡೆದು ಕಪ್ ಗೆದ್ದುಬಿಟ್ಟ ಗುರು! ಬೆಂಗಳೂರು ಆಟೋ ಪವರ್ ಅಂದ್ರೆ ಇದೇನೆ!",
            ),
            (
                "Chotu",
                "warm upbeat closing question to listeners",
                "ಭರ್ಜರಿ ಡ್ರೈವಿಂಗ್ ಗುರು! ನೀವು ಯಾವ ಗಾಡಿ ಮೇಲೆ ಬೆಟ್ ಕಟ್ಟಿದ್ರಿ ಅಂತ ಬೇಗ ಕಾಮೆಂಟ್ ಮಾಡಿ!",
            ),
        ],
    },
}


def load_gemini_api_key() -> str:
    """Load Gemini API key from env var or gitignored local JSON file."""
    env_key = os.environ.get("GEMINI_API_KEY", "").strip()
    if env_key:
        return env_key

    candidates = [
        REPO_ROOT / "gemini_api_key.json",
        REPO_ROOT / "credentials" / "gemini_api_key.json",
    ]
    for path in candidates:
        if not path.is_file():
            continue
        raw = path.read_text(encoding="utf-8").strip()
        if not raw:
            continue
        try:
            data = json.loads(raw)
        except json.JSONDecodeError:
            return raw
        if isinstance(data, str) and data.strip():
            return data.strip()
        if isinstance(data, dict):
            for field in ("GEMINI_API_KEY", "gemini_api_key", "api_key", "apiKey", "key"):
                val = data.get(field)
                if isinstance(val, str) and val.strip():
                    return val.strip()

    raise RuntimeError(
        "GEMINI_API_KEY not found in environment or local gemini_api_key.json."
    )


def discover_tts_models(api_key: str) -> tuple[list[str], list[str]]:
    """Query GET /v1beta/models and return (ordered_candidates, all_tts_models)."""
    resp = requests.get(
        GEMINI_MODELS_URL,
        headers={"x-goog-api-key": api_key},
        params={"pageSize": 1000},
        timeout=30,
    )
    if resp.status_code != 200:
        raise RuntimeError(
            f"GET /v1beta/models failed with HTTP {resp.status_code}: {resp.text[:400]}"
        )
    payload = resp.json()
    all_tts: list[str] = []
    for entry in payload.get("models", []):
        name = str(entry.get("name", ""))
        short = name.removeprefix("models/")
        if "tts" in short.lower():
            methods = entry.get("supportedGenerationMethods", [])
            if not methods or "generateContent" in methods:
                all_tts.append(short)

    ordered = [m for m in PRIORITY_TTS_MODELS if m in all_tts]
    for m in all_tts:
        if m not in ordered and "pro" not in m.lower():
            ordered.append(m)

    if not ordered:
        raise RuntimeError(
            f"No usable Flash TTS models found in /v1beta/models. Discovered TTS: {all_tts}"
        )
    return ordered, all_tts


def _speaker_voice_configs() -> dict[str, Any]:
    return {
        "multiSpeakerVoiceConfig": {
            "speakerVoiceConfigs": [
                {
                    "speaker": spk,
                    "voiceConfig": {"prebuiltVoiceConfig": {"voiceName": voice}},
                }
                for spk, voice in SPEAKER_VOICES.items()
            ]
        }
    }


def build_payload_38_structured(lang: str) -> dict[str, Any]:
    """Gemini 3.8 primary schema: structured speechMetadata per part."""
    turns = SCRIPTS[lang]["turns"]
    parts = [
        {
            "text": text,
            "speechMetadata": {
                "speaker": spk,
                "style": style,
            },
        }
        for spk, style, text in turns
    ]
    return {
        "contents": [{"role": "user", "parts": parts}],
        "generationConfig": {
            "responseModalities": ["AUDIO"],
            "speechConfig": _speaker_voice_configs(),
        },
    }


def build_payload_38_transcript(lang: str) -> dict[str, Any]:
    """Gemini 3.8 fallback schema: clean Speaker: line transcript (no stage directions)."""
    turns = SCRIPTS[lang]["turns"]
    transcript = "\n".join(f"{spk}: {text}" for spk, _style, text in turns)
    return {
        "contents": [{"role": "user", "parts": [{"text": transcript}]}],
        "generationConfig": {
            "responseModalities": ["AUDIO"],
            "speechConfig": _speaker_voice_configs(),
        },
    }


def build_payload_25(lang: str) -> dict[str, Any]:
    """Gemini 2.5 schema: Audio Profile + Director's Notes + multi-speaker transcript."""
    spec = SCRIPTS[lang]
    transcript = "\n".join(f"{spk}: {text}" for spk, _style, text in spec["turns"])
    prompt = (
        f"Audio Profile:\n{spec['director_profile']}\n\n"
        f"Director's Notes:\n{spec['director_notes']}\n\n"
        f"Transcript:\n{transcript}"
    )
    return {
        "contents": [{"role": "user", "parts": [{"text": prompt}]}],
        "generationConfig": {
            "responseModalities": ["AUDIO"],
            "speechConfig": _speaker_voice_configs(),
        },
    }


def _is_limit_zero_429(body_text: str) -> bool:
    low = body_text.lower()
    return (
        "limit: 0" in low
        or '"quota_value": "0"' in low
        or '"quota_value": 0' in low
        or '"limit": 0' in low
        or '"limit":0' in low
    )


def _parse_retry_delay(body_text: str, default: float = 24.0) -> float:
    m = re.search(r'"retryDelay"\s*:\s*"(\d+(?:\.\d+)?)s"', body_text)
    if m:
        val = float(m.group(1))
        return max(5.0, min(val + 1.5, 65.0))
    m2 = re.search(r"retry in (\d+(?:\.\d+)?)s", body_text, re.IGNORECASE)
    if m2:
        val = float(m2.group(1))
        return max(5.0, min(val + 1.5, 65.0))
    return default


def _extract_inline_audio(resp_json: dict[str, Any]) -> tuple[bytes, str]:
    candidates = resp_json.get("candidates", [])
    if not candidates:
        raise ValueError(f"Missing candidates in response: {str(resp_json)[:400]}")
    parts = candidates[0].get("content", {}).get("parts", [])
    for part in parts:
        inline = part.get("inlineData") or part.get("inline_data")
        if inline and inline.get("data"):
            raw = base64.b64decode(inline["data"])
            mime = str(inline.get("mimeType") or inline.get("mime_type") or "audio/L16;rate=24000")
            return raw, mime
    raise ValueError(f"No inlineData audio part found in candidate parts: {str(parts)[:400]}")


def _raw_audio_to_stereo_48k(raw_bytes: bytes, mime_type: str) -> np.ndarray:
    """Decode RIFF WAV or raw L16 PCM bytes and resample to 48kHz stereo float32 [-1, 1]."""
    if raw_bytes[:4] == b"RIFF":
        in_buf = io.BytesIO(raw_bytes)
    else:
        rate_m = re.search(r"rate=(\d+)", mime_type)
        chan_m = re.search(r"channels=(\d+)", mime_type)
        in_rate = int(rate_m.group(1)) if rate_m else 24000
        in_ch = int(chan_m.group(1)) if chan_m else 1
        wav_io = io.BytesIO()
        with wave.open(wav_io, "wb") as wf:
            wf.setnchannels(in_ch)
            wf.setsampwidth(2)
            wf.setframerate(in_rate)
            wf.writeframes(raw_bytes)
        in_buf = io.BytesIO(wav_io.getvalue())

    resampler = av.AudioResampler(
        format="fltp",
        layout="stereo",
        rate=TARGET_SAMPLE_RATE,
    )
    chunks: list[np.ndarray] = []
    with av.open(in_buf, mode="r") as container:
        audio_stream = next(s for s in container.streams if s.type == "audio")
        for frame in container.decode(audio_stream):
            for out_frame in resampler.resample(frame):
                arr = out_frame.to_ndarray().astype(np.float32)
                if arr.shape[0] == 1:
                    arr = np.repeat(arr, 2, axis=0)
                chunks.append(arr)
        for out_frame in resampler.resample(None):
            arr = out_frame.to_ndarray().astype(np.float32)
            if arr.shape[0] == 1:
                arr = np.repeat(arr, 2, axis=0)
            chunks.append(arr)

    if not chunks:
        raise RuntimeError("Decoded audio produced zero samples.")
    stereo = np.concatenate(chunks, axis=1)

    peak = float(np.max(np.abs(stereo)))
    if peak < 1e-6:
        raise RuntimeError(f"Decoded audio is silent (peak={peak:.2e}).")
    stereo = stereo * (TARGET_PEAK / peak)
    return stereo


def encode_mp3_48k_stereo(stereo: np.ndarray, out_mp3: Path) -> dict[str, float | int]:
    """Encode a (2, N) float32 48kHz stereo array into 192 kbps MP3 and return metrics."""
    out_mp3.parent.mkdir(parents=True, exist_ok=True)
    frame_samples = 1152
    n_samples = stereo.shape[1]

    with av.open(str(out_mp3), mode="w") as container:
        try:
            stream = container.add_stream("mp3", rate=TARGET_SAMPLE_RATE, layout="stereo")
        except Exception:
            stream = container.add_stream("libmp3lame", rate=TARGET_SAMPLE_RATE, layout="stereo")
        stream.bit_rate = TARGET_MP3_BITRATE
        enc_fmt = stream.codec_context.format.name
        resampler = av.AudioResampler(
            format=enc_fmt,
            layout="stereo",
            rate=TARGET_SAMPLE_RATE,
        )

        pts = 0
        for start in range(0, n_samples, frame_samples):
            chunk = stereo[:, start : start + frame_samples]
            f = av.AudioFrame.from_ndarray(
                np.ascontiguousarray(chunk, dtype=np.float32),
                format="fltp",
                layout="stereo",
            )
            f.sample_rate = TARGET_SAMPLE_RATE
            f.pts = pts
            pts += chunk.shape[1]
            for rf in resampler.resample(f):
                for pkt in stream.encode(rf):
                    container.mux(pkt)
        for rf in resampler.resample(None):
            for pkt in stream.encode(rf):
                container.mux(pkt)
        for pkt in stream.encode(None):
            container.mux(pkt)

    return probe_mp3(out_mp3)


def probe_mp3(mp3_path: Path) -> dict[str, float | int]:
    """Decode written MP3 via PyAV to measure duration, sample rate, RMS dBFS, and peak."""
    chunks: list[np.ndarray] = []
    sr = TARGET_SAMPLE_RATE
    ch = 2
    resampler = av.AudioResampler(format="fltp", layout="stereo", rate=TARGET_SAMPLE_RATE)
    with av.open(str(mp3_path), mode="r") as container:
        stream = next(s for s in container.streams if s.type == "audio")
        sr = int(stream.codec_context.sample_rate or TARGET_SAMPLE_RATE)
        ch = int(stream.codec_context.channels or 2)
        for frame in container.decode(stream):
            for rf in resampler.resample(frame):
                chunks.append(rf.to_ndarray().astype(np.float32))
        for rf in resampler.resample(None):
            chunks.append(rf.to_ndarray().astype(np.float32))

    if not chunks:
        raise RuntimeError(f"Probing {mp3_path} decoded zero frames.")
    audio = np.concatenate(chunks, axis=1)
    peak = float(np.max(np.abs(audio)))
    rms = float(np.sqrt(np.mean(np.square(audio))))
    rms_dbfs = 20.0 * math.log10(max(rms, 1e-12))
    duration_s = audio.shape[1] / float(TARGET_SAMPLE_RATE)
    return {
        "duration_s": round(duration_s, 3),
        "sample_rate": sr,
        "channels": ch,
        "peak": round(peak, 4),
        "rms": round(rms, 5),
        "rms_dbfs": round(rms_dbfs, 2),
        "size_bytes": mp3_path.stat().st_size,
    }


def synthesize_language(
    lang: str,
    api_key: str,
    candidate_models: list[str],
    out_dir: Path,
) -> dict[str, Any]:
    """Call Gemini TTS across prioritized models with retries/failover and save MP3."""
    errors: list[str] = []

    for model_id in candidate_models:
        is_38 = "3.8" in model_id
        schemas = (
            [
                ("3.8-speechMetadata", build_payload_38_structured(lang)),
                ("3.8-transcript-fallback", build_payload_38_transcript(lang)),
            ]
            if is_38
            else [("2.5-director-notes", build_payload_25(lang))]
        )

        schema_idx = 0
        retries_429 = 0
        retries_5xx = 0
        url = GEMINI_GENERATE_URL_TMPL.format(model_id=model_id)

        while schema_idx < len(schemas):
            schema_name, payload = schemas[schema_idx]
            t0 = time.monotonic()
            print(
                f"[{lang}] Trying model={model_id} schema={schema_name} ...",
                flush=True,
            )
            try:
                resp = requests.post(
                    url,
                    headers={
                        "x-goog-api-key": api_key,
                        "Content-Type": "application/json",
                    },
                    json=payload,
                    timeout=180,
                )
            except requests.RequestException as exc:
                if retries_5xx < 2:
                    retries_5xx += 1
                    print(
                        f"[{lang}] Network/timeout error ({exc}); retrying in 5s ({retries_5xx}/2)",
                        flush=True,
                    )
                    time.sleep(5.0)
                    continue
                errors.append(f"{model_id}({schema_name}): network error {exc}")
                break

            status = resp.status_code
            if status == 200:
                elapsed_s = round(time.monotonic() - t0, 2)
                resp_json = resp.json()
                raw_bytes, mime_type = _extract_inline_audio(resp_json)
                stereo = _raw_audio_to_stereo_48k(raw_bytes, mime_type)
                out_mp3 = out_dir / f"takeshi_gemini_{lang}.mp3"
                probe = encode_mp3_48k_stereo(stereo, out_mp3)
                print(
                    f"[{lang}] OK model={model_id} schema={schema_name} "
                    f"elapsed={elapsed_s}s duration={probe['duration_s']}s "
                    f"rms={probe['rms_dbfs']}dBFS size={probe['size_bytes']}B",
                    flush=True,
                )
                return {
                    "language": lang,
                    "language_name": SCRIPTS[lang]["language_name"],
                    "file": str(out_mp3.relative_to(REPO_ROOT)),
                    "model_used": model_id,
                    "schema_used": schema_name,
                    "input_mime_type": mime_type,
                    "speaker_voices": SPEAKER_VOICES,
                    "elapsed_s": elapsed_s,
                    **probe,
                }

            body_snippet = resp.text[:400].replace("\n", " ")
            if status == 400:
                if is_38 and schema_idx == 0 and len(schemas) > 1:
                    print(
                        f"[{lang}] HTTP 400 on {schema_name} ({body_snippet}); falling back once on {model_id}",
                        flush=True,
                    )
                    schema_idx += 1
                    continue
                errors.append(f"{model_id}({schema_name}): HTTP 400 {body_snippet}")
                break

            if status in (403, 404):
                print(
                    f"[{lang}] HTTP {status} on {model_id} ({body_snippet}); failing over",
                    flush=True,
                )
                errors.append(f"{model_id}({schema_name}): HTTP {status} {body_snippet}")
                break

            if status == 429:
                if _is_limit_zero_429(resp.text):
                    print(
                        f"[{lang}] HTTP 429 limit:0 on {model_id}; failing over immediately",
                        flush=True,
                    )
                    errors.append(f"{model_id}({schema_name}): HTTP 429 limit:0 {body_snippet}")
                    break
                if retries_429 < 4:
                    retries_429 += 1
                    delay = _parse_retry_delay(resp.text, default=24.0)
                    print(
                        f"[{lang}] HTTP 429 rate-limit on {model_id}; sleeping {delay:.1f}s (retry {retries_429}/4)",
                        flush=True,
                    )
                    time.sleep(delay)
                    continue
                errors.append(f"{model_id}({schema_name}): HTTP 429 exhausted retries {body_snippet}")
                break

            if status >= 500 and retries_5xx < 2:
                retries_5xx += 1
                print(
                    f"[{lang}] HTTP {status} on {model_id}; retrying in 5s ({retries_5xx}/2)",
                    flush=True,
                )
                time.sleep(5.0)
                continue

            errors.append(f"{model_id}({schema_name}): HTTP {status} {body_snippet}")
            break

    raise RuntimeError(
        f"All candidate Gemini TTS models failed for '{lang}': " + " | ".join(errors)
    )


def run_self_test_mp3(out_dir: Path) -> None:
    """Offline synthetic PCM->WAV->48kHz stereo->192kbps MP3 verification."""
    sr_in = 24000
    dur = 1.5
    t = np.linspace(0, dur, int(sr_in * dur), endpoint=False, dtype=np.float32)
    wave_f = 0.25 * np.sin(2.0 * math.pi * 440.0 * t)
    pcm16 = np.clip(wave_f * 32767.0, -32768, 32767).astype("<i2")

    wav_io = io.BytesIO()
    with wave.open(wav_io, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr_in)
        wf.writeframes(pcm16.tobytes())

    stereo = _raw_audio_to_stereo_48k(wav_io.getvalue(), "audio/wav")
    tmp_mp3 = out_dir / "_self_test_tmp.mp3"
    try:
        metrics = encode_mp3_48k_stereo(stereo, tmp_mp3)
        print("SELF_TEST_MP3 OK:", json.dumps(metrics))
    finally:
        if tmp_mp3.exists():
            tmp_mp3.unlink()


def main() -> int:
    parser = argparse.ArgumentParser(description="Generate Takeshi Gemini TTS audio samples.")
    parser.add_argument(
        "--lang",
        choices=["bhojpuri", "hyderabadi", "telugu", "kannada", "all"],
        default="all",
        help="Language sample to generate (default: all).",
    )
    parser.add_argument(
        "--out-dir",
        type=Path,
        default=DEFAULT_OUT_DIR,
        help="Output directory for MP3s and manifest.json.",
    )
    parser.add_argument(
        "--pacing-seconds",
        type=float,
        default=21.0,
        help="Sleep seconds between languages on Free tier (default: 21.0).",
    )
    parser.add_argument(
        "--self-test-mp3",
        action="store_true",
        help="Run offline synthetic PCM->MP3 PyAV verification and exit.",
    )
    parser.add_argument(
        "--check-models",
        action="store_true",
        help="Only query GET /v1beta/models and print discovered TTS candidates.",
    )
    args = parser.parse_args()

    if args.self_test_mp3:
        run_self_test_mp3(args.out_dir)
        return 0

    api_key = load_gemini_api_key()
    ordered_models, all_tts = discover_tts_models(api_key)
    print(f"Discovered TTS models: {all_tts}", flush=True)
    print(f"Prioritized candidate list: {ordered_models}", flush=True)

    if args.check_models:
        return 0

    langs = (
        ["bhojpuri", "hyderabadi", "telugu", "kannada"]
        if args.lang == "all"
        else [args.lang]
    )
    args.out_dir.mkdir(parents=True, exist_ok=True)

    results: list[dict[str, Any]] = []
    for idx, lang in enumerate(langs):
        if idx > 0 and args.pacing_seconds > 0:
            print(
                f"Pacing sleep {args.pacing_seconds:.1f}s before '{lang}' to respect 3 RPM free tier...",
                flush=True,
            )
            time.sleep(args.pacing_seconds)
        entry = synthesize_language(lang, api_key, ordered_models, args.out_dir)
        results.append(entry)

    manifest = {
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "discovered_tts_models": all_tts,
        "prioritized_candidates": ordered_models,
        "target_sample_rate": TARGET_SAMPLE_RATE,
        "target_bitrate_bps": TARGET_MP3_BITRATE,
        "samples": results,
    }
    manifest_path = args.out_dir / "manifest.json"
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote manifest: {manifest_path}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
