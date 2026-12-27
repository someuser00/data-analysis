# MovingData — Empirical Learnings & Autonomous Pipeline Playbook

> **Single Source of Truth for Automation & AI Agents:**
> Every episode generator, renderer, QA check, and `movingdata-short` agent workflow **MUST** read and enforce the rules in this file before designing, scripting, rendering, or publishing a new Short/Reel. Whenever `check_performance.py` pulls fresh cross-platform metrics, update the benchmark table and rules below.

---

## 1. Cross-Platform Performance Benchmarks (`ep01`–`ep18`)

Measured via YouTube Data/Analytics APIs, Instagram Graph API, and Facebook Page Reels API (`check_performance.py`, latest pull `2026-12-14 09:38 UTC`, run `49256317867`). IG Avg Watch `%` = avg watch ÷ runtime (`> 100%` means replays). See **§6** for the distribution model and strategy built on these numbers.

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
| **`ep09` Health vs. Lifespan** | **Kinetic dual-nozzle waterfall + ECG + arcs** | `36.8s` | `109` | `19.0s` (`52.0%`) | **`1,901` (`1,595`)** | `18.9s` (`51.4%`) | **`332` (`#1`!) / `6.7s`** | **`#1` All-Time FB Plays (`332`, `2` FB shares!)** + `13` IG likes, `4` saves, `1` share. |
| **`ep10` Marathon Pace** | **2-Hr Marathon Pace 1-Min Runner Gauntlet** | `39.0s` | **`535`** | `23.0s` (`59.9%`) | `140` (`127`) | `10.9s` (`27.9%`) | `294` / `3.7s` | **`#2` All-Time YT Views (`535`, `76` watch min, `2` likes)**. A personal physical test wins on YT but **fails IG Gate 1** (see §6.2). |
| **`ep11` Phone Life Hourglass** | **Living Glass Hourglass + Doomscroll Siphon** | `22.6s` | — | — | `1,227` (`1,042`) | `10.9s` (`48.3%`) | — | **`#2` IG engagement (`14` likes, `2` comments, `2` shares, `1` save)**. Stranded on IG only; the sub-25s runtime caps watch depth. |
| **`ep12` Tallest Building Race** | **1908–2028 Skyline + Jeddah Cold Open** | `31.4s` | `6` | `0.0s` (`0.0%`) | `1,478` (`1,056`) | `15.7s` (`50.0%`) | — | **YT 48h `0`-view stall** (`61`ch declarative title + missing `en` lang); strong `1,478` IG reach (`50.0%` watched, `11` likes). |
| `ep13` Largest Cities 1000–2050 | 3D Night Globe (`v2` chronological) | `36.4s` | — | — | `148` (`120`) | `16.7s` (`45.9%`) | — | Confirmed **Hard Ban #2**: a chronological list without a paradox stalled at `148` IG plays (`1` like). |
| **`ep14` Spotify Listening Age** | **Vinyl Deck + 10 Time-Rails + Back-Catalog** | `37.2s` | `26` | `10.0s` (`28.9%`) | **`1,300` (`1,119`)** | `17.2s` (`46.2%`) | — | **Broke the `0`-comment wall on IG (`8` comments, `#1` all-time)**. The YT promo 2 days later flopped (`26` views, `28.9%`): **timely music-identity hooks don't transfer to YT and lose value fast.** |
| `ep15` 10,000-Step Lie | 4-scene Smartwatch/Pedometer/Stairs/Flags | `36.5s` | — | — | `8` (`7`) | `5.3s` (`14.5%`) | — | **Cold-seed stall on IG (`8` plays):** cliché 1965 trivia delayed the first data drop past `5.4s`, 4 disconnected scenes broke single-arena focus, and the `-47% vs -48%` header read as opaque. |
| **`ep16` Global Housing Shock** | **5-shaft Salary Stacks + Holographic `~14x?` Twist** | `37.0s` | — | — | **`1,261` (`1,095`)** | **`39.5s` (`106.8%`, `#1`!)** | — | **`#1` All-Time IG watch (`>100%` = loop replays) & `#1` Sends/Reach (`0.37%`: `4` DM sends, `10` likes, `2` comments).** Unified 5-shaft arena + unsolved `EXP ~14x?` mystery column held to the final `10s`. **Unpromoted: should go to YT.** |
| **`ep17` Push-Up Heart Test** | Push-up tier shafts + JAMA event counter | `36.8s` | **`569` (`#1`!, `<20h`)** | *(processing)* | `120` (`106`) | `9.5s` (`25.8%`) | `167` / `4.0s` | **`#1` All-Time YT Views in `<20h` (`4` likes, `2` comments).** On IG (posted only `3.9h` after `ep18`) it **failed Gate 1**: `0` likes. This is the 2nd physical self-test that is a YT hit and an IG miss. |
| `ep18` Compounding Trap | $300/mo age-start investing stacks | `39.1s` | — | — | `188` (`156`) | `12.1s` (`30.9%`) | — | **Failed IG Gate 1** (`0` engagement). It was a **made-up "what if" calculation**: no real measured people, no countries, and a "personal finance lecture" feel. New soft ban (§6.4). |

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
   - **2026-12-14 override:** Route each episode to the platform where its **engine** wins (§6.3 Law 1) instead of cross-posting everything on day 1. Lower the IG radar thresholds to match our account's scale (§6.3 Law 7: `ep16` at `0.37%` Sends/Reach + `107%` watch was a clear winner but never got flagged). Promotions must still respect `>= 18h` per-platform spacing even with `--ignore-pause` (§6.3 Law 3).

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

---

## 6. Growth Strategy v2: Breaking the 1K Plateau & the Follower Wall (2026-12-14)

> Built from the `2026-12-14 09:38 UTC` pull (`ep01`–`ep18`). Every rule below is tagged **[PROVEN]** (backed by several episodes), **[STRONG]** (clear pattern, small sample) or **[HYPOTHESIS]** (to be tested in §6.8). `ep17`/`ep18` were only `15–20h` old at pull time, so re-check them at `72h` before treating their numbers as final.

### 6.1 Distribution is gated, not gradual (the 3-tier model) [PROVEN]
Reach does **not** spread smoothly across episodes. It clusters into distinct tiers with nothing in between, which means each platform runs pass/fail tests:

| Tier | IG reach | IG episodes | YT views | YT episodes |
|---|---:|---|---:|---|
| **0: Seed fail** | `7–156` | `ep02 ep03 ep04 ep06 ep10 ep13 ep15 ep17 ep18` (**9/17**) | `6–26` | `ep01–ep04`, `ep12`, `ep14` promo |
| **1: Test pool** | `1,042–1,595` | `ep07 ep08 ep09 ep11 ep12 ep14 ep16` (7/17) | `98–138` | `ep05 ep06 ep08 ep09` |
| **2: Expansion** | `4,724` | `ep05` only | `377–569` | `ep07 ep10 ep17` |

**Implication:** We do not have a "small growth" problem. We have **two gates**. Improving a Tier-1 video by 10% does nothing; the only goals are (a) never fail Gate 1 and (b) find what pushes a video through Gate 2.

### 6.2 What decides each gate
**IG Gate 1 (seed ~100 → ~1K) = average watch %.** [STRONG]
- Every Gate-1 **pass** had IG avg watch **`>= 40.7%`** of runtime (`ep08` 40.7% → `ep16` 106.8%).
- Every Gate-1 **fail** was **`<= 30.9%`** (`ep17` 25.8%, `ep10` 27.9%, `ep06` 27.3%, `ep18` 30.9%, `ep15` 14.5%), with one exception: `ep13` (45.9%), a Hard-Ban-#2 chronological list posted `4.7h` before `ep14`.
- **QA target:** design every IG-track video to reach **`>= 45%`** IG avg watch. If an internal test viewer would swipe before `0:15`, it fails.

**Which content fails Gate 1 on IG:** physical self-tests (`ep10`, `ep17`), made-up projections (`ep18`), dark/split layouts (`ep06`), static title openers (`ep02–04`), trivia/myth openers (`ep15`), chronological lists (`ep13`). The physical tests matter most: **they are our two biggest YT hits and two IG failures.** *Why [HYPOTHESIS]:* on YT the viewer sees a "Could YOU…?" title and opts into the challenge. On IG a muted non-follower sees an abstract fitness chart with no person in it, in a feed where fitness content means real bodies on camera. The challenge isn't readable at frame 0, so they swipe.

**IG Gate 2 (~1K → 5K+) = saves (+ universal "find yourself" scope).** [HYPOTHESIS, n=1 breakout]
- `ep05` (the only Tier-2 video) had by far the most **saves (`9`, 0.19%/reach)** and **likes (`57`)**, and the widest "find yourself" scope: every viewer on Earth finds their continent.
- Within Tier 1, saves line up with reach: `ep09` (`4` saves) reached the most (`1,595`), while 0-save videos sat at `1,056–1,271`.
- `ep16` had **`107%` watch and the best Sends/Reach (`0.37%`) but `0` saves, and stayed in Tier 1.** Watch time and DM sends alone did **not** unlock Gate 2.
- *Design rule:* give every IG video **reference value**, something worth saving to come back to: a complete ranking ladder (all ages / income bands / countries) parked in the final 2–3s, plus a spoken + on-screen **"Save this to check yours later"** next to the 1-number comment CTA.

**YT tiers = title + personal physical stake.** [STRONG]
- Tier-2 YT titles: `"Could You Survive 2-Hour Marathon Pace for 1 Minute?"` (535), `"Can 40 Push-Ups Predict Your Heart Risk?"` (569), `"Does Working Longer Hours Make Countries Richer?"` (377).
- Tier-1 YT titles: `"Does Money Cure Loneliness?"` (98), `"Does Spending More on Healthcare Buy Longer Life?"` (109). These are abstract third-person questions with no number and no "you".
- **YT title formula:** `<= 55` chars = **second person ("Could/Can You…", "Your…") + one concrete number or physical unit** + `#shorts`.

### 6.3 New laws (added to the core rules)
1. **Platform routing by engine (replaces day-1 cross-post parity).** [STRONG]
   | Engine | Examples | Launch on | Then |
   |---|---|---|---|
   | **Body test: "Could YOU…?"** | `ep10`, `ep17` | **YT** (+ FB alternation) | IG **only** after re-cutting frame 0 around a visible human silhouette + "CAN YOU DO 40?" (§6.5) |
   | **You vs the world: money/country ranking** | `ep05`, `ep09`, `ep16`, `ep12` | **IG** | YT with a "Your/You" + number title (`ep16` is overdue) |
   | **Money + countries with a personal stake** | `ep07` | **Both** | — |
   | **Timely identity hook** | `ep14` | **All platforms within 24h of the event** | Never promote it late (Law 4) |
2. **Soft Ban #4: made-up projections & myth trivia.** [STRONG] No "if you invested $X…" compounding models (`ep18`) or "the 10,000-step myth came from 1965" openers (`ep15`). Every topic must show **real measured people, outcomes or countries**.
3. **Same-day IG double posts are banned, including promotions.** [STRONG] On Dec 13, `ep17` (promo) went out `3.9h` after `ep18` on IG and both failed Gate 1. On Dec 9, `ep13` was followed `4.7h` later by `ep14`, and `ep13` failed. On Dec 1, `ep03`/`ep04` (18 min apart) both failed. `--promote … --ignore-pause` must still enforce `>= 18h` per platform.
4. **Timely hooks lose value within about 48h.** [STRONG] `ep14` = 1,300 IG plays on Wrapped week, then `26` YT views when promoted 2 days later. Timely concepts publish on all target platforms on day 0–1, or not at all.
5. **YT title formula** (§6.2): second person + concrete number/unit, `<= 55` chars.
6. **Follower conversion is the #1 bottleneck.** [PROVEN] `17,265` IG plays → **`2` followers (0.012%)**. `1,975` YT views → **`0` subscribers**. Every video is a dead-end one-off: no series, no recurring visual identity, no reason to see the next one. Fix with the series system (§6.4).
7. **Lower the cross-promotion radar thresholds to fit our account.** [STRONG] IG `Sends/Reach >= 1.5%` and YT `>= 1K views` have never triggered. New suggested IG triggers: `Sends/Reach >= 0.3%` **or** avg watch `>= 90%` **or** `>= 3` comments on `>= 500` reach. New YT triggers: `>= 300` views in 48h **or** `>= 2` comments. Under these, `ep16` would have been flagged for YT on Dec 12.
8. **Deprioritize Facebook.** [PROVEN] `0` followers and `3.5–7.1s` avg watch across 8 reels. Keep the free alternating auto-post; spend zero extra design effort on it.

### 6.4 The series system: give viewers a reason to follow [HYPOTHESIS → top-priority test]
People follow **series and promises**, not one-off videos. Rebrand output into 2 numbered franchises plus specials:
- **`THE BODY TEST #N`** (YT-first): *"Can you pass the test doctors use to predict your lifespan?"* Real cohort outcome studies only (push-ups, balance, grip, sit-rise, VO2max, resting heart rate).
- **`YOU vs 8 BILLION #N`** (IG-first): global rankings where the viewer locates themselves (income percentile, height, work-hours per iPhone, housing years, screen time).
- **Specials** (both, day 0–1 only): Wrapped / New Year / Quitter's Day / tax season.
- **Branding:** same top-left series badge (`"BODY TEST #4"`, `>= 40px` bold, inside the safe zone) on frame 0 and on the cover. The cover template carries the series name and number so the profile grid reads as a collection.
- **Profile:** pin the top 3 IG Reels (`ep05`, `ep16`, `ep14`). Bio promise: *"Find yourself in the world's data. New test every day."* Add a YT playlist per series.
- **Follow trigger in the CTA:** *"Body Test #5 drops tomorrow: follow so you don't miss your score."* This replaces the generic "Follow @movingdata_k6q".
- **Sequels of winners:** `ep16` → *"Housing Shock #2: how many years for YOUR city?"*; `ep17` → *"Push-ups you need for your age"*.

### 6.5 The unifying format: the "YOU" marker [HYPOTHESIS → top-priority test]
Every comment-producing episode let viewers place themselves in the data (`ep14` Listening Age, `ep11` Screen Time, `ep16` salary-years, `ep17` push-up count, `ep05` YT "What about Oceania?"). Make this a **signature visual component** across both series:
- A glowing **Electric Cyan "YOU?" marker** (a ruler, cursor or person silhouette with a pulsing ring). It moves through the arena on spoken `"if you…"` WordBoundary cues (*"If you earn $40K… if you're 35… if you can do 20…"*), snapping to the matching shaft or tier with a chime.
- **Frame 0:** the marker is already sliding and the challenge is readable on mute (*"WHERE ARE YOU?"* / *"CAN YOU DO 40?"*). For body tests on IG, the marker is a **human silhouette doing the movement** (push-up reps, one-leg balance wobble), which fixes the IG Gate-1 failure in §6.2.
- **Final 2–3s:** the marker parks beside a complete **"find yourself" ladder** (ages / income bands / countries, `<= 10` labels) → drives loops, screenshots and saves (Gate 2).
- Guardrails still apply: one arena, `<= 10` live numbers, center safe zone (`cx 340–740`), never in the right rail.

### 6.6 Format innovations backlog (test one variable at a time)
| Priority | Innovation | Mechanism | Metric to watch |
|---|---|---|---|
| ★★★ | Engine-based routing (Law 1) | Stops wasting a daily slot on a failing platform | Gate-1 pass rate |
| ★★★ | Series badge + numbered covers (§6.4) | A reason to follow | Followers per 1K reach |
| ★★★ | "YOU" marker (§6.5) | One format that works for both engines | IG watch % + comments |
| ★★ | **"Guess first" A/B/C open**: 3 answer chips at t=0, reveal at ~0:30, *"Comment A, B or C"* | Easiest possible comment + held curiosity | Comments/reach, `0:30` retention |
| ★★ | **"Find yourself" final ladder + "Save this"** | Reference value → saves | Saves/reach `>= 0.2%` |
| ★★ | **Reply-to-comment videos** (YT "Reply with a Short", IG reply-with-Reel): the viewer's comment as an on-screen sticker | Shows commenting gets an answer → more comments | Comments on the follow-up |
| ★★ | **People-shaped units** (silhouettes instead of orbs/bars) | Instantly relatable on mute | IG 0–3s hold / watch % |
| ★ | **IG Trial Reels** (shown to non-followers only) to A/B two hooks/covers of one master | Cheap single-variable tests | Reach & watch % per variant |
| ★ | **Voice A/B** (`experiments/takeshi_gemini_audio.py` expressive voice vs `en-US-AndrewNeural`, identical visuals) | Possible TTS fatigue | YT APV, IG watch % |
| 🧪 | **Data-driven marble / country-ball race** (each ball's speed = a real stat) | Taps a huge Shorts genre; risk of looking gimmicky | Single IG test only |

### 6.7 Topic backlog with sources (checked 2026-12-14; re-check against the primary paper/CSV before scripting)
| Series / Track | Concept | Hook data (verified unless flagged) | Caveat to show on screen |
|---|---|---|---|
| BODY TEST · YT | **"Can You Stand on One Leg for 10 Seconds?"** | Araújo et al., *BJSM* 2022;56(17):975–980. `n = 1,702`, ages `51–75`, median `7-yr` follow-up. Deaths **`17.5%` (failed) vs `4.6%` (passed)**, adjusted HR **`1.84`** (95% CI `1.23–2.78`) | Association, not cause; ages 51–75; Brazilian clinic cohort, 68% men |
| BODY TEST · YT | **"Can You Stand Up From the Floor Without Your Hands?"** (sit-rise score 0–10) | Eur J Prev Cardiol 2025 (PMID `40569873`): `4,282` adults `46–75`, ~`12.3 yr` follow-up. Score `0–4` → **`42.1%` died vs `3.7%`** at score 10 *(⚠ figures from a secondary summary; confirm in the paper)*. Original: Brito et al. 2012, `n ≈ 2,002` | Association; ages 46–75 |
| BODY TEST · YT | **"Is Your Grip Weaker Than Your Dad's Was?"** (1985 ghost needle vs today) | Fain & Weatherford, *J Hand Ther* 2016;29(4):483–488 (`n = 237`, ages `20–34`): **all male grip scores significantly below 1985 norms** *(⚠ "~20 lb weaker for men 20–24" is second-hand; take the exact value from the paper's tables)*. Leong et al., *Lancet* 2015 (PURE, ~140K people, 17 countries): **each −5 kg grip → +16% all-cause mortality** | Small single-city sample for the 1985 comparison |
| YOU vs 8B · IG | **"How Many Men Are Taller Than You?"** (silhouette lineup + YOU ruler) | NCD-RisC 2019, age-19 means (men): **Netherlands `183.8 cm`**, UK `178.2`, US `176.9`, Japan `170.8`, **India `166.5`** → `17.3 cm` NL–India gap | Age-19 cohort estimates; pull the raw CSV from ncdrisc.org |
| YOU vs 8B · IG | **"Are You Richer Than You Think?"** (an `ep05`-style pour of 8.2B people + YOU marker climbing by salary) | WaPo/Brookings PPP calculator (2018): a US income of `~$59K` ≈ **91st global percentile** but **~40th within the US** *(⚠ refresh with World Bank PIP / WID 2024 PPP data)* | Per-person income, PPP-adjusted |
| YOU vs 8B · IG | **"How Many Hours of Work Buy an iPhone?"** (gold-bar work-hour stacks, `ep07` engine) | *(⚠ needs the 2026 Picodi iPhone Index pull)* | Based on median/average net salaries |
| SPECIAL · both | **"Your 2026 Wrapped: Where Did 8,760 Hours Go?"** (8,760-cell year grid filling live) | BLS ATUS 2025: **TV `2.6 h/day`**, leisure `5.2 h/day` *(⚠ pull sleep/work/socializing from ATUS Table 1)* + DataReportal phone screen time | US averages; publish Dec 27–31 only |
| SPECIAL · YT | **"Which Day Will You Quit Your Resolution?"** (January runner dropout race) | Strava 2018 analysis of `31.5M` January activities → second Friday = **Quitter's Day (Jan 8, 2027)** *(⚠ the effect size is thin, ~17% below baseline per secondary sources; use as a hook, not the payoff)* | Publish Jan 1–6 only |

### 6.8 Two-week experiment plan & decision rules
| Date | Track | Episode | Single variable under test |
|---|---|---|---|
| Dec 15 | YT | Body Test: One-Leg Balance | Series badge + `"Can You…"` title |
| Dec 16 | IG | YOU vs 8B: Richer Than You Think | "YOU" marker |
| Dec 17 | IG→YT | Promote `ep16` to YT (`"Could You Buy a Home With 3 Years' Pay?"`) | Routing law (IG winner → YT) |
| Dec 18 | YT | Body Test: Grip vs Dad | Guess-first A/B/C open |
| Dec 19 | IG | YOU vs 8B: Taller Than You | Silhouette units + final ladder + "Save this" |
| Dec 21 | IG | YOU vs 8B: iPhone Work-Hours | Reply-to-comment sticker open |
| Dec 27–30 | Both | 2026 Wrapped: 8,760 Hours | Timely day-0 multi-platform launch |
| Jan 2–6 | YT | Quitter's Day Race | Timely, YT-only |

**Success targets (read at 48h via `check_performance.py`):**
- IG Gate-1 pass rate (reach `>= 1K`) **`>= 70%`** of IG-track posts (currently 7/17 overall)
- At least **1 IG Gate-2 breakout** (reach `>= 3K`) in 2 weeks
- IG saves/reach **`>= 0.2%`**, Sends/Reach **`>= 0.3%`**, comments `>= 3` per post
- YT body tests **`>= 400` views at 48h**, APV `>= 65%`
- **Followers: IG `+25`, YT `+10` over 2 weeks. This is the main success measure.**

**Decision rules:** if a variable lifts its metric on 2 consecutive tests, promote it into §2–§4 as a hard law. If it fails twice, drop it. If series branding doesn't move followers by Jan 1, test a recurring on-screen host or voice persona next.

### 6.9 Instrumentation gaps to close
- `check_performance.py` has no per-reel **follows** or **profile visits**. Add them where the Graph API exposes them; otherwise log a **daily follower-count snapshot** so follower changes can be matched to each post.
- Add **IG avg watch % (avg watch ÷ runtime)** and **saves/reach, sends/reach** columns directly to the report. These are now our gate metrics (§6.2).
- Store each episode's **runtime** in `episodes/<slug>.json` (it's only printed in CI logs today, e.g. `[exp22] Total duration: 36.79s`).
- One IG media returns `instagram_manage_insights` error `2108006` (`ep01`, posted before the business conversion). Ignore it, but make sure no new media hits it.

### 6.10 v2 Autonomous Pipeline Architecture (Dec 14, 2026)
- **Reusable Glass-Arena Renderer ([`render_arena_short.py`](render_arena_short.py)):** Data-driven `"renderer": "arena_v2"` supporting both `mode="shafts"` (5-column physics arena with mystery shatter & laser thresholds) and `mode="rings"` (concentric 3D arena funnel), `en-US-AndrewNeural` at `+0%`, silence tightening (`<=0.26s`), Frame-0 captions, strict safe zones (`x <= 906`, `y <= 1620`), and seamless looping.
- **Topic Bank & Auto-Fallback ([`topic_bank.json`](topic_bank.json), [`generate_episode.py`](generate_episode.py)):** 30 primary-source-verified specs (15 YouTube `BODY TEST` + 15 Instagram `YOU vs 8 BILLION`) tracked via `published_log.json["used_topic_ids"]`, followed automatically by OWID Atom RSS + `gemini-2.5-flash` grounded synthesis. Every generated spec is validated for 5–8 beats (65–135 words), `<=55`-char second-person YT title ending in `#shorts`, and `<=5` IG hashtags.
- **Publisher Guardrails ([`auto_publish_daily.py`](auto_publish_daily.py)):** Daily `13:00 UTC` (6:30 PM IST) `public` cron with `>=18h` per-platform cooldown (`MIN_PLATFORM_SPACING_HOURS = 18.0`), `promotion_queue` consumption ahead of `episodes/`, `av.open()` MP4 `runtime_s` logging, and per-platform error isolation. `--dry-run` is side-effect-free (`output/dry_run_specs/`).
- **Weekly Sunday Loop ([`check_performance.py`](check_performance.py), [`check_performance.yml`](.github/workflows/check_performance.yml)):** Runs Sunday `10:23 UTC` (3:53 PM IST), suppresses legacy `2108006` noise, tracks IG Watch % + Sends/Reach + Saves/Reach, appends WoW snapshots to `metrics_history.json`, auto-queues Law-1-compliant breakouts into `promotion_queue`, monitors token health, and opens a GitHub Issue containing the weekly scoreboard and a ready-to-make 8–12 min Long-Form YouTube video brief.

### 6.11 Growth Strategy v3 — Dec 22, 2026 Audit (`ep19`–`ep30`)
Pulled via `Check Upload Performance` (Run `#50970347399`, `2026-12-22 04:15 UTC`): YT `0` subs / `2,927` total views (`19` vids); IG `3` followers (`+1`) / `24,206` recent views; FB `1` follower (`+1`).

| Episode | Series / Renderer | Published (UTC) | YT Views (AVP) | IG Views / Reach | IG Avg Watch | IG L/C/Sh/Sv | Key Takeaway |
|---|---|---|---:|---:|---:|---:|---|
| `ep16` Housing *(YT promo)* | Custom | YT Dec 15 `15:01` | `85` (`55.9%`) | `1,261` / `1,095` | `39.5s` (`106.8%`) | `10/2/4/0` | IG `#1` watch % stalled at `85` YT views — IG winners do **not** auto-win YT. |
| `ep17` Push-Up Test *(72h+)* | Custom | Dec 13 `14:03` | **`679`** (`63.6%`) | `122` / `107` | `9.3s` | `0/0/0/0` | **`#1` all-time YT (`4L / 2C / 5Sh`)** — `3x–10x` above `arena_v2` Body Tests. |
| `ep19` Income vs 8B | `YOU vs 8B #1` · Custom | Dec 14 `14:32` | — | `152` / `126` | `14.5s` | `3/0/1/0` | IG Gate-1 fail (personal finance #2). |
| `ep20` Height vs 8B | `YOU vs 8B #2` · `v2:shafts` | Dec 15 `15:03` | — | `1,339` / `1,159` | **`18.6s` (`48.2%`)** | `8/0/1/1` | Clean `arena_v2` IG Gate-1 pass. |
| `ep21` One-Leg Balance | `BODY TEST #1` · `v2:shafts` | Dec 16 `21:46` | `233` (`58.0%`) | — | — | — | Best `arena_v2` YT (`2L`), hurt by mixed Y-axis units & `3:16 AM IST` cron lag. |
| `ep22` Net Worth vs 8B | `YOU vs 8B #3` · `v2:rings` | Dec 16 `21:47` | — | `129` / `111` | `7.0s` (`20.0%`) | `0/0/0/0` | IG Gate-1 fail (personal finance #3 + `3:17 AM IST` cron lag). |
| `ep23` Sit-Rise Floor | `BODY TEST #2` · `v2:shafts` | Dec 17 `18:30` | `63` (`44.4%`) | — | — | — | `17`-word opener + `121` words killed early YT hold. |
| **`ep24` Median Age (31)** | `YOU vs 8B #4` · `v2:shafts` | Dec 17 `18:32` | — | `1,186` / `1,023` | `13.8s` (`39.4%`) | `4/0/`**`4`**`/0` | **`#1` Tier-1 Sends/Reach (`0.39%`)**, `0` saves, `39.4%` watch. |
| `ep25` Grip Strength | `BODY TEST #3` · `v2:shafts` | Dec 18 `18:10` | `158` (`42.6%`) | — | — | — | `2L`, low AVP (`42.6%`). |
| **`ep26` Ever Flown** | `YOU vs 8B #5` · `v2:rings` | Dec 18 `18:11` | — | **`1,514` / `1,299`** | `14.2s` (`43.6%`) | **`15/2`**`/1/1` | **`#1` v2 IG views** (`1.15%` like/reach + `2` comments + `225` FB / `1L`). |
| `ep27` Resting HR | `BODY TEST #4` · `v2:shafts` | Dec 19 `17:39` | `88` (`63.0%`) | — | — | — | Good YT AVP (`63.0%`), `0` eng. |
| **`ep28` College Degree** | `YOU vs 8B #6` · `v2:shafts` | Dec 19 `17:41` | — | `1,255` / `1,115` | `14.7s` (`38.4%`) | `7/0/0/`**`3`** | **`#1` all-time Saves/Reach (`0.27%`)**. |
| `ep29` AI Math Millennium | `MATH SHOCK #1` · Custom | Dec 20 `15:19` | `119` *(37h)* | — | — | — | Tier-1 YT start (`0L/0C`). |
| **`ep30` Dunesday Box Office** | `BOX OFFICE #1` · Custom | Dec 20 `15:21` | — | `1,256` / `1,058` | `15.9s` (`39.5%`) | **`17`**`/0/1/0` | **`#1` all-time IG like rate (`1.61%` likes/reach!)** in 37h; `0` saves/comments. |

**New v3 Laws (enforced Dec 22, 2026):**
1. **Soft Ban #5 — No personal-finance / income / net-worth reels on IG [PROVEN, `0/3`]:** `ep18` Compounding (`262`), `ep19` Income (`152`), and `ep22` Net Worth (`129`) failed IG Gate 1 `3/3` times, while tangible everyday status/cost/world-perspective reels (`ep16`, `ep20`, `ep24`, `ep26`, `ep28`) passed `5/5` (`100%`).
2. **Mandatory Series Follow Trigger in VO + Caption [PROVEN GAP]:** `0/9` `arena_v2` episodes included a spoken follow CTA and `8/9` omitted `@movingdata_k6q` + next-episode teaser from IG captions, explaining `+1 IG / +0 YT` followers. Enforced programmatically in [`generate_episode.py`](generate_episode.py).
3. **Strict `<= 9`-word Beat 0 Hook + Single-Unit Shafts:** Bloated `12–18`-word openers pulled IG watch `%` from `47–107%` down to `38–44%`, and mixed Y-axis units hurt `arena_v2` YT retention. Retire `bt_10_daily_steps_curve` (Soft Ban #4 repeat of `ep15`).
4. **GitHub Actions Cron Drift Compensation:** Free-tier `13:17 UTC` crons lagged `4.4–8.5h` (`17:39–21:46 UTC` = `11 PM–3:17 AM IST`). Schedule [`daily_publish.yml`](.github/workflows/daily_publish.yml) at `17 9 * * *` (primary) and `47 11 * * *` (backup) so real publish times land in `12:00–14:30 UTC` (`5:30–8:00 PM IST`).
5. **Tightened IG→YT Auto-Queue + Day-0 `sync_launch`:** Only auto-queue IG→YT if `views >= 3,000` or (`avg_watch_pct >= 60%` + strong sends/comments). Use `"sync_launch": true` + `"publish_not_before_utc"` in [`auto_publish_daily.py`](auto_publish_daily.py) for Day-0 multi-platform timely specials (`2026 Wrapped` on Dec 27).

---

### 6.12 Dec 27, 2026 Audit (`ep31`–`ep40`) — `cinema_3d` Retired & Daily Template Pause
Pulled via `Check Upload Performance` (Run `#52120813089`, `2026-12-27 14:12 UTC`): YT **`0` subs** / `3,359` total views (`24` vids); IG **`3` followers** (`+1` in 2 wks) / `25,092` recent views (`30` reels); FB **`2` followers** / `2,724` recent views (`17` reels).

#### Era-by-Era Benchmark Comparison (`ep05`–`ep40`, excluding `ep01`–`ep04` legacy slides)
| Format Era | Platform | Count | Views (Med / Avg / Max) | Med Watch | IG Gate-1 (`>=1K` reach) | Total L / C / Sh / Sv |
|---|---|---:|---:|---:|---:|---:|
| **Custom 2D Physics** *(IG-fit: `ep05, 07–09, 11–12, 14, 16, 30`)* | IG | 9 | **`1,326` / `1,976` / `6,460`** | **`17.2s`** | **`9/9` (`100%`)** | **`145 / 12 / 14 / 15`** |
| **`arena_v2` 2D Glass** *(`ep20, 22, 24, 26, 28, 32`)* | IG | 6 | `1,221` / `938` / `1,514` | `14.0s` (`38.9%`) | `4/6` (`67%`; `4/5` non-fin) | `34 / 2 / 6 / 6` |
| **`cinema_3d` v4 / v4.2** *(`ep34, 36, 38, 40`)* | IG | 4 | **`152` / `167` / `243`** | **`8.4s` (`23.6%`)** | **`0/4` (`0%`)** | **`2 / 1 / 0 / 0`** |
| **Custom 2D Physics** *(`ep05–17, 29`)* | YT | 11 | **`122` / `210` / `679`** | **`55.9%`** | — | **`16 / 5 / 5 / 0`** |
| **`arena_v2` 2D Glass** *(`ep21, 23, 25, 27, 31`)* | YT | 5 | `95` / `121` / `233` | `44.4%` | — | `4 / 0 / 0 / 0` |
| **`cinema_3d` v4 / v4.2** *(`ep33, 35, 37, 39`)* | YT | 4 | **`107` / `97` / `156`** | **`37.2%`** *(n=2)* | — | **`2 / 0 / 0 / 0`** |

#### `ep31`–`ep40` Episode Log
| Episode | Renderer | Published (UTC) | YT Views (AVP) | IG Views / Reach | IG Avg Watch | L/C/Sh/Sv | Takeaway |
|---|---|---|---:|---:|---:|---:|---|
| `ep31` VO2max vs Smoking | `arena_v2` | Dec 22 `04:47` | `57` (`39.8%`) | — | — | `0/0/0/0` | Off-peak `10:17 AM IST` upload + template fatigue. |
| `ep32` Paid Vacation | `arena_v2` | Dec 22 `04:49` | — | `205` / `187` | `11.0s` (`28.4%`) | `0/0/0/1` | Off-peak `10:19 AM IST` upload failed IG Gate 1. |
| `ep33` Stair Climb 60s | `cinema_3d` v4 | Dec 23 `15:15` | `19` (`33.2%`) | — | — | `0/0/0/0` | Worst Body Test YT result (`216` FB / `3.4s`). |
| `ep34` Big Mac Minutes | `cinema_3d` v4 | Dec 23 `15:22` | — | `122` / `115` | `7.9s` (`22.2%`) | `0/0/0/0` | Hard IG Gate-1 fail. |
| `ep35` Sleep Duration | `cinema_3d` v4.2 | Dec 24 `15:47` | `143` (`41.1%`) | — | — | `2/0/0/0` | Cold-open fix lifted v4 slightly, still far below 2D peaks. |
| `ep36` Commute Tax | `cinema_3d` v4.2 | Dec 24 `15:55` | — | `173` / `168` | `8.8s` (`25.0%`) | `0/0/0/0` | Cold-open still failed IG Gate 1 (`18` FB). |
| `ep37` Sitting vs Exercise | `cinema_3d` v4 | Dec 25 `16:41` | `71` *(proc.)* | — | — | `0/0/0/0` | Stalled in Tier 0/1 (`25` FB / `2.9s`). |
| `ep38` Basic Utilities | `cinema_3d` v4 | Dec 25 `16:47` | — | `130` / `118` | `8.1s` (`21.1%`) | `0/0/0/0` | Hard IG Gate-1 fail. |
| `ep39` Waist-to-Height | `cinema_3d` v4 | Dec 26 `15:53` | `156` *(22h)* | — | — | `0/0/0/0` | Zero engagement at 22h. |
| `ep40` Top Languages | `cinema_3d` v4 | Dec 26 `16:04` | — | `243` / `213` | `11.2s` (`29.3%`) | `2/1/0/0` | Best 3D IG reel, still failed Gate 1 (`205` FB / `3L`). |

**Dec 27 Hard Decisions (Enforced in Code):**
1. **Hard Ban #6 — Retire `cinema_3d` permanently [PROVEN, `0/4` IG Gate 1, `23.6%` med IG watch, `37.2%` YT AVP]:** 3D character scenes hurt instant visual scannability on mute and underperformed both `custom_2d` and `arena_v2` on every platform. `ep42_body_test_walking_speed.json` reverted off `cinema_3d` and deferred.
2. **Pause daily template auto-publish after Dec 28 (`ep41` + `ep43` ship first):** `published_log.json` sets `"disable_auto_generate": true` and `"pause_after_utc": "2026-12-29T00:00:00+00:00"` so today's bespoke 2D `ep41` (`2026 Wrapped`) and tomorrow's bespoke 2D `ep43` (`Dunesday Box Office #2`) still ship on time, then daily cron pauses cleanly while we build the 2D v4 format.
3. **2-Week §6.8 Scorecard Verdict:** Missed the primary follower target (`+1 IG / +0 YT` vs `+25 IG / +10 YT` target), `0` IG Gate-2 breakouts (`>=3K`), and `0/9` YT Body Tests above `250` views. Per §6.8's decision rule, series badges + flat neural TTS + repetitive templates are **not enough** — pivot to bespoke 2D v4 formats with stronger mechanics and a distinct voice/character identity.

---

## 7. 2026 Global Short-Form Research & MovingData 2D v4 Blueprint (Dec 27, 2026)

Synthesized from 2025–2026 cross-platform empirical studies (Revid 176K-video study, Socialinsider 69M-video study, Everpop/Metricool 2026 Shorts benchmarks, Meta Q1 2026 Reels updates, YouTube July 2025 / Nov 2026 "Inauthentic Content" enforcement) paired with our own 40-episode data:

### 7.1 Six Proven Global Levers to Integrate into Our 2D Engine
1. **Interactive "Play Along" Screen-as-Instrument Tests (`#1` Global Format: `182K` med views, `25.6%` `>1M`):**
   - Don't just *graph* a human-limit stat — make the 9:16 screen an **actual live test** the viewer plays right now (live 10-second balance/breath timer, reaction-time flash gauge, peripheral-vision / blind-spot test, rapid memory flash, pitch/hearing-age frequency sweep, color-shade discrimination, "hold thumb on circle" endurance).
   - Pair live interaction (`0:00–0:15`) with the real clinical/global cohort distribution (`0:15–0:26`) so the viewer scores themselves and immediately comments their exact result.
2. **Physics Elimination Funnels & Continuous Scale-Zooms (Hypnotic 2D Mechanics > Static Bar Charts):**
   - **8-Billion Elimination Gauntlet ("Survivor Funnel"):** Drop 1,000–2,000 crisp 2D dots/silhouettes (representing 8.3B humans) through 4–5 real-data filter gates (*"Have clean water" → "Flown once" → "College degree" → "Earn $50K+"*). Eliminated dots fall off-screen with tactile SFX while the **"YOU" dot** survives gate after gate down to the final `Top 1%`! Combines `ep05`'s hypnotic pouring (`6,460` IG) with instant personal suspense.
   - **Continuous Camera Scale-Zoom / Scroll (Neal.fun style):** Seamless zoom/pan across logarithmic scale (`$1 → $100K → $1B → $400B` or `1 second → 80 years → 10,000 years`) where stopping mid-zoom feels unfinished, driving `>90%` completion.
3. **Tighter Runtime (`22–32s`) & Less Wall-to-Wall Narration ("Visuals Carry, Voice Punches"):**
   - 2026 data: Shorts under `25s` (~55–70 words) capture ~68% of Shorts views and the highest shares/view; videos with tight, punchy speech (`<40` chars/beat, zero narration describing what's already visible) hit `123K` median vs `68K` for wall-to-wall narration.
   - Zero-lag `t = 0.00s` first syllable + bold `4–7`-word upper-safe-zone hook headline that does NOT duplicate bottom subtitles + pattern interrupt every `2.5–3.5s`.
4. **Break "AI Dark-Neon Slop" Fatigue — Test Tactile Editorial 2D ("Paper & Ink"):**
   - Dark navy + glowing neon bars + flat TTS now triggers instant "AI template" swipe-away on cold feeds (and risks YouTube's "Inauthentic / Repetitive Content" demonetization rules enforced in Nov 2026).
   - Test a **Light Editorial Tactile 2D** aesthetic: warm archival paper `#F4F1EA` with subtle film/paper grain, crisp charcoal ink `#121417`, vermilion red `#E63946`, cobalt `#1D4ED8`, animated highlighter swipes, hand-drawn ink circle/arrow callouts, and kinetic typography. Massive visual contrast inside dark-mode Reels/Shorts feeds.
5. **Solve the `0`-Follower Wall with a Recurring 2D Character + Expressive Deadpan Voice:**
   - Replace flat `en-US-AndrewNeural` with an expressive, calm, slightly deadpan storyteller voice (Zack D. Films / Kurzgesagt cadence — test Gemini expressive audio in `experiments/takeshi_gemini_audio.py` or distinct character cadence).
   - Introduce a **tiny recurring 2D minimalist character/stickman ("Stick-YOU")** that physically experiences every stat (sweating on the treadmill, shrinking in the elimination funnel, holding up a giant house on its back, surviving the 10-second balance wobble). Gives viewers a recognizable, subscribable mascot without needing a face on camera.
6. **Freshness Multiplier — Same-Day Cultural & Real-World Data Drops:**
   - Meta confirmed `>30%` of recommended Reels in 2026 are **same-day posts**; our own data showed `ep30` (Doomsday Box Office → `#1` all-time `1.61%` IG like rate) and `ep14` (Spotify Wrapped → `#1` all-time `8` IG comments) dramatically outperformed generic evergreen charts on engagement.
   - Cadence shift: **2–3 bespoke 2D episodes/week** (no daily template filler): `1` Interactive Live Test + `1` 8B Elimination/Scale-Zoom + `1` Same-Day Cultural/News Data Drop.



