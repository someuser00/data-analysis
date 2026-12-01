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
| 5 | `animo_migration_chambers.py` | **Winner:** Adds real-direction cross-tube **Migration Arcs** (Asia/Africa → Europe/Americas/Oceania, keeping origin color + white migrant halo), Europe's `LOW BIRTHS > MIGRATION` twist, synced `edge-tts` narration in MovingData editorial style, and auto-ducked 120 BPM groove + stereo-panning arc SFX | **Best overall prototype (56.3s, 1080×1920 @ 30fps, 48 kHz AAC).** Every physical interaction directly encodes a real demographic mechanism. |

---

## Creative & Technical Playbook (Lessons Learned)
1. **Interaction must *be* the data story:** Avoid decorative physics running alongside numbers. Every physical action (pouring, stacking, arcing across silos, beaming out) should map 1-to-1 to a real mechanism (births, cumulative totals, net migration, natural decrease).
2. **MovingData narration consistency:**
   - Never explain UI toys in the voiceover (e.g., avoid *"each little animo represents..."* — let the on-screen header legend show the unit).
   - Always follow the channel's journalistic arc: **Bold Hook + Source Credibility → Hard Verified Numbers → "And here's the twist" Insight → Comment CTA**.
   - Target **35–58 seconds** total runtime (`en-US-AndrewNeural`, `+6%` to `+8%`).
3. **Audio mixing (48 kHz stereo `fltp` AAC):**
   - Keep music strictly in the background with smooth auto-ducking (~0.30 in gaps, ~0.12 under voice).
   - Tuck tactile SFX (landing pops, stereo-panning arcs) gently underneath narration, with 25ms cosine fades on voice clips and `np.tanh` soft-limiting.
4. **2D Stacking Physics & Visual QA:**
   - Always mutate NumPy arrays in-place (`xs[:] = ...`) inside sub-stepped physics functions, clamp velocities in dense stacks (`>200` bodies), and calibrate background scale lines (`1B–5B`) to actual stacked pixel heights.
   - Always visually inspect start, mid-action, and finale keyframes before uploading to Drive.
