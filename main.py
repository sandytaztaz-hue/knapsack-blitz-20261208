"""Exact 0/1 knapsack solver for make.fun's "0/1 Knapsack Blitz".

Reads a batch of cases from /input/<id>.in, writes one optimal value per
case to /output/<id>.out. Standard library only.

Per case the solver filters to usable items (weight <= W, value > 0),
answers immediately when everything fits, then picks the cheapest exact
method the case's bound allows:

  * capacity DP  -- values packed 48 bits per capacity into one bigint,
    SWAR style (benchmarked ~5x faster than list-slice DP at every W);
  * value DP    -- min weight per value, same slice trick;
  * meet in the middle (n <= 30, huge W and huge values);
  * a Pareto-frontier fallback, only if no bound above applies.

Exactness pruning: for many items with a small W, a per-weight cap
(at most floor(W/w) items of weight w can fit). Note there is NO
dominance prune: dropping every item a lighter-or-equal item dominates
is wrong for 0/1 knapsack, since the lighter item can be used only
once and an optimum may need several dominated items.
"""

import os
import sys
from bisect import bisect_right

INF = 10 ** 30
INF_COST = 1 << 62
SWAR_MIN_W = 0  # benchmarked: packed SWAR beats list slices at every W
# (1.2x at W=1 up to 5.7x at W=2000, still faster at W=2,000,000),
# so capacity DP always uses dp_cap_swar; dp_cap_list stays as the
# verified reference implementation used by the bench scripts.


def dp_cap_list(items, W):
    """Capacity DP, slice-vectorised. dp[c] = best value with weight <= c."""
    dp = [0] * (W + 1)
    for w, v in items:
        add = v.__add__
        dp[w:] = list(map(max, dp[w:], map(add, dp[:W + 1 - w])))
    return dp[W]


def dp_cap_swar(items, W):
    """Capacity DP packed into one bigint, 48 bits per capacity limb.

    Limb i holds the best value with weight <= i, always < 2**47 (total
    value <= 2e13), so the guard bit at position 47 of each limb never
    borrows across limbs and the mask below selects exactly the limbs
    where the shifted candidate beats the current value.
    """
    K = 48
    ONES = (1 << K) - 1
    MASK = (1 << (K * (W + 1))) - 1
    R = MASK // ONES
    H = R << 47
    dp = 0
    for w, v in items:
        kw = K * w
        # add v to limbs 0..W-w, then shift up by w: limb i gets
        # dp[i-w] + v for i >= w, 0 below w; no limb ever reaches 2**47
        sh = ((dp + v * (R >> kw)) << kw) & MASK
        M = (((sh | H) - dp) & H)
        S = (M >> 47) * ONES
        dp ^= (dp ^ sh) & S
    return (dp >> (K * W)) & ONES


def dp_cap(items, W):
    if W >= SWAR_MIN_W:
        return dp_cap_swar(items, W)
    return dp_cap_list(items, W)


def dp_val(items, W):
    """Value DP: dp[x] = min weight achieving value exactly x."""
    V = 0
    for _, v in items:
        V += v
    dp = [INF] * (V + 1)
    dp[0] = 0
    for w, v in items:
        add = w.__add__
        dp[v:] = list(map(min, dp[v:], map(add, dp[:V + 1 - v])))
    for v in range(V, -1, -1):
        if dp[v] <= W:
            return v
    return 0


def _enum_half(part, W):
    subs = [(0, 0)]
    for w, v in part:
        subs += [(a + w, b + v) for a, b in subs if a + w <= W]
    return subs


def mitm(items, W):
    """Meet in the middle for n <= ~34 with huge W and huge values."""
    h = len(items) // 2
    first = _enum_half(items[:h], W)
    second = _enum_half(items[h:], W)
    second.sort()
    ws = []
    bv = []
    best = -1
    for w, v in second:
        if v > best:
            best = v
            ws.append(w)
            bv.append(v)
    ans = 0
    for w1, v1 in first:
        if w1 > W:
            continue
        i = bisect_right(ws, W - w1) - 1
        if i >= 0:
            s = v1 + bv[i]
            if s > ans:
                ans = s
    return ans


def pareto(items, W):
    """Pareto-frontier DP. Exact fallback when no other bound applies."""
    front = [(0, 0)]
    for w, v in items:
        new = [(fw + w, fv + v) for fw, fv in front if fw + w <= W]
        merged = sorted(front + new)
        pr = []
        mv = -1
        for fw, fv in merged:
            if fv > mv:
                mv = fv
                pr.append((fw, fv))
        front = pr
    return front[-1][1] if front else 0


def solve_case(items, W, sumw, sumv):
    """items: usable (w <= W, v > 0) pairs; sumw/sumv precomputed sums."""
    n = len(items)
    if n == 0 or W == 0:
        return 0
    if sumw <= W:
        return sumv
    # No dominance prune: dropping every item that a lighter-or-equal
    # item dominates is WRONG for 0/1 knapsack (the lighter item can be
    # used only once, so an optimum may need several dominated items).
    if n > 1000 and W <= 5000:
        # Per-weight cap: at most W//w items of weight w can fit; keep
        # the top-valued ones. Exact by an exchange argument within the
        # weight class.
        items.sort(key=lambda t: (t[0], -t[1]))
        capped = []
        cw = -1
        cnt = 0
        lim = 0
        for w, v in items:
            if w != cw:
                cw = w
                cnt = 0
                lim = W // w
            if cnt < lim:
                cnt += 1
                capped.append((w, v))
        if len(capped) < n:
            items = capped
            n = len(items)
            sumw = 0
            sumv = 0
            for w, v in items:
                sumw += w
                sumv += v
            if sumw <= W:
                return sumv
    cap_cost = n * W if n * W <= 2000000 else INF_COST
    val_cost = n * sumv if n * sumv <= 2000000 else INF_COST
    mitm_cost = (1 << (n // 2 + 1)) * 8 if n <= 34 else INF_COST
    if cap_cost <= val_cost and cap_cost <= mitm_cost:
        return dp_cap(items, W)
    if val_cost <= mitm_cost:
        return dp_val(items, W)
    if mitm_cost != INF_COST:
        return mitm(items, W)
    return pareto(items, W)


def main():
    names = sorted(os.listdir('/input'))
    name = names[0]
    inpath = '/input/' + name
    cid = name[:-3] if name.endswith('.in') else name
    with open(inpath, 'rb') as f:
        data = f.read()
    nums = list(map(int, data.split()))
    out = []
    ap = out.append
    i = 1
    T = nums[0]
    for _ in range(T):
        N = nums[i]
        W = nums[i + 1]
        i += 2
        items = []
        sumw = 0
        sumv = 0
        iap = items.append
        for _ in range(N):
            w = nums[i]
            v = nums[i + 1]
            i += 2
            if w <= W and v:
                iap((w, v))
                sumw += w
                sumv += v
        ap(str(solve_case(items, W, sumw, sumv)))
    os.makedirs('/output', exist_ok=True)
    with open('/output/' + cid + '.out', 'wb') as f:
        f.write(('\n'.join(out) + '\n').encode())


if __name__ == '__main__':
    main()
