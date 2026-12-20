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
from scipy.stats import spearmanr
from sklearn.metrics import cohen_kappa_score, roc_auc_score

from prep_utils import classify_feed

warnings.filterwarnings("ignore")


ROOT = Path(__file__).resolve().parents[1]
WORK = ROOT / "work"
RESULTS = ROOT / "results"
TABLES = ROOT / "tables"
FIGURES = ROOT / "figures"
for directory in [RESULTS, TABLES, FIGURES]:
    directory.mkdir(parents=True, exist_ok=True)


def q(series: pd.Series, p: float) -> float:
    return float(pd.to_numeric(series, errors="coerce").quantile(p))


def msd(series: pd.Series, digits: int = 1) -> str:
    s = pd.to_numeric(series, errors="coerce").dropna()
    if s.empty:
        return "NA"
    return f"{s.mean():.{digits}f} ({s.std():.{digits}f})"


def miqr(series: pd.Series, digits: int = 1) -> str:
    s = pd.to_numeric(series, errors="coerce").dropna()
    if s.empty:
        return "NA"
    return (
        f"{s.median():.{digits}f} "
        f"({s.quantile(0.25):.{digits}f}-{s.quantile(0.75):.{digits}f})"
    )


def tertile(series: pd.Series) -> pd.Series:
    ranks = series.rank(method="first")
    return pd.qcut(ranks, 3, labels=["T1", "T2", "T3"])


def summarize_nnc(df: pd.DataFrame) -> dict:
    share = df["nnc_share_of_corrected"]
    share_nom = df["nnc_share_of_nominal"]
    return {
        "n": int(len(df)),
        "share_corrected_median": q(share, 0.5),
        "share_corrected_q1": q(share, 0.25),
        "share_corrected_q3": q(share, 0.75),
        "share_nominal_median": q(share_nom, 0.5),
        "share_nominal_q1": q(share_nom, 0.25),
        "share_nominal_q3": q(share_nom, 0.75),
        "share_ge_15pct": float(share.ge(0.15).mean()),
        "share_ge_20pct": float(share.ge(0.20).mean()),
        "share_corrected_max": float(share.max()),
        "propofol_kcal_median": q(df["prop_kcal"], 0.5),
        "dextrose_kcal_median": q(df["dex_kcal"], 0.5),
        "citrate_kcal_median": q(df["cit_kcal"], 0.5),
        "any_propofol": float(df["prop_kcal"].gt(0).mean()),
        "any_dextrose": float(df["dex_kcal"].gt(0).mean()),
        "any_citrate": float(df["cit_kcal"].gt(0).mean()),
        "nnc_kcal_median": q(df["nnc_kcal"], 0.5),
    }


def baseline_table(df: pd.DataFrame, label: str) -> pd.DataFrame:
    df = df.copy()
    if "age" not in df.columns and "age_num" in df.columns:
        df["age"] = df["age_num"]
    df["nnc_tertile"] = tertile(df["nnc_share_of_corrected"])
    rows: list[dict] = []
    for group, g in df.groupby("nnc_tertile", observed=False):
        rows.append(
            {
                "cohort": label,
                "group": str(group),
                "n": len(g),
                "age_mean_sd": msd(g["age"]),
                "female_pct": f"{100 * g['gender'].astype(str).str.upper().isin(['F', 'FEMALE']).mean():.1f}",
                "weight_kg_mean_sd": msd(g["weight_kg"] if "weight_kg" in g else g["admissionweight"]),
                "bmi_median_iqr": miqr(g["bmi"]),
                "vent_hours_median_iqr": miqr(g["vent_hours"]),
                "nominal_kcal_median_iqr": miqr(g["nominal_kcal"]),
                "nnc_kcal_median_iqr": miqr(g["nnc_kcal"]),
                "corrected_kcal_median_iqr": miqr(g["corrected_kcal"]),
                "nnc_share_median_iqr": miqr(100 * g["nnc_share_of_corrected"], 1),
                "mortality_pct": f"{100 * g['hospital_mortality'].mean():.1f}",
                "icu_los_days_median_iqr": miqr(
                    g["icu_los_hours"] / 24
                ),
            }
        )
    return pd.DataFrame(rows)


def reclassification(df: pd.DataFrame) -> tuple[dict, pd.DataFrame]:
    cats = ["underfed", "adequate", "overfed"]
    matrix = (
        pd.crosstab(df["nominal_category"], df["corrected_category"])
        .reindex(index=cats, columns=cats, fill_value=0)
    )
    matrix_df = matrix.copy()
    matrix_df.index.name = "nominal"
    matrix_df.columns.name = "corrected"

    ref = df["corrected_category"].eq("overfed").astype(int)
    idx = df["nominal_category"].eq("overfed").astype(int)
    tp = int(((idx == 1) & (ref == 1)).sum())
    fp = int(((idx == 1) & (ref == 0)).sum())
    fn = int(((idx == 0) & (ref == 1)).sum())
    tn = int(((idx == 0) & (ref == 0)).sum())
    sensitivity = tp / (tp + fn) if tp + fn else np.nan
    specificity = tn / (tn + fp) if tn + fp else np.nan
    ppv = tp / (tp + fp) if tp + fp else np.nan
    npv = tn / (tn + fn) if tn + fn else np.nan

    ordered = df[df["nominal_category"].isin(cats) & df["corrected_category"].isin(cats)].copy()
    pos = {value: i for i, value in enumerate(cats)}
    delta = ordered["corrected_category"].map(pos) - ordered["nominal_category"].map(pos)
    up = int(delta.gt(0).sum())
    down = int(delta.lt(0).sum())
    unchanged = int(delta.eq(0).sum())
    n = len(ordered)

    # Continuous probability model comparison. Because corrected exposure is
    # the reference measurement, this is an error-impact IDI, not an
    # independent clinical prediction claim.
    use = df[
        df["nominal_supply_ratio"].notna()
        & df["corrected_supply_ratio"].notna()
        & df["corrected_category"].isin(cats)
    ].copy()
    y = use["corrected_category"].eq("overfed").astype(int)
    p_old = sm.Logit(
        y,
        sm.add_constant(use[["nominal_supply_ratio"]], has_constant="add"),
    ).fit(disp=0).predict()
    p_new = sm.Logit(
        y,
        sm.add_constant(use[["corrected_supply_ratio"]], has_constant="add"),
    ).fit(disp=0).predict()
    idi = (
        p_new[y.eq(1)].mean()
        - p_new[y.eq(0)].mean()
        - (p_old[y.eq(1)].mean() - p_old[y.eq(0)].mean())
    )
    auc_old = roc_auc_score(y, p_old)
    auc_new = roc_auc_score(y, p_new)
    kappa = float(
        cohen_kappa_score(
            df["nominal_category"],
            df["corrected_category"],
            labels=["underfed", "adequate", "overfed"],
        )
    )
    result = {
        "n": int(len(df)),
        "off_diagonal_n": int(len(df) - df["nominal_category"].eq(df["corrected_category"]).sum()),
        "reclassified_pct": float(
            1 - df["nominal_category"].eq(df["corrected_category"]).mean()
        ),
        "overfed_sensitivity": sensitivity,
        "overfed_specificity": specificity,
        "overfed_ppv": ppv,
        "overfed_npv": npv,
        "kappa_3cat": kappa,
        "upward_n": up,
        "downward_n": down,
        "unchanged_n": unchanged,
        "net_upward_reclassification_index": float((up - down) / n) if n else np.nan,
        "idi_error_impact": float(idi),
        "auc_nominal": float(auc_old),
        "auc_corrected": float(auc_new),
        "delta_auc": float(auc_new - auc_old),
    }
    return result, matrix_df


def quantile_analysis(df: pd.DataFrame, en_col: str = "ent_kcal") -> dict:
    use = df[
        df["nnc_share_of_corrected"].notna()
        & df[en_col].notna()
        & df["age"].notna()
        & df["bmi"].notna()
    ].copy()
    rho, p_value = spearmanr(use["nnc_share_of_corrected"], use[en_col])
    qreg = use[
        [
            "nnc_share_of_corrected",
            en_col,
            "age",
            "bmi",
            "vent_hours",
            "hospital_mortality",
        ]
    ].dropna()
    outputs = {}
    for tau in [0.25, 0.5, 0.75]:
        fit = smf.quantreg(
            f"nnc_share_of_corrected ~ {en_col} + age + bmi + vent_hours", qreg
        ).fit(q=tau, max_iter=5000)
        outputs[str(tau)] = {
            "beta_per_1000_kcal": float(fit.params[en_col] * 1000),
            "se_per_1000_kcal": float(fit.bse[en_col] * 1000),
            "p": float(fit.pvalues[en_col]),
        }
    return {
        "n": int(len(use)),
        "spearman_rho": float(rho),
        "spearman_p": float(p_value),
        "quantile_regression": outputs,
    }


def rcs_knots(x: np.ndarray) -> np.ndarray:
    return np.quantile(x, [0.05, 0.35, 0.65, 0.95])


def rcs_basis(x: np.ndarray, knots: np.ndarray) -> np.ndarray:
    x = np.asarray(x, dtype=float)
    t = np.asarray(knots, dtype=float)
    pos = np.maximum(x[:, None] - t[None, :], 0) ** 3
    z1 = (
        pos[:, 0]
        - pos[:, 2] * (t[3] - t[0]) / (t[3] - t[2])
        + pos[:, 3] * (t[2] - t[0]) / (t[3] - t[2])
    )
    z2 = (
        pos[:, 1]
        - pos[:, 2] * (t[3] - t[1]) / (t[3] - t[2])
        + pos[:, 3] * (t[2] - t[1]) / (t[3] - t[2])
    )
    return np.column_stack([x, z1, z2])


def prepare_h4_mimic(df: pd.DataFrame) -> tuple[pd.DataFrame, list[str]]:
    out = df.copy()
    for column in ["age", "bmi", "vent_hours"]:
        out[column] = pd.to_numeric(out[column], errors="coerce")
        out[column] = out[column].fillna(out[column].median())
    out["female"] = out["gender"].astype(str).str.upper().isin(["F", "FEMALE"]).astype(int)
    out["surgical"] = out["medical_surgical"].eq("surgical").astype(int)
    out["crrt"] = pd.to_numeric(out["crrt_procedure"], errors="coerce").fillna(0)
    out = out[
        out["nominal_supply_ratio"].between(
            out["nominal_supply_ratio"].quantile(0.01),
            out["nominal_supply_ratio"].quantile(0.99),
        )
        & out["corrected_supply_ratio"].between(
            out["corrected_supply_ratio"].quantile(0.01),
            out["corrected_supply_ratio"].quantile(0.99),
        )
    ].copy()
    return out, ["age", "female", "bmi", "vent_hours", "surgical", "crrt"]


def prepare_h4_eicu(df: pd.DataFrame) -> tuple[pd.DataFrame, list[str]]:
    out = df.copy()
    for column in ["age_num", "bmi", "vent_hours", "apachescore"]:
        out[column] = pd.to_numeric(out[column], errors="coerce")
        out[column] = out[column].fillna(out[column].median())
    out["age"] = out["age_num"]
    out["female"] = out["gender"].astype(str).str.lower().eq("female").astype(int)
    counts = out["hospitalid"].value_counts()
    keep = set(counts[counts.ge(5)].index)
    out["hospital_fe"] = np.where(
        out["hospitalid"].isin(keep), out["hospitalid"].astype(str), "Other"
    )
    out = out[
        out["nominal_supply_ratio"].between(
            out["nominal_supply_ratio"].quantile(0.01),
            out["nominal_supply_ratio"].quantile(0.99),
        )
        & out["corrected_supply_ratio"].between(
            out["corrected_supply_ratio"].quantile(0.01),
            out["corrected_supply_ratio"].quantile(0.99),
        )
    ].copy()
    hosp_dummies = pd.get_dummies(out["hospital_fe"], prefix="h", drop_first=True, dtype=float)
    out = pd.concat([out, hosp_dummies], axis=1)
    covars = ["age", "female", "bmi", "vent_hours", "apachescore"] + list(hosp_dummies.columns)
    return out, covars


def design_matrix(
    df: pd.DataFrame,
    exposure: str,
    covars: list[str],
    knots: np.ndarray | None = None,
) -> tuple[np.ndarray, np.ndarray]:
    x = pd.to_numeric(df[exposure], errors="coerce").to_numpy(float)
    if knots is None:
        knots = rcs_knots(x)
    spline = rcs_basis(x, knots)
    covariates = df[covars].apply(pd.to_numeric, errors="coerce").fillna(0).to_numpy(float)
    matrix = np.column_stack([np.ones(len(df)), spline, covariates])
    return matrix, knots


def curve_minimum(result, knots, grid: np.ndarray) -> tuple[float, np.ndarray]:
    spline = rcs_basis(grid, knots)
    # Intercept + spline only; baseline covariates held at zero, which is
    # sufficient for locating the within-model minimum on the log-odds scale.
    beta = np.asarray(result.params[:4])
    linear = np.column_stack([np.ones(len(grid)), spline]) @ beta
    probability = 1 / (1 + np.exp(-linear))
    return float(grid[np.argmin(probability)]), probability


def fit_dose_response(
    df: pd.DataFrame,
    covariates: list[str],
    label: str,
    n_boot: int = 1000,
) -> tuple[dict, pd.DataFrame]:
    y = df["hospital_mortality"].to_numpy(int)
    outputs = {}
    curves = []
    for model_name, exposure in [
        ("nominal", "nominal_supply_ratio"),
        ("corrected", "corrected_supply_ratio"),
    ]:
        xmat, knots = design_matrix(df, exposure, covariates)
        fit = sm.Logit(y, xmat).fit(disp=0, maxiter=200)
        low, high = np.quantile(
            df[exposure], [0.01, 0.99]
        )
        grid = np.linspace(low, high, 400)
        minimum, probability = curve_minimum(fit, knots, grid)
        lr_stat = float(2 * (fit.llf - fit.llnull))
        outputs[model_name] = {
            "n": int(len(df)),
            "aic": float(fit.aic),
            "bic": float(fit.bic),
            "llf": float(fit.llf),
            "lr_stat_vs_null": lr_stat,
            "lr_df": int(xmat.shape[1] - 1),
            "lr_p": float(fit.llr_pvalue),
            "minimum_supply_ratio": minimum,
            "grid_low": float(low),
            "grid_high": float(high),
            "knots": [float(x) for x in knots],
        }
        curves.append(
            pd.DataFrame(
                {
                    "cohort": label,
                    "model": model_name,
                    "supply_ratio": grid,
                    "predicted_log_odds": np.log(probability / (1 - probability)),
                    "predicted_probability": probability,
                }
            )
        )

    shift = (
        outputs["corrected"]["minimum_supply_ratio"]
        - outputs["nominal"]["minimum_supply_ratio"]
    )
    outputs["minimum_shift_points"] = float(100 * shift)

    # Fixed-knot bootstrap for the within-model minimum shift.
    rng = np.random.default_rng(20261220)
    boot_shifts: list[float] = []
    nominal_df = df
    nom_x, nom_knots = design_matrix(nominal_df, "nominal_supply_ratio", covariates)
    cor_x, cor_knots = design_matrix(nominal_df, "corrected_supply_ratio", covariates)
    nom_grid = np.linspace(
        np.quantile(nominal_df["nominal_supply_ratio"], 0.01),
        np.quantile(nominal_df["nominal_supply_ratio"], 0.99),
        150,
    )
    cor_grid = np.linspace(
        np.quantile(nominal_df["corrected_supply_ratio"], 0.01),
        np.quantile(nominal_df["corrected_supply_ratio"], 0.99),
        150,
    )
    for _ in range(n_boot):
        indices = rng.integers(0, len(nominal_df), len(nominal_df))
        yb = y[indices]
        try:
            fit_n = sm.Logit(yb, nom_x[indices]).fit(disp=0, maxiter=80)
            fit_c = sm.Logit(yb, cor_x[indices]).fit(disp=0, maxiter=80)
            min_n, _ = curve_minimum(fit_n, nom_knots, nom_grid)
            min_c, _ = curve_minimum(fit_c, cor_knots, cor_grid)
            boot_shifts.append(100 * (min_c - min_n))
        except Exception:
            continue
    outputs["bootstrap_n"] = len(boot_shifts)
    outputs["minimum_shift_ci_low"] = (
        float(np.quantile(boot_shifts, 0.025)) if boot_shifts else np.nan
    )
    outputs["minimum_shift_ci_high"] = (
        float(np.quantile(boot_shifts, 0.975)) if boot_shifts else np.nan
    )
    return outputs, pd.concat(curves, ignore_index=True)


def hospital_summary(df: pd.DataFrame) -> pd.DataFrame:
    out = (
        df.groupby("hospitalid")
        .agg(
            n=("patientunitstayid", "size"),
            nnc_share_median=("nnc_share_of_corrected", "median"),
            nnc_share_q1=("nnc_share_of_corrected", lambda s: s.quantile(0.25)),
            nnc_share_q3=("nnc_share_of_corrected", lambda s: s.quantile(0.75)),
            propofol_use=("prop_kcal", lambda s: float(s.gt(0).mean())),
            mortality=("hospital_mortality", "mean"),
        )
        .reset_index()
        .sort_values("nnc_share_median", ascending=False)
    )
    out.to_csv(TABLES / "eicu_hospital_nnc_share.csv", index=False)
    return out


def make_figures(
    mimic: pd.DataFrame,
    eicu: pd.DataFrame,
    matrices: dict[str, pd.DataFrame],
    curves: pd.DataFrame,
    hospital: pd.DataFrame,
) -> None:
    sns.set_theme(style="whitegrid")

    fig, axes = plt.subplots(1, 2, figsize=(11, 4.2), sharey=True)
    for ax, (label, df) in zip(axes, [("MIMIC-IV", mimic), ("eICU-CRD", eicu)]):
        data = df["nnc_share_of_corrected"].dropna().clip(0, 2) * 100
        sns.histplot(data, bins=30, ax=ax, color="#2A6F97")
        ax.axvline(15, color="#D97706", ls="--", lw=1.5, label="15%")
        ax.axvline(data.median(), color="#B91C1C", lw=1.5, label=f"Median {data.median():.1f}%")
        ax.set_title(f"{label}: NNC share of corrected energy")
        ax.set_xlabel("NNC share (%)")
        ax.set_ylabel("Patients")
        ax.legend(frameon=False)
    fig.tight_layout()
    fig.savefig(FIGURES / "figure2_nnc_share_distribution.png", dpi=220)
    plt.close(fig)

    fig, axes = plt.subplots(1, 2, figsize=(11, 4.2))
    for ax, (label, df) in zip(axes, [("MIMIC-IV", mimic), ("eICU-CRD", eicu)]):
        components = {
            "Propofol": df["prop_kcal"].mean() / df["corrected_kcal"].mean() * 100,
            "Dextrose": df["dex_kcal"].mean() / df["corrected_kcal"].mean() * 100,
            "Citrate": df["cit_kcal"].mean() / df["corrected_kcal"].mean() * 100,
        }
        bars = ax.bar(components.keys(), components.values(), color=["#4C78A8", "#F58518", "#54A24B"])
        ax.set_title(f"{label}: Mean kcal per 100 corrected kcal")
        ax.set_ylabel("kcal / 100 kcal")
        ax.tick_params(axis="x", rotation=15)
        for bar, value in zip(bars, components.values()):
            ax.text(bar.get_x() + bar.get_width() / 2, value + 0.5, f"{value:.1f}", ha="center", fontsize=9)
    fig.tight_layout()
    fig.savefig(FIGURES / "figure2b_component_contribution.png", dpi=220)
    plt.close(fig)

    fig, axes = plt.subplots(1, 2, figsize=(10, 4.2))
    for ax, label in zip(axes, ["MIMIC-IV", "eICU-CRD"]):
        matrix = matrices[label]
        sns.heatmap(matrix, annot=True, fmt="d", cmap="Blues", cbar=False, ax=ax)
        ax.set_title(f"{label}: nominal vs corrected")
        ax.set_xlabel("Corrected/reference category")
        ax.set_ylabel("Nominal category")
    fig.tight_layout()
    fig.savefig(FIGURES / "figure3_confusion_matrices.png", dpi=220)
    plt.close(fig)

    fig, axes = plt.subplots(1, 2, figsize=(11, 4.4))
    palette = {"nominal": "#D97706", "corrected": "#1D4ED8"}
    for ax, label in zip(axes, ["MIMIC-IV", "eICU-CRD"]):
        subset = curves[curves["cohort"].eq(label)]
        for model_name in ["nominal", "corrected"]:
            model = subset[subset["model"].eq(model_name)]
            ax.plot(
                model["supply_ratio"],
                model["predicted_probability"],
                label=model_name,
                color=palette[model_name],
                lw=2,
            )
            idx = model["predicted_probability"].idxmin()
            ax.scatter(
                model.loc[idx, "supply_ratio"],
                model.loc[idx, "predicted_probability"],
                color=palette[model_name],
                s=30,
            )
        ax.set_title(f"{label}: adjusted mortality curve")
        ax.set_xlabel("Energy supply ratio")
        ax.set_ylabel("Predicted hospital mortality")
        ax.legend(frameon=False)
    fig.tight_layout()
    fig.savefig(FIGURES / "figure4_rcs_nominal_corrected.png", dpi=220)
    plt.close(fig)

    fig, ax = plt.subplots(figsize=(7.2, 4.5))
    hospital_plot = hospital[hospital["n"].ge(5)].copy()
    hospital_plot = hospital_plot.sort_values("nnc_share_median")
    ax.scatter(
        np.arange(len(hospital_plot)),
        hospital_plot["nnc_share_median"] * 100,
        s=18 + 7 * hospital_plot["n"].clip(upper=25),
        alpha=0.75,
        color="#2A6F97",
    )
    ax.axhline(15, ls="--", color="#D97706", lw=1.2)
    ax.set_xlabel("Hospitals (ordered by median share; n>=5 stayed)")
    ax.set_ylabel("Median NNC share (%)")
    ax.set_title("eICU-CRD between-hospital variation")
    fig.tight_layout()
    fig.savefig(FIGURES / "figure5_eicu_hospital_nnc_share.png", dpi=220)
    plt.close(fig)


def main() -> None:
    mimic = pd.read_csv(WORK / "mimic_cohort.csv")
    eicu = pd.read_csv(WORK / "eicu_cohort.csv")
    eicu["age"] = eicu["age_num"]

    baseline = pd.concat(
        [baseline_table(mimic, "MIMIC-IV"), baseline_table(eicu, "eICU-CRD")],
        ignore_index=True,
    )
    baseline.to_csv(TABLES / "table1_baseline_by_nnc_tertile.csv", index=False)

    nnc = {
        "MIMIC-IV": summarize_nnc(mimic),
        "eICU-CRD": summarize_nnc(eicu),
    }
    pd.DataFrame(nnc).T.to_csv(TABLES / "table2_nnc_quantification.csv")
    (RESULTS / "h1_nnc_quantification.json").write_text(
        json.dumps(nnc, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    reclass = {}
    matrices = {}
    for label, df in [("MIMIC-IV", mimic), ("eICU-CRD", eicu)]:
        result, matrix = reclassification(df)
        reclass[label] = result
        matrices[label] = matrix
        matrix.to_csv(TABLES / f"table3_confusion_matrix_{label.split('-')[0].lower()}.csv")
    pd.DataFrame(reclass).T.to_csv(TABLES / "table3_reclassification_metrics.csv")
    (RESULTS / "h2_reclassification.json").write_text(
        json.dumps(reclass, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    h3 = {
        "MIMIC-IV": quantile_analysis(mimic),
        "eICU-CRD": quantile_analysis(eicu),
    }
    (RESULTS / "h3_paradox.json").write_text(
        json.dumps(h3, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    mimic_h4, mimic_covars = prepare_h4_mimic(mimic)
    eicu_h4, eicu_covars = prepare_h4_eicu(eicu)
    print(
        "Fitting MIMIC dose-response models and bootstrap...",
        len(mimic_h4),
        "rows",
    )
    h4_mimic, curves_mimic = fit_dose_response(
        mimic_h4, mimic_covars, "MIMIC-IV", n_boot=1000
    )
    print("Fitting eICU dose-response models and bootstrap...", len(eicu_h4), "rows")
    h4_eicu, curves_eicu = fit_dose_response(
        eicu_h4, eicu_covars, "eICU-CRD", n_boot=1000
    )
    h4 = {"MIMIC-IV": h4_mimic, "eICU-CRD": h4_eicu}
    (RESULTS / "h4_dose_response.json").write_text(
        json.dumps(h4, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    curves = pd.concat([curves_mimic, curves_eicu], ignore_index=True)
    curves.to_csv(TABLES / "table4_rcs_curve_points.csv", index=False)
    pd.DataFrame(
        [
            {
                "cohort": label,
                **{f"{model}_{key}": value for model, nested in data.items() if isinstance(nested, dict) for key, value in nested.items()},
                "minimum_shift_points": data["minimum_shift_points"],
                "minimum_shift_ci_low": data["minimum_shift_ci_low"],
                "minimum_shift_ci_high": data["minimum_shift_ci_high"],
                "bootstrap_n": data["bootstrap_n"],
            }
            for label, data in h4.items()
        ]
    ).to_csv(TABLES / "table4_dose_response_summary.csv", index=False)

    # Sensitivity: target 20 and 30 kcal/kg changes classification.
    sensitivity_rows: list[dict] = []
    for label, df in [("MIMIC-IV", mimic), ("eICU-CRD", eicu)]:
        for target_column in ["target_kcal_20", "target_kcal_25", "target_kcal_30"]:
            nominal_ratio = df["nominal_kcal"] / (df[target_column] * 7)
            corrected_ratio = df["corrected_kcal"] / (df[target_column] * 7)
            nominal_cat = classify_feed(nominal_ratio)
            corrected_cat = classify_feed(corrected_ratio)
            sensitivity_rows.append(
                {
                    "cohort": label,
                    "target": target_column,
                    "reclassified_pct": float(1 - nominal_cat.eq(corrected_cat).mean()),
                    "nominal_overfed_pct": float(nominal_cat.eq("overfed").mean()),
                    "corrected_overfed_pct": float(corrected_cat.eq("overfed").mean()),
                }
            )
    pd.DataFrame(sensitivity_rows).to_csv(
        TABLES / "table5_target_sensitivity.csv", index=False
    )

    hospital = hospital_summary(eicu)
    make_figures(mimic, eicu, matrices, curves, hospital)

    headline = {
        "cohort_n": {"MIMIC-IV": len(mimic), "eICU-CRD": len(eicu)},
        "nnc": nnc,
        "reclassification": reclass,
        "h3": h3,
        "h4": h4,
    }
    (RESULTS / "analysis_summary.json").write_text(
        json.dumps(headline, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(json.dumps(headline, ensure_ascii=False, indent=2)[:12000])


if __name__ == "__main__":
    main()
