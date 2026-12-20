from __future__ import annotations

import json
import os
import re
from pathlib import Path

import numpy as np
import pandas as pd


BASE = Path(r"D:\clincail1\mimic-iv-3.1")
ICU = BASE / "icu"
HOSP = BASE / "hosp"
WORK = Path(__file__).resolve().parents[1] / "work"
WORK.mkdir(parents=True, exist_ok=True)

WINDOW_HOURS = 168  # Operational primary window: ICU days 1-7.


def read_csv(path: Path, **kwargs) -> pd.DataFrame:
    return pd.read_csv(path, compression="gzip", **kwargs)


def merge_interval_hours(starts: pd.Series, ends: pd.Series) -> float:
    intervals = sorted(
        (start, end)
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
            total += (cur_end - cur_start).total_seconds() / 3600
            cur_start, cur_end = start, end
    total += (cur_end - cur_start).total_seconds() / 3600
    return total


def filtered_chartevents(item_ids: set[int], columns: list[str]) -> pd.DataFrame:
    cache = WORK / "mimic_chart_subset.csv.gz"
    if cache.exists():
        cached = pd.read_csv(cache, compression="gzip", dtype={"stay_id": str})
        if set(cached["itemid"].astype(int)).issubset(item_ids):
            return cached
    keep: list[pd.DataFrame] = []
    reader = pd.read_csv(
        ICU / "chartevents.csv.gz",
        compression="gzip",
        usecols=columns,
        dtype={"itemid": int},
        chunksize=1_000_000,
    )
    for chunk in reader:
        hit = chunk[chunk["itemid"].isin(item_ids)]
        if not hit.empty:
            keep.append(hit)
    result = pd.concat(keep, ignore_index=True) if keep else pd.DataFrame(columns=columns)
    result.to_csv(cache, index=False, compression="gzip")
    return result


print("Loading demographic and admission tables...")
patients = read_csv(
    HOSP / "patients.csv.gz",
    usecols=["subject_id", "gender", "anchor_age", "anchor_year", "dod"],
    dtype={"subject_id": str, "gender": str},
)
admissions = read_csv(
    HOSP / "admissions.csv.gz",
    usecols=[
        "subject_id",
        "hadm_id",
        "admittime",
        "dischtime",
        "deathtime",
        "hospital_expire_flag",
        "admission_type",
    ],
    dtype={"subject_id": str, "hadm_id": str},
)
icustays = read_csv(
    ICU / "icustays.csv.gz",
    usecols=[
        "subject_id",
        "hadm_id",
        "stay_id",
        "first_careunit",
        "last_careunit",
        "intime",
        "outtime",
        "los",
    ],
    dtype={"subject_id": str, "hadm_id": str, "stay_id": str},
)
for frame, columns in [
    (admissions, ["admittime", "dischtime", "deathtime"]),
    (icustays, ["intime", "outtime"]),
]:
    for column in columns:
        frame[column] = pd.to_datetime(frame[column], errors="coerce")

icustays = icustays.sort_values(["subject_id", "intime"]).copy()
icustays["icu_order"] = icustays.groupby("subject_id").cumcount() + 1
base = icustays[icustays["icu_order"].eq(1)].merge(
    patients, on="subject_id", how="left"
).merge(
    admissions,
    on=["subject_id", "hadm_id"],
    how="left",
)
base["age"] = (
    pd.to_numeric(base["anchor_age"], errors="coerce")
    + base["intime"].dt.year
    - pd.to_numeric(base["anchor_year"], errors="coerce")
)
base["icu_los_hours"] = (
    base["outtime"] - base["intime"]
).dt.total_seconds() / 3600

flow: list[dict[str, object]] = []


def record(step: str, n: int) -> None:
    flow.append({"step": step, "n": int(n)})
    print(f"{step}: {n}")


record("all_icustays", len(icustays))
record("first_icu_stay_per_patient", len(base))
base = base[base["age"].ge(18)]
record("adult_first_icu", len(base))
base = base[base["icu_los_hours"].ge(48)]
record("icu_los_ge_48h", len(base))

eligible_ids = set(base["stay_id"])

print("Determining invasive mechanical ventilation duration...")
procedures = read_csv(
    ICU / "procedureevents.csv.gz",
    usecols=["stay_id", "itemid", "starttime", "endtime"],
    dtype={"stay_id": str, "itemid": int},
)
procedures = procedures[procedures["stay_id"].isin(eligible_ids)]
procedures["starttime"] = pd.to_datetime(procedures["starttime"], errors="coerce")
procedures["endtime"] = pd.to_datetime(procedures["endtime"], errors="coerce")

vent = procedures[procedures["itemid"].eq(225792)].copy()
vent_hours = (
    vent.groupby("stay_id")
    .apply(lambda g: merge_interval_hours(g["starttime"], g["endtime"]))
    .rename("vent_hours")
)
base = base.merge(vent_hours, left_on="stay_id", right_index=True, how="left")
base["vent_hours"] = base["vent_hours"].fillna(0.0)
base = base[base["vent_hours"].ge(48)]
record("invasive_ventilation_ge_48h", len(base))

crrt_ids = {225802, 225803, 225809, 225955}
crrt = (
    procedures[procedures["itemid"].isin(crrt_ids)]
    .groupby("stay_id")
    .size()
    .rename("crrt_procedure")
)
base = base.merge(crrt, left_on="stay_id", right_index=True, how="left")
base["crrt_procedure"] = base["crrt_procedure"].fillna(0).gt(0).astype(int)

print("Defining nutrition and non-nutritional intake item groups...")
items = read_csv(ICU / "d_items.csv.gz", dtype=str, keep_default_na=False)
items["itemid"] = items["itemid"].astype(int)

formula_pattern = (
    r"Ensure|Jevity|Impact|Nutren|Peptamen|Vivonex|Replete|ProBalance|"
    r"Osmolite|Glucerna|Pulmocare|Two Cal HN|Nepro|Enlive|Promote|Vital|"
    r"Isosource|Fibersource|NovaSource|Boost Glucose|Resource Fruit|"
    r"Mighty Shake|Scandi Shake"
)
enteral = set(
    items.loc[
        items["linksto"].eq("inputevents")
        & (
            items["category"].eq("Nutrition - Enteral")
            | items["label"].str.contains(formula_pattern, case=False, regex=True)
        )
        & ~items["label"].str.contains(
            r"Beneprotein|Residual|Ingredient|Flush", case=False, regex=True
        ),
        "itemid",
    ]
)
pn = set(
    items.loc[
        items["linksto"].eq("inputs" if False else "inputevents")
        & items["label"].str.contains(
            r"TPN|Peripheral Parenteral Nutrition", case=False, regex=True
        ),
        "itemid",
    ]
)
propofol_id = 222168
dextrose_ids = {
    220949,  # D5
    220950,  # D10
    220951,  # D20
    220952,  # D50
    228140,  # D20
    228141,  # D30
    228142,  # D40
    221014,  # D19
    221017,  # D2.5
}
citrate_ids = {227526, 227528, 227529}
selected_ids = enteral | pn | dextrose_ids | citrate_ids | {propofol_id}

inputevents = read_csv(
    ICU / "inputevents.csv.gz",
    usecols=[
        "orderid",
        "stay_id",
        "starttime",
        "endtime",
        "itemid",
        "amount",
        "amountuom",
        "patientweight",
    ],
    dtype={"stay_id": str, "itemid": int},
)
inputevents = inputevents[
    inputevents["stay_id"].isin(set(base["stay_id"]))
    & inputevents["itemid"].isin(selected_ids)
].copy()
inputevents["starttime"] = pd.to_datetime(inputevents["starttime"], errors="coerce")
inputevents["endtime"] = pd.to_datetime(inputevents["endtime"], errors="coerce")
inputevents["amount"] = pd.to_numeric(inputevents["amount"], errors="coerce")
inputevents["patientweight"] = pd.to_numeric(
    inputevents["patientweight"], errors="coerce"
)

print("Linking ingredient-level calories to parent orders...")
ingredients = read_csv(
    ICU / "ingredientevents.csv.gz",
    usecols=["orderid", "itemid", "amount"],
    dtype={"itemid": int},
)
ingredients = ingredients[ingredients["itemid"].eq(226060)].copy()
ingredients["amount"] = pd.to_numeric(ingredients["amount"], errors="coerce")
order_calories = (
    ingredients.groupby("orderid")["amount"]
    .sum(min_count=1)
    .rename("order_ingredient_kcal")
)
inputevents = inputevents.merge(
    order_calories, left_on="orderid", right_index=True, how="left"
)

order_amount = (
    inputevents.groupby("orderid")["amount"].transform("sum").replace(0, np.nan)
)
inputevents["segment_share"] = inputevents["amount"] / order_amount
inputevents["direct_kcal"] = (
    inputevents["order_ingredient_kcal"] * inputevents["segment_share"]
)

# Empirical fallback density by patient-level input item from orders with
# ingredient calories. This is retained in a public mapping table.
tmp = inputevents.copy()
tmp["empirical_density"] = np.where(
    tmp["amountuom"].str.lower().eq("ml") & tmp["amount"].gt(0),
    tmp["direct_kcal"] / tmp["amount"],
    np.nan,
)
density = (
    tmp[tmp["empirical_density"].between(0.1, 3.0)]
    .groupby("itemid")["empirical_density"]
    .median()
)
inputevents["fallback_density"] = inputevents["itemid"].map(density)

item_mapping = items[items["itemid"].isin(selected_ids)][
    ["itemid", "label", "category", "unitname"]
].copy()
item_mapping["group"] = np.select(
    [
        item_mapping["itemid"].isin(enteral),
        item_mapping["itemid"].isin(pn),
        item_mapping["itemid"].eq(propofol_id),
        item_mapping["itemid"].isin(dextrose_ids),
        item_mapping["itemid"].isin(citrate_ids),
    ],
    ["enteral", "parenteral", "propofol", "dextrose", "citrate"],
    default="other",
)
item_mapping["fallback_kcal_per_ml"] = item_mapping["itemid"].map(density)
item_mapping["mapping_source"] = np.where(
    item_mapping["fallback_kcal_per_ml"].notna(),
    "MIMIC ingredientevents 226060 empirical median",
    "",
)
item_mapping.to_csv(WORK / "mimic_nutrition_item_mapping.csv", index=False)

print("Calculating seven-day nutritional and non-nutritional energy...")
base_windows = base[["stay_id", "intime", "outtime"]].copy()
inputevents = inputevents.merge(base_windows, on="stay_id", how="left")
window_end = inputevents["intime"] + pd.Timedelta(hours=WINDOW_HOURS)
effective_end = pd.concat(
    [inputevents["endtime"], inputevents["outtime"], window_end], axis=1
).min(axis=1)
effective_start = pd.concat(
    [inputevents["starttime"], inputevents["intime"]], axis=1
).max(axis=1)
total_duration = (
    inputevents["endtime"] - inputevents["starttime"]
).dt.total_seconds()
overlap = (
    effective_end - effective_start
).dt.total_seconds().clip(lower=0)
inputevents["window_fraction"] = np.where(
    total_duration.gt(0),
    np.clip(overlap.div(total_duration), 0, 1),
    np.where(
        inputevents["starttime"].between(
            inputevents["intime"], window_end, inclusive="left"
        ),
        1.0,
        0.0,
    ),
).astype(float)


def summed_window_energy(hours: int) -> pd.DataFrame:
    end_at = inputevents["intime"] + pd.Timedelta(hours=hours)
    eff_end = pd.concat(
        [inputevents["endtime"], inputevents["outtime"], end_at], axis=1
    ).min(axis=1)
    eff_start = pd.concat(
        [inputevents["starttime"], inputevents["intime"]], axis=1
    ).max(axis=1)
    duration = (inputevents["endtime"] - inputevents["starttime"]).dt.total_seconds()
    overlap_seconds = (eff_end - eff_start).dt.total_seconds().clip(lower=0)
    fraction = np.where(
        duration.gt(0),
        np.clip(overlap_seconds.div(duration), 0, 1),
        np.where(inputevents["starttime"].between(inputevents["intime"], end_at, inclusive="left"), 1.0, 0.0),
    ).astype(float)
    amount_temp = inputevents["amount"] * fraction
    direct_temp = inputevents["direct_kcal"] * fraction
    volume_temp = np.where(
        inputevents["amountuom"].str.lower().eq("ml"), amount_temp, np.nan
    )
    fallback_temp = inputevents["fallback_density"] * volume_temp
    ent = np.where(
        inputevents["itemid"].isin(enteral),
        direct_temp.fillna(fallback_temp),
        0.0,
    )
    pn_temp = np.where(
        inputevents["itemid"].isin(pn),
        direct_temp.fillna(fallback_temp),
        0.0,
    )
    prop = np.where(
        inputevents["itemid"].eq(propofol_id),
        direct_temp.fillna(
            (amount_temp * 0.11).where(
                inputevents["amountuom"].str.lower().eq("mg"), 0.0
            )
        ),
        0.0,
    )
    dext = np.where(inputevents["itemid"].isin(dextrose_ids), direct_temp, 0.0)
    cit = np.where(
        inputevents["itemid"].isin(citrate_ids),
        np.where(
            inputevents["itemid"].eq(227526),
            amount_temp * 0.59,
            np.where(pd.notna(volume_temp), volume_temp * 0.136 * 0.59, 0.0),
        ),
        0.0,
    )
    temp = inputevents[["stay_id"]].copy()
    temp["ent_kcal"] = ent
    temp["pn_kcal"] = pn_temp
    temp["prop_kcal"] = prop
    temp["dex_kcal"] = dext
    temp["cit_kcal"] = cit
    return temp.groupby("stay_id").sum()


energy_d4 = summed_window_energy(96).add_suffix("_d4")

amt = inputevents["amount"] * inputevents["window_fraction"]
direct = inputevents["direct_kcal"] * inputevents["window_fraction"]
volume_ml = np.where(inputevents["amountuom"].str.lower().eq("ml"), amt, np.nan)
fallback = inputevents["fallback_density"] * volume_ml

is_ent = inputevents["itemid"].isin(enteral)
is_pn = inputevents["itemid"].isin(pn)
is_prop = inputevents["itemid"].eq(propofol_id)
is_dex = inputevents["itemid"].isin(dextrose_ids)
is_cit = inputevents["itemid"].isin(citrate_ids)

ent_kcal = np.where(is_ent, direct.fillna(fallback), 0.0)
pn_kcal = np.where(is_pn, direct.fillna(fallback), 0.0)
prop_kcal = np.where(
    is_prop,
    direct.fillna(
        (amt * 0.11).where(inputevents["amountuom"].str.lower().eq("mg"), 0.0)
    ),
    0.0,
)
dex_kcal = np.where(is_dex, direct, 0.0)
cit_kcal = np.where(
    is_cit,
    np.where(
        inputevents["itemid"].eq(227526),
        amt * 0.59,
        np.where(pd.notna(volume_ml), volume_ml * 0.136 * 0.59, 0.0),
    ),
    0.0,
)

calc = inputevents[["stay_id", "itemid", "amountuom", "starttime", "endtime", "window_fraction"]].copy()
calc["ent_kcal"] = ent_kcal
calc["pn_kcal"] = pn_kcal
calc["prop_kcal"] = prop_kcal
calc["dex_kcal"] = dex_kcal
calc["cit_kcal"] = cit_kcal
calc["ent_ml"] = np.where(is_ent, amt, 0.0)
calc["pn_ml"] = np.where(is_pn, amt, 0.0)

energy = calc.groupby("stay_id")[
    [
        "ent_kcal",
        "pn_kcal",
        "prop_kcal",
        "dex_kcal",
        "cit_kcal",
        "ent_ml",
        "pn_ml",
    ]
].sum()
base = base.merge(energy, left_on="stay_id", right_index=True, how="left")
for column in [
    "ent_kcal",
    "pn_kcal",
    "prop_kcal",
    "dex_kcal",
    "cit_kcal",
    "ent_ml",
    "pn_ml",
]:
    base[column] = base[column].fillna(0.0).clip(lower=0)

base = base.merge(energy_d4, left_on="stay_id", right_index=True, how="left")
for column in [
    "ent_kcal_d4",
    "pn_kcal_d4",
    "prop_kcal_d4",
    "dex_kcal_d4",
    "cit_kcal_d4",
]:
    base[column] = base[column].fillna(0.0).clip(lower=0)

# Hours within ICU days 1-7 during which the recorded propofol volume rate
# was at least 10 mL/h.
prop_calc = inputevents[inputevents["itemid"].eq(propofol_id)].copy()
prop_calc["duration_h"] = (
    prop_calc["endtime"] - prop_calc["starttime"]
).dt.total_seconds() / 3600
prop_calc["volume_ml_order"] = np.where(
    prop_calc["amountuom"].str.lower().eq("mg"),
    prop_calc["amount"] / 10,
    prop_calc["amount"],
)
prop_calc["volume_rate"] = prop_calc["volume_ml_order"] / prop_calc[
    "duration_h"
].replace(0, np.nan)
prop_calc["high_rate_hours"] = np.where(
    prop_calc["volume_rate"].ge(10),
    prop_calc["duration_h"] * prop_calc["window_fraction"],
    0.0,
)
prop_high_hours = prop_calc.groupby("stay_id")["high_rate_hours"].sum()
base = base.merge(prop_high_hours, left_on="stay_id", right_index=True, how="left")
base["high_rate_hours"] = base["high_rate_hours"].fillna(0.0)

# Union duration over the full ICU stay for eligibility.
def union_by_stay(
    frame: pd.DataFrame, event_starts: pd.Series, event_ends: pd.Series
) -> pd.Series:
    temp = frame[["stay_id"]].copy()
    temp["start"] = event_starts
    temp["end"] = event_ends
    return (
        temp.groupby("stay_id")
        .apply(lambda g: merge_interval_hours(g["start"], g["end"]))
        .rename("hours")
    )


input_elig = inputevents[
    inputevents["itemid"].isin(enteral | pn)
].copy()
input_elig["start"] = pd.concat(
    [input_elig["starttime"], input_elig["intime"]], axis=1
).max(axis=1)
input_elig["end"] = pd.concat(
    [input_elig["endtime"], input_elig["outtime"]], axis=1
).min(axis=1)
nutrition_hours = union_by_stay(input_elig, input_elig["start"], input_elig["end"])
base = base.merge(nutrition_hours, left_on="stay_id", right_index=True, how="left")
base["nutrition_hours"] = base["hours"].fillna(0.0)
base = base.drop(columns=["hours"])

base = base[
    (base["nutrition_hours"].ge(24))
    | (base["ent_kcal"].gt(0))
    | (base["pn_kcal"].gt(0))
]
record("enteral_or_parenteral_ge_24h", len(base))

print("Extracting weight, height, and cooling-device indicators...")
chart_item_ids = {226512, 224639, 226531, 226730, 226707, 224106, 225052}
charts = filtered_chartevents(
    chart_item_ids,
    ["stay_id", "charttime", "itemid", "valuenum", "valueuom"],
)
charts["stay_id"] = charts["stay_id"].astype(str)
charts["valuenum"] = pd.to_numeric(charts["valuenum"], errors="coerce")
charts["charttime"] = pd.to_datetime(charts["charttime"], errors="coerce")

weight_rows = charts[charts["itemid"].isin([226512, 224639]) & charts["valuenum"].between(25, 400)]
weight_rows = weight_rows.sort_values(["stay_id", "charttime"]).drop_duplicates("stay_id")
weight = weight_rows.set_index("stay_id")["valuenum"].rename("weight_kg")

height_cm = charts[charts["itemid"].eq(226730) & charts["valuenum"].between(100, 250)]
height_cm = height_cm.sort_values(["stay_id", "charttime"]).drop_duplicates("stay_id")
height_cm = height_cm.set_index("stay_id")["valuenum"].rename("height_cm")
height_in = charts[charts["itemid"].eq(226707) & charts["valuenum"].between(40, 100)]
height_in = height_in.sort_values(["stay_id", "charttime"]).drop_duplicates("stay_id")
height_in = (height_in.set_index("stay_id")["valuenum"] * 2.54).rename("height_cm")

base = base.merge(weight, left_on="stay_id", right_index=True, how="left")
base = base.merge(height_cm, left_on="stay_id", right_index=True, how="left")
base["height_cm"] = base["height_cm"].fillna(
    base["stay_id"].map(height_in)
)
base = base[base["weight_kg"].between(25, 400)]
record("available_body_weight", len(base))

cooling = set(
    charts.loc[charts["itemid"].isin([224106, 225052]), "stay_id"]
)

print("Applying protocol exclusions...")
diagnoses = read_csv(
    HOSP / "diagnoses_icd.csv.gz",
    usecols=["hadm_id", "icd_code", "icd_version"],
    dtype=str,
)
diagnoses = diagnoses[diagnoses["hadm_id"].isin(set(base["hadm_id"]))].copy()
diagnoses["code"] = diagnoses["icd_code"].str.upper().str.replace(r"[^A-Z0-9]", "", regex=True)


def has_burn(code: str, version: str) -> bool:
    if version == "10":
        return bool(re.match(r"^T2[0-9]|^T30|^T31|^T32", code))
    return bool(re.match(r"^94[0-9]", code))


def has_pregnancy(code: str, version: str) -> bool:
    if version == "10":
        return code.startswith("O")
    if code.startswith(("V22", "V23", "V27", "V28")):
        return True
    return bool(re.match(r"^6[3-7][0-9]", code))


flags = {
    "burn_flag": set(),
    "pregnancy_flag": set(),
}
for row in diagnoses.itertuples(index=False):
    if has_burn(row.code, row.icd_version):
        flags["burn_flag"].add(row.hadm_id)
    if has_pregnancy(row.code, row.icd_version):
        flags["pregnancy_flag"].add(row.hadm_id)

base["burn_flag"] = base["hadm_id"].isin(flags["burn_flag"]).astype(int)
base["pregnancy_flag"] = base["hadm_id"].isin(flags["pregnancy_flag"]).astype(int)
base["cooling_flag"] = base["stay_id"].isin(cooling).astype(int)
base = base[
    base[["burn_flag", "pregnancy_flag", "cooling_flag"]].sum(axis=1).eq(0)
]
record("after_protocol_exclusions", len(base))

base["height_cm"] = base["height_cm"].where(base["height_cm"].between(100, 250))
base["bmi"] = base["weight_kg"] / (base["height_cm"] / 100) ** 2
# Risk of division by missing height: recompute only where valid.
base.loc[~base["height_cm"].between(100, 250), "bmi"] = np.nan

male = base["gender"].str.upper().eq("M")
ibw = np.where(
    male,
    50 + 0.91 * (base["height_cm"] - 152.4),
    45.5 + 0.91 * (base["height_cm"] - 152.4),
)
base["ideal_body_weight"] = np.where(
    base["height_cm"].between(100, 250), np.clip(ibw, 25, 130), np.nan
)
base["target_weight"] = np.where(
    base["bmi"].ge(30),
    base["ideal_body_weight"],
    base["weight_kg"],
)
base["target_kcal_25"] = 25 * base["target_weight"]
base["target_kcal_20"] = 20 * base["target_weight"]
base["target_kcal_30"] = 30 * base["target_weight"]

base["nominal_kcal"] = base["ent_kcal"] + base["pn_kcal"]
base["nnc_kcal"] = base["prop_kcal"] + base["dex_kcal"] + base["cit_kcal"]
# The protocol's corrected total adds non-nutritional energy omitted from the
# nominal EN+PN total: corrected = nominal + NNC.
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
base["nominal_supply_ratio"] = np.where(
    base["target_kcal_25"].gt(0),
    base["nominal_kcal"] / (base["target_kcal_25"] * (WINDOW_HOURS / 24)),
    np.nan,
)
base["corrected_supply_ratio"] = np.where(
    base["target_kcal_25"].gt(0),
    base["corrected_kcal"] / (base["target_kcal_25"] * (WINDOW_HOURS / 24)),
    np.nan,
)

base["nominal_kcal_d4"] = base["ent_kcal_d4"] + base["pn_kcal_d4"]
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
    return pd.cut(
        ratio,
        bins=[-np.inf, 0.8, 1.1, np.inf],
        labels=["underfed", "adequate", "overfed"],
        right=False,
    )


base["nominal_category"] = classify_feed(base["nominal_supply_ratio"]).astype(str)
base["corrected_category"] = classify_feed(base["corrected_supply_ratio"]).astype(str)
base.loc[base["nominal_supply_ratio"].isna(), "nominal_category"] = "missing"
base.loc[base["corrected_supply_ratio"].isna(), "corrected_category"] = "missing"

base["hospital_mortality"] = pd.to_numeric(
    base["hospital_expire_flag"], errors="coerce"
).fillna(0).astype(int)
base["discharge_time"] = pd.to_datetime(base["dischtime"], errors="coerce")
base["dod_time"] = pd.to_datetime(base["dod"], errors="coerce")
base["death_time_for_followup"] = base["discharge_time"].where(
    base["hospital_mortality"].eq(1), base["dod_time"]
)
base["days_to_death"] = (
    base["death_time_for_followup"] - base["intime"]
).dt.total_seconds().div(86400)
base["death_28d"] = base["days_to_death"].between(0, 28, inclusive="both").astype(int)
base["death_90d"] = base["days_to_death"].between(0, 90, inclusive="both").astype(int)
base["hospital_los_days"] = (
    base["discharge_time"] - base["admittime"]
).dt.total_seconds().div(86400)

base["medical_surgical"] = np.where(
    base["first_careunit"].str.contains(
        "Surgical|Trauma|Cardiovascular", case=False, na=False
    ),
    "surgical",
    "medical",
)
base["admission_type"] = base["admission_type"].fillna("Unknown")

output_columns = [
    "subject_id",
    "hadm_id",
    "stay_id",
    "gender",
    "age",
    "weight_kg",
    "height_cm",
    "bmi",
    "ideal_body_weight",
    "target_weight",
    "target_kcal_25",
    "target_kcal_20",
    "target_kcal_30",
    "vent_hours",
    "nutrition_hours",
    "crrt_procedure",
    "ent_ml",
    "pn_ml",
    "ent_kcal",
    "pn_kcal",
    "nominal_kcal",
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
    "death_28d",
    "death_90d",
    "days_to_death",
    "icu_los_hours",
    "hospital_los_days",
    "first_careunit",
    "medical_surgical",
    "admission_type",
    "burn_flag",
    "pregnancy_flag",
    "cooling_flag",
]
base[output_columns].to_csv(WORK / "mimic_cohort.csv", index=False)

flow_df = pd.DataFrame(flow)
flow_df.to_csv(WORK / "mimic_cohort_flow.csv", index=False)
(WORK / "mimic_cohort_summary.json").write_text(
    json.dumps(
        {
            "flow": flow,
            "window_hours": WINDOW_HOURS,
            "completed_rows": len(base),
        },
        ensure_ascii=False,
        indent=2,
    ),
    encoding="utf-8",
)
print("Completed MIMIC cohort:", len(base))
