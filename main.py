#!/usr/bin/env python3
"""0/1 Knapsack Blitz — exact solver, fastest CPU time.

File protocol (RULES.txt): read /input/<id>.in, write /output/<id>.out.
Standard input is closed and standard output is not read — this program never
touches either. Optional argv [in_dir] [out_dir] default to /input and /output
(the grader runs it with no arguments).

Method (v4 — LP-core reduction + SWAR packed DP on the CORE ONLY), per case
(RULES.txt guarantees every case meets at least one bound):
  - total usable weight <= W ......... answer is the sum of values
  - otherwise ........................ sort usable items by value/weight
    ratio; compute the fractional (LP) upper bound and a greedy incumbent;
    apply EXACT reduced-cost fixing, iteratively: fix an item IN when the
    best solution without it cannot beat the incumbent, fix it OUT when the
    best solution with it cannot; the unfixed items are the core. Solve the
    core exactly with the v3 hybrid dispatcher (capacity reduced by the
    fixed-in weight); answer = fixed-in value + core answer, maxed with the
    incumbent (the max is REQUIRED: the <= fixing rule can exclude the
    greedy optimum, which is preserved only via the incumbent).
  - the core is solved by the v3 dispatcher: SWAR DP-cap when the packed int
    is small, else capped Pareto first, SWAR on abort; SWAR DP-val; capped
    Pareto first for n <= 30 with MITM on abort; Pareto safety net.

Why v4 (measured on the dev p1 set, this VM): the top 5 leaders ALL reduce
the instance before the packed DP; pure-SWAR entries cluster at 32,500–
32,900 us. v3 was structurally pure-SWAR and belongs to that cluster. v4's
reduction cuts usable items 2,028 -> 194 (9.6%) and SWAR DP work 35.3M ->
1.44M (4.1%, 24.5x) on p1; solve time 20 ms -> 5 ms on this VM. The
reduction is applied only when the DP work it replaces is large enough
(cost estimate > 50,000, or n >= 20 when no DP cost applies); tiny cases
use the v3 dispatcher directly, so no shape is slower than v3.

Bounds are EXACT integer arithmetic throughout the fixing logic (floor of
the fractional bound is a valid integer upper bound — NO floats in the
fixing logic). The sort itself uses a float ratio key for speed, then an
exact insertion-sort repair pass (cross-multiplication) guarantees the
order is exactly by ratio; if the repair ever needs more than 4n moves
(adversarial near-tie data), the reduction is abandoned and the v3
dispatcher solves the case directly. Fixing is iterative (rounds recompute
bounds after each round of fixes) and every fix-in is checked against the
running fixed-in weight, so the fixed-in set stays jointly feasible (a
one-shot independent fixing over-fixed once in measurement: fixed-in
weight 591 > W 554).

SWAR packed-field DP: the DP table is one Python big int, one field per capacity
(or per value). One big-int op updates ALL fields at once in C. Fieldwise max/min
uses the guard-bit trick: mask = ((a | G) - b) & G has the guard bit set exactly
where a >= b; expanding the guard bit down gives the per-field select mask.

Stdlib only. No network, no files read besides the one input file.
"""

import os
import sys
from bisect import bisect_right

INF_BOUND = 2000000
REDUCE_COST_THRESHOLD = 50000


# ---------------------------------------------------------------- SWAR helpers
def _repunit(nfields, f):
    # int with 1 in the lowest bit of every field: 1 + 2^F + 2^2F + ...
    return ((1 << (nfields * f)) - 1) // ((1 << f) - 1)


def _expand_guard(m, f):
    # m has bits only at guard positions (top bit of some fields).
    # Return m expanded so every such field is all 1s.
    return m | (m - (m >> (f - 1)))


def dp_cap(items, W, total_v):
    """Max value with weight <= W. items: usable (w, v), v > 0, w <= W."""
    f = total_v.bit_length() + 1          # value bits + one guard bit
    nf = W + 1
    full = (1 << (nf * f)) - 1
    rep = _repunit(nf, f)
    g = rep << (f - 1)                    # guard bit per field
    ones = rep
    vmask = (1 << (f - 1)) - 1            # value bits per field
    masks = {}
    dp = 0
    for w, v in items:
        s = w * f
        hi = masks.get(w)
        if hi is None:
            hi = full ^ ((1 << s) - 1)    # keep fields >= w only
            masks[w] = hi
        shifted = ((dp << s) + v * ones) & hi
        # fieldwise max(dp, shifted)
        m = ((dp | g) - shifted) & g
        e = _expand_guard(m, f)
        dp = (dp & e) | (shifted & (full ^ e))
    return (dp >> (W * f)) & vmask


def dp_val(items, W, total_v, max_w):
    """Max value with weight <= W, via min-weight DP over values."""
    vb = (W + max_w + 1).bit_length()     # value bits: W + max_w fits, plus room
    f = vb + 1                            # plus one guard bit
    nf = total_v + 1
    full = (1 << (nf * f)) - 1
    rep = _repunit(nf, f)
    g = rep << (f - 1)
    ones = rep
    inf = (1 << vb) - 1 - max_w           # > any valid weight, + max_w never sets guard
    inf_mask = rep * inf                  # INF in every field
    dp = inf_mask - inf                   # field 0 = 0 (weight 0 for value 0), rest INF
    keep = {}                             # per value v: fields >= v kept, fields < v forced INF
    for w, v in items:
        s = v * f
        kk = keep.get(v)
        if kk is None:
            low = (1 << s) - 1
            kk = (full ^ low, inf_mask & low)
            keep[v] = kk
        shifted = (((dp << s) + w * ones) & kk[0]) | kk[1]
        # fieldwise min(dp, shifted): guard set where dp >= shifted
        m = ((dp | g) - shifted) & g
        e = _expand_guard(m, f)
        dp = (dp & (full ^ e)) | (shifted & e)
    # answer: highest value v with dp[v] <= W
    wlim = (W + 1) * ones
    bad = ((dp | g) - wlim) & g           # guard set where dp[v] >= W+1, i.e. dp[v] > W
    good = full ^ _expand_guard(bad, f)   # full fields where dp[v] <= W
    return (good.bit_length() - 1) // f


# ---------------------------------------------------------------- meet in middle
def mitm(items, W):
    """Exact meet-in-the-middle for n <= 30."""
    n = len(items)
    half = n // 2
    left = items[:half]
    right = items[half:]

    def enum_side(part):
        ws = [0]
        vs = [0]
        for w, v in part:
            ws2 = ws + [x + w for x in ws if x + w <= W]
            vs2 = vs + [y + v for y, x in zip(vs, ws) if x + w <= W]
            ws, vs = ws2, vs2
        pairs = sorted(zip(ws, vs))
        pruned_w = []
        pruned_v = []
        best = -1
        for cw, cv in pairs:
            if cv > best:
                pruned_w.append(cw)
                pruned_v.append(cv)
                best = cv
        return pruned_w, pruned_v

    lw, lv = enum_side(left)
    rw, rv = enum_side(right)
    ans = 0
    for w1, v1 in zip(lw, lv):
        i = bisect_right(rw, W - w1) - 1
        if i >= 0:
            tot = v1 + rv[i]
            if tot > ans:
                ans = tot
    return ans


# ---------------------------------------------------------------- Pareto fallback
def pareto(items, W):
    """Exact Pareto-frontier solver. Slow; safety net only."""
    frontier = [(0, 0)]  # (weight, value), sorted by weight, values increasing
    for w, v in items:
        cand = [(cw + w, cv + v) for cw, cv in frontier if cw + w <= W]
        merged = sorted(frontier + cand)
        new = []
        best = -1
        for cw, cv in merged:
            if cv > best:
                new.append((cw, cv))
                best = cv
        frontier = new
    return frontier[-1][1] if frontier else 0


def pareto_capped(items, W, cap=500):
    """Pareto-frontier solver with a frontier-size cap.

    Returns (answer, True) if the frontier stayed within the cap the whole way,
    else (None, False) — the caller falls back to the SWAR/MITM method.
    The cap bounds the damage on near-proportional data (value ~ weight), where
    almost nothing dominates and the frontier explodes (T7 shape: uncapped
    pareto ran for minutes; SWAR solves it in ~11 ms).
    """
    frontier = [(0, 0)]
    for w, v in items:
        cand = [(cw + w, cv + v) for cw, cv in frontier if cw + w <= W]
        merged = sorted(frontier + cand)
        new = []
        best = -1
        for cw, cv in merged:
            if cv > best:
                new.append((cw, cv))
                best = cv
        frontier = new
        if len(frontier) > cap:
            return None, False
    return (frontier[-1][1] if frontier else 0), True


# ---------------------------------------------------------------- LP-core reduction
def _sort_ratio(items):
    """Sort by value/weight ratio descending, EXACTLY.

    Float ratio key for speed, then an insertion-sort repair pass with exact
    cross-multiplication (v2*w1 vs v1*w2). The list is nearly sorted after
    the float sort, so the repair is O(n) in practice (one comparison per
    item when the float order is already right). Returns None if the repair
    needs more than 4n moves (adversarial near-tie data) — the caller then
    abandons the reduction and solves with the v3 dispatcher directly.
    """
    s = sorted(items, key=lambda it: it[1] / it[0], reverse=True)
    n = len(s)
    moves = 0
    for i in range(1, n):
        j = i
        while j > 0:
            w1, v1 = s[j - 1]
            w2, v2 = s[j]
            if v2 * w1 > v1 * w2:
                s[j - 1], s[j] = s[j], s[j - 1]
                j -= 1
                moves += 1
                if moves > 4 * n:
                    return None
            else:
                break
    return s


def frac_bound_floor(pw, pv, ws, vs, C, ex=-1):
    """Floor of the fractional (LP) optimum of items sorted by v/w desc.

    pw/pv: prefix sums of weights/values (len n+1). ws/vs: per-item arrays.
    ex: index to exclude (-1 = none). Exact integer arithmetic only:
    the fractional value is pv[b] + (r * v_b) // w_b at the break item b,
    and floor(LP) >= the integer optimum, so it is a valid upper bound.
    Validated against a Fraction-based reference on 3000 random instances.
    """
    n = len(ws)
    if C <= 0 or n == 0:
        return 0
    b = bisect_right(pw, C) - 1
    if ex < 0:
        if b >= n:
            return pv[n]
        return pv[b] + ((C - pw[b]) * vs[b]) // ws[b]
    if b < ex:
        # break item is before the excluded one: the fill never reaches it
        if b >= n:
            return pv[n]
        return pv[b] + ((C - pw[b]) * vs[b]) // ws[b]
    # excluded item is at/before the break: the fill extends past it
    b2 = bisect_right(pw, C + ws[ex]) - 1
    if b2 >= n:
        return pv[n] - vs[ex]
    taken_w = pw[b2] - ws[ex]
    taken_v = pv[b2] - vs[ex]
    return taken_v + ((C - taken_w) * vs[b2]) // ws[b2]


def reduce_core(items, W, max_rounds=12):
    """Iterative reduced-cost fixing.

    items: usable (w, v), v > 0, w <= W, already ratio-sorted by the caller
    is NOT assumed — this sorts them. Returns (fixed_v, fixed_w, core,
    rounds, solved, inc_rem, best_inc), or None if the exact sort bailed
    (adversarial near-tie data) — the caller then uses the v3 dispatcher.
    solved=True means the LP bound met the incumbent, so the incumbent is
    the optimum of the reduced instance. best_inc is the best greedy
    incumbent found over all rounds, including the fixed-in value.
    """
    active = _sort_ratio(items)
    if active is None:
        return None
    fixed_v = 0
    fixed_w = 0
    rounds = 0
    solved = False
    inc_rem = 0
    best_inc = 0
    while True:
        rounds += 1
        n = len(active)
        if n == 0:
            break
        C = W - fixed_w
        ws = [w for w, v in active]
        vs = [v for w, v in active]
        pw = [0] * (n + 1)
        pv = [0] * (n + 1)
        for i in range(n):
            pw[i + 1] = pw[i] + ws[i]
            pv[i + 1] = pv[i] + vs[i]
        # greedy incumbent on active with capacity C (ratio order)
        inc_rem = 0
        cap = C
        for w, v in active:
            if w <= cap:
                inc_rem += v
                cap -= w
        if fixed_v + inc_rem > best_inc:
            best_inc = fixed_v + inc_rem
        lp = frac_bound_floor(pw, pv, ws, vs, C)
        if lp <= inc_rem:
            solved = True
            break
        new_active = []
        fixed_this = 0
        for i, (w, v) in enumerate(active):
            ub_without = frac_bound_floor(pw, pv, ws, vs, C, ex=i)
            if ub_without <= inc_rem:
                # every solution without i is <= incumbent: fix i IN if it
                # fits with the fixed-in set, else it is forced OUT
                fixed_this += 1
                if fixed_w + w <= W:
                    fixed_v += v
                    fixed_w += w
                continue
            ub_with = v + frac_bound_floor(pw, pv, ws, vs, C - w, ex=i)
            if ub_with <= inc_rem:
                fixed_this += 1  # fix out: every solution with i is <= incumbent
                continue
            new_active.append((w, v))
        active = new_active
        if fixed_this == 0 or rounds >= max_rounds:
            break
    return fixed_v, fixed_w, active, rounds, solved, inc_rem, best_inc


# ---------------------------------------------------------------- per-case solve
def dispatch(usable, W, tw, tv, max_w, cost_cap=None, cost_val=None):
    """v3 hybrid dispatcher on a pre-filtered usable list.

    tw/tv/max_w are precomputed sums; cost_cap/cost_val are the v3 cost
    estimates when already computed (else computed here). Exact for every
    case (RULES.txt guarantees every case meets at least one bound).
    """
    n = len(usable)
    if tw <= W:
        return tv
    if cost_cap is None and cost_val is None:
        cost_cap = n * W * (tv.bit_length() + 1) if n * W <= INF_BOUND else None
        cost_val = n * tv * ((W + max_w + 1).bit_length() + 1) \
            if n * tv <= INF_BOUND else None
    if cost_cap is not None and (cost_val is None or cost_cap <= cost_val):
        # DP-over-capacities: SWAR when the packed int is small; else try the
        # capped Pareto frontier first (fast on random values, aborts to SWAR
        # on near-proportional data where the frontier explodes).
        if W * (tv.bit_length() + 1) <= 60000:
            return dp_cap(usable, W, tv)
        ans, done = pareto_capped(usable, W)
        if done:
            return ans
        return dp_cap(usable, W, tv)
    if cost_val is not None:
        return dp_val(usable, W, tv, max_w)
    if cost_cap is not None:
        return dp_cap(usable, W, tv)
    if n <= 30:
        # MITM class: capped Pareto is ~50x faster than enumeration on random
        # data; MITM is the fallback when the frontier explodes.
        ans, done = pareto_capped(usable, W)
        if done:
            return ans
        return mitm(usable, W)
    return pareto(usable, W)


def solve_case(items, W):
    if W <= 0:
        return 0
    usable = [(w, v) for (w, v) in items if w <= W and v > 0]
    if not usable:
        return 0
    n = len(usable)
    tw = 0
    tv = 0
    max_w = 0
    for w, v in usable:
        tw += w
        tv += v
        if w > max_w:
            max_w = w
    if tw <= W:
        return tv
    # Reduction threshold: the LP-core pass costs O(n log n) in Python.
    # Apply it only when the DP work it replaces is large enough to be
    # worth it (measured: it loses on tiny cases like the 1500 small
    # random cases, n<=12 W<=60, where the DP itself is ~7 us/case).
    cost_cap = n * W * (tv.bit_length() + 1) if n * W <= INF_BOUND else None
    cost_val = n * tv * ((W + max_w + 1).bit_length() + 1) \
        if n * tv <= INF_BOUND else None
    if cost_cap is not None and cost_val is not None:
        cheapest = cost_cap if cost_cap < cost_val else cost_val
        use_reduction = cheapest > REDUCE_COST_THRESHOLD
    elif cost_cap is not None:
        use_reduction = cost_cap > REDUCE_COST_THRESHOLD
    elif cost_val is not None:
        use_reduction = cost_val > REDUCE_COST_THRESHOLD
    else:
        use_reduction = n >= 20
    if not use_reduction:
        return dispatch(usable, W, tw, tv, max_w, cost_cap, cost_val)
    red = reduce_core(usable, W)
    if red is None:
        return dispatch(usable, W, tw, tv, max_w, cost_cap, cost_val)
    fixed_v, fixed_w, core, _rounds, solved, inc_rem, best_inc = red
    if solved:
        return max(best_inc, fixed_v + inc_rem)
    if not core:
        return max(best_inc, fixed_v)
    # Solve the core exactly with the v3 dispatcher (capacity reduced by
    # the fixed-in weight). The max with the incumbent is REQUIRED: the <=
    # fixing rule can exclude the greedy optimum, which is preserved only
    # via the incumbent (verified: without the max, 5/20 p1 cases were low).
    ctw = 0
    ctv = 0
    cmax = 0
    for w, v in core:
        ctw += w
        ctv += v
        if w > cmax:
            cmax = w
    return max(best_inc, fixed_v + dispatch(core, W - fixed_w, ctw, ctv, cmax))


def solve_all(data):
    nums = list(map(int, data.split()))
    if not nums:
        return []
    t = nums[0]
    idx = 1
    out = []
    for _ in range(t):
        n = nums[idx]
        W = nums[idx + 1]
        idx += 2
        items = []
        for _ in range(n):
            items.append((nums[idx], nums[idx + 1]))
            idx += 2
        out.append(solve_case(items, W))
    return out


def main(argv):
    # The grader mounts the case at /input and reads /output in its container,
    # but the local process driver passes stand-in dirs via env vars instead.
    # The house starter does os.environ.get('MAKEFUN_INPUT_DIR', '/input');
    # hardcoding /input scores 0/4 under grade-local --driver process
    # (verified 8 Dec 2026: identical 0/4, result_sha256 40ff805a, on two runs).
    in_dir = argv[1] if len(argv) > 1 else os.environ.get('MAKEFUN_INPUT_DIR', '/input')
    out_dir = argv[2] if len(argv) > 2 else os.environ.get('MAKEFUN_OUTPUT_DIR', '/output')
    names = sorted(os.listdir(in_dir))
    if not names:
        return 1
    name = names[0]
    with open(os.path.join(in_dir, name), 'rb') as fh:
        data = fh.read()
    answers = solve_all(data)
    os.makedirs(out_dir, exist_ok=True)
    out_id = name[:-3] if name.endswith('.in') else name
    with open(os.path.join(out_dir, out_id + '.out'), 'w') as fh:
        fh.write('\n'.join(map(str, answers)) + '\n')
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
