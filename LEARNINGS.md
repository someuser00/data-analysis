# MovingData — Empirical Learnings & Autonomous Pipeline Playbook

> **Single Source of Truth for Automation & AI Agents:**
> Every episode generator, renderer, QA check, and `movingdata-short` agent workflow **MUST** read and enforce the rules in this file before designing, scripting, rendering, or publishing a new Short/Reel. Whenever `check_performance.py` pulls fresh cross-platform metrics, update the benchmark table and rules below.

---

## 1. Cross-Platform Performance Benchmarks (`ep01`–`ep16`)

Measured via YouTube Data/Analytics APIs, Instagram Graph API, and Facebook Page Reels API (`check_performance.py`, latest pull `2026-12-12 15:05 UTC`, run `48989248421`):

| Episode | Visual Format | Runtime | YT Views | YT Avg View (`%`) | IG Plays (Reach) | IG Avg Watch | FB Plays / Avg | Key Takeaway |
|---|---|---:|---:|---:|---:|---:|---:|---|
| `ep01` AI Sentiment | Slide deck (`title` + `stacked_bars`) | `61s` | `11` | `31.0s` (`49.9%`) | — | — | — | Static `title` card + multi-scene chart switching failed cold feeds. |
| `ep02` PISA Scores | Slide deck (`dual_lines` + bars) | `58s` | `16` | `23.0s` (`40.3%`) | `20` (`18`) | `6.3s` | — | Abstract line charts lose muted IG scrollers in `<7s`. |
| `ep03` AI Market Share | Slide deck (`territory_map` + donut) | `56s` | `21` | `35.0s` (`62.8%`) | `12` (`8`) | `11.6s` | — | Better map metaphor, still hurt by static `title` opener. |
| `ep04` Renewables > Coal | Gamified `28×30` pixel conquest | `43s` | `24` | **`35.0s` (`81.9%`)** | `11` (`9`) | `3.4s` | — | Continuous territory takeover gave **#1 YT retention (`81.9%`)**, but 5s static `title` slide + posting `18m` after `ep03` killed IG reach. |
| **`ep05` Humanity Migration** | **5 full-screen vertical glass physics silos** | `56.3s` | **`138`** | **`34.0s` (`60.9%`)** *(40s / 70.4% init)* | **`6,394` (`4,714`)** | `26.5s` (`47.1%`) | `275` / `11.3s` | **Breakout IG reach (`57` IG likes, `9` saves, `2` shares).** Single full-screen arena + bright `0:00` pouring + `0.2s` continent rivalry + `→ 2050` race. |
| `ep06` Life Train Cabin | Dark 3D train cabin + bottom manifest | `41.0s` | `135` | `20.0s` (`49.5%`) | `136` (`112`) | `11.2s` (`27.3%`) | `143` / `3.5s` | Clean curiosity title + `6:24 PM IST` slot won initial YT seed, **but** dark low-contrast palette + split top/bottom panels + `+7%` rushed voice capped IG/FB hold (`0` likes/shares). |
| **`ep07` Grind Paradox** | **5 full-screen shafts: Press vs. 106 Gold Bars** | `39.3s` | **`377` (`#2` views)** | **`31.0s` (`78.0%`!)** | `1,568` (`1,271`) | `19.4s` (`49.4%`) | `51` / `6.4s` (`1` like) | **`#1` All-Time YT Watch Time (`97` min, `78.0%` avg view %, `5` likes)** + `6` IG likes, `2` DM shares, and first-ever FB like. |
| `ep08` Loneliness Paradox | 5-col `EXP` glass shatter + 24K Gold vault | `40.5s` | `97` | `23.0s` (`57.8%`) | `1,325` (`1,165`) | `16.5s` (`40.7%`) | `205` / `7.1s` | Solid FB launch (`205` plays, `7.1s` avg) + `6` IG likes, `1` share, `1` save; single-year snapshot trailed multi-decade time races on YT & IG watch `%`. |
| **`ep09` Health vs. Lifespan** | **Kinetic dual-nozzle waterfall + ECG + arcs** | `36.8s` | `109` | `19.0s` (`52.0%`) | **`1,893` (`1,588`)** | `18.9s` (`51.4%`) | **`331` (`#1`!) / `6.7s`** | **`#1` All-Time FB Plays (`331`, `2` FB shares!)** + `13` IG likes, `4` saves, `1` share. |
| **`ep10` Marathon Pace** | **2-Hr Marathon Pace 1-Min Runner Gauntlet** | `39.0s` | **`533` (`#1`!)** | `23.0s` (`59.2%`) | `140` (`127`) | `10.9s` (`27.9%`) | `293` / `3.7s` | **`#1` All-Time YT Views (`533`, `74` watch min, `2` likes)** — direct personal physical test crushed YT, while IG/FB need instant Frame-0 contrast. |
| **`ep11` Phone Life Hourglass** | **Living Glass Hourglass + Doomscroll Siphon** | `22.6s` | — | — | `1,227` (`1,042`) | `10.9s` (`48.3%`) | — | **`#2` IG engagement (`14` likes, `2` comments, `2` shares, `1` save)** — stranded on IG only; sub-25s runtime caps watch depth. |
| **`ep12` Tallest Building Race** | **1908–2028 Skyline + Jeddah Cold Open** | `31.4s` | `6` | *(processing)* | `1,476` (`1,054`) | `15.7s` (`50.0%`) | — | **YT 48h `0`-view stall** (`61`ch declarative title + missing `en` lang); strong `1,476` IG reach (`50.0%` watched, `11` likes). |
| `ep13` Largest Cities 1000–2050 | 3D Night Globe (`v2` chronological) | `36.4s` | — | — | `148` (`119`) | `16.7s` (`45.9%`) | — | Confirmed **Hard Ban #2**: chronological list without paradox stalled at `148` IG plays (`1` like). |
| **`ep14` Spotify Listening Age** | **Vinyl Deck + 10 Time-Rails + Back-Catalog** | `37.2s` | `23` *(30h)* | *(processing)* | **`1,299` (`1,118`)** | `17.2s` (`46.2%`) | — | **Broke the `0`-comment wall (`8` comments `#1` all-time!, `12` likes, `1` share)** via timely Wrapped hook + 1-number CTA; promoted to YT (`en` fixed) + FB. |
| `ep15` 10,000-Step Lie | 4-scene Smartwatch/Pedometer/Stairs/Flags | `36.5s` | — | — | `8` (`7`) | `5.3s` (`14.5%`) | — | **Cold-seed stall on IG (`8` plays):** cliché 1965 trivia delayed first data drop past `5.4s`, 4 disconnected scenes broke single-arena focus, opaque `-47% vs -48%` header. |
| **`ep16` Global Housing Shock** | **5-shaft Salary Stacks + Holographic `~14x?` Twist** | `37.0s` | — | — | **`1,259` (`1,095`)** | **`34.7s` (`93.9%` `#1`!)** | — | **`#1` All-Time IG Watch `%` (`93.9%`!) & `#1` IG Shares (`4` DM sends, `10` likes, `1` comment)!** Unified 5-shaft arena + unsolved `EXP ~14x?` mystery column held to final `10s`. |

---

## 2. Hard Visual & Retention Laws (Non-Negotiable)

1. **Motion Must Already Be Underway at Frame `0:00` (Zero Opening Freeze):**
   - **Never** open with a static `title` slide (`ep01`–`ep04` lost IG viewers at `3.4s–6.5s`).
   - **Never** hold the starting year (`1980`, `1950`, `Age 15`) visually frozen for `10–15s` while introducing the topic.
   - Pre-seed Frame 0 with mid-air/active particles or ingots, finish any opening slam within `<= 0.45s`, and **advance the data timeline continuously starting at `t <= 0.50s`**. Never leave 4–5 columns as blank `"?"` placeholders for the first `8s` — sweep up a translucent holographic "expected" skyline across all columns in `0.0–0.5s` so 100% of the arena is alive inside the 3-second skip window (`ep08` fix).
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
   - **Zero Bright "Inverse Filler" Wallpaper (`ep08` prototype lesson):** Never pad small bars to 100% with bright neutral/cyan windows or blocks — it makes `6%` and `36%` look identical at a glance. Let the primary metric rise cleanly against dark obsidian space so `36%` is visually `6×` taller than `6%`.
   - **Physical Expectation-Shatter Mechanic:** For paradox/myth-breaker topics, draw a **data-derived** expectation directly on the chart (`EXP 18%` / `EXP 24%` from log-GDP fit — never invent arbitrary thresholds) with a **phone-legible `>= 23px` Bold solid pill cleanly ABOVE the gate line** (never crossed by dashes), and physically shatter it into `240 Hz` shards on impact.
   - Never contradict copy with color (if a legend says `"GOLD BAR"`, render 24K gold, not green).

---

## 3. Narration, Pacing & Audio Laws

1. **Natural Human Cadence (`VOICE_RATE = "+0%"`) — Never Speed Up TTS to Shorten Runtime:**
   - Speeding up `en-US-AndrewNeural` to `+7%` or `+8%` makes dense numbers hard to digest (`ep06` lesson).
   - Lock `VOICE_RATE = "+0%"` with **`0.30s–0.55s` inter-beat breath pauses** so every number lands clearly.
   - **Tighten Artificial TTS Dead Air Without Speeding Speech (`ep08` prototype lesson):** Edge TTS often inserts `600–750ms` of digital silence after internal periods/question marks. Cap internal silent runs (`mono <= 0.006`) to **`0.25s–0.28s`** and remap `WordBoundary` timestamps with a sample-exact `np.cumsum(keep)` prefix sum to preserve exact sync at natural `+0%` speaking speed.
   - **How to hit `35–48s` runtime:** Cut UI-explainer meta-talk (*"From the ceiling crushes... from the floor stacks..."* — let visual headers show that in `0.2s`), use short spoken sentences, and trim dead outro tails (`<= 0.45s` pad).
2. **Modern Conversational Delivery + 5th-Grade Readability (`<= 12–18` Words/Sentence):**
   - Viral short-form script studies (Jenny Hoyos, 10B+ views crawl) show top-retaining Shorts read at a **5th-grade Flesch-Kincaid level or lower**.
   - **Break long clauses into short 5–12 word spoken sentences with modern connectors** (*"right?"*, *"Nope."*, *"Not really."*, contractions). Long comma-chained documentary sentences flatten neural TTS pitch and sound robotic; short contrast sentences trigger natural pitch arcs.
   - Use direct human verbs (*"Japan now works less than Americans"*, *"earns nine times more"*) instead of chart-mechanic metaphors (*"lifts higher than"*, *"eighty-three-dollar stack"*).
   - **Zero Multi-Digit Spoken Numbers Rule (`ep09` prototype lesson):** Reading out `$13,500`, `2000`, or `$8,000` burns `1.5–2.5s` of monotone syllables and makes viewers disengage. Replace multi-digit numbers in spoken narration with fast `1–2` syllable human ratios (*"way more"*, *"two decades ago"*, *"tripled"*, *"seven times less"*, *"less than half"*), while keeping exact figures (`$13.5K`, `$1.9K`, `$346`, `2000 → 2023`) crisp on visual badges.
3. **4-Beat "Curiosity + Foreshadow + But/Meanwhile" Arc + Natural DM-Send CTA:**
   - **Beat 0 (`0–8s`):** Open loop + foreshadow the twist + concrete anchor stat — while the visual race is *already moving*. Give the macro baseline (`POOR -> RICH`) real breathing room instead of skimming past it in `<4s`.
   - **Beat 1 (`8–16s`):** Primary breakout mover (`South Korea`, `Asia/Africa`, `Solar/Wind`, `Rich/Nordics`) with crisp verified numbers.
   - **Beat 2 (`16–25s`):** *"But / Meanwhile"* reversal twist across rival countries (`India` vs. `Japan` vs. `USA`, `Kuwait` vs. `India/Philippines`) to create flat retention "shelves".
   - **Beat 3–4 (`25–48s`):** Present-day payoff + causal thesis + **casual, human DM-send nudge** (*"Go on, send this to someone you haven't checked in on lately."*) paired with a matching muted-viewer banner — avoid stiff Hallmark/corporate CTA commands.
4. **74%–85% Muted-Viewing Captions Rule (`t = 0.00s` Start, Zero Empty Flashes):**
   - Over `74%–85%` of Reels/FB feed plays start on mute. Burned-in subtitle pills must display text starting on **Frame `0` (`t = 0.00s`)** (never show an empty subtitle box during `lead_in`), and bridge breath pauses smoothly so captions never blink empty.
5. **Zero Late-Video Motion Freeze (`<= 3.5s` Final Hold):**
   - Never let the data timeline reach its final year `8–10s` early and leave `20%+` of the video visually static while the narrator finishes talking — stretch timeline arrival near the start of the final beat and keep subtle highlight pulses/sparkles or two-stage column spotlights alive through the final frame.
6. **48 kHz Stereo Studio Mix (`fltp` AAC) + Anti-Pumping Ducking:**
   - Auto-duck background score smoothly using a **wide `0.75s` smoothing window** and gentle range (`~0.075–0.10` under voice, `~0.17–0.22` in gaps) so music never "pumps" up mid-sentence during brief breaths.
   - Synthesize subtle stereo-panned physical micro-SFX synced to real data events (pentatonic gold bar clinks, glass/shield shatter impacts, overtake chimes, pneumatic steam vents) tucked strictly beneath the voiceover, with `25ms` cosine voice fades and `np.tanh` soft-limiting.

---

## 4. Platform Ranking Signals, Titles & Distribution Laws (2025–2026 Industry Consensus)

1. **Optimize for `Sends per Reach` (DM Shares) + Watch Time:**
   - Instagram Head Adam Mosseri confirmed the **top 3 ranking signals** are **Average Watch Time** (incl. replays), **Sends per Reach** (DM shares ÷ reach — weighted **heaviest for non-follower/unconnected reach**, far above comments), and **Likes per Reach** (weighted higher for existing followers).
   - YouTube Shorts (Todd Sherman) expands seed audiences based on **Viewed vs. Swiped Away** (`>= 75%` target) + **Average Percentage Viewed** (`>= 70%–80%+`).
   - **Actionable design rule:** Include relatable country/peer rivalries or human truths that trigger instinctive **"I have to DM this to a friend / coworker"** sharing, plus a casual spoken + banner share cue and clean caption hook.
   - **Breakout Bottleneck Diagnosis (`ep01`–`ep09`):** Retention is now elite (`51.7%` IG watch on `ep09`, `77.9%` YT avg view on `ep07`), yet socio-economic 5-country columns plateau around `1.5K–2.2K` plays with **`0` comments on IG/FB** across 9 episodes. Breaking out of cold-account seed pools requires **comment-section debate + group-chat DM shares** alongside `>50%` watch time — test **non-country / sports & human-limit physical simulations** (where units like meters, seconds, `km/h`, and goals need zero legend explanation and trigger instant fan debate).
   - **Empirical Lessons (`ep10`–`ep16`):**
     - **Personal 1-number CTAs break the `0`-comment ceiling (`ep14` & `ep11`):** `ep14` (*Spotify Listening Age 70*) hit **`8` IG comments (`#1` all-time)** + `12` likes + `1` share by pairing a timely cultural hook with a 1-number identity question (*"What Listening Age did you get?"*), while `ep11` (*Phone Life Hourglass*) hit `2` comments + `2` shares + `14` likes (`"Drop your daily Screen Time"`).
     - **Why `ep15` stalled at `8` IG plays / `5.4s`:** Opening with well-known 1965 pedometer trivia delayed the first concrete Lancet number past `5.4s`, `4` disconnected mini-scenes broke single-arena retention, and `-47% vs -48%` read opaque on mute (`0.5s`). **Never** delay concrete data past `5s` or split one unified arena into disconnected scenes.
     - **YouTube `48h` `0`-View Stall & Packaging (`ep12`):** Declarative `61`-char title (`This Tower Froze for 7 Years. Now It's Racing to 1 KM #shorts`) + missing `en` language metadata produced `0` YT views after `50h` even as IG hit `1,474` plays. Enforce `<= 55` char question titles ending in `#shorts` and always set `defaultLanguage="en"` + `defaultAudioLanguage="en"` in `upload_to_youtube.py`.
     - **Unsolved holographic mystery column + single 5-shaft arena (`ep16`):** Holding one unsolved `EXP ~?` holographic column (`Singapore ~14x?`) from `t=0.00s` until the final `7–10s` inside a unified 5-shaft arena produced `#1` all-time **`93.9%` IG avg watch (`34.7s / 37.0s`)** and `#1` IG DM shares (**`4` shares**, `10` likes, `1` comment).
2. **Beat the 3-Second "Skip Rate" Cliff:**
   - Instagram's **Skip Rate** measures `%` swiping away in `0–3s` (`>= 60%` 3-second hold earns `5–10×` reach; Metricool's 2026 study puts average IG Reel watch time at `8.5s`, and Socialinsider puts highest reach in the **`30–60s`** window).
3. **Curiosity-First Titles + 5-Hashtag Cap + Keyword SEO:**
   - Strip parenthetical dataset ranges like `(Age 15 to 80)` or `(1980–2023)` from public titles.
   - **Instagram/Facebook Hashtag Rule:** Cap captions at **`<= 5` targeted topic hashtags** (Instagram deprecated hashtag following and caps/penalizes hashtag stuffing; avoid generic filler like `#Reels` or `#Infographics`) and put searchable **SEO keywords** naturally in the first two lines of the caption.
   - Never upload watermarked, bordered, or recycled clips (protects Meta Originality Score & YouTube Shorts originality boost).
4. **Upload Timing & Minimum Spacing:**
   - **Prime daily slot:** **`6:30 PM IST` (`13:00 UTC`)** — catches India evening scroll peak (`6:30–10:30 PM IST`), Europe afternoon, and US East Coast morning (`8:00–9:00 AM ET`) to maximize **first 30–60 minute engagement velocity**.
   - **Spacing guardrail:** Keep **`>= 18–24 hours`** between uploads (`ep04` uploaded `18 minutes` after `ep03` cannibalized initial feed distribution).
5. **Parallel R&D Tracks (`1/day` YT + `1/day` IG) + Alternating Facebook + Outlier Cross-Promotion:**
   - Run **two independent daily R&D tracks** (`1` video/day/platform at **`6:30 PM IST` / `13:00 UTC`** to preserve `>= 18–24h` feed spacing): assign `"track": "youtube"` or `"track": "instagram"` in `episodes/<slug>.json`, while keeping **all three** `youtube`, `instagram`, and `facebook` metadata blocks populated in every spec so any breakout is promotion-ready.
   - **Facebook Page Reels alternates daily** (`last_fb_source_track` toggling `youtube` ↔ `instagram` in `published_log.json`) between the YouTube-track episode and the Instagram (Meta)-track episode via `auto_publish_daily.py` (using `upload_to_facebook.py` 3-phase `rupload.facebook.com` + custom `1080×1920` cover thumbnail).
   - **Outlier Cross-Promotion:** Whenever `check_performance.py`'s **Cross-Promotion Radar** flags a single-track winner (YT: `avg_view_pct >= 75%`, `>= 1K` views, `>= 2` shares, or `>= 3` comments; IG: `Sends/Reach >= 1.5%` on `>= 200` reach, `>= 5K` plays, or `>= 3` comments), promote the clean watermark-free master `.mp4` to the remaining platform(s) via `python3 auto_publish_daily.py --promote <slug> --to <platforms> --privacy public --ignore-pause` (or declaratively via `"target_platforms"` in the episode JSON). All platform IDs (`youtube_id`, `instagram_media_id`, `facebook_video_id`, `facebook_post_id`) and `assigned_platforms` are tracked in `published_log.json`.

---

## 5. Engineering & Visual QA Guardrails

1. **`edge-tts` WordBoundary Sync & Transient WebSocket Resilience:**
   - Stream `boundary="WordBoundary"` from `edge-tts` and anchor every visual trigger, shatter impact, SFX hit, and subtitle underline directly to exact spoken word timestamps (normalizing curly apostrophes when matching contractions).
   - Microsoft Edge TTS occasionally drops WebSockets (`ConnectionClosedBeforeAudio`, code `1006`) and leaves a `0-byte` `.mp3` that crashes `PyAV`. Always synthesize to `.tmp.mp3` inside a **5-attempt exponential-backoff retry loop**, check `st_size > 500`, and atomically `.replace(out_mp3)`.
   - Note on `WordBoundary` voices: Both our baseline `en-US-AndrewNeural` (keep voice constant when testing new visual mechanics so experiments stay unconfounded!) and UK voices (`en-GB-RyanNeural`, `en-GB-ThomasNeural`, `en-GB-SoniaNeural`, `en-GB-LibbyNeural`) reliably support `WordBoundary` on `edge-tts` (whereas `en-GB-*MultilingualNeural` currently return close code `1007`).
2. **Font Glyph Safety on Linux Runners (`LiberationSans-Bold`):**
   - Never use Unicode geometric triangles (`◀`, `▶`, `▲`, `▼`), `≠`, or emojis in PIL text calls — they render as missing-glyph boxes (`□`) on Ubuntu CI/devboxes. Draw arrows, flags, and icons with crisp `ImageDraw.polygon` / vector primitives.
3. **Physics Badge Stability:**
   - Anchor floating value badges (`$83/hr`, `4.7B`, `36%`) strictly to **`landed` / settled bodies**, never to newly spawned mid-air particles, so labels rise smoothly instead of jumping `200px` mid-air.
4. **Right-Rail & Bottom UI Safe-Zone Guardrail (`ep08` fix):**
   - Never place a low-altitude hero payoff (like Vietnam's `6%`) in the rightmost column (`x > 920, y = 1020..1720`), where Reels/Shorts/TikTok Like/Comment/Share buttons cover it. Place hero payoffs in **center columns (`cx ≈ 340–740`)** and keep `VAULT_B <= 1710` / footers `< 1750`.
5. **Mandatory 4-Keyframe Visual QA:**
   - Before uploading to Google Drive or publishing, render and visually inspect keyframes at **`t ≈ 0.1s` (Frame-0 motion + full skyline check)**, **`t ≈ 2–5s` (early progression)**, **mid-video overtake/shatter**, and **payoff/final hold** to verify zero text collisions, `>= 22px` gate legibility, fact-checked numbers against raw CSVs, and safe-zone compliance.

