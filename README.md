# AirportSurfaceGraph-13 (ASG-13)

[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B-3776AB.svg)](requirements.txt)

Official benchmark code and reproducible evaluation suite for:

> **AirportSurfaceGraph-13: A Multi-Airport Resource and Controlled Benchmark for Runway–Taxiway Network Reconstruction**  
> Lunjun Fan, Haiming Zhang, Peng Chen, Di Wang, Wei Li, Guorui Ma  
> *State Key Laboratory of Information Engineering in Surveying, Mapping and Remote Sensing (LIESMARS), Wuhan University*  
> Submitted to *Remote Sensing* (MDPI), 2026.

---

## Overview

**AirportSurfaceGraph-13 (ASG-13)** formulates continuous runway–taxiway network reconstruction from remote-sensing functional-surface predictions across **13 U.S. civilian airports** (5 development airports + 8 held-out evaluation airports; 1,093 retained tiles covering 286.52 km²; 2,741 reference nodes, 3,764 edges, and 652.38 km of surface network derived from public NAIP/FAA sources).

This repository provides:
- **Core Graph Extraction & Reconstruction Modules (`src/`)**:
  - `p2s_graph.py`: Skeletonization and typed runway–taxiway graph extraction.
  - `p2s_corridor_restore.py` & `p2s_axis_repair.py`: Corridor-constrained topological gap restoration and directional axis repair.
  - `p2s_samroad_toponet.py`: Adapted neural graph decoder (`SAM-Road TopoNet`, trained exclusively on 5 development airports with zero-leakage evaluation on 8 held-out airports).
  - `p2s_evaluate_scene_graph.py`: Frozen scene-graph evaluator computing spatial Typed F1, precision, recall, and path connectivity metrics.
  - `p2s_validate_rs_resource.py`: Structural and SHA-256 integrity validator for the ASG-13 resource layout.
- **Deterministic Benchmark Reproduction (`reproducibility/`)**:
  - Verifies 30 input files via SHA-256 (`sha256.json`), reproduces all 9 manuscript tables (148 rows) and 24 paired airport-level bootstrap comparisons (`100,000` iterations, seed `20261119`), plus Pareto frontier analysis between `Decoupled` (Typed F1 `0.8806`) and `TopoNet+PGR` (Path `0.7381`, +0.0290 over Direct, 8/8 airports positive, `p = 0.0078`).

---

## Quick Verification

```bash
pip install -r requirements.txt
cd reproducibility
python -B verify.py
python -B check_tables.py --out replay.json
python -B frontier.py frontier_check.json
```

All three scripts run fully offline on CPU and match the audited reference outputs in `reproducibility/verified/`.

---

## Repository Structure

```text
AirportSurfaceGraph-13/
├── src/
│   ├── p2s_graph.py                  # Typed surface-graph construction
│   ├── p2s_corridor_restore.py       # Corridor-based topological restoration
│   ├── p2s_axis_repair.py            # Directional geometric gap repair
│   ├── p2s_samroad_toponet.py        # External neural decoder baseline (TopoNet)
│   ├── p2s_evaluate_scene_graph.py   # Frozen scene-graph & path evaluator
│   └── p2s_validate_rs_resource.py   # Resource integrity validator
├── reproducibility/
│   ├── verify.py                     # SHA-256 manifest verifier
│   ├── check_tables.py               # 9-table & 24-paired-comparison verifier
│   ├── frontier.py                   # Pareto frontier paired analysis
│   ├── data/                         # Per-airport benchmark & ablation CSV/JSONs
│   ├── tables/                       # Manuscript LaTeX table references
│   └── verified/                     # Verified reference outputs
├── third_party/
│   └── SAM_ROAD_LICENSE              # Third-party license for SAM-Road TopoNet adaptation
├── requirements.txt
└── LICENSE
```

---

## Citation

```bibtex
@article{fan2026airportsurfacegraph13,
  title   = {AirportSurfaceGraph-13: A Multi-Airport Resource and Controlled Benchmark for Runway--Taxiway Network Reconstruction},
  author  = {Fan, Lunjun and Zhang, Haiming and Chen, Peng and Wang, Di and Li, Wei and Ma, Guorui},
  journal = {Remote Sensing (Under Review)},
  year    = {2026}
}
```

## License

Our code is released under the [MIT License](LICENSE). Third-party license notices for the adapted SAM-Road TopoNet component are included in [`third_party/SAM_ROAD_LICENSE`](third_party/SAM_ROAD_LICENSE).
