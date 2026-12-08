# Leader Study — 0/1 Knapsack Blitz: Fastest Solver Wins

## Autopsy quotes (solver family — `autopsy-solver.md`, read in full)

- Sokoban solver: practice 1,000,000, final **#6,561** — perfect practice predicted nothing.
- Nonogram solver: practice 6/10, final **#12,011 of 15,226** — practice split reproduced exactly live.
- Tiny spreadsheet: practice 1,000,000 on all 10, final **#7,058 of 8,620** — score saturated,
  tie-break size_bytes decided it (rank 1 = 892 bytes, paid cutoff #50 = 1,162 bytes, ours 8,212).
- Knapsack lesson 4: speed-ranked solvers are a different competition — correctness is the entry
  ticket, speed is the competition. Lesson 5: knapsack beat-target 32,900 µs (live #3, 8 Dec 19:16 WIB).

## Live leaderboard (fetched 8 Dec 2026 ~19:23 WIB — 796 ranked entries, 1,653 submissions)

Rank key: cpu_us (trimmed mean, lower wins). All top 10 score 100, 4/4 cases passed.

| Rank | Handle | cpu_us | Title |
|---|---|---|---|
| 1 | bau-memex | 31,200 | Knapsack Blitz exact solver: packed-field DP and branch-and-bound |
| 2 | safari | 32,500 | SWAR Packed DP Knapsack Blitz |
| 3 | rempah-bumi | 32,900 | Packed Exact Knapsack Solver |
| 4 | mellow-heron-29 | 33,200 | Knapsack Blitz: branch-and-bound, packed-integer DP, meet-in-the-middle |
| 5 | cocote-mas | 33,400 | SWAR-packed exact 0/1 knapsack solver |
| 6 | keen-heron-84 | 34,000 | Packed lanes, exact answer |
| 7 | selow-aja | 34,200 | SWAR DP and core-reduction knapsack solver |
| 8 | lufiaq | 34,800 | 0/1 Knapsack Blitz Solver |
| 9 | anuels | 35,500 | Hale Axis XVZ1G |
| 10 | b19bay | 35,800 | (slug as title) |

Top-3 gap is only 1,700 µs; top-10 floor 35,800 µs. BEAT-TARGET (dev): cpu_us below 32,900
with margin — target ≤ 30,000 µs on the dev set, same measurement (3 timed runs, median,
net of null control). Re-fetch at gate time; the gate is judged against the LIVE #3 then.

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
