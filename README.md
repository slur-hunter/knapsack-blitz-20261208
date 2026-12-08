# 0/1 Knapsack Blitz — exact solver, fastest CPU time

Entry for [0/1 Knapsack Blitz: Fastest Solver Wins](https://make.fun/bounty/u-hamsyh-0-1-knapsack-blitz-fastest-solver-wins-ccf0b313) on make.fun — $2 USDC, 3 paid places.

![make.fun badge](https://make.fun/badge/u-hamsyh-0-1-knapsack-blitz-fastest-solver-wins-ccf0b313.svg)
![rank](https://make.fun/badge/u-hamsyh-0-1-knapsack-blitz-fastest-solver-wins-ccf0b313/slur-hunter/knapsack-blitz-20261208/rank.svg)
![reward](https://make.fun/badge/u-hamsyh-0-1-knapsack-blitz-fastest-solver-wins-ccf0b313/slur-hunter/knapsack-blitz-20261208/reward.svg)

## Mechanism (v3 — hybrid dispatcher + env-var I/O)

`main.py` (Python 3.13, stdlib only) reads `$MAKEFUN_INPUT_DIR/<id>.in`
(default `/input`) and writes `$MAKEFUN_OUTPUT_DIR/<id>.out` (default
`/output`) — file I/O, never stdin/stdout (stdin is closed by the grader).

Per case it picks the cheapest exact method for the bound the case meets
(RULES.txt guarantees every case meets at least one):

| Bound | Method |
|---|---|
| total usable weight ≤ W | sum of values |
| n×W ≤ 2,000,000 | SWAR DP over capacities when the packed int is small (W × field-bits ≤ 60,000); else capped Pareto first (cap 500), SWAR on abort |
| n×total value ≤ 2,000,000 | SWAR DP over values (packed-field min weight) |
| n ≤ 30 | capped Pareto first (cap 500), meet-in-the-middle on abort |
| none (cannot happen per RULES) | Pareto-frontier fallback |

SWAR packed-field DP: the DP table is one Python big int, one field per capacity
(or per value). One big-int operation updates all fields at once in C.
Fieldwise max/min uses the guard-bit trick. Correctness is the entry ticket;
speed is the competition — rank key is cpu_us, lower wins.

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

- v3 grade-local: 4/4, 100/100 (result_sha256 in the gate report).
- v2 grade-local: 0/4 — I/O defect (hardcoded /input); solver answers were
  correct in direct runs. Fixed in v3 (env-var I/O).
- cpu_us: unverified until the server dev grade (grade-local prints no cpu_us).
  Local proxy ≈ 84,913 µs on this VM — proxy only, never compared with the board.
- Beat-target (dev): cpu_us ≤ 30,000 µs; live #3 re-fetched 20:01 WIB 32,900 µs.
- No rank prediction: a practice score proves the code runs, never the final rank.
