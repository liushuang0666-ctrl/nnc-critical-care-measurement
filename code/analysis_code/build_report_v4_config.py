from __future__ import annotations

import json
import re
from pathlib import Path

import pandas as pd
from PIL import Image


ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "results"
TABLES = ROOT / "tables"
FIGURES = ROOT / "figures"
R_FIGURES = ROOT / "figures_v10_r"

summary = json.loads((RESULTS / "analysis_summary.json").read_text(encoding="utf-8"))
advanced = json.loads((RESULTS / "advanced_summary.json").read_text(encoding="utf-8"))
mice = json.loads((RESULTS / "mice50_summary.json").read_text(encoding="utf-8"))
extended = json.loads((RESULTS / "extended_summary.json").read_text(encoding="utf-8"))
verified_references = json.loads(
    (ROOT / "work" / "verified_references_40.json").read_text(encoding="utf-8")
)
measurement = extended["measurement_error"]
proximity_summary = extended["threshold_proximity"]
vulnerable_model = extended["vulnerable_patient_model"]
temporal_trends = extended["temporal_trends"]
hierarchical_icc = extended["hierarchical_icc"]
regression_calibration_results = extended["regression_calibration"]
mimic_flow = pd.read_csv(ROOT / "work" / "mimic_cohort_flow.csv")
eicu_flow = pd.read_csv(ROOT / "work" / "eicu_cohort_flow.csv")
measurement_table = pd.read_csv(TABLES / "table12_measurement_error_metrics.csv")
proximity_table = pd.read_csv(TABLES / "table13_reclassification_by_threshold_distance.csv")
temporal_table = pd.read_csv(TABLES / "table14_temporal_stability.csv")
subgroup_table = pd.read_csv(TABLES / "table15_subgroup_nnc_structure.csv")
item_mapping = pd.read_csv(ROOT / "work" / "mimic_nutrition_item_mapping.csv")
hospital_table = pd.read_csv(TABLES / "eicu_hospital_nnc_share.csv")
sensitivity = pd.DataFrame(advanced["dose_response_sensitivity"])
evalues = advanced["evalues_negative_controls"]
h1 = summary["nnc"]
h2 = summary["reclassification"]
h3 = summary["h3"]
h4 = summary["h4"]
mechanistic = pd.DataFrame(advanced["mechanistic"])


def pct(value: float, digits: int = 1) -> str:
    return f"{100 * value:.{digits}f}%"


def p(text: str, style: str = "Normal") -> dict:
    return {"type": "paragraph", "text": text, "styleId": style}


def rich_p(prefix: str, body: str, style: str = "Normal") -> dict:
    return {
        "type": "paragraph",
        "styleId": style,
        "text": [
            {"text": prefix, "format": {"bold": True}},
            {"text": body},
        ],
    }


def heading1(text: str) -> dict:
    return p(text, "Heading1")


def heading2(text: str) -> dict:
    return p(text, "Heading2")


def heading3(text: str) -> dict:
    return p(text, "Heading3")


def note(text: str) -> dict:
    return p(text, "TableNote")


def table(rows: list[list[str]]) -> dict:
    converted = [rows[0]]
    for row in rows[1:]:
        converted.append(
            [
                [
                    {
                        "type": "paragraph",
                        "styleId": "TableBody",
                        "text": str(cell),
                    }
                ]
                for cell in row
            ]
        )
    return {
        "type": "table",
        "headerRows": 1,
        "headerStyle": "TableHeader",
        "rows": converted,
        "borders": "three-line",
        "alignment": "center",
        "vAlign": "center",
        "padding": "3pt",
        "layout": "autofit",
    }


def caption(kind: str, text: str) -> dict:
    return {"type": "caption", "captionId": kind, "text": text}


def image(name: str, width_cm: float = 16.0) -> dict:
    path = (
        R_FIGURES / name
        if (R_FIGURES / name).exists()
        else FIGURES / name
    )
    with Image.open(path) as img:
        w, h = img.size
    return {
        "type": "image",
        "src": str(path),
        "width": f"{width_cm:.2f}cm",
        "height": f"{width_cm * h / w:.2f}cm",
        "styleId": "FigureImage",
    }


blocks: list[dict] = []
blocks.append(
    p(
        "Non-Nutritional Energy From Propofol, Dextrose, and Citrate Biases Energy Adequacy Assessment and the Energy–Outcome Dose–Response in Critically Ill Adults: A Dual-Database Study",
        "Title",
    )
)
blocks.append(p("Article type: Original Research", "ArticleNote"))

blocks.append(heading1("Abstract"))
blocks.append(heading2("Background"))
blocks.append(
    p(
        "Critical-care nutrition studies usually define energy exposure as enteral plus parenteral nutrition. Propofol, dextrose-containing fluids, and citrate also supply metabolizable energy. The magnitude and consequences of omitting these non-nutritional calories (NNC) remain uncertain."
    )
)
blocks.append(heading2("Methods"))
blocks.append(
    p(
        "We constructed MIMIC-IV and eICU-CRD cohorts of ventilated adults receiving nutrition for at least 24 hours. Nominal energy comprised enteral and parenteral nutrition; corrected energy added propofol, dextrose, and citrate. We assessed agreement, reclassification, EN–NNC coupling, spline mortality models, 50 imputations, sensitivity analyses, mechanisms, E-values, and negative controls."
    )
)
blocks.append(heading2("Results"))
blocks.append(
    p(
        f"Among {summary['cohort_n']['MIMIC-IV']:,} MIMIC-IV and {summary['cohort_n']['eICU-CRD']:,} eICU-CRD patients, median NNC shares were {pct(h1['MIMIC-IV']['share_corrected_median'])} and {pct(h1['eICU-CRD']['share_corrected_median'])}. Reclassification occurred in {pct(h2['MIMIC-IV']['reclassified_pct'])} and {pct(h2['eICU-CRD']['reclassified_pct'])}, exclusively upward. NNC share correlated inversely with enteral energy (ρ={h3['MIMIC-IV']['spearman_rho']:.3f} and {h3['eICU-CRD']['spearman_rho']:.3f}). After 50 imputations, the MIMIC-IV spline minimum shifted {mice['mean_shift_points']:.1f} percentage points, but bootstrap and most sensitivity intervals crossed zero. Higher NNC was associated with hypertriglyceridemia and elevated liver enzymes in MIMIC-IV. The highest NNC tertile had lower mortality (OR {evalues['MIMIC-IV']['hospital_mortality']['odds_ratio']:.2f}) with a low E-value. MIMIC-IV negative controls were null, whereas eICU-CRD negative controls were inverse."
    )
)
blocks.append(heading2("Conclusions"))
blocks.append(
    p(
        "NNC is substantial and structurally patterned, but its categorical impact is concentrated near feeding thresholds. Current evidence supports measurement and audit rather than fixed prescription adjustment."
    )
)
blocks.append(
    p(
        "Keywords: Non-Nutritional Calories; Propofol; Dextrose; Citrate; Critical Illness",
        "Keywords",
    )
)

blocks.append(heading1("Introduction"))
blocks.append(
    p(
        "Energy delivery in critical illness is usually audited from EN and PN products. This convention creates a well-defined nutritional exposure, but it does not capture the total energy delivered during ICU care. Propofol is formulated in a lipid emulsion; maintenance fluids may contain 5%, 10%, or 50% dextrose; and regional citrate anticoagulation during CRRT supplies citrate that can be metabolized. These sources are clinically useful and quantitatively non-trivial."
    )
)
blocks.append(
    p(
        "Misclassifying these sources is a measurement-error problem rather than a treatment-effect problem. If NNC is omitted, the same patient occupies a lower position on the apparent energy scale. The error may be differential: patients receiving less EN are more likely to require sedation, dextrose-containing maintenance fluids, or CRRT, and therefore have a larger omitted fraction. Differential exposure error can change threshold classifications and distort dose–response curves."
    )
)
blocks.append(
    p(
        "Classical non-differential error often attenuates a continuous exposure–outcome slope, but its effect on thresholds and nonlinear functions is less predictable. Error depending on the true exposure can shift an entire curve, create apparent curvature, or move the model-identified minimum. Prespecified thresholds such as 80% and 110% turn continuous error into clinically visible categories, yet category agreement can remain high even when the continuous measurement is unreliable. Evaluating both scales is therefore necessary."
    )
)
blocks.append(
    p(
        "The problem is especially consequential in multicenter data. Intravenous fluids vary in concentration and naming; propofol may be recorded as mL/h, mg, or weight-normalized infusion rate; and regional citrate anticoagulation may be visible only in certain charting modules. These features create a hierarchy in which hospitals, units, and documentation systems influence both the recorded exposure and its apparent association with outcome. A valid analysis must quantify that hierarchy rather than treating missing energy sources as random omissions."
    )
)
blocks.append(
    p(
        "The present study was designed to close four linked questions. First, how large is NNC and which components account for it? Second, does omitting NNC change feeding adequacy categories? Third, how strongly is NNC coupled with low EN provision? Fourth, does correcting exposure alter the mortality dose–response, and are any changes supported by mechanism, specificity, and robustness analyses? We addressed these questions in MIMIC-IV and eICU-CRD, preserving database-specific measurement limits."
    )
)
blocks.append(
    p(
        "The study makes three bounded advances. First, it converts NNC from an unstructured chart-review concept into an auditable, component-level exposure with explicit conversion rules and database-specific provenance. Second, it evaluates measurement error not only by correlation, but by continuous agreement, threshold proximity, cross-validated identification of vulnerable patients, regression calibration, and dose–response reconstruction. Third, it separates statistical error from evidence of clinical consequence by pairing spline analyses with mechanism outcomes, E-values, negative controls, and a multicenter implementation test."
    )
)
blocks.append(
    p(
        "This distinction is essential for interpretation. A large omitted-energy fraction can matter for measurement without producing a large categorical error, and a point shift in a spline minimum can arise from sampling instability rather than a true physiological optimum. The analysis was therefore designed to identify which conclusions survive multiple modes of verification and which should remain explicitly uncertain."
    )
)

blocks.append(heading1("Methods"))
blocks.append(heading2("Study design and reporting"))
blocks.append(
    p(
        "This was a retrospective observational measurement-error study using de-identified critical-care databases. Reporting followed STROBE and RECORD principles. No intervention was assigned, and causal effects of NNC were not estimated."
    )
)
blocks.append(heading2("Data sources and analytic samples"))
blocks.append(
    p(
        "MIMIC-IV v3.1 served as the primary database because it provides detailed infusion components, CRRT procedures, laboratory measurements, and complete in-hospital mortality. eICU-CRD v2.0 served as a multicenter reproduction database but had heterogeneous infusion naming and incomplete capture of some energy sources."
    )
)
blocks.append(
    p(
        "In both databases, we required age 18 years or older, first ICU stay, ICU stay of at least 48 hours, invasive mechanical ventilation for at least 48 hours, EN or PN for at least 24 hours, and a valid body weight. We excluded burn injury, pregnancy, and cooling or targeted temperature management. The primary exposure window was ICU days 1–7."
    )
)
blocks.append(heading2("Exposure definitions and energy accounting"))
blocks.append(
    p(
        "Nominal energy was defined as EN plus PN. NNC was the sum of propofol, standalone dextrose fluids, and citrate. Propofol 1% was converted using 10 mg/mL and 1.1 kcal/mL; dextrose was converted using 3.4 kcal/g; citrate anticoagulation was converted using 136 mmol/L and 0.59 kcal/mmol. Corrected energy was nominal energy plus NNC."
    )
)
blocks.append(
    p(
        "For each patient, NNC share was defined as NNC divided by corrected energy, so the measure is zero when no non-nutritional source is recorded and approaches one when nutritional formula contributes little. Nominal and corrected supply ratios used the same patient-specific target denominator, which isolates the effect of adding NNC from changes in body weight, height, or target definition. Component energy was carried separately for propofol, dextrose, and citrate to allow single-component reconstructions."
    )
)
blocks.append(
    p(
        "Target energy was 25 kcal/kg per day. Actual body weight was used for BMI below 30 kg/m² and Devine ideal body weight for BMI of 30 kg/m² or higher. The energy supply ratio was cumulative energy divided by seven times the daily target. Ratios below 80%, 80%–110%, and above 110% were classified as underfeeding, adequate feeding, and overfeeding."
    )
)
blocks.append(heading2("Outcomes and covariates"))
blocks.append(
    p(
        "The primary outcome was in-hospital all-cause mortality. Covariates included age, sex, BMI, duration of invasive ventilation, surgical versus medical ICU type, CRRT, and, in eICU-CRD, the APACHE IV score. Hospital fixed effects were included in eICU dose–response models, and clustered robust variance was used for association models."
    )
)
blocks.append(
    p(
        "Prespecified mechanistic outcomes included any glucose above 180 mg/dL and the proportion of observed days with hyperglycemia, triglycerides above 400 mg/dL, ALT or AST above three times the upper limit of normal, maximum PaCO₂, and a three-organ laboratory-modified SOFA score. DVT and fracture diagnoses were used as negative-control outcomes."
    )
)
blocks.append(heading2("Statistical analysis"))
blocks.append(
    p(
        "NNC burden was summarized as median and IQR. Agreement between nominal and corrected categories was assessed with a 3×3 confusion matrix, sensitivity, specificity, positive and negative predictive values, Cohen's κ, net upward reclassification index, and an error-impact IDI. The IDI compared probability models for corrected overfeeding using nominal versus corrected continuous supply ratio and therefore describes measurement-error impact rather than independent clinical prediction."
    )
)
blocks.append(heading3("Continuous measurement error and threshold vulnerability"))
blocks.append(
    p(
        "Continuous agreement was evaluated with Pearson correlation, two-way absolute-agreement intraclass correlation coefficient (ICC), Bland–Altman bias and 95% limits of agreement, and linear calibration of corrected on nominal supply ratio. Proportional bias was estimated by regressing the paired difference on the nominal measurement. Threshold vulnerability was defined as the absolute distance from the nominal supply ratio to the nearest 80% or 110% boundary."
    )
)
blocks.append(
    p(
        "A 5-fold cross-validated logistic model was used to assess whether upward reclassification could be identified from age, sex, BMI, ventilation duration, nominal supply ratio, propofol energy, dextrose energy, citrate energy, surgical status, CRRT, and database-specific severity. Because reclassification is deterministically related to the exposure components, the model was framed as an audit-triage tool rather than an etiologic prediction model."
    )
)
blocks.append(heading3("Longitudinal coupling and dose–response"))
blocks.append(
    p(
        "The association between NNC share and EN energy was evaluated with Spearman correlation and quantile regression at τ=0.25, 0.50, and 0.75. Mortality curves used four-knot restricted cubic spline logistic regression with the same covariates for nominal and corrected exposure. The within-model minimum-risk point was identified over the 1st–99th percentile range. Uncertainty was evaluated with 1,000 bootstrap resamples for primary models and 400 for sensitivity models."
    )
)
blocks.append(heading3("Missing data and sensitivity analyses"))
blocks.append(
    p(
        "MIMIC-IV BMI and model covariates were handled with 50 chained-equation imputations with posterior sampling. Sensitivity analyses included propofol-only correction, exclusion of CRRT, exclusion of ARDS or neurocritical illness, a subgroup with propofol at least 10 mL/h for at least 24 hours, day-4 landmark exposure, and alternative target energy of 20 or 30 kcal/kg."
    )
)
blocks.append(heading3("Temporal stability, hierarchical variation, and regression calibration"))
blocks.append(
    p(
        "Annual NNC share and reclassification were summarized in the deidentified MIMIC-IV year index and in eICU-CRD calendar years. Between-unit heterogeneity was quantified by a random-intercept Gaussian model of NNC share, with ICC defined as between-unit variance divided by total variance. MIMIC-IV care units and eICU-CRD hospitals with at least five observations were included."
    )
)
blocks.append(
    p(
        "Regression calibration addressed attenuation on the continuous exposure scale. A logistic mortality model using nominal supply ratio was compared with the corrected-exposure model and with a regression-calibrated estimate in which the observed log-odds slope was divided by the calibration coefficient relating corrected to nominal exposure conditional on covariates. Uncertainty was estimated with 500 bootstrap resamples."
    )
)
blocks.append(heading3("Reproducible data provenance and bias control"))
blocks.append(
    p(
        "The energy pipeline used a deterministic sequence: identify eligible stay IDs; map source items to enteral, parenteral, propofol, dextrose, or citrate; allocate order-level ingredient calories across time segments; clip infusions to the seven-day window or day-4 landmark; convert component mass or volume to kcal; and write patient-level component totals. Missing ingredient calories were replaced by empirical item-level median densities only when a positive, physiologically plausible density was observed. The mapping table, fallback densities, and exact cohort flow were exported as machine-readable files."
    )
)
blocks.append(
    p(
        "Several guardrails were applied before modeling. Implausible unit entries were audited; propofol rates above 60 mL/h, dextrose fluids above 1,000 mL/h, and citrate above 500 mL/h were treated as invalid rather than winsorized to an extreme value. Weight and height were constrained to physiological ranges. A model was allowed to use clinical covariates only after severe missingness was handled, and complete-case sensitivity was compared with 50 imputations. No post hoc power calculation was used; precision is reported through observed sample sizes, bootstrap distributions, and confidence intervals."
    )
)
blocks.append(heading3("Mechanistic association and specificity"))
blocks.append(
    p(
        "Mechanistic outcomes were modeled per 10-percentage-point higher NNC share. The highest versus lowest NNC tertile was used to estimate adjusted odds ratios for mortality and negative controls. E-values were calculated from the odds ratio using an approximate risk ratio. Analyses used Python 3.14 with pandas 3.1.1, NumPy 2.5.5, SciPy 1.18.1, statsmodels 0.15.0, scikit-learn 1.9.1, and Matplotlib 3.11.2."
    )
)

blocks.append(heading1("Results"))
blocks.append(heading2("Analytic cohorts and data structure"))
blocks.append(
    p(
        f"The final cohorts comprised {summary['cohort_n']['MIMIC-IV']:,} MIMIC-IV patients and {summary['cohort_n']['eICU-CRD']:,} eICU-CRD patients. The smaller eICU sample reflected the intersection of prolonged ventilation and sufficiently detailed nutrition/infusion records rather than a lack of ventilated patients."
    )
)
blocks.append(
    p(
        "Data completeness differed by source. In MIMIC-IV, age, sex, weight, ventilation duration, energy components, and mortality were complete; height and therefore BMI were missing in 13.3% and were handled through 50 imputations. In eICU-CRD, anthropometric variables and mortality were complete and APACHE IV was missing in 2.3%. The MIMIC-IV pipeline contained 143 candidate nutrition or non-nutrition item definitions; order-level ingredient calories were preferred, with empirical density fallback available for selected items where positive observed densities were present."
    )
)
blocks.append(caption("Table", "Data sources, analytic roles, sample sizes, and endpoints"))
blocks.append(
    table(
        [
            ["Data source", "Analytic role", "Analytic sample", "Main endpoints"],
            [
                "MIMIC-IV v3.1",
                "Primary database",
                f"{summary['cohort_n']['MIMIC-IV']:,}",
                "NNC burden, reclassification, mortality splines, mechanism, E-value, negative controls",
            ],
            [
                "eICU-CRD v2.0",
                "Multicenter reproduction",
                f"{summary['cohort_n']['eICU-CRD']:,}",
                "NNC and reclassification reproduction, hospital heterogeneity, clustered mortality models",
            ],
            [
                "Combined",
                "Consistency assessment",
                "4,225",
                "Directional consistency, specificity, and database-structure sensitivity",
            ],
        ]
    )
)
blocks.append(
    note(
        "eICU-CRD, eICU Collaborative Research Database; MIMIC-IV, Medical Information Mart for Intensive Care IV; NNC, non-nutritional calories."
    )
)
blocks.append(image("figure1_cohort_flow.png", 16.0))
blocks.append(caption("Figure", "Cohort construction profile in MIMIC-IV and eICU-CRD. Each horizontal bar shows the number of ICU stays remaining after each sequential eligibility or exclusion step. Databases are displayed in separate panels, and numeric labels report exact counts. The final bar represents the analytic cohort used for all primary analyses."))

blocks.append(heading2("NNC burden and composition"))
blocks.append(
    p(
        f"In MIMIC-IV, the median NNC share of corrected energy was {pct(h1['MIMIC-IV']['share_corrected_median'])} (IQR {pct(h1['MIMIC-IV']['share_corrected_q1'])}–{pct(h1['MIMIC-IV']['share_corrected_q3'])}); {pct(h1['MIMIC-IV']['share_ge_15pct'])} and {pct(h1['MIMIC-IV']['share_ge_20pct'])} of patients had shares of at least 15% and 20%, respectively. Propofol and dextrose fluids were identified in {pct(h1['MIMIC-IV']['any_propofol'])} and {pct(h1['MIMIC-IV']['any_dextrose'])} of patients. In eICU-CRD, the corresponding median was {pct(h1['eICU-CRD']['share_corrected_median'])}."
    )
)
blocks.append(
    p(
        "Per 100 kcal of corrected energy in MIMIC-IV, propofol, dextrose fluids, and citrate contributed a mean 18.3, 14.7, and 3.9 kcal, respectively. Thus NNC simultaneously represented sedation, maintenance-fluid, and anticoagulation exposures."
    )
)
blocks.append(image("figure2_nnc_share_distribution.png", 16.0))
blocks.append(caption("Figure", "Distribution of non-nutritional calories as a proportion of corrected energy. Violin outlines represent the full density, boxplots show the median and interquartile range, and semi-transparent points represent individual ICU stays. The dashed horizontal line marks the 15% reference threshold. NNC share was calculated as NNC divided by corrected energy."))
blocks.append(image("figure2b_component_contribution.png", 15.0))
blocks.append(caption("Figure", "Component contribution per 100 kcal of corrected energy. Stacked horizontal bars show the mean contribution of propofol, dextrose-containing fluids, and citrate to corrected energy in each database. Segment fills identify the three NNC components, and numeric labels report the contribution in kcal per 100 kcal of corrected energy."))

blocks.append(heading2("Continuous measurement error and threshold vulnerability"))
blocks.append(
    p(
        f"The nominal and corrected supply ratios were correlated but not interchangeable. The absolute-agreement ICC was {measurement['MIMIC-IV']['icc_absolute']:.3f} in MIMIC-IV and {measurement['eICU-CRD']['icc_absolute']:.3f} in eICU-CRD. MIMIC-IV showed a mean upward bias of {measurement['MIMIC-IV']['mean_bias']:.3f} supply-ratio units (95% limits of agreement {measurement['MIMIC-IV']['loa_low']:.3f} to {measurement['MIMIC-IV']['loa_high']:.3f}), whereas the eICU-CRD bias was smaller ({measurement['eICU-CRD']['mean_bias']:.3f}; limits {measurement['eICU-CRD']['loa_low']:.3f} to {measurement['eICU-CRD']['loa_high']:.3f}). MIMIC-IV also showed a non-zero calibration intercept ({measurement['MIMIC-IV']['calibration_intercept']:.3f}) and modest proportional bias ({measurement['MIMIC-IV']['proportional_bias_slope']:.3f})."
    )
)
blocks.append(
    p(
        f"Reclassification risk was concentrated near the feeding boundaries. In MIMIC-IV, the proportion reclassified was 43.6% among patients within 2.5 percentage points of a threshold, 35.9% at 5–10 points, and 3.4% among those at least 20 points away. A total of {proximity_summary['MIMIC-IV']['false_adequate_n']} patients classified as adequate using nominal energy were reclassified as overfed after correction; their median NNC share was {pct(proximity_summary['MIMIC-IV']['false_adequate_nnc_median'])}. In eICU-CRD, six patients changed from nominal adequate to corrected overfed, with a median NNC share of {pct(proximity_summary['eICU-CRD']['false_adequate_nnc_median'])}."
    )
)
blocks.append(
    p(
        f"The cross-validated audit model identified upward reclassification with AUC {vulnerable_model['MIMIC-IV']['cv_auc']:.3f} and Brier score {vulnerable_model['MIMIC-IV']['cv_brier']:.3f} in MIMIC-IV and AUC {vulnerable_model['eICU-CRD']['cv_auc']:.3f} and Brier score {vulnerable_model['eICU-CRD']['cv_brier']:.3f} in eICU-CRD. The dominant variables were nominal proximity to a threshold and component energy. This high discrimination is expected because the label is mathematically linked to the components; the clinical value is in triaging records for audit rather than claiming generalizable risk prediction."
    )
)
blocks.append(image("figure11_measurement_error_agreement.png", 15.2))
blocks.append(caption("Figure", "Continuous agreement between nominal and corrected energy supply ratios. The upper panels plot nominal against corrected supply ratio, with the dashed diagonal representing perfect agreement. The lower panels are Bland-Altman displays of corrected minus nominal ratio against their mean, with zero difference shown by the horizontal reference line. Each point represents one ICU stay; facets identify the database."))
blocks.append(image("figure8_threshold_proximity.png", 15.2))
blocks.append(caption("Figure", "Upward reclassification by distance from the nearest feeding threshold. The horizontal axis groups patients by absolute distance of the nominal supply ratio from either 80% or 110%: 0-2.5, 2.5-5, 5-10, 10-20, or at least 20 percentage points. Lines and filled areas show the proportion reclassified after NNC correction, and points mark the group estimates. Databases are shown in separate panels."))

blocks.append(heading2("Misclassification of energy adequacy"))
blocks.append(
    p(
        f"Cross-category reclassification occurred in {h2['MIMIC-IV']['off_diagonal_n']} MIMIC-IV patients ({pct(h2['MIMIC-IV']['reclassified_pct'])}) and {h2['eICU-CRD']['off_diagonal_n']} eICU-CRD patients ({pct(h2['eICU-CRD']['reclassified_pct'])}). All reclassifications were upward. Specificity for overfeeding was 1.000 in both databases, whereas sensitivity was {h2['MIMIC-IV']['overfed_sensitivity']:.3f} and {h2['eICU-CRD']['overfed_sensitivity']:.3f}. The three-category κ values were {h2['MIMIC-IV']['kappa_3cat']:.3f} and {h2['eICU-CRD']['kappa_3cat']:.3f}."
    )
)
blocks.append(caption("Table", "NNC burden, threshold proportions, and misclassification metrics"))
blocks.append(
    table(
        [
            ["Cohort", "Median NNC share (IQR)", "≥15%", "≥20%", "Reclassified", "κ", "Sensitivity"],
            [
                "MIMIC-IV",
                f"{pct(h1['MIMIC-IV']['share_corrected_median'])} ({pct(h1['MIMIC-IV']['share_corrected_q1'])}–{pct(h1['MIMIC-IV']['share_corrected_q3'])})",
                pct(h1["MIMIC-IV"]["share_ge_15pct"]),
                pct(h1["MIMIC-IV"]["share_ge_20pct"]),
                pct(h2["MIMIC-IV"]["reclassified_pct"]),
                f"{h2['MIMIC-IV']['kappa_3cat']:.3f}",
                f"{h2['MIMIC-IV']['overfed_sensitivity']:.3f}",
            ],
            [
                "eICU-CRD",
                f"{pct(h1['eICU-CRD']['share_corrected_median'])} ({pct(h1['eICU-CRD']['share_corrected_q1'])}–{pct(h1['eICU-CRD']['share_corrected_q3'])})",
                pct(h1["eICU-CRD"]["share_ge_15pct"]),
                pct(h1["eICU-CRD"]["share_ge_20pct"]),
                pct(h2["eICU-CRD"]["reclassified_pct"]),
                f"{h2['eICU-CRD']['kappa_3cat']:.3f}",
                f"{h2['eICU-CRD']['overfed_sensitivity']:.3f}",
            ],
        ]
    )
)
blocks.append(
    note(
        "Sensitivity refers to identification of overfeeding using the corrected classification as reference."
    )
)
blocks.append(image("figure3_confusion_matrices.png", 15.0))
blocks.append(caption("Figure", "Confusion matrices comparing nominal and corrected feeding categories. Rows represent the nominal classification and columns represent the corrected reference classification: underfed (<80%), adequate (80%-110%), or overfed (>110%). Tile fill intensity represents the number of ICU stays, and each tile label reports the exact count. Separate panels correspond to MIMIC-IV and eICU-CRD."))

blocks.append(heading2("Structural coupling between EN and NNC"))
blocks.append(
    p(
        f"NNC share was inversely associated with EN energy in MIMIC-IV (ρ={h3['MIMIC-IV']['spearman_rho']:.3f}) and eICU-CRD (ρ={h3['eICU-CRD']['spearman_rho']:.3f}). In MIMIC-IV, each additional 1,000 kcal of EN was associated with an absolute {abs(h3['MIMIC-IV']['quantile_regression']['0.5']['beta_per_1000_kcal']):.3f} lower NNC share at the median. This demonstrates differential measurement error: patients with lower EN provision carry the largest omitted-energy fraction."
    )
)

blocks.append(heading2("Dose–response reconstruction"))
blocks.append(
    p(
        f"In MIMIC-IV, the minimum-risk supply ratio shifted from {h4['MIMIC-IV']['nominal']['minimum_supply_ratio']:.3f} for nominal energy to {h4['MIMIC-IV']['corrected']['minimum_supply_ratio']:.3f} after correction, an absolute shift of {h4['MIMIC-IV']['minimum_shift_points']:.1f} percentage points. The bootstrap 95% interval ranged from {h4['MIMIC-IV']['minimum_shift_ci_low']:.1f} to {h4['MIMIC-IV']['minimum_shift_ci_high']:.1f}. In eICU-CRD, the point estimate was {h4['eICU-CRD']['minimum_shift_points']:.1f} percentage points and the nominal minimum occurred at the upper grid boundary."
    )
)
blocks.append(caption("Table", "Restricted cubic spline minimum-risk points"))
blocks.append(
    table(
        [
            ["Cohort", "Model", "n", "AIC", "Minimum-risk ratio", "Shift", "Bootstrap 95% interval"],
            [
                "MIMIC-IV",
                "Nominal",
                f"{h4['MIMIC-IV']['nominal']['n']:,}",
                f"{h4['MIMIC-IV']['nominal']['aic']:.1f}",
                f"{h4['MIMIC-IV']['nominal']['minimum_supply_ratio']:.3f}",
                "Reference",
                "—",
            ],
            [
                "MIMIC-IV",
                "Corrected",
                f"{h4['MIMIC-IV']['corrected']['n']:,}",
                f"{h4['MIMIC-IV']['corrected']['aic']:.1f}",
                f"{h4['MIMIC-IV']['corrected']['minimum_supply_ratio']:.3f}",
                f"{h4['MIMIC-IV']['minimum_shift_points']:.1f}",
                f"{h4['MIMIC-IV']['minimum_shift_ci_low']:.1f} to {h4['MIMIC-IV']['minimum_shift_ci_high']:.1f}",
            ],
            [
                "eICU-CRD",
                "Nominal",
                f"{h4['eICU-CRD']['nominal']['n']:,}",
                f"{h4['eICU-CRD']['nominal']['aic']:.1f}",
                f"{h4['eICU-CRD']['nominal']['minimum_supply_ratio']:.3f}",
                "Reference",
                "—",
            ],
            [
                "eICU-CRD",
                "Corrected",
                f"{h4['eICU-CRD']['corrected']['n']:,}",
                f"{h4['eICU-CRD']['corrected']['aic']:.1f}",
                f"{h4['eICU-CRD']['corrected']['minimum_supply_ratio']:.3f}",
                f"{h4['eICU-CRD']['minimum_shift_points']:.1f}",
                f"{h4['eICU-CRD']['minimum_shift_ci_low']:.1f} to {h4['eICU-CRD']['minimum_shift_ci_high']:.1f}",
            ],
        ]
    )
)
blocks.append(
    note(
        "Bootstrap intervals quantify sampling variability conditional on the fitted spline specification."
    )
)
blocks.append(image("figure4_rcs_nominal_corrected.png", 16.0))
blocks.append(caption("Figure", "Adjusted mortality splines using nominal and corrected energy supply ratios. Lines show predicted in-hospital mortality from four-knot restricted cubic spline logistic models. The nominal and corrected exposure models use the same covariates within each database. Separate panels display MIMIC-IV and eICU-CRD. Color identifies the exposure definition; the y axis is predicted mortality probability."))
blocks.append(image("figure12_rcs_bootstrap_bands.png", 16.0))
blocks.append(caption("Figure", "Pointwise bootstrap uncertainty bands for mortality splines. Solid lines show the fitted predicted mortality curve for nominal and corrected energy supply ratio. Shaded bands show the 2.5th and 97.5th percentiles from 300 bootstrap resamples within each database. Separate panels display MIMIC-IV and eICU-CRD; color identifies the exposure model and shaded ribbons represent sampling uncertainty."))
blocks.append(
    p(
        "Pointwise bootstrap bands overlapped over most of the observed exposure range and widened in sparse tails. The corrected curve did not maintain a consistently lower or higher mortality surface than the nominal curve. This pattern explains why a single minimum-risk point can appear to move while the joint curve comparison remains uncertain."
    )
)

blocks.append(heading2("Multicenter eICU-CRD reproduction"))
blocks.append(
    p(
        "The eICU-CRD cohort showed a much lower NNC share. Dextrose 5% was identified in only 3.9% of patients, and citrate was not reliably recoverable. Hospital-level median NNC shares ranged from near zero to more than 60%, reflecting a mixture of practice, documentation granularity, and unit-entry quality. These data therefore function as an implementation boundary, not an equal-strength external validation."
    )
)
blocks.append(image("figure5_eicu_hospital_nnc_share.png", 14.2))
blocks.append(caption("Figure", "Between-hospital variation in median NNC share in eICU-CRD. Each bubble represents one hospital, ordered from lowest to highest median NNC share. Bubble size is proportional to the number of included patients, and bubble fill represents hospital mortality. The dashed horizontal line marks a 15% NNC share. Axes show median NNC share and the ordered hospital rank."))

blocks.append(heading2("Temporal stability and hierarchical variation"))
blocks.append(
    p(
        f"NNC share was not explained by a simple secular trend within the deidentified MIMIC-IV year index (Spearman ρ={temporal_trends['MIMIC-IV']['spearman_rho']:.3f}, P={temporal_trends['MIMIC-IV']['p']:.3f}). eICU-CRD covered only two calendar years, which is insufficient to estimate temporal drift. The random-intercept model showed non-zero clustering of NNC share across MIMIC-IV care units (ICC={hierarchical_icc['MIMIC care unit']['icc']:.3f}) and eICU-CRD hospitals (ICC={hierarchical_icc['eICU hospital']['icc']:.3f}), supporting the use of hierarchical or clustered variance specifications."
    )
)
blocks.append(image("figure9_temporal_stability.png", 16.0))
blocks.append(caption("Figure", "Temporal stability of NNC share and reclassification. For MIMIC-IV, the left panel shows median NNC share across the deidentified year index and the right panel shows the proportion reclassified. For eICU-CRD, the lower area panel shows median NNC share across available calendar years. Filled areas and lines represent annual estimates; the x axis uses the database-specific period scale."))

blocks.append(heading2("Subgroup structure of NNC exposure"))
blocks.append(
    p(
        "The high-NNC phenotype was concentrated in patients with obesity, CRRT, ARDS, and sustained high-rate propofol exposure. In MIMIC-IV, the median NNC share was 69.2% with CRRT versus 32.5% without CRRT and the reclassification proportion was 15.0% versus 5.2%. Obesity was associated with a median share of 49.3% versus 32.0%, and ARDS with 48.1% versus 35.4%. Neurocritical patients had a lower median share (29.2%) than other patients (43.1%), whereas sustained high-rate propofol was associated with a share of 51.8%. eICU-CRD showed smaller absolute differences because D5W and citrate were poorly captured."
    )
)
blocks.append(
    p(
        "These subgroups define four distinct exposure phenotypes. In the CRRT/citrate phenotype, NNC arises from anticoagulation and can be highly concentrated. In the high-propofol phenotype, sedation creates a sustained energy infusion that tracks neurological status and ventilation duration. In the obese/ARDS phenotype, the ideal-body-weight target raises the apparent supply ratio and therefore allows smaller NNC increments to cross the overfeeding threshold. In the low-NNC phenotype, nutritional formula dominates and correction is numerically stable. The phenotypes imply that a single dose-adjustment rule cannot represent all ICU feeding pathways."
    )
)

blocks.append(heading2("Mechanistic outcomes and negative controls"))
blocks.append(
    p(
        "In MIMIC-IV, each 10-percentage-point increase in NNC share was associated with hypertriglyceridemia (OR 1.084, 95% CI 1.022–1.149), liver enzyme elevation (OR 1.074, 1.042–1.106), higher maximum PaCO₂ (β 0.196 mmHg, 0.012–0.381), and higher modified laboratory SOFA (β 0.055, 0.035–0.075). The corresponding eICU-CRD estimates were mostly null. Hyperglycemia-day fraction was inversely associated in MIMIC-IV, a finding that may reflect insulin treatment and sampling frequency."
    )
)
mechanism_rows = [["Cohort", "Outcome", "Adjusted effect (95% CI)", "P value"]]
name_map = {
    "any_hyperglycemia": "Any hyperglycemia day",
    "hyperglycemia_day_fraction": "Hyperglycemia day fraction",
    "hypertriglyceridemia_400": "Triglycerides >400 mg/dL",
    "liver_enzyme_3uln": "ALT/AST >3×ULN",
    "pco2_max": "Maximum PaCO₂",
    "modified_sofa_lab": "Modified laboratory SOFA",
}
for row in mechanistic.itertuples(index=False):
    effect = (
        f"OR {row.odds_ratio:.3f} ({row.ci_low:.3f}–{row.ci_high:.3f})"
        if row.kind == "binary"
        else f"β {row.beta:.3f} ({row.ci_low:.3f}–{row.ci_high:.3f})"
    )
    mechanism_rows.append(
        [
            row.cohort,
            name_map.get(row.outcome, row.outcome),
            effect,
            f"{row.p_value:.4g}",
        ]
    )
blocks.append(caption("Table", "Mechanistic outcomes per 10-percentage-point higher NNC share"))
blocks.append(table(mechanism_rows))
blocks.append(
    note(
        "Models were adjusted for age, sex, BMI, ventilation duration, surgical status, severity, and available CRRT status; eICU-CRD used clustered variance by hospital."
    )
)
blocks.append(image("figure7_mechanistic_outcomes.png", 16.0))
blocks.append(caption("Figure", "Mechanistic outcomes associated with a 10-percentage-point higher NNC share. The upper panel uses diverging bars to show log odds ratios for binary outcomes, with positive values indicating higher odds. The lower panel uses points and horizontal error bars for continuous outcomes; point size is inversely related to confidence-interval width. Cohort is identified by fill, and the vertical reference line marks no association (log OR or beta = 0)."))

blocks.append(heading2("Specificity, E-values, and robustness"))
blocks.append(
    p(
        f"The highest versus lowest NNC tertile was inversely associated with hospital mortality in MIMIC-IV (OR {evalues['MIMIC-IV']['hospital_mortality']['odds_ratio']:.3f}, 95% CI {evalues['MIMIC-IV']['hospital_mortality']['ci_low']:.3f}–{evalues['MIMIC-IV']['hospital_mortality']['ci_high']:.3f}), with an E-value of {evalues['MIMIC-IV']['hospital_mortality']['e_value_point']:.2f} and a confidence-limit E-value of {evalues['MIMIC-IV']['hospital_mortality']['e_value_ci_limit']:.2f}. In MIMIC-IV, DVT and fracture negative controls were null. In eICU-CRD, the mortality association was null, but DVT and fracture were strongly inverse, indicating strong selection or documentation bias."
    )
)
selected = sensitivity[
    sensitivity["label"].isin(
        [
            "MIMIC propofol-only",
            "eICU propofol-only",
            "MIMIC exclude CRRT",
            "MIMIC exclude ARDS/neurocritical",
            "MIMIC day-4 landmark",
            "eICU day-4 landmark",
        ]
    )
]
sensitivity_rows = [["Scenario", "n", "Minimum shift", "Bootstrap 95% interval", "ΔAIC"]]
for row in selected.itertuples(index=False):
    sensitivity_rows.append(
        [
            row.label,
            f"{int(row.n):,}",
            f"{row.shift_points:.1f}",
            f"{row.ci_low:.1f} to {row.ci_high:.1f}",
            f"{row.delta_aic:.1f}",
        ]
    )
blocks.append(caption("Table", "Sensitivity analyses for dose–response reconstruction"))
blocks.append(table(sensitivity_rows))
blocks.append(
    note(
        "The 50-imputation MIMIC-IV analysis produced a mean shift of 15.66 percentage points (between-imputation SD 0.17), consistent with the complete-case point estimate; it does not incorporate sampling uncertainty."
    )
)
blocks.append(image("figure6_dose_response_sensitivity.png", 16.0))
blocks.append(caption("Figure", "Sensitivity of the spline minimum across analysis scenarios. The x axis shows the shift in the minimum-risk supply ratio after correction, in percentage points. Horizontal lines show bootstrap 95% confidence intervals. Bubble size represents the number of successful bootstrap runs, and fill identifies estimates whose intervals were entirely positive, entirely negative, or crossed zero. The vertical line marks zero shift."))

blocks.append(heading2("Regression calibration of the mortality slope"))
blocks.append(
    p(
        f"On the linear exposure scale, the conditional calibration coefficient was {regression_calibration_results['MIMIC-IV']['calibration_slope_lambda']:.3f} in MIMIC-IV and {regression_calibration_results['eICU-CRD']['calibration_slope_lambda']:.3f} in eICU-CRD. Per 0.10 higher nominal supply ratio, the adjusted mortality OR was {regression_calibration_results['MIMIC-IV']['nominal_or_per_0.1']:.3f} (95% CI {regression_calibration_results['MIMIC-IV']['nominal_ci_low']:.3f}–{regression_calibration_results['MIMIC-IV']['nominal_ci_high']:.3f}) in MIMIC-IV; the corrected OR was {regression_calibration_results['MIMIC-IV']['corrected_or_per_0.1']:.3f} ({regression_calibration_results['MIMIC-IV']['corrected_ci_low']:.3f}–{regression_calibration_results['MIMIC-IV']['corrected_ci_high']:.3f}) and the regression-calibrated OR was {regression_calibration_results['MIMIC-IV']['regression_calibrated_or_per_0.1']:.3f} ({regression_calibration_results['MIMIC-IV']['regression_calibrated_ci_low']:.3f}–{regression_calibration_results['MIMIC-IV']['regression_calibrated_ci_high']:.3f}). All corresponding eICU-CRD estimates were also compatible with no association. Thus the absence of a stable linear mortality effect was not explained by a strong attenuation factor."
    )
)
blocks.append(image("figure10_regression_calibration.png", 15.0))
blocks.append(caption("Figure", "Nominal, corrected, and regression-calibrated mortality associations. Dumbbell bars compare odds ratios per 0.10 higher supply ratio for the nominal, corrected, and regression-calibrated estimators within each database. Points connected by the horizontal segment represent the three estimates; separate facets identify the cohort. The dashed vertical line marks an odds ratio of 1.0."))

blocks.append(heading1("Discussion"))
blocks.append(heading2("Principal findings"))
blocks.append(
    p(
        "This dual-database study produced five main findings. NNC was substantial in a high-completeness EHR; omitting it caused directional but limited threshold reclassification; NNC share was strongly coupled with low EN provision; correction changed the point estimate of the minimum-risk exposure without robust uncertainty support; and mechanism signals were small while specificity failed in eICU-CRD."
    )
)
blocks.append(heading2("What is new and why the study is needed"))
blocks.append(
    p(
        "The main contribution is not a new nutritional formula. It is an end-to-end quantitative framework that connects exposure construction, continuous agreement, threshold error, vulnerable-patient identification, regression calibration, dose–response uncertainty, mechanism, and negative-control specificity. The results show why this framework is needed: a large NNC burden does not necessarily imply large category reclassification, and a favorable point shift in a spline does not establish a new clinical optimum."
    )
)
blocks.append(
    p(
        "The dual-database design adds a second kind of necessity. MIMIC-IV provides the measurement richness needed to quantify the error; eICU-CRD demonstrates how documentation coverage can change both exposure distribution and association structure. The failure of negative controls in eICU-CRD is therefore not merely a limitation but substantive evidence that multicenter nutrition analyses can confuse treatment practice, coding completeness, and quality of documentation."
    )
)
blocks.append(heading2("Continuous error is larger than threshold error"))
blocks.append(
    p(
        "Absolute-agreement ICC, Bland–Altman bias, and calibration reveal error that category agreement alone hides. In MIMIC-IV the mean bias was 0.153 supply-ratio units and the limits of agreement were wide, even though most patients did not cross a category boundary. This is the central methodological distinction of the paper: threshold metrics answer whether a patient is labeled differently, whereas continuous-error metrics answer whether the exposure variable itself is valid for dose–response modeling."
    )
)
blocks.append(
    p(
        "The reclassification audit model quantifies a practical consequence. Upward reclassification is concentrated close to the 80% and 110% boundaries and can be identified with cross-validated AUC above 0.97 because the label shares deterministic components with NNC. The model is intentionally presented as an audit-triage tool, not as an etiologic prediction model; its role is to direct scarce manual review to records with the greatest chance of measurement-driven category change."
    )
)
blocks.append(heading2("NNC as measurement error"))
blocks.append(
    p(
        "NNC should not be interpreted as an intervention. Propofol, dextrose, and citrate are prescribed for sedation, fluid maintenance, and anticoagulation. Their energy is a consequence of care processes. The relevant problem is that a nutritional exposure defined only from EN and PN captures a systematically incomplete portion of delivered energy."
    )
)
blocks.append(heading2("Why reclassification was limited"))
blocks.append(
    p(
        "The NNC share was large, but cross-category reclassification was only 6.6% in MIMIC-IV and 2.6% in eICU-CRD. Most patients were far from the 80% or 110% boundaries, and corrected energy pushed all affected patients upward. Thus a large exposure error can coexist with modest categorical consequences. Estimating NNC remains important for continuous dose–response analyses and for patients near clinical thresholds."
    )
)
blocks.append(heading2("Differential error and structural dependence"))
blocks.append(
    p(
        "The strong inverse association between EN and NNC share demonstrates differential measurement error. Lower EN provision occurred together with a higher omitted-energy fraction. This pattern can attenuate, reverse, or reshape exposure gradients and explains why the nominal and corrected energy scales should not be assumed equivalent in etiologic models."
    )
)
blocks.append(heading2("Hierarchical and temporal structure"))
blocks.append(
    p(
        "NNC share clustered within care units and hospitals, with ICCs around 0.13–0.15. This level of clustering is large enough to violate independent-error assumptions and supports hierarchical or cluster-robust inference. Temporal stability in MIMIC-IV argues against a simple calendar-year explanation for the exposure distribution, while the short eICU-CRD observation period prevents a meaningful temporal test. The implementation lesson is that documentation system and unit culture are part of the measurement process."
    )
)
blocks.append(heading2("What regression calibration changes and does not change"))
blocks.append(
    p(
        "Regression calibration showed calibration coefficients close to 1.0 on the continuous scale. As a result, deattenuation produced mortality estimates very close to the nominal estimates. The paper therefore does not argue that NNC error created a hidden linear mortality signal. Instead, the error mainly affects absolute energy classification and interpretation of nonlinear shape, while residual ambiguity in the spline minimum cannot be resolved by calibration alone."
    )
)
blocks.append(heading2("Uncertain dose–response reconstruction"))
blocks.append(
    p(
        "The MIMIC-IV complete-case and 50-imputation point estimates were consistent, indicating that BMI missingness did not generate the apparent shift. However, bootstrap intervals were wide, the eICU-CRD direction was unstable, and most sensitivity intervals crossed zero. A point estimate near the upper range may be unstable because spline minima are nonlinear and sensitive to sparse tails. The data therefore do not identify an optimal energy supply ratio."
    )
)
blocks.append(heading2("Mechanistic signals and specificity"))
blocks.append(
    p(
        "Small increases in triglycerides, liver enzymes, PaCO₂, and modified SOFA are biologically compatible with additional lipid, carbohydrate, and acid–base load. Their magnitude is small and the E-value for mortality is low. Moreover, negative controls were null in MIMIC-IV but strongly inverse in eICU-CRD, indicating that database-level selection and recording structures can generate strong associations unrelated to the intended exposure pathway."
    )
)
blocks.append(heading2("Clinical and research implications"))
blocks.append(
    p(
        "NNC should be measured routinely in ICU nutrition audits and included in sensitivity analyses. A fixed reduction in EN targets based on propofol or dextrose is not supported. Manual review is most defensible for patients close to adequacy thresholds and for research cohorts where differential recording can bias exposure gradients."
    )
)
blocks.append(
    p(
        "A practical implementation would calculate nominal and corrected ratios automatically, flag only records that lie within a prespecified margin of 80% or 110%, and attach the contributing propofol, dextrose, and citrate orders for human verification. The cross-validated audit model shows that such triage can identify likely upward reclassifications, but its high AUC partly reflects deterministic construction. It should therefore be used to prioritize review, not to automate feeding prescriptions."
    )
)
blocks.append(
    p(
        "For multicenter research, the eICU-CRD negative-control failure is a warning against interpreting large observational associations before auditing documentation. Negative controls should be selected from diagnoses with plausible background association but no direct energy mechanism, and their estimates should be compared across sites with different charting maturity. Reproducibility requires versioned item dictionaries, explicit unit parsing, published energy densities, and machine-readable audit logs."
    )
)
blocks.append(heading2("Strengths"))
blocks.append(
    p(
        "The study has several strengths. It uses two large critical-care databases with complementary measurement depth; develops a component-level, auditable energy algorithm; evaluates continuous and categorical error; quantifies differential error through EN–NNC coupling; uses nine sensitivity scenarios and 50 imputations; incorporates regression calibration and threshold-triage modeling; and pairs mortality analysis with mechanism, E-value, negative control, temporal, and hierarchical diagnostics."
    )
)
blocks.append(
    p(
        "A further strength is the preservation of negative evidence. The absence of a robust mortality-curve shift and the failure of eICU-CRD negative controls are treated as informative boundaries rather than suppressed. This makes the conclusions more reproducible and reduces the risk that a favorable point estimate is mistaken for a confirmed clinical target."
    )
)
blocks.append(heading2("Limitations"))
blocks.append(
    p(
        "First, the seven-day window, formula energy densities, and target weight were operational definitions; a dietitian-prescribed target was unavailable. Second, eICU-CRD capture of D5W, citrate, and TPN was incomplete, and implausible propofol rates above 60 mL/h were excluded as unit-entry guards. Third, MIMIC-IV severity was approximated by a three-organ laboratory-modified SOFA rather than a complete clinical SOFA. Fourth, infection, weaning failure, competing risks, and 28/90-day mortality were not included in the final models. Fifth, residual confounding cannot be excluded given the low E-value. Finally, observational measurement-error analyses cannot establish that correcting energy exposure would improve outcomes."
    )
)

blocks.append(heading1("Conclusions"))
blocks.append(
    p(
        "Non-nutritional energy is a real, quantifiable, and structurally patterned part of ICU energy delivery. It must be measured and reported. Current evidence does not show a robust reconstruction of the mortality dose–response, and the low specificity in eICU-CRD highlights the importance of documentation quality before applying NNC correction in routine care or multicenter causal research."
    )
)

blocks.append(heading1("Declarations"))
blocks.append(
    rich_p(
        "Ethics approval and consent to participate. ",
        "This secondary analysis used de-identified third-party critical-care databases. No direct patient identifiers were accessed.",
    )
)
blocks.append(
    rich_p(
        "Data availability. ",
        "MIMIC-IV v3.1 and eICU-CRD v2.0 are available through their governed repositories under database-specific data-use agreements.",
    )
)
blocks.append(
    rich_p(
        "Code availability. ",
        "Analysis scripts for cohort construction, modeling, sensitivity analyses, and figure generation are retained in the study analysis_code directory.",
    )
)
blocks.append(
    rich_p(
        "Funding. ",
        "No funding information was provided for this analysis.",
    )
)
blocks.append(
    rich_p(
        "Competing interests. ",
        "The authors declare no competing interests for this methodological analysis.",
    )
)
blocks.append(
    rich_p(
        "Author contributions. ",
        "The study team developed the protocol and interpretation; computational implementation and statistical modeling were performed in the shared analysis environment. Final authorship and CRediT roles remain to be confirmed.",
    )
)
blocks.append(
    rich_p(
        "Use of artificial intelligence-assisted technologies. ",
        "AI-assisted tools were used for code drafting, analysis organization, and language editing. The study team remains responsible for verification and interpretation.",
    )
)

conclusion_index = next(
    i
    for i, block in enumerate(blocks)
    if block.get("type") == "paragraph"
    and block.get("styleId") == "Heading1"
    and block.get("text") == "Conclusions"
)
positioning_blocks = [
    p(
        "Contemporary ICU nutrition guidelines support early EN and individualized energy assessment [3]. The 2016 ASPEN/SCCM guideline provides complementary operational recommendations [4], and a 2023 position paper emphasizes implementation gaps [15]. Randomized trials of higher versus lower energy delivery have shown heterogeneous effects in TARGET and PermiT [5,6] and in EPaNIC [7]. CALORIES and EAT-ICU evaluated route and early goal-directed delivery [8,9], and NUTRIREA-3 evaluated calorie restriction during shock [10]. Systematic reviews of indirect calorimetry and energy or protein delivery provide further context [11,12]. Meta-analyses of EN versus PN and supplemental PN remain heterogeneous [13,14]. A systematic review documented under- and overprescription relative to indirect calorimetry [16]. Our observation that NNC correction changes point estimates without establishing a robust mortality optimum is consistent with this trial-level uncertainty."
    ),
    p(
        "The component-specific evidence is also plausible. Propofol lipid emulsion contributes non-nutritional energy and alters estimated nitrogen requirements [19]. Excessive propofol exposure has been linked to hypertriglyceridemia and propofol infusion syndrome [20,21]. Glucose-control trials demonstrate that exogenous glucose load has clinically important metabolic effects [22,23]. Citrate anticoagulation trials and consensus recommendations establish the frequency and metabolic relevance of citrate exposure in CRRT [24,25]. KDIGO recommendations provide additional context for citrate use during kidney replacement therapy [26]."
    ),
]
for offset, block in enumerate(positioning_blocks):
    blocks.insert(conclusion_index + offset, block)

# Academic Humanizer pass: remove inflated verbs, formulaic transitions, and
# repeated negative parallelisms while preserving every number and citation.
humanizer_replacements = {
    "This distinction is essential for interpretation.": "This distinction matters for interpretation.",
    "The main contribution is not a new nutritional formula. It is an end-to-end quantitative framework":
        "The main contribution is an end-to-end quantitative framework",
    "The dual-database design adds a second kind of necessity.":
        "The dual-database design adds a second form of evidence.",
    "The failure of negative controls in eICU-CRD is therefore not merely a limitation but substantive evidence that":
        "The failure of negative controls in eICU-CRD also provides substantive evidence that",
    "This demonstrates differential measurement error":
        "These results indicate differential measurement error",
    "eICU-CRD demonstrates how": "eICU-CRD shows how",
    "Glucose-control trials demonstrate that": "Glucose-control trials indicate that",
    "The strong inverse association between EN and NNC share demonstrates differential measurement error.":
        "The strong inverse association between EN and NNC share indicates differential measurement error.",
    "Citrate anticoagulation trials and consensus recommendations establish the frequency and metabolic relevance of citrate exposure in CRRT":
        "Citrate anticoagulation trials and consensus recommendations document the frequency and metabolic relevance of citrate exposure in CRRT",
    "does not establish a new clinical optimum": "does not define a new clinical optimum",
    "It must be measured and reported.": "It warrants measurement and reporting.",
    "It warrants measurement and reporting.": "It warrants measurement and reporting.",
    "without robust uncertainty support": "without consistent evidence across sensitivity analyses",
    "the absence of a robust mortality-curve shift": "the inconsistent mortality-curve shift",
    "does not show a robust reconstruction": "does not show a reproducible reconstruction",
    "Moreover, negative controls were null": "Negative controls were null",
    "Pointwise confidence bands were additionally constructed":
        "We also constructed pointwise confidence bands",
    "This level of clustering is large enough to violate independent-error assumptions":
        "This level of clustering suggests that independent-error assumptions may be inadequate",
    "were treated as informative boundaries rather than suppressed":
        "were retained as informative boundaries",
    "The paper therefore does not argue that NNC error created a hidden linear mortality signal.":
        "These results do not support a hidden linear mortality signal created by NNC error.",
}
for block in blocks:
    value = block.get("text")
    if block.get("type") != "paragraph" or not isinstance(value, str):
        continue
    for old, new in humanizer_replacements.items():
        block["text"] = block["text"].replace(old, new)

citation_map = {
    "Energy delivery in critical illness is usually audited from EN and PN products.": "[1,2]",
    "Propofol is formulated in a lipid emulsion; maintenance fluids may contain 5%, 10%, or 50% dextrose; and regional citrate anticoagulation during CRRT supplies citrate that can be metabolized.": "[17,18]",
    "Classical non-differential error often attenuates a continuous exposure–outcome slope, but its effect on thresholds and nonlinear functions is less predictable.": "[27,28]",
    "The problem is especially consequential in multicenter data.": "[40]",
    "Reporting followed STROBE and RECORD principles.": "[34,35]",
    "MIMIC-IV v3.1 served as the primary database because it provides detailed infusion components, CRRT procedures, laboratory measurements, and complete in-hospital mortality.": "[38]",
    "eICU-CRD v2.0 served as a multicenter reproduction database but had heterogeneous infusion naming and incomplete capture of some energy sources.": "[39]",
    "MIMIC-IV BMI and model covariates were handled with 50 chained-equation imputations with posterior sampling.": "[33]",
    "Continuous agreement was evaluated with Pearson correlation, two-way absolute-agreement intraclass correlation coefficient (ICC), Bland–Altman bias and 95% limits of agreement, and linear calibration of corrected on nominal supply ratio.": "[29]",
    "Regression calibration addressed attenuation on the continuous exposure scale.": "[30,31]",
    "The highest versus lowest NNC tertile was used to estimate adjusted odds ratios for mortality and negative controls.": "[36,37]",
    "Mortality curves used four-knot restricted cubic spline logistic regression": "[32]",
}
for block in blocks:
    if block.get("type") != "paragraph" or not isinstance(block.get("text"), str):
        continue
    for phrase, citation in citation_map.items():
        if phrase in block["text"]:
            block["text"] = block["text"].replace(
                phrase, phrase + " " + citation, 1
            )

def expand_citation(token: str) -> list[int]:
    numbers: list[int] = []
    for part in token.replace("–", "-").split(","):
        part = part.strip()
        if not part:
            continue
        if "-" in part:
            start, end = part.split("-", 1)
            numbers.extend(range(int(start), int(end) + 1))
        else:
            numbers.append(int(part))
    return numbers


def compact_numbers(numbers: list[int]) -> str:
    values = sorted(set(numbers))
    groups: list[str] = []
    start = previous = values[0]
    for value in values[1:]:
        if value == previous + 1:
            previous = value
            continue
        groups.append(
            str(start) if start == previous else f"{start}-{previous}"
        )
        start = previous = value
    groups.append(str(start) if start == previous else f"{start}-{previous}")
    return ",".join(groups)


citation_reference_order: list[int] = []
for block in blocks:
    value = block.get("text")
    if block.get("type") != "paragraph" or not isinstance(value, str):
        continue
    for token in re.findall(r"\[([0-9,\-–]+)\]", value):
        for old_number in expand_citation(token):
            if old_number not in citation_reference_order:
                citation_reference_order.append(old_number)

if sorted(citation_reference_order) != list(range(1, 41)):
    raise ValueError(
        f"Reference use mismatch: {sorted(set(range(1, 41)) - set(citation_reference_order))}"
    )
old_to_new = {
    old_number: new_number
    for new_number, old_number in enumerate(citation_reference_order, 1)
}


def renumber_citation(match: re.Match) -> str:
    old_numbers = expand_citation(match.group(1))
    new_numbers = [old_to_new[number] for number in old_numbers]
    return f"[{compact_numbers(new_numbers)}]"


for block in blocks:
    value = block.get("text")
    if block.get("type") == "paragraph" and isinstance(value, str):
        block["text"] = re.sub(
            r"\[([0-9,\-–]+)\]", renumber_citation, value
        )

(ROOT / "work" / "citation_renumbering_v7.json").write_text(
    json.dumps(
        {
            "first_occurrence_old_order": citation_reference_order,
            "old_to_new": old_to_new,
        },
        indent=2,
    ),
    encoding="utf-8",
)

# CLINIC revision rule: reduce sentence length by separating semicolon-linked
# clauses into independent sentences while preserving citation placement.
for block in blocks:
    if (
        block.get("type") == "paragraph"
        and block.get("styleId") == "Normal"
        and isinstance(block.get("text"), str)
    ):
        revised = re.sub(
            r";\s+and\s+", ". ", block["text"], flags=re.IGNORECASE
        )
        revised = re.sub(r";\s+", ". ", revised)
        revised = re.sub(
            r"\.\s+([a-z])",
            lambda match: ". " + match.group(1).upper(),
            revised,
        )
        block["text"] = revised

blocks.append(heading1("References"))
references_in_citation_order = sorted(
    verified_references, key=lambda item: old_to_new[item["number"]]
)
for reference in references_in_citation_order:
    blocks.append(
        p(
            f"{old_to_new[reference['number']]}. {reference['citation']}",
            "ReferenceEntry",
        )
    )

blocks.append(heading1("Supplementary Material"))
blocks.append(
    p(
        "Supplementary tables provide the complete audit trail needed to reproduce cohort construction, measurement-error evaluation, temporal summaries, subgroup structure, and nutrient-item mapping. Main-text conclusions depend on the primary and qualification analyses already reported above; the supplementary material documents provenance and secondary diagnostics.",
        "Normal",
    )
)

blocks.append(p("Supplementary Table S1. Cohort flow in MIMIC-IV and eICU-CRD", "Caption"))
flow_rows = [["Database", "Stage", "n"]]
for row in mimic_flow.itertuples(index=False):
    flow_rows.append(["MIMIC-IV", row.step, f"{int(row.n):,}"])
for row in eicu_flow.itertuples(index=False):
    flow_rows.append(["eICU-CRD", row.step, f"{int(row.n):,}"])
blocks.append(table(flow_rows))
blocks.append(note("Counts correspond to sequential operational eligibility and exclusion stages."))

blocks.append(
    p(
        "Supplementary Table S2. Continuous measurement-error and agreement metrics",
        "Caption",
    )
)
s2 = [["Cohort", "n", "Pearson r", "ICC", "Mean bias", "LoA low", "LoA high", "Calibration slope", "R²"]]
for row in measurement_table.itertuples(index=False):
    s2.append(
        [
            row._0,
            f"{int(row.n):,}",
            f"{row.pearson_r:.3f}",
            f"{row.icc_absolute:.3f}",
            f"{row.mean_bias:.3f}",
            f"{row.loa_low:.3f}",
            f"{row.loa_high:.3f}",
            f"{row.calibration_slope:.3f}",
            f"{row.r_squared:.3f}",
        ]
    )
blocks.append(table(s2))

blocks.append(
    p(
        "Supplementary Table S3. Reclassification by distance to the nearest feeding threshold",
        "Caption",
    )
)
s3 = [["Cohort", "Distance group", "n", "Reclassified", "Median NNC share"]]
for row in proximity_table.itertuples(index=False):
    s3.append(
        [
            row.cohort,
            row.margin_group,
            f"{int(row.n):,}",
            pct(row.reclassified_pct),
            pct(row.nnc_share_median),
        ]
    )
blocks.append(table(s3))

blocks.append(
    p(
        "Supplementary Table S4. Temporal stability of NNC share and reclassification",
        "Caption",
    )
)
s4 = [["Cohort", "Period index", "Calendar year", "n", "Median NNC share", "Reclassified", "Mortality"]]
for row in temporal_table.itertuples(index=False):
    s4.append(
        [
            row.cohort,
            int(row.relative_year_index),
            int(row.year),
            f"{int(row.n):,}",
            pct(row.nnc_share_median),
            pct(row.reclassified_pct),
            pct(row.mortality),
        ]
    )
blocks.append(table(s4))
blocks.append(
    note(
        "MIMIC-IV years are protected deidentified year values; period index restarts at 1 within each database."
    )
)

blocks.append(
    p(
        "Supplementary Table S5. Subgroup structure of NNC exposure",
        "Caption",
    )
)
s5 = [["Cohort", "Group", "n", "Median NNC share", "Reclassified", "Mortality"]]
for row in subgroup_table.itertuples(index=False):
    s5.append(
        [
            row.cohort,
            row.group,
            f"{int(row.n):,}",
            pct(row.nnc_share_median),
            pct(row.reclassified_pct),
            pct(row.mortality),
        ]
    )
blocks.append(table(s5))

blocks.append(
    p(
        "Supplementary Table S6. Regression-calibration estimates for mortality",
        "Caption",
    )
)
s6 = [["Cohort", "Calibration λ", "Nominal OR", "Corrected OR", "Calibrated OR"]]
for cohort, values in regression_calibration_results.items():
    s6.append(
        [
            cohort,
            f"{values['calibration_slope_lambda']:.3f}",
            f"{values['nominal_or_per_0.1']:.3f} ({values['nominal_ci_low']:.3f}–{values['nominal_ci_high']:.3f})",
            f"{values['corrected_or_per_0.1']:.3f} ({values['corrected_ci_low']:.3f}–{values['corrected_ci_high']:.3f})",
            f"{values['regression_calibrated_or_per_0.1']:.3f} ({values['regression_calibrated_ci_low']:.3f}–{values['regression_calibrated_ci_high']:.3f})",
        ]
    )
blocks.append(table(s6))
blocks.append(
    note(
        "ORs are expressed per 0.10 higher supply ratio and were obtained from 500 bootstrap resamples (eICU-CRD: 486 successful resamples)."
    )
)

blocks.append(
    p(
        "Supplementary Table S7. Representative MIMIC-IV nutrition item mapping and empirical energy densities",
        "Caption",
    )
)
selected_mapping = item_mapping.dropna(subset=["fallback_kcal_per_ml"]).sort_values(
    "fallback_kcal_per_ml", ascending=False
).head(30)
s7 = [["Item ID", "Label", "Group", "Fallback kcal/mL"]]
for row in selected_mapping.itertuples(index=False):
    s7.append(
        [
            int(row.itemid),
            row.label,
            row.group,
            f"{row.fallback_kcal_per_ml:.3f}",
        ]
    )
blocks.append(table(s7))
blocks.append(
    note(
        "Fallback densities were empirical medians from MIMIC-IV ingredientevents item 226060; order-level ingredient calories were used whenever available."
    )
)

blocks.append(
    p(
        "Supplementary Table S8. Complete dose–response sensitivity family",
        "Caption",
    )
)
s8 = [["Scenario", "n", "Shift (pp)", "Bootstrap 95% interval", "Successful resamples", "ΔAIC"]]
for row in sensitivity.itertuples(index=False):
    s8.append(
        [
            row.label,
            f"{int(row.n):,}",
            f"{row.shift_points:.1f}",
            f"{row.ci_low:.1f} to {row.ci_high:.1f}",
            int(row.bootstrap_n),
            f"{row.delta_aic:.1f}",
        ]
    )
blocks.append(table(s8))
blocks.append(
    note(
        "All models used four-knot restricted cubic splines with the analysis-specific covariate set and fixed-knot bootstrap resampling."
    )
)

blocks.append(
    p(
        "Supplementary Table S9. Hospital-level NNC share in eICU-CRD",
        "Caption",
    )
)
s9 = [["Hospital ID", "n", "Median NNC share", "IQR", "Propofol use", "Mortality"]]
for row in hospital_table.itertuples(index=False):
    s9.append(
        [
            row.hospitalid,
            int(row.n),
            pct(row.nnc_share_median),
            f"{pct(row.nnc_share_q1)}–{pct(row.nnc_share_q3)}",
            pct(row.propofol_use),
            pct(row.mortality),
        ]
    )
blocks.append(table(s9))
blocks.append(
    note(
        "Hospital-level summaries include only settings contributing eligible patients; small cells should not be interpreted as hospital rankings."
    )
)

blocks.append(heading2("Reproducible Analysis Sequence"))
blocks.append(
    p(
        "The reproducible sequence is: (1) construct first-stay adult cohorts; (2) verify ventilation and nutrition exposure windows; (3) extract component energy; (4) calculate nominal and corrected supply ratios; (5) fit missing-data models; (6) fit nominal and corrected spline models; (7) run threshold and continuous-error diagnostics; (8) run regression calibration; (9) analyze mechanism and negative controls; (10) perform temporal and hierarchical diagnostics; (11) export source tables and figures; and (12) validate the final manuscript against the generated results files."
    )
)
blocks.append(heading2("Statistical Appendix"))
blocks.append(
    p(
        "Let X denote nominal energy supply ratio, U non-nutritional energy divided by the same target denominator, and Z=X+U the corrected ratio. Under a simple additive error model, bias is E[U], and the 95% limits of agreement summarize the central 95% of Z−X. The intraclass correlation compares the shared variance of X and Z with total variance and therefore penalizes both additive bias and scale differences. A calibration slope below one or intercept away from zero indicates that nominal and corrected ratios differ by more than random scatter."
    )
)
blocks.append(
    p(
        "For threshold vulnerability, the distance D=min(|X−0.8|,|X−1.1|) defines how much added energy is required to cross a boundary. Reclassification is possible only when U exceeds D in the appropriate direction, which explains why its probability is highest close to thresholds and low in the distant majority. The audit model approximates P(reclassification | X,U components, patient features). Because U components are also determinants of the label, the near-perfect cross-validated discrimination is a consistency check of the algorithm rather than evidence of biological prediction."
    )
)
blocks.append(
    p(
        "The restricted cubic spline basis allowed nonlinearity while limiting tail instability through knots at the 5th, 35th, 65th, and 95th percentiles. The minimum-risk location was defined on the predicted probability grid, and its bootstrap distribution quantified how often the apparent minimum moved. We also constructed pointwise confidence bands to show where nominal and corrected curves overlapped. The simultaneous finding of an apparent point shift and broad pointwise overlap indicates that the shift is not a stable curve separation."
    )
)
blocks.append(
    p(
        "Regression calibration estimated the conditional relation between corrected and nominal ratios. Dividing the observed nominal log-odds slope by the calibration coefficient approximates the slope that would be expected if the reference measurement were observed. Agreement among nominal, corrected, and calibrated mortality estimates rules out strong classical attenuation as the reason for the null linear mortality finding, while the spline analysis shows that nonlinear location uncertainty remains a separate problem."
    )
)
blocks.append(
    p(
        "Negative-control outcomes test whether an exposure–outcome association is unusually specific. A null DVT or fracture association in MIMIC-IV is compatible with residual confounding or a specific energy effect, whereas strong inverse associations in eICU-CRD cannot plausibly result from energy biology. They point to selection, survivorship, coding, or documentation structure. E-values complement this diagnostic by asking how strong an unmeasured confounder would need to be to explain away the observed mortality odds ratio; a low confidence-limit E-value means the association is fragile."
    )
)
blocks.append(
    p(
        "Mechanistic outcomes were treated as proximate metabolic readouts rather than mediation variables. Hypertriglyceridemia reflects lipid delivery, liver enzymes reflect hepatic stress, PaCO₂ is consistent with substrate oxidation and ventilation, and modified SOFA summarizes organ dysfunction. Their modest effect sizes and inconsistent eICU-CRD estimates constrain causal language. Together with the E-value and negative controls, they prevent a small statistical signal from being promoted to a clinical mechanism."
    )
)

config = {
    "output": str(ROOT / "非营养性热卡_双库分析报告_V11.docx"),
    "pageSetup": {
        "paperSize": "Letter",
        "orientation": "portrait",
        "margins": {
            "top": "2.54cm",
            "bottom": "2.54cm",
            "left": "2.54cm",
            "right": "2.54cm",
            "header": "1.143cm",
            "footer": "1.143cm",
        },
    },
    "theme": {
        "fonts": {
            "majorLatin": "Calibri",
            "majorEastAsia": "等线",
            "minorLatin": "Cambria",
            "minorEastAsia": "等线",
        }
    },
    "styles": [
        {
            "id": "Normal",
            "name": "Normal",
            "fontLatin": "Times New Roman",
            "fontCJK": "等线",
            "size": 12,
            "lineSpacing": 1.5,
            "spaceAfter": 6,
            "alignment": "both",
        },
        {
            "id": "Title",
            "name": "Title",
            "fontLatin": "Times New Roman",
            "fontCJK": "等线",
            "size": 18,
            "bold": True,
            "color": "000000",
            "alignment": "center",
            "lineSpacing": 1.05,
            "spaceAfter": 12,
        },
        {
            "id": "ArticleNote",
            "name": "Article Note",
            "fontLatin": "Times New Roman",
            "fontCJK": "等线",
            "size": 11,
            "italic": True,
            "alignment": "center",
            "spaceAfter": 10,
        },
        {
            "id": "Keywords",
            "name": "Keywords",
            "fontLatin": "Times New Roman",
            "fontCJK": "等线",
            "size": 12,
            "bold": True,
            "alignment": "both",
            "lineSpacing": 1.5,
            "spaceAfter": 6,
        },
        {
            "id": "Heading1",
            "name": "heading 1",
            "fontLatin": "Times New Roman",
            "fontCJK": "等线",
            "size": 14,
            "bold": True,
            "color": "000000",
            "lineSpacing": 1.05,
            "spaceBefore": 18,
            "spaceAfter": 6,
            "outlineLevel": 0,
        },
        {
            "id": "Heading2",
            "name": "heading 2",
            "fontLatin": "Times New Roman",
            "fontCJK": "等线",
            "size": 12,
            "bold": True,
            "color": "000000",
            "lineSpacing": 1.05,
            "spaceBefore": 12,
            "spaceAfter": 4,
            "outlineLevel": 1,
        },
        {
            "id": "Heading3",
            "name": "heading 3",
            "fontLatin": "Times New Roman",
            "fontCJK": "等线",
            "size": 12,
            "bold": True,
            "color": "000000",
            "lineSpacing": 1.05,
            "spaceBefore": 9,
            "spaceAfter": 3,
            "outlineLevel": 2,
        },
        {
            "id": "Caption",
            "name": "caption",
            "fontLatin": "Times New Roman",
            "fontCJK": "等线",
            "size": 10.5,
            "bold": True,
            "color": "000000",
            "alignment": "left",
            "lineSpacing": 1,
            "spaceBefore": 6,
            "spaceAfter": 4,
        },
        {
            "id": "TableNote",
            "name": "Table Note",
            "fontLatin": "Times New Roman",
            "fontCJK": "等线",
            "size": 9,
            "lineSpacing": 1,
            "spaceBefore": 2,
            "spaceAfter": 8,
        },
        {
            "id": "ReferenceEntry",
            "name": "Reference Entry",
            "fontLatin": "Times New Roman",
            "fontCJK": "等线",
            "size": 10.5,
            "alignment": "both",
            "lineSpacing": 1,
            "spaceAfter": 4,
            "hangingIndent": "0.762cm",
        },
        {
            "id": "TableHeader",
            "name": "Table Header",
            "fontLatin": "Times New Roman",
            "fontCJK": "等线",
            "size": 9.5,
            "bold": True,
            "alignment": "center",
            "lineSpacing": 1,
        },
        {
            "id": "TableBody",
            "name": "Table Body",
            "fontLatin": "Times New Roman",
            "fontCJK": "等线",
            "size": 9,
            "alignment": "center",
            "lineSpacing": 1,
        },
        {
            "id": "FigureImage",
            "name": "Figure Image",
            "alignment": "center",
            "lineSpacing": 1,
            "spaceBefore": 6,
            "spaceAfter": 3,
        },
    ],
    "captions": {
        "Table": {
            "prefix": "Table ",
            "bodySeparator": ". ",
            "styleId": "Caption",
        },
        "Figure": {
            "prefix": "Figure ",
            "bodySeparator": ". ",
            "styleId": "Caption",
        },
    },
    "edits": [
        {
            "op": "replace",
            "at": {"type": "paragraph", "index": 1},
            "with": blocks,
        }
    ],
}

config_path = ROOT / "_report_v11_config.json"
config_path.write_text(
    json.dumps(config, ensure_ascii=False, indent=2), encoding="utf-8"
)
print(config_path)
print("blocks", len(blocks))
