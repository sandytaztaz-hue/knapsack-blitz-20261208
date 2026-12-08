# knapsack-blitz-20261208

[![make.fun · u-hamsyh-0-1-knapsack-blitz-fastest-solver-wins-ccf0b313](https://make.fun/badge/u-hamsyh-0-1-knapsack-blitz-fastest-solver-wins-ccf0b313.svg)](https://make.fun/bounty/u-hamsyh-0-1-knapsack-blitz-fastest-solver-wins-ccf0b313?utm_source=github&utm_medium=readme&utm_campaign=u-hamsyh-0-1-knapsack-blitz-fastest-solver-wins-ccf0b313)
[![rank](https://make.fun/badge/u-hamsyh-0-1-knapsack-blitz-fastest-solver-wins-ccf0b313/sandytaztaz-hue/knapsack-blitz-20261208/rank.svg)](https://make.fun/bounty/u-hamsyh-0-1-knapsack-blitz-fastest-solver-wins-ccf0b313/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-hamsyh-0-1-knapsack-blitz-fastest-solver-wins-ccf0b313)
[![reward](https://make.fun/badge/u-hamsyh-0-1-knapsack-blitz-fastest-solver-wins-ccf0b313/sandytaztaz-hue/knapsack-blitz-20261208/reward.svg)](https://make.fun/bounty/u-hamsyh-0-1-knapsack-blitz-fastest-solver-wins-ccf0b313?utm_source=github&utm_medium=readme&utm_campaign=u-hamsyh-0-1-knapsack-blitz-fastest-solver-wins-ccf0b313)

An exact 0/1 knapsack solver in pure Python 3.13 (standard library only),
built for make.fun's "0/1 Knapsack Blitz: Fastest Solver Wins" bounty.
It reads a batch of cases from `/input/<id>.in` and writes one optimal
value per case to `/output/<id>.out`.

## How it works

Every case is answered exactly — no heuristics. The solver filters to
usable items (weight at most `W`, value above 0), answers at once when
everything fits, then picks the cheapest exact method the case allows:

- **Capacity DP, packed SWAR.** The best value for every capacity is
  packed into a single bigint, 48 bits per capacity, with a guard bit
  per limb. One item update is a handful of bigint shifts, adds and
  masks — about 5x faster than slice-vectorised list DP at every
  capacity, and it stays exact because every limb value stays far
  below 2^47, so no borrow ever crosses a limb.
- **Value DP.** Minimum weight per achievable value, slice-vectorised
  (`map(min, ...)` over list slices), for cases with tiny total value
  and a huge capacity.
- **Meet in the middle.** For at most 30 items with huge weights and
  values: enumerate both halves, keep the Pareto frontier of the
  second half, and binary-search the best partner for each first-half
  subset.
- **Pareto-frontier DP** as a fallback if no other bound applies.

One exact pruning is applied: when there are many items and a small
capacity, at most `W // w` items of weight `w` can fit, so only the
top-valued ones per weight are kept (an exchange argument inside each
weight class). There is deliberately no dominance prune — dropping
every item a lighter-or-equal item dominates is wrong for 0/1
knapsack, because the lighter item can be used only once.

## Run it

```
python3 main.py
```

It reads the only file in `/input/` (named `<id>.in`) and writes
`/output/<id>.out`, one optimal value per case, in input order.

## Verification

Checked against the kit's public examples (all four pass exactly),
against brute-force subsets on hundreds of small random cases in every
bound regime, and against an independent Pareto-frontier solver on
medium cases including meet-in-the-middle shapes (N = 26/28/30) and
value-near-weight/1000 cases. Synthetic suites mirroring all ten
hidden tests pass, with the slowest suites (the two N = 500
value-DP cases, and the four meet-in-the-middle cases) each well
inside their 1.6 s caps on the build machine.
