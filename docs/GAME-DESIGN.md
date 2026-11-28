# BEACON NINE: game design (version 3)

*A relay beacon at the edge of charted space. Something beyond the edge is calling, and it sounds like you.*

Version 3 (2026-11-28) moves version 2 from the deep sea to deep space at the owner's request. Every rule,
formula and constant is unchanged from version 2; only names, the fiction, the keys and the look changed.
It replaces the game in docs/DESIGN.md and keeps the terminal and the engine (Decimal, saves, offline
catch-up, determinism, hadal-sim). The working title is BEACON NINE; the repository and crate names stay
`hadal` until the owner decides. The starting constants were checked with a rough model of the first runs
(section 17). Where this document and docs/DESIGN.md disagree, this document wins; DESIGN.md is rewritten
from it as the work lands.

## 1 The pitch

Beacon Nine is a relay station at the edge of charted space, the last light before the dark. It is the
ninth beacon of its kind. The other eight went out one by one, and the records of where they went were
never filed. Fourteen years ago its last operator, Voss, signed off. The log has one entry since: *"It is
still repeating."*

You are Operator 7. LANTERN, the beacon's half-broken intelligence, wakes the dishes. From past the edge of
the chart comes a carrier, and the carrier has grammar. You listen, you build, you send drones out into
the Reach, the uncharted field beyond the beacon, and you learn the carrier's words one at a time. Out
there your drones find derelict ships, and the dead hulls of the eight beacons before you. When you have
learnt enough, you fold the beacon and jump it outward: a Jump. Wherever you arrive, the same eight fallen
beacons are waiting at the same distances, which is impossible. LANTERN says so, once, and then stops
mentioning it.

The words assemble into eight transmissions. The last one is a distress call, sent by Beacon Nine, from
beyond the edge of the chart. You have been answering yourself the whole time.

**The tone is restrained, procedural and eerie,** in the tradition of a starship's night watch: duty logs,
status lines, a crew of one. No jokes, no mascots, no lore dumps. LANTERN speaks in clipped status lines
that get stranger the farther out you go. All names are original; nothing is borrowed from any existing
franchise.

## 2 What makes it last

1. **Systems appear one at a time,** each gated by a milestone. A new player sees one key; a player 20 hours
   in still has not seen everything.
2. **There is a skill that never goes away.** Decoding the carrier (section 6) is a short deduction puzzle.
   Automation only ever takes over words you have already solved yourself; new words keep coming farther out.
3. **Every run differs:** LANTERN's mode, protocols, relics, the daily space weather and which upgrades you keep each
   change what the best play is.
4. **Coming back always pays.** Time away banks Drift and stray fragments, which only time away makes.
   Nothing decays, nothing expires, there are no streaks.
5. **The deep choices live between runs:** which refits to buy, which upgrades to keep, which protocol to
   try, which relics to wear.
6. **The game shows its own numbers.** Every value can be inspected (section 18.4) with its exact amount and
   where it comes from.
7. **The game plays you back to yourself.** LANTERN's mode and its lines grow out of how you play.
8. **There is an ending,** and an endless mode after it.

## 3 Rules that every system follows

### 3.1 Time

- The game advances only through the engine's fixed tick (10 ticks a second), as today.
- **Real time comes from the shell,** never from the rules. A gap under 60 s is played as normal time. A gap
  of 60 s or more (the game was closed, the computer slept) is time away (section 13).
- **A negative gap counts as 0.** A gap is never larger than the time-away cap. The last-seen time is written
  with every save, so a clock that goes back and forward never pays twice.
- **Time away is played in 1-second steps** for speed; its result must match 0.1-second ticks within 2%.
- **Run time** (for LANTERN's mode, splits and fragments) is game time since the run began. Time away counts
  for the mode and splits; fragments never arrive during time away (strays do, section 6.5).
- **Speed** is 1, except the Deep Cold protocol (×2).

### 3.2 Order of one tick

Every tick does these in this order, so results never depend on code order:

1. Power: supply and draw (section 4.3).
2. Listeners produce Signal, scaled by the power fraction.
3. The ping capacitor charges; an automatic ping fires if earned and switched on.
4. The Reach (section 7).
5. Fragment timers (section 6).
6. Automation helpers (section 14), then milestone checks (unlocks, achievements, Archive pages).

### 3.3 How bonuses add up

- A **percent bonus** is added to others **of the same source**, then each source multiplies:
  `final = base × (1 + refits%) × (1 + relics%) × (1 + lexicon%) × (1 + achievements%) × (1 + mode%) × (1 + space weather%)`.
- **Named multipliers** (Signal Chain upgrades, protocol rewards, transmission rewards) multiply after that.
- A negative percent (a mode's drawback) can bring a source's factor down to 0.1, never below.

### 3.4 Numbers

- Amounts are the engine's `Decimal`. **No amount may be NaN, infinite or negative**, as today.
- **The Reach has a back wall:** sector 2,000 is the last sector, in normal play and in the endless mode.
  Clearing it opens an Archive page and nothing further appears.
- **Rounding on screen:** costs round up, amounts round down; affordability uses exact values (as today).
- **No resource has a cap,** so no growing cost can lock the game. Power is a rate, not a stock.

## 4 The beacon (one run)

### 4.1 Resources

| Resource | Made by | Used for | Kept at a Jump |
|---|---|---|---|
| Signal | pings, listeners, fragments | listeners, taps, upgrades, drones | no |
| Power (kW, a rate) | the beacon's reserve (10 kW), taps | listeners draw it | no |
| Salvage | cleared Reach waypoints | drone gear, expeditions | no |
| Charts | derelict hulks, claimed at a Jump | refits | yes |
| Words | solving fragments | the Lexicon bonus, transmissions | yes, forever |
| Alloy | scrapped relics | rerolling relics | yes |
| Drift | time away | multiplies Charts at the next Jump | until the Jump |

A run starts with 0 Signal, 10 kW of reserve power, a full capacitor and nothing built.

### 4.2 The ping

As today: SPACE fires the capacitor when it is full. It pays `max(10, 10 s of current production)` Signal and
takes 25 s to recharge. Pings fired by hand count for LANTERN's Hands tally (section 9).

### 4.3 Listeners and power

Cost is `base × ratio^owned`. Every listener draws power. **If draw is more than supply, every listener runs
at `supply ÷ draw` of its output.** The BEACON panel shows the fraction, in amber below 100% with the word
SHORT, so colour is never the only sign.

| Listener | Base cost | Ratio | Signal/s | Draw | Unlock |
|---|---:|---:|---:|---:|---|
| Dish | 10 | 1.15 | 0.5 | 1 kW | start |
| Relay Buoy | 250 | 1.18 | 8 | 4 kW | 10 Dishes |
| Phased Array | 20,000 | 1.20 | 120 | 20 kW | 6 Relay Buoys |
| Deep-Field Antenna | 2,500,000 | 1.22 | 2,500 | 120 kW | 5 Phased Arrays |
| Interferometer | 4e8 | 1.24 | 60,000 | 900 kW | best sector ever 15 |
| Horizon Array | 1e11 | 1.26 | 2e6 | 7,000 kW | best sector ever 30 |

| Power | Base cost | Ratio | Supply | Unlock |
|---|---:|---:|---:|---|
| Solar Wing | 15 | 1.17 | +3 kW | the first time draw reaches 90% of supply |
| Fuel Cell | 3,000 | 1.20 | +40 kW | 3 Relay Buoys |
| Fusion Torus | 1,500,000 | 1.22 | +600 kW | 3 Phased Arrays |
| Zero-Point Tap | 2e8 | 1.24 | +8,000 kW | Interferometer unlocked |

**An unlock met once stays unlocked for ever,** so later runs show those rows from the start. Rows are bought by moving the cursor to them (↑ ↓) and pressing Enter (1), `+` (10) or `*` (as many as
can be afforded); section 18.3. "Buy max" checks
every resource in the cost.

### 4.4 The Signal Chain (upgrades, reset at a Jump)

Keep today's eight (Impedance Match to Full Spectrum, same costs and unlocks) and add:

| Upgrade | Cost | Effect | Unlock |
|---|---:|---|---|
| Load Shedding | 5,000 | Solar Wings ×2 supply | 20 Solar Wings |
| Torus Coupling | 5e6 | all power ×2 | 1 Fusion Torus |
| Baseline Tuning | 2e9 | Interferometers ×3 | 1 Interferometer |
| Horizon Lock | 5e12 | Horizon Arrays ×3 | 1 Horizon Array |

The Retention refit keeps chosen upgrades across a Jump (section 10).

### 4.5 What is removed

Tuning (`f`, ×1.5 when matched) is removed: it was one key every 90 s and was automated by the third
Jump. The six carrier bands live on as the decoding alphabet (section 6). The hull tree is replaced by
refits (section 10) and earned automation (section 14). Save migration is in section 20.

## 5 The first minutes

A new game shows only the header (range and Signal), the capacitor and one line: `SPACE  ping the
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
- `c` opens the decoder. While the decoder is open the fragment does not expire, and the game keeps running.
- **Decoding:** the player types a guess of the word's length with `A` to `F` (or `1` to `6`), Backspace to
  correct, Enter to submit, Esc to close. Each guess gets feedback: `●` for each glyph in the right place and
  `○` for each right glyph in the wrong place, with the counts also written as numbers. This is the classic
  code-breaking game; repeated glyphs are allowed and scored the standard way (each glyph in the answer
  matches at most one glyph in the guess).
- **Guesses:** the word's length + 3 (+1 or +2 from the Ear for It refit).
- **Reward:** Signal equal to `60 s of production × (guesses left + 1)`, and, if the word was new, it is added
  to the Lexicon with its meaning: `CAFE → RETURN`. Failing all guesses gives nothing and reveals the word,
  which is **not** learnt.

### 6.3 The vocabulary

- The game has 160 words in `content/` (a table: glyph string, meaning, the best sector that releases it). The
  strings are fixed, so every player learns the same language.
- **Word length grows with distance:** words released before best sector 10 have 3 glyphs; to sector 25, 4; to sector
  40, 5; farther, 6. A fragment picks an unknown released word; once at least 10 words are known, 40% of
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
(`THIS IS ____ . WE ARE ____ ____`). A transmission is assembled when all its words are known: LANTERN reads
it aloud (an Archive page) and its reward is kept for good. Their words are released at increasing distance, so
the last one needs words from beyond sector 40.

| # | Opens its gaps at | Reward |
|---|---|---|
| 1 | 5 words known | +1 fragment guess for 3-glyph words |
| 2 | best sector 10 | Drift made ×2 |
| 3 | best sector 15 | Charts +10% |
| 4 | best sector 20 | +1 keepsake relic slot |
| 5 | best sector 25 | fragments arrive 25% more often |
| 6 | best sector 30 | the daily space weather's bonus ×2 |
| 7 | best sector 40 | every listener +20% |
| 8 | best sector 45 | the ending (section 15) |

The texts are written in `content/story.rs`. Transmission 8 is Beacon Nine's own distress call, in Operator 7's
call sign.

## 7 The Reach

### 7.1 Sectors and distance

- The Drone Bay opens at 3 Phased Arrays in a run (ever after: at the start of each run, once seen).
- **The Reach** is the uncharted field beyond the beacon, divided into **sectors** counted outward from
  wherever the beacon is, numbered from 1, each with 10 **waypoints** fought in order. **Waypoint 10 is a
  derelict hulk** (×3 interference). **Every 5th sector's hulk is a Fallen Beacon** (×6).
- Sector `s`, waypoint `j`: interference (its "HP") `1,000 × 1.34^(s−1) × (1 + 0.08 × (j−1))`; radiation (its
  damage per second) `4 × 1.27^(s−1)`.
- **Every run starts at sector 1.** A Jump moves the beacon outward, and the sectors are counted again from
  its new position, so sector 1 is always the next one out. The fiction is that the Reach looks the same
  from wherever you stand.
- **Distance:** sector `s` lies `0.1 × s` light-years from the beacon, so sector 40 is 4.0 light-years out.
  **Beyond sector 40 the position fix fails:** the readout shows `FIX LOST` and LANTERN's estimate, written
  with a `?` (`4.?? ly`), because the stars behind the drones no longer match any chart. Nothing in the
  game shows a position beyond sector 40 as a fact.
- **The header's RANGE** is how far Beacon Nine has jumped in total: the sum, over every Jump, of the
  distance of the farthest sector cleared in that run. It is a record and changes only the display and the
  story.

### 7.2 Drones and the sortie

- `b` builds a drone: `200 × 1.10^n` Signal, n = drones owned this run.
- `l` launches a **sortie** with every drone at home. A sortie's survey (damage per second) is
  `drones × 5 × surveyMult`; its shielding is `drones × 60 × shieldMult`.
- Once launched, a sortie **relaunches itself** 10 s after it comes home, until the player recalls it
  (`l` again). Drones built during a sortie wait at home and join the next one.
- **Gear** (bought with Salvage, kept until the Jump): Sensor Booms (survey ×1.1 a level) and Interference
  Shells (shielding ×1.1 a level), each `20 × 1.25^level` Salvage. Keys: `g` then a choice.

### 7.3 A fight

Each tick: the sortie surveys the waypoint for `survey × dt`. If the waypoint's interference reaches 0 it is
cleared, its reward paid, the next waypoint begins at full interference and does not radiation in this tick; leftover
survey is lost. Otherwise the waypoint irradiates the sortie for `radiation × dt`.

**When shielding reaches 0:** half the drones (rounded down) are lost for good; the rest come home damaged
and wait 10 s. The waypoint keeps the survey it has taken.

### 7.4 Holding back

**After 3 lost sorties on the same waypoint, LANTERN holds the drones** until a new sortie would be at least
25% stronger than the last that was lost (strength = survey × shielding). The REACH tab says so and shows the
strength needed. The player can force a launch (`L`). This stops a run from bleeding drones on a wall it
cannot pass.

### 7.5 Rewards and milestones

- **A cleared waypoint** pays `5 × 1.25^(s−1)` Salvage × salvageMult.
- **A cleared hulk from sector 5 on** banks Charts: `round(4 × 1.1^(s−5)) × chartMult`. Banked Charts are
  shown, and claimed at a Jump.
- **A Fallen Beacon** drops a relic (section 11) and has a name and a voice (section 7.7).
- **Milestones:** sector 5 shows the JUMP tab with its goal; sector 10 makes a Jump possible; sectors 15, 20,
  25, 30 and 40 open protocols (section 12).

### 7.6 Expeditions (after best sector 12)

When the sortie cannot win, the player can send it back to a cleared sector instead (`x`, pick a sector). An
expedition costs `10 × sector` Salvage, fights 5 waypoints of that sector, pays ×3 Salvage, and has a 25% chance
of a relic of that sector's odds if the sector is 10 or farther. Advancing waits while it runs. A lost expedition
comes home like any lost sortie and ends; the Salvage is spent. A Jump during an expedition ends it with
nothing lost but the Salvage.

### 7.7 The Fallen Beacons

The eight beacons before Beacon Nine lie out in the Reach, older ones farther out. Each beacon's
intelligence was named for a star, as LANTERN was named for a light, and each one still answers in its own
voice. In order, one every 5th sector: Beacon Eight VEGA, Beacon Seven ALTAIR, Beacon Six DENEB, Beacon Five
RIGEL, Beacon Four MIRA, Beacon Three CASTOR, Beacon Two POLLUX, Beacon One SPICA. **From sector 45 the cycle
repeats, and every fallen beacon answers with Beacon Nine's call sign.** Each has one line when it appears,
one when it irradiates a sortie and one when it falls (`content/story.rs`).

**Grudges:** a fallen beacon that irradiates a sortie holds a grudge until it is cleared, in this run or a later one.
While it holds one it has +10% interference, and when it falls its relic is one tier higher (Impossible stays
Impossible). The REACH tab shows which fallen beacons hold grudges.

## 8 Jump

- **A Jump is possible once sector 10 is cleared in this run.** It ends the run.
- **Charts claimed** = banked Charts × (1 + min(Drift, 1,000) ÷ 1,000). Drift resets at the Jump.
- **Kept:** Charts, refits, words and transmissions, Retention's upgrades, active and keepsake relics, Alloy,
  protocols won, achievements, the Archive, totals, settings. The beacon jumps outward and RANGE grows (section 7.1); the next run starts at sector 1.
- **Reset:** everything else in the run.
- **The confirmation** lists exactly what resets and what stays, the Charts it gives, and, once Retention is
  owned, the upgrades to keep (tick up to Retention's level).
- **The Jump advisor** (JUMP tab) shows Charts a Jump would claim now, Charts per minute of this
  run, and the best run's rate. When the rate has fallen for 5 minutes it says `THE DIVE HAS PEAKED`. The
  choice stays the player's.
- **Protocols:** the confirmation offers to begin the next run under a protocol (section 12).

## 9 LANTERN's mode

During a run LANTERN keeps three tallies: **Hands** (pings fired by hand ÷ 2), **Voice** (fragments solved
× 5) and **Reach** (sectors cleared × 5). At 15 minutes of run time the highest becomes the run's mode,
announced in LANTERN's voice. It lasts until the Jump. From 10 minutes the BEACON panel shows which way
LANTERN is leaning, so the player can steer it.

| Mode | From | Bonus | Drawback |
|---|---|---|---|
| OPERATOR | Hands | ping ×5, listeners +20% | fragment reward −25% |
| LINGUIST | Voice | fragment reward +50%, fragments 30% more often | survey −15% |
| SALVAGE | Reach | survey +30%, Salvage +20% | listeners −20% |
| BALANCED | no tally leads the next by 10% | +10% to listeners, survey and Salvage | none |

LANTERN's status lines change with the mode. The first Jump under each mode opens an Archive page and an
achievement. A run that jumps before 15 minutes has no mode. The weights are starting values: the
pacing job tunes them so each mode is reachable by its own way of playing.

## 10 Refits (between runs)

Bought with Charts. Level `n` costs `base × 1.35^n`.

| Refit | Base | Per level | Opens |
|---|---:|---|---|
| Gain | 5 | listeners +10% | from the start |
| Reactor | 5 | power +10% | from the start |
| Sensors | 5 | survey +10% | from the start |
| Shielding | 8 | shielding +10% | from the start |
| Capacitor | 8 | ping yield +25%, recharge −1 s (at least 10 s) | from the start |
| Retention | 15 | keep 1 more Signal Chain upgrade of your choice (at most 12) | after the first Jump |
| Thrift | 20 | listener, tap and drone costs ×0.97 (at most 20 levels) | after 2 Jumps |
| Long Storage | 30 | time away +2 h (8 h at the start, at most 48 h) | after the first time away |
| Cold Start Kit | 25 | start each run with +5 Dishes and +5 Solar Wings (at most 10 levels) | after 5 Jumps |
| Tractor Rigs | 40 | Salvage +10% | after best sector 20 |
| Ear for It | 30 | +1 fragment guess (at most 2 levels) | after 20 words known |
| Cargo Racks | 200 | +1 keepsake slot (at most 3) | after the first relic |

An upgrade whose unlock is not met at the start of a run (for example Array Phasing with no Phased Arrays) is
still kept and applies once its listener exists.

## 11 Relics

- Recovered from fallen beacons and expeditions: equipment the earlier beacons and lost ships left behind.
- **Tiers** (odds out of 100 at sector 5): Corroded 60, Sound 25, Calibrated 10, Anomalous 4, Impossible 1. Every
  5 sectors past 5 moves 1 point from Corroded to Anomalous, until Corroded reaches 20.
- A relic has as many bonuses as its tier's rank (Corroded 1 … Impossible 5), all of different kinds:
  listeners, power, ping, survey, shielding, Salvage, Charts, fragment reward. Each bonus is a whole percent
  from the tier's range: Corroded 2–5, Sound 4–8, Calibrated 7–12, Anomalous 10–18, Impossible 15–25.
- **Names** are built from parts and have no effect: "the Calibrated Sounding Lead of Operator Hale".
- **Slots:** 2 active (+1 from the Hull Breach protocol, +1 at 10 Jumps); keepsakes from Cargo Racks and
  transmission 4; and a locker of 20. At a Jump every relic left in the locker turns into Alloy, so nothing
  simply vanishes. A relic that arrives at a full locker turns into Alloy at once, and the game says so.
- **Scrap:** Alloy equal to the tier's rank. **Reroll** one bonus: `10 × 2^r` Alloy, r = rerolls already done
  on that relic. A relic can be locked so that "scrap all" skips it.

## 12 Protocols (challenge runs)

| Protocol | Opens at best sector | Rule | Won by clearing | Reward |
|---|---|---|---|---|
| Silent Running | 15 | no pings | sector 15 | sorties lose a quarter of their drones, not half |
| Brownout | 20 | all power ×0.4 | sector 20 | all power ×1.5 |
| Deep Cold | 25 | speed ×2; Salvage loses 2% a second | sector 25 | Salvage ×2 |
| Phase Lock | 25 | Deep-Field Antennas ×3; Dishes and Relay Buoys ×0.33 | sector 25 | Deep-Field Antennas ×1.5 |
| Dead Air | 30 | no fragments and no pings by hand | sector 25 | the Archivist (section 6.4) |
| Hull Breach | 40 | each cleared sector takes 1% off every listener, compounding, unless shielding refits are at least sector ÷ 4 levels | sector 40 | +1 active relic slot |

A protocol can be abandoned at any time; the run goes on without its rule and it is not won.

## 13 Time away

- Time away runs the run at full speed, as today's offline contract, up to the cap (8 h, raised by Long
  Storage), in 1-second steps: listeners, the ping only if automatic, sorties that were launched, automation.
- **Time away also makes Drift:** 1 a minute (×2 with transmission 2), and banks strays (section 6.5).
- **Never during time away:** fragments, Jumps (even with the Jump governor), daily space weather bonuses.
- On return, the card "BACK ON WATCH" lists the time counted, Signal gained, sectors cleared, drones lost,
  Drift made and strays waiting.

## 14 Automation (earned, never bought)

| Helper | Earned by | Does |
|---|---|---|
| Power governor | 3 Jumps | buys the cheapest power when draw passes 90% of supply |
| Auto-ping | 5 Jumps | fires the capacitor when full (these pings do not count for Hands) |
| Chain automator | 8 Jumps | buys Signal Chain upgrades, cheapest first |
| Listener autobuy | best sector 25 | buys the listener with the best output for its cost |
| Archivist | winning Dead Air | solves known words (section 6.4) |
| Jump governor | 20 Jumps | jumps when the run reaches a sector the player sets |

Each can be switched off in SYSTEM. Every chore is automated only after the player has done it many times by
hand; decoding new words never is.

## 15 The ending and Beyond the Chart

- Assembling transmission 8 plays the ending: LANTERN reads the whole distress call, Operator 7 recognises
  the call sign, the last Archive page plays, and the credits roll.
- **Beyond the Chart** then opens: the endless mode. Sector interference grows ×1.36 a sector instead of ×1.34, the
  fallen beacons get new lines, and Charts are ×2. Its back wall is also sector 2,000.

## 16 The tutorial

The owner's requirement: a tutorial walks the player through the game step by step, through the first
Jump and the second, and explains the reasons, not just the keys.

- **Where:** a coach panel in the middle of the screen, never in the bottom lines. Each step shows one
  action, its key in a box, and one sentence of why. The thing to act on is highlighted on screen.
- **Nothing on screen is unexplained:** a panel appears only when its step (or its unlock card) introduces it.
- **The coach never blocks** keys except Jump before step 13, and a wrong key shows a nudge, not an error.
- **Skip** is always available; **replay** from SYSTEM before the first Jump.
- **Neutral:** the tutorial never changes production, costs or rewards; step 6's fragment is the only
  scheduled event, and it is drawn from the same vocabulary.

| # | The player is asked to | Why (one sentence) | Done when |
|---|---|---|---|
| 1 | press SPACE | Signal is what you spend; the capacitor pays a burst of it. | a ping fires |
| 2 | choose Dish and press Enter | A dish listens while you do not. | 1 Dish |
| 3 | keep buying Dishes until POWER turns amber | Each one adds Signal every second, and each draws 1 kW of the beacon's 10. | draw reaches 90% of supply |
| 4 | choose Solar Wing and press Enter | Listeners slow down when they draw more power than you have. | 1 Solar Wing |
| 5 | open CHAIN, choose Impedance Match, press Enter | Upgrades multiply everything you own. | Impedance Match owned |
| 6 | press `c` and decode the fragment | The carrier is a language; each word you learn is kept for ever. | 1 word known |
| 7 | buy a Relay Buoy | Relay Buoys cost more and produce much more. | 1 Relay Buoy |
| 8 | reach 3 Phased Arrays, then press `b` 10 times | Drones fly out into the Reach to find what is calling. | 10 drones |
| 9 | press `l` | A sortie wears down interference; if interference irradiates it, you lose half the drones. | a sortie launched |
| 10 | clear sector 1 | Cleared waypoints pay Salvage. | sector 1 cleared |
| 11 | press `g` and buy gear | Gear makes every drone stronger. | 1 gear level |
| 12 | reach sector 5 | Fallen Beacon hulks bank Charts, which survive a Jump. | sector 5 cleared |
| 13 | clear sector 10, open JUMP, read it, jump | A Jump resets the run, keeps Charts and words, and moves the beacon outward. | 1 Jump |
| 14 | buy a refit | Refits are permanent; this run will be faster. | 1 refit level |
| 15 | reach sector 10 again and watch the split | The split shows you are ahead of your best run. | sector 10 cleared |
| 16 | buy Retention and keep one upgrade at the Jump | Retention lets you choose what survives. | 2 Jumps |
| 17 | press Enter | You know the loop. New systems will explain themselves when they arrive. | acknowledged |

After step 17, each system's first unlock (LANTERN's mode, fallen beacons, relics, expeditions, protocols,
transmissions, automation, time away) shows a one-time card: what it is, what it does for you, one key.

## 17 Pacing

The constants above are starting values. A rough model (1-second steps, a bot that buys upgrades first, power
when draw passes 90%, drones while they cost under half the cheapest listener, otherwise the listener with the
best output for its cost, and relaunches sorties; no fragments, mode, relics or refits other than a flat
percent) gave for the first run: the Drone Bay at 5.7 min, sector 1 at 8.6, sector 5 at 19.2, sector 10 at 40.0,
sector 15 at 101.9, and a wall near sector 19 by 5 hours. A second run with +40% from refits reached sector 10 at
29.3 min (27% sooner). The model is not the game; the pacing job builds the real bot in hadal-sim and tunes
the constants until these targets hold:

| Moment | Target, in game time, for the active bot |
|---|---|
| First upgrade | under 3 min |
| Drone Bay | 5 to 12 min |
| First Jump possible (sector 10) | 30 to 60 min |
| First Jump's Charts | enough for at least 4 refit levels |
| Second run to sector 10 | at least 20% sooner than the first |
| 10 Jumps in a row | the best sector rises in at least 7 |
| A good run's length (the advisor's peak) | run 1: 40–70 min; run 5: 60–120; run 10: 90–180; run 30: 3–8 h with time away |
| Something new (a listener, system, protocol, transmission, fallen beacon or word length) | at least every 30 min in the first 3 h, at least every day for the first 14 days |
| Purchase gaps in the first 30 min | at most 180 s |
| Transmission 1 / 4 / 8 | by hour 2 / by day 3 / days 10–20 with daily check-ins |
| Each LANTERN mode | reachable by the profile that plays its way |

hadal-sim's current bands (descents per day, era Charts, hulls owned) are replaced by these. Fragment
solving in the bot uses a simple solver with a fixed guess count (the reward for 2 guesses left), so the sim
stays deterministic.

## 18 The screen

### 18.1 Layout (80×24 minimum)

- **Header:** BEACON NINE, RANGE, the carrier, and the Signal amount and rate, which are the largest text.
- **Left:** the BEACON panel: listeners, power with its fraction, the capacitor, LANTERN's mode or leaning.
- **Right:** the active tab. Tabs appear as they unlock: BEACON, CHAIN, REACH, JUMP, REFITS, RELICS,
  PROTOCOLS, LEXICON, ARCHIVE, SYSTEM.
- **One line under the panels:** the next goal, always: `PROBE BAY: 2 of 3 Phased Arrays`. There is always a
  next thing.
- **Bottom line:** the keys that work on this screen, each with its word (`b build drone`).
- A fragment appears as a banner across the top of the right panel with its timer and `c decode`.

### 18.2 Readability

- **Every text colour has at least 4.5:1 contrast** against its background in every theme. Today's Dim
  (#2A4A52, 2.1:1) is for borders and rules only, never for words or numbers.
- One dominant number per zone. Nothing decorative may cover or crowd information; the Reach map and fallen beacon
  art go where the tab has room and shrink away below 100 columns.
- Colour never carries meaning alone: SHORT, HELD, GRUDGE, READY and every alert also appear as words.

### 18.3 Keys

The owner found single letters with no meaning confusing, so rows (listeners, power, upgrades, refits,
relics) are chosen with the cursor, and letters are kept for a few verbs, each shown with its word.

| Key | Does | Key | Does |
|---|---|---|---|
| SPACE | ping | ↑ ↓ | choose a row |
| Enter | buy 1 / choose | `+` / `*` | buy 10 / buy as many as you can afford |
| `c` | decode the carrier fragment | `b` | build a drone |
| `l` / `L` | launch or recall / force launch | `g` | gear |
| `x` | expedition | `1`–`9`, `0` | tabs |
| `i` | inspect the chosen row | `?` | manual |
| `s` | skip the tutorial | Ctrl+S, `q` | save, quit |
| Esc | close a panel or the decoder | | |

No key may do two things on one screen; check the final map against `input.rs`. In the decoder, `A`–`F`
(either case) and `1`–`6` type glyphs, so the decoder takes all keys until Esc.

### 18.4 Inspect

`i` then a row shows that value's exact amount and every source that makes it (`listeners: base 36.3M/s ×
Gain +30% × Lexicon +12.5% × …`).

## 19 The look and juice

Terminal art, today's palette and themes (abyss, high-contrast, amber-crt, mono); the palette's cold teal
and amber read as a starship's night console.

- **The Reach map** (REACH tab): the beacon at the left edge, sectors as columns of faint stars outward, the
  drone swarm as a moving bright dot, cleared sectors ticked with their distance, the current fallen
  beacon's outline when one is near. Beyond sector 40 the stars are drawn in the wrong places.
- **The eight fallen beacons** each have a small block-character silhouette (about 24×8), different shapes,
  with an ASCII fallback. Derelict hulks share a few smaller silhouettes.
- **Juice:** a ping sends a ring across the map and rolls the Signal number; a bought row flashes; a decoded
  glyph flips in place; a cleared sector ticks the range gauge; a fallen beacon's line appears in its own
  frame; a Jump plays a 3-second scene, skippable: the beacon folds, the stars streak, and it unfolds among
  new stars. Reduced motion shows a single frame for each.
- LANTERN's lines get stranger with distance: from sector 40, some status lines have a glyph where a letter
  should be.

## 20 Saves

- Bump the schema version. Every new field has a default and a tested migration.
- **From v0.3.0:** keep Charts, plus a refund of every Chart spent on hulls; keep lifetime stats,
  achievements that still exist, Archive logs; drop the run (start a fresh one) and tuning fields. The
  tutorial is complete if the save had a Jump, otherwise it starts at step 1. RANGE starts at 0. The game shows a one-time card: "Beacon Nine has been refitted. Your Charts were kept and hulls refunded."
- The seeded random numbers (fragments, relics, space weathers) live in the save, so a run is reproducible.

## 21 Edge cases

- **A fragment while a modal is open** (descent confirmation, manual, offline card) waits until it closes.
  Its 120 s start then.
- **Two fragments never overlap;** a new one is not scheduled until the current one is solved, failed or gone.
- **The tutorial's fragment** (step 6) is a 3-glyph word; if the player fails it, a new one comes after 30 s,
  and the step completes on the first word learnt.
- **Decoder input:** a guess shorter than the word cannot be submitted; Enter on it shows the length needed.
- **Power:** with no listeners, draw is 0 and the fraction is 100%. A Jump resets taps with listeners.
- **Drones:** building during a sortie never adds to it. A Jump during a sortie ends it with no loss.
- **Recall:** recalling a sortie mid-waypoint brings every drone home unhurt; the waypoint keeps its survey.
- **Holding back** counts losses per waypoint and clears when the waypoint is cleared or the run ends.
- **The position readout** never shows a distance beyond sector 40 as a fact; the sim checks it.
- **Relic odds** never go negative: Corroded stops at 20.
- **Jump governor** never jumps during time away or during an expedition.
- **Daily space weather:** the day number comes from the shell (UTC), never from the rules. Accepting the
  day's weather is a choice; its bonus lasts to the end of the UTC day; missing days costs nothing. Twelve
  kinds, such as Solar Wind (listeners +25%), Quiet Sun (power +25%), Debris Shower (Salvage +25%), Clear
  Band (fragments twice as often), Calm Field (survey +25%).
- **Achievements:** 40, each listeners +1%, half hidden until earned, every condition checkable from the save
  (for example: decode a word in one guess; clear sector 10 with no Fuel Cells; jump under every mode;
  beat a fallen beacon that holds a grudge; solve 6 strays in a row).
- **The Archive:** about 30 pages: Voss's logs, LANTERN's boot lines, the fallen beacons' last logs and the eight
  transmissions, each opened by a milestone.
- **Huge numbers:** the scope, gauges and counts scale by logarithm and caps, so sector 2 and sector 1,900 both
  draw a sensible picture.

## 22 Build order

Each milestone is a set of jobs; each ends with an owner playtest from a fresh save. Content (words, fallen beacon
lines, Archive pages) is written as part of the milestone that first shows it.

| Milestone | Contents | Done when |
|---|---|---|
| M1 Beacon | power, listener draw, the new Signal Chain rows, tuning removed, the v0.3.0 migration | sim: first upgrade under 3 min, purchase gaps ≤ 180 s; an old save loads with the refund card |
| M2 Carrier | fragments, decoder, 40 words, Lexicon bonus, strays | tests for scoring with repeated glyphs; sim solver deterministic |
| M3 Reach | Drone Bay, drones, sorties, waypoints, Salvage, gear, holding back, distance rules, the Reach map | sim: Drone Bay 5–12 min, sector 10 at 30–60 min |
| M4 Jump | new Jump, banked Charts, Drift, refits, Retention choice, advisor, splits, tutorial steps 1–17 | **the new vertical slice: the owner plays the first run and the second Jump** |
| M5 Fallen Beacons | eight fallen beacons with lines and art, relics, Alloy, grudges, expeditions | sim: 10 Jumps raise the best sector in ≥ 7 |
| M6 Rhythm | LANTERN's modes, daily space weather, unlock cards, inspect | each mode reachable by its profile |
| M7 Protocols | six protocols, earned automation | each protocol winnable by the sim |
| M8 The story | 160 words, eight transmissions, 40 achievements, 30 Archive pages, the ending, Beyond the Chart | sim: transmission 8 in days 10–20 |
| M9 Finish | the look and juice pass, themes, reduced motion, packaging | the owner's verdict |

No release, tag or version bump until the owner says the game is fun.
