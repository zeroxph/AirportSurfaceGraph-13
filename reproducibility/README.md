# Benchmark Reproduction Guide (AirportSurfaceGraph-13)

Verified offline with Python 3.11+ and NumPy. All scripts read relative paths within this directory and require no GPU or network access.

## Run

```bash
python -B verify.py
python -B check_tables.py --out replay.json
python -B frontier.py frontier_check.json
```

- `verify.py`: Checks SHA-256 digests of all 30 files listed in `sha256.json`.
- `check_tables.py`: Reproduces all 9 manuscript tables (148 rows) and 24 paired airport-level bootstrap comparisons (100,000 iterations, seed `20261119`) across 13 airports (5 development + 8 held-out).
- `frontier.py`: Reproduces the paired Pareto frontier comparison between `Decoupled` and `TopoNet+PGR`.
