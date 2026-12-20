from __future__ import annotations

import shutil
from pathlib import Path

from docx import Document
from docx.text.paragraph import Paragraph


ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "非营养性热卡_双库分析报告_V12.docx"
OUTPUT = ROOT / "非营养性热卡_双库分析报告_V13.docx"

shutil.copy2(SOURCE, OUTPUT)
document = Document(OUTPUT)


def replace_in_paragraph(paragraph: Paragraph, old: str, new: str) -> None:
    if old not in paragraph.text:
        raise ValueError(f"Text not found: {old}")
    for run in paragraph.runs:
        if old in run.text:
            run.text = run.text.replace(old, new)
            return
    # Fallback for text that spans runs.
    complete = paragraph.text.replace(old, new)
    paragraph.runs[0].text = complete
    for run in paragraph.runs[1:]:
        run.text = ""


def unique_paragraph(prefix: str) -> Paragraph:
    matches = [
        paragraph
        for paragraph in document.paragraphs
        if paragraph.text.startswith(prefix)
    ]
    if len(matches) != 1:
        raise ValueError(
            f"Expected one paragraph starting with {prefix!r}, found {len(matches)}"
        )
    return matches[0]


# Reviewer 1: remove overclaim in the title and correct a punctuation error.
title = unique_paragraph("Non-Nutritional Energy From Propofol")
title.runs[0].text = (
    "Non-Nutritional Energy and the Energy–Outcome Dose–Response in Critically "
    "Ill Adults: A Dual-Database Measurement-Error Study"
)
for run in title.runs[1:]:
    run.text = ""
bias_paragraph = unique_paragraph("The nominal and corrected supply ratios were correlated")
replace_in_paragraph(
    bias_paragraph,
    "(0.048. Limits -0.101 to 0.198)",
    "(0.048; limits -0.101 to 0.198)",
)

# Reviewer 2: moderate unsupported phenotype language and distinction between
# absence of a trend and demonstrated temporal stability.
temporal_heading = unique_paragraph("Temporal stability and hierarchical variation")
replace_in_paragraph(
    temporal_heading,
    "Temporal stability and hierarchical variation",
    "Temporal pattern and hierarchical variation",
)
temporal_result = unique_paragraph(
    "NNC share was not explained by a simple secular trend"
)
replace_in_paragraph(
    temporal_result,
    "NNC share was not explained by a simple secular trend within the deidentified MIMIC-IV year index",
    "NNC share showed no clear monotonic trend across the deidentified MIMIC-IV year index",
)
phenotype_paragraph = unique_paragraph(
    "These subgroups define four distinct exposure phenotypes"
)
replace_in_paragraph(
    phenotype_paragraph,
    "These subgroups define four distinct exposure phenotypes.",
    "These subgroups illustrate four descriptive exposure patterns.",
)
replace_in_paragraph(
    phenotype_paragraph,
    "The phenotypes imply that a single dose-adjustment rule",
    "These patterns imply that a single dose-adjustment rule",
)
continuous_paragraph = unique_paragraph(
    "Absolute-agreement ICC, Bland–Altman bias, and calibration"
)
replace_in_paragraph(
    continuous_paragraph,
    "whether the exposure variable itself is valid for dose–response modeling",
    "whether the continuous exposure ranking is accurately represented",
)
hierarchy_paragraph = unique_paragraph(
    "NNC share clustered within care units and hospitals"
)
replace_in_paragraph(
    hierarchy_paragraph,
    "Temporal stability in MIMIC-IV argues against a simple calendar-year explanation for the exposure distribution",
    "The absence of a monotonic temporal trend in MIMIC-IV provides no support for a simple calendar-year explanation of the exposure distribution",
)

# Reviewer 3: repair grammatical fragments, remove rhetorical wording, and
# restore the logical order of Discussion paragraphs.
strengths = unique_paragraph("The study has several strengths")
strengths.runs[0].text = (
    "The study has several strengths. It uses two large critical-care databases "
    "with complementary measurement depth, develops a component-level auditable "
    "energy algorithm, evaluates continuous and categorical error, quantifies "
    "differential error through EN–NNC coupling, uses nine sensitivity scenarios "
    "and 50 imputations, and incorporates regression calibration, threshold-triage "
    "modeling, mechanism outcomes, E-values, negative controls, temporal analyses, "
    "and hierarchical diagnostics."
)
for run in strengths.runs[1:]:
    run.text = ""

conclusion_first = unique_paragraph(
    "Non-nutritional energy is a real, quantifiable"
)
replace_in_paragraph(
    conclusion_first,
    "Non-nutritional energy is a real, quantifiable, and structurally patterned part",
    "Non-nutritional energy is a quantifiable and structurally patterned component",
)

position_guidelines = unique_paragraph(
    "Contemporary ICU nutrition guidelines support early EN"
)
position_components = unique_paragraph(
    "The component-specific evidence is also plausible"
)
clinical_heading = unique_paragraph("Clinical and research implications")

# Move the two literature-positioning paragraphs from after Limitations to the
# start of the clinical/research discussion.
parent = position_guidelines._p.getparent()
parent.remove(position_guidelines._p)
parent.remove(position_components._p)
clinical_heading._p.addprevious(position_guidelines._p)
clinical_heading._p.addprevious(position_components._p)
new_heading = position_guidelines.insert_paragraph_before(
    "Position within current evidence", style=clinical_heading.style
)

document.save(OUTPUT)
print(OUTPUT)
