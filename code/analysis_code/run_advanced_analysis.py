from __future__ import annotations

import json
import warnings
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import seaborn as sns
import statsmodels.api as sm
from sklearn.experimental import enable_iterative_imputer  # noqa: F401
from sklearn.impute import IterativeImputer

import run_core_analysis as core


warnings.filterwarnings("ignore")
ROOT = Path(__file__).resolve().parents[1]
WORK = ROOT / "work"
RESULTS = ROOT / "results"
TABLES = ROOT / "tables"
FIGURES = ROOT / "figures"


def tertile(series: pd.Series) -> pd.Series:
    return pd.qcut(series.rank(method="first"), 3, labels=["T1", "T2", "T3"])


def standard_covars(df: pd.DataFrame, eicu: bool = False) -> list[str]:
    mapping = {
        "age": "age_num" if eicu and "age_num" in df.columns else "age",
        "female": "female",
        "bmi": "bmi",
        "vent_hours": "vent_hours",
    }
    covars = [mapping[key] for key in mapping]
    if eicu:
        covars.append("apachescore")
    else:
        covars.extend(["surgical", "crrt"])
    if "modified_sofa_lab" in df.columns:
        covars.append("modified_sofa_lab")
    return covars


def build_model_frame(
    df: pd.DataFrame, eicu: bool = False, impute_missing: bool = True
) -> pd.DataFrame:
    out = df.copy()
    out["age"] = pd.to_numeric(
        out["age_num"] if eicu and "age_num" in out else out["age"],
        errors="coerce",
    )
    out["female"] = (
        out["gender"].astype(str).str.lower().isin(["f", "female"]).astype(int)
    )
    for column in ["bmi", "vent_hours"] + (
        ["apachescore"] if eicu else ["crrt_procedure"]
    ):
        source = "crrt_procedure" if column == "crrt_procedure" else column
        out[column] = pd.to_numeric(out[source], errors="coerce")
    if eicu:
        out["crrt"] = (
            pd.to_numeric(out.get("citrate", 0), errors="coerce")
            .fillna(0)
            .gt(0)
            .astype(int)
        )
    else:
        out["crrt"] = out["crrt_procedure"].fillna(0).astype(int)
    out["surgical"] = (
        out["medical_surgical"].eq("surgical").astype(int)
        if "medical_surgical" in out
        else 0
    )
    if "modified_sofa_lab" in out.columns:
        out["modified_sofa_lab"] = pd.to_numeric(
            out["modified_sofa_lab"], errors="coerce"
        ).fillna(0)
    if impute_missing:
        for column in ["age", "bmi", "vent_hours"] + (
            ["apachescore"] if eicu else []
        ):
            out[column] = out[column].fillna(out[column].median())
    return out


def e_value_from_or(
    odds_ratio: float, ci_low: float, ci_high: float, baseline_risk: float
) -> dict:
    def rr_from_or(or_value: float) -> float:
        return or_value / (
            1 - baseline_risk + baseline_risk * or_value
        )

    rr = rr_from_or(odds_ratio)
    rr_for_e = rr if rr >= 1 else 1 / rr
    e_point = rr_for_e + np.sqrt(rr_for_e * (rr_for_e - 1))
    if ci_low >= 1:
        rr_limit = rr_from_or(ci_low)
        e_limit = rr_limit + np.sqrt(rr_limit * (rr_limit - 1))
    elif ci_high <= 1:
        rr_limit = rr_from_or(ci_high)
        rr_limit = 1 / rr_limit
        e_limit = rr_limit + np.sqrt(rr_limit * (rr_limit - 1))
    else:
        e_limit = 1.0
    return {
        "approximate_rr": float(rr),
        "e_value_point": float(e_point),
        "e_value_ci_limit": float(e_limit),
    }


def adjusted_binary(
    df: pd.DataFrame,
    outcome: str,
    eicu: bool = False,
    exposure: str = "nnc_high",
) -> dict | None:
    frame = df[df[outcome].notna()].copy()
    if frame.empty or frame[outcome].nunique() < 2:
        return None
    covariates = [
        column
        for column in standard_covars(frame, eicu)
        if column != outcome
    ]
    columns = [outcome, exposure] + covariates
    frame = frame[columns + (["hospitalid"] if eicu else [])].dropna().copy()
    x = sm.add_constant(frame[[exposure] + covariates], has_constant="add")
    outcome_values = frame[outcome]
    if isinstance(outcome_values, pd.DataFrame):
        outcome_values = outcome_values.iloc[:, 0]
    y = pd.to_numeric(outcome_values, errors="coerce")
    try:
        if eicu:
            fit = sm.GLM(y, x, family=sm.families.Binomial()).fit(
                cov_type="cluster",
                cov_kwds={"groups": frame["hospitalid"].astype(str)},
                maxiter=200,
            )
        else:
            fit = sm.GLM(y, x, family=sm.families.Binomial()).fit(maxiter=200)
    except Exception:
        return None
    coef = float(fit.params[exposure])
    ci = fit.conf_int().loc[exposure]
    result = {
        "n": int(len(frame)),
        "events": int(y.sum()),
        "odds_ratio": float(np.exp(coef)),
        "ci_low": float(np.exp(ci.iloc[0])),
        "ci_high": float(np.exp(ci.iloc[1])),
        "p_value": float(fit.pvalues[exposure]),
    }
    reference = frame[frame[exposure].eq(0)][outcome].mean()
    result.update(
        e_value_from_or(
            result["odds_ratio"],
            result["ci_low"],
            result["ci_high"],
            float(reference),
        )
    )
    return result


def adjusted_continuous(
    df: pd.DataFrame,
    outcome: str,
    eicu: bool = False,
    exposure: str = "nnc_share_pct10",
) -> dict | None:
    frame = df[df[outcome].notna()].copy()
    if len(frame) < 20:
        return None
    covariates = [
        column
        for column in standard_covars(frame, eicu)
        if column != outcome
    ]
    columns = [outcome, exposure] + covariates
    frame = frame[columns + (["hospitalid"] if eicu else [])].dropna().copy()
    x = sm.add_constant(frame[[exposure] + covariates], has_constant="add")
    outcome_values = frame[outcome]
    if isinstance(outcome_values, pd.DataFrame):
        outcome_values = outcome_values.iloc[:, 0]
    y = pd.to_numeric(outcome_values, errors="coerce")
    try:
        if eicu:
            fit = sm.OLS(y, x).fit(
                cov_type="cluster",
                cov_kwds={"groups": frame["hospitalid"].astype(str)},
            )
        else:
            fit = sm.OLS(y, x).fit(cov_type="HC3")
    except Exception:
        return None
    ci = fit.conf_int().loc[exposure]
    return {
        "n": int(len(frame)),
        "beta": float(fit.params[exposure]),
        "ci_low": float(ci.iloc[0]),
        "ci_high": float(ci.iloc[1]),
        "p_value": float(fit.pvalues[exposure]),
    }


def mice_rcs_analysis(mimic: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    df = build_model_frame(mimic, eicu=False, impute_missing=False)
    feature_columns = ["age", "bmi", "weight_kg", "target_weight", "vent_hours"]
    covars = ["age", "female", "bmi", "vent_hours", "surgical", "crrt"]
    rows = []
    for iteration in range(50):
        imputer = IterativeImputer(
            max_iter=10,
            sample_posterior=True,
            random_state=20261220 + iteration,
        )
        imputed_values = imputer.fit_transform(df[feature_columns])
        imputed = df.copy()
        for index, column in enumerate(feature_columns):
            imputed[column] = imputed_values[:, index]
        imputed["bmi"] = imputed["bmi"].clip(12, 70)
        filtered = imputed[
            imputed["nominal_supply_ratio"].between(
                imputed["nominal_supply_ratio"].quantile(0.01),
                imputed["nominal_supply_ratio"].quantile(0.99),
            )
            & imputed["corrected_supply_ratio"].between(
                imputed["corrected_supply_ratio"].quantile(0.01),
                imputed["corrected_supply_ratio"].quantile(0.99),
            )
        ].copy()
        result, _ = core.fit_dose_response(
            filtered, covars, f"MICE-{iteration + 1}", n_boot=0
        )
        rows.append(
            {
                "imputation": iteration + 1,
                "n": result["nominal"]["n"],
                "nominal_minimum": result["nominal"]["minimum_supply_ratio"],
                "corrected_minimum": result["corrected"]["minimum_supply_ratio"],
                "minimum_shift_points": result["minimum_shift_points"],
                "delta_aic_corrected_minus_nominal": result["corrected"]["aic"]
                - result["nominal"]["aic"],
            }
        )
    results = pd.DataFrame(rows)
    summary = {
        "imputations": 50,
        "mean_shift_points": float(results["minimum_shift_points"].mean()),
        "sd_shift_points": float(results["minimum_shift_points"].std()),
        "median_shift_points": float(results["minimum_shift_points"].median()),
        "q1_shift_points": float(results["minimum_shift_points"].quantile(0.25)),
        "q3_shift_points": float(results["minimum_shift_points"].quantile(0.75)),
        "mean_delta_aic": float(results["delta_aic_corrected_minus_nominal"].mean()),
    }
    return results, summary


def sensitivity_rcs(
    df: pd.DataFrame, eicu: bool, label: str, n_boot: int = 400
) -> dict:
    prepared, covars = (
        core.prepare_h4_eicu(df) if eicu else core.prepare_h4_mimic(df)
    )
    covars = [
        column
        for column in covars
        if prepared[column].nunique(dropna=True) > 1
    ]
    result, _ = core.fit_dose_response(
        prepared, covars, label, n_boot=n_boot
    )
    return {
        "label": label,
        "n": result["nominal"]["n"],
        "shift_points": result["minimum_shift_points"],
        "ci_low": result["minimum_shift_ci_low"],
        "ci_high": result["minimum_shift_ci_high"],
        "bootstrap_n": result["bootstrap_n"],
        "delta_aic": result["corrected"]["aic"] - result["nominal"]["aic"],
    }


def main() -> None:
    mimic = pd.read_csv(
        WORK / "mimic_cohort.csv",
        dtype={"hadm_id": str, "stay_id": str, "subject_id": str},
    )
    eicu = pd.read_csv(
        WORK / "eicu_cohort.csv",
        dtype={"patientunitstayid": str, "hospitalid": str},
    )
    mimic = mimic.merge(
        pd.read_csv(
            WORK / "mimic_diagnosis_flags.csv", dtype={"hadm_id": str}
        ),
        on="hadm_id",
        how="left",
    )
    eicu = eicu.merge(
        pd.read_csv(
            WORK / "eicu_diagnosis_flags.csv",
            dtype={"patientunitstayid": str},
        ),
        on="patientunitstayid",
        how="left",
    )
    for flags in ["ards_flag", "neurocritical_flag", "dvt_flag", "fracture_flag"]:
        mimic[flags] = mimic[flags].fillna(0).astype(int)
        eicu[flags] = eicu[flags].fillna(0).astype(int)

    mimic_mech_path = WORK / "mimic_mechanistic_outcomes.csv"
    eicu_mech_path = WORK / "eicu_mechanistic_outcomes.csv"
    if mimic_mech_path.exists():
        mimic = mimic.merge(
            pd.read_csv(mimic_mech_path, dtype={"stay_id": str}),
            on="stay_id",
            how="left",
        )
    if eicu_mech_path.exists():
        eicu = eicu.merge(
            pd.read_csv(eicu_mech_path, dtype={"patientunitstayid": str}),
            on="patientunitstayid",
            how="left",
        )

    # Standardized model fields and NNC tertiles.
    mimic_model = build_model_frame(mimic, eicu=False)
    eicu_model = build_model_frame(eicu, eicu=True)
    for frame in [mimic_model, eicu_model]:
        frame["nnc_tertile"] = tertile(frame["nnc_share_of_corrected"])
        frame["nnc_high"] = frame["nnc_tertile"].eq("T3").astype(int)
        frame["nnc_share_pct10"] = 10 * frame["nnc_share_of_corrected"]

    # E-values and negative-control outcomes for highest versus lowest NNC tertile.
    association_results = {}
    for label, frame, is_eicu in [
        ("MIMIC-IV", mimic_model, False),
        ("eICU-CRD", eicu_model, True),
    ]:
        associations = {}
        for outcome, role in [
            ("hospital_mortality", "primary"),
            ("dvt_flag", "negative_control"),
            ("fracture_flag", "negative_control"),
        ]:
            extremes = frame[
                frame["nnc_tertile"].isin(["T1", "T3"])
            ].copy()
            associations[outcome] = adjusted_binary(
                extremes, outcome, eicu=is_eicu
            )
            if associations[outcome]:
                associations[outcome]["role"] = role
        association_results[label] = associations
    (RESULTS / "advanced_evalues_negative_controls.json").write_text(
        json.dumps(association_results, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    pd.DataFrame(
        [
            {"cohort": label, "outcome": outcome, **values}
            for label, items in association_results.items()
            for outcome, values in items.items()
            if values is not None
        ]
    ).to_csv(TABLES / "table9_evalues_and_negative_controls.csv", index=False)

    # Mechanistic outcomes: adjusted association per 10 percentage points NNC.
    mechanism_results = []
    for label, frame, is_eicu in [
        ("MIMIC-IV", mimic_model, False),
        ("eICU-CRD", eicu_model, True),
    ]:
        available = set(frame.columns)
        if "hyperglycemia_days" in available:
            frame["any_hyperglycemia"] = (
                pd.to_numeric(frame["hyperglycemia_days"], errors="coerce")
                .fillna(0)
                .gt(0)
                .astype(int)
            )
            for outcome, kind in [
                ("any_hyperglycemia", "binary"),
                ("hyperglycemia_day_fraction", "continuous"),
                ("hypertriglyceridemia_400", "binary"),
                ("liver_enzyme_3uln", "binary"),
                ("pco2_max", "continuous"),
                ("modified_sofa_lab", "continuous"),
            ]:
                if outcome not in frame.columns:
                    continue
                result = (
                    adjusted_binary(frame, outcome, eicu=is_eicu, exposure="nnc_share_pct10")
                    if kind == "binary"
                    else adjusted_continuous(frame, outcome, eicu=is_eicu)
                )
                if result:
                    mechanism_results.append(
                        {"cohort": label, "outcome": outcome, "kind": kind, **result}
                    )
    pd.DataFrame(mechanism_results).to_csv(
        TABLES / "table8_mechanistic_outcomes.csv", index=False
    )
    (RESULTS / "advanced_mechanistic_outcomes.json").write_text(
        json.dumps(mechanism_results, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    # Propofol-only reclassification.
    propofol_only = []
    for label, frame in [("MIMIC-IV", mimic), ("eICU-CRD", eicu)]:
        prop_corrected = frame["nominal_kcal"] + frame["prop_kcal"]
        ratio = prop_corrected / (frame["target_kcal_25"] * 7)
        nominal_cat = frame["nominal_category"]
        corrected_cat = core.classify_feed(ratio)
        propofol_only.append(
            {
                "cohort": label,
                "n": len(frame),
                "reclassified_pct": float(1 - nominal_cat.eq(corrected_cat).mean()),
                "upward_n": int(
                    (
                        nominal_cat.map({"underfed": 0, "adequate": 1, "overfed": 2})
                        < corrected_cat.map({"underfed": 0, "adequate": 1, "overfed": 2})
                    ).sum()
                ),
            }
        )
    pd.DataFrame(propofol_only).to_csv(
        TABLES / "table7_propofol_only_reclassification.csv", index=False
    )

    # MICE50 for the MIMIC dose-response comparison.
    print("Running 50-imputation MICE sensitivity...")
    mice_results, mice_summary = mice_rcs_analysis(mimic)
    mice_results.to_csv(TABLES / "table10_mice50_imputation_results.csv", index=False)
    (RESULTS / "mice50_summary.json").write_text(
        json.dumps(mice_summary, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    # Progressive sensitivity analyses for dose-response reconstruction.
    print("Running dose-response sensitivity analyses...")
    sensitivity = []
    mimic_nominal = mimic.copy()
    mimic_nominal["corrected_supply_ratio"] = (
        mimic_nominal["nominal_kcal"] + mimic_nominal["prop_kcal"]
    ) / (mimic_nominal["target_kcal_25"] * 7)
    eicu_nominal = eicu.copy()
    eicu_nominal["corrected_supply_ratio"] = (
        eicu_nominal["nominal_kcal"] + eicu_nominal["prop_kcal"]
    ) / (eicu_nominal["target_kcal_25"] * 7)
    sensitivity.append(sensitivity_rcs(mimic_nominal, False, "MIMIC propofol-only"))
    sensitivity.append(sensitivity_rcs(eicu_nominal, True, "eICU propofol-only"))

    mimic_crrt = mimic[mimic["crrt_procedure"].eq(0)].copy()
    sensitivity.append(sensitivity_rcs(mimic_crrt, False, "MIMIC exclude CRRT"))

    mimic_non_neuro = mimic[
        mimic["ards_flag"].eq(0) & mimic["neurocritical_flag"].eq(0)
    ].copy()
    eicu_non_neuro = eicu[
        eicu["ards_flag"].eq(0) & eicu["neurocritical_flag"].eq(0)
    ].copy()
    sensitivity.append(
        sensitivity_rcs(mimic_non_neuro, False, "MIMIC exclude ARDS/neurocritical")
    )
    sensitivity.append(
        sensitivity_rcs(eicu_non_neuro, True, "eICU exclude ARDS/neurocritical")
    )

    mimic_high_prop = mimic[mimic["high_rate_hours"].ge(24)].copy()
    eicu_high_prop = eicu[eicu["high_rate_hours"].ge(24)].copy()
    if len(mimic_high_prop) >= 100:
        sensitivity.append(
            sensitivity_rcs(
                mimic_high_prop, False, "MIMIC propofol >=10 mL/h for >=24 h"
            )
        )
    if len(eicu_high_prop) >= 80:
        sensitivity.append(
            sensitivity_rcs(
                eicu_high_prop, True, "eICU propofol >=10 mL/h for >=24 h"
            )
        )

    # Day-4 landmark: exposure in first 4 days, hospital death after day 4.
    mimic_lm = mimic.copy()
    mimic_lm["nominal_supply_ratio"] = mimic_lm["nominal_supply_ratio_d4"]
    mimic_lm["corrected_supply_ratio"] = mimic_lm["corrected_supply_ratio_d4"]
    mimic_lm = mimic_lm[
        mimic_lm["hospital_los_days"].gt(4)
        & (
            mimic_lm["days_to_death"].isna()
            | mimic_lm["days_to_death"].gt(4)
        )
    ].copy()
    sensitivity.append(sensitivity_rcs(mimic_lm, False, "MIMIC day-4 landmark"))

    eicu_lm = eicu.copy()
    eicu_lm["nominal_supply_ratio"] = eicu_lm["nominal_supply_ratio_d4"]
    eicu_lm["corrected_supply_ratio"] = eicu_lm["corrected_supply_ratio_d4"]
    eicu_lm = eicu_lm[
        pd.to_numeric(eicu_lm["hospitaldischargeoffset"], errors="coerce").gt(5760)
    ].copy()
    sensitivity.append(sensitivity_rcs(eicu_lm, True, "eICU day-4 landmark"))

    sensitivity_df = pd.DataFrame(sensitivity)
    sensitivity_df.to_csv(
        TABLES / "table7_dose_response_sensitivity.csv", index=False
    )
    (RESULTS / "advanced_sensitivity.json").write_text(
        json.dumps(sensitivity, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    # Figure 6: sensitivity forest.
    fig, ax = plt.subplots(figsize=(8.5, 0.45 * len(sensitivity_df) + 2))
    y = np.arange(len(sensitivity_df))
    ax.errorbar(
        sensitivity_df["shift_points"],
        y,
        xerr=[
            sensitivity_df["shift_points"] - sensitivity_df["ci_low"],
            sensitivity_df["ci_high"] - sensitivity_df["shift_points"],
        ],
        fmt="o",
        color="#1D4ED8",
        ecolor="#93C5FD",
        capsize=3,
    )
    ax.axvline(0, color="#6B7280", lw=1, ls="--")
    ax.set_yticks(y, sensitivity_df["label"])
    ax.invert_yaxis()
    ax.set_xlabel("Minimum-risk point shift (percentage points)")
    ax.set_title("Dose-response reconstruction across sensitivity analyses")
    fig.tight_layout()
    fig.savefig(FIGURES / "figure6_dose_response_sensitivity.png", dpi=220)
    plt.close(fig)

    # Figure 7: mechanistic outcome forest for significant/available estimates.
    mech_df = pd.DataFrame(mechanism_results)
    if not mech_df.empty:
        binary = mech_df[mech_df["kind"].eq("binary")].copy()
        if not binary.empty:
            fig, ax = plt.subplots(figsize=(8.5, 0.55 * len(binary) + 1.8))
            y = np.arange(len(binary))
            ax.errorbar(
                binary["odds_ratio"],
                y,
                xerr=[
                    binary["odds_ratio"] - binary["ci_low"],
                    binary["ci_high"] - binary["odds_ratio"],
                ],
                fmt="o",
                color="#B91C1C",
                ecolor="#FCA5A5",
                capsize=3,
            )
            ax.axvline(1, color="#6B7280", ls="--", lw=1)
            ax.set_xscale("log")
            ax.set_yticks(
                y,
                [f"{r.cohort}: {r.outcome}" for r in binary.itertuples()],
            )
            ax.invert_yaxis()
            ax.set_xlabel("Adjusted odds ratio per 10 percentage-point NNC")
            ax.set_title("Mechanistic binary outcomes")
            fig.tight_layout()
            fig.savefig(FIGURES / "figure7_mechanistic_outcomes.png", dpi=220)
            plt.close(fig)

    advanced = {
        "mice50": mice_summary,
        "evalues_negative_controls": association_results,
        "mechanistic": mechanism_results,
        "propofol_only": propofol_only,
        "dose_response_sensitivity": sensitivity,
    }
    (RESULTS / "advanced_summary.json").write_text(
        json.dumps(advanced, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    print("Advanced analysis complete")


if __name__ == "__main__":
    main()
