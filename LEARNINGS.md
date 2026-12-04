# MovingData — Empirical Learnings & Autonomous Pipeline Playbook

> **Single Source of Truth for Automation & AI Agents:**
> Every episode generator, renderer, QA check, and `movingdata-short` agent workflow **MUST** read and enforce the rules in this file before designing, scripting, rendering, or publishing a new Short/Reel. Whenever `check_performance.py` pulls fresh cross-platform metrics, update the benchmark table and rules below.

---

## 1. Cross-Platform Performance Benchmarks (`ep01`–`ep06`)

Measured via YouTube Data/Analytics APIs, Instagram Graph API, and Facebook Page Reels API (`check_performance.py`):

| Episode | Visual Format | Runtime | YT Views | YT Avg View (`%`) | IG Plays (Reach) | IG Avg Watch | FB Plays / Avg | Key Takeaway |
|---|---|---:|---:|---:|---:|---:|---:|---|
| `ep01` AI Sentiment | Slide deck (`title` + `stacked_bars`) | `61s` | `10` | `32.0s` (`52.2%`) | — | — | — | Static `title` card + multi-scene chart switching failed cold feeds. |
| `ep02` PISA Scores | Slide deck (`dual_lines` + bars) | `58s` | `12` | `30.0s` (`51.9%`) | `20` | `6.5s` | — | Abstract line charts lose muted IG scrollers in `<7s`. |
| `ep03` AI Market Share | Slide deck (`territory_map` + donut) | `56s` | `20` | `33.0s` (`59.4%`) | `12` | `11.9s` | — | Better map metaphor, still hurt by static `title` opener. |
| `ep04` Renewables > Coal | Gamified `28×30` pixel conquest | `43s` | `22` | **`34.0s` (`79.8%`)** | `11` | `3.4s` | — | Continuous territory takeover gave **#1 YT retention (`79.8%`)**, but 5s static `title` slide + posting `18m` after `ep03` killed IG reach. |
| **`ep05` Humanity Migration** | **5 full-screen vertical glass physics silos** | `56.3s` | **`130`** | **`40.0s` (`70.4%`)** | **`6,122` (`4,597`)** | **`26.6s`** | `270` / `11.5s` | **Breakout winner (`56` IG likes, `9` saves).** Single full-screen arena + bright `0:00` pouring + `0.2s` country/continent rivalry. |
| `ep06` Life Train Cabin | Dark 3D train cabin + bottom manifest | `41.0s` | **`132`** | *(processing)* | `136` (`112`) | `11.3s` | `141` / `3.5s` | Clean curiosity title + `6:24 PM IST` slot won YT seed views, **but** dark low-contrast palette + split top/bottom panels + `+7%` rushed voice capped IG/FB hold. |

---

## 2. Hard Visual & Retention Laws (Non-Negotiable)

1. **Motion Must Already Be Underway at Frame `0:00` (Zero Opening Freeze):**
   - **Never** open with a static `title` slide (`ep01`–`ep04` lost IG viewers at `3.4s–6.5s`).
   - **Never** hold the starting year (`1980`, `1950`, `Age 15`) visually frozen for `10–15s` while introducing the topic.
   - Pre-seed Frame 0 with mid-air/active particles or ingots, finish any opening slam within `<= 0.45s`, and **advance the data timeline continuously starting at `t <= 0.50s`**.
2. **One Full-Screen Visual Arena — Zero Split Dashboards:**
   - Give the viewer **one** unified physical machine (`~1,250–1,350px` tall) instead of stacking a top chart above a bottom scatter plot or split-flap manifest (`ep05` single arena = `26.6s` IG watch vs. `ep06` cabin + manifest = `11.3s` IG / `3.5s` FB).
   - Keep simultaneous live numbers on screen `<= 10` (e.g., 5 columns × 2 values) with active spotlighting on the country/category currently narrated.
3. **Discrete Physical Micro-Events (`> 2/sec`) Beat Smooth Progress Bars:**
   - Smoothly tweening bars or lines let the eye glaze over once the direction is obvious.
   - Quantize continuous metrics into **discrete physical units** (falling gold bullion bars, pouring population orbs, pixel conquests, venting steam puffs) landing `2–3+` times per second under `180–240 Hz` sub-stepped physics.
4. **Interaction Must *Be* the Causal Data Story (Including Merged Twin Datasets):**
   - Never run decorative physics *next* to numbers. Every physical force must encode a real variable:
     - *Single-dataset flow (`ep05`):* Top portal pouring = births, stack height = total population, cross-silo arcs = net migration, upward beam = natural decrease.
     - *Merged twin-dataset duel (`ep07` Grind Paradox):* Ceiling hydraulic press crushing down = annual working hours vs. 24K gold bullion bars stacking up from the floor = hourly output (`PPP $`), so the **open cyan gap between them** physically reveals free time + wealth.
5. **High-Contrast 3-Color Semantic Discipline:**
   - Cold Reels/Shorts feeds punish dim, moody palettes (`ep06` on FB = `3.5s`). Use deep navy-obsidian (`#070A14`) strictly as background contrast behind **high-luminance neon/metallic focal objects** (e.g., Crimson-Ruby = cost/grind, 24K Gold = wealth/gain, Electric Cyan = free-time/overtake highlight).
   - Never contradict copy with color (if a legend says `"GOLD BAR"`, render 24K gold, not green).

---

## 3. Narration, Pacing & Audio Laws

1. **Natural Human Cadence (`VOICE_RATE = "+0%"`) — Never Speed Up TTS to Shorten Runtime:**
   - Speeding up `en-US-AndrewNeural` to `+7%` or `+8%` makes dense numbers hard to digest (`ep06` lesson).
   - Lock `VOICE_RATE = "+0%"` with **`0.50s–0.60s` inter-beat breath pauses** so every number lands clearly.
   - **How to hit `38–48s` runtime:** Cut UI-explainer meta-talk (*"From the ceiling crushes... from the floor stacks..."* — let visual headers show that in `0.2s`) and trim dead outro tails (`<= 0.5s` pad).
2. **4-Beat Journalistic Story Arc:**
   - **Beat 0 (`0–8s`):** Relatable human question or paradox + concrete anchor stat — while the visual race is *already moving*.
   - **Beat 1 (`8–18s`):** Primary breakout mover (`South Korea`, `Asia/Africa`, `Solar/Wind`) with hard verified numbers.
   - **Beat 2 (`18–28s`):** Overtake / reversal twist across rival countries (`India` vs. `Japan` vs. `USA`).
   - **Beat 3–4 (`28–43s`):** Present-day payoff + crisp causal thesis + **1-sentence personal choice CTA** driving comments (e.g., *"Would you trade extra pay for eleven free weeks?"*).
3. **48 kHz Stereo Studio Mix (`fltp` AAC):**
   - Auto-duck background score smoothly (`~0.28–0.30` in gaps, `~0.10–0.12` under voice).
   - Synthesize subtle stereo-panned physical micro-SFX synced to real data events (pentatonic gold bar clinks, overtake chimes, pneumatic steam vents) tucked strictly beneath the voiceover, with `25ms` cosine voice fades and `np.tanh` soft-limiting.

---

## 4. Publishing, Titles & Distribution Laws

1. ** Curiosity-First Titles Without Academic Clutter:**
   - Strip parenthetical dataset ranges like `(Age 15 to 80)` or `(1980–2023)` from public titles — put dates/sources on screen and in description metadata (`ep06` `"If Your Entire Life Were a Train Cabin"` drove MovingData's fastest YouTube Shorts launch).
2. **Upload Timing & Minimum Spacing:**
   - **Prime daily slot:** **`6:30 PM IST` (`13:00 UTC`)** — catches India evening scroll peak (`6:30–10:30 PM IST`), Europe afternoon, and US East Coast morning (`8:00–9:00 AM ET`). Secondary slot: `8:30–9:00 PM IST`.
   - **Spacing guardrail:** Keep **`>= 18–24 hours`** between uploads (`ep04` uploaded `18 minutes` after `ep03` cannibalized initial feed distribution).
3. **3-Platform Synchronized Publishing + ID Logging:**
   - Publish `public` across **YouTube Shorts** (`upload_to_youtube.py`), **Instagram Reels** (`upload_to_instagram.py`), and **Facebook Page Reels** (`upload_to_facebook.py` 3-phase `rupload.facebook.com` + custom `1080×1920` cover thumbnail).
   - Always record `youtube_id`, `instagram_media_id`, `facebook_video_id`, and `facebook_post_id` in `published_log.json` so `check_performance.py` / `.github/workflows/check_performance.yml` can audit every episode deterministically.

---

## 5. Engineering & Visual QA Guardrails

1. **`edge-tts` Transient WebSocket Resilience:**
   - Microsoft Edge TTS occasionally drops WebSockets (`ConnectionClosedBeforeAudio`, code `1006`) and leaves a `0-byte` `.mp3` that crashes `PyAV`. Always synthesize to `.tmp.mp3` inside a **5-attempt exponential-backoff retry loop**, check `st_size > 500`, and atomically `.replace(out_mp3)`.
2. **Font Glyph Safety on Linux Runners (`LiberationSans-Bold`):**
   - Never use Unicode geometric triangles (`◀`, `▶`, `▲`, `▼`) or emojis in PIL text calls — they render as missing-glyph boxes (`□`) on Ubuntu CI/devboxes. Draw arrows, flags, and icons with crisp `ImageDraw.polygon` / vector primitives.
3. **Physics Badge Stability:**
   - Anchor floating value badges (`$83/hr`, `4.7B`) strictly to **`landed` / settled bodies**, never to newly spawned mid-air particles, so labels rise smoothly instead of jumping `200px` mid-air.
4. **Mandatory 4-Keyframe Visual QA:**
   - Before uploading to Google Drive or publishing, render and visually inspect keyframes at **`t ≈ 0.1s` (Frame-0 motion check)**, **`t ≈ 2–5s` (early progression)**, **mid-video overtake**, and **final hold** to verify zero text collisions and safe-zone compliance (`y < 1850`, right margin clear of Reels icons).
