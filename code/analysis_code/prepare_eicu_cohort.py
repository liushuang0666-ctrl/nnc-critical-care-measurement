from __future__ import annotations

import json
import re
from pathlib import Path

import numpy as np
import pandas as pd


BASE = Path(r"D:\clincail1\eicu\EICU 2.0数据")
WORK = Path(__file__).resolve().parents[1] / "work"
WORK.mkdir(parents=True, exist_ok=True)
WINDOW_MINUTES = 7 * 24 * 60


def merge_interval_minutes(starts: pd.Series, ends: pd.Series) -> float:
    intervals = sorted(
        (float(start), float(end))
        for start, end in zip(starts, ends)
        if pd.notna(start) and pd.notna(end) and end > start
    )
    if not intervals:
        return 0.0
    total = 0.0
    cur_start, cur_end = intervals[0]
    for start, end in intervals[1:]:
        if start <= cur_end:
            cur_end = max(cur_end, end)
        else:
            total += cur_end - cur_start
            cur_start, cur_end = start, end
    total += cur_end - cur_start
    return total


flow: list[dict[str, object]] = []


def record(step: str, n: int) -> None:
    flow.append({"step": step, "n": int(n)})
    print(f"{step}: {n}")


print("Loading eICU patient and diagnosis tables...")
patient = pd.read_csv(
    BASE / "patient.csv.gz",
    usecols=[
        "patientunitstayid",
        "uniquepid",
        "gender",
        "age",
        "admissionweight",
        "admissionheight",
        "hospitalid",
        "unitvisitnumber",
        "unitdischargeoffset",
        "unitdischargestatus",
        "hospitaldischargestatus",
        "hospitaldischargeoffset",
        "hospitaldischargeyear",
        "hospitaladmittime24",
        "unitadmittime24",
        "apacheadmissiondx",
        "unittype",
    ],
    dtype=str,
    keep_default_na=False,
)
for column in ["patientunitstayid", "hospitalid"]:
    patient[column] = patient[column].astype(str)
for column in [
    "admissionweight",
    "admissionheight",
    "unitvisitnumber",
    "unitdischargeoffset",
    "hospitaldischargeoffset",
    "hospitaldischargeyear",
]:
    patient[column] = pd.to_numeric(patient[column], errors="coerce")

patient["age_num"] = pd.to_numeric(
    patient["age"].str.replace(">", "", regex=False), errors="coerce"
)
record("all_icu_stays", len(patient))

# The eICU unitvisitnumber records the sequence within a patient's health
# system records. Keep the first recorded stay per unique patient ID.
patient = patient.sort_values(
    ["uniquepid", "unitvisitnumber", "hospitaldischargeyear", "unitadmittime24"]
)
patient = patient.drop_duplicates("uniquepid", keep="first")
record("first_icu_stay_per_patient", len(patient))

patient = patient[
    patient["age_num"].ge(18) & patient["unitdischargeoffset"].ge(2880)
].copy()
record("adult_and_icu_los_ge_48h", len(patient))
eligible_ids = set(patient["patientunitstayid"])

print("Calculating invasive ventilation duration from respiratoryCare...")
resp = pd.read_csv(
    BASE / "respiratoryCare.csv.gz",
    usecols=[
        "patientunitstayid",
        "airwaytype",
        "respcarestatusoffset",
        "ventstartoffset",
        "ventendoffset",
        "priorventstartoffset",
        "priorventendoffset",
    ],
    dtype=str,
    keep_default_na=False,
)
resp["patientunitstayid"] = resp["patientunitstayid"].astype(str)
resp = resp[
    resp["patientunitstayid"].isin(eligible_ids)
    & ~resp["airwaytype"].str.strip().eq("")
    & ~resp["airwaytype"].str.contains("No Artificial Airway", case=False, na=False)
].copy()
resp["ventstartoffset"] = pd.to_numeric(resp["ventstartoffset"], errors="coerce")
resp["ventendoffset"] = pd.to_numeric(resp["ventendoffset"], errors="coerce")
resp["respcarestatusoffset"] = pd.to_numeric(
    resp["respcarestatusoffset"], errors="coerce"
)
resp["priorventstartoffset"] = pd.to_numeric(
    resp["priorventstartoffset"], errors="coerce"
)
resp["priorventendoffset"] = pd.to_numeric(
    resp["priorventendoffset"], errors="coerce"
)

# Clip each ventilator interval to documented ICU stay.
patient_len = patient.set_index("patientunitstayid")["unitdischargeoffset"]
discharge_offset = resp["patientunitstayid"].map(patient_len).fillna(0)
current_start = resp["ventstartoffset"]
current_end = resp["ventendoffset"]
current_valid = current_start.ne(0) | current_end.fillna(0).gt(0)
current_end = current_end.where(
    current_end.gt(current_start),
    np.maximum(resp["respcarestatusoffset"], current_start + 1),
)
current_end = current_end.where(current_end.notna(), discharge_offset)
current_start = current_start.where(current_valid)
current_end = current_end.where(current_valid)
current = pd.DataFrame(
    {
        "patientunitstayid": resp["patientunitstayid"],
        "start": current_start,
        "end": current_end,
    }
)
prior = pd.DataFrame(
    {
        "patientunitstayid": resp["patientunitstayid"],
        "start": resp["priorventstartoffset"],
        "end": resp["priorventendoffset"],
    }
)
resp_intervals = pd.concat([current, prior], ignore_index=True)
resp_intervals = resp_intervals[
    resp_intervals["start"].notna()
    & resp_intervals["end"].notna()
    & resp_intervals["end"].gt(resp_intervals["start"])
    & (resp_intervals["start"].abs() < 1_000_000)
    & (resp_intervals["end"].abs() < 1_000_000)
].copy()
resp_intervals["start"] = np.maximum(resp_intervals["start"].clip(lower=0), 0)
resp_intervals["end"] = np.minimum(
    resp_intervals["end"],
    resp_intervals["patientunitstayid"].map(patient_len).fillna(0),
)
resp_intervals = resp_intervals[resp_intervals["end"].gt(resp_intervals["start"])]
vent_hours = (
    resp_intervals.groupby("patientunitstayid")
    .apply(lambda g: merge_interval_minutes(g["start"], g["end"]) / 60)
    .rename("vent_hours")
)
patient = patient.merge(
    vent_hours, left_on="patientunitstayid", right_index=True, how="left"
)
patient["vent_hours"] = patient["vent_hours"].fillna(0)
patient = patient[patient["vent_hours"].ge(48)].copy()
record("invasive_ventilation_ge_48h", len(patient))

eligible_ids = set(patient["patientunitstayid"])

print("Extracting enteral and parenteral nutrition volumes from intakeOutput...")
io_cache = WORK / "eicu_nutrition_intake_output.csv.gz"
if io_cache.exists():
    io = pd.read_csv(io_cache, dtype={"patientunitstayid": str, "cellpath": str, "celllabel": str})
else:
    keep_parts: list[pd.DataFrame] = []
    reader = pd.read_csv(
        BASE / "intakeOutput.csv.gz",
        usecols=[
            "patientunitstayid",
            "intakeoutputoffset",
            "cellpath",
            "celllabel",
            "cellvaluenumeric",
        ],
        dtype=str,
        keep_default_na=False,
        chunksize=1_000_000,
    )
    pattern = (
        r"Enteral|Tube Feed|Tube Feeding|TPN|Parenteral|"
        r"Jevity|Nepro|Pivot|Perative|Glucerna|Promote|Nutren|"
        r"Osmolite|Replete|Peptamen|Pulmocare|Impact|Two Cal|2cal|"
        r"Vital|Novasource|Fibersource|Isosource|Resource"
    )
    for chunk in reader:
        chunk = chunk[
            chunk["patientunitstayid"].isin(eligible_ids)
            & (
                chunk["cellpath"].str.contains(pattern, case=False, regex=True)
                | chunk["celllabel"].str.contains(pattern, case=False, regex=True)
            )
        ]
        if not chunk.empty:
            keep_parts.append(chunk)
    io = pd.concat(keep_parts, ignore_index=True) if keep_parts else pd.DataFrame()
    io.to_csv(io_cache, index=False, compression="gzip")

io["intakeoutputoffset"] = pd.to_numeric(
    io["intakeoutputoffset"], errors="coerce"
)
io["volume_ml"] = pd.to_numeric(
    io["cellvaluenumeric"], errors="coerce"
).clip(lower=0)
label = (io["cellpath"].fillna("") + "|" + io["celllabel"].fillna("")).str.lower()

exclude = label.str.contains(
    r"flush|residual|discard|oral|p\.o\.|\bpo\b|total|meds?\b|water bolus",
    regex=True,
)
enteral_mask = (
    ~exclude
    & label.str.contains(
        r"enteral|tube feed|tube feeding|jevity|nepro|pivot|perative|"
        r"glucerna|promote|nutren|osmolite|replete|peptamen|pulmocare|"
        r"impact|two cal|2cal|vital|novasource|fibersource|isosource|resource"
    )
    & io["intakeoutputoffset"].between(0, WINDOW_MINUTES)
)
pn_mask = (
    ~exclude
    & label.str.contains(r"\btpn\b|parenteral nutrition")
    & io["intakeoutputoffset"].between(0, WINDOW_MINUTES)
)

enteral = io[enteral_mask].copy()
parenteral = io[pn_mask].copy()


def enteral_density(text: str) -> float:
    low = text.lower()
    if re.search(r"2\s*cal|two\s*cal|2\.0", low):
        return 2.0
    if re.search(r"1\.5", low) or "pivot" in low or "perative" in low:
        return 1.5 if "perative" not in low else 1.3
    if re.search(r"1\.2", low) or "fibersource" in low:
        return 1.2
    if "nepro" in low:
        return 1.8
    if "peptamen" in low or "pulmocare" in low:
        return 1.5
    if "glucerna" in low:
        return 1.5 if "1.5" in low else 1.2
    if "vital" in low:
        return 1.5
    return 1.0


enteral["density"] = enteral["celllabel"].map(enteral_density)
enteral["ent_kcal"] = enteral["volume_ml"] * enteral["density"]
parenteral["pn_kcal"] = parenteral["volume_ml"] * 1.0

en_summary = enteral.groupby("patientunitstayid").agg(
    ent_ml=("volume_ml", "sum"),
    ent_kcal=("ent_kcal", "sum"),
    ent_first=("intakeoutputoffset", "min"),
    ent_last=("intakeoutputoffset", "max"),
)
enteral_d4 = enteral[enteral["intakeoutputoffset"].le(4 * 24 * 60)]
en_d4 = enteral_d4.groupby("patientunitstayid").agg(
    ent_ml_d4=("volume_ml", "sum"),
    ent_kcal_d4=("ent_kcal", "sum"),
)
pn_summary = parenteral.groupby("patientunitstayid").agg(
    pn_ml=("volume_ml", "sum"),
    pn_kcal=("pn_kcal", "sum"),
    pn_first=("intakeoutputoffset", "min"),
    pn_last=("intakeoutputoffset", "max"),
)
parenteral_d4 = parenteral[parenteral["intakeoutputoffset"].le(4 * 24 * 60)]
pn_d4 = parenteral_d4.groupby("patientunitstayid").agg(
    pn_ml_d4=("volume_ml", "sum"),
    pn_kcal_d4=("pn_kcal", "sum"),
)

print("Extracting propofol, dextrose, citrate, and tube/TPN infusion rates...")
inf_parts: list[pd.DataFrame] = []
inf_reader = pd.read_csv(
    BASE / "infusionDrug.csv.gz",
    usecols=[
        "patientunitstayid",
        "infusionoffset",
        "drugname",
        "drugrate",
        "infusionrate",
        "patientweight",
    ],
    dtype=str,
    keep_default_na=False,
    chunksize=1_000_000,
)
inf_pattern = (
    r"propofol|citrate|tube feed|tube feeds|\btpn\b|"
    r"\bd5w?\b|\bd5\b|d5\s*\(|d5w|5%\s*dextrose|"
    r"\bd10w?\b|\bd10\b|dextrose\s*10%|\bd50w?\b|\bd50\b|dextrose\s*50%"
)
for chunk in inf_reader:
    chunk = chunk[
        chunk["patientunitstayid"].isin(eligible_ids)
        & chunk["drugname"].str.contains(
            inf_pattern, case=False, regex=True, na=False
        )
    ]
    if not chunk.empty:
        inf_parts.append(chunk)
inf = pd.concat(inf_parts, ignore_index=True) if inf_parts else pd.DataFrame()
inf["infusionoffset"] = pd.to_numeric(inf["infusionoffset"], errors="coerce")
inf["drugrate"] = pd.to_numeric(inf["drugrate"], errors="coerce")
inf["infusionrate"] = pd.to_numeric(inf["infusionrate"], errors="coerce")
inf["patientweight"] = pd.to_numeric(inf["patientweight"], errors="coerce")

drug_low = inf["drugname"].str.lower()
inf["category"] = np.select(
    [
        drug_low.str.contains("propofol", na=False),
        drug_low.str.contains("citrate", na=False),
        drug_low.str.contains(r"tube feed|tube feeds", regex=True, na=False),
        drug_low.str.contains(r"\btpn\b|tpn", regex=True, na=False),
        drug_low.str.contains(r"d5|5% ?dextrose", regex=True, na=False),
        drug_low.str.contains(r"d10|10% ?dextrose", regex=True, na=False),
        drug_low.str.contains(r"d50|50% ?dextrose", regex=True, na=False),
    ],
    [
        "propofol",
        "citrate",
        "tube_feed",
        "tpn_infusion",
        "d5",
        "d10",
        "d50",
    ],
    default="other",
)

weight = patient.set_index("patientunitstayid")["admissionweight"]
inf["weight_eff"] = inf["patientweight"].fillna(
    inf["patientunitstayid"].map(weight)
)

rate = pd.Series(np.nan, index=inf.index, dtype=float)
name = inf["drugname"].str.lower()
rate = rate.mask(
    name.str.contains("ml/hr|ml/hr", regex=True, na=False),
    inf["drugrate"].fillna(inf["infusionrate"]),
)
rate = rate.mask(
    name.str.contains(r"mcg/kg/min", regex=True, na=False),
    inf["drugrate"] * inf["weight_eff"] * 60 / 10000,
)
rate = rate.mask(
    name.str.contains(r"mcg/min", regex=True, na=False)
    & ~name.str.contains("kg", na=False),
    inf["drugrate"] * 60 / 10000,
)
rate = rate.mask(
    name.str.contains(r"mg/kg/min", regex=True, na=False),
    inf["drugrate"] * inf["weight_eff"] * 60 / 10,
)
rate = rate.mask(
    name.str.contains(r"mg/hour|mg/hr", regex=True, na=False),
    inf["drugrate"] / 10,
)
inf["rate_mlhr"] = rate.clip(lower=0)
# Guard unit-entry corruption. These limits are deliberately generous
# physiologic ceilings and remove only implausible eICU rate records.
inf.loc[
    inf["category"].eq("propofol") & inf["rate_mlhr"].gt(60),
    "rate_mlhr",
] = np.nan
inf.loc[
    inf["category"].isin(["d5", "d10", "d50"]) & inf["rate_mlhr"].gt(1000),
    "rate_mlhr",
] = np.nan
inf.loc[
    inf["category"].eq("citrate") & inf["rate_mlhr"].gt(500),
    "rate_mlhr",
] = np.nan
inf_span = inf[
    inf["category"].isin(["tube_feed", "tpn_infusion"])
    & inf["infusionoffset"].between(0, WINDOW_MINUTES)
].copy()
inf = inf[
    inf["category"].isin(["propofol", "citrate", "d5", "d10", "d50"])
    & inf["infusionoffset"].between(0, WINDOW_MINUTES)
    & inf["rate_mlhr"].notna()
].copy()


def integrate_rate_volume(
    group: pd.DataFrame, cutoff_minutes: int = WINDOW_MINUTES
) -> float:
    group = group.groupby("infusionoffset", as_index=False)["rate_mlhr"].mean()
    group = group.sort_values("infusionoffset")
    offsets = group["infusionoffset"].to_numpy(dtype=float)
    rates = group["rate_mlhr"].to_numpy(dtype=float)
    total = 0.0
    for index, (offset, rate_value) in enumerate(zip(offsets, rates)):
        if index + 1 < len(offsets):
            duration_min = min(max(offsets[index + 1] - offset, 0), 60)
        else:
            duration_min = 60
        effective_end = min(offset + duration_min, cutoff_minutes)
        effective_start = max(offset, 0)
        if effective_end > effective_start:
            total += rate_value * (effective_end - effective_start) / 60
    return total


inf_volume = (
    inf.groupby(["patientunitstayid", "category"])
    .apply(integrate_rate_volume)
    .unstack("category")
    .fillna(0)
)
inf_volume_d4 = (
    inf.groupby(["patientunitstayid", "category"])
    .apply(lambda group: integrate_rate_volume(group, 4 * 24 * 60))
    .unstack("category")
    .fillna(0)
    .add_suffix("_d4")
)


def integrate_high_rate_hours(
    group: pd.DataFrame, threshold: float = 10.0
) -> float:
    group = group.groupby("infusionoffset", as_index=False)["rate_mlhr"].mean()
    group = group.sort_values("infusionoffset")
    offsets = group["infusionoffset"].to_numpy(dtype=float)
    rates = group["rate_mlhr"].to_numpy(dtype=float)
    total_hours = 0.0
    for index, (offset, rate_value) in enumerate(zip(offsets, rates)):
        if index + 1 < len(offsets):
            duration_min = min(max(offsets[index + 1] - offset, 0), 60)
        else:
            duration_min = 60
        effective_end = min(offset + duration_min, WINDOW_MINUTES)
        effective_start = max(offset, 0)
        if rate_value >= threshold and effective_end > effective_start:
            total_hours += (effective_end - effective_start) / 60
    return total_hours


prop_high_hours = (
    inf[inf["category"].eq("propofol")]
    .groupby("patientunitstayid")
    .apply(integrate_high_rate_hours)
    .rename("high_rate_hours")
)
for column in ["propofol", "citrate", "d5", "d10", "d50"]:
    if column not in inf_volume.columns:
        inf_volume[column] = 0.0

tube_infusion_span = inf_span[inf_span["category"].eq("tube_feed")].groupby("patientunitstayid").agg(
    tube_inf_first=("infusionoffset", "min"),
    tube_inf_last=("infusionoffset", "max"),
)
tpn_infusion_span = inf_span[inf_span["category"].eq("tpn_infusion")].groupby("patientunitstayid").agg(
    tpn_inf_first=("infusionoffset", "min"),
    tpn_inf_last=("infusionoffset", "max"),
)

base = patient.merge(en_summary, left_on="patientunitstayid", right_index=True, how="left")
base = base.merge(en_d4, left_on="patientunitstayid", right_index=True, how="left")
base = base.merge(pn_summary, left_on="patientunitstayid", right_index=True, how="left")
base = base.merge(pn_d4, left_on="patientunitstayid", right_index=True, how="left")
base = base.merge(inf_volume, left_on="patientunitstayid", right_index=True, how="left")
base = base.merge(inf_volume_d4, left_on="patientunitstayid", right_index=True, how="left")
base = base.merge(prop_high_hours, left_on="patientunitstayid", right_index=True, how="left")
base = base.merge(
    tube_infusion_span, left_on="patientunitstayid", right_index=True, how="left"
)
base = base.merge(
    tpn_infusion_span, left_on="patientunitstayid", right_index=True, how="left"
)

for column in [
    "ent_ml",
    "ent_kcal",
    "ent_ml_d4",
    "ent_kcal_d4",
    "pn_ml",
    "pn_kcal",
    "pn_ml_d4",
    "pn_kcal_d4",
    "propofol",
    "citrate",
    "d5",
    "d10",
    "d50",
    "propofol_d4",
    "citrate_d4",
    "d5_d4",
    "d10_d4",
    "d50_d4",
    "high_rate_hours",
    "tube_inf_first",
    "tube_inf_last",
    "tpn_inf_first",
    "tpn_inf_last",
]:
    if column not in base.columns:
        base[column] = np.nan
    base[column] = base[column].fillna(0)

base["ent_span_min"] = np.where(
    base["ent_last"].gt(base["ent_first"]),
    base["ent_last"] - base["ent_first"],
    np.where(
        base["tube_inf_last"].gt(base["tube_inf_first"]),
        base["tube_inf_last"] - base["tube_inf_first"],
        0,
    ),
)
base["pn_span_min"] = np.where(
    base["pn_last"].gt(base["pn_first"]),
    base["pn_last"] - base["pn_first"],
    np.where(
        base["tpn_inf_last"].gt(base["tpn_inf_first"]),
        base["tpn_inf_last"] - base["tpn_inf_first"],
        0,
    ),
)
base["nutrition_hours"] = (
    np.maximum(base["ent_span_min"], base["pn_span_min"]) / 60
)
base = base[
    base["nutrition_hours"].ge(24)
    | base["ent_kcal"].gt(0)
    | base["pn_kcal"].gt(0)
].copy()
record("enteral_or_parenteral_ge_24h", len(base))

base = base[
    base["admissionweight"].between(25, 400)
    & base["admissionheight"].between(100, 250)
].copy()
record("available_weight_and_height", len(base))

print("Applying protocol exclusions and linking severity...")
diagnosis = pd.read_csv(
    BASE / "diagnosis.csv.gz",
    usecols=["patientunitstayid", "diagnosisstring", "icd9code"],
    dtype=str,
    keep_default_na=False,
)
diagnosis["patientunitstayid"] = diagnosis["patientunitstayid"].astype(str)
diagnosis = diagnosis[diagnosis["patientunitstayid"].isin(set(base["patientunitstayid"]))]
dx_text = (
    diagnosis["diagnosisstring"].str.lower()
    + "|"
    + diagnosis["icd9code"].str.lower()
)
burn_ids = set(
    diagnosis.loc[
        dx_text.str.contains(r"burn|t2[0-9]|t3[0-2]|94[0-9]\.", regex=True, na=False),
        "patientunitstayid",
    ]
)
pregnancy_ids = set(
    diagnosis.loc[
        dx_text.str.contains(
            r"pregnan|delivery|cesarean|postpartum|labor|o[0-9][0-9]",
            regex=True,
            na=False,
        ),
        "patientunitstayid",
    ]
)

treatment = pd.read_csv(
    BASE / "treatment.csv.gz",
    usecols=["patientunitstayid", "treatmentstring"],
    dtype=str,
    keep_default_na=False,
)
treatment["patientunitstayid"] = treatment["patientunitstayid"].astype(str)
cooling_ids = set(
    treatment.loc[
        treatment["patientunitstayid"].isin(set(base["patientunitstayid"]))
        & treatment["treatmentstring"].str.contains(
            "hypothermia", case=False, na=False
        ),
        "patientunitstayid",
    ]
)
base["burn_flag"] = base["patientunitstayid"].isin(burn_ids).astype(int)
base["pregnancy_flag"] = base["patientunitstayid"].isin(pregnancy_ids).astype(int)
base["cooling_flag"] = base["patientunitstayid"].isin(cooling_ids).astype(int)
base = base[
    base[["burn_flag", "pregnancy_flag", "cooling_flag"]].sum(axis=1).eq(0)
].copy()
record("after_protocol_exclusions", len(base))

apache = pd.read_csv(
    BASE / "apachePatientResult.csv.gz",
    usecols=[
        "patientunitstayid",
        "apacheversion",
        "apachescore",
        "acutephysiologyscore",
        "predictedhospitalmortality",
    ],
    dtype=str,
    keep_default_na=False,
)
apache["patientunitstayid"] = apache["patientunitstayid"].astype(str)
apache = apache[apache["apacheversion"].str.startswith("IV")].copy()
for column in [
    "apachescore",
    "acutephysiologyscore",
    "predictedhospitalmortality",
]:
    apache[column] = pd.to_numeric(apache[column], errors="coerce")
apache = apache.sort_values("apachescore", ascending=False).drop_duplicates(
    "patientunitstayid"
)
base = base.merge(
    apache[
        [
            "patientunitstayid",
            "apachescore",
            "acutephysiologyscore",
            "predictedhospitalmortality",
        ]
    ],
    on="patientunitstayid",
    how="left",
)

base["bmi"] = base["admissionweight"] / (base["admissionheight"] / 100) ** 2
male = base["gender"].str.lower().eq("male")
ibw = np.where(
    male,
    50 + 0.91 * (base["admissionheight"] - 152.4),
    45.5 + 0.91 * (base["admissionheight"] - 152.4),
)
base["ideal_body_weight"] = np.clip(ibw, 25, 130)
base["target_weight"] = np.where(
    base["bmi"].ge(30), base["ideal_body_weight"], base["admissionweight"]
)
base["target_kcal_25"] = 25 * base["target_weight"]
base["target_kcal_20"] = 20 * base["target_weight"]
base["target_kcal_30"] = 30 * base["target_weight"]

base["ent_kcal"] = base["ent_kcal"].clip(lower=0)
base["pn_kcal"] = base["pn_kcal"].clip(lower=0)
base["nominal_kcal"] = base["ent_kcal"] + base["pn_kcal"]
base["prop_kcal"] = base["propofol"] * 1.1
base["dex_kcal"] = base["d5"] * 50 * 3.4 / 1000 + base["d10"] * 100 * 3.4 / 1000 + base["d50"] * 500 * 3.4 / 1000
base["cit_kcal"] = base["citrate"] * 0.136 * 0.59
base["nnc_kcal"] = base["prop_kcal"] + base["dex_kcal"] + base["cit_kcal"]
base["nnc_included_kcal"] = base["nnc_kcal"]
base["corrected_kcal"] = base["nominal_kcal"] + base["nnc_included_kcal"]
base["nnc_share_of_corrected"] = np.where(
    base["corrected_kcal"].gt(0),
    base["nnc_included_kcal"] / base["corrected_kcal"],
    np.nan,
)
base["nnc_share_of_nominal"] = np.where(
    base["nominal_kcal"].gt(0),
    base["nnc_included_kcal"] / base["nominal_kcal"],
    np.nan,
)
base["nominal_supply_ratio"] = base["nominal_kcal"] / (
    base["target_kcal_25"] * (WINDOW_MINUTES / 1440)
)
base["corrected_supply_ratio"] = base["corrected_kcal"] / (
    base["target_kcal_25"] * (WINDOW_MINUTES / 1440)
)

base["nominal_kcal_d4"] = base["ent_kcal_d4"] + base["pn_kcal_d4"]
base["prop_kcal_d4"] = base["propofol_d4"] * 1.1
base["dex_kcal_d4"] = (
    base["d5_d4"] * 50 * 3.4 / 1000
    + base["d10_d4"] * 100 * 3.4 / 1000
    + base["d50_d4"] * 500 * 3.4 / 1000
)
base["cit_kcal_d4"] = base["citrate_d4"] * 0.136 * 0.59
base["nnc_kcal_d4"] = (
    base["prop_kcal_d4"] + base["dex_kcal_d4"] + base["cit_kcal_d4"]
)
base["corrected_kcal_d4"] = base["nominal_kcal_d4"] + base["nnc_kcal_d4"]
base["nominal_supply_ratio_d4"] = base["nominal_kcal_d4"] / (
    base["target_kcal_25"] * 4
)
base["corrected_supply_ratio_d4"] = base["corrected_kcal_d4"] / (
    base["target_kcal_25"] * 4
)


def classify_feed(ratio: pd.Series) -> pd.Series:
    labels = pd.cut(
        ratio,
        bins=[-np.inf, 0.8, 1.1, np.inf],
        labels=["underfed", "adequate", "overfed"],
        right=False,
    ).astype(str)
    return labels.mask(ratio.isna(), "missing")


base["nominal_category"] = classify_feed(base["nominal_supply_ratio"])
base["corrected_category"] = classify_feed(base["corrected_supply_ratio"])
base["hospital_mortality"] = (
    base["hospitaldischargestatus"]
    .str.lower()
    .str.contains("expired|dead")
    .astype(int)
)
base["icu_los_hours"] = base["unitdischargeoffset"] / 60

columns = [
    "patientunitstayid",
    "uniquepid",
    "hospitalid",
    "gender",
    "age_num",
    "admissionweight",
    "admissionheight",
    "bmi",
    "ideal_body_weight",
    "target_weight",
    "target_kcal_25",
    "target_kcal_20",
    "target_kcal_30",
    "vent_hours",
    "nutrition_hours",
    "ent_ml",
    "pn_ml",
    "ent_kcal",
    "pn_kcal",
    "nominal_kcal",
    "propofol",
    "d5",
    "d10",
    "d50",
    "citrate",
    "prop_kcal",
    "dex_kcal",
    "cit_kcal",
    "nnc_kcal",
    "nnc_included_kcal",
    "corrected_kcal",
    "nnc_share_of_corrected",
    "nnc_share_of_nominal",
    "nominal_supply_ratio",
    "corrected_supply_ratio",
    "nominal_kcal_d4",
    "nnc_kcal_d4",
    "corrected_kcal_d4",
    "nominal_supply_ratio_d4",
    "corrected_supply_ratio_d4",
    "high_rate_hours",
    "nominal_category",
    "corrected_category",
    "hospital_mortality",
    "hospitaldischargeoffset",
    "icu_los_hours",
    "unittype",
    "apacheadmissiondx",
    "apachescore",
    "acutephysiologyscore",
    "predictedhospitalmortality",
    "burn_flag",
    "pregnancy_flag",
    "cooling_flag",
]
base[columns].to_csv(WORK / "eicu_cohort.csv", index=False)
pd.DataFrame(flow).to_csv(WORK / "eicu_cohort_flow.csv", index=False)
(WORK / "eicu_cohort_summary.json").write_text(
    json.dumps(
        {"flow": flow, "window_minutes": WINDOW_MINUTES, "completed_rows": len(base)},
        ensure_ascii=False,
        indent=2,
    ),
    encoding="utf-8",
)
print("Completed eICU cohort:", len(base))
