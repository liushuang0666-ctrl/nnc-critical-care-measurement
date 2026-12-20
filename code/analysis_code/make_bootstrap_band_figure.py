from __future__ import annotations

from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import statsmodels.api as sm

import run_core_analysis as core


ROOT = Path(__file__).resolve().parents[1]
WORK = ROOT / "work"
FIGURES = ROOT / "figures"

mimic = pd.read_csv(WORK / "mimic_cohort.csv")
eicu = pd.read_csv(WORK / "eicu_cohort.csv")

fig, axes = plt.subplots(1, 2, figsize=(12, 4.6))
colors = {"nominal": "#D97706", "corrected": "#1D4ED8"}
for ax, label, frame, is_eicu in [
    (axes[0], "MIMIC-IV", mimic, False),
    (axes[1], "eICU-CRD", eicu, True),
]:
    prepared, covariates = (
        core.prepare_h4_eicu(frame)
        if is_eicu
        else core.prepare_h4_mimic(frame)
    )
    covariates = [
        c for c in covariates if prepared[c].nunique(dropna=True) > 1
    ]
    y = prepared["hospital_mortality"].to_numpy(int)
    rng = np.random.default_rng(20261220)
    for model_name, exposure in [
        ("nominal", "nominal_supply_ratio"),
        ("corrected", "corrected_supply_ratio"),
    ]:
        xmat, knots = core.design_matrix(prepared, exposure, covariates)
        fit = sm.Logit(y, xmat).fit(disp=0, maxiter=200)
        grid = np.linspace(
            np.quantile(prepared[exposure], 0.01),
            np.quantile(prepared[exposure], 0.99),
            180,
        )
        spline = core.rcs_basis(grid, knots)
        design_grid = np.column_stack(
            [
                np.ones(len(grid)),
                spline,
                np.zeros((len(grid), len(covariates))),
            ]
        )
        _, main_probability = core.curve_minimum(fit, knots, grid)
        boot_predictions = []
        for _ in range(300):
            idx = rng.integers(0, len(prepared), len(prepared))
            try:
                boot_fit = sm.Logit(y[idx], xmat[idx]).fit(
                    disp=0, maxiter=80
                )
                linear = design_grid @ np.asarray(boot_fit.params)
                boot_predictions.append(1 / (1 + np.exp(-linear)))
            except Exception:
                continue
        boot_predictions = np.asarray(boot_predictions)
        lower = np.quantile(boot_predictions, 0.025, axis=0)
        upper = np.quantile(boot_predictions, 0.975, axis=0)
        ax.plot(
            grid,
            main_probability,
            color=colors[model_name],
            lw=2.2,
            label=model_name,
        )
        ax.fill_between(
            grid,
            lower,
            upper,
            color=colors[model_name],
            alpha=0.16,
            linewidth=0,
        )
    ax.set_title(label)
    ax.set_xlabel("Energy supply ratio")
    ax.set_ylabel("Predicted hospital mortality")
    ax.legend(frameon=False)
fig.tight_layout()
fig.savefig(FIGURES / "figure12_rcs_bootstrap_bands.png", dpi=220)
plt.close(fig)
print("Saved bootstrap band figure")
