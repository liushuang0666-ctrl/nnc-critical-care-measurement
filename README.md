# Non-Nutritional Energy in Critical Care: Dual-Database Measurement-Error Analysis

This repository contains the analysis code, R figure-generation code, aggregate result tables, and publication figures for a dual-database study of non-nutritional calories (NNC) in critically ill adults.

The study separates nominal energy (enteral plus parenteral nutrition) from corrected energy after adding propofol, dextrose-containing fluids, and citrate used during continuous renal replacement therapy. It evaluates continuous measurement error, threshold reclassification, differential error, mortality dose-response reconstruction, mechanism outcomes, E-values, negative controls, multiple imputation, temporal structure, and hierarchical variation.

## Data access and redistribution

The analyses use MIMIC-IV v3.1 and eICU-CRD v2.0. These databases are distributed through governed PhysioNet data-use processes and are not included in this repository.

This public release excludes:

- raw MIMIC-IV or eICU-CRD tables;
- patient-level cohort files;
- patient-level mechanistic outcomes;
- patient-level figure-source data;
- local working directories and manuscript files.

The repository includes only source code, aggregate tables, aggregate JSON results, and publication-ready figures.

## Repository structure

- `code/analysis_code/`: Python cohort construction, statistical modeling, export, and manuscript-support scripts.
- `code/analysis_code/redraw_figures_v10.R`: R code for all 13 manuscript figures.
- `results/aggregated_tables/`: aggregate tables used in the manuscript and supplementary material.
- `results/json/`: machine-readable aggregate model and sensitivity results.
- `figures/R/`: 600 dpi PNG and vector PDF versions of the R-generated figures.
- `requirements.txt`: Python package versions used for the analysis.
- `R_environment.txt`: R and R-package versions used for figure generation.

## Analysis sequence

1. Obtain MIMIC-IV v3.1 and eICU-CRD v2.0 through PhysioNet.
2. Configure local database paths used by `prepare_mimic_cohort.py` and `prepare_eicu_cohort.py`.
3. Build the MIMIC-IV and eICU-CRD cohorts.
4. Extract diagnosis flags and mechanistic laboratory outcomes.
5. Run the core, advanced, and extended statistical analyses.
6. Run `redraw_figures_v10.R` with `FIG_ROOT` pointing to the directory containing `work/` and `tables/`.
7. Use `build_report_v4_config.py` with the local manuscript-generation toolchain to assemble the Word manuscript.
8. Use `export_data_pdfs.py` to build a local data-verification package when authorized patient-level access is available.

The scripts reflect the local Windows analysis environment. Paths for the controlled source databases must be supplied by the user. The R figure workflow can run with the ASCII `FIG_ROOT` directory documented in the script.

## Software

Python versions are listed in `requirements.txt`. R versions are listed in `R_environment.txt`.

## Key result files

- `table2_nnc_quantification.csv`: NNC burden and component summaries.
- `table3_reclassification_metrics.csv`: agreement and reclassification metrics.
- `table4_dose_response_summary.csv`: restricted cubic spline summaries.
- `table7_dose_response_sensitivity.csv`: sensitivity family.
- `table8_mechanistic_outcomes.csv`: mechanism outcomes.
- `table9_evalues_and_negative_controls.csv`: E-values and negative controls.
- `table10_mice50_imputation_results.csv`: 50-imputation results.
- `table12_measurement_error_metrics.csv`: ICC, bias, limits of agreement, and calibration.
- `table13_reclassification_by_threshold_distance.csv`: threshold-distance results.
- `table14_temporal_stability.csv`: annual result summaries.
- `table15_subgroup_nnc_structure.csv`: subgroup descriptions.
- `table16_regression_calibration.csv`: regression-calibration estimates.
- `reference_verification_40.csv`: PubMed/Crossref verification record for 40 references.

## Interpretation boundary

This repository supports reproducibility and audit of a measurement-error analysis. It does not provide clinical recommendations for adjusting enteral nutrition. The observational results do not establish that NNC correction improves mortality or that a spline minimum represents an optimal energy target.

## License

No license has been assigned. Reuse of the code and figures requires permission from the study team until a license is added.
