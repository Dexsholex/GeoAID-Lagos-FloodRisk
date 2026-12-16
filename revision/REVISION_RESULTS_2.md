# GeoAID revision: results, round 2

16 December 2026. Pipeline session. Repository `main`; scripts in `revision/scripts/r2_*.py`. Same rules as round 1: 5 × 5 spatial blocks, seed 42, NB07 settings, scaler fitted inside each training fold, SD with ddof = 0. Numbers are reported as computed.

## Summary

- **A. Push.** Done earlier: `revision-dec2026` was merged into `main` (pull request #1). Pull `main`.
- **B. Training data of the maps.** ⚑ The out-of-fold maps (`oof_susceptibility_lr.tif`, `oof_susceptibility_rf.tif`) were fitted on the **aligned stack** (8,883 points). Task 7 calibration used the **published matrix** (8,839 points). The full six-model table for the aligned stack is below; it differs from the published stack by at most 0.012 in ROC-AUC.
- **C. Main spatial table (published stack).** Filled, all six rows and six metrics.
- **D. Layer details.** Filled from the notebooks and checked in Earth Engine. ⚑ The three CHIRPS climatology layers divide an 11-year record by 10, so their per-year values are about 10% too high. This changes no model result (a constant factor), only the values quoted in the text.
- **E. One OpenStreetMap base.** New query on 16 Dec 2026 (20:22 UTC), raw response saved. 34 schools (NB09: 35), 102 health facilities (NB09: 102), 238 major-road ways, 125.87 km.
- **F. Exposure on the LR map.** ⚑ 285,674 people on High or Very High cells; 23 of 34 schools; 84 of 102 health facilities; 102.46 of 125.87 km of major road. Figure `exposure_lr.png`.
- **G.** `oof_susceptibility_lr_assets.png`: LR map with schools, health facilities, major roads, wetland and mangrove hatched.
- **H.** `sar_events_all.png`: 4 rows × 3 panels, (a)–(l), one grey scale, scale bar and north arrow.
- **I.** `S1_sentinel1_scenes.csv/.md` (16 scenes) and `S2_per_fold.csv/.md` (both stacks, 60 rows).
- **J. Dashboard.** Done and deployed with the author's approval (commit `8f264b2`). Streamlit shows the LR out-of-fold map, the exposure numbers in F (roads there still use the NB09 set), and "Prototype alert, not a flood forecast". It loads without login (checked 16 Dec 2026).
- **K. Zenodo.** Published 16 Dec 2026: https://doi.org/10.5281/zenodo.25294633 (CC BY 4.0). It holds the round-1 files; the round-2 tables and figures are in the repository only.

## B and C. Spatial cross-validation on both stacks

5 × 5 blocks, seed 42, mean ± SD over the five folds, threshold 0.5. The block grid is drawn over each matrix's own point extent, so fold membership differs slightly between the two stacks.

### Published stack (data/feature_matrix.csv, 8,839 samples)

| Model | ROC-AUC | Precision | Recall | Specificity | F1 | Brier |
|---|---|---|---|---|---|---|
| Logistic Regression | 0.639 ± 0.030 | 0.584 ± 0.053 | 0.643 ± 0.200 | 0.516 ± 0.187 | 0.600 ± 0.119 | 0.231 ± 0.009 |
| Random Forest | 0.642 ± 0.018 | 0.620 ± 0.068 | 0.368 ± 0.141 | 0.761 ± 0.121 | 0.445 ± 0.105 | 0.239 ± 0.010 |
| XGBoost | 0.624 ± 0.019 | 0.591 ± 0.073 | 0.438 ± 0.154 | 0.688 ± 0.122 | 0.491 ± 0.121 | 0.254 ± 0.008 |
| NDVI-only logistic | 0.638 ± 0.033 | 0.580 ± 0.048 | 0.702 ± 0.127 | 0.466 ± 0.149 | 0.631 ± 0.072 | 0.230 ± 0.009 |
| Elevation-only logistic | 0.561 ± 0.031 | 0.547 ± 0.071 | 0.633 ± 0.168 | 0.461 ± 0.152 | 0.582 ± 0.109 | 0.247 ± 0.003 |
| No-skill prior | 0.500 ± 0.000 | 0.176 ± 0.218 | 0.400 ± 0.490 | 0.600 ± 0.490 | 0.244 ± 0.301 | 0.252 ± 0.003 |

### Aligned stack (revision/data/feature_matrix_aligned.csv, 8,883 samples)

| Model | ROC-AUC | Precision | Recall | Specificity | F1 | Brier |
|---|---|---|---|---|---|---|
| Logistic Regression | 0.642 ± 0.033 | 0.594 ± 0.044 | 0.656 ± 0.191 | 0.518 ± 0.186 | 0.612 ± 0.105 | 0.230 ± 0.011 |
| Random Forest | 0.650 ± 0.026 | 0.632 ± 0.059 | 0.355 ± 0.135 | 0.776 ± 0.112 | 0.439 ± 0.111 | 0.238 ± 0.011 |
| XGBoost | 0.636 ± 0.021 | 0.601 ± 0.046 | 0.445 ± 0.146 | 0.685 ± 0.123 | 0.499 ± 0.107 | 0.248 ± 0.008 |
| NDVI-only logistic | 0.640 ± 0.036 | 0.587 ± 0.045 | 0.710 ± 0.134 | 0.468 ± 0.156 | 0.638 ± 0.075 | 0.229 ± 0.010 |
| Elevation-only logistic | 0.562 ± 0.032 | 0.549 ± 0.073 | 0.634 ± 0.169 | 0.463 ± 0.150 | 0.584 ± 0.110 | 0.247 ± 0.003 |
| No-skill prior | 0.500 ± 0.000 | 0.280 ± 0.233 | 0.600 ± 0.490 | 0.400 ± 0.490 | 0.381 ± 0.314 | 0.252 ± 0.003 |

Which stack the paper uses is the author's decision. If the paper shows the out-of-fold maps, the aligned stack matches them; the published stack matches every round-1 table. ⚑ With the aligned stack, LR is 0.642 ± 0.033 and RF 0.650 ± 0.026.

Task 7 (calibration, `calibration_spatial.png`, `task7_calibration.csv`) used the out-of-fold predictions of the published stack (`revision/data/oof_predictions_5x5_seed42.csv`).

How the map was made (Task 8, unchanged): each 100 m cell takes the fold of the 5 × 5 block it falls in. Blocks with no sample points take the fold of the nearest populated block. The cell is scored by the model trained on the other four folds of the aligned matrix. Classes are quartiles of the scored cells.

## D. Layer details

1. **CHIRPS climatology (mean annual rainfall, rainy days, extreme-rain frequency).** `UCSB-CHG/CHIRPS/DAILY`, `filter(ee.Filter.date('2013-01-01', '2023-12-31'))`. The end date is exclusive, so the record is **1 January 2013 to 30 December 2023: 4,016 daily images**. Rainy day: > 1 mm; extreme day: > 50 mm. Each layer is the 11-year total divided by **10** (`end_year − start_year`), not by the 11 years used. ⚑ The stored values are therefore 1.0995 × the true annual mean. Check at 3.32° E, 6.44° N: the sum is 16,857.1 mm, sum ÷ 10 = 1,685.7 (the stored value), and the true annual mean is 1,533.2 mm. Multiplying a layer by a constant does not change logistic regression after scaling, tree splits, AUC or the map. Any per-year value in the text or tables (for example the ranges in Task 5c) should be multiplied by 0.9095, or the text should say "11-year total ÷ 10". Native 0.05° (about 5.5 km); exported at 100 m.
2. **NDVI.** `COPERNICUS/S2_SR_HARMONIZED`, dates 1 Jan 2020 to 30 Dec 2023 (end exclusive), months November to March only (`calendarRange(11, 3, 'month')`), scenes with `CLOUDY_PIXEL_PERCENTAGE` < 20. Cloud mask from the Scene Classification Layer, removing classes 3 (cloud shadow), 8 (medium cloud), 9 (high cloud) and 10 (thin cirrus). NDVI = (B8 − B4)/(B8 + B4) per scene; **median** composite. Native 10 m; exported at 100 m with Earth Engine's default resampling (no explicit reducer).
3. **GPM antecedent rainfall.** NB04b, second export (`..._v2`), confirmed: the repository raster equals this recipe at 2 of 3 test points, and the third differs only by the 100 m resampling. For each event, IMERG V07 half-hourly `precipitation` (mm/h) is summed over `filterDate(start, end)` and multiplied by 0.5 h, giving mm. The windows run from 00:00 UTC on the start date to 00:00 UTC on the event date (end exclusive): 4–6 Jul 2017, 14–16 Jun 2020, 13–15 Jul 2021, 6–8 Jul 2022. These are the 72 hours before each flood date, which exclude the flood day itself. **The layer is the mean of the four event totals**, one static raster exported at 500 m (native IMERG 0.1°). Every sample point, flood or non-flood and whichever event flagged it, gets the same value for its location. The layer is a spatial pattern of average pre-event rain, not the rain before that point's own flood. Across the samples it spans only 48–63 mm (Task 5c).
4. **Sampling.** NB05 cell 9. The eligible land is JRC occurrence (unmasked to 0) < 5% and WorldCover 2021 class 10, 30, 40, 50 or 60. Each event map is defined on eligible land only, and the four maps are combined by pixel maximum (union).
   - **Flood points:** pixels flagged in at least one event.
   - **Non-flood points:** eligible pixels flagged in **none** of the four events.
   - **Draw:** `stratifiedSample` drew 5,000 of each at 30 m, seed 42, over the LGA. There was **no minimum spacing** and no further stratification (by event, block or land cover).
   - **After the draw:** sample flow and removals are in Task 3 (`task3_sample_flow.csv`).
   - **Duplicates:** points can share a 100 m feature cell, which is the source of the duplicate feature vectors in Task 3.

## E. Exposure on one OpenStreetMap base (16 Dec 2026)

Query: Overpass API, 2026-12-16 20:22 UTC, NB09 tags (`amenity=school`; `amenity~hospital|clinic|doctors`; `highway~primary|secondary|tertiary|trunk`), nodes and ways, clipped to the LGA polygon. The raw response is saved at `revision/data/osm_query_2026-12-16.json`, and the item lists at `revision/tables/r2_e_*.csv`.

- **Ways:** each way takes the class under its midpoint (the NB09 rule).
- **Length:** each way is cut into steps of about 10 m, and each step takes the class under its midpoint.
- **NoData:** the cell has no class (water, wetland, mangrove or missing data).

Counts against NB09: schools **34** (NB09 35, one fewer); health facilities **102** (same). Major roads: 238 ways and 125.87 km (NB09: 208 way centre points). The Task 10c length table (125.87 km) came from a query made earlier on 16 Dec and agrees to the metre.

### LR out-of-fold map
| Item | Unit | Total | NoData | Low | Moderate | High | Very High | High + Very High |
|---|---|---|---|---|---|---|---|---|
| Schools | count | 34 | 8 | 0 | 3 | 12 | 11 | 23 |
| Health facilities | count | 102 | 10 | 0 | 8 | 14 | 70 | 84 |
| Major roads (ways, class at midpoint) | count | 238 | 31 | 3 | 13 | 51 | 140 | 191 |
| Major roads (length) | km | 125.87 | 8.18 | 1.64 | 13.59 | 37.45 | 65.01 | 102.46 |

### RF out-of-fold map
| Item | Unit | Total | NoData | Low | Moderate | High | Very High | High + Very High |
|---|---|---|---|---|---|---|---|---|
| Schools | count | 34 | 8 | 0 | 8 | 10 | 8 | 18 |
| Health facilities | count | 102 | 10 | 2 | 24 | 35 | 31 | 66 |
| Major roads (ways, class at midpoint) | count | 238 | 31 | 2 | 32 | 79 | 94 | 173 |
| Major roads (length) | km | 125.87 | 8.18 | 2.43 | 24.01 | 44.58 | 46.67 | 91.25 |

⚑ Table 9 should use these rows only. The 208-way NB09 counts and the 16 Dec lengths should not be mixed.

## F. Exposure by class on the LR out-of-fold map

| Class | Population (WorldPop 2020, summed) | Schools | Health facilities | Major road length (km) |
|---|---|---|---|---|
| Low | 66,020 | 0 | 0 | 1.64 |
| Moderate | 88,552 | 3 | 8 | 13.59 |
| High | 121,248 | 12 | 14 | 37.45 |
| Very High | 164,426 | 11 | 70 | 65.01 |
| Not scored | 74,227 | 8 | 10 | 8.18 |
| **Total** | **514,473** | **34** | **102** | **125.87** |

High + Very High: 285,674 people. That is 64.9% of the 440,246 on scored cells and 55.5% of the LGA total.

Population is WorldPop 2020 (`WorldPop/GP/100m/pop`) summed onto the 100 m grid (`Resampling.sum`), inside the LGA polygon (`pipeline/build_static.py`). It replaces the NB09 nearest-neighbour export that undercounts (round 1, Task 10b).

Figure: `revision/figures/exposure_lr.png`, 300 dpi, four panels with values labelled.

## G. Map with assets

`revision/figures/oof_susceptibility_lr_assets.png`, 300 dpi. It shows:
- the LR out-of-fold classes, with unscored cells in light grey;
- cells whose majority ESA WorldCover 2021 class is herbaceous wetland (90) or mangrove (95), hatched;
- schools, health facilities and major roads from the 16 Dec query;
- the LGA boundary, a 2 km scale bar, a north arrow, latitude and longitude, and the CRS (WGS 84, EPSG:4326, 100 m).

⚑ 2,693 cells in the LGA are majority wetland or mangrove at 100 m, and **1,798 of them carry a class**. Sampling excluded those classes at 30 m, but the 100 m stack has values there, so the map extrapolates onto land cover the model never saw. The paper should state this or mask those cells.

## H. Radar figure

`revision/figures/sar_events_all.png`, 300 dpi. There is one row per event, with panels (a)–(l): pre-event VV, post-event VV, and the flood pixels.
- **Shared scale:** all eight backscatter panels use one grey scale (−22 to 2 dB) with one colour bar.
- **Map elements:** scale bar and north arrow on panel (c).
- **Pixel counts:** these are the Earth Engine counts from Table 1 (3,108; 679; 5,312; 1,811).
- **Settings:** the same as Task 1.

## I. Supplementary tables

- **S1** `revision/tables/S1_sentinel1_scenes.csv` and `.md`: 16 Sentinel-1 GRD IW scenes, two per pre- and post-event window. Columns: scene ID, date and time (UTC), platform, pass, relative and absolute orbit, polarisations, band used (VV), role and event.
- **S2** `revision/tables/S2_per_fold.csv` and `.md`: fold, n, flood share, TN, FP, FN, TP, ROC-AUC, precision, recall, specificity, F1 and Brier. It covers all six models on both stacks (published and aligned): 60 rows.

## Files added in round 2

Scripts: `r2_bc_stacks_s2.py`, `r2_ef_exposure.py`, `r2_g_map.py`, `r2_hi_sar.py`.
Tables: `r2_bc_summary.md`, `r2_b_aligned_summary.csv`, `S1_sentinel1_scenes.csv/.md`, `S2_per_fold.csv/.md`, `r2_e_exposure_osm_2026-12-16.csv`, `r2_e_facilities_osm_2026-12-16.csv`, `r2_e_roads_osm_2026-12-16.csv`, `r2_f_population_lr.csv`.
Figures: `exposure_lr.png`, `oof_susceptibility_lr_assets.png`, `sar_events_all.png`.
Data: `revision/data/osm_query_2026-12-16.json`.
