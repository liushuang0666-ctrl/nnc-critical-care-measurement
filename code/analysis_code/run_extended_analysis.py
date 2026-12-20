from __future__ import annotations

import json
import warnings
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import seaborn as sns
import statsmodels.api as sm
import statsmodels.formula.api as smf
from scipy.stats import pearsonr, spearmanr
from sklearn.metrics import brier_score_loss, roc_auc_score
from sklearn.model_selection import StratifiedKFold, cross_val_predict
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.linear_model import LogisticRegression

import run_core_analysis as core
import run_advanced_analysis as adv


warnings.filterwarnings("ignore")
ROOT = Path(__file__).resolve().parents[1]
WORK = ROOT / "work"
TABLES = ROOT / "tables"
RESULTS = ROOT / "results"
FIGURES = ROOT / "figures"


def icc_two_way_absolute(matrix: np.ndarray) -> float:
    n, k = matrix.shape
    grand = matrix.mean()
    row_mean = matrix.mean(axis=1)
    col_mean = matrix.mean(axis=0)
    bms = k * np.sum((row_mean - grand) ** 2) / (n - 1)
    jms = n * np.sum((col_mean - grand) ** 2) / (k - 1)
    residual = (
        matrix
        - row_mean[:, None]
        - col_mean[None, :]
        + grand
    )
    ems = np.sum(residual**2) / ((n - 1) * (k - 1))
    return float(
        (bms - ems)
        / (bms + (k - 1) * ems + k * (jms - ems) / n)
    )


def measurement_error_metrics(df: pd.DataFrame) -> dict:
    x = pd.to_numeric(df["nominal_supply_ratio"], errors="coerce")
    y = pd.to_numeric(df["corrected_supply_ratio"], errors="coerce")
    valid = x.notna() & y.notna()
    x = x[valid]
    y = y[valid]
    diff = y - x
    corr = pearsonr(x, y).statistic
    calibration = sm.OLS(y, sm.add_constant(x)).fit()
    return {
        "n": int(len(x)),
        "pearson_r": float(corr),
        "icc_absolute": icc_two_way_absolute(np.column_stack([x, y])),
        "mean_bias": float(diff.mean()),
        "bias_sd": float(diff.std()),
        "loa_low": float(diff.mean() - 1.96 * diff.std()),
        "loa_high": float(diff.mean() + 1.96 * diff.std()),
        "median_bias": float(diff.median()),
        "calibration_intercept": float(calibration.params.iloc[0]),
        "calibration_slope": float(calibration.params.iloc[1]),
        "r_squared": float(calibration.rsquared),
        "proportional_bias_slope": float(
            sm.OLS(diff, sm.add_constant(x)).fit().params.iloc[1]
        ),
    }


def proximity_analysis(df: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    out = df.copy()
    out["distance_threshold"] = np.minimum(
        abs(out["nominal_supply_ratio"] - 0.8),
        abs(out["nominal_supply_ratio"] - 1.1),
    )
    out["reclassified"] = (
        out["nominal_category"].ne(out["corrected_category"])
    ).astype(int)
    bins = [-0.00001, 0.025, 0.05, 0.10, 0.20, np.inf]
    labels = ["0–2.5 pp", "2.5–5 pp", "5–10 pp", "10–20 pp", "≥20 pp"]
    out["margin_group"] = pd.cut(
        out["distance_threshold"], bins=bins, labels=labels
    )
    summary = (
        out.groupby("margin_group", observed=False)
        .agg(
            n=("patientunitstayid", "size")
            if "patientunitstayid" in out
            else ("stay_id", "size"),
            reclassified_pct=("reclassified", "mean"),
            nnc_share_median=("nnc_share_of_corrected", "median"),
        )
        .reset_index()
    )
    false_adequate = out[
        out["nominal_category"].eq("adequate")
        & out["corrected_category"].eq("overfed")
    ]
    overfed_undetected = out[
        out["nominal_category"].eq("overfed")
        & out["corrected_category"].eq("overfed")
    ]
    return summary, {
        "false_adequate_n": int(len(false_adequate)),
        "false_adequate_nnc_median": float(
            false_adequate["nnc_share_of_corrected"].median()
        )
        if not false_adequate.empty
        else np.nan,
        "true_overfed_n": int(len(overfed_undetected)),
    }


def vulnerable_patient_model(df: pd.DataFrame, eicu: bool = False) -> dict:
    frame = adv.build_model_frame(df, eicu=eicu)
    outcome = (
        frame["nominal_category"].ne(frame["corrected_category"])
    ).astype(int)
    features = [
        "age",
        "female",
        "bmi",
        "vent_hours",
        "nominal_supply_ratio",
        "prop_kcal",
        "dex_kcal",
        "cit_kcal",
    ]
    if eicu:
        features.append("apachescore")
    else:
        features.extend(["surgical", "crrt"])
    x = frame[features].apply(pd.to_numeric, errors="coerce").fillna(0)
    clf = make_pipeline(
        StandardScaler(),
        LogisticRegression(max_iter=2000, class_weight="balanced"),
    )
    cv = StratifiedKFold(n_splits=5, shuffle=True, random_state=20261220)
    prob = cross_val_predict(clf, x, outcome, cv=cv, method="predict_proba")[:, 1]
    fitted = clf.fit(x, outcome)
    lr = fitted.named_steps["logisticregression"]
    standardized = fitted.named_steps["standardscaler"].transform(x)
    # Coefficients are reported on the original units for interpretability.
    coefs = lr.coef_[0] / fitted.named_steps["standardscaler"].scale_
    coef_table = pd.DataFrame(
        {"feature": features, "coefficient_per_original_unit": coefs}
    )
    return {
        "n": int(len(frame)),
        "events": int(outcome.sum()),
        "cv_auc": float(roc_auc_score(outcome, prob)),
        "cv_brier": float(brier_score_loss(outcome, prob)),
        "coefficients": coef_table.to_dict(orient="records"),
    }


def temporal_analysis(mimic: pd.DataFrame, eicu: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    icu = pd.read_csv(
        r"D:\clincail1\mimic-iv-3.1\icu\icustays.csv.gz",
        usecols=["stay_id", "intime"],
        dtype={"stay_id": str},
    )
    icu["year"] = pd.to_datetime(icu["intime"]).dt.year
    m = mimic.merge(icu[["stay_id", "year"]], on="stay_id", how="left")
    m["source"] = "MIMIC-IV"
    e = eicu.copy()
    if "hospitaldischargeyear" not in e.columns:
        year_lookup = pd.read_csv(
            r"D:\clincail1\eicu\EICU 2.0数据\patient.csv.gz",
            usecols=["patientunitstayid", "hospitaldischargeyear"],
            dtype={"patientunitstayid": str},
        )
        e = e.merge(year_lookup, on="patientunitstayid", how="left")
    e["year"] = pd.to_numeric(e["hospitaldischargeyear"], errors="coerce")
    e["source"] = "eICU-CRD"
    rows = []
    for source, frame in [("MIMIC-IV", m), ("eICU-CRD", e)]:
        for year, group in frame.dropna(subset=["year"]).groupby("year"):
            if len(group) < 30:
                continue
            rows.append(
                {
                    "cohort": source,
                    "year": int(year),
                    "n": len(group),
                    "nnc_share_median": group["nnc_share_of_corrected"].median(),
                    "reclassified_pct": group["nominal_category"].ne(
                        group["corrected_category"]
                    ).mean(),
                    "mortality": group["hospital_mortality"].mean(),
                }
            )
    table = pd.DataFrame(rows).sort_values(["cohort", "year"])
    table["relative_year_index"] = table.groupby("cohort")["year"].transform(
        lambda values: values - values.min() + 1
    )
    trends = {}
    for source in table["cohort"].unique():
        subset = table[table["cohort"].eq(source)]
        rho, p_value = spearmanr(subset["year"], subset["nnc_share_median"])
        trends[source] = {
            "spearman_rho": float(rho),
            "p": float(p_value),
            "years": [int(x) for x in subset["year"]],
        }
    return table, trends


def subgroup_analysis(df: pd.DataFrame, eicu: bool = False) -> pd.DataFrame:
    frame = adv.build_model_frame(df, eicu=eicu)
    group_defs = [
        ("BMI ≥30", frame["bmi"].ge(30)),
        ("ARDS", frame.get("ards_flag", pd.Series(0, index=frame.index)).eq(1)),
        (
            "Neurocritical",
            frame.get("neurocritical_flag", pd.Series(0, index=frame.index)).eq(1),
        ),
    ]
    if not eicu:
        group_defs.extend(
            [
                ("CRRT", frame["crrt"].eq(1)),
                ("Surgical ICU", frame["surgical"].eq(1)),
                ("Propofol ≥10 mL/h ≥24 h", frame["high_rate_hours"].ge(24)),
            ]
        )
    rows = []
    for label, mask in group_defs:
        for value, name in [(True, label), (False, "Without " + label)]:
            group = frame[mask.eq(value)]
            if len(group) == 0:
                continue
            rows.append(
                {
                    "group": name,
                    "n": len(group),
                    "nnc_share_median": group["nnc_share_of_corrected"].median(),
                    "reclassified_pct": group["nominal_category"]
                    .ne(group["corrected_category"])
                    .mean(),
                    "mortality": group["hospital_mortality"].mean(),
                }
            )
    return pd.DataFrame(rows)


def icc_group(df: pd.DataFrame, group: str) -> dict:
    data = df[[group, "nnc_share_of_corrected"]].dropna().copy()
    counts = data[group].value_counts()
    data = data[data[group].isin(counts[counts.ge(5)].index)]
    model = smf.mixedlm(
        "nnc_share_of_corrected ~ 1", data, groups=data[group]
    ).fit(reml=True)
    between = float(model.cov_re.iloc[0, 0])
    residual = float(model.scale)
    return {
        "n": int(len(data)),
        "groups": int(data[group].nunique()),
        "between_variance": between,
        "within_variance": residual,
        "icc": between / (between + residual) if between + residual else np.nan,
    }


def regression_calibration(
    df: pd.DataFrame, eicu: bool
) -> tuple[dict, pd.DataFrame]:
    prepared, covars = (
        core.prepare_h4_eicu(df) if eicu else core.prepare_h4_mimic(df)
    )
    covars = [c for c in covars if prepared[c].nunique() > 1]
    def fit_once(data: pd.DataFrame) -> tuple[float, float, float, float]:
        outcome = data["hospital_mortality"].to_numpy(int)
        cov_df = data[covars].apply(pd.to_numeric, errors="coerce").fillna(0)
        x_nom = sm.add_constant(
            pd.concat(
                [data[["nominal_supply_ratio"]] * 10, cov_df], axis=1
            ),
            has_constant="add",
        )
        x_cor = sm.add_constant(
            pd.concat(
                [data[["corrected_supply_ratio"]] * 10, cov_df], axis=1
            ),
            has_constant="add",
        )
        nominal_fit = sm.Logit(outcome, x_nom).fit(disp=0, maxiter=150)
        corrected_fit = sm.Logit(outcome, x_cor).fit(disp=0, maxiter=150)
        calibration_fit = sm.OLS(
            data["corrected_supply_ratio"],
            sm.add_constant(
                pd.concat(
                    [data[["nominal_supply_ratio"]], cov_df], axis=1
                ),
                has_constant="add",
            ),
        ).fit()
        beta_nom = float(nominal_fit.params["nominal_supply_ratio"])
        beta_cor = float(corrected_fit.params["corrected_supply_ratio"])
        lam = float(calibration_fit.params["nominal_supply_ratio"])
        beta_rc = beta_nom / lam
        return beta_nom, beta_cor, lam, beta_rc

    beta_nom, beta_cor, lam, beta_rc = fit_once(prepared)
    rng = np.random.default_rng(20261220)
    draws = []
    for _ in range(500):
        idx = rng.integers(0, len(prepared), len(prepared))
        sample = prepared.iloc[idx].copy()
        try:
            draws.append(fit_once(sample))
        except Exception:
            continue
    arr = np.asarray(draws)
    def summarize(index: int) -> tuple[float, float, float]:
        est = float(arr[:, index].mean())
        return (
            float(np.exp(est)),
            float(np.exp(np.quantile(arr[:, index], 0.025))),
            float(np.exp(np.quantile(arr[:, index], 0.975))),
        )
    nominal_or = summarize(0)
    corrected_or = summarize(1)
    calibrated_or = summarize(3)
    result = {
        "n": int(len(prepared)),
        "calibration_slope_lambda": lam,
        "nominal_or_per_0.1": nominal_or[0],
        "nominal_ci_low": nominal_or[1],
        "nominal_ci_high": nominal_or[2],
        "corrected_or_per_0.1": corrected_or[0],
        "corrected_ci_low": corrected_or[1],
        "corrected_ci_high": corrected_or[2],
        "regression_calibrated_or_per_0.1": calibrated_or[0],
        "regression_calibrated_ci_low": calibrated_or[1],
        "regression_calibrated_ci_high": calibrated_or[2],
        "bootstrap_n": int(len(arr)),
    }
    table = pd.DataFrame(
        [
            {
                "cohort": "MIMIC-IV" if not eicu else "eICU-CRD",
                "estimator": "Nominal",
                **result,
            }
        ]
    )
    return result, table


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
        pd.read_csv(WORK / "mimic_diagnosis_flags.csv", dtype={"hadm_id": str}),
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
    for flag in ["ards_flag", "neurocritical_flag", "dvt_flag", "fracture_flag"]:
        mimic[flag] = mimic[flag].fillna(0).astype(int)
        eicu[flag] = eicu[flag].fillna(0).astype(int)

    measurement = {
        "MIMIC-IV": measurement_error_metrics(mimic),
        "eICU-CRD": measurement_error_metrics(eicu),
    }
    pd.DataFrame(measurement).T.to_csv(
        TABLES / "table12_measurement_error_metrics.csv"
    )

    proximity_tables = []
    proximity_summary = {}
    for label, frame in [("MIMIC-IV", mimic), ("eICU-CRD", eicu)]:
        table, summary = proximity_analysis(frame)
        table.insert(0, "cohort", label)
        proximity_tables.append(table)
        proximity_summary[label] = summary
    proximity = pd.concat(proximity_tables, ignore_index=True)
    proximity.to_csv(TABLES / "table13_reclassification_by_threshold_distance.csv", index=False)

    vulnerable = {
        "MIMIC-IV": vulnerable_patient_model(mimic, False),
        "eICU-CRD": vulnerable_patient_model(eicu, True),
    }
    (RESULTS / "extended_vulnerable_patient_model.json").write_text(
        json.dumps(vulnerable, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    temporal, temporal_trends = temporal_analysis(mimic, eicu)
    temporal.to_csv(TABLES / "table14_temporal_stability.csv", index=False)
    (RESULTS / "extended_temporal_stability.json").write_text(
        json.dumps(temporal_trends, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    subgroups = pd.concat(
        [
            subgroup_analysis(mimic, False).assign(cohort="MIMIC-IV"),
            subgroup_analysis(eicu, True).assign(cohort="eICU-CRD"),
        ],
        ignore_index=True,
    )
    subgroups.to_csv(TABLES / "table15_subgroup_nnc_structure.csv", index=False)

    icc = {
        "MIMIC care unit": icc_group(mimic, "first_careunit"),
        "eICU hospital": icc_group(eicu, "hospitalid"),
    }
    (RESULTS / "extended_hierarchical_icc.json").write_text(
        json.dumps(icc, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    print("Running regression-calibration models...")
    rc_mimic, _ = regression_calibration(mimic, False)
    rc_eicu, _ = regression_calibration(eicu, True)
    rc = {"MIMIC-IV": rc_mimic, "eICU-CRD": rc_eicu}
    (RESULTS / "extended_regression_calibration.json").write_text(
        json.dumps(rc, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    pd.DataFrame(
        [{"cohort": label, **values} for label, values in rc.items()]
    ).to_csv(TABLES / "table16_regression_calibration.csv", index=False)

    # Figure 8: reclassification probability by distance to threshold.
    fig, ax = plt.subplots(figsize=(8.2, 4.8))
    sns.lineplot(
        data=proximity,
        x="margin_group",
        y="reclassified_pct",
        hue="cohort",
        marker="o",
        ax=ax,
    )
    ax.yaxis.set_major_formatter(lambda value, _: f"{100 * value:.0f}%")
    ax.set_xlabel("Distance from nominal supply ratio to nearest threshold")
    ax.set_ylabel("Cross-category reclassification")
    ax.set_title("Reclassification risk is concentrated near feeding thresholds")
    ax.legend(frameon=False)
    fig.tight_layout()
    fig.savefig(FIGURES / "figure8_threshold_proximity.png", dpi=220)
    plt.close(fig)

    # Figure 11: continuous-scale measurement error and agreement.
    fig, axes = plt.subplots(2, 2, figsize=(11, 8.2))
    for column, (label, frame) in enumerate(
        [("MIMIC-IV", mimic), ("eICU-CRD", eicu)]
    ):
        x = frame["nominal_supply_ratio"]
        y = frame["corrected_supply_ratio"]
        ax = axes[0, column]
        ax.scatter(x, y, s=8, alpha=0.25, color="#1D4ED8")
        upper = max(x.max(), y.max())
        ax.plot([0, upper], [0, upper], ls="--", color="#6B7280", lw=1)
        ax.set_title(f"{label}: nominal versus corrected")
        ax.set_xlabel("Nominal supply ratio")
        ax.set_ylabel("Corrected supply ratio")
        diff = y - x
        mean = (x + y) / 2
        ax = axes[1, column]
        ax.scatter(mean, diff, s=8, alpha=0.25, color="#B91C1C")
        ax.axhline(diff.mean(), color="#111827", lw=1.2)
        ax.axhline(diff.mean() + 1.96 * diff.std(), ls="--", color="#6B7280", lw=1)
        ax.axhline(diff.mean() - 1.96 * diff.std(), ls="--", color="#6B7280", lw=1)
        ax.set_title(f"{label}: Bland–Altman")
        ax.set_xlabel("Mean of nominal and corrected supply ratio")
        ax.set_ylabel("Corrected − nominal supply ratio")
    fig.tight_layout()
    fig.savefig(FIGURES / "figure11_measurement_error_agreement.png", dpi=220)
    plt.close(fig)

    # Figure 9: temporal stability.
    fig, axes = plt.subplots(1, 2, figsize=(12, 4.4))
    for source, ax in zip(["MIMIC-IV", "eICU-CRD"], axes):
        subset = temporal[temporal["cohort"].eq(source)]
        x_values = (
            subset["relative_year_index"]
            if source == "MIMIC-IV"
            else subset["year"]
        )
        ax.plot(
            x_values,
            subset["nnc_share_median"] * 100,
            marker="o",
            label="Median NNC share",
        )
        ax.plot(
            x_values,
            subset["reclassified_pct"] * 100,
            marker="s",
            label="Reclassified",
        )
        ax.set_title(source)
        ax.set_xlabel(
            "Deidentified year index"
            if source == "MIMIC-IV"
            else "Calendar year"
        )
        ax.set_ylabel("Percent")
        ax.legend(frameon=False, fontsize=8)
    fig.tight_layout()
    fig.savefig(FIGURES / "figure9_temporal_stability.png", dpi=220)
    plt.close(fig)

    # Figure 10: regression calibration.
    fig, ax = plt.subplots(figsize=(8.5, 4.2))
    rows = []
    for label, values in rc.items():
        rows.extend(
            [
                (label, "Nominal", values["nominal_or_per_0.1"], values["nominal_ci_low"], values["nominal_ci_high"]),
                (label, "Corrected", values["corrected_or_per_0.1"], values["corrected_ci_low"], values["corrected_ci_high"]),
                (label, "Regression-calibrated", values["regression_calibrated_or_per_0.1"], values["regression_calibrated_ci_low"], values["regression_calibrated_ci_high"]),
            ]
        )
    rc_plot = pd.DataFrame(rows, columns=["cohort", "estimator", "or", "lo", "hi"])
    y_positions = np.arange(len(rc_plot))
    for index, row in rc_plot.iterrows():
        ax.errorbar(
            row["or"],
            index,
            xerr=[[row["or"] - row["lo"]], [row["hi"] - row["or"]]],
            fmt="o",
            capsize=3,
        )
    ax.axvline(1, ls="--", color="gray", lw=1)
    ax.set_xscale("log")
    ax.set_yticks(
        y_positions,
        [f"{r.cohort}: {r.estimator}" for r in rc_plot.itertuples()],
    )
    ax.invert_yaxis()
    ax.set_xlabel("Adjusted OR per 0.10 higher supply ratio")
    ax.set_title("Regression calibration of energy–mortality estimates")
    fig.tight_layout()
    fig.savefig(FIGURES / "figure10_regression_calibration.png", dpi=220)
    plt.close(fig)

    extended = {
        "measurement_error": measurement,
        "threshold_proximity": proximity_summary,
        "vulnerable_patient_model": vulnerable,
        "temporal_trends": temporal_trends,
        "hierarchical_icc": icc,
        "regression_calibration": rc,
    }
    (RESULTS / "extended_summary.json").write_text(
        json.dumps(extended, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    print("Extended analysis complete")


if __name__ == "__main__":
    main()
