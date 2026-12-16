# GeoAID

**A Geospatial Disaster Intelligence Framework for Urban Flood Risk Management**

GeoAID is an open, reproducible flood susceptibility and disaster intelligence system built for Amuwo Odofin Local Government Area, Lagos State, Nigeria. It combines fourteen satellite-derived conditioning factors, a validated machine learning model, per-location explainability, and a near-real-time rainfall activation layer, all deployed as a public interactive dashboard.

**Live dashboard:** [geoaid-lagos-flood.streamlit.app](https://geoaid-lagos-flood.streamlit.app)

**Data and models:** https://doi.org/10.5281/zenodo.25294633

Built as a Master of Information Technology (MIT) dissertation project, AI specialisation, at Miva Open University, and developed into a manuscript now under review at *Discover Earth Observation*.

---

## Why this exists

Flood risk management in Lagos has historically operated without spatially validated, explainable, LGA-scale intelligence. Existing work is fragmented across single-hazard studies, relies on expert-assigned risk weights that are never checked against observed flooding, and offers no explanation for why one location is riskier than another. GeoAID was built to close those three gaps in a single system, evaluated honestly, including under a spatial cross-validation standard most comparable work in this space does not apply.

## System architecture

GeoAID is structured as three layers, each answering a distinct question:

| Layer | Question | Approach |
|---|---|---|
| **1. Structural Susceptibility** | Where is inherently flood-prone? | 14 satellite-derived conditioning factors → Logistic Regression, out-of-fold under 5×5 spatial block cross-validation → map of relative susceptibility in quartiles (`revision/data/oof_susceptibility_lr.tif`) |
| **2. Dynamic Risk Activation** | Is that risk being activated right now? | Near-real-time rainfall (NASA GPM IMERG) compared against the structural risk map |
| **3. Disaster Intelligence** | Who and what is exposed? | WorldPop + OpenStreetMap overlay → population, schools, health facilities, roads at risk |

## Key results

- **Spatial evaluation (the number to trust):** under 5×5 spatial block cross-validation (seed 42), ROC-AUC is 0.639 for Logistic Regression, 0.642 for Random Forest and 0.624 for XGBoost. A logistic model on NDVI alone reaches 0.638, so no model beats vegetation cover on its own, and the difference between Random Forest and Logistic Regression is not significant (Wilcoxon p = 0.175 over 50 folds).
- **Random split:** Random Forest reaches 0.798 ROC-AUC on the random 70:30 split. That figure is inflated: 40.6% of samples share an identical feature vector with another sample, and test points sit next to training points. Removing duplicates does not change the spatial result.
- **Scores are relative:** the training sample is close to 50:50 flood and non-flood, so the map ranks susceptibility in quartiles; it does not give flood probabilities.
- **Explainability:** SHAP identifies vegetation cover (NDVI) as the dominant driver of flood susceptibility, independently confirmed by the model's own feature importance
- **Exposure (published map):** 229,402 residents fall in High or Very High zones, which is 61.1% of the 375,298 people living on mapped cells and 51.6% of the LGA total (444,564) from the NB09 WorldPop export; 16 of 35 schools, 55 of 102 health facilities and 148 of 208 major roads fall in the same zones. The December 2026 revision found that the NB09 export undercounts population (nearest-neighbour resampling); summed WorldPop gives 514,473 people in the LGA and 265,933 in High or Very High zones. See `revision/REVISION_RESULTS.md`.
- **Data integrity:** An early SAR-derived flood inventory labelled 97.7% of the study area as flooded, and a second attempt placed its labels on lagoon and creek margins; both were diagnosed and corrected to a physically credible 5.18%, documented in full in `docs/methods_log.md` (with corrections from a December 2026 re-run)

## Repository structure

```
GeoAID-Lagos-FloodRisk/
├── notebooks/              # NB01–NB09: acquisition → features → model → SHAP → exposure
├── data/                   # Raw and resampled feature rasters, study area boundary
│   └── resampled/          # Common 100m grid used by the dashboard
├── models/                 # Trained Random Forest, Logistic Regression, XGBoost, scaler
├── outputs/                # Risk maps, probability rasters, exposure tables, figures
│   └── figures/            # Model comparison, SHAP plots, infrastructure map
├── dashboard/
│   ├── app.py               # Streamlit application
│   └── requirements.txt
└── docs/
    └── methods_log.md      # Full running log of every methodological decision and correction
```

## Getting started

**1. Clone and install**
```bash
git clone https://github.com/Dexsholex/GeoAID-Lagos-FloodRisk.git
cd GeoAID-Lagos-FloodRisk
pip install -r dashboard/requirements.txt --break-system-packages
```

**2. Authenticate Google Earth Engine** (required to re-run the acquisition notebooks)
```bash
earthengine authenticate
```

**3. Run the dashboard locally**
```bash
streamlit run dashboard/app.py
```

**Note on live rainfall:** the dashboard's Layer 2 (live rainfall activation) reads current conditions from GPM IMERG via an authenticated Earth Engine session. Locally this uses your own `earthengine authenticate` credential. On a hosted deployment (e.g. Streamlit Community Cloud), it requires a GEE service account key configured via that platform's secrets manager, since there is no persistent local credential cache in that environment.

## Methodology summary

1. **NB01–NB02** — Study area boundary (FAO GAUL) and terrain features (SRTM)
2. **NB03–NB04b** — Climate, land cover, soil, distance to surface water (stored as `distance_to_drainage`; it is computed from JRC surface water, not a drainage network), and antecedent rainfall
3. **NB05** — Flood inventory from Sentinel-1 SAR change detection across 4 verified Lagos flood events (2017–2022), with three-part masking to exclude permanent water
4. **NB06** — Feature matrix assembly, resampled to a common 100m grid (8,839 labelled samples)
5. **NB07** — Model training, comparison, and evaluation under both random and spatial cross-validation
6. **NB08** — SHAP explainability, global and local
7. **NB09** — Population and infrastructure exposure assessment, clipped to the true LGA boundary

Full detail, including every correction and its cause, is in [`docs/methods_log.md`](docs/methods_log.md).

## Reproducing the results

Run the notebooks in order. Where you can start depends on what you have:

- **NB01–NB05 and NB09** use Google Earth Engine. Each calls `ee.Initialize(project='ee-festac')`; change this to your own Earth Engine project.
- **NB06** reads the raw GeoTIFFs that NB02–NB04b export to Google Drive. These are not in the repository.
- **NB07 and NB08** need only what is in the repository: `data/feature_matrix.csv`, `data/resampled/` and `models/`.

NB06, NB08 and NB09 look for the project at `~/GeoAID_Project`. Clone the repository there, or edit `PROJECT_DIR` at the top of each notebook. NB07 falls back to the repository root.

**Environment.** The results were reproduced in December 2026 with Python 3.14 on Windows and the package versions below. Other versions can give slightly different numbers (see the end of this section).

```bash
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install scikit-learn==1.7.2 xgboost==3.2.0 pandas==2.3.3 joblib rasterio matplotlib shap earthengine-api notebook ipykernel
python -m ipykernel install --user --name geoaid --display-name "GeoAID (pinned)"
jupyter notebook
```

In Jupyter, choose the **GeoAID (pinned)** kernel before running a notebook.

This covers NB05, NB07 and NB08. `shap` 0.49.1, the version in `requirements.txt`, has no build for Python 3.14, so the latest `shap` is installed; NB08 has not been re-checked with it. The other notebooks also need `geemap`, `geopandas`, `seaborn`, `shapely` and `statsmodels`.

**What reproduces**

| Result | Reproduced |
|---|---|
| SAR flood inventory (NB05): flood pixels per event, the 10,208-pixel composite and all 10,000 training points | Exactly (Earth Engine, December 2026) |
| Logistic regression and Random Forest: random split, spatial cross-validation, Random Forest OOB score | Exactly |
| Flood probability map and risk tiers | Exactly, compared with `outputs/flood_probability_map.tif` and `outputs/flood_risk_tiers.tif` |
| XGBoost | Close, not exact. XGBoost's result depends on the number of CPU threads, so it cannot be re-created bit for bit. On an 8-thread machine the retrained scores were within 0.006 of the logged values; `models/xgboost.pkl` itself gives the logged scores |

Spatial cross-validation splits the extent of the sample points into a 5 x 5 grid. The 21 blocks that contain points are shuffled with seed 42 and dealt into five folds.

Re-running is safe. NB05 (`RUN_EXPORTS`) and NB07 (`SAVE_OUTPUTS`) write nothing unless you set these to `True`, so the models and outputs used by the dashboard stay unchanged.

Two version effects are worth knowing. With scikit-learn 1.9.1, the Random Forest grows slightly different trees (ROC-AUC 0.7956 rather than 0.7979). With pandas 3.1.2, a few points near block edges fall into different blocks, which shifts the spatial cross-validation scores slightly.

NB05 and NB07 were restored in December 2026. The NB05 first committed here was an intermediate version, from before the water-mask and label fixes described in the methods log, and NB07 was an empty file. Both now reproduce the logged results.

## Known limitations

- The flood labels come from Sentinel-1 change detection with a fixed 2.0 dB floor, which decided every flood pixel. At 1.5 dB or 3.0 dB the label map changes substantially (Jaccard 0.426 and 0.222), and spatial ROC-AUC moves by −0.03 to +0.04. No independent flood record was available to test the labels.
- NDVI dominates every model. Part of that signal may come from how radar backscatter responds to moisture on vegetated ground, not only from flooding.
- The Logistic Regression and Random Forest out-of-fold maps place the same pixel in the same class only 48.8% of the time.
- Structural susceptibility is not a flood forecast. It classifies where terrain, land cover, and drainage conditions make flooding structurally more likely, not when a specific event will occur.
- Two of the fourteen conditioning factors (CHIRPS rainfall, GPM IMERG) are coarser in resolution than the study area itself, limiting their spatial discriminative power, a contributing factor in the spatial cross-validation gap above.
- The model is trained and validated for Amuwo Odofin LGA only. Transfer to other LGAs, particularly those with different flood mechanisms (riverine/inland vs. coastal/pluvial), has not yet been tested.
- The live rainfall layer depends on an active Earth Engine session and falls back to a cached state if that session is unavailable.

## Roadmap

- [ ] Test model transferability to LGAs with different flood mechanisms
- [ ] Replace SRTM-derived terrain handling with a hydrologically conditioned DEM
- [ ] Provision a GEE service account for continuous, unattended live rainfall operation
- [ ] Explore a constrained, faithfulness-evaluated conversational explanation layer

## Citation

If referencing this work, please cite:

> Oyinloye, O. A. (2026). *Development of a Geospatial Disaster Intelligence Framework for Urban Flood Risk Management.* MIT Dissertation, Department of Information Technology, School of Computing, Miva Open University, Abuja, Nigeria.

The manuscript "Explainable Geospatial Artificial Intelligence for Mapping Urban Flood Risk in Lagos from Open Satellite Data" is under review at *Discover Earth Observation*. Data and models: Oyinloye, O. A. (2026). *GeoAID Lagos flood susceptibility: flood inventory, features, models and revision tables (Amuwo Odofin, Lagos)* [Data set]. Zenodo. https://doi.org/10.5281/zenodo.25294633

## License

Released under the MIT License. See [`LICENSE`](LICENSE) for details.

## Author

**Oluwasola Abdullahi Oyinloye**
Geospatial Data Scientist · GIS, Remote Sensing & Spatial Analytics
[GitHub](https://github.com/Dexsholex) · o.oyin1115@gmail.com

## Acknowledgements

Built under the supervision of Dr Habeeb Bello Salau, Department of Information Technology, School of Computing, Miva Open University.
