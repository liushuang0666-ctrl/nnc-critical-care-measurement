from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
WORK = ROOT / "work"
MIMIC = Path(r"D:\clincail1\mimic-iv-3.1")
EICU = Path(r"D:\clincail1\eicu\EICU 2.0数据")

mimic_cohort = pd.read_csv(WORK / "mimic_cohort.csv", dtype={"subject_id": str, "stay_id": str})
eicu_cohort = pd.read_csv(WORK / "eicu_cohort.csv", dtype={"patientunitstayid": str})

icustays = pd.read_csv(
    MIMIC / "icu" / "icustays.csv.gz",
    usecols=["subject_id", "stay_id", "intime"],
    dtype=str,
)
icustays = icustays[icustays["stay_id"].isin(set(mimic_cohort["stay_id"]))].copy()
icustays["intime"] = pd.to_datetime(icustays["intime"])
subject_ids = set(icustays["subject_id"])

item_map = {
    50809: "glucose_abg",
    50931: "glucose",
    51000: "triglycerides",
    50818: "pco2",
    50861: "alt",
    50878: "ast",
    51265: "platelets",
    50885: "bilirubin_total",
    50912: "creatinine",
}

mimic_lab_cache = WORK / "mimic_lab_subset_for_mechanistic.csv.gz"
if mimic_lab_cache.exists():
    print("Reading cached MIMIC first-week laboratory subset...")
    mimic_labs = pd.read_csv(
        mimic_lab_cache,
        dtype={"subject_id": str, "stay_id": str},
    )
else:
    print("Scanning MIMIC labevents for first-week mechanistic measurements...")
    parts = []
    reader = pd.read_csv(
        MIMIC / "hosp" / "labevents.csv.gz",
        usecols=["subject_id", "itemid", "charttime", "valuenum"],
        dtype={"subject_id": str, "itemid": int},
        chunksize=1_000_000,
    )
    for chunk in reader:
        hit = chunk[
            chunk["subject_id"].isin(subject_ids)
            & chunk["itemid"].isin(set(item_map))
            & pd.to_numeric(chunk["valuenum"], errors="coerce").notna()
        ].copy()
        if not hit.empty:
            parts.append(hit)

    mimic_labs = pd.concat(parts, ignore_index=True)
    mimic_labs["valuenum"] = pd.to_numeric(mimic_labs["valuenum"], errors="coerce")
    mimic_labs["charttime"] = pd.to_datetime(mimic_labs["charttime"], errors="coerce")
    mimic_labs["analyte"] = mimic_labs["itemid"].map(item_map)
    mimic_labs = mimic_labs.merge(
        icustays[["subject_id", "stay_id", "intime"]], on="subject_id", how="left"
    )
    mimic_labs["offset_h"] = (
        mimic_labs["charttime"] - mimic_labs["intime"]
    ).dt.total_seconds() / 3600
    mimic_labs = mimic_labs[
        mimic_labs["offset_h"].between(-6, 168, inclusive="both")
    ]
    mimic_labs.to_csv(mimic_lab_cache, index=False, compression="gzip")


def summarize_mimic(group: pd.DataFrame) -> pd.Series:
    result = {}
    for analyte, bounds in {
        "glucose": (30, 1000),
        "glucose_abg": (30, 1000),
        "triglycerides": (10, 5000),
        "pco2": (5, 150),
        "alt": (0, 10000),
        "ast": (0, 10000),
        "platelets": (1, 2000),
        "bilirubin_total": (0, 100),
        "creatinine": (0.1, 30),
    }.items():
        values = group.loc[
            group["analyte"].eq(analyte)
            & group["valuenum"].between(*bounds)
            & group["offset_h"].between(0, 168),
            ["valuenum", "offset_h"],
        ]
        if values.empty:
            result[f"{analyte}_n"] = 0
            continue
        result[f"{analyte}_n"] = len(values)
        result[f"{analyte}_max"] = float(values["valuenum"].max())
        result[f"{analyte}_min"] = float(values["valuenum"].min())

    glucose = group[
        group["analyte"].isin(["glucose", "glucose_abg"])
        & group["valuenum"].between(30, 1000)
        & group["offset_h"].between(0, 168)
    ].copy()
    if glucose.empty:
        result["hyperglycemia_days"] = np.nan
        result["glucose_observed_days"] = 0
        result["hyperglycemia_day_fraction"] = np.nan
    else:
        glucose["day_index"] = np.floor(glucose["offset_h"] / 24).clip(0, 6).astype(int)
        result["glucose_observed_days"] = int(glucose["day_index"].nunique())
        result["hyperglycemia_days"] = int(
            glucose.loc[glucose["valuenum"].gt(180), "day_index"].nunique()
        )
        result["hyperglycemia_day_fraction"] = (
            result["hyperglycemia_days"] / result["glucose_observed_days"]
        )

    result["hypertriglyceridemia_400"] = int(result.get("triglycerides_max", 0) > 400)
    result["liver_enzyme_3uln"] = int(
        result.get("alt_max", 0) >= 120 or result.get("ast_max", 0) >= 120
    )
    # Three-organ modified SOFA laboratory score (coagulation, liver, renal).
    platelets = result.get("platelets_min", np.nan)
    bilirubin = result.get("bilirubin_max", np.nan)
    creatinine = result.get("creatinine_max", np.nan)
    coag = 0 if pd.isna(platelets) else (4 if platelets < 20 else 3 if platelets < 50 else 2 if platelets < 100 else 1 if platelets < 150 else 0)
    liver = 0 if pd.isna(bilirubin) else (4 if bilirubin >= 12 else 3 if bilirubin >= 6 else 2 if bilirubin >= 2 else 1 if bilirubin >= 1.2 else 0)
    renal = 0 if pd.isna(creatinine) else (4 if creatinine >= 5 else 3 if creatinine >= 3.5 else 2 if creatinine >= 2 else 1 if creatinine >= 1.2 else 0)
    result["modified_sofa_lab"] = int(coag + liver + renal)
    return pd.Series(result)


mimic_features = pd.DataFrame(
    [
        {"stay_id": stay_id, **summarize_mimic(group).to_dict()}
        for stay_id, group in mimic_labs.groupby("stay_id", sort=False)
    ]
)
mimic_features.to_csv(WORK / "mimic_mechanistic_outcomes.csv", index=False)
print("MIMIC mechanistic rows:", len(mimic_features))

print("Extracting eICU first-week laboratory outcomes...")
lab_names = {
    "glucose": "glucose",
    "triglycerides": "triglycerides",
    "pco2": "pco2",
    "alt": "alt",
    "ast": "ast",
    "platelet count": "platelets",
    "platelets": "platelets",
    "total bilirubin": "bilirubin_total",
    "creatinine": "creatinine",
}
lab_parts = []
reader = pd.read_csv(
    EICU / "lab.csv.gz",
    usecols=[
        "patientunitstayid",
        "labresultoffset",
        "labname",
        "labresult",
    ],
    dtype=str,
    keep_default_na=False,
    chunksize=500_000,
)
stay_ids = set(eicu_cohort["patientunitstayid"])
for chunk in reader:
    normalized = chunk["labname"].str.strip().str.lower()
    analyte = normalized.map(lab_names)
    hit = chunk[
        chunk["patientunitstayid"].isin(stay_ids) & analyte.notna()
    ].copy()
    if not hit.empty:
        hit["analyte"] = analyte.loc[hit.index]
        lab_parts.append(hit)
eicu_labs = pd.concat(lab_parts, ignore_index=True) if lab_parts else pd.DataFrame()
eicu_labs["valuenum"] = pd.to_numeric(eicu_labs["labresult"], errors="coerce")
eicu_labs["offset_min"] = pd.to_numeric(eicu_labs["labresultoffset"], errors="coerce")
eicu_labs = eicu_labs[eicu_labs["offset_min"].between(0, 10080)]


def summarize_eicu(group: pd.DataFrame) -> pd.Series:
    result = {}
    for analyte, bounds in {
        "glucose": (30, 1000),
        "triglycerides": (10, 5000),
        "pco2": (5, 150),
        "alt": (0, 10000),
        "ast": (0, 10000),
        "platelets": (1, 2000),
        "bilirubin_total": (0, 100),
        "creatinine": (0.1, 30),
    }.items():
        values = group[
            group["analyte"].eq(analyte)
            & group["valuenum"].between(*bounds)
        ][["valuenum", "offset_min"]]
        result[f"{analyte}_n"] = len(values)
        if not values.empty:
            result[f"{analyte}_max"] = float(values["valuenum"].max())
            result[f"{analyte}_min"] = float(values["valuenum"].min())
    glucose = group[
        group["analyte"].eq("glucose") & group["valuenum"].between(30, 1000)
    ].copy()
    if glucose.empty:
        result["hyperglycemia_days"] = np.nan
        result["glucose_observed_days"] = 0
        result["hyperglycemia_day_fraction"] = np.nan
    else:
        glucose["day_index"] = np.floor(glucose["offset_min"] / 1440).clip(0, 6).astype(int)
        result["glucose_observed_days"] = int(glucose["day_index"].nunique())
        result["hyperglycemia_days"] = int(
            glucose.loc[glucose["valuenum"].gt(180), "day_index"].nunique()
        )
        result["hyperglycemia_day_fraction"] = (
            result["hyperglycemia_days"] / result["glucose_observed_days"]
        )
    result["hypertriglyceridemia_400"] = int(result.get("triglycerides_max", 0) > 400)
    result["liver_enzyme_3uln"] = int(
        result.get("alt_max", 0) >= 120 or result.get("ast_max", 0) >= 120
    )
    platelets = result.get("platelets_min", np.nan)
    bilirubin = result.get("bilirubin_max", np.nan)
    creatinine = result.get("creatinine_max", np.nan)
    coag = 0 if pd.isna(platelets) else (4 if platelets < 20 else 3 if platelets < 50 else 2 if platelets < 100 else 1 if platelets < 150 else 0)
    liver = 0 if pd.isna(bilirubin) else (4 if bilirubin >= 12 else 3 if bilirubin >= 6 else 2 if bilirubin >= 2 else 1 if bilirubin >= 1.2 else 0)
    renal = 0 if pd.isna(creatinine) else (4 if creatinine >= 5 else 3 if creatinine >= 3.5 else 2 if creatinine >= 2 else 1 if creatinine >= 1.2 else 0)
    result["modified_sofa_lab"] = int(coag + liver + renal)
    return pd.Series(result)


eicu_features = pd.DataFrame(
    [
        {
            "patientunitstayid": stay_id,
            **summarize_eicu(group).to_dict(),
        }
        for stay_id, group in eicu_labs.groupby(
            "patientunitstayid", sort=False
        )
    ]
)
eicu_features.to_csv(WORK / "eicu_mechanistic_outcomes.csv", index=False)
print("eICU mechanistic rows:", len(eicu_features))
