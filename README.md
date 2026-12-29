# AirportSurfaceGraph-13 (ASG-13) & ReachRank

Official benchmark and reproduction repository for:
**Reconstructing runway and taxiway networks from 1 m aerial imagery with ASG-13**
*Lunjun Fan, Haiming Zhang, Peng Chen, Di Wang, Wei Li, Guorui Ma*

## Overview

AirportSurfaceGraph-13 (ASG-13) supports research on runway and taxiway topological graph reconstruction from high-resolution aerial imagery. The benchmark pairs 1,093 retained 1 m RGB aerial image windows (286.52 km²) across 13 U.S. airports with FAA-derived surface labels, observation coverage masks, and undirected reference graphs spanning 652.38 km (2,741 vertices, 3,764 edges).

This repository provides:
- Full benchmark summary tables and per-airport evaluation records across 15 reconstruction systems (`results/`).
- Cached candidate link features and exact replay scripts for **Reachability-Gain Ranking (ReachRank)** (`reproduce.py`).
- Data dictionary (`DATA_DICTIONARY.md`) and reproduction guide (`REPRODUCE.md`).

## Quick Reproduction

Run with Python 3.10+ (standard library only):

```bash
python reproduce.py
```

This verifies all 96 ordered Base and ReachRank selections, 120 per-airport measurements across 15 systems, and multi-seed summary statistics. In the seed 0 uncapped run, ReachRank selects 79 bridges, recovers 280 of 607 disconnected gap queries, and achieves a mean Path score of 0.7420 (typed F1 0.8811).

## Dataset Split & Sources

- **Development airports (5):** KLAS, KEWR, KPHL, KIWA, KDEN
- **Evaluation airports (8):** KBOS, KBWI, KCLT, KDCA, KDFW, KHOU, KMSP, KTPA
- **Source imagery:** [USDA NAIP GeoHub](https://naip-usdaonline.hub.arcgis.com/)
- **Source surface layers:** [FAA Aeronautical Information Services](https://adds-faa.opendata.arcgis.com/) (`AM_Runway`, `AM_Taxiway`, `AM_Apron`, `AM_Building`)

*Note: Graph targets are derived from FAA surface polygons for comparative geospatial mapping research and are not intended for aviation navigation or operational clearance.*

## Citation

If you use ASG-13 or ReachRank in your research, please cite:

```bibtex
@article{fan2026asg13,
  title={Reconstructing runway and taxiway networks from 1 m aerial imagery with ASG-13},
  author={Fan, Lunjun and Zhang, Haiming and Chen, Peng and Wang, Di and Li, Wei and Ma, Guorui},
  journal={Big Earth Data},
  year={2026}
}
```

## License

Code and derived benchmark tables in this repository are released under the MIT License (see `LICENSE`). Upstream NAIP imagery and FAA layers remain subject to their respective U.S. public-domain / agency terms.
