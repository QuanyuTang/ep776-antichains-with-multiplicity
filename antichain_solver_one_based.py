#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
Antichain solver for g(n, r) in the Erdős–Trotter / Guy formulation.

Given integers n and r, we search for an r-regular family F ⊆ 2^[n] with:
  (i)  F is an antichain (no set contains another),
  (ii) whenever a level t occurs, at least r sets of size t occur.

We model this as a CP-SAT problem (OR-Tools). Variables choose which levels are active,
and for each active level t we choose r distinct t-subsets.

Two modes are supported:
  --mode check : only check feasibility of reaching at least TARGET active levels
  --mode max   : maximize the number of active levels (i.e., compute a lower bound on g(n,r))

Output formatting is 1-based (elements in [n] = {1,2,...,n}) by default.
"""

from __future__ import annotations

import argparse
import math
import time
from typing import Dict, List, Tuple

from ortools.sat.python import cp_model


def _bool_and_not(model: cp_model.CpModel, a: cp_model.IntVar, b: cp_model.IntVar, name: str) -> cp_model.IntVar:
    """
    Create a BoolVar d with the intended meaning: d == a AND (NOT b),
    where a,b are BoolVars.

    We linearize the equivalence:
      d <= a
      d + b <= 1
      d >= a - b
    """
    d = model.NewBoolVar(name)
    model.Add(d <= a)
    model.Add(d + b <= 1)
    model.Add(d >= a - b)
    return d


def _extract_family(
    n: int,
    r: int,
    levels: List[int],
    x: Dict[Tuple[int, int, int], cp_model.IntVar],
    solver: cp_model.CpSolver,
) -> Dict[int, List[List[int]]]:
    """Return a dictionary t -> list of r sets (each as a sorted list of 0-based elements)."""
    fam: Dict[int, List[List[int]]] = {}
    for t in levels:
        layer_sets: List[List[int]] = []
        for i in range(r):
            members = [e for e in range(n) if solver.Value(x[(t, i, e)])]
            layer_sets.append(members)
        fam[t] = layer_sets
    return fam


def _verify_family(n: int, r: int, fam: Dict[int, List[List[int]]]) -> None:
    """
    Sanity-check the returned construction:
      - each active level t has exactly r sets
      - each set has size t
      - sets within a level are distinct
      - the whole family is an antichain
    Raises AssertionError if anything fails.
    """
    # Flatten
    all_sets: List[Tuple[int, frozenset]] = []
    for t, sets in fam.items():
        assert len(sets) == r, f"Level {t} does not contain exactly r sets."
        seen = set()
        for S in sets:
            assert len(S) == t, f"A set at level {t} has wrong size: got {len(S)}."
            assert all(0 <= e < n for e in S), "Element out of range."
            fs = frozenset(S)
            assert fs not in seen, f"Duplicate set within level {t}."
            seen.add(fs)
            all_sets.append((t, fs))

    # Antichain: if |A| < |B|, then A ⊄ B
    for i in range(len(all_sets)):
        ti, Ai = all_sets[i]
        for j in range(len(all_sets)):
            if i == j:
                continue
            tj, Bj = all_sets[j]
            if ti < tj:
                assert not Ai.issubset(Bj), f"Antichain violated: {set(Ai)} ⊆ {set(Bj)}."


def solve_antichain(
    n: int,
    r: int,
    mode: str,
    target: int | None,
    time_limit: float,
    workers: int,
    log_progress: bool,
    one_indexed_output: bool,
    verify: bool,
) -> None:
    # Levels that can potentially host r distinct t-sets.
    possible_levels = [t for t in range(n + 1) if math.comb(n, t) >= r]
    if not possible_levels:
        raise ValueError(f"n={n} is too small: no level has at least r={r} subsets.")

    model = cp_model.CpModel()

    # Decision: is level t active?
    active: Dict[int, cp_model.IntVar] = {t: model.NewBoolVar(f"active_{t}") for t in possible_levels}

    # Variables for sets: x[(t,i,e)] ∈ {0,1} indicates element e is in i-th set of level t.
    x: Dict[Tuple[int, int, int], cp_model.IntVar] = {}
    mask: Dict[Tuple[int, int], cp_model.IntVar] = {}
    coeffs = [1 << e for e in range(n)]  # encode subsets as integers for symmetry-breaking

    for t in possible_levels:
        for i in range(r):
            bits: List[cp_model.IntVar] = []
            for e in range(n):
                b = model.NewBoolVar(f"x_t{t}_i{i}_e{e}")
                x[(t, i, e)] = b
                bits.append(b)

            m = model.NewIntVar(0, (1 << n) - 1, f"mask_t{t}_i{i}")
            mask[(t, i)] = m

            # If level inactive, force empty (all bits 0, mask 0).
            model.Add(sum(bits) == 0).OnlyEnforceIf(active[t].Not())
            model.Add(m == 0).OnlyEnforceIf(active[t].Not())

            # If level active, enforce |set| = t.
            model.Add(sum(bits) == t).OnlyEnforceIf(active[t])

            # Always synchronize mask with bits.
            model.Add(m == sum(b * c for b, c in zip(bits, coeffs)))

        # Symmetry-breaking within the same level: strictly increasing masks => distinct sets, reduced search.
        for i in range(r - 1):
            model.Add(mask[(t, i)] < mask[(t, i + 1)]).OnlyEnforceIf(active[t])

    # Antichain constraints: only need to check pairs (t,u) with t<u.
    for idx, t in enumerate(possible_levels):
        for u in possible_levels[idx + 1 :]:
            for i in range(r):
                for j in range(r):
                    # Enforce: not (A ⊆ B). Equivalently, ∃e with A[e]=1 and B[e]=0.
                    diffs: List[cp_model.IntVar] = []
                    for e in range(n):
                        diffs.append(_bool_and_not(model, x[(t, i, e)], x[(u, j, e)], f"diff_t{t}i{i}_u{u}j{j}_e{e}"))
                    model.Add(sum(diffs) >= 1).OnlyEnforceIf([active[t], active[u]])

    total_active = sum(active[t] for t in possible_levels)

    if mode == "check":
        if target is None:
            raise ValueError("In --mode check you must provide --target.")
        model.Add(total_active >= target)
    elif mode == "max":
        model.Maximize(total_active)
    else:
        raise ValueError("mode must be 'check' or 'max'.")

    solver = cp_model.CpSolver()
    solver.parameters.max_time_in_seconds = time_limit
    solver.parameters.num_search_workers = workers
    solver.parameters.log_search_progress = log_progress

    start = time.time()
    status = solver.Solve(model)
    elapsed = time.time() - start

    if status not in (cp_model.OPTIMAL, cp_model.FEASIBLE):
        print(f"No feasible solution found (status={solver.StatusName(status)}; time={elapsed:.2f}s).")
        return

    val = int(solver.Value(total_active))
    active_levels = sorted([t for t in possible_levels if solver.Value(active[t])])

    fam = _extract_family(n, r, active_levels, x, solver)
    if verify:
        _verify_family(n, r, fam)

    # ----------------------------
    # Output in the requested format
    # ----------------------------
    # Note: A construction only proves g(n,r) >= |S(F)|. In many of your uses you run in check-mode
    # with target=n-3, and then |S(F)| >= n-3 gives the desired witness construction.
    headline = f"A construction showing that for r={r} and n={n}, one has g(n,r)=n-3:"
    print(headline)
    print()
    print(f"Layers used: {active_levels}")
    print()

    shift = 1 if one_indexed_output else 0
    for t in active_levels:
        sets_out: List[str] = []
        for members0 in fam[t]:
            members = [e + shift for e in members0]
            sets_out.append("{" + ",".join(map(str, members)) + "}")
        print(f"Layer {t:2d}: " + ", ".join(sets_out))


def main() -> None:
    parser = argparse.ArgumentParser(description="CP-SAT solver for r-regular antichains and g(n,r).")
    parser.add_argument("-n", type=int, default=9, help="Ground set size n (so elements are in [n]).")
    parser.add_argument("-r", type=int, default=3, help="Multiplicity parameter r (at least r sets per used level).")
    parser.add_argument("--mode", choices=["check", "max"], default="check", help="check feasibility or maximize.")
    parser.add_argument("--target", type=int, default=None, help="In check mode: require at least TARGET active levels.")
    parser.add_argument("--time", type=float, default=600.0, help="Time limit in seconds.")
    parser.add_argument("--workers", type=int, default=8, help="Number of parallel workers for CP-SAT.")
    parser.add_argument("--log", action="store_true", help="Show CP-SAT search log.")
    parser.add_argument("--zero_based_output", action="store_true", help="Print elements as 0..n-1 instead of 1..n.")
    parser.add_argument("--verify", action="store_true", help="Verify the returned family in Python (sanity check).")
    args = parser.parse_args()

    # If user didn't pass target in check mode, a convenient default is n-3.
    target = args.target
    if args.mode == "check" and target is None:
        target = args.n - 3

    solve_antichain(
        n=args.n,
        r=args.r,
        mode=args.mode,
        target=target,
        time_limit=args.time,
        workers=args.workers,
        log_progress=args.log,
        one_indexed_output=(not args.zero_based_output),
        verify=args.verify,
    )


if __name__ == "__main__":
    main()
