# HADAL: game design (version 2)

*A listening station hangs in a trench. Something below is calling, and it sounds like you.*

Version 2 (2026-11-28) replaces the game in docs/DESIGN.md. It keeps the world, the terminal, the engine
(Decimal, saves, offline catch-up, determinism, hadal-sim) and as many names as fit. It replaces the thin
loop (4 generators, 8 upgrades, a hull tree bought out on day 1, a descent every few minutes, one skill
automated in the first hour) with systems that appear one at a time and keep changing what the best play
is. The starting constants were checked with a rough model of the first runs (section 17). Where this
document and docs/DESIGN.md disagree, this document wins; DESIGN.md is rewritten from it as the work lands.

## 1 The pitch

Relay station K-9 hangs on a cable in a deep ocean trench. It is the ninth station of its kind. The other
eight are gone, and nobody wrote down where. Fourteen years ago its last operator, Voss, signed off. The
station's log has one entry since: *"It is still repeating."*

You are Operator 7. KESTREL, the station's half-broken intelligence, wakes the hydrophones. The trench is
emitting a carrier, and the carrier has grammar. You listen, you build, you send probes down the trench
wall, and you learn the carrier's words one at a time. The probes find the wrecks of the stations before
you, each one deeper than the last. When you have learnt enough, you release ballast and K-9 sinks to where
your probes have been: a Descent.

The words assemble into eight transmissions. The last one is a distress call, sent by K-9, from below a
floor that should not exist. You have been answering yourself the whole time.

**The tone is restrained, procedural and eerie.** Short log lines, no jokes, no mascots, no lore dumps.
KESTREL speaks in clipped status lines that get stranger as you go deeper.

## 2 What makes it last

1. **Systems appear one at a time,** each gated by a milestone. A new player sees one key; a player 20 hours
   in still has not seen everything.
2. **There is a skill that never goes away.** Decoding the carrier (section 6) is a short deduction puzzle.
   Automation only ever takes over words you have already solved yourself; new words keep coming deeper.
3. **Every run differs:** KESTREL's mode, protocols, relics, the daily tide and which upgrades you keep each
   change what the best play is.
4. **Coming back always pays.** Time away banks Drift and stray fragments, which only time away makes.
   Nothing decays, nothing expires, there are no streaks.
5. **The deep choices live between runs:** which refits to buy, which upgrades to keep, which protocol to
   try, which relics to wear.
6. **The game shows its own numbers.** Every value can be inspected (section 18.4) with its exact amount and
   where it comes from.
7. **The game plays you back to yourself.** KESTREL's mode and its lines grow out of how you play.
8. **There is an ending,** and an endless mode after it.

## 3 Rules that every system follows

### 3.1 Time

- The game advances only through the engine's fixed tick (10 ticks a second), as today.
- **Real time comes from the shell,** never from the rules. A gap under 60 s is played as normal time. A gap
  of 60 s or more (the game was closed, the computer slept) is time away (section 13).
- **A negative gap counts as 0.** A gap is never larger than the time-away cap. The last-seen time is written
  with every save, so a clock that goes back and forward never pays twice.
- **Time away is played in 1-second steps** for speed; its result must match 0.1-second ticks within 2%.
- **Run time** (for KESTREL's mode, splits and fragments) is game time since the run began. Time away counts
  for the mode and splits; fragments never arrive during time away (strays do, section 6.5).
- **Speed** is 1, except the Deep Cold protocol (×2).

### 3.2 Order of one tick

Every tick does these in this order, so results never depend on code order:

1. Power: supply and draw (section 4.3).
2. Listeners produce Echo, scaled by the power fraction.
3. The pulse capacitor charges; an automatic pulse fires if earned and switched on.
4. The trench (section 7).
5. Fragment timers (section 6).
6. Automation helpers (section 14), then milestone checks (unlocks, achievements, Archive pages).

### 3.3 How bonuses add up

- A **percent bonus** is added to others **of the same source**, then each source multiplies:
  `final = base × (1 + refits%) × (1 + relics%) × (1 + lexicon%) × (1 + achievements%) × (1 + mode%) × (1 + tide%)`.
- **Named multipliers** (Signal Chain upgrades, protocol rewards, transmission rewards) multiply after that.
- A negative percent (a mode's drawback) can bring a source's factor down to 0.1, never below.

### 3.4 Numbers

- Amounts are the engine's `Decimal`. **No amount may be NaN, infinite or negative**, as today.
- **The trench has a back wall:** site 2,000 is the last site, in normal play and in the endless mode.
  Clearing it opens an Archive page and nothing further appears.
- **Rounding on screen:** costs round up, amounts round down; affordability uses exact values (as today).
- **No resource has a cap,** so no growing cost can lock the game. Power is a rate, not a stock.

## 4 The station (one run)

### 4.1 Resources

| Resource | Made by | Used for | Kept at a Descent |
|---|---|---|---|
| Echo | pulses, listeners, fragments | listeners, taps, upgrades, probes | no |
| Power (kW, a rate) | the station's reserve (10 kW), taps | listeners draw it | no |
| Salvage | cleared trench segments | probe gear, expeditions | no |
| Fathoms | wreck chambers, claimed at a Descent | refits | yes |
| Words | solving fragments | the Lexicon bonus, transmissions | yes, forever |
| Alloy | scrapped relics | rerolling relics | yes |
| Drift | time away | multiplies Fathoms at the next Descent | until the Descent |

A run starts with 0 Echo, 10 kW of reserve power, a full capacitor and nothing built.

### 4.2 The pulse

As today: SPACE fires the capacitor when it is full. It pays `max(10, 10 s of current production)` Echo and
takes 25 s to recharge. Pulses fired by hand count for KESTREL's Hands tally (section 9).

### 4.3 Listeners and power

Cost is `base × ratio^owned`. Every listener draws power. **If draw is more than supply, every listener runs
at `supply ÷ draw` of its output.** The station panel shows the fraction, in amber below 100% with the word
SHORT, so colour is never the only sign.

| Key | Listener | Base cost | Ratio | Echo/s | Draw | Unlock |
|---|---|---:|---:|---:|---:|---|
| `h` | Hydrophone | 10 | 1.15 | 0.5 | 1 kW | start |
| `d` | Drifter | 250 | 1.18 | 8 | 4 kW | 10 Hydrophones |
| `m` | Sonar Mast | 20,000 | 1.20 | 120 | 20 kW | 6 Drifters |
| `c` | Tidal Core | 2,500,000 | 1.22 | 2,500 | 120 kW | 5 Sonar Masts |
| `v` | Choir Array | 4e8 | 1.24 | 60,000 | 900 kW | best site ever 15 |
| `e` | Abyssal Ear | 1e11 | 1.26 | 2e6 | 7,000 kW | best site ever 30 |

| Key | Power | Base cost | Ratio | Supply | Unlock |
|---|---|---:|---:|---:|---|
| `t` | Thermal Tap | 15 | 1.17 | +3 kW | the first time draw reaches 90% of supply |
| `T` | Vent Turbine | 3,000 | 1.20 | +40 kW | 3 Drifters |
| `B` | Brine Cell | 1,500,000 | 1.22 | +600 kW | 3 Sonar Masts |
| `P` | Pressure Engine | 2e8 | 1.24 | +8,000 kW | Choir Array unlocked |

**An unlock met once stays unlocked for ever,** so later runs show those rows from the start. Shift with a listener's key buys 10; there is a buy-max key per row (keep today's behaviour). "Buy max" checks
every resource in the cost.

### 4.4 The Signal Chain (upgrades, reset at a Descent)

Keep today's eight (Impedance Match to Full Spectrum, same costs and unlocks) and add:

| Upgrade | Cost | Effect | Unlock |
|---|---:|---|---|
| Load Shedding | 5,000 | Thermal Taps ×2 supply | 20 Thermal Taps |
| Brine Coupling | 5e6 | all power ×2 | 1 Brine Cell |
| Choir Tuning | 2e9 | Choir Arrays ×3 | 1 Choir Array |
| Ear Training | 5e12 | Abyssal Ears ×3 | 1 Abyssal Ear |

The Retention refit keeps chosen upgrades across a Descent (section 10).

### 4.5 What is removed

Tuning (`f`, ×1.5 when matched) is removed: it was one key every 90 s and was automated by the third
Descent. The six carrier bands live on as the decoding alphabet (section 6). The hull tree is replaced by
refits (section 10) and earned automation (section 14). Save migration is in section 20.

## 5 The first minutes

A new game shows only the header (depth and Echo), the capacitor and one line: `SPACE  pulse the
capacitor`. Each system appears when it unlocks, with a one-line card that says what it is and why it
matters. The full tutorial is section 16.

## 6 The carrier: fragments and words

The signature system. It is the skill the player keeps all game.

### 6.1 The alphabet

The carrier has six bands. Each is a glyph and always also a letter, so the game works in ASCII and without
colour: `A ◇`, `B ○`, `C △`, `D □`, `E ▽`, `F ✕`.

### 6.2 A fragment

- While the game is in front (not during time away), a **fragment** arrives every 180 to 480 s of real time,
  picked by the seeded random numbers in the save. The first fragment of a new game arrives during the
  tutorial (section 16, step 6).
- A fragment is one word of the carrier: a string of glyphs. It stays on screen for 120 s, with its timer.
  A missed fragment simply fades; nothing is lost.
- `r` opens the decoder. While the decoder is open the fragment does not expire, and the game keeps running.
- **Decoding:** the player types a guess of the word's length with `A` to `F` (or `1` to `6`), Backspace to
  correct, Enter to submit, Esc to close. Each guess gets feedback: `●` for each glyph in the right place and
  `○` for each right glyph in the wrong place, with the counts also written as numbers. This is the classic
  code-breaking game; repeated glyphs are allowed and scored the standard way (each glyph in the answer
  matches at most one glyph in the guess).
- **Guesses:** the word's length + 3 (+1 or +2 from the Ear for It refit).
- **Reward:** Echo equal to `60 s of production × (guesses left + 1)`, and, if the word was new, it is added
  to the Lexicon with its meaning: `CAFE → RETURN`. Failing all guesses gives nothing and reveals the word,
  which is **not** learnt.

### 6.3 The vocabulary

- The game has 160 words in `content/` (a table: glyph string, meaning, the best site that releases it). The
  strings are fixed, so every player learns the same language.
- **Word length grows with depth:** words released before best site 10 have 3 glyphs; to site 25, 4; to site
  40, 5; deeper, 6. A fragment picks an unknown released word; once at least 10 words are known, 40% of
  fragments are known words instead (they pay the reward but teach nothing).
- **The Lexicon bonus:** each known word gives listeners +0.5% (a percent source, section 3.3).

### 6.4 The Archivist

Earned by winning the Dead Air protocol (section 12). It solves known words when they arrive, for the reward
of 1 guess left. Unknown words always need the player. This is the only automation of decoding.

### 6.5 Strays

Time away banks one stray fragment per 30 min away, at most 6 waiting. Strays never expire. They are solved
from the LEXICON tab like a fragment, with the same rules and rewards, using the production rate at the time
of solving.

### 6.6 Transmissions

Eight transmissions, each a fixed sequence of 4 to 8 words, listed in the LEXICON tab as gaps
(`THIS IS ____ . WE ARE ____ ____`). A transmission is assembled when all its words are known: KESTREL reads
it aloud (an Archive page) and its reward is kept for good. Their words are released at increasing depth, so
the last one needs words from below site 40.

| # | Opens its gaps at | Reward |
|---|---|---|
| 1 | 5 words known | +1 fragment guess for 3-glyph words |
| 2 | best site 10 | Drift made ×2 |
| 3 | best site 15 | Fathoms +10% |
| 4 | best site 20 | +1 keepsake relic slot |
| 5 | best site 25 | fragments arrive 25% more often |
| 6 | best site 30 | the daily tide's bonus ×2 |
| 7 | best site 40 | every listener +20% |
| 8 | best site 45 | the ending (section 15) |

The texts are written in `content/story.rs`. Transmission 8 is K-9's own distress call, in Operator 7's
call sign.

## 7 The trench

### 7.1 Sites and depth

- The Probe Bay opens at 3 Sonar Masts in a run (ever after: at the start of each run, once seen).
- The trench wall below K-9 is divided into **sites**, numbered from 1, each with 10 **segments** fought in
  order. **Segment 10 is a wreck chamber** (×3 pressure). **Every 5th site's chamber is a Wreck** (×6).
- Site `s`, segment `j`: pressure (its "HP") `1,000 × 1.34^(s−1) × (1 + 0.08 × (j−1))`; crush (its damage
  per second) `4 × 1.27^(s−1)`.
- **Depth:** site `s` lies at `7,912 + 75 × s` m, so site 40 is at 10,912 m, near the deepest real trench.
  **Below site 40 the depth readout fails:** it shows `FLOOR NOT FOUND` and KESTREL's estimate, written with
  a `?` (`11,0?? m`). The fiction is that the floor keeps receding. Nothing in the game shows a depth beyond
  11,000 m as a fact.
- **Every run starts at site 1.** Sites are numbered from the top of the trench wall, just below K-9's
  starting depth, and their numbers never change.
- The header's DEPTH is K-9's own depth: 7,912 m at the start, and after each Descent the depth of the
  deepest site cleared so far. It is a record of how far K-9 has come and changes only the display and the
  story: the next run's probes still start at site 1.

### 7.2 Probes and the sortie

- `b` builds a probe: `200 × 1.10^n` Echo, n = probes owned this run.
- `l` launches a **sortie** with every probe at home. A sortie's survey (damage per second) is
  `probes × 5 × surveyMult`; its integrity is `probes × 60 × integrityMult`.
- Once launched, a sortie **relaunches itself** 10 s after it comes home, until the player recalls it
  (`l` again). Probes built during a sortie wait at home and join the next one.
- **Gear** (bought with Salvage, kept until the Descent): Sounding Leads (survey ×1.1 a level) and Pressure
  Shells (integrity ×1.1 a level), each `20 × 1.25^level` Salvage. Keys: `g` then a choice.

### 7.3 A fight

Each tick: the sortie surveys the segment for `survey × dt`. If the segment's pressure reaches 0 it is
cleared, its reward paid, the next segment begins at full pressure and does not crush in this tick; leftover
survey is lost. Otherwise the segment crushes the sortie for `crush × dt`.

**When integrity reaches 0:** half the probes (rounded down) are lost for good; the rest come home damaged
and wait 10 s. The segment keeps the survey it has taken.

### 7.4 Holding back

**After 3 lost sorties on the same segment, KESTREL holds the probes** until a new sortie would be at least
25% stronger than the last that was lost (strength = survey × integrity). The TRENCH tab says so and shows the
strength needed. The player can force a launch (`L`). This stops a run from bleeding probes on a wall it
cannot pass.

### 7.5 Rewards and milestones

- **A cleared segment** pays `5 × 1.25^(s−1)` Salvage × salvageMult.
- **A cleared chamber from site 5 on** banks Fathoms: `round(4 × 1.1^(s−5)) × fathomMult`. Banked Fathoms are
  shown, and claimed at a Descent.
- **A Wreck** drops a relic (section 11) and has a name and a voice (section 7.7).
- **Milestones:** site 5 shows the DESCENT tab with its goal; site 10 makes a Descent possible; sites 15, 20,
  25, 30 and 40 open protocols (section 12).

### 7.6 Expeditions (after best site 12)

When the sortie cannot win, the player can send it back to a cleared site instead (`x`, pick a site). An
expedition costs `10 × site` Salvage, fights 5 segments of that site, pays ×3 Salvage, and has a 25% chance
of a relic of that site's odds if the site is 10 or deeper. Advancing waits while it runs. A lost expedition
comes home like any lost sortie and ends; the Salvage is spent. A Descent during an expedition ends it with
nothing lost but the Salvage.

### 7.7 The Wrecks

The eight stations before K-9 lie in the trench, older ones deeper. Each was named for a seabird, like
KESTREL, and each one's intelligence still answers in its own voice. In order, one every 5th site: K-8
HALYARD, K-7 TERN, K-6 PETREL, K-5 FULMAR, K-4 SKUA, K-3 GANNET, K-2 SHEARWATER, K-1 ALBATROSS. **From site
45 the cycle repeats, and every wreck answers with K-9's call sign.** Each has one line when it appears, one
when it crushes a sortie and one when it falls (`content/story.rs`).

**Grudges:** a wreck that crushes a sortie holds a grudge until it is cleared, in this run or a later one.
While it holds one it has +10% pressure, and when it falls its relic is one tier higher (Impossible stays
Impossible). The TRENCH tab shows which wrecks hold grudges.

## 8 Descent

- **A Descent is possible once site 10 is cleared in this run.** It ends the run.
- **Fathoms claimed** = banked Fathoms × (1 + min(Drift, 1,000) ÷ 1,000). Drift resets at the Descent.
- **Kept:** Fathoms, refits, words and transmissions, Retention's upgrades, active and keepsake relics, Alloy,
  protocols won, achievements, the Archive, totals, settings. K-9 sinks to the depth of the deepest site
  cleared (display only, section 7.1); the next run starts at site 1.
- **Reset:** everything else in the run.
- **The confirmation** lists exactly what resets and what stays, the Fathoms it gives, and, once Retention is
  owned, the upgrades to keep (tick up to Retention's level).
- **The Descent advisor** (DESCENT tab) shows Fathoms a Descent would claim now, Fathoms per minute of this
  run, and the best run's rate. When the rate has fallen for 5 minutes it says `THE DIVE HAS PEAKED`. The
  choice stays the player's.
- **Protocols:** the confirmation offers to begin the next run under a protocol (section 12).

## 9 KESTREL's mode

During a run KESTREL keeps three tallies: **Hands** (pulses fired by hand ÷ 2), **Voice** (fragments solved
× 5) and **Reach** (sites cleared × 5). At 15 minutes of run time the highest becomes the run's mode,
announced in KESTREL's voice. It lasts until the Descent. From 10 minutes the STATION panel shows which way
KESTREL is leaning, so the player can steer it.

| Mode | From | Bonus | Drawback |
|---|---|---|---|
| OPERATOR | Hands | pulse ×5, listeners +20% | fragment reward −25% |
| LINGUIST | Voice | fragment reward +50%, fragments 30% more often | survey −15% |
| SALVAGE | Reach | survey +30%, Salvage +20% | listeners −20% |
| BALANCED | no tally leads the next by 10% | +10% to listeners, survey and Salvage | none |

KESTREL's status lines change with the mode. The first Descent under each mode opens an Archive page and an
achievement. A run that descends before 15 minutes has no mode. The weights are starting values: the
pacing job tunes them so each mode is reachable by its own way of playing.

## 10 Refits (between runs)

Bought with Fathoms. Level `n` costs `base × 1.35^n`.

| Refit | Base | Per level | Opens |
|---|---:|---|---|
| Gain | 5 | listeners +10% | from the start |
| Reactor | 5 | power +10% | from the start |
| Sounding | 5 | survey +10% | from the start |
| Plating | 8 | integrity +10% | from the start |
| Capacitor | 8 | pulse yield +25%, recharge −1 s (at least 10 s) | from the start |
| Retention | 15 | keep 1 more Signal Chain upgrade of your choice (at most 12) | after the first Descent |
| Thrift | 20 | listener, tap and probe costs ×0.97 (at most 20 levels) | after 2 Descents |
| Long Storage | 30 | time away +2 h (8 h at the start, at most 48 h) | after the first time away |
| Ballast Recall | 25 | start each run with +5 Hydrophones and +5 Thermal Taps (at most 10 levels) | after 5 Descents |
| Salvage Rigs | 40 | Salvage +10% | after best site 20 |
| Ear for It | 30 | +1 fragment guess (at most 2 levels) | after 20 words known |
| Relic Racks | 200 | +1 keepsake slot (at most 3) | after the first relic |

An upgrade whose unlock is not met at the start of a run (for example Mast Phasing with no Sonar Masts) is
still kept and applies once its listener exists.

## 11 Relics

- Recovered from wrecks and expeditions: equipment the earlier stations left behind.
- **Tiers** (odds out of 100 at site 5): Corroded 60, Sound 25, Calibrated 10, Anomalous 4, Impossible 1. Every
  5 sites past 5 moves 1 point from Corroded to Anomalous, until Corroded reaches 20.
- A relic has as many bonuses as its tier's rank (Corroded 1 … Impossible 5), all of different kinds:
  listeners, power, pulse, survey, integrity, Salvage, Fathoms, fragment reward. Each bonus is a whole percent
  from the tier's range: Corroded 2–5, Sound 4–8, Calibrated 7–12, Anomalous 10–18, Impossible 15–25.
- **Names** are built from parts and have no effect: "the Calibrated Sounding Lead of Operator Hale".
- **Slots:** 2 active (+1 from the Ingress protocol, +1 at 10 Descents); keepsakes from Relic Racks and
  transmission 4; and a locker of 20. At a Descent every relic left in the locker turns into Alloy, so nothing
  simply vanishes. A relic that arrives at a full locker turns into Alloy at once, and the game says so.
- **Scrap:** Alloy equal to the tier's rank. **Reroll** one bonus: `10 × 2^r` Alloy, r = rerolls already done
  on that relic. A relic can be locked so that "scrap all" skips it.

## 12 Protocols (challenge runs)

| Protocol | Opens at best site | Rule | Won by clearing | Reward |
|---|---|---|---|---|
| Silent Running | 15 | no pulses | site 15 | sorties lose a quarter of their probes, not half |
| Brownout | 20 | all power ×0.4 | site 20 | all power ×1.5 |
| Deep Cold | 25 | speed ×2; Salvage loses 2% a second | site 25 | Salvage ×2 |
| Tidal Lock | 25 | Tidal Cores ×3; Hydrophones and Drifters ×0.33 | site 25 | Tidal Cores ×1.5 |
| Dead Air | 30 | no fragments and no pulses by hand | site 25 | the Archivist (section 6.4) |
| Ingress | 40 | each cleared site takes 1% off every listener, compounding, unless integrity refits are at least site ÷ 4 levels | site 40 | +1 active relic slot |

A protocol can be abandoned at any time; the run goes on without its rule and it is not won.

## 13 Time away

- Time away runs the run at full speed, as today's offline contract, up to the cap (8 h, raised by Long
  Storage), in 1-second steps: listeners, the pulse only if automatic, sorties that were launched, automation.
- **Time away also makes Drift:** 1 a minute (×2 with transmission 2), and banks strays (section 6.5).
- **Never during time away:** fragments, Descents (even with the Ballast Governor), daily tide bonuses.
- On return, the card "BACK ON STATION" lists the time counted, Echo gained, sites cleared, probes lost,
  Drift made and strays waiting.

## 14 Automation (earned, never bought)

| Helper | Earned by | Does |
|---|---|---|
| Power governor | 3 Descents | buys the cheapest power when draw passes 90% of supply |
| Auto-pulse | 5 Descents | fires the capacitor when full (these pulses do not count for Hands) |
| Chain automator | 8 Descents | buys Signal Chain upgrades, cheapest first |
| Listener autobuy | best site 25 | buys the listener with the best output for its cost |
| Archivist | winning Dead Air | solves known words (section 6.4) |
| Ballast governor | 20 Descents | descends when the run reaches a site the player sets |

Each can be switched off in SYSTEM. Every chore is automated only after the player has done it many times by
hand; decoding new words never is.

## 15 The ending and Below the Floor

- Assembling transmission 8 plays the ending: KESTREL reads the whole distress call, Operator 7 recognises
  the call sign, the last Archive page plays, and the credits roll.
- **Below the Floor** then opens: the endless mode. Site pressure grows ×1.36 a site instead of ×1.34, the
  wrecks get new lines, and Fathoms are ×2. Its back wall is also site 2,000.

## 16 The tutorial

The owner's requirement: a tutorial walks the player through the game step by step, through the first
Descent and the second, and explains the reasons, not just the keys.

- **Where:** a coach panel in the middle of the screen, never in the bottom lines. Each step shows one
  action, its key in a box, and one sentence of why. The thing to act on is highlighted on screen.
- **Nothing on screen is unexplained:** a panel appears only when its step (or its unlock card) introduces it.
- **The coach never blocks** keys except Descent before step 13, and a wrong key shows a nudge, not an error.
- **Skip** is always available; **replay** from SYSTEM before the first Descent.
- **Neutral:** the tutorial never changes production, costs or rewards; step 6's fragment is the only
  scheduled event, and it is drawn from the same vocabulary.

| # | The player is asked to | Why (one sentence) | Done when |
|---|---|---|---|
| 1 | press SPACE | Echo is what you spend; the capacitor pays a burst of it. | a pulse fires |
| 2 | press `h` | A hydrophone listens while you do not. | 1 Hydrophone |
| 3 | keep buying Hydrophones until POWER turns amber | Each one adds Echo every second, and each draws 1 kW of the station's 10. | draw reaches 90% of supply |
| 4 | press `t` when POWER turns amber | Listeners slow down when they draw more power than you have. | 1 Thermal Tap |
| 5 | press `u`, then Enter on Impedance Match | Upgrades multiply everything you own. | Impedance Match owned |
| 6 | press `r` and decode the fragment | The carrier is a language; each word you learn is kept for ever. | 1 word known |
| 7 | press `d` | Drifters cost more and produce much more. | 1 Drifter |
| 8 | reach 3 Sonar Masts, then press `b` 10 times | Probes go down the trench wall to find what is calling. | 10 probes |
| 9 | press `l` | A sortie wears down pressure; if pressure crushes it, you lose half the probes. | a sortie launched |
| 10 | clear site 1 | Cleared segments pay Salvage. | site 1 cleared |
| 11 | press `g` and buy gear | Gear makes every probe stronger. | 1 gear level |
| 12 | reach site 5 | Wreck chambers bank Fathoms, which survive a Descent. | site 5 cleared |
| 13 | clear site 10, open DESCENT, read it, descend | A Descent resets the run, keeps Fathoms and words, and K-9 sinks deeper. | 1 Descent |
| 14 | buy a refit | Refits are permanent; this run will be faster. | 1 refit level |
| 15 | reach site 10 again and watch the split | The split shows you are ahead of your best run. | site 10 cleared |
| 16 | buy Retention and keep one upgrade at the Descent | Retention lets you choose what survives. | 2 Descents |
| 17 | press Enter | You know the loop. New systems will explain themselves when they arrive. | acknowledged |

After step 17, each system's first unlock (KESTREL's mode, wrecks, relics, expeditions, protocols,
transmissions, automation, time away) shows a one-time card: what it is, what it does for you, one key.

## 17 Pacing

The constants above are starting values. A rough model (1-second steps, a bot that buys upgrades first, power
when draw passes 90%, probes while they cost under half the cheapest listener, otherwise the listener with the
best output for its cost, and relaunches sorties; no fragments, mode, relics or refits other than a flat
percent) gave for the first run: the Probe Bay at 5.7 min, site 1 at 8.6, site 5 at 19.2, site 10 at 40.0,
site 15 at 101.9, and a wall near site 19 by 5 hours. A second run with +40% from refits reached site 10 at
29.3 min (27% sooner). The model is not the game; the pacing job builds the real bot in hadal-sim and tunes
the constants until these targets hold:

| Moment | Target, in game time, for the active bot |
|---|---|
| First upgrade | under 3 min |
| Probe Bay | 5 to 12 min |
| First Descent possible (site 10) | 30 to 60 min |
| First Descent's Fathoms | enough for at least 4 refit levels |
| Second run to site 10 | at least 20% sooner than the first |
| 10 Descents in a row | the best site rises in at least 7 |
| A good run's length (the advisor's peak) | run 1: 40–70 min; run 5: 60–120; run 10: 90–180; run 30: 3–8 h with time away |
| Something new (a listener, system, protocol, transmission, wreck or word length) | at least every 30 min in the first 3 h, at least every day for the first 14 days |
| Purchase gaps in the first 30 min | at most 180 s |
| Transmission 1 / 4 / 8 | by hour 2 / by day 3 / days 10–20 with daily check-ins |
| Each KESTREL mode | reachable by the profile that plays its way |

hadal-sim's current bands (descents per day, era Fathoms, hulls owned) are replaced by these. Fragment
solving in the bot uses a simple solver with a fixed guess count (the reward for 2 guesses left), so the sim
stays deterministic.

## 18 The screen

### 18.1 Layout (80×24 minimum)

- **Header:** HADAL, K-9's depth, the carrier, and the Echo amount and rate, which are the largest text.
- **Left:** the STATION panel: listeners, power with its fraction, the capacitor, KESTREL's mode or leaning.
- **Right:** the active tab. Tabs appear as they unlock: STATION, CHAIN, TRENCH, DESCENT, REFITS, RELICS,
  PROTOCOLS, LEXICON, ARCHIVE, SYSTEM.
- **One line under the panels:** the next goal, always: `PROBE BAY: 2 of 3 Sonar Masts`. There is always a
  next thing.
- **Bottom line:** the keys that work on this screen, each with its word (`b build probe`).
- A fragment appears as a banner across the top of the right panel with its timer and `r decode`.

### 18.2 Readability

- **Every text colour has at least 4.5:1 contrast** against its background in every theme. Today's Dim
  (#2A4A52, 2.1:1) is for borders and rules only, never for words or numbers.
- One dominant number per zone. Nothing decorative may cover or crowd information; the sonar scope and wreck
  art go where the tab has room and shrink away below 100 columns.
- Colour never carries meaning alone: SHORT, HELD, GRUDGE, READY and every alert also appear as words.

### 18.3 Keys

| Key | Does | Key | Does |
|---|---|---|---|
| SPACE | pulse | `b` | build a probe |
| `h d m c v e` | buy a listener (Shift: 10) | `l` / `L` | launch or recall / force launch |
| `t T B P` | buy power | `g` | gear |
| `u` | Signal Chain | `x` | expedition |
| `r` | decode a fragment | `1`–`9`, `0` | tabs |
| `?` | manual | Ctrl+S, `q` | save, quit |
| `i` | inspect a value | `s` | skip the tutorial |

No key may do two things on one screen; check the final map against `input.rs`. In the decoder, `A`–`F` (either case) and
`1`–`6` type glyphs, so the decoder takes all keys until Esc.

### 18.4 Inspect

`i` then a row shows that value's exact amount and every source that makes it (`listeners: base 36.3M/s ×
Gain +30% × Lexicon +12.5% × …`).

## 19 The look and juice

Terminal art, today's palette and themes (abyss, high-contrast, amber-crt, mono).

- **Sonar scope** (TRENCH tab): the trench wall in profile, the probe front as a moving bright dot, cleared
  sites as ticks with their depth, the current wreck's outline when one is near.
- **The eight wrecks** each have a small block-character silhouette (about 24×8), different shapes, with an
  ASCII fallback.
- **Juice:** a pulse sends a ring across the scope and rolls the Echo number; a bought listener flashes its
  row; a decoded glyph flips in place; a cleared site ticks the depth gauge; a wreck's line appears in its own
  frame; a Descent plays a 3-second scene, skippable: the cable pays out, the depth counter rolls, and K-9
  settles. Reduced motion shows a single frame for each.
- KESTREL's lines get stranger with depth: from site 40, some status lines have a glyph where a letter should
  be.

## 20 Saves

- Bump the schema version. Every new field has a default and a tested migration.
- **From v0.3.0:** keep Fathoms, plus a refund of every Fathom spent on hulls; keep lifetime stats,
  achievements that still exist, Archive logs; drop the run (start a fresh one) and tuning fields. The
  tutorial is complete if the save had a Descent, otherwise it starts at step 1. K-9's depth starts at
  7,912 m. The game shows a one-time card: "K-9 has been refitted. Your Fathoms were kept and hulls refunded."
- The seeded random numbers (fragments, relics, tides) live in the save, so a run is reproducible.

## 21 Edge cases

- **A fragment while a modal is open** (descent confirmation, manual, offline card) waits until it closes.
  Its 120 s start then.
- **Two fragments never overlap;** a new one is not scheduled until the current one is solved, failed or gone.
- **The tutorial's fragment** (step 6) is a 3-glyph word; if the player fails it, a new one comes after 30 s,
  and the step completes on the first word learnt.
- **Decoder input:** a guess shorter than the word cannot be submitted; Enter on it shows the length needed.
- **Power:** with no listeners, draw is 0 and the fraction is 100%. A Descent resets taps with listeners.
- **Probes:** building during a sortie never adds to it. A Descent during a sortie ends it with no loss.
- **Recall:** recalling a sortie mid-segment brings every probe home unhurt; the segment keeps its survey.
- **Holding back** counts losses per segment and clears when the segment is cleared or the run ends.
- **The depth readout** never shows a number above 11,000 m as a fact; the sim checks it.
- **Relic odds** never go negative: Corroded stops at 20.
- **Ballast governor** never descends during time away or during an expedition.
- **Daily tide:** the day number comes from the shell (UTC), never from the rules. Accepting a tide is a
  choice; its bonus lasts to the end of the UTC day; missing days costs nothing. Twelve tides, such as
  Spring Tide (listeners +25%), Neap (power +25%), Upwelling (Salvage +25%), Clear Water (fragments twice as
  often), Slack Water (survey +25%).
- **Achievements:** 40, each listeners +1%, half hidden until earned, every condition checkable from the save
  (for example: decode a word in one guess; clear site 10 with no Vent Turbines; descend under every mode;
  beat a wreck that holds a grudge; solve 6 strays in a row).
- **The Archive:** about 30 pages: Voss's logs, KESTREL's boot lines, the wrecks' last logs and the eight
  transmissions, each opened by a milestone.
- **Huge numbers:** the scope, gauges and counts scale by logarithm and caps, so site 2 and site 1,900 both
  draw a sensible picture.

## 22 Build order

Each milestone is a set of jobs; each ends with an owner playtest from a fresh save. Content (words, wreck
lines, Archive pages) is written as part of the milestone that first shows it.

| Milestone | Contents | Done when |
|---|---|---|
| M1 Station | power and taps, listener draw, the new Signal Chain rows, tuning removed, the v0.3.0 migration | sim: first upgrade under 3 min, purchase gaps ≤ 180 s; an old save loads with the refund card |
| M2 Carrier | fragments, decoder, 40 words, Lexicon bonus, strays | tests for scoring with repeated glyphs; sim solver deterministic |
| M3 Trench | Probe Bay, probes, sorties, segments, Salvage, gear, holding back, depth rules, scope | sim: Probe Bay 5–12 min, site 10 at 30–60 min |
| M4 Descent | new Descent, banked Fathoms, Drift, refits, Retention choice, advisor, splits, tutorial steps 1–17 | **the new vertical slice: the owner plays the first run and the second Descent** |
| M5 Wrecks | eight wrecks with lines and art, relics, Alloy, grudges, expeditions | sim: 10 Descents raise the best site in ≥ 7 |
| M6 Rhythm | KESTREL's modes, daily tide, unlock cards, inspect | each mode reachable by its profile |
| M7 Protocols | six protocols, earned automation | each protocol winnable by the sim |
| M8 The story | 160 words, eight transmissions, 40 achievements, 30 Archive pages, the ending, Below the Floor | sim: transmission 8 in days 10–20 |
| M9 Finish | the look and juice pass, themes, reduced motion, packaging | the owner's verdict |

No release, tag or version bump until the owner says the game is fun.
