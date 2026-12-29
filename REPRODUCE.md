# Reproduction guide

Codex · local release candidate

## Included and tested

The working directory is the directory containing this file. The compact replay reads local CSV files and makes no network calls.

```sh
python --version
python reproduce.py
python verify_manifest.py
```

Expected counts are 1,656 feature rows, 96 ordered selections, 120 airport results and 15 benchmark rows. The replay computes static ReachRank scores from merge, reach, detour and learned scores. It reproduces typed endpoint conflicts, pre-routing reservations, score threshold and ordered count filling. It checks macro averages and pooled event counts separately.

## Full evaluation requirements

Full experiments need the versioned scene archive, source adapters, model licences, frozen segmentation checkpoint, out-of-fold embeddings and edge labels, CityScale weights, accelerator environment and frozen code hashes. They are outside this compact package. Do not interpret a successful table replay as retraining the models.

In the research workspace, the following commands are executed from the experiment root after provisioning the environment described in the Phase 3 README. Use a fresh output tree with no existing lock files. The original scenes and third-party libraries must already be mounted.

```sh
python phase3/fit.py cv
python phase3/branch.py dev
python phase3/freeze.py
python phase3/fit.py test
python phase3/branch.py test
python phase3/stats3.py
python phase3/audit.py
python phase3/pair_budget.py
python phase3/sam_native.py
python phase3/extra_stats.py
python phase3/native_ablation.py
python phase35/soft.py
python -c "from pathlib import Path; import runpy; (script,) = Path('phase35').glob('budget_*.py'); runpy.run_path(str(script), run_name='__main__')"
python phase35/final_metrics.py
python phase35/chips35.py
```

Run the calibrated trajectory workflow before final_metrics.py if its outputs have not been mounted. The archive includes the unsuccessful initial run separately. Reproduction of the complete road runs requires the original source checkout and its adapters. Full scripts are indexed in the local release checklist. The scene validator accepts a resource root and an output path.

```sh
python code/p2s_validate_rs_resource.py --resource-root resource --out checks/resource_validation.json
```

The scorer uses 10 m densification, 15 m matching, up to 512 pairs per direction, 100 m minimum source route and random seed 20261029. Paired airport resampling uses seed 20261229 and 50,000 draws for selectors. The SAM-Road adaptation and Decoupled versus Corridor contrasts use 100,000 draws. The prediction graph itself defines reverse-direction pairs. A new method can change that distribution.
