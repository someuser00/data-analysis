# MovingData Experiments Lab (`experiments/`)

Isolated sandbox for testing new visual storytelling formats, physics engines, and audio designs **without touching the daily production pipeline** (`render_short.py`, `episodes/`, or `.github/workflows/daily_publish.yml`).

> **Rule:** Scripts in `experiments/` are never auto-published to YouTube or Instagram. Preview via Google Drive first, and only promote/upload when explicitly approved.

---

## Experiment Log (Dataset: World Population & Migration, 1950 → 2050)
*Verified data: UN World Population Prospects (2024), IOM World Migration Report, Our World in Data.*

| # | Script | Concept | What Worked / What We Learned |
|---|---|---|---|
| 1 | `neon_gravity_swarm.py` | Synthwave neon gravity wells + 500 orbiting particles | Looked clean visually, but static well positions felt too passive and low-drama. |
| 2 | `physics_arena_clash.py` | 180 Hz bouncing continent orbs + reactive bumper walls + musical bounce plucks | Much more kinetic and fun, **but** bouncing felt like a game *alongside* the data rather than telling the causal story of population growth. |
| 3 | `living_population_colony.py` | Cute neon "Animos" (`1 Animo = 20M humans`) splitting via mitosis inside resizing treemap chambers | Right storytelling direction (every pop = +20M humans), but Animos clumped in place inside static boxes. |
| 4 | `animo_gravity_chambers.py` | 5 side-by-side neon glass silos with 240 Hz gravity, recoiling birth portals, squishy bonks (`> <`), calibrated `1B–5B` scale lines, and cyan overtake laser | Huge leap in clarity and tactile joy: pouring = births, physical pile height = real billions, Europe's beam-out = post-2025 decline. |
| 5 | `animo_migration_chambers.py` | **Winner (`ep05`):** Real-direction cross-tube **Migration Arcs**, Europe's `LOW BIRTHS > MIGRATION` twist, synced `edge-tts` narration, and auto-ducked 120 BPM groove | **Published (`ep05`, 56.3s) — 6,100+ IG views (`26.6s` avg watch).** High-brightness `0:00` kinetic pouring + `0.2s` continent recognition crushed cold Reels feeds. |
| 6 | `life_companions_chambers.py` | 6 glass companion silos + 88 color-morphing arcs (`Age 15 → 80` OWID/ATUS) | Strong data story, but reused the silo/bubble aesthetic. |
| 7 | `life_train_express.py` | Top-down bullet-train carriage + boarding/departing station platforms | Broke away from silos, though top-down silhouettes still resembled dots at phone scale. |
| 8 | `life_train_cinematic.py` | **Published (`ep06`):** Zero-bubble 1-point perspective 72-seat train cabin, sculpted silhouettes, Dawn→Starlight sky, split-flap manifest, storyteller voice + felt piano (`41.0s`) | **Improved YouTube Shorts launch (`98` views in 3.6h)** via `6:24 PM IST` slot + story title, while IG (`11.2s` avg) & FB (`3.6s` avg) showed muted scrollers need brighter `0:00` kinetic motion & faster zero-legend decoding. |
| 9 | `grind_paradox_scissors.py` | **Twin-Dataset Duel (v1):** Opposing horizontal pistons + bottom 2D Paradox Curve (`1980–2023`) | Natural `+0%` pacing felt great, **but** QA against `ep05` showed two stacked panels + 25 numbers risked repeating `ep06`'s dashboard-split fatigue. |
| 10 | `grind_paradox_press.py` | **Twin-Dataset Physics Machine (`Concept A`):** 5 full-screen vertical shafts (`1,294px` tall, zero bottom chart) — **Crimson Hydraulic Work Press** crushing down from ceiling (`Hours/yr`) vs. **110 falling/bouncing 24K Gold Bullion Bars** (`$2.50/hr` each) stacking up from floor, Frame-0 mid-air motion + continuous year tick from `0.45s` + `+0%` natural voice (`43.0s`) | **Hits all empirical retention laws:** Frame-0 motion, zero `1980` freeze, 1 full-screen arena, `>2.5/sec` discrete gold bar drops, and clear country rivalry. |
| 11 | `takeshi_auto_arena.py` | **4-Language Regional Chaos Gauntlet:** *Takeshi's Castle* obstacle course (**Auto Raja vs. VIP Cab vs. Lal Bus vs. Tirri E-Rickshaw**) rendered across **Bhojpuri**, **Hyderabadi Hindi**, **Telugu**, and **Kannada** (`34.9s–43.5s`) with unique per-channel accent palettes (`pHash` differentiation), native Noto Indic scripts (`raqm`/`harfbuzz`), 180 Hz beat-synced eliminations, double auto-horn, and 132 BPM arcade SFX | Validates technical feasibility + audio tone of regional street-slang commentary with `edge-tts` (`hi-IN-MadhurNeural`, `te-IN-MohanNeural`, `kn-IN-GaganNeural`); ready for user review before multi-channel launch. |
| 12 | `lonely_world_map.py` & `lonely_night_towers.py` | **Loneliness vs. Wealth Prototypes (v1–v2):** World map pins (`v1`) and 5-skyscraper 100-window grid (`v2`, Gallup 142 countries + World Bank PPP GDP) | Taught us **zero bright inverse-filler** (`94` cyan windows made `6%` and `36%` look identical) and motivated `WordBoundary` sync. |
| 13 | `lonely_shatter_paradox.py` | **Staged (`ep08`):** 5-column **Expectation-Shatter Arena** (`POOREST · RICH · VIETNAM · KUWAIT · PHILIPPINES`) — Frame-0 holographic `EXP` skyline, `>3.5/sec` discrete `1%` brick + 24K Gold drops, 23px Bold gate pills, `WordBoundary`-locked glass shatters, center-column `6%` Vietnam payoff clear of Reels UI, and `+0%` `en-US-AndrewNeural` (`~41s`) | Passes every pre-publish fact-check, safe-zone, legibility, discrete-event, and runtime guardrail from `LEARNINGS.md`. |
| 14 | `health_lifespan_paradox.py` | **Prototype v2 (`ep09` candidate):** **Lifespan vs. Healthcare Bill Kinetic Arena (`2000–2023`, WHO GHED + UN WPP across 192 countries)** — `0.00s→1.85s` full-shaft waterfall, dual ceiling nozzles with recoil, tapered comet-tail drops + squash-bounce (`281` landings = `7.64/sec`), `30fps` scrolling ECG monitors, sweeping `80 YR` laser, `S. Korea → USA` bridge, `Costa Rica → USA` Bezier victory arc, `EXP 85Y` shockwave + 38 shards, `Japan → USA` golden sightline, and zero multi-digit spoken figures (`36.77s`, `3.20s` final hold) | Eliminates spoken multi-digit slowdown (*"tripled"*, *"seven times less"*, *"less than half"*) while multiplying kinetic density `2.4×` over v1. |

---

## Creative & Technical Playbook (Synced with [`../LEARNINGS.md`](../LEARNINGS.md))
> See [`../LEARNINGS.md`](../LEARNINGS.md) for the full cross-platform analytics table (`ep01`–`ep06`) and mandatory production rules.

1. **Motion at `0:00` + Single Full-Screen Arena:** Start with particles/bars already moving on Frame 0, advance years continuously from `<= 0.50s` (never freeze the starting year for `10s+`), and keep one unified full-screen machine rather than split top/bottom panels.
2. **Interaction must *be* the data story:** Every physical action (pouring, stacking, pressing down, arcing across silos) must map 1-to-1 to a real causal variable.
3. **MovingData narration & `+0%` natural pacing:**
   - Keep `VOICE_RATE = "+0%"` with `0.55s` inter-beat breath pauses — shorten runtime (`38–48s`) by cutting UI-explainer meta-talk and outro dead air, **never** by rushing speech.
   - Follow the 4-beat journalistic arc: **Concrete Paradox Hook → Breakout Mover → Rivalry Overtake Twist → Causal Payoff + Personal Choice CTA**.
4. **Audio mixing (48 kHz stereo `fltp` AAC) & Engineering Guardrails:**
   - Auto-duck music (`~0.30` in gaps, `~0.12` under voice), tuck stereo-panned physical SFX underneath narration, use 5x atomic `.tmp.mp3` retries for `edge-tts`, draw PIL vector polygons instead of Unicode arrows (`◀`/`▶`), and inspect 4 keyframes (`0.1s`, early, mid, finale) before Drive upload.
