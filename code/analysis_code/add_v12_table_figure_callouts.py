from __future__ import annotations

import shutil
from pathlib import Path

from docx import Document
from docx.shared import Pt


ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "非营养性热卡_双库分析报告_V11.docx"
OUTPUT = ROOT / "非营养性热卡_双库分析报告_V12.docx"

shutil.copy2(SOURCE, OUTPUT)
document = Document(OUTPUT)

# Restore explicit table numbers in the five main-text table captions.
table_captions = [
    p for p in document.paragraphs if p.text.startswith("Table . ")
]
if len(table_captions) != 5:
    raise ValueError(
        f"Expected 5 main table captions, found {len(table_captions)}"
    )
for index, paragraph in enumerate(table_captions, 1):
    if len(paragraph.runs) < 2:
        raise ValueError(f"Table caption {index} has fewer than two runs")
    old_text = paragraph.text
    description = old_text[len("Table . ") :]
    paragraph.runs[0].text = f"Table {index}"
    paragraph.runs[-1].text = ". " + description
    for run in paragraph.runs[1:-1]:
        run.text = ""

callouts = [
    (
        "Nominal energy was defined as EN plus PN.",
        "The item-level energy density mapping and fallback values are provided in Supplementary Table S7.",
    ),
    (
        "The final cohorts comprised 3,796 MIMIC-IV patients and 429 eICU-CRD patients.",
        "The cohort profile is shown in Figure 1, data roles and sample sizes are summarized in Table 1, and stage-specific counts are reported in Supplementary Table S1.",
    ),
    (
        "In MIMIC-IV, the median NNC share of corrected energy was 36.5%",
        "The full distribution and threshold proportions are shown in Figure 2 and summarized in Table 2.",
    ),
    (
        "Per 100 kcal of corrected energy in MIMIC-IV",
        "The component contributions are shown in Figure 3.",
    ),
    (
        "The nominal and corrected supply ratios were correlated but not interchangeable.",
        "Continuous agreement is displayed in Figure 4 and quantified in Supplementary Table S2.",
    ),
    (
        "Reclassification risk was concentrated near the feeding boundaries.",
        "Threshold-specific reclassification is shown in Figure 5 and reported in Supplementary Table S3.",
    ),
    (
        "Cross-category reclassification occurred in 251 MIMIC-IV patients",
        "Agreement metrics are summarized in Table 2, and the full 3×3 confusion matrices are shown in Figure 6.",
    ),
    (
        "In MIMIC-IV, the minimum-risk supply ratio shifted from 0.360",
        "Model estimates are summarized in Table 3, adjusted curves are shown in Figure 7, and pointwise bootstrap uncertainty is shown in Figure 8.",
    ),
    (
        "Pointwise bootstrap bands overlapped over most of the observed exposure range",
        "This uncertainty pattern is displayed in Figure 8.",
    ),
    (
        "The eICU-CRD cohort showed a much lower NNC share.",
        "Hospital-level variation is shown in Figure 9 and reported in Supplementary Table S9.",
    ),
    (
        "NNC share was not explained by a simple secular trend",
        "Annual estimates are shown in Figure 10 and listed in Supplementary Table S4.",
    ),
    (
        "The high-NNC phenotype was concentrated in patients with obesity",
        "Subgroup estimates are provided in Supplementary Table S5.",
    ),
    (
        "In MIMIC-IV, each 10-percentage-point increase in NNC share",
        "Mechanistic estimates are summarized in Table 4 and displayed in Figure 11.",
    ),
    (
        "The 50-imputation MIMIC-IV analysis produced a mean shift of 15.66",
        "Sensitivity estimates are summarized in Table 5 and shown in Figure 12; the complete analysis family is listed in Supplementary Table S8.",
    ),
    (
        "On the linear exposure scale, the conditional calibration coefficient",
        "Estimates are shown in Figure 13 and listed in Supplementary Table S6.",
    ),
]

inserted = []
for prefix, callout in callouts:
    matches = [
        paragraph
        for paragraph in document.paragraphs
        if paragraph.text.startswith(prefix)
    ]
    if len(matches) != 1:
        raise ValueError(
            f"Expected one paragraph starting with {prefix!r}, found {len(matches)}"
        )
    paragraph = matches[0]
    if callout in paragraph.text:
        continue
    new_run = paragraph.add_run(" " + callout)
    # Body paragraphs inherit Normal formatting; set the size explicitly so
    # the new run matches the surrounding 12 pt Times New Roman text.
    new_run.font.name = "Times New Roman"
    new_run.font.size = Pt(12)
    inserted.append((prefix, callout))

document.save(OUTPUT)
print(OUTPUT)
print("inserted_callouts", len(inserted))
