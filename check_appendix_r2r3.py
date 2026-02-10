#!/usr/bin/env python3
"""
check_appendix.py

A small validator for the explicit constructions listed in
  - r2_n_4_to_21.txt
  - r3_n_9_to_24.txt

Expected input format (repeated blocks):
  A construction showing that for r=3 and n=9, one has g(n,r)=n-3:

  Layers used: [2, 3, 4, 5, 6, 7]

  Layer  2: {1,2}, {1,3}, {1,4}
  Layer  3: {1,5,6}, {1,5,7}, {1,5,8}
  ...

IMPORTANT:
- This script checks the "exactly r on each occurring level" condition:
  for every size t that occurs, there are exactly r DISTINCT sets of size t.

How to run (Windows / macOS / Linux):
1) Put this .py file and the .txt file(s) in the SAME folder.
2) Open a terminal in that folder and run:
     python check_appendix.py
   or specify the file explicitly:
     python check_appendix.py r3_n_9_to_24.txt
     python check_appendix.py r2_n_4_to_21.txt
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import re
import sys
from typing import Dict, List, Optional, Set, Tuple


@dataclass
class Construction:
    n: int
    r: int
    # All sets in the family (flattened)
    family: List[Set[int]]
    # Optional: "Layers used: [...]" as given in the txt (if present)
    layers_used_declared: Optional[List[int]]
    # Parsed layer -> list of sets shown on that layer (useful for diagnostics)
    layer_to_sets: Dict[int, List[Set[int]]]


class AntichainValidator:
    """
    Validator for a text file containing multiple constructions.

    The checks correspond to:
      (i) Antichain: no strict containment A ⊂ B between distinct sets.
      (ii) Exact multiplicity: for every occurring size t, exactly r distinct sets have size t.
      (iii) Level-count claim: |{ |A| : A in F }| == n - 3 (the claimed g(n,r)=n-3 for that construction).
    """

    # Block header example:
    # "A construction showing that for r=3 and n=9, one has g(n,r)=n-3:"
    _HEADER_RE = re.compile(
        r"A construction showing that for\s+r=(\d+)\s+and\s+n=(\d+)",
        flags=re.IGNORECASE,
    )

    # "Layers used: [2, 3, 4, 5, 6, 7]"
    _LAYERS_USED_RE = re.compile(
        r"Layers used:\s*\[([0-9,\s]+)\]",
        flags=re.IGNORECASE,
    )

    # Robust layer parsing: capture everything after "Layer t:" up to the next "Layer ..." or end-of-block.
    # This works even if long lines are wrapped across multiple physical lines.
    _LAYER_BLOCK_RE = re.compile(
        r"^\s*Layer\s*(\d+)\s*:\s*(.*?)(?=^\s*Layer\s*\d+\s*:|\Z)",
        flags=re.MULTILINE | re.DOTALL,
    )

    # Capture a single set "{ ... }" inside a layer-body
    _SET_BRACES_RE = re.compile(r"\{([^}]*)\}")

    def __init__(self, file_path: Path):
        self.file_path = file_path
        self.constructions: List[Construction] = []

    def parse_file(self) -> None:
        """
        Parse the text file into a list of Construction objects.

        Notes on robustness:
        - We split by lookahead on the repeated header phrase.
        - We only parse sets that appear within "Layer t: ..." sections.
          This avoids accidentally grabbing other brace-like content.
        """
        try:
            content = self.file_path.read_text(encoding="utf-8")
        except FileNotFoundError:
            raise FileNotFoundError(f"Input file not found: {self.file_path}")

        blocks = re.split(r"(?=A construction showing that)", content)

        for block in blocks:
            if not block.strip():
                continue

            header_match = self._HEADER_RE.search(block)
            if not header_match:
                # Skip anything that is not a properly formatted construction block.
                continue

            r = int(header_match.group(1))
            n = int(header_match.group(2))

            # Optional: parse declared "Layers used: [...]"
            layers_used_declared: Optional[List[int]] = None
            layers_used_match = self._LAYERS_USED_RE.search(block)
            if layers_used_match:
                layers_used_declared = [
                    int(x) for x in re.findall(r"\d+", layers_used_match.group(1))
                ]

            layer_to_sets: Dict[int, List[Set[int]]] = {}
            family: List[Set[int]] = []

            # Parse each Layer section
            for m in self._LAYER_BLOCK_RE.finditer(block):
                layer = int(m.group(1))
                body = m.group(2)

                sets_here: List[Set[int]] = []
                for inside in self._SET_BRACES_RE.findall(body):
                    nums = [int(x) for x in re.findall(r"\d+", inside)]
                    sets_here.append(set(nums))

                if sets_here:
                    layer_to_sets[layer] = sets_here
                    family.extend(sets_here)

            self.constructions.append(
                Construction(
                    n=n,
                    r=r,
                    family=family,
                    layers_used_declared=layers_used_declared,
                    layer_to_sets=layer_to_sets,
                )
            )

    # --------------------------
    # Individual checks
    # --------------------------

    @staticmethod
    def check_elements_in_range(family: List[Set[int]], n: int) -> Tuple[bool, str]:
        """All elements must lie in {1,2,...,n}."""
        for A in family:
            for x in A:
                if x < 1 or x > n:
                    return False, f"Element out of range [1,{n}]: found {x} in set {sorted(A)}"
        return True, "Pass"

    @staticmethod
    def check_distinct_sets(family: List[Set[int]]) -> Tuple[bool, str]:
        """
        The problem statement says 'different A's' on each level.
        This implies the listed sets should be pairwise distinct (no duplicates).
        """
        seen = set()
        for A in family:
            fz = frozenset(A)
            if fz in seen:
                return False, f"Duplicate set found: {sorted(A)}"
            seen.add(fz)
        return True, "Pass"

    @staticmethod
    def check_antichain(family: List[Set[int]]) -> Tuple[bool, str]:
        """
        Antichain condition: no strict containment A ⊂ B between distinct sets.

        We assume duplicates are checked elsewhere. Here we only test strict subset.
        """
        # Sort by size to reduce unnecessary comparisons
        indexed = sorted(enumerate(family), key=lambda p: len(p[1]))
        for i in range(len(indexed)):
            idx_i, A = indexed[i]
            for j in range(i + 1, len(indexed)):
                idx_j, B = indexed[j]
                if len(A) == len(B):
                    continue
                # Since sizes are nondecreasing, only A ⊂ B is possible, not the other way round.
                if A < B:  # strict subset
                    return False, f"Containment found: set #{idx_i} {sorted(A)} ⊂ set #{idx_j} {sorted(B)}"
        return True, "Pass"

    @staticmethod
    def exact_size_counts(family: List[Set[int]]) -> Dict[int, int]:
        """Return a dict size -> number of sets of that size."""
        counts: Dict[int, int] = {}
        for A in family:
            t = len(A)
            counts[t] = counts.get(t, 0) + 1
        return counts

    @staticmethod
    def check_exact_multiplicity(size_counts: Dict[int, int], r: int) -> Tuple[bool, str]:
        """
        'Exactly r different A's of size t' for every occurring t.
        That means: for every t in size_counts, we must have size_counts[t] == r.
        """
        for t, c in sorted(size_counts.items()):
            if c != r:
                return False, f"Level {t} has multiplicity {c} (required exactly {r})"
        return True, "Pass"

    @staticmethod
    def check_levels_count(distinct_sizes: Set[int], n: int) -> Tuple[bool, str]:
        """Check |distinct_sizes| == n - 3."""
        count = len(distinct_sizes)
        target = n - 3
        if count == target:
            return True, f"Pass ({count} levels)"
        return False, f"Found {count} levels, expected exactly {target}"

    @staticmethod
    def check_layers_used_consistency(
        layers_used_declared: Optional[List[int]],
        distinct_sizes: Set[int],
    ) -> Tuple[bool, str]:
        """
        If the input block declares 'Layers used: [...]', check it matches the actual sizes.
        """
        if layers_used_declared is None:
            return True, "N/A"
        declared_set = set(layers_used_declared)
        if declared_set != distinct_sizes:
            missing = sorted(declared_set - distinct_sizes)
            extra = sorted(distinct_sizes - declared_set)
            return (
                False,
                f"Declared layers != actual sizes. Missing={missing}, Extra={extra}",
            )
        return True, "Pass"

    @staticmethod
    def check_total_count(family: List[Set[int]], n: int, r: int) -> Tuple[bool, str]:
        """
        If |distinct sizes| == n-3 and each occurring size has exactly r sets,
        then total number of sets must be r*(n-3).
        """
        expected = r * (n - 3)
        if len(family) != expected:
            return False, f"Total sets = {len(family)}, expected {expected} (= r*(n-3))"
        return True, "Pass"

    # --------------------------
    # Main runner
    # --------------------------

    def run_validation(self) -> None:
        self.parse_file()

        print(f"Input file: {self.file_path}")
        print(f"Found {len(self.constructions)} constructions.\n")

        header = (
            f"{'n':<4} | {'r':<3} | {'Range':<6} | {'Distinct':<8} | {'Antichain':<9} | "
            f"{'Exact mult':<10} | {'|levels|=n-3':<12} | {'Layers used':<10} | {'Total':<6} | Result"
        )
        print(header)
        print("-" * len(header))

        for c in self.constructions:
            size_counts = self.exact_size_counts(c.family)
            distinct_sizes = set(size_counts.keys())

            ok_range, msg_range = self.check_elements_in_range(c.family, c.n)
            ok_distinct, msg_distinct = self.check_distinct_sets(c.family)
            ok_antichain, msg_antichain = self.check_antichain(c.family)
            ok_mult, msg_mult = self.check_exact_multiplicity(size_counts, c.r)
            ok_levels, msg_levels = self.check_levels_count(distinct_sizes, c.n)
            ok_layers_used, msg_layers_used = self.check_layers_used_consistency(
                c.layers_used_declared, distinct_sizes
            )

            # Only meaningful if multiplicity & level count are correct
            if ok_mult and ok_levels:
                ok_total, msg_total = self.check_total_count(c.family, c.n, c.r)
            else:
                ok_total, msg_total = True, "N/A"

            all_ok = all(
                [
                    ok_range,
                    ok_distinct,
                    ok_antichain,
                    ok_mult,
                    ok_levels,
                    ok_layers_used,
                    ok_total,
                ]
            )

            print(
                f"{c.n:<4} | {c.r:<3} | {('OK' if ok_range else 'FAIL'):<6} | "
                f"{('OK' if ok_distinct else 'FAIL'):<8} | {('OK' if ok_antichain else 'FAIL'):<9} | "
                f"{('OK' if ok_mult else 'FAIL'):<10} | {('OK' if ok_levels else 'FAIL'):<12} | "
                f"{('OK' if ok_layers_used else 'FAIL'):<10} | {('OK' if ok_total else 'FAIL'):<6} | "
                f"{'✅ VALID' if all_ok else '❌ INVALID'}"
            )

            if not all_ok:
                # Print detailed diagnostics in a stable order
                if not ok_range:
                    print(f"   - Range error: {msg_range}")
                if not ok_distinct:
                    print(f"   - Distinctness error: {msg_distinct}")
                if not ok_antichain:
                    print(f"   - Antichain error: {msg_antichain}")
                if not ok_mult:
                    print(f"   - Multiplicity error: {msg_mult}")
                    print(f"     (size_counts = {dict(sorted(size_counts.items()))})")
                if not ok_levels:
                    print(f"   - Level-count error: {msg_levels}")
                    print(f"     (distinct sizes = {sorted(distinct_sizes)})")
                if not ok_layers_used:
                    print(f"   - Layers-used mismatch: {msg_layers_used}")
                if not ok_total:
                    print(f"   - Total-count error: {msg_total}")
                print("")


def pick_default_txt(script_path: Path) -> Path:
    """
    Choose a default txt file from the script folder.
    We try r3 first, then r2.
    """
    candidates = [
        script_path.with_name("r3_n_9_to_24.txt"),
        script_path.with_name("r2_n_4_to_21.txt"),
    ]
    for p in candidates:
        if p.exists():
            return p
    # Fall back to r3 name (will trigger a helpful error later)
    return candidates[0]


if __name__ == "__main__":
    script_path = Path(__file__).resolve()
    script_dir = script_path.parent

    # If the user passes a file path, validate ONLY that file.
    # Otherwise, by default validate BOTH known txt files if they exist.
    if len(sys.argv) >= 2:
        txt_files = [Path(sys.argv[1]).expanduser().resolve()]
    else:
        # Default behavior: run all existing known txt files in the same folder as this script.
        candidates = [
            script_dir / "r2_n_4_to_21.txt",
            script_dir / "r3_n_9_to_24.txt",
        ]
        txt_files = [p for p in candidates if p.exists()]

        # If neither of the standard names exists, fall back to a helpful error.
        if not txt_files:
            print("Error: no input txt file found.")
            print("  Expected at least one of:")
            print(f"   - {candidates[0].name}")
            print(f"   - {candidates[1].name}")
            print("  Script folder:", script_dir)
            print("  Current working dir:", Path.cwd())
            sys.exit(1)

    # Validate each selected txt file.
    for i, txt_path in enumerate(txt_files, start=1):
        if not txt_path.exists():
            print("Error: txt file not found.")
            print("  Tried:", txt_path)
            print("  Script folder:", script_dir)
            print("  Current working dir:", Path.cwd())
            sys.exit(1)

        print(f"\n=== [{i}/{len(txt_files)}] Validating: {txt_path.name} ===\n")
        validator = AntichainValidator(txt_path)
        validator.run_validation()

        if i != len(txt_files):
            print("\n" + "=" * 90 + "\n")

