# EP776: Antichains with Multiplicity — data & scripts

This repository contains the computational data and verification scripts accompanying a paper by Yixin He and me: <a href="https://arxiv.org/abs/2602.09803">arXiv:2602.09803</a>.

The goal of these files is to make the appendix constructions and the small-`r` computational checks fully reproducible.

---

## Contents

### Data files

- **`2r_plus_5_r_4_to_10.txt`**  
  Explicit constructions (for multiple values of `r`, in the range `r=4,...,10`) used in the paper.  
  These are “human-readable” listings of the chosen levels and the corresponding families of sets.

- **`r2_n_4_to_21.txt`**  
  Appendix constructions / witnesses for the `r=2` small-`n` range (as cited in the paper).

- **`r3_n_9_to_24.txt`**  
  Appendix constructions / witnesses for the `r=3` small-`n` range (as cited in the paper).

### Python scripts

- **`antichain_solver_one_based.py`**  
  A solver / generator used to search for constructions under the paper’s conventions (one-based ground set labels).

- **`check_appendix_r2r3.py`**  
  A validator for the appendix construction files `r2_n_4_to_21.txt` and `r3_n_9_to_24.txt`.  
  It parses the text format and checks (i) antichain property, (ii) level multiplicity (exactly `r` on every occurring level, matching the “= r” convention), and (iii) the number of distinct occurring sizes (e.g. `n-3` in the relevant ranges).

- **`check_g_8_3.py`**  
  An exhaustive check used in the paper for the specific small case `g(8,3)`.

---

## Quick start (recommended)

### Step 1: Put files in one folder
Place the following files in the **same folder** (e.g. a folder on your Desktop):

- `check_appendix_r2r3.py`
- `r2_n_4_to_21.txt`
- `r3_n_9_to_24.txt`

### Step 2: Run
Open a terminal **in that folder** and run:

```bash
python check_appendix_r2r3.py
