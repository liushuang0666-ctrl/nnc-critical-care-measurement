from __future__ import annotations

import shutil
from pathlib import Path

from docx import Document


ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "非营养性热卡_双库分析报告_V10.docx"
OUTPUT = ROOT / "非营养性热卡_双库分析报告_V11.docx"

legends = [
    "Cohort construction profile in MIMIC-IV and eICU-CRD. Each horizontal bar shows the number of ICU stays remaining after each sequential eligibility or exclusion step. Databases are displayed in separate panels, and numeric labels report exact counts. The final bar represents the analytic cohort used for all primary analyses.",
    "Distribution of non-nutritional calories as a proportion of corrected energy. Violin outlines represent the full density, boxplots show the median and interquartile range, and semi-transparent points represent individual ICU stays. The dashed horizontal line marks the 15% reference threshold. NNC share was calculated as NNC divided by corrected energy.",
    "Component contribution per 100 kcal of corrected energy. Stacked horizontal bars show the mean contribution of propofol, dextrose-containing fluids, and citrate to corrected energy in each database. Segment fills identify the three NNC components, and numeric labels report the contribution in kcal per 100 kcal of corrected energy.",
    "Continuous agreement between nominal and corrected energy supply ratios. The upper panels plot nominal against corrected supply ratio, with the dashed diagonal representing perfect agreement. The lower panels are Bland-Altman displays of corrected minus nominal ratio against their mean, with zero difference shown by the horizontal reference line. Each point represents one ICU stay; facets identify the database.",
    "Upward reclassification by distance from the nearest feeding threshold. The horizontal axis groups patients by absolute distance of the nominal supply ratio from either 80% or 110%: 0-2.5, 2.5-5, 5-10, 10-20, or at least 20 percentage points. Lines and filled areas show the proportion reclassified after NNC correction, and points mark the group estimates. Databases are shown in separate panels.",
    "Confusion matrices comparing nominal and corrected feeding categories. Rows represent the nominal classification and columns represent the corrected reference classification: underfed (<80%), adequate (80%-110%), or overfed (>110%). Tile fill intensity represents the number of ICU stays, and each tile label reports the exact count. Separate panels correspond to MIMIC-IV and eICU-CRD.",
    "Adjusted mortality splines using nominal and corrected energy supply ratios. Lines show predicted in-hospital mortality from four-knot restricted cubic spline logistic models. The nominal and corrected exposure models use the same covariates within each database. Separate panels display MIMIC-IV and eICU-CRD. Color identifies the exposure definition; the y axis is predicted mortality probability.",
    "Pointwise bootstrap uncertainty bands for mortality splines. Solid lines show the fitted predicted mortality curve for nominal and corrected energy supply ratio. Shaded bands show the 2.5th and 97.5th percentiles from 300 bootstrap resamples within each database. Separate panels display MIMIC-IV and eICU-CRD; color identifies the exposure model and shaded ribbons represent sampling uncertainty.",
    "Between-hospital variation in median NNC share in eICU-CRD. Each bubble represents one hospital, ordered from lowest to highest median NNC share. Bubble size is proportional to the number of included patients, and bubble fill represents hospital mortality. The dashed horizontal line marks a 15% NNC share. Axes show median NNC share and the ordered hospital rank.",
    "Temporal stability of NNC share and reclassification. For MIMIC-IV, the left panel shows median NNC share across the deidentified year index and the right panel shows the proportion reclassified. For eICU-CRD, the lower area panel shows median NNC share across available calendar years. Filled areas and lines represent annual estimates; the x axis uses the database-specific period scale.",
    "Mechanistic outcomes associated with a 10-percentage-point higher NNC share. The upper panel uses diverging bars to show log odds ratios for binary outcomes, with positive values indicating higher odds. The lower panel uses points and horizontal error bars for continuous outcomes; point size is inversely related to confidence-interval width. Cohort is identified by fill, and the vertical reference line marks no association.",
    "Sensitivity of the spline minimum across analysis scenarios. The x axis shows the shift in the minimum-risk supply ratio after correction, in percentage points. Horizontal lines show bootstrap 95% confidence intervals. Bubble size represents the number of successful bootstrap runs, and fill identifies estimates whose intervals were entirely positive, entirely negative, or crossed zero. The vertical line marks zero shift.",
    "Nominal, corrected, and regression-calibrated mortality associations. Dumbbell bars compare odds ratios per 0.10 higher supply ratio for the nominal, corrected, and regression-calibrated estimators within each database. Points connected by the horizontal segment represent the three estimates; separate facets identify the cohort. The dashed vertical line marks an odds ratio of 0.0.",
]

# Correct the final reference value without using a dashed character.
legends[-1] = legends[-1].replace("an odds ratio of 0.0.", "an odds ratio of 1.0.")

shutil.copy2(SOURCE, OUTPUT)
document = Document(OUTPUT)
caption_paragraphs = [
    paragraph
    for paragraph in document.paragraphs
    if paragraph.text.startswith("Figure ")
]
if len(caption_paragraphs) != len(legends):
    raise ValueError(
        f"Expected {len(legends)} figure captions, found {len(caption_paragraphs)}"
    )

for index, (paragraph, legend) in enumerate(zip(caption_paragraphs, legends), 1):
    runs = paragraph.runs
    if len(runs) < 2:
        raise ValueError(f"Captioned paragraph {index} has fewer than two runs")
    runs[0].text = f"Figure {index}"
    runs[-1].text = ". " + legend
    for run in runs[1:-1]:
        run.text = ""

document.save(OUTPUT)
print(OUTPUT)
