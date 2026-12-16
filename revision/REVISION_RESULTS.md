# Revision results (Discover Earth Observation, major revision)

Branch `revision-dec2026`. Runs 15–16 Dec 2026. Scripts are in `revision/scripts/`, tables (CSV/JSON) in `revision/tables/`, figures (300 dpi PNG) in `revision/figures/`, rasters and point files in `revision/data/`. Published outputs were not changed.
Settings: SEED 42, the NB07 model settings, 5×5 spatial blocks; scalers are fitted inside each training fold. Environment: `tables/task11_settings.json`.

⚑ marks a number that changes or qualifies a statement in the manuscript.

## Summary

1. **Under spatial CV no model beats NDVI alone.** 5×5 blocks, seed 42: LR 0.639 ± 0.030, RF 0.642 ± 0.018, XGB 0.624 ± 0.019, NDVI-only logistic 0.638 ± 0.033, elevation-only 0.561. Over 50 folds (seeds 0–9), RF − LR = −0.007 (Wilcoxon p = 0.175). ⚑
2. **The random-split AUC is inflated by spatial leakage and duplicated rows.** RF scores 0.798 on the random split, 0.750 once duplicated feature rows are removed, and 0.642 under spatial CV. 40.6% of samples share an identical feature vector with another sample. ⚑
3. **The flood labels depend on the 2 dB floor.** The Otsu threshold never binds. Using 1.5 dB instead keeps only 42.6% of the 2 dB flood pixels (Jaccard 0.426), and using 3.0 dB keeps 22.2%. Spatial AUC moves by −0.03 to +0.04 with the threshold. ⚑
4. **Population.** 375,298 is the population on mapped pixels only; 229,402 is 61.1% of that and 51.6% of the NB09 LGA total (444,564). The NB09 WorldPop export used nearest-neighbour sampling and undercounts the LGA. A summed WorldPop grid gives 514,473 people in the LGA, of whom 265,933 (51.7%; 61.0% of mapped pixels) fall in High/Very High. ⚑
5. **The two model maps disagree.** Out-of-fold LR and RF susceptibility correlate at ρ = 0.719, but only 48.8% of pixels get the same class. ⚑

Surprises:
- `distance_to_drainage` is distance to JRC surface water (occurrence > 10%), not to drainage channels.
- RF here scores 0.642, not the brief's 0.639. 0.642 is the value logged in `docs/methods_log.md` with scikit-learn 1.7.2; the 0.639 was probably from a different package version.
- 171.19 km² could not be reproduced (Task 10a).

---

## Task 1. Flood inventory
Table: `tables/task1_events.csv` (scene IDs, dates, pass, relative orbit, polarisation, threshold, flood pixels). Notes: `tables/task1_inventory_notes.json`. Figures: `figures/sar_event_{1..4}.png` (pre VV, post VV, flood pixels; the panel title gives the Earth Engine count, the same as the table).

| Event | Orbits | Otsu (dB) | Flood px (Otsu AND 2 dB) |
|---|---|---|---|
| 07–08 Jul 2017 | ASC 1 | 0.063 | 3,108 |
| 17–19 Jun 2020 | ASC 1, DESC 95 | −1.062 | 679 |
| 16 Jul 2021 | ASC 1, DESC 95 | 0.437 | 5,312 |
| 09–10 Jul 2022 | ASC 1, DESC 95 | −0.187 | 1,811 |

VV is used; VH was also available. Every Otsu value is below 2 dB, so the 2 dB floor alone decides each flood pixel. The final label is the union of the four maps, at 30 m. Eligibility mask: JRC occurrence < 5% and WorldCover classes 10/30/40/50/60.

## Task 2. Label sensitivity
Table: `tables/task2_label_sensitivity.csv`. Points: `data/task2_points_*.csv`.

| Variant | Flood px | Jaccard vs 2 dB | n | LR | RF | XGB | NDVI-only |
|---|---|---|---|---|---|---|---|
| Baseline 2.0 dB | 10,208 | 1.000 | 8,839 | 0.639 | 0.641 | 0.620 | 0.638 |
| 1.5 dB | 23,948 | 0.426 | 8,829 | 0.610 | 0.608 | 0.590 | 0.614 |
| 3.0 dB | 2,265 | 0.222 | 6,388 | 0.681 | 0.654 | 0.626 | 0.675 |
| Drop 2017 | 7,527 | 0.737 | 8,767 | 0.622 | 0.617 | 0.599 | 0.622 |
| Drop 2020 | 9,713 | 0.952 | 8,837 | 0.633 | 0.642 | 0.618 | 0.636 |
| Drop 2021 | 5,381 | 0.527 | 8,838 | 0.638 | 0.625 | 0.611 | 0.635 |
| Drop 2022 | 8,667 | 0.849 | 8,877 | 0.633 | 0.629 | 0.618 | 0.637 |

Spatial AUC (5×5, seed 42). Note:
- The baseline re-samples points in Earth Engine. Its RF value (0.641) differs from the published-points value (0.642) because XGB/RF results depend on the exact points and on thread count.
- A stricter threshold gives cleaner, fewer flood labels and higher AUC. Only 2,013 flood points exist at 3.0 dB.
- RF never beats LR by more than 0.009 (the drop-2020 variant), NDVI-only stays within 0.006 of LR, and XGB is lowest in every variant.

## Task 3. Sample flow
Tables: `tables/task3_sample_flow.csv`, `tables/task3_duplicates.json`.

Sampling drew 5,000 flood and 5,000 non-flood points. Points were removed in this order (first reason that applies):
- topography NoData: 296 flood / 329 non-flood;
- soil NoData: 224 / 260;
- GPM edge: 25 / 27.

That removed 1,161 points and left 4,455 flood / 4,384 non-flood (8,839). This matches `feature_matrix.csv` exactly. The random split put 3,118 / 3,069 in train and 1,337 / 1,315 in test.

Duplicates:
- 6,749 distinct feature vectors;
- 40.604% of samples share a vector with another sample;
- 345 duplicate groups contain both labels;
- 32.4% of random-split test points have an identical twin in train. ⚑

## Task 4. Input layers
- (a) `tables/task4a_layers.csv`: 16 rows, source, resolution, dates and processing, including the dropped distance_to_river and HAND layers.
- (b) `distance_to_drainage` = fastDistanceTransform of JRC GSW occurrence > 10%, so distance to surface water. Recommendation: rename it `distance_to_surface_water` in the text, tables and figures. ⚑

Other layer facts the manuscript should state:
- soil_permeability is OpenLandMap surface sand % / 2.
- flow_accumulation is HydroSHEDS 15ACC (~460 m, cell counts), not derived from the DEM.
- curvature is an unnormalised Laplacian.
- The CHIRPS climatology divides 11 years less a day of data by 10, so it is about 10% high.
- NB06 resampled the rainfall/LULC/NDVI stack with nearest-neighbour.

- (c) Grid alignment. Table: `tables/task4c_alignment_cv.csv`. Stack: `data/aligned_feature_stack_100m.tif`. All layers were warped onto the topography grid (bilinear; LULC nearest), giving 8,883 points and 13,101 valid pixels.

| Model | Published stack | Aligned stack | Change |
|---|---|---|---|
| LR | 0.639 | 0.642 | +0.002 |
| RF | 0.642 | 0.647 | +0.005 ⚑ |
| XGB | 0.624 | 0.636 | +0.013 ⚑ |
| NDVI-only | 0.638 | 0.639 | +0.001 |

Caveat: the raw 30 m layers are not in the repository, so the aligned stack is resampled twice.

## Task 5. Collinearity
Tables: `task5a_vif.csv`, `task5a_spearman_matrix.csv`, `task5a_high_rho_pairs.csv`, `task5b_ablation.csv`, `task5c_feature_ranges.csv`. Figure: `figures/correlation_spearman.png`.

(a) VIF with an intercept is highest for mean_annual_rainfall (9.07), then extreme_rain_freq 7.83, twi 3.36 and flow_accumulation 3.30. All others are below 2.6.
- NB06 computed VIF without centring the data, which inflates the values (up to 1,531.76 for mean_rainy_days). The manuscript's VIF values should be replaced. ⚑
- Pairs with |ρ| ≥ 0.7: flow_accumulation–twi 0.885; mean_annual_rainfall–extreme_rain_freq 0.760; soil_permeability–distance_to_drainage 0.727.

(b) Ablation, spatial AUC:

| Feature set | LR | RF | XGB |
|---|---|---|---|
| All 14 | 0.639 | 0.642 | 0.624 |
| No rainfall | 0.638 | 0.626 | 0.619 |
| No flow_accumulation | 0.640 | 0.637 | 0.618 |
| Topography only | 0.558 | 0.545 | 0.543 |
| NDVI only | 0.638 | 0.575 | 0.621 |
| NDVI + elevation + drainage | 0.645 | 0.611 | 0.618 |

(c) Elevation runs from −24.261 to 54.522 m over the 13,101 valid pixels; 106 pixels are below 0 m. Copernicus GLO-30 has no negative elevations on these pixels (Task 12), so they are most likely SRTM artefacts near water.

## Task 6. Spatial evaluation
(a) Per-fold results: `tables/task6a_per_fold.csv`, `task6a_summary.csv`. Out-of-fold predictions: `data/oof_predictions_5x5_seed42.csv`.
- Fold sizes: 1,194 / 1,852 / 2,287 / 1,660 / 1,846.
- Flood share per fold: 58.5 / 49.0 / 51.9 / 39.2 / 54.8%.

| Model | ROC-AUC (mean ± SD) | Precision | Recall | Specificity | F1 | Brier |
|---|---|---|---|---|---|---|
| LR | 0.639 ± 0.030 | 0.584 | 0.643 | 0.516 | 0.600 | 0.231 |
| RF | 0.642 ± 0.018 | 0.620 | 0.368 | 0.761 | 0.445 | 0.239 |
| XGB | 0.624 ± 0.019 | 0.591 | 0.438 | 0.688 | 0.491 | 0.254 |
| NDVI-only | 0.638 ± 0.033 | 0.580 | 0.702 | 0.466 | 0.631 | 0.230 |
| Elevation-only | 0.561 ± 0.031 | 0.547 | 0.633 | 0.461 | 0.582 | 0.247 |
| No-skill prior | 0.500 ± 0.000 | 0.176 | 0.400 | 0.600 | 0.244 | 0.252 |

Metrics other than ROC-AUC use a 0.5 threshold and are fold means. SDs for every metric are in `task6a_summary.csv`.

(b) Robustness over seeds 0–9 × block grids 3/5/8 × buffers 0/500 m (50 folds each). Tables: `task6b_robustness_summary.csv`, `task6b_robustness_folds.csv`.

| Grid | Buffer | LR | RF | XGB | NDVI-only |
|---|---|---|---|---|---|
| 3×3 (6.7×4.6 km) | 0 | 0.665 | 0.648 | 0.637 | 0.666 |
| 3×3 | 500 m | 0.662 | 0.647 | 0.629 | 0.666 |
| 5×5 (4.0×2.8 km) | 0 | 0.637 | 0.631 | 0.620 | 0.640 |
| 5×5 | 500 m | 0.636 | 0.623 | 0.613 | 0.640 |
| 8×8 (2.5×1.7 km) | 0 | 0.639 | 0.640 | 0.626 | 0.639 |
| 8×8 | 500 m | 0.633 | 0.626 | 0.614 | 0.639 |

In every setting NDVI-only is within 0.01 of the best model. At 5×5 and 8×8 the 500 m buffer lowers RF and XGB more than LR.

(c) Paired tests over 50 folds (`task6c_paired.csv`):
- RF − LR = −0.0068 (p = 0.175; RF wins 23 of 50 folds);
- RF − XGB = +0.0104 (p < 0.0001);
- XGB − LR = −0.0172 (p = 0.0021). ⚑

(d) Random split (`task6d_random_split.csv`):

| Data | LR | RF | XGB |
|---|---|---|---|
| All rows (n = 8,839) | 0.643 | 0.798 | 0.767 |
| Duplicates removed (n = 6,749) | 0.655 | 0.750 | 0.726 |

(e) Fold map: `figures/spatial_cv_folds.png`. Four empty blocks (9, 14, 19, 24) are shown with the fold of the nearest populated block.

(f) Spatial CV without duplicates (added at internal review; `tables/task6f_dedup_spatial.csv`, script `scripts/task06f_dedup_spatial.py`). Repeated feature vectors were collapsed to one row and the 345 groups carrying both labels were dropped, leaving 6,404 samples (2,716 flood). 5×5 blocks, seed 42: LR 0.639 ± 0.031, RF 0.636 ± 0.024, XGB 0.621 ± 0.022, NDVI-only 0.636 ± 0.033. Duplicates inflate the random split (6d) but do not change the spatial result.

## Task 7. Calibration
Table: `tables/task7_calibration.csv`. Figure: `figures/calibration_spatial.png`. Out-of-fold Brier scores: LR 0.231, RF 0.239, XGB 0.256. LR is the best calibrated of the three. The training set is close to 50:50 flood/non-flood by design, so these scores are relative susceptibility, not flood probabilities, and the reliability diagram only shows how well scores rank within this sample.

## Task 8. Out-of-fold maps
Rasters: `data/oof_susceptibility_{lr,rf}.tif` (band 1 score, band 2 class). Figures: `figures/oof_susceptibility_{lr,rf}.png`. Tables: `task8_oof_classes.csv`, `task8_agreement.json`.
- Quantile classes have about 3,275 pixels (32.45 km²) each.
- LR breaks: 0.295 / 0.451 / 0.581. RF breaks: 0.245 / 0.383 / 0.480.
- LR vs RF: Spearman ρ = 0.719; same class for 48.8% of pixels. ⚑

## Task 9. Explainability
(a) Standardised LR coefficients (full data, statsmodels Logit) with 95% CIs: `tables/task9a_lr_coefficients.csv`. Linear SHAP: `figures/shap_lr_beeswarm.png`.

| Feature | Coef per SD | 95% CI |
|---|---|---|
| ndvi | −0.570 | −0.632 to −0.507 |
| mean_annual_rainfall | −0.248 | −0.381 to −0.115 |
| mean_rainy_days | −0.175 | −0.245 to −0.106 |
| elevation | −0.175 | −0.232 to −0.118 |
| flow_accumulation | +0.168 | 0.084 to 0.252 |
| extreme_rain_freq | +0.157 | 0.033 to 0.280 |

The 95% CIs of slope, aspect, curvature, soil_permeability and gpm_antecedent_rainfall all include 0. The rainfall coefficients have opposite signs (mean annual rainfall −, extreme rain frequency +). The rainfall variables are collinear (Task 5a), so their individual signs should not be read physically.

(b) RF TreeSHAP for the flood class, using the committed model on NB08's test set (n = 2,652).
- Figure: `figures/shap_rf_beeswarm_flood_class.png`; table: `task9b_rf_shap_importance.csv`.
- Mean |SHAP|: ndvi 0.074, elevation 0.036, lulc 0.026, distance_to_drainage 0.025, soil_permeability 0.023.

(c) Fig. 4 cell: `tables/task9c_fig4_cell.json`, `figures/fig4_cell_location.png`. Selected as in NB08: the test point with the highest RF score.
- Location: 3.2370 °E, 6.4376 °N; label flood.
- RF score 1.000; published map tier 4 (Very High), probability 1.000.
- Out-of-fold RF score 0.580 (class 4); out-of-fold LR score 0.739 (class 4).
- Largest SHAP contributions: ndvi +0.144, distance_to_drainage +0.141, elevation +0.066.

(d) Wetland check: `tables/task9d_wetland.csv`.

| Map | Very High px | In WorldCover 90/95 (%) | Valid px in 90/95 (%) | Mean NDVI VH-wetland | Mean NDVI rest |
|---|---|---|---|---|---|
| Published | 3,256 | 3.0 | 14.1 | 0.282 | 0.338 |
| OOF RF | 3,276 | 1.6 | 14.1 | 0.248 | 0.338 |
| OOF LR | 3,276 | 2.0 | 14.1 | 0.214 | 0.338 |

Wetland and mangrove make up 14.1% of mapped pixels but only 1.6–3.0% of Very High pixels. The Very High class is not dominated by wetland.

## Task 10. Areas and exposure
(a) Areas (`tables/task10a_areas.json`).
- One pixel is 0.0009° (9,907–9,910 m²).
- Published valid pixels: 13,022 = 129.03 km², all inside the LGA. ⚑ (The aligned stack has 13,101 pixels = 129.81 km².)
- LGA polygon area: 175.14 km² (geodesic, repository GeoJSON); 175.90 km² (Earth Engine GAUL).
- **171.19 km² is NOT REPRODUCED.** No product here gives it. The nearest value is the NoData area of the whole published tier raster (17,260 px × 9,908.5 m² = 171.02 km², most of it outside the LGA). Inside the LGA, 17,685 pixel centres fall, of which 13,022 are mapped and 4,663 are NoData. Please check which quantity the manuscript means. ⚑

(b) Population: `tables/task10b_population.csv`. Source: WorldPop GP 100 m, Nigeria, 2020 (unconstrained), the same product NB09 used.
- **Published NB09 numbers.** 375,298 = Low 57,200 + Moderate 88,696 + High 106,941 + Very High 122,461, i.e. people on mapped pixels only. 229,402 is 61.1% of 375,298 and 51.6% of the NB09 LGA total (444,564). Both percentages are arithmetically correct but use different denominators. The manuscript must say which one it uses. ⚑
- **Undercount.** The NB09 export resampled WorldPop with nearest-neighbour (Earth Engine default). Inside the LGA that gives 443,891 people, against 511,024 from the native pixels. ⚑
- **Corrected counts.** Summing WorldPop onto the 100 m grid gives:

| Map | LGA total | Mapped px | High | Very High | H+VH | % of LGA | % of mapped |
|---|---|---|---|---|---|---|---|
| Published | 514,473 | 435,858 | 124,267 | 141,666 | 265,933 | 51.7 | 61.0 |
| OOF RF | 514,473 | 440,246 | 131,293 | 145,285 | 276,579 | 53.8 | 62.8 |
| OOF LR | 514,473 | 440,246 | 121,248 | 164,426 | 285,674 | 55.5 | 64.9 |

(c) Facilities: `tables/task10c_facilities.csv`, `task10c_road_length.csv`, `task10c_osm_notes.json`.
- OSM tags (NB09): schools amenity=school; health amenity∼hospital|clinic|doctors; roads highway∼primary|secondary|tertiary|trunk.
- The NB09 query date was not recorded; outputs were committed 29 Jul 2026.
- NoData means the point falls on a NoData pixel (water, wetland gaps or edge).

| Category | Map | n | NoData | Low | Mod | High | VH | H+VH |
|---|---|---|---|---|---|---|---|---|
| Schools | Published | 35 | 14 | 1 | 4 | 5 | 11 | **16** |
| Schools | OOF RF | 35 | 9 | 0 | 9 | 10 | 7 | 17 |
| Schools | OOF LR | 35 | 9 | 0 | 3 | 12 | 11 | 23 |
| Health | Published | 102 | 11 | 12 | 24 | 33 | 22 | **55** |
| Health | OOF RF | 102 | 10 | 2 | 24 | 35 | 31 | 66 |
| Health | OOF LR | 102 | 10 | 0 | 8 | 14 | 70 | 84 |
| Roads (ways) | Published | 208 | 32 | 5 | 23 | 39 | 109 | **148** |
| Roads (ways) | OOF RF | 208 | 26 | 3 | 21 | 68 | 90 | 158 |
| Roads (ways) | OOF LR | 208 | 26 | 3 | 8 | 35 | 136 | 171 |

The published counts (16/35, 55/102, 148/208) are reproduced. 40% of schools fall on NoData on the published map. ⚑

Road length: the same tags were re-queried on 16 Dec 2026 (855 ways returned, 238 in the LGA; 125.87 km).

| Map | High + Very High road length |
|---|---|
| Published | 88.34 km |
| OOF RF | 91.25 km |
| OOF LR | 102.46 km |

(10b) Rainfall layer: `tables/task10b_event_daily_rain.csv`, `task10b_season_daily_rain.csv`, `task10b_season_summary.csv`, `task10b_notes.json`.
- Source: IMERG V07 half-hourly, LGA mean, Lagos calendar days.
- Threshold: the dashboard's 50 mm in 24 h. This is a fixed value (the same 50 mm used for extreme_rain_freq in NB03), not derived from a statistic; NB04b contains no derivation of it. ⚑
- Each event had at least one trigger day on the event day or in the 7 days before it:
  - 2017: 5 Jul (58.3 mm) and 6 Jul (52.6 mm);
  - 2020: 18 Jun (70.8 mm);
  - 2021: 16 Jul (95.8 mm);
  - 2022: 8 Jul (58.0 mm) and 9 Jul (79.1 mm).
- 2023 season (April–October): 3 trigger days of 214 (max 105.1 mm).
- 2024 season: 3 trigger days of 214 (max 89.3 mm).
- The layer is a whole-area switch: it does not interact with susceptibility pixel by pixel.

## Task 11. Settings and environment
`tables/task11_settings.json`: model parameters as fitted, class weighting, scaling and package versions.
- Python 3.14.7, scikit-learn 1.7.2, xgboost 3.2.0, pandas 2.3.3, numpy 2.5.5, shap 0.54.1, statsmodels 0.15.0, earthengine-api 1.7.56; 8 CPU threads.
- XGB results depend on the thread count.

## Task 12. Copernicus DEM (Priority 2)
Table: `tables/task12_dem_comparison.csv`. Elevation, slope, aspect, curvature and TWI were rebuilt from each DEM with identical code. flow_accumulation stays HydroSHEDS in both runs.

| DEM | n | Neg. elev. px (100 m valid) | LR | RF | XGB |
|---|---|---|---|---|---|
| SRTM (rebuilt) | 8,954 | 106 | 0.643 | 0.652 | 0.642 |
| Copernicus GLO-30 | 8,954 | 0 | 0.643 | 0.632 | 0.623 |

Copernicus removes the negative elevations on land and leaves LR unchanged; RF and XGB drop by about 0.02. Neither DEM changes the conclusion.

## Task 13. Nested tuning (Priority 2)
Table: `tables/task13_nested_cv.csv`, `task13_nested_summary.csv`. Outer loop: the NB07 5×5 folds (seed 42). Inner loop: 4 spatial folds re-blocked within each outer training set. Grids searched:
- RF: max_depth {None, 10, 20} × min_samples_leaf {1, 5, 20};
- XGB: max_depth {3, 6} × learning_rate {0.05, 0.1};
- LR: C {0.1, 1, 10}.

| Model | Fixed settings | Nested (outer AUC) | Change |
|---|---|---|---|
| LR | 0.639 ± 0.030 | 0.640 ± 0.029 | +0.001 |
| RF | 0.642 ± 0.018 | 0.645 ± 0.024 | +0.003 |
| XGB | 0.624 ± 0.019 | 0.637 ± 0.023 | +0.013 |

XGB chose max_depth 3 in four of five folds; a shallower model generalises better across blocks. Tuning does not separate the models: all three remain within 0.01 of NDVI-only (0.638).

## Task 14. Zenodo draft (Priority 2)
Draft deposit created by the author on Zenodo, unpublished. **Reserved DOI: 10.5281/zenodo.25294633** (it resolves once the record is published).
- New file: `data/flood_labels_30m.tif` (script `scripts/task14_label_raster.py`): the four-event union at 30 m, EPSG:4326; 1 flood, 0 eligible non-flood, 255 masked. The Earth Engine count is 10,208 flood pixels; the exported grid holds 10,251 (+0.4%, re-gridding).
- The archive (11 MB zip) holds the label raster, the 10,000 sample points, the original and aligned feature matrices, the aligned stack, both out-of-fold rasters and predictions, the published maps, the four trained models and all `revision/tables`, with a README.
- Licence: CC BY 4.0 for data; code stays MIT.
