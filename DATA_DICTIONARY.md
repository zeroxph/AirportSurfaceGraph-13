# ASG-13 data dictionary

Codex · local release candidate

## Tabular release

CSV files are UTF-8 with headers. Empty bridge counts mean the system lacks a comparable bridge operation. Undefined per-link values can be empty or NaN. Scores are fractions unless a unit is specified.

| File in results/ | Grain and fields |
|---|---|
| scene_summary.csv | One airport per row. Split, width and height in pixels, tile counts, missing cells, covered pixels, covered and class areas in km², graph sizes, component counts, lengths and metadata hash. |
| features.csv | One candidate per airport and seed. Index within the frozen ordered pool, predicted class, class-specific endpoint IDs u and v, merge indicator, harmonic component length reach_m, detour in [0,1], TopoNet score and feasible-route indicator. |
| selections.csv | One selector, budget, airport and seed. Space-separated candidate indices in acceptance order, bridges, typed and untyped F1, Path, raw local counts and apron area in km². Free uses the threshold. Equal uses per-airport count matching. |
| by_airport.csv | Eight airport records per method. typed_p and typed_r are spatial precision and recall at 15 m. typed, untyped and path are full-scene scores. cov_f1, cov_typed and cov_path restrict both graphs to retained windows. edges counts predicted edges. continuous counts persistent double-line sections among sections. shortcut counts flagged through-connections within reference aprons. seconds uses system-specific timing boundaries. |
| benchmark.csv | Airport macro means and pooled event counts. Training seconds exclude pretraining, parameter counts exclude the per-scene logistic model, and GPU peaks are allocated MiB. |
| dynamic.csv and three_seeds.csv | Uncapped airport-level summaries per fit and mean plus sample standard deviation across the three fits. Gap and junction rates use pooled counts. Each seed changes the link head only. |
| grid.csv and budget_grid.csv | Development-only dynamic penalty and ReachRank budget scans. The former has a zero-penalty control. Requested and realised bridge counts can differ. |
| paired.csv and extra_paired.csv | Airport-block percentile intervals for paired differences. Each contrast uses eight resampled airport IDs per draw. The first file uses shared proposals, the second includes native SAM endpoints and the original Base count check. Reference is the subtracted arm. Higher counts the number with positive difference, which may be unfavourable for cost or shortcuts. |

## Full scene schema for the planned archive

Each scene is rooted at resource/scenes/AIRPORT/. The following inputs are described for interoperability and are absent from this compact package.

- metadata.json records airport, split, width, height, pixel_size_m, source_crs, coordinate_convention, world_affine_available, coverage and file checksums. Source CRS alone does not define a world transform.
- images/rgb.png holds aerial RGB. coverage.png is 255 on retained cells and 0 on missing cells. Coverage is neither a class mask nor a per-pixel quality certificate.
- reference/surface_classes.png and predictions/direct_classes.png use 0 background, 1 runway, 2 taxiway, 3 apron and 4 building. Outside coverage, class values must not be interpreted as observed terrain.
- reference/surface_graph.json and predictions/direct_graph.json contain nodes, edges and summary. Vertex records store id, xy, classes and pixel_count. Edges have id, u, v, length_m, classes, class_sequence and coordinates. Length is measured before polyline simplification. Parallel edges and loops can occur. IDs are scoped to each graph.
- Local x increases to the right and y downwards. Each unit represents one metre. Archived probability arrays use channel, row, column order. Native road graph arrays use xy and edges, with zero-based edge indices.

Gap and junction queries share physical features. They are not independent replicates. Counts j_ok/j_n and g_ok/g_n correspond to junction_ok/junction_n and gap_ok/gap_n. A shortcut is a geometric screening flag, not a validated mapping error.
