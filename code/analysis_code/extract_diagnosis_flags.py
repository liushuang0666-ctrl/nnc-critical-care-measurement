from __future__ import annotations

import re
from pathlib import Path

import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
WORK = ROOT / "work"
MIMIC = Path(r"D:\clincail1\mimic-iv-3.1")
EICU = Path(r"D:\clincail1\eicu\EICU 2.0数据")

mimic_cohort = pd.read_csv(WORK / "mimic_cohort.csv", dtype={"hadm_id": str, "stay_id": str})
eicu_cohort = pd.read_csv(WORK / "eicu_cohort.csv", dtype={"patientunitstayid": str})

diagnoses = pd.read_csv(
    MIMIC / "hosp" / "diagnoses_icd.csv.gz",
    usecols=["hadm_id", "icd_code", "icd_version"],
    dtype=str,
)
diagnoses = diagnoses[diagnoses["hadm_id"].isin(set(mimic_cohort["hadm_id"]))].copy()
diagnoses["code"] = diagnoses["icd_code"].str.upper().str.replace(r"[^A-Z0-9]", "", regex=True)


def mimic_flags(code: str, version: str) -> tuple[int, int, int, int]:
    if version == "10":
        ards = code.startswith("J80")
        neuro = bool(re.match(r"^(I6[0-9]|G4[01]|S06|G934)", code))
        dvt = code.startswith("I82")
        fracture = bool(re.match(r"^(S(02|12|22|32|42|52|62|72|82|92)|M80)", code))
    else:
        ards = code.startswith(("51882", "5185"))
        neuro = bool(re.match(r"^(43[0-8]|34[5-9]|85[0-4]|3483)", code))
        dvt = code.startswith("453")
        fracture = bool(re.match(r"^8[0-2][0-9]", code))
    return int(ards), int(neuro), int(dvt), int(fracture)

records = []
for row in diagnoses.itertuples(index=False):
    records.append({"hadm_id": row.hadm_id, **dict(zip(["ards_flag", "neurocritical_flag", "dvt_flag", "fracture_flag"], mimic_flags(row.code, row.icd_version)))})
mimic_flags_df = pd.DataFrame(records).groupby("hadm_id", as_index=False).max()
mimic_flags_df.to_csv(WORK / "mimic_diagnosis_flags.csv", index=False)

eicu_dx = pd.read_csv(
    EICU / "diagnosis.csv.gz",
    usecols=["patientunitstayid", "diagnosisstring", "icd9code"],
    dtype=str,
    keep_default_na=False,
)
eicu_dx = eicu_dx[eicu_dx["patientunitstayid"].isin(set(eicu_cohort["patientunitstayid"]))].copy()
text = (eicu_dx["diagnosisstring"] + "|" + eicu_dx["icd9code"]).str.lower()
eicu_dx["ards_flag"] = text.str.contains(r"ards|acute respiratory distress|j80", regex=True).astype(int)
eicu_dx["neurocritical_flag"] = text.str.contains(
    r"stroke|cerebrovascular|intracranial hemorrhage|subdural|subarachnoid|seizure|status epilepticus|brain tumor|i6[0-9]|430|431|432|434",
    regex=True,
).astype(int)
eicu_dx["dvt_flag"] = text.str.contains(r"deep vein thrombosis|\bdvt\b|i82|453", regex=True).astype(int)
eicu_dx["fracture_flag"] = text.str.contains(r"fracture|s0[2-9]|s[1-9][0-9]|8[0-2][0-9]", regex=True).astype(int)
eicu_flags_df = eicu_dx.groupby("patientunitstayid", as_index=False)[
    ["ards_flag", "neurocritical_flag", "dvt_flag", "fracture_flag"]
].max()
eicu_flags_df.to_csv(WORK / "eicu_diagnosis_flags.csv", index=False)
print("Saved diagnosis flags")
