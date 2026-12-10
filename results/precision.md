# How many flagged streets are real?

**Recall (measured).** Berkeley's own SB 99 table lists 141 street rows; the open-data graph matches 128 of them and 96% of their parcels. See `berkeley.md`.

**Precision (measured on a sample): 15 of 20 = 75%.**

The hard case was chosen on purpose. The 20 streets are evenly spaced picks from the 48 that the graph flags and the city's table does not list (`berkeley_not_in_city_table.csv`), the group where false positives are most likely. A person looked at each one in Google Street View and marked it `real` (one way out) or `not_real` (a second way out exists). The sheet is `precision_check.csv`; `python scripts/precision_sheet.py score` reproduces the count.

| | streets |
|---|---:|
| real | 15 |
| not real | 5 |
| unclear | 0 |

The five misses: Acton Crescent, Heinz Avenue, Marin Avenue, Rose Street, Josephine Street (homes behind them: 44, 29, 9, 5, 5).

**Why the graph got them wrong** (`python scripts/precision_causes.py`, an OpenStreetMap lookup within 30 m of each street's way ends, listing ways the graph leaves out):
- **Acton Crescent:** its far end touches a footway, "Acton Crescent Path".
- **Josephine Street:** its end touches cycleways named Josephine Street and Napa Avenue, and a footway.
- **Rose Street:** its end touches "Rose Steps", a stairway.
- **Heinz Avenue:** footways, a service road and a service road marked `destination` sit near its ends. This is the likely cause, but it is not confirmed: Heinz is a long street, so several excluded ways are in range and I did not check which one gives the second exit.
- **Marin Avenue:** the Ohlone Greenway cycleway and several footways are in range. Same caveat: likely, not confirmed.

So all five have excluded footways, cycleways, steps or service roads near them. Three (Acton, Josephine, Rose) are clear-cut; two (Heinz, Marin) are probable. The common cause is a modelling choice: the graph counts only roads a car can use, so a second exit that is a path or stairway is invisible to it (see Limits in the README). The reviewer's notes for Heinz and Marin say they "connect through" to other streets; a connection that exists only for walkers would explain it.

**What 75% does and does not say.**
- It is one person's Street View read of 20 streets, not an audit. Sample error on 20 is large.
- It covers only the 48 streets the city omits. The 128 streets the city's own table lists are not in this sample, so this is not an estimate for the whole list.
- "One way out" here means the street has no second *road* exit, which is the question an evacuation planner asks about vehicles. A footpath or bike lane is not counted as one.
- The error rate for the full list of flagged streets is not known. If the 128 streets the city's own table confirms are mostly right, the full-list precision would be higher than 75%, but I have not measured that.

**What would tighten it.** A second reviewer on the same 20, a larger sample, and a variant of the graph that adds footways and cycleways as an optional "second exit on foot" layer.
