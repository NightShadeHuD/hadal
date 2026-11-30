# BEACON NINE — Build Plan (Phase A: M1–M4)

**Source of truth:** `docs/GAME-DESIGN.md` version 3 (2026-11-28). `docs/DESIGN.md` is stale and must not be followed.

**Current design:** `8879e68` (v3 name fixes); plan: see `git log`.

**Scope:** Milestones M1–M4 only. M5–M9 are not planned. No code, tests, Cargo changes, commits, tags, or pushes are written by this document — it is a plan for a fresh local worker.

---

## 1. Baseline / Current State

### 1.1 Test counts

- **Total:** 486 tests, 0 failed, 0 ignored (all pass at HEAD).
- **By crate:**
  - `hadal` (TUI) — 265 tests
    - `app::tests` — 58 tests
    - `cli::tests` — 9 tests
    - `golden::` — 91 tests (snapshot + behaviour)
    - `headless_tests::` — 11 tests
    - `input::tests` — 16 tests
    - `model::tests` — 9 tests
    - `render::` — 38 tests (archive, big, canvas, coach, descent, help, hits, radar, sonar, spark, system, wave)
    - `sanitize::tests` — 8 tests
    - `terminal::tests` — 3 tests
    - `theme::tests` — 7 tests
  - `hadal-core` (lib) — 211 tests
    - `content::ids::tests` — 7 tests
    - `content::story::tests` — 3 tests
    - `content::tables::tests` — 12 tests
    - `content::tutorial::tests` — 1 test
    - `decimal::tests` — 68 tests
    - `engine::tests` — 79 tests
    - `offline::tests` — 5 tests
    - `save::tests` — 25 tests
    - `state::tests` — 3 tests
  - `hadal-core` (pacing integration, release-mode) — 1 test
    - `pacing_all_bands_met`
  - `hadal-sim` — 9 tests
    - `tests::active_first_descent_in_band`
    - `tests::clock_skew_bands_hold`
    - `tests::empty_hours_yields_empty_result`
    - `tests::idle_never_pings_but_uses_passive_only`
    - `tests::offline_fresh_credits_full_cap_once`
    - `tests::offline_metric_fathoms_matches_report`
    - `tests::online_offline_equivalence_holds`
    - `tests::profile_parsing`
    - `tests::serializers_emit_profile_rows`

### 1.2 Schema

- **Envelope format:** `hadal-save` marker, SHA-256 checksum over canonical compact JSON (minus checksum field), atomic temp+fsync+rename write.
- **Schema version:** `SUPPORTED_SCHEMA = 2` (schema v2).
- **Migration chain:** `production()` registers one step: `v1 → v2`.
- **v1 → v2:** adds `tutorial` field (step, completed, skipped, helper flags); defaults to `completed = true` for existing saves.
- **v0.3.0 saves:** use schema v2 envelope; no migration needed (already at v2).

### 1.3 Current sim bands (hadal-sim `BANDS` array, 20 bands)

**Active profile (15 bands):**

| Name | Hours | Check |
|---|---|---|
| active first descent (min) | 1 | 900–2100 s |
| first 30 min gap ≤ 180 s | 1 | ≤ 180 s |
| 1 h active: ≥ 2 descents | 1 | descents ≥ 2 |
| 1 h active: ≥ 6 era Fathoms | 1 | era_fathoms ≥ 6 |
| 1 h active: ≥ 1 hull | 1 | hulls_owned ≥ 1 |
| 24 h active: ≥ 8 descents | 24 | descents ≥ 8 |
| 24 h active: ≥ 30 era Fathoms | 24 | era_fathoms ≥ 30 |
| 24 h active: all 4 generators used | 24 | distinct_generators_owned ≥ 4 |
| 24 h active: ≥ 6 hulls | 24 | hulls_owned ≥ 6 |
| 24 h active: depth ≥ 9,400 m | 24 | depth_m ≥ 9400 |
| 72 h active: ≥ 20 descents | 72 | descents ≥ 20 |
| 72 h active: ≥ 100 era Fathoms | 72 | era_fathoms ≥ 100 |
| 72 h active: depth ≥ 10,000 m | 72 | depth_m ≥ 10000 |
| 72 h active: ≥ 12 hulls | 72 | hulls_owned ≥ 12 |
| 72 h active: ≥ 1 unowned goal remains | 72 | unowned_hulls ≥ 1 |

**Idle profile (1 band):**

| Name | Hours | Check |
|---|---|---|
| idle first-descent availability (min) | 1 | 1800–5400 s |

**Offline profile (4 bands):**

| Name | Hours | Check |
|---|---|---|
| 8 h offline: credits exactly 8 h | 8 | credited_secs == 28800 |
| 8 h offline: reports cap, no double credit | 8 | cap=8h, credited=8h, no double credit |
| 72 h offline: credits 72 h | 72 | credited_secs == 259200 |
| 72 h offline: ≥ 5 descents | 72 | descents ≥ 5 |

**Profile-agnostic (3 bands):**
- `check_online_offline_equivalence()` — 8 h equivalence
- `check_clock_skew()` — 2 bands (negative gap, 30-day cap)

**Total pacing checks: 18** (owner's baseline).

### 1.4 Current tutorial (13 steps, `content/tutorial.rs`)

| Step | Id | Instruction |
|---|---|---|
| 0 | Pulse | Press SPACE |
| 1 | FirstGenerator | Press `h` |
| 2 | SecondGenerator | Press `d` |
| 3 | Drifter | Reach 1 Drifter |
| 4 | Upgrade | Press `u` then Enter |
| 5 | Tune | Tune to the carrier |
| 6 | Peak | Reach 1M Peak Echo |
| 7 | Descend | Descend |
| 8 | Hull | Buy a hull |
| 9 | SecondDescent | Descend again |
| 10 | System | Open SYSTEM |
| 11 | Manual | Open manual |
| 12 | Offline | Go offline |

`COMPLETED_STEP = 13`.

### 1.5 Current hull tree (17 hulls, `content/tables.rs`)

Permanent upgrades bought with Fathoms: AutoPulse, BallastRecall, TunedBallast, AutoBuyI, DeepMemory, CoiledHull, AutoBuyII, BallastGovernor, LongStorage, ChainAutomator, NullArray, AutoBuyIII, ExtendedBallast, TidalLoop, AbyssalReservoir, DeepField, FractalHull.

### 1.6 Current Signal Chain (8 upgrades, `content/tables.rs`)

ImpedanceMatch, SweepProfile, CascadedGain, StableDrift, CoherentAperture, MastPhasing, CoreResonance, FullSpectrum.

### 1.7 Current generators (4, `content/tables.rs`)

Hydrophone (10/1.15/0.5), Drifter (250/1.18/8), SonarMast (20k/1.20/120), TidalCore (2.5M/1.22/2500).

### 1.8 Achievements and logs

11 achievements, 10 archive logs.

### 1.9 Current screens (render modules)

Sonar, Descent, Archive, System, Boot, Dive (animation). Tabs: SONAR, DESCENT, ARCHIVE, SYSTEM.

### 1.10 Current jump mechanics (`engine.rs` `do_descend`)

- Requires peak Echo ≥ 1e6.
- Chart gain from `descent_gain()` (Peak Echo buckets, TidalLoop/FractalHull bonuses).
- Resets: Echo, peak, generators (5 Hydrophones if BallastRecall), upgrades, capacitor, carrier/tuned bands.
- Keeps: Charts, era Charts, lifetime Charts, distance, hulls, achievements, logs, tutorial, bands_seen.
- Descent Governor auto-descends when gain ≥ target.

---

## 2. M1–M4 Order and Jobs

### M1: Beacon (power, taps, listener draw, Signal Chain, tuning removal, v3 migration)

**Jobs in order:** M1-J1 → M1-J2 → **M1-J4 (power)** → **M1-J3 (upgrades/listeners)** → M1-J5 → M1-J6.

Execution order per tick: J1 schema → J2 tuning removal → J4 power supply/draw → J3 listener production + Signal Chain → J5 tutorial → J6 sim bands.

M1-J4 (power) must complete before M1-J3 (upgrades/listeners) because J3's Signal Chain upgrades (Load Shedding, Torus Coupling) reference power-source multipliers (`UpgradeEffect::SolarWingSupply×2`, `UpgradeEffect::AllPower×2`) and the listener unlock conditions (Interferometer at best sector 15, Horizon Array at best sector 30) depend on power infrastructure being in place. J3 does **not** add power source definitions — those are J4's responsibility.

#### M1-J1: Schema v3, migration, and v0.3.0 refund card

**What it builds:**
- **Schema bump to v3 (`SUPPORTED_SCHEMA = 3`).**
- **Migration step `v2 → v3`:** drop `tuned_band`, drop run fields (start fresh run), keep Charts, refund every Chart spent on hulls (sum of hull costs owned in meta), keep lifetime stats, keep achievements/logs that still exist, keep Archive logs. Set tutorial to `COMPLETED_STEP` (complete) if meta had ≥1 Descent, else step 1. Set `depth_m` to 0. (§20: "The tutorial is complete if the save had a Descent, otherwise it starts at step 1.")
- One-time card on load: "Beacon Nine has been refitted. Your Charts were kept and hulls refunded." (§20).
- `MigrationChain::production()` registers `v2 → v3`.
- Golden snapshot: fresh-load of a v2 save shows the refund card.

**Files touched:**
- `crates/hadal-core/src/save/mod.rs` — bump `SUPPORTED_SCHEMA` to 3
- `crates/hadal-core/src/save/migrate.rs` — add `migrate_2_to_3` step
- `crates/hadal-core/src/state.rs` — add `refund_card_shown: bool` to MetaState; set to `true` during migration, checked in engine to clear after display
- `crates/hadal-tui/src/app.rs` — show refund card as a one-time banner on the BEACON panel when `refund_card_shown` is `true`

**Acceptance:**
- `cargo test -p hadal` (265 tests pass)
- `cargo test -p hadal-core --lib` (211 tests pass)
- `cargo test -p hadal-sim` (9 tests pass)
- `cargo clippy -p hadal -p hadal-core -p hadal-sim --all-targets -- -D warnings`
- Fresh v2 save loads with refund card showing (golden snapshot: `golden::refund_card_80x24` — fresh v2-load snapshot, not `sonar_graphical_80x24`)
- Old save with hulls: Charts kept and refunded correctly, run is fresh, tutorial: complete if save had ≥1 Descent, else step 1
- `headless_tests::verify_accepts_v2_envelope` still passes
- `headless_tests::verify_rejects_future_schema` still passes
**Reviewer:** one fresh reviewer, never the author, gets only the diff, this job's acceptance, the test output and the GAME-DESIGN.md sections listed above; the job is done only when it answers PASS.

**Must not touch:** carrier/fragment/Reach/tuning-removal-from-engine logic (that comes later); hull tree (still exists as data, just not used for M1 gameplay).

#### M1-J2: Remove tuning from engine, content, and UI

**What it builds:**
- Remove `Action::SetTuning` from `engine.rs`.
- Remove `do_set_tuning` method.
- **Decision:** keep `FragmentAlphabet` in `ids.rs` as a constant (6 bands) for the fragment alphabet (§6.1); remove all engine logic that uses it (carrier cycling, tuning match).
- Remove `tuned_band` from `RunState`.
- Remove `tuned_since_change` from `TutorialState`.
- Remove `bands_seen` from `MetaState`.
- Remove `CARRIER_MATCH_MULT` from `tables.rs` (fragment alphabets live on as fragment alphabet, §6.1).
- Remove `tuned_band` and `tuned_since_change` from tick order.
- Remove tuning strip from render (carrier strip becomes fragment indicator or stays as fragment alphabet display).
- Remove `Event::Tuned` from engine.
- Remove `TutorialStepId::Tune` from tutorial.
- Remove `TutorialTarget::TuneStrip` from tutorial.
- Update `TutorialState::default()` and `new()`.
- Update `observe_tutorial` to skip tuning step.
- Remove tuning-related golden snapshots and tests.
- Update sim policy to remove tune calls.

**Files touched:**
- `crates/hadal-core/src/engine.rs` — remove tuning action, method, event
- `crates/hadal-core/src/state.rs` — remove `tuned_band`, `tuned_since_change`, `bands_seen`
- `crates/hadal-core/src/content/ids.rs` — convert `FragmentAlphabet` enum to fragment alphabet constant
- `crates/hadal-core/src/content/tables.rs` — remove `CARRIER_MATCH_MULT`
- `crates/hadal-core/src/content/tutorial.rs` — remove `Tune` step, `TuneStrip` target
- `crates/hadal-tui/src/render/mod.rs` — remove tuning strip rendering
- `crates/hadal-tui/src/golden.rs` — remove tuning-related tests/snapshots
- `crates/hadal-sim/src/lib.rs` — remove tune calls from policies

**Acceptance:**
- `cargo test -p hadal` passes
- `cargo test -p hadal-core --lib` passes
- `cargo test -p hadal-sim` passes
- `cargo clippy -p hadal -p hadal-core -p hadal-sim --all-targets -- -D warnings`
- No references to tuning remain in engine or state
- `input::tests::maps_every_phase_one_binding` still passes (tuning key freed)
- Tutorial no longer has a tuning step
- Sim active profile still works without tuning
**Reviewer:** one fresh reviewer, never the author, gets only the diff, this job's acceptance, the test output and the GAME-DESIGN.md sections listed above; the job is done only when it answers PASS.

**Must not touch:** fragment system (M2); fragment alphabet cycling (may stay as a display-only mechanic for the Reach).

#### M1-J3: New Signal Chain rows, new listeners, reach_best_sector, UpgradeEffect variants

**What it builds:**
- Add 4 new upgrades to `UPGRADES` array (§4.4):
  - Load Shedding: 5,000 Signal, Solar Wings ×2 supply, unlock: 20 Solar Wings
  - Torus Coupling: 5e6 Signal, all power ×2, unlock: 1 Fusion Torus
  - Baseline Tuning: 2e9 Signal, Interferometers ×3, unlock: 1 Interferometer
  - Horizon Lock: 5e12 Signal, Horizon Arrays ×3, unlock: 1 Horizon Array
- New listener types: Interferometer (`v`), Horizon Array (`e`) — unlock at `meta.reach_best_sector` 15/30 respectively. Listener unlocks must use `reach_best_sector`, not carrier bands.
- New `UpgradeId` variants: `LoadShedding`, `TorusCoupling`, `BaselineTuning`, `HorizonLock`.
- New `ListenerId` variants: `Interferometer`, `HorizonArray`.
- New `UpgradeEffect` variants: `SolarWingSupply×2` (doubles Solar Wing supply contribution), `AllPower×2` (doubles total power output). These are consumed by J4's power engine.
- Add `meta.reach_best_sector: u32` (default 0) — tracks the best sector reached across all runs. Used by Interferometer/Horizon Array unlock conditions. M3-J1 keeps/uses this field but no longer adds it (moved here to M1-J3).
- **Zero-Point Tap unlock:** when Interferometer is unlocked (reach_best_sector ≥ 15), set `MetaState.power_unlocked[3] = true` so Zero-Point Tap becomes available as a power source. J4 owns the `power_unlocked` array slot and the power source definition; J3 wires the unlock trigger.

**Files touched:**
- `crates/hadal-core/src/content/ids.rs` — add `LoadShedding`, `TorusCoupling`, `BaselineTuning`, `HorizonLock` as UpgradeId variants; add `Interferometer`, `HorizonArray` as ListenerId variants
- `crates/hadal-core/src/content/tables.rs` — add 4 new upgrades to `UPGRADES`
- `crates/hadal-core/src/engine.rs` — handle new upgrade effects (Load Shedding, Torus Coupling); track `reach_best_sector` in meta
- `crates/hadal-core/src/state.rs` — add `reach_best_sector: u32` to MetaState (default 0)
- `crates/hadal-tui/src/render/sonar.rs` — add CHAIN rows for new upgrades

**Acceptance:**
- `cargo test -p hadal` passes
- `cargo test -p hadal-core --lib` passes
- `cargo test -p hadal-sim` passes
- `cargo clippy -p hadal -p hadal-core -p hadal-sim --all-targets -- -D warnings`
- New upgrades appear in CHAIN tab with correct costs and unlock conditions
- Interferometer unlocks at `reach_best_sector` ≥ 15; Horizon Array at ≥ 30
- `UpgradeEffect::SolarWingSupply×2` doubles Solar Wing supply contribution
- `UpgradeEffect::AllPower×2` doubles total power output
- `meta.reach_best_sector` tracks best sector (default 0); listener unlocks use this record, not carrier bands
- **Zero-Point Tap unlock test:** when Interferometer is unlocked (reach_best_sector ≥ 15), `power_unlocked[3]` is set to `true` and Zero-Point Tap becomes available; when Interferometer is not unlocked, it remains locked
- **Six-listener guttering test:** verify that when all six v3 listeners (Dish, Relay Buoy, Phased Array, Deep-Field Antenna, Interferometer, Horizon Array) are owned, power draw is computed correctly and fraction display is accurate
**Reviewer:** one fresh reviewer, never the author, gets only the diff, this job's acceptance, the test output and the GAME-DESIGN.md sections listed above; the job is done only when it answers PASS.

**Must not touch:** power source definitions (J4); the Zero-Point Tap unlock wiring is J3. No carrier/Reach/jump beyond defaults/placeholders.

#### M1-J4: Power sources, supply/draw/fraction, PowerSourceId, and unlock conditions

**What it builds:**
- **Four power sources** (§4.3), each with cost, ratio, kW output, and unlock condition:
  - **Solar Wing** (`t`): cost 15, ratio 1.17, +3 kW. Unlocks when draw reaches ≥90% of supply (first draw).
  - **Fuel Cell** (`T`): cost 3,000, ratio 1.20, +40 kW. Unlocks at 3 Relay Buoys.
  - **Fusion Torus** (`B`): cost 1,500,000, ratio 1.22, +600 kW. Unlocks at 3 Phased Arrays.
  - **Zero-Point Tap** (`P`): cost 2e8, ratio 1.24, +8,000 kW.
- **PowerSourceId** enum and definitions in `ids.rs` and `tables.rs`. Each source has: id, cost, ratio, base_kw, unlock condition.
- **Power supply system:** BEACON reserve (10 kW baseline). Each owned power source adds its fixed `base_kw` to supply (Solar Wing +3, Fuel Cell +40, Fusion Torus +600, Zero-Point Tap +8,000). Cost is `base × ratio^owned` when buying; supply grows by adding base_kw per owned unit.
- **Listener draw:** each listener draws power; if draw > supply, listeners run at `supply ÷ draw` fraction.
- **Power fraction display:** shown in amber below 100% with the word SHORT (§4.3).
- **Power-fraction output:** `power_supply()`, `power_draw()`, `power_fraction()` methods in `StateView`; BEACON panel rows for power.
- **Decision (determinism):** `power_supply` and `power_draw` are computed on-the-fly from owned listeners/sources each tick, not stored as fields. `power_fraction()` returns `1.0` when draw is `0` or draw ≤ supply; otherwise `supply / draw`.
- **State for power ownership:** `RunState.power_sources: [u32; 4]` (owned counts per power source index; resets on Jump). `MetaState.power_unlocked: [bool; 4]` (one-time row unlocks per source; defaults `false`; serde default). Unlocks persist across runs once met.

**Files touched:**
- `crates/hadal-core/src/content/ids.rs` — add `PowerSourceId` enum: `SolarWing`, `FuelCell`, `FusionTorus`, `ZeroPointTap`
- `crates/hadal-core/src/content/tables.rs` — add 4 power source definitions (cost, ratio, base_kw, unlock condition)
- `crates/hadal-core/src/state.rs` — add `power_sources: [u32; 4]` to RunState (owned counts, resets on Jump); add `power_unlocked: [bool; 4]` to MetaState (one-time unlocks, defaults false, serde default)
- `crates/hadal-core/src/engine.rs` — power draw/supply calculation in tick and production; power unlock condition checks
- `crates/hadal-core/src/view.rs` — `power_supply()`, `power_draw()`, `power_fraction()` methods
- `crates/hadal-tui/src/render/sonar.rs` — BEACON panel: power rows, fraction display, SHORT label

**Acceptance:**
- `cargo test -p hadal` passes
- `cargo test -p hadal-core --lib` passes
- `cargo test -p hadal-sim` passes
- `cargo clippy -p hadal -p hadal-core -p hadal-sim --all-targets -- -D warnings`
- Power fraction correctly computed: `1.0` when draw is `0` or draw ≤ supply; `supply / draw` otherwise
- SHORT label shown when fraction < 100%
- Power rows in BEACON panel with costs and supply values
- **Solar Wing:** unlocks when draw ≥90% of supply
- **Fuel Cell:** unlocks at 3 Relay Buoys
- **Fusion Torus:** unlocks at 3 Phased Arrays
- All four power sources have correct cost, ratio, and base_kw values
- Golden: `golden::beacon_power_80x24` at step 0 (fresh save with power rows visible, not `sonar_graphical_80x24`)
**Reviewer:** one fresh reviewer, never the author, gets only the diff, this job's acceptance, the test output and the GAME-DESIGN.md sections listed above; the job is done only when it answers PASS.

**Must not touch:** Signal Chain upgrades (J3); Reach/drones/sorties (M3).

#### M1-J5: Tutorial steps 1–5 (power/taps/chain only, no tuning)

**What it builds:**
- Rewrite tutorial steps 1–5 for the new flow (§16):
  1. Press SPACE (ping)
  2. ↑/↓ to Dish, Enter to buy
  3. Keep buying Dishes until POWER turns amber
  4. ↑/↓ to Solar Wing, Enter to buy
  5. Tab 2 (CHAIN), ↑/↓ to Impedance Match, Enter to buy
- Remove step 6 (Tune), renumber subsequent steps.
- Update `TutorialStep` definitions, `TutorialTarget`, completion conditions.
- Update input keymap: rows selected with ↑/↓, Enter buys 1, `+`/`*` buys 10/max; letters only for `c`, `b`, `l`, `L`, `g`, `x`, `i`, `?`, `s`; tabs 1–9/0.
- Update tutorial coach snapshots, help/footer text.

**Files touched:**
- `crates/hadal-core/src/content/tutorial.rs` — rewrite steps 1–5, remove Tune step
- `crates/hadal-core/src/engine.rs` — update `tutorial_step_satisfied` for new steps
- `crates/hadal-tui/src/golden.rs` — update tutorial coach snapshots
- `crates/hadal-tui/src/input/keymap.rs` — update keymap: ↑/↓ for rows, Enter for buy 1, +/* for 10/max, letters only for verbs

**Acceptance:**
- `cargo test -p hadal` passes
- `cargo test -p hadal-core --lib` passes
- `cargo test -p hadal-sim` passes
- `cargo clippy -p hadal -p hadal-core -p hadal-sim --all-targets -- -D warnings`
- Tutorial steps 1–5 complete correctly (SPACE → ↑/↓+Enter on Dish → buy Dishes until POWER amber → ↑/↓+Enter on Solar Wing → Tab 2+↑/↓+Enter on Impedance Match)
- Coach highlights correct UI elements
**Reviewer:** one fresh reviewer, never the author, gets only the diff, this job's acceptance, the test output and the GAME-DESIGN.md sections listed above; the job is done only when it answers PASS.

**Must not touch:** M2–M4 tutorial steps (done later).

#### M1-J6: Sim bands for M1 (§17)

**What it builds:**
- Replace old sim bands with M1 bands (§17).
- Current pacing checks: **18** (owner's baseline).
- **10 bands removed** (hull/descent/depth-dependent):
  1. 1 h active: ≥ 2 descents
  2. 1 h active: ≥ 6 era Fathoms
  3. 1 h active: ≥ 1 hull
  4. 24 h active: ≥ 8 descents
  5. 24 h active: ≥ 30 era Fathoms
  6. 24 h active: ≥ 6 hulls
  7. 24 h active: depth ≥ 9,400 m
  8. 72 h active: ≥ 20 descents
  9. 72 h active: ≥ 100 era Fathoms
  10. 72 h active: depth ≥ 10,000 m
- **1 band added** (M1): first upgrade under 3 min (keep purchase-gap ≤ 180 s; no sector 10/Reach band — those belong in M3-J4).
- **8 bands kept unchanged:**
  1. first 30 min gap ≤ 180 s
  2. 24 h active: all 4 generators used
  3. 8 h offline: credits exactly 8 h
  4. 8 h offline: reports cap, no double credit
  5. 72 h offline: credits 72 h
  6. online/offline equivalence (profile-agnostic)
  7. clock skew: negative gap (profile-agnostic)
  8. clock skew: 30-day cap (profile-agnostic)
- Deterministic sim solver for fragment solving (M2, but the sim infrastructure is M1).

**Files touched:**
- `crates/hadal-sim/src/lib.rs` — replace `BANDS` array with M1 bands
- `crates/hadal-core/tests/pacing.rs` — no changes needed (runs all bands)

**Acceptance:**
- `cargo test -p hadal-core --release --test pacing -- --nocapture` passes
- `cargo test -p hadal-sim` passes
- First upgrade under 3 min in active sim
- Purchase gaps ≤ 180 s in active sim

**Must not touch:** M2+ sim bands (deferred).

### M2: Carrier (fragments, decoder, 40 words, Lexicon bonus, strays)

#### M2-J1: Fragment system and decoder

**What it builds:**
- Fragment arrival: every 180-480 s of real time (while game is in front), seeded RNG (§6.2).
- Fragment display: banner across top of right panel with timer and `r decode`.
- Decoder modal: `r` opens it; fragment does not expire while open.
- Decoding: type guess of word length with A-F (or 1-6), Backspace to correct, Enter to submit.
- Feedback: `●` for right glyph in right place, `○` for right glyph in wrong place, with counts as numbers.
- Guesses: word length + 3 (+1 or +2 from Ear for It refit).
- Reward: Signal = 60s production × (guesses left + 1).
- New word added to Lexicon with meaning.
- Failed guesses reveal word (not learnt).

**Files touched:**
- `crates/hadal-core/src/state.rs` — add fragment state to RunState (glyphs, timer, guesses left, solved)
- `crates/hadal-core/src/engine.rs` — fragment timer, decode action, reward
- `crates/hadal-core/src/content/ids.rs` — add fragment/glyph IDs
- `crates/hadal-core/src/content/tables.rs` — fragment constants
- `crates/hadal-tui/src/render/` — fragment banner, decoder modal rendering
- `crates/hadal-tui/src/input.rs` — `r` key for decoder, decoder input keys

**Acceptance:**
- `cargo test -p hadal` passes
- `cargo test -p hadal-core --lib` passes
- `cargo test -p hadal-sim` passes
- `cargo clippy -p hadal -p hadal-core -p hadal-sim --all-targets -- -D warnings`
- Fragment arrives on schedule, banner shows with timer
- Decoder opens on `r`, accepts A-F/1-6 input
- Feedback displayed correctly with ● and ○
- Reward paid on correct decode
- New word added to Lexicon
**Reviewer:** one fresh reviewer, never the author, gets only the diff, this job's acceptance, the test output and the GAME-DESIGN.md sections listed above; the job is done only when it answers PASS.

**Must not touch:** M3 Reach mechanics; M4 jump/refits.

#### M2-J2: 40 words and Lexicon bonus

**What it builds:**
- 40 words in `content/` (glyph string, meaning, best sector release).
- Lexicon bonus: each known word gives listeners +0.5% (§6.3).
- Word length grows with distance: to sector 10 → 3 glyphs; to sector 25 → 4; to sector 40 → 5; farther → 6.
- Fragment picks unknown released word; once 10 words known, 40% are known words.

**Files touched:**
- `crates/hadal-core/src/content/` — word table file
- `crates/hadal-core/src/engine.rs` — Lexicon bonus in production rate
- `crates/hadal-core/src/view.rs` — `lexicon_bonus()` method

**Acceptance:**
- `cargo test -p hadal` passes
- `cargo test -p hadal-core --lib` passes
- `cargo test -p hadal-sim` passes
- `cargo clippy -p hadal -p hadal-core -p hadal-sim --all-targets -- -D warnings`
- 40 words present with glyph strings and meanings
- Lexicon bonus correctly applied to listener output
- Word length increases at correct sector thresholds
**Reviewer:** one fresh reviewer, never the author, gets only the diff, this job's acceptance, the test output and the GAME-DESIGN.md sections listed above; the job is done only when it answers PASS.

**Must not touch:** M3 Reach; M4 transmissions.

#### M2-J3: Strays

**What it builds:**
- Time away banks one stray fragment per 30 min, max 6 (§6.5).
- Strays solved from LEXICON tab like a fragment.
- Same rules and rewards, using production rate at time of solving.

**Files touched:**
- `crates/hadal-core/src/offline.rs` — stray banked during time away
- `crates/hadal-core/src/state.rs` — strays list in MetaState
- `crates/hadal-tui/src/render/` — LEXICON tab with strays

**Acceptance:**
- `cargo test -p hadal` passes
- `cargo test -p hadal-core --lib` passes
- `cargo test -p hadal-sim` passes
- `cargo clippy -p hadal -p hadal-core -p hadal-sim --all-targets -- -D warnings`
- Strays banked correctly during time away
- Strays visible and solvable in LEXICON tab
**Reviewer:** one fresh reviewer, never the author, gets only the diff, this job's acceptance, the test output and the GAME-DESIGN.md sections listed above; the job is done only when it answers PASS.

**Must not touch:** M3; M4.

#### M2-J4: Scoring with repeated glyphs and deterministic sim solver

**What it builds:**
- Scoring: each glyph in the answer matches at most one glyph in the guess (standard Wordle-style).
- Deterministic sim solver: fixed guess count (reward for 2 guesses left).

**Files touched:**
- `crates/hadal-core/src/engine.rs` — decode scoring logic
- `crates/hadal-sim/src/lib.rs` — deterministic solver for fragments

**Acceptance:**
- `cargo test -p hadal` passes
- `cargo test -p hadal-core --lib` passes
- `cargo test -p hadal-sim` passes
- `cargo clippy -p hadal -p hadal-core -p hadal-sim --all-targets -- -D warnings`
- Repeated glyph scoring correct: each answer glyph matches at most one guess glyph
- Sim solver deterministic: same output every run
**Reviewer:** one fresh reviewer, never the author, gets only the diff, this job's acceptance, the test output and the GAME-DESIGN.md sections listed above; the job is done only when it answers PASS.

**Must not touch:** M3; M4.

### M3: Reach (Drone Bay, drones, sorties, waypoints, Salvage, gear, holding back, distance rules, scope)

#### M3-J1: Drone Bay and drones

**What it builds:**
- Drone Bay opens at 3 Phased Arrays (§7.1).
- Drone building: `200 × 1.10^n` Signal, n = owned drones this run.
- Sortie launch: `l` launches all drones at home.
- Sortie survey: `drones × 5 × surveyMult`.
- Sortie shielding: `drones × 60 × shieldingMult`.
- Auto-relaunch: 10 s after coming home, until recalled (`l`).
- **Note:** `meta.reach_best_sector` is already added by M1-J3; M3-J1 uses it (e.g., for Reach-related tracking) but does not add it.

**Files touched:**
- `crates/hadal-core/src/state.rs` — drone state in RunState (count, launched, shielding, survey); `reach_best_sector` already present from M1-J3
- `crates/hadal-core/src/engine.rs` — build drone, launch sortie, auto-relaunch; use `reach_best_sector` from M1-J3
- `crates/hadal-tui/src/render/` — REACH tab, drone/sortie display
- `crates/hadal-tui/src/input.rs` — `b` build drone, `l` launch/recall

**Acceptance:**
- `cargo test -p hadal` passes
- `cargo test -p hadal-core --lib` passes
- `cargo test -p hadal-sim` passes
- `cargo clippy -p hadal -p hadal-core -p hadal-sim --all-targets -- -D warnings`
- Drone Bay unlocks at 3 Phased Arrays
- Drone build correctly with escalating cost
- Sorties launch and auto-relaunch
**Reviewer:** one fresh reviewer, never the author, gets only the diff, this job's acceptance, the test output and the GAME-DESIGN.md sections listed above; the job is done only when it answers PASS.

**Must not touch:** M4 jump/refits; M5 Fallen Beacons/relics.

#### M3-J2: Waypoints and fight mechanics

**What it builds:**
- Reach wall: sectors numbered from 1, each with 10 waypoints (§7.1).
- Waypoint interference: `1,000 × 1.34^(s-1) × (1 + 0.08 × (j-1))`.
- Waypoint radiation: `4 × 1.27^(s-1)`.
- **Waypoint 10 of every sector is a derelict hulk (×3 interference); every 5th sector's hulk is a Fallen Beacon (×6).** M3 builds the ×6 interference numbers for every 5th sector's hulk because the M3 sim band "sector 10 at 30–60 min" was modelled with them. The Fallen Beacons' names, lines, art, relics and grudges stay in M5. M4-J1's banked Charts from those hulks (sector 5+) then rest on M3's hulks.
- Fight tick: sortie surveys waypoint; if interference reaches 0, waypoint cleared; otherwise irradiates sortie.
- When shielding reaches 0: half drones lost, rest come home damaged and wait 10 s.

**Files touched:**
- `crates/hadal-core/src/state.rs` — Reach state in RunState (current sector, waypoint, interference, survey, radiation)
- `crates/hadal-core/src/engine.rs` — fight tick logic
- `crates/hadal-core/src/content/tables.rs` — Reach constants
- `crates/hadal-tui/src/render/` — REACH tab, the Reach map

**Acceptance:**
- `cargo test -p hadal` passes
- `cargo test -p hadal-core --lib` passes
- `cargo test -p hadal-sim` passes
- `cargo clippy -p hadal -p hadal-core -p hadal-sim --all-targets -- -D warnings`
- Waypoint interference and radiation formulas correct
- Sorties take damage and lose drones on shielding loss
- **Acceptance test:** sector 5's waypoint 10 has 6× the base interference of a normal waypoint 1 in that sector ×1.72 (its j factor); sector 4's waypoint 10 has 3×.
**Reviewer:** one fresh reviewer, never the author, gets only the diff, this job's acceptance, the test output and the GAME-DESIGN.md sections listed above; the job is done only when it answers PASS.

**Must not touch:** M4 jump; M5 Fallen Beacons.

#### M3-J3: Salvage, gear, holding back, distance rules

**What it builds:**
- Cleared waypoint reward: `5 × 1.25^(s-1)` Salvage × salvageMult (§7.5).
- Gear: Sensor Booms (survey ×1.1/level), Interference Shells (shielding ×1.1/level), `20 × 1.25^level` Salvage each (§7.2).
- Holding back: after 3 lost sorties on same waypoint, hold drones until new sortie would be 25% stronger (§7.4).
- Distance rules: sector `s` at `0.1 × s` light-years (§7.1); sector 40 = 4.0 ly; beyond sector 40 shows `FIX LOST` / `4.?? ly`; header RANGE is cumulative Jump distance; every run starts at sector 1.

**Files touched:**
- `crates/hadal-core/src/state.rs` — salvage in RunState, gear levels
- `crates/hadal-core/src/engine.rs` — waypoint reward, gear purchase, holding back logic
- `crates/hadal-core/src/view.rs` — distance display logic
- `crates/hadal-tui/src/render/` — gear UI, holding back notice

**Acceptance:**
- `cargo test -p hadal` passes
- `cargo test -p hadal-core --lib` passes
- `cargo test -p hadal-sim` passes
- `cargo clippy -p hadal -p hadal-core -p hadal-sim --all-targets -- -D warnings`
- Salvage rewards correct
- Gear purchasable and effective
- Holding back triggers after 3 losses
- Distance display correct (FIX LOST beyond sector 40)
**Reviewer:** one fresh reviewer, never the author, gets only the diff, this job's acceptance, the test output and the GAME-DESIGN.md sections listed above; the job is done only when it answers PASS.

**Must not touch:** M4 jump; M5 Fallen Beacons/expeditions.

#### M3-J4: Sim bands for M3

**What it builds:**
- Drone Bay 5-12 min.
- sector 10 at 30-60 min.

**Files touched:**
- `crates/hadal-sim/src/lib.rs` — add M3 bands

**Acceptance:**
- `cargo test -p hadal-core --release --test pacing -- --nocapture` passes
- `cargo test -p hadal-sim` passes
- Drone Bay 5-12 min in active sim
- sector 10 at 30-60 min in active sim
**Reviewer:** one fresh reviewer, never the author, gets only the diff, this job's acceptance, the test output and the GAME-DESIGN.md sections listed above; the job is done only when it answers PASS.

### M4: Jump (new Jump, banked Charts, Drift, refits, Retention, advisor, splits, tutorial 1–17, second Jump)

#### M4-J1: New Jump mechanics

**What it builds:**
- Jump possible once sector 10 cleared (§8).
- Charts claimed: banked Charts × (1 + min(Drift, 1000) ÷ 1000).
- Drift: 1 per minute (×2 with transmission 2), banks during time away, resets at Jump.
- Banked Charts: from Fallen Beacon hulks at sector 5+, `round(4 × 1.1^(s-5)) × chartMult`.
- Jump confirmation: lists reset/persist scope, Charts gained, Retention upgrade choices.
- Jump advisor (JUMP tab): Charts a Jump would claim, Charts/min of this run, best run's rate, `THE RUN HAS PEAKED` after 5 min of falling rate.
- **Protocols are M7, not M4.** M4 includes only the confirmation dialog and advisor (no protocol selection).

**Files touched:**
- `crates/hadal-core/src/state.rs` — Drift in MetaState, banked Charts in RunState
- `crates/hadal-core/src/engine.rs` — new `do_jump`, Drift accumulation, advisor logic
- `crates/hadal-core/src/view.rs` — `drift()`, `bank_charts()`, `jump_advisor()` methods
- `crates/hadal-tui/src/render/jump.rs` — new Jump screen with advisor, confirmation overlay (no protocol selection — M7)
- `crates/hadal-tui/src/render/` — JUMP tab rendering

**Acceptance:**
- `cargo test -p hadal` passes
- `cargo test -p hadal-core --lib` passes
- `cargo test -p hadal-sim` passes
- `cargo clippy -p hadal -p hadal-core -p hadal-sim --all-targets -- -D warnings`
- Jump possible after sector 10 cleared
- Chart gain includes Drift multiplier
- Jump confirmation shows correct scope and gains
- Advisor shows Charts/min and PEAKED message
**Reviewer:** one fresh reviewer, never the author, gets only the diff, this job's acceptance, the test output and the GAME-DESIGN.md sections listed above; the job is done only when it answers PASS.

**Must not touch:** M5 Fallen Beacons/relics/expeditions; M6 modes/space weather; M7 protocols (UI only, logic from M3).

#### M4-J2: Refits (between runs)

**What it builds:**
- Refits bought with Charts, level `n` costs `base × 1.35^n` (§10).
- **12 refits:** Gain, Reactor, Sensors, Shielding, Capacitor, Retention, Thrift, Long Storage, Cold Start Kit, Tractor Rigs, Ear for It, Cargo Racks.
- Retention: keep Signal Chain upgrades across Jump (1 per level, max 12).
- Unlock conditions: some from start, some after first Jump, etc.

**Files touched:**
- `crates/hadal-core/src/content/ids.rs` — add refit IDs
- `crates/hadal-core/src/content/tables.rs` — refit definitions
- `crates/hadal-core/src/engine.rs` — refit effects on run start
- `crates/hadal-core/src/state.rs` — refits in MetaState
- `crates/hadal-tui/src/render/` — REFITS tab
- `crates/hadal-tui/src/input.rs` — refit buy keys

**Acceptance:**
- `cargo test -p hadal` passes
- `cargo test -p hadal-core --lib` passes
- `cargo test -p hadal-sim` passes
- `cargo clippy -p hadal -p hadal-core -p hadal-sim --all-targets -- -D warnings`
- All 12 refits purchasable with correct costs
- Retention keeps upgrades across Jump
- Refit effects apply correctly on new run
**Reviewer:** one fresh reviewer, never the author, gets only the diff, this job's acceptance, the test output and the GAME-DESIGN.md sections listed above; the job is done only when it answers PASS.

**Must not touch:** M5 Fallen Beacons; M6 modes.

#### M4-J3: Tutorial steps 1–17

**What it builds:**
- Full 17-step tutorial (§16):
  1. Press SPACE (ping)
  2. ↑/↓ to Dish, Enter to buy
  3. Keep buying Dishes until POWER turns amber
  4. ↑/↓ to Solar Wing, Enter to buy
  5. Tab 2 (CHAIN), ↑/↓ to Impedance Match, Enter to buy
  6. Press `c` to decode fragment
  7. ↑/↓ to Relay Buoy, Enter to buy
  8. Reach 3 Phased Arrays, press `b` 10 times (build drones)
  9. Press `l` (sortie)
  10. Clear sector 1
  11. Press `g` and buy gear
  12. Reach sector 5
  13. Clear sector 10, open JUMP, read it, jump
  14. Buy a refit
  15. Reach sector 10 again, watch split
  16. Buy Retention, keep upgrade at Jump
  17. Press Enter (acknowledge)

**Files touched:**
- `crates/hadal-core/src/content/tutorial.rs` — full 17-step tutorial
- `crates/hadal-core/src/engine.rs` — tutorial step satisfaction
- `crates/hadal-tui/src/golden.rs` — tutorial coach snapshots for all steps

**Acceptance:**
- `cargo test -p hadal` passes
- `cargo test -p hadal-core --lib` passes
- `cargo test -p hadal-sim` passes
- `cargo clippy -p hadal -p hadal-core -p hadal-sim --all-targets -- -D warnings`
- All 17 steps complete correctly
- Coach highlights correct UI elements
- Skip and replay work
**Reviewer:** one fresh reviewer, never the author, gets only the diff, this job's acceptance, the test output and the GAME-DESIGN.md sections listed above; the job is done only when it answers PASS.

#### M4-J4: Splits only

**What it builds:**
- Splits: show progress vs best run (§14).
- **Decision:** earned automation (Power governor, Auto-ping, Chain automator, Listener autobuy, Archivist) is **M7** (§22: "M7 Protocols: six protocols, earned automation"). Not planned in M4.
- Automation toggles in SYSTEM — deferred to M7.

**Files touched:**
- `crates/hadal-core/src/engine.rs` — split tracking
- `crates/hadal-core/src/state.rs` — split state
- `crates/hadal-tui/src/render/` — split display

**Acceptance:**
- `cargo test -p hadal` passes
- `cargo test -p hadal-core --lib` passes
- `cargo test -p hadal-sim` passes
- `cargo clippy -p hadal -p hadal-core -p hadal-sim --all-targets -- -D warnings`
- Splits display correctly vs best run
**Reviewer:** one fresh reviewer, never the author, gets only the diff, this job's acceptance, the test output and the GAME-DESIGN.md sections listed above; the job is done only when it answers PASS.

#### M4-J5: Second Jump

**What it builds:**
- Second Jump: player completes first run, buys refits, starts second run, reaches sector 10, Jumps again.

**Files touched:**
- `crates/hadal-tui/src/app.rs` — vertical slice flow
- `crates/hadal-tui/src/golden.rs` — vertical slice snapshots

**Acceptance:**
- `cargo test -p hadal` passes
- `cargo test -p hadal-core --lib` passes
- `cargo test -p hadal-sim` passes
- `cargo clippy -p hadal -p hadal-core -p hadal-sim --all-targets -- -D warnings`
- `cargo test -p hadal-core --release --test pacing -- --nocapture` passes
- Fresh save: player can complete first run and second Jump
**Reviewer:** one fresh reviewer, never the author, gets only the diff, this job's acceptance, the test output and the GAME-DESIGN.md sections listed above; the job is done only when it answers PASS.

---

## 3. Impact Inventory

### 3.1 Tests removed

| Test | Reason |
|---|---|
| `app::tests::l2_descent_accepts_uppercase_y` | Jump confirmation changes |
| `app::tests::l2_replay_accepts_uppercase_y` | Tutorial replay changes |
| `app::tests::l2_skip_accepts_uppercase_y` | Tutorial skip changes |
| `engine::tests::test_tune_requires_post_drift_keypress` | Tuning action removed |
| `engine::tests::test_tuned_ballast_auto_tunes_and_counts` | TunedBallast hull + tuning removed |
| `engine::tests::test_tuning_match_accounting` | Tuning removed |
| `engine::tests::test_carrier_cycle_timing` | Carrier cycling removed |
| `hadal_sim::tests::active_first_descent_in_band` | Band replaced by first-upgrade-under-3-min |

### 3.2 Tests changed (fixtures/expectations)

| Test | What changes |
|---|---|
| `app::tests::tutorial_coaches_new_save_and_resumes` | Tutorial steps 1-5 rewritten (no tuning) |
| `app::tests::tutorial_demo_has_no_coach` | Tutorial steps changed |
| `app::tests::tutorial_replay_refused_after_first_descent` | Tutorial steps changed |
| `app::tests::tutorial_skip_persists_and_system_replay_restarts` | Tutorial steps changed |
| `app::tests::tutorial_ui_events_complete_steps_10_11_and_12` | Steps renumbered (13→17) |
| `app::tests::tutorial_active_system_replay_is_immediate` | Steps renumbered |
| `app::tests::u_focus_buys_upgrade_via_keymap_command` | CHAIN tab changes (tuning strip removed, new upgrades added) |
| `app::tests::descent_starts_dive_and_skip_lands_on_sonar` | Jump mechanics changed |
| `app::tests::double_click_hull_buys` | Hull tree → refits (M4) |
| `app::tests::enter_buys_focused_hull` | Hull tree → refits (M4) |
| `app::tests::governor_rejects_invalid_and_requires_hull` | Hull tree → refits (M4) |
| `engine::tests::test_demo_tutorial_completed` | Tutorial steps changed |
| `engine::tests::test_tutorial_full_progression` | Tutorial steps 1-17 |
| `engine::tests::test_tutorial_auto_advance_stops_at_acknowledge` | Tutorial steps changed |
| `engine::tests::test_tutorial_out_of_order_flags` | Tutorial steps changed |
| `engine::tests::test_tutorial_predicates` | Tutorial steps changed |
| `engine::tests::test_tutorial_progress_values` | Tutorial steps changed |
| `engine::tests::test_tutorial_skip_and_replay_idempotent` | Tutorial steps changed |
| `engine::tests::test_tutorial_survives_descent` | Tutorial steps changed |
| `engine::tests::test_descent_by_automation_reset_scope` | Jump mechanics changed |
| `engine::tests::test_descent_reset_scope` | Jump mechanics changed |
| `engine::tests::test_descent_available_edge_trigger` | Jump now after sector 10 cleared |
| `engine::tests::test_jump_gain_and_stats` | Chart gain with Drift |
| `engine::tests::test_jump_gain_with_tidal_and_fractal` | Chart gain with Drift |
| `engine::tests::test_descent_without_ballast_recall_zeroes_generators` | Jump mechanics changed |
| `engine::tests::test_buy_hull_rules` | Hull tree → refits (M4) |
| `engine::tests::test_auto_buy_gating_by_hull` | Hull tree → refits (M4) |
| `engine::tests::test_auto_ping_coiled_hull` | Hull tree → refits (M4) |
| `engine::tests::test_ping_coiled_hull_doubles` | Hull tree → refits (M4) |
| `engine::tests::test_full_automation_hash` | Automation deferred to M7 |
| `offline::tests::test_offline_caps_by_endurance_hull` | Hull tree → refits (M4) |
| `save::tests::test_v1_migration_inserts_completed_tutorial` | Tutorial migration logic |
| `save::tests::test_tutorial_step_roundtrips` | Tutorial field changes |
| `state::tests::test_tutorial_legacy_and_active_defaults` | Tutorial field changes |
| `content::tutorial::tests::test_steps_table` | 13 → 17 steps |
| `input::tests::tutorial_gate_allows_expected_command_each_step` | Tutorial steps changed (13→17) |
| `input::tests::tutorial_gate_blocks_wrong_command_each_step` | Tutorial steps changed |
| `input::tests::tutorial_gate_matches_owner_tab_and_cancel_table` | Tutorial steps changed |
| `model::tests::hull_branches_cover_every_hull_exactly_once` | Hull tree → refits (M4) |
| `model::tests::effect_text_derives_from_tables` | New upgrades added |
| `model::tests::unlock_requirement_text` | New unlock conditions |
| `render::descent::tests::confirmation_lists_exact_scope_and_gain` | Jump confirmation changed |
| `render::descent::tests::hull_rows_include_all_hulls_once` | Hull tree → refits (M4) |
| `render::descent::tests::hull_schematic_hidden_below_100` | Hull tree → refits (M4) |
| `render::descent::tests::hull_schematic_slot_pairs_match_owned` | Hull tree → refits (M4) |
| `render::system::tests::hull_summary_is_ownership_not_switches` | Hull tree → refits (M4) |
| `render::help::tests::tutorial_reference_numbers_steps_by_position` | Tutorial steps changed |
| `render::help::tests::tutorial_reference_renders_and_fits_width` | Tutorial steps changed |
| `hadal_sim::tests::offline_metric_era_fathoms_matches_report` | era Fathoms → era Charts (M4) |
| `hadal_sim::tests::online_offline_equivalence_holds` | Fixture unchanged (hulls still exist in v2) |
| `golden::coach_graphical_*` | Tutorial coach snapshots change |
| `golden::coach_graphical_chain_80x24` | CHAIN tab changes (new upgrades) |
| `golden::coach_graphical_hull_80x24` | Hull tree → refits (M4) |
| `golden::coach_graphical_step0_*` | Tutorial step 0 changes |
| `golden::coach_graphical_system_80x24` | SYSTEM tab changes (M7 automation) |
| `golden::coach_header_names_target` | Coach layout may change |
| `golden::coach_band_and_target_never_overlap` | Tutorial steps changed |
| `golden::coach_band_top_never_overlaps_target` | Tutorial steps changed |
| `golden::coach_graphical_nudge_80x24` | Tutorial steps changed |
| `golden::coach_graphical_ascii_80x24` | Tutorial changes |
| `golden::coach_graphical_peak_80x24` | Peak step removed (no tuning) |
| `golden::descent_*` | Jump screen changes (new mechanics) |
| `golden::descent_hull_schematic_100x30` | Hull tree → refits (M4) |
| `golden::generator_columns_align_with_fixed_gutter` | Power rows added to BEACON |
| `golden::system_80x24` | SYSTEM tab changes |
| `golden::system_100x30` | SYSTEM tab changes |
| `golden::system_save_failure_80x24` | May need update |
| `golden::system_tutorial_80x24` | Tutorial steps changed |
| `golden::confirmation_overlay_renders_at_80x24` | Jump confirmation changes |
| `golden::skip_confirm_80x24` | Tutorial skip changes |
| `golden::sonar_graphical_*` | BEACON panel changes (power rows) |
| `golden::archive_*` | May need update for new logs |
| `golden::help_*` | Tutorial reference changes |
| `golden::offline_summary_80x24` | Offline report changes |
| `golden::dive_renders_count_up_depth` | Jump animation changes |
| `golden::reset_80x24` | May need update |
| `golden::import_80x24` | May need update |
| `golden::boot_*` | May need update |
| `golden::demo_*` | Demo state changes |
| `golden::render_*` | Render changes |
| `golden::scrim_*` | May need update |
| `golden::selection_explainer_covers_focus_and_hover` | Upgrade selection changes |
| `golden::target_border_is_drawn` | May need update |
| `golden::too_small_*` | May need update |
| `golden::wording_defects_are_fixed` | Text changes |
| `golden::l1_*` | Toast/banner changes |
| `golden::l4_*` | Reduce motion changes |
| `golden::mission_strip_*` | Mission text changes |
| `golden::r4_*` | Tutorial replay changes |
| `golden::r6_*` | Offline overlay changes |
| `golden::radar_*` | Radar changes |
| `golden::ascii_mode_never_emits_non_ascii` | All screens re-tested |
| `golden::huge_overlay_string_is_clipped` | May need update |
| `golden::control_characters_in_paths_render_inert` | Unchanged |
| `golden::resize_storm_renders_every_screen_safely` | New screens (REACH, REFITS, LEXICON) |
| `golden::boot_wordmark_rows_present` | Unchanged |
| `golden::boot_art_deterministic_at_fixed_frame` | Unchanged |
| `golden::boot_has_no_paragraph` | Unchanged |
| `golden::boot_ascii_is_pure` | Unchanged |
| `golden::boot_graphical_*` | Unchanged |
| `golden::coach_graphical_nudge_80x24` | Unchanged |

### 3.3 Sim bands removed/replaced

**M1 replaces active bands:**

| Old band | Action | New band |
|---|---|---|
| active first descent (min) 900-2100s | **Replaced** | first upgrade under 3 min |
| first 30 min gap ≤ 180 s | **Kept** | (same) |

**M1 removes (10 bands — all hull/descent/depth-dependent):**
- 1 h active: ≥ 2 descents
- 1 h active: ≥ 6 era Fathoms
- 1 h active: ≥ 1 hull
- 24 h active: ≥ 8 descents
- 24 h active: ≥ 30 era Fathoms
- 24 h active: ≥ 6 hulls
- 24 h active: depth ≥ 9,400 m
- 72 h active: ≥ 20 descents
- 72 h active: ≥ 100 era Fathoms
- 72 h active: depth ≥ 10,000 m

**M3 replaces active bands:**

| Old band | Action | New band |
|---|---|---|
| idle first-descent availability (min) 1800-5400s | **Replaced** | Drone Bay 5-12 min, sector 10 30-60 min |

**Kept unchanged (all milestones):**
- first 30 min gap ≤ 180 s
- 24 h active: all 4 generators used
- 8 h offline: credits exactly 8 h
- 8 h offline: reports cap, no double credit
- 72 h offline: credits 72 h
- online/offline 8 h equivalence (profile-agnostic)
- clock skew: negative gap → 0 (profile-agnostic)
- clock skew: 30-day gap capped (profile-agnostic)

### 3.4 Save fields removed/changed

**Removed (M1-J1/J2 — tuning/career fields):**

| Field | Old type | Reason |
|---|---|---|
| `run.tuned_band` | `u8` | Tuning removed (§4.5) |
| `run.carrier_band` | `u8` | Carrier bands → fragment alphabet (§6.1) |
| `run.carrier_ticks` | `u64` | Carrier cycling removed |
| `meta.bands_seen` | `[bool; 6]` | Bands_seen tracking removed |
| `meta.tutorial.tuned_since_change` | `bool` | Tuning helper flag removed |
| `meta.tutorial.seen_carrier_change` | `bool` | Carrier cycle helper flag removed |

**Replaced:**

| Old field | New field | Old type | New type | Default |
|---|---|---|---|---|
| `meta.hulls` | `meta.refits` | `HashSet<HullId>` | `RefitState` (level map) | empty refits |
| `meta.depth_m` | `meta.range_m` | `u32` | `Decimal` | 0 |
| `meta.fathoms` | `meta.charts` | `u32` | `Decimal` | 0 |
| `meta.era_fathoms` | `meta.era_charts` | `u32` | `Decimal` | 0 |
| `meta.lifetime_fathoms` | `meta.lifetime_charts` | `u32` | `Decimal` | 0 |

**Reset on Jump (unchanged from current):**

| Field | Reason |
|---|---|
| `run.echo` | Reset on Jump (as today) |
| `run.peak_echo` | Reset on Jump (as today) |
| `run.generators` | Reset on Jump (as today) |
| `run.upgrades` | Reset on Jump (as today) |

**Kept across Jump (unchanged):**

| Field | Reason |
|---|---|
| `meta.charts` | Kept; refunded on v3 migration |
| `meta.era_charts` | Kept |
| `meta.lifetime_charts` | Kept |
| `meta.stats` | Kept |
| `meta.achievements` | Kept (if IDs still exist) |
| `meta.logs` | Kept (if IDs still exist) |
| `meta.words` | Kept (M2) |
| `meta.transmissions` | Kept (M8) |
| `meta.relics` | Kept (M5) |

**New fields (M1→M4):**

| Field | Type | Added in | Default |
|---|---|---|---|
| `meta.refits` | `RefitState` (level map) | M4-J2 | empty |
| `meta.range_m` | `Decimal` | M1-J1 | 0 |
| `meta.fragments` | `Vec<Fragment>` | M2-J1 | empty |
| `meta.strays` | `Vec<Fragment>` | M2-J3 | empty |
| `meta.reach_best_sector` | `u32` | M1-J3 | 0 |
| `meta.drones` | `DroneState` | M3-J1 | empty |
| `meta.drone_count` | `u32` | M3-J1 | 0 |
| `meta.drift` | `Decimal` | M4-J1 | 0 |
| `meta.bank_charts` | `Decimal` | M4-J1 | 0 |
| `meta.retention_upgrades` | `Vec<UpgradeId>` | M4-J2 | empty |
| `meta.protocol` | `Option<ProtocolId>` | M7 | none |
| `meta.autos` | `AutoState` | M7 | all off |
| `meta.power_unlocked` | `[bool; 4]` | M1-J4 | `[false; 4]` |
| `run.power_sources` | `[u32; 4]` | M1-J4 | `[0; 4]` |

**v3 migration resets:**

| Field | Action |
|---|---|
| `meta.range_m` | Reset to 0 |
| `meta.tutorial` | Complete if save had ≥1 Descent; else step 1 |
| `meta.refunds` | Add refunded Charts from hulls |

### 3.5 Schema version bump

- **v2 → v3:** one step, as described in M1-J1. (`SUPPORTED_SCHEMA` bumps from 2 to 3.)
- **v0.3.0 saves:** already at schema v2; migrate via `v2 → v3` only.
- **v1 saves:** migrate `v1 → v2` (existing step), then `v2 → v3` (new step).
- After M1-J1 lands: v0.3.0 saves migrate `v2 → v3`; v1 saves migrate `v1 → v2 → v3`.

### 3.6 Golden snapshots deleted/regenerated

**Regenerated at 80×24, 100×30, 140×40:**
- Tutorial coach (any step) — steps 1-5 rewritten, steps 6-17 new
- CHAIN panel (new upgrades: Load Shedding, Torus Coupling, Baseline Tuning, Horizon Lock)
- JUMP screen (new mechanics: Charts, Drift, refits)
- BEACON panel (power rows: Solar Wing, Fuel Cell, Fusion Torus, Zero-Point Tap)
- SYSTEM panel (automation toggles — M7 placeholder)
- Any screen with tuning strip — removed
- Any screen with hull tree (→ refits in M4)
- Any screen with new tabs (REACH, REFITS, LEXICON)
- Jump confirmation overlay
- Skip confirm overlay
- **Refund card banner on v2 load:** `refund_card_80x24` (fresh v2-load snapshot)
- **Fresh-save BEACON panel:** `beacon_power_80x24` (power rows visible)

**Not regenerated:** boot, help glossary, too-small, ASCII mode, resize storm (structural), wording defects, golden test infrastructure, control characters, boot art, boot wordmark, boot paragraph, boot ascii, boot graphical.

### 3.7 Tests retained but fixtures may change

**TUI (hadal):**

| Test | Notes |
|---|---|
| `app::tests::auto_buy_toggle_updates_view_and_save` | Unchanged logic |
| `app::tests::autosave_failure_banner_and_retry` | Unchanged |
| `app::tests::bell_defaults_off` | Unchanged |
| `app::tests::bell_only_on_major_events` | Unchanged |
| `app::tests::blocked_*` | Unchanged |
| `app::tests::boot_*` | Unchanged |
| `app::tests::config_write_failure_*` | Unchanged |
| `app::tests::control_characters_*` | Unchanged |
| `app::tests::corrupt_primary_loads_backup_*` | Unchanged |
| `app::tests::create_dir_failure_*` | Unchanged |
| `app::tests::data_dir_error_paths_*` | Unchanged |
| `app::tests::demo_*` | May need update (demo state changes) |
| `app::tests::descent_starts_dive_*` | Jump changes |
| `app::tests::discard_mismatch_*` | Unchanged |
| `app::tests::dive_duration_*` | May need update |
| `app::tests::empty_data_dir_*` | Unchanged |
| `app::tests::end_to_end_session` | May need update |
| `app::tests::future_schema_is_refused_*` | Unchanged |
| `app::tests::governor_*` | Unchanged |
| `app::tests::help_*` | May need update |
| `app::tests::idle_loop_skips_redraws` | Unchanged |
| `app::tests::invalid_import_*` | Unchanged |
| `app::tests::l3_demo_persist_config_*` | Unchanged |
| `app::tests::nested_nonexistent_data_dir_*` | Unchanged |
| `app::tests::no_save_and_missing_files_*` | Unchanged |
| `app::tests::non_utf8_save_bytes_*` | Unchanged |
| `app::tests::offline_*` | Unchanged |
| `app::tests::p1_03_*` | Unchanged |
| `app::tests::r1_*` | Unchanged |
| `app::tests::r2_*` | Unchanged |
| `app::tests::reduce_motion_*` | Unchanged |
| `app::tests::regular_file_data_dir_*` | Unchanged |
| `app::tests::replay_*` | Tutorial changes |
| `app::tests::save_failure_*` | Unchanged |
| `app::tests::second_instance_*` | Unchanged |
| `app::tests::settings_toggle_live_*` | Unchanged |
| `app::tests::sonar_*` | BEACON panel changes |
| `app::tests::system_auto_buy_*` | Unchanged |
| `app::tests::system_color_depth_*` | Unchanged |
| `app::tests::text_entry_*` | Unchanged |
| `app::tests::toasts_*` | Unchanged |
| `cli::tests::*` | Unchanged |
| `glyphs::tests::*` | Unchanged |
| `headless_tests::*` | Unchanged |
| `input::tests::*` | Key mappings change (tuning freed) |
| `model::tests::*` | May need update (hull → refits) |
| `render::archive::*` | May need update |
| `render::big::*` | Unchanged |
| `render::canvas::*` | Unchanged |
| `render::coach::*` | Tutorial changes |
| `render::descent::*` | Jump changes |
| `render::help::*` | Tutorial changes |
| `render::hits::*` | Key mapping changes |
| `render::radar::*` | Unchanged |
| `render::sonar::*` | BEACON panel changes |
| `render::spark::*` | Unchanged |
| `render::system::*` | SYSTEM tab changes |
| `render::wave::*` | Unchanged |
| `sanitize::tests::*` | Unchanged |
| `terminal::tests::*` | Unchanged |
| `theme::tests::*` | Unchanged |

**Core (hadal-core lib):**

| Test | Notes |
|---|---|
| `content::ids::tests::test_generator_ids` | Unchanged |
| `content::ids::tests::test_hull_ids` | Unchanged (hulls still exist as data) |
| `content::ids::tests::test_log_ids` | Unchanged |
| `content::ids::tests::test_upgrade_ids` | 4 new upgrades |
| `content::ids::tests::test_unknown_id_rejected` | Unchanged |
| `content::ids::tests::test_carrier_bands` | Unchanged (kept as constant) |
| `content::story::tests::*` | Unchanged |
| `content::tables::tests::test_generator_table_exact` | Unchanged |
| `content::tables::tests::test_upgrade_table_exact` | 4 new upgrades |
| `content::tables::tests::test_unlock_met` | New unlock conditions |
| `content::tables::tests::test_unlocks_reference_valid_thresholds` | New unlocks |
| `decimal::tests::*` | Unchanged |
| `engine::tests::test_buy_generator_basic_and_funds` | Unchanged |
| `engine::tests::test_buy_ten_equals_sum_of_singles` | Unchanged |
| `engine::tests::test_buy_upgrade_rules` | 4 new upgrades |
| `engine::tests::test_capacitor_refill_and_manual_threshold` | Unchanged |
| `engine::tests::test_event_buffer_bounded` | Unchanged |
| `engine::tests::test_generator_unit_cost_values` | Unchanged |
| `engine::tests::test_global_and_tier_multipliers` | Unchanged |
| `engine::tests::test_governor_rules` | Unchanged |
| `engine::tests::test_governor_sees_same_tick_production` | Unchanged |
| `engine::tests::test_lifetime_echo_includes_production_and_ping` | Unchanged |
| `engine::tests::test_locked_generators` | Unchanged |
| `engine::tests::test_max_buy_invariant_and_apply` | Unchanged |
| `engine::tests::test_max_buy_zero_is_error` | Unchanged |
| `engine::tests::test_new_engine_basics` | Unchanged |
| `engine::tests::test_peak_tracking_on_ping` | Unchanged |
| `engine::tests::test_purchases_increment_stat` | Unchanged |
| `engine::tests::test_scripted_determinism_and_hash` | Unchanged |
| `engine::tests::test_state_hash_deterministic_and_sensitive` | Unchanged |
| `engine::tests::test_tick_purchase_before_production` | Unchanged |
| `engine::tests::test_view_auto_buy_default_and_toggle` | Unchanged |
| `engine::tests::test_view_descent_thresholds` | Jump changes |
| `engine::tests::test_view_unlock_and_affordability` | New upgrades |
| `offline::tests::test_offline_168h_report_aggregates` | Unchanged |
| `offline::tests::test_offline_30_day_capped_to_base` | Unchanged |
| `offline::tests::test_offline_equals_online_8h` | Unchanged |
| `offline::tests::test_offline_zero_and_clock_skew` | Unchanged |
| `save::tests::test_atomic_write_backup_and_no_temp` | Unchanged |
| `save::tests::test_auto_buy_survives_save_load` | Unchanged |
| `save::tests::test_backup_copy_failure_aborts_and_keeps_current` | Unchanged |
| `save::tests::test_checksum_tamper_detected_and_preserved` | Unchanged |
| `save::tests::test_color_depth_variants_roundtrip` | Unchanged |
| `save::tests::test_config_roundtrip_defaults_and_corrupt` | Unchanged |
| `save::tests::test_corrupt_primary_and_backup_is_typed_without_deleting` | Unchanged |
| `save::tests::test_corrupt_primary_valid_backup_recovers` | Unchanged |
| `save::tests::test_data_dir_resolution_injected` | Unchanged |
| `save::tests::test_engine_state_survives_save_load` | Unchanged |
| `save::tests::test_export_import_roundtrip` | Unchanged |
| `save::tests::test_export_missing_parent_is_typed_with_path` | Unchanged |
| `save::tests::test_future_schema_refused_and_file_unchanged` | Unchanged |
| `save::tests::test_import_bad_checksum_leaves_directory_identical` | Unchanged |
| `save::tests::test_import_into_fresh_dir` | Unchanged |
| `save::tests::test_import_success_backs_up_and_writes` | Unchanged |
| `save::tests::test_load_missing_dir_is_no_save` | Unchanged |
| `save::tests::test_lock_acquire_twice_and_release_on_drop` | Unchanged |
| `save::tests::test_lock_creates_nested_dir_and_rejects_regular_file` | Unchanged |
| `save::tests::test_migration_chain_0_to_1_fixture` | Unchanged (test-only migration) |
| `save::tests::test_migration_chain_ordering` | Unchanged |
| `save::tests::test_migration_missing_step_is_error` | Unchanged |
| `save::tests::test_new_save_writes_schema_v2` | Will change to v3 after M1-J1 |
| `save::tests::test_oversize_rejected` | Unchanged |
| `save::tests::test_save_counter_clobber_guard` | Unchanged |
| `save::tests::test_save_into_fresh_dir_then_load` | Unchanged |
| `save::tests::test_save_load_roundtrip_same_hash` | Unchanged |
| `save::tests::test_unknown_envelope_field_rejected` | Unchanged |
| `save::tests::test_v0_without_migration_is_typed_error` | Unchanged (test-only migration) |
| `state::tests::test_fresh_state_defaults` | Tutorial defaults change |
| `state::tests::test_state_rejects_unknown_fields` | Unchanged |
| `state::tests::test_state_serde_roundtrip` | New fields added |

**Sim (hadal-sim):**

| Test | Notes |
|---|---|
| `tests::empty_hours_yields_empty_result` | Unchanged |
| `tests::profile_parsing` | Unchanged |
| `tests::serializers_emit_profile_rows` | Unchanged |
| `tests::clock_skew_bands_hold` | Unchanged |
| `tests::offline_fresh_credits_full_cap_once` | Unchanged |
| `tests::idle_never_pings_but_uses_passive_only` | Retained (tests idle policy, not a band) |

---

## 4. Cross-Cutting Constraints

### 4.1 Readability ≥ 4.5:1

Every text colour used on every screen touched from M1 must pass WCAG 4.5:1 contrast against its background in every theme (Abyss, HighContrast, AmberCrt, Mono). This includes:
- Power fraction display (amber when < 100%)
- New BEACON panel rows (power)
- New CHAIN panel rows (new upgrades)
- New tabs (REACH, REFITS, LEXICON)
- Fragment banner
- Decoder modal
- Jump confirmation
- Jump advisor
- Holding back notice
- SHORT label

**Test:** `theme::tests::contrast_ratio_commutative`, `theme::tests::contrast_dim_and_body_per_theme`, `theme::tests::contrast_large_numerals_per_theme` must pass. New contrast tests added for any new colours.

### 4.2 Schema v3 design

- **Envelopes:** `hadal-save` marker, schema v3, SHA-256 checksum.
- **Migration:** `v2 → v3` step in `MigrationChain::production()`.
- **v0.3.0 load test:** Fresh v0.3.0 save loads with refund card, Charts kept + refunded, run fresh, tutorial at step 0 or 1.
- **Future schema refused:** `headless_tests::verify_rejects_future_schema` still passes.

### 4.3 Fresh-save snapshots

Every screen change in M1-M4 requires a fresh-save golden snapshot:
- M1: BEACON panel (power), CHAIN panel (new upgrades), tutorial steps 1-5
- M2: Fragment banner, decoder modal, LEXICON tab
- M3: REACH tab, drone/sortie display, gear UI, holding back notice
- M4: JUMP screen (advisor, confirmation), REFITS tab, tutorial steps 6-17

### 4.4 No releases/tags/version bumps/pushes

As per §8 of GAME-DESIGN.md: "No release, tag or version bump until the owner says the game is fun."

### 4.5 One CHANGELOG entry per change

Each milestone's changes documented in CHANGELOG.md with `[UNRELEASED]` header until release.

### 4.6 Deterministic/offline

- No wall clock in core logic.
- No RNG in core logic (seeded from save).
- Offline catch-up matches online tick exactly.
- Online/offline equivalence test must pass.

### 4.7 No new crates

All changes within existing crates: `hadal-core`, `hadal-tui`, `hadal-sim`.

### 4.8 Terminal only

No graphical dependencies. ASCII fallback for all glyphs.

---

## 5. Fresh-Save Play Instructions (M4 Vertical Slice)

After M4 is complete, verify the vertical slice by:

1. **Start fresh:** `cargo run -- --data-dir /tmp/hadal-test-M4`
2. **Step 1:** Press SPACE — capacitor pings, Signal appears.
3. **Step 2:** ↑/↓ to Dish, Enter to buy.
4. **Step 3:** Keep buying Dishes until POWER turns amber (draw reaches 90% of supply).
5. **Step 4:** ↑/↓ to Solar Wing, Enter to buy.
6. **Step 5:** Tab 2 (CHAIN), ↑/↓ to Impedance Match, Enter — first upgrade bought.
7. **Step 6:** Press `c` — fragment arrives, decode it (type length A-F, submit with Enter).
8. **Step 7:** ↑/↓ to Relay Buoy, Enter to buy (unlocks at 10 Dishes).
9. **Step 8:** Reach 3 Phased Arrays (requires 6 Relay Buoys), then press `b` 10 times — build drones.
10. **Step 9:** Press `l` — launch sortie.
11. **Step 10:** Clear sector 1 (10 waypoints).
12. **Step 11:** Press `g` — buy gear (Sensor Booms or Interference Shells).
13. **Step 12:** Reach sector 5 (Fallen Beacon hulk, bank Charts).
14. **Step 13:** Clear sector 10, open JUMP tab, read advisor, Jump.
15. **Step 14:** Buy a refit (e.g., Gain).
16. **Step 15:** Reach sector 10 again, watch split vs best run.
17. **Step 16:** Buy Retention, keep one upgrade at Jump.
18. **Step 17:** Press Enter — acknowledge.
19. **Second Jump:** Repeat steps 8-13 for a second Jump.

**Expected outcome:** Player has completed 2 Jumps, owns refits, has words in Lexicon, and can see all M1-M4 systems working together.

---

## 6. Contradictions Found

v3 vs v2 discrepancies (names only, no mechanical changes):
- **Fuel Cell unlock:** both v2 and v3 say "3 Relay Buoys". Plan uses 3 Relay Buoys.
- **Zero-Point Tap unlock:** v2 says "Abyssal Ear"; v3 says "Interferometer". Plan uses v3 value.
- **Distance formula:** v2 uses `7,912 + 75 × s` meters; v3 uses `0.1 × s` light-years. Plan uses v3 formula.

Internally consistent:
- Run start at sector 1 is clear (§7.1).
- Beacon Nine range is display/story only (§7.1, §8).
- Tuning removed (§4.5), fragment alphabets become fragment alphabet (§6.1).
- Hull tree replaced by refits (§4.5, §10).
- M5–M9 deferred (not in scope).
- M1 does not implement carrier/Reach/jump beyond placeholders/defaults.
- M2 does not implement M3 Reach mechanics.
- M3 does not implement M5 Fallen Beacons/relics/expeditions.
- M4 includes tutorial 1–17 and second Jump; protocols and automation belong to M7.

---

## 7. Summary

- **File written:** `docs/BUILD-PLAN.md`
- **Contradictions:** 3 v3-vs-v2 naming discrepancies (Fuel Cell unlock, Zero-Point Tap unlock, distance formula) — all resolved in plan using v3 values; Fuel Cell and distance fixed
- **Jobs:** M1-J1→M1-J2→M1-J4→M1-J3→M1-J5→M1-J6 (6 jobs), M2-J1 through M2-J4 (4 jobs), M3-J1 through M3-J4 (4 jobs), M4-J1 through M4-J5 (5 jobs) = **19 jobs total** (M1 order: J4 before J3)
- **Baseline tests:** 486 total (hadal 265 + hadal-core lib 211 + hadal-core pacing 1 + hadal-sim 9)
- **Pacing checks:** 18 (owner's baseline).
- **Tests removed:** 8 (3 TUI + 4 core engine + 1 sim)
- **Tests changed:** ~66 (fixtures/expectations across all 4 targets)
- **Tests retained:** ~412
- **Sim bands:** 20 in BANDS array (15 active + 1 idle + 4 offline) + 3 profile-agnostic = 18 checks (owner's baseline)
  - Removed by M1: 10 (hull/descent/depth-dependent)
  - Added by M1: 1 (first upgrade under 3 min; purchase-gap ≤ 180 s kept)
  - Kept: 8 (generators, offline, equivalence, clock skew, purchase gaps)
  - Added by M3: 2 (Drone Bay, First Jump possible)
- **Save fields removed:** 6 (`tuned_band`, `carrier_band`, `carrier_ticks`, `bands_seen`, `tuned_since_change`, `seen_carrier_change`)
- **Save fields replaced:** 5 (`hulls`→`refits`, `depth_m`→`range_m`, `fathoms`→`charts`, `era_fathoms`→`era_charts`, `lifetime_fathoms`→`lifetime_charts`)
- **Save fields new:** 14 (refits, range_m, fragments, strays, Reach_best_sector, drones, drone_count, drift, bank_charts, retention_upgrades, protocol, autos, power_sources, power_unlocked)
- **Schema version:** v2 → v3 (one migration step)
- **Refits:** 12
- **Golden snapshots regenerated:** All affected screens at 80×24, 100×30, 140×40; refund card: `refund_card_80x24`; BEACON power: `beacon_power_80x24`
- **Code/commits written:** None. This is a plan document only.
