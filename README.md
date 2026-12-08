# 0/1 Knapsack Blitz — exact solver, fastest CPU time

Entry for [0/1 Knapsack Blitz: Fastest Solver Wins](https://make.fun/bounty/u-hamsyh-0-1-knapsack-blitz-fastest-solver-wins-ccf0b313) on make.fun — $2 USDC, 3 paid places.

![make.fun badge](https://make.fun/badge/u-hamsyh-0-1-knapsack-blitz-fastest-solver-wins-ccf0b313.svg)
![rank](https://make.fun/badge/u-hamsyh-0-1-knapsack-blitz-fastest-solver-wins-ccf0b313/slur-hunter/knapsack-blitz-20261208/rank.svg)
![reward](https://make.fun/badge/u-hamsyh-0-1-knapsack-blitz-fastest-solver-wins-ccf0b313/slur-hunter/knapsack-blitz-20261208/reward.svg)

## Mechanism (v4 — LP-core reduction + SWAR DP on the core only)

`main.py` (Python 3.13, stdlib only) reads `$MAKEFUN_INPUT_DIR/<id>.in`
(default `/input`) and writes `$MAKEFUN_OUTPUT_DIR/<id>.out` (default
`/output`) — file I/O, never stdin/stdout (stdin is closed by the grader).

Per case, unless the total usable weight ≤ W (answer is the sum of values),
it first reduces the instance, then solves the core exactly:

1. **Sort** usable items by value/weight ratio (float key, then an exact
   insertion-sort repair pass with cross-multiplication — the order is
   exactly by ratio; if the repair ever needs > 4n moves the reduction is
   abandoned and the v3 dispatcher solves the case directly).
2. **LP bound + greedy incumbent**: the fractional (LP) upper bound and a
   greedy feasible solution, both in exact integer arithmetic (floor of the
   fractional bound is a valid integer upper bound — no floats in the fixing
   logic).
3. **Iterative reduced-cost fixing** (rounds recompute bounds): fix an item
   IN when the best solution without it cannot beat the incumbent, fix it
   OUT when the best solution with it cannot; every fix-in is checked
   against the running fixed-in weight so the fixed-in set stays jointly
   feasible. The unfixed items are the core. Bounds use prefix sums +
   binary search (O(n log n) per round), never the O(n²) per-item walk.
4. **Solve the core** with the v3 hybrid dispatcher (capacity reduced by
   the fixed-in weight): SWAR DP-cap when the packed int is small
   (W × field-bits ≤ 60,000); else capped Pareto first (cap 500), SWAR on
   abort; SWAR DP-val; capped Pareto first for n ≤ 30 with MITM on abort;
   Pareto safety net. Answer = fixed-in value + core answer, maxed with
   the incumbent (the max is REQUIRED: the ≤ fixing rule can exclude the
   greedy optimum, which is preserved only via the incumbent — verified:
   without the max, 5/20 p1 cases came out low).

The reduction is applied only when the DP work it replaces is large
enough (cheapest DP cost estimate > 50,000, or n ≥ 20 when no DP cost
applies); tiny cases use the v3 dispatcher directly, so no shape is slower
than v3. Measured on the dev p1 set (this VM): usable items 2,028 → core
194 (9.6%, max 25 per case), SWAR work 35.3M → 1.44M (4.1%, 24.5×),
solve time 20 ms → 5 ms. SWAR packed-field DP: the DP table is one Python
big int, one field per capacity (or per value). One big-int operation
updates all fields at once in C. Fieldwise max/min uses the guard-bit
trick. Correctness is the entry ticket; speed is the competition — rank
key is cpu_us, lower wins.

## Changelog (v4 vs v3)

ADDITIONS:
- LP-core reduction before the DP: exact ratio sort, fractional LP bound,
  greedy incumbent, iterative reduced-cost fixing (prefix sums + binary
  search), core solved by the v3 dispatcher. The mechanism the top 5 all
  use; v3 was structurally pure-SWAR and belonged to the 32,500–32,900 µs
  cluster.
- Reduction threshold (DP cost > 50,000 or n ≥ 20): tiny cases skip the
  reduction and use the v3 dispatcher directly.
- Exactness guard: final answer is max(incumbent, fixed-in + core).

FIXES:
- v3's mechanism gap (no reduction step): v3 submitted 8 Dec 21:40 WIB
  passed 4/4 with score 100 but dev cpu_us null (house-side timing
  failure, 336/1599 entries share it) and rank 1525/1599, $0. The null is
  NOT a code defect — but v3's pure-SWAR mechanism cannot reach the top 5,
  whose qualifying-trial wall time is far faster than v3's 1270 ms grade run.
- None in I/O: v4 keeps the v3 env-var I/O contract (defaults /input and
  /output, sorted file list, exit 1 on an empty input dir).

## Changelog (v3 vs v2)

ADDITIONS:
- None (solver unchanged).

FIXES:
- I/O path honors `MAKEFUN_INPUT_DIR` / `MAKEFUN_OUTPUT_DIR` (defaults
  `/input` / `/output`), as the house starter does. v2 hardcoded `/input` and
  `/output` and scored 0/4 under grade-local --driver process (the process
  driver passes stand-in dirs via env vars instead of mounting /input);
  the solver answers were correct in direct runs — the defect was the I/O
  path only. File list is now sorted, and an empty input dir exits 1.

## Changelog (v2 vs v1)

ADDITIONS:
- Hybrid dispatcher: capped Pareto-frontier as a first-class method (cap 500).
- `pareto_capped()` with frontier-size cap and exact SWAR/MITM fallback on abort.

FIXES:
- v1 chose SWAR/MITM everywhere; measured slower than Pareto on W=4,000
  random-value cases (26 ms vs 6 ms) and on n≤30 cases (104 ms vs 1.8 ms).
- v1 leader-study claimed Pareto ~30× slower on p1 — wrong; measured 1.6–2.0×.
  Corrected with measured numbers per test shape.

## Gate

- v4 grade-local: 4/4, 100/100 (result_sha256 in the gate report).
- Differential correctness vs naive/Pareto references: 3000/3000.
- Synthetic hidden-like tests, all 10 RULES shapes: pass, worst case far
  under its cap (v4 total 54.8 ms vs v3 127.6 ms across the suite).
- v3 grade-local: 4/4, 100/100 — but dev cpu_us null (house-side timing
  failure) and rank 1525/1599, $0.
- v2 grade-local: 0/4 — I/O defect (hardcoded /input); solver answers were
  correct in direct runs. Fixed in v3 (env-var I/O).
- cpu_us: unverified until the server dev grade (grade-local prints no cpu_us).
  Local proxy (this VM, interleaved paired runs, 6 rounds, net of the
  null-entry median): v4 median 25,877 µs vs v3 median 37,697 µs — v4 faster
  by 28.0%, paired gap positive in all 6 rounds (min 7,058 µs). Proxy only,
  for v4-vs-v3 on this machine; never compared with a board cpu_us.
- Beat-target (dev, from the brief): cpu_us ≤ 29,500 µs (live #3 fan-di at
  21:44 WIB 8 Dec 2026). Live at gate time: #1 topo 25,400, #2 dandan-egg
  25,500, #3 toan-nguyen-3 28,100, #4 fan-di 29,500, #9 lucky-amusuvi 32,600
  (1599 entries, 336 with null cpu_us). Whether v4 hits the beat-target on
  the server is knowable only from the server dev grade after submit.
- No rank prediction: a practice score proves the code runs, never the final rank.
