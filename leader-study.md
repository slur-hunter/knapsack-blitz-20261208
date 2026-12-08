# Leader Study — 0/1 Knapsack Blitz: Fastest Solver Wins

## Autopsy quotes (solver family — `autopsy-solver.md`, read in full)

- Sokoban solver: practice 1,000,000, final **#6,561** — perfect practice predicted nothing.
- Nonogram solver: practice 6/10, final **#12,011 of 15,226** — practice split reproduced exactly live.
- Tiny spreadsheet: practice 1,000,000 on all 10, final **#7,058 of 8,620** — score saturated,
  tie-break size_bytes decided it (rank 1 = 892 bytes, paid cutoff #50 = 1,162 bytes, ours 8,212).
- Knapsack lesson 4: speed-ranked solvers are a different competition — correctness is the entry
  ticket, speed is the competition. Lesson 5: knapsack beat-target 32,900 µs (live #3, 8 Dec 19:16 WIB).

## Live leaderboard (re-fetched at v4 gate time, 8 Dec 2026 ~22:05 WIB — 1,599 entries, 336 with null cpu_us)

Rank key: cpu_us (trimmed mean, lower wins). All top 10 score 100, 4/4 cases passed.
Our v3 entry: rank 1525/1599, cpu_us null, score 100, 4/4 — the null is a house-side
timing failure shared by 336 entries, not a code defect.

| Rank | Handle | cpu_us | Title (mechanism as named) |
|---|---|---|---|
| 1 | topo | 25,400 | branch-and-bound first, SWAR packed DP fallback |
| 2 | dandan-egg | 25,500 | SWAR DP + Core Reduction + B&B-MITM |
| 3 | toan-nguyen-3 | 28,100 | Lagrangian Pegging, MT Forward B&B, SWAR DP, Packed MitM |
| 4 | fan-di | 29,500 | dominance prune, MITM, big-int DP |
| 5 | darus-salim | 30,100 | LP core reduction + SWAR packed-field DP + packed MITM |
| 6 | bau-memex | 31,200 | packed-field DP and branch-and-bound |
| 7 | jamil-abdullah | 32,300 | Reduced-cost fixing + SWAR |
| 8 | safari | 32,500 | SWAR Packed DP Knapsack Blitz |
| 9 | lucky-amusuvi | 32,600 | SWAR-packed exact solver |
| 10 | eager-condor-38 | 32,700 | Packed SWAR DP + branch-and-bound |

Board moved since the 21:44 WIB fetch: #2 dandan-egg (25,500) and #7 jamil-abdullah
(32,300) are new; fan-di fell #3 → #4. BEAT-TARGET (v4, from the brief):
dev cpu_us ≤ 29,500 µs (live #3 fan-di at 21:44 WIB). Live #3 at gate time is
28,100 (toan-nguyen-3); #9 heat cutoff is 32,600. Whether v4 hits the
beat-target on the server is knowable only from the server dev grade after
submit — the local proxy is relative only, never a board number.

## What makes the leaders fast (titles + RULES.txt — source withheld, never claimed as read)

1. **Reduction before the packed DP** (#1–#7): branch-and-bound, Lagrangian
   pegging, dominance prune, LP core reduction, reduced-cost fixing. The top 5
   ALL reduce the instance before the packed DP. Pure-SWAR entries cluster at
   32,500–32,900 µs (#8–#11). The reduction step is worth ~15–25%.
2. **Packed-integer / SWAR DP** (all top 10): the DP table is packed into one
   Python big int, many cells updated by a single C-level big-int operation.
3. **Meet-in-the-middle** (n ≤ 30 bound class) and **packed MITM** as fallback.

## v4 — this entry (LP-core reduction + SWAR DP on the core only)

- Exact ratio sort (float key + exact repair), fractional LP bound + greedy
  incumbent in exact integer arithmetic, iterative reduced-cost fixing
  (prefix sums + binary search, O(n log n) per round), core solved by the v3
  hybrid dispatcher. Final answer max(incumbent, fixed-in + core).
- Measured on dev p1 (this VM): usable 2,028 → core 194 (9.6%, max 25/case),
  SWAR work 35.3M → 1.44M (24.5×), solve time 20 ms → 5 ms.
- Local proxy (interleaved paired runs, 6 rounds, net of null median):
  v4 median 25,877 µs vs v3 median 37,697 µs — 28.0% faster, gap positive in
  all 6 rounds (min 7,058 µs). Relative only; never a board cpu_us.
- Differential 3000/3000 vs naive/Pareto references; synthetic hidden-like
  tests for all 10 RULES shapes pass (v4 total 54.8 ms vs v3 127.6 ms).

## What makes the leaders fast (titles + RULES.txt — source withheld, never claimed as read)

1. **Packed-integer / SWAR DP** (#1, #2, #3, #5, #6, #7): the DP table is packed into one
   Python big int, many cells updated by a single C-level big-int operation instead of a
   Python-level loop over cells. This is the dominant family (6 of top 7).
2. **Branch-and-bound** (#1, #4): exact search with bounds, for the cases where DP tables
   would be huge (large W and large values).
3. **Meet-in-the-middle** (#4): the n ≤ 30 bound class.
4. **Core reduction** (#7): shrink to the break-item core, solve the core exactly.

## BEAT-THE-LEADERS plan (this entry)

Per-case dispatcher, cheapest exact method per bound (RULES.txt guarantees every case meets
≥1 bound):

| Bound class | Method | Expected cost |
|---|---|---|
| total weight ≤ W (all fit) | sum of values (C-speed `sum`) | O(n), ~1 µs per 1,000 items |
| n×W ≤ 2,000,000 | SWAR DP over capacities (packed-field max, big-int ops) | ~12 big-int ops/item |
| n×total value ≤ 2,000,000 | SWAR DP over values (packed-field min-weight, saturating add) | ~20 big-int ops/item |
| n ≤ 30 | meet-in-the-middle (enumerate halves, prune dominated, bisect) | 2×2^15 subsets worst |
| none (cannot happen per RULES) | Pareto-frontier fallback (exact, slow) | safety net only |

Expected cpu_us per dev class: ex1/ex2/ex3 trivial (<1 ms total); p1-practice
(20 cases, N 80–120, W 500–800, DP-cap) ~12–16 ms total. Dev total target ≤ 30,000 µs.

## Alternative family tested (brief block 5: test the leaders' family AND one different family)

- Leaders' family: packed SWAR DP (implemented in main.py).
- Different family: Pareto-frontier (weight,value) pairs merged per item in Python loops.
  Measured (this VM, synthetic hidden-like tests):
  - p1 case: SWAR 0.85 ms vs Pareto 1.36 ms (SWAR 1.6x faster); p1 full 20 cases:
    SWAR ~19 ms vs Pareto 55 ms (SWAR 2.0x faster).
  - T4 (N=20,000, W=4,000, random values): SWAR 26 ms vs Pareto 6 ms
    (Pareto 4.4x FASTER).
  - T6 (N=26/28/30 MITM class): MITM enumeration 104 ms vs Pareto 1.8 ms
    (Pareto ~58x FASTER).
  - T7 (N=150, value = weight+800, near-proportional): Pareto 38.5 ms vs SWAR
    11.2 ms (SWAR 3.4x faster; Pareto completes at cap 1500, aborts in 2.2 ms
    at cap 500).
  - v2 verdict: HYBRID dispatcher. SWAR when the packed int is small
    (W x field-bits <= 60,000); else capped Pareto (cap 500) with the SWAR/MITM
    method as fallback on abort. The cap costs speed only, never correctness.
  - v2 synthetic total (all 10 hidden shapes): ~125 ms vs v1 ~245 ms.
