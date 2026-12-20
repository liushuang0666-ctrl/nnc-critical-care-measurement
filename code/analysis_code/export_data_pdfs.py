from __future__ import annotations

import hashlib
import json
import math
import shutil
from datetime import date
from pathlib import Path

import pandas as pd
from pypdf import PdfReader
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT
from reportlab.lib.pagesizes import A3, A4, landscape
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (
    BaseDocTemplate,
    Frame,
    LongTable,
    PageBreak,
    PageTemplate,
    Paragraph,
    Spacer,
    Table,
    TableStyle,
)


ROOT = Path(__file__).resolve().parents[1]
WORK = ROOT / "work"
TABLES = ROOT / "tables"
RESULTS = ROOT / "results"
FIGDATA = ROOT / "figure_source_data_v10"
OUT = ROOT / "数据复核包"
CSV_OUT = OUT / "CSV源数据"
PACKAGE_FIGS = OUT / "figures_v10_r"
OUT.mkdir(exist_ok=True)
CSV_OUT.mkdir(exist_ok=True)
PACKAGE_FIGS.mkdir(exist_ok=True)

FONT_BODY = "MicrosoftYaHei"
FONT_HEAD = "SimHei"
FONT_NUM = "TimesNewRoman"
pdfmetrics.registerFont(
    TTFont(FONT_BODY, r"C:\Windows\Fonts\msyh.ttc", subfontIndex=0)
)
pdfmetrics.registerFont(TTFont(FONT_HEAD, r"C:\Windows\Fonts\simhei.ttf"))
pdfmetrics.registerFont(TTFont(FONT_NUM, r"C:\Windows\Fonts\times.ttf"))
pdfmetrics.registerFontFamily(
    FONT_BODY,
    normal=FONT_BODY,
    bold=FONT_HEAD,
    italic=FONT_BODY,
    boldItalic=FONT_HEAD,
)

NAVY = colors.HexColor("#603341")
TEAL = colors.HexColor("#679EA1")
CREAM = colors.HexColor("#EFE2C6")
SAGE = colors.HexColor("#E1E3DE")
GREYTXT = colors.HexColor("#333333")


class NumberedDocTemplate(BaseDocTemplate):
    def __init__(self, filename, **kwargs):
        super().__init__(filename, **kwargs)
        frame = Frame(
            self.leftMargin,
            self.bottomMargin,
            self.width,
            self.height,
            id="normal",
        )
        self.addPageTemplates(
            [
                PageTemplate(
                    id="main",
                    frames=frame,
                    onPage=self._header_footer,
                )
            ]
        )

    def _header_footer(self, canvas, doc):
        canvas.saveState()
        canvas.setStrokeColor(colors.HexColor("#C9D6E2"))
        canvas.setLineWidth(0.35)
        y = doc.pagesize[1] - 11 * mm
        canvas.line(doc.leftMargin, y, doc.pagesize[0] - doc.rightMargin, y)
        canvas.setFont(FONT_BODY, 7)
        canvas.setFillColor(GREYTXT)
        canvas.drawString(doc.leftMargin, y + 2.2 * mm, self.title)
        canvas.drawRightString(
            doc.pagesize[0] - doc.rightMargin,
            y + 2.2 * mm,
            f"第 {doc.page} 页",
        )
        canvas.restoreState()


def make_styles(font_size=8):
    return {
        "title": ParagraphStyle(
            "title",
            fontName=FONT_HEAD,
            fontSize=18,
            leading=23,
            textColor=NAVY,
            alignment=TA_CENTER,
            spaceAfter=8,
        ),
        "subtitle": ParagraphStyle(
            "subtitle",
            fontName=FONT_BODY,
            fontSize=9,
            leading=13,
            textColor=GREYTXT,
            alignment=TA_CENTER,
            spaceAfter=12,
        ),
        "h1": ParagraphStyle(
            "h1",
            fontName=FONT_HEAD,
            fontSize=12,
            leading=16,
            textColor=NAVY,
            spaceBefore=10,
            spaceAfter=5,
            keepWithNext=1,
        ),
        "h2": ParagraphStyle(
            "h2",
            fontName=FONT_HEAD,
            fontSize=9.5,
            leading=13,
            textColor=colors.black,
            spaceBefore=7,
            spaceAfter=3,
            keepWithNext=1,
        ),
        "body": ParagraphStyle(
            "body",
            fontName=FONT_BODY,
            fontSize=font_size,
            leading=font_size + 3,
            textColor=GREYTXT,
            alignment=TA_LEFT,
            spaceAfter=4,
        ),
        "note": ParagraphStyle(
            "note",
            fontName=FONT_BODY,
            fontSize=max(font_size - 0.5, 6),
            leading=max(font_size + 1.5, 8),
            textColor=GREYTXT,
            spaceAfter=4,
        ),
    }


def header_paragraph(text: str, width: float, font_size: float) -> Paragraph:
    return Paragraph(
        str(text),
        ParagraphStyle(
            f"hdr_{abs(hash(text))}",
            fontName=FONT_BODY,
            fontSize=font_size,
            leading=font_size + 1.2,
            textColor=colors.white,
            alignment=TA_CENTER,
            wordWrap="CJK",
        ),
    )


def dataframe_flowables(
    df: pd.DataFrame,
    available_width: float,
    font_size: float | None = None,
    max_rows: int | None = None,
) -> list:
    if max_rows is not None:
        df = df.head(max_rows)
    ncols = max(len(df.columns), 1)
    if font_size is None:
        if ncols <= 6:
            font_size = 7.2
        elif ncols <= 12:
            font_size = 6.2
        elif ncols <= 25:
            font_size = 4.9
        elif ncols <= 35:
            font_size = 4.4
        else:
            font_size = 3.9
    col_width = available_width / ncols
    sample = df.head(200).fillna("").astype(str)
    wrap_cells = (
        ncols <= 12
        and not sample.empty
        and max((len(value) for value in sample.to_numpy().ravel()), default=0) > 24
    )
    headers = [
        header_paragraph(col, col_width, max(font_size - 0.3, 3.5))
        for col in df.columns
    ]
    data = [headers]
    for row in df.itertuples(index=False, name=None):
        values = ["" if value is None else str(value) for value in row]
        if wrap_cells:
            data.append(
                [
                    Paragraph(
                        value,
                        ParagraphStyle(
                            f"cell_{abs(hash(value))}",
                            fontName=FONT_BODY,
                            fontSize=font_size,
                            leading=font_size + 1.2,
                            textColor=GREYTXT,
                            alignment=TA_LEFT,
                            wordWrap="CJK",
                        ),
                    )
                    for value in values
                ]
            )
        else:
            data.append(values)
    table = LongTable(
        data,
        colWidths=[col_width] * ncols,
        repeatRows=1,
        splitByRow=1,
        hAlign="LEFT",
    )
    style = [
        ("BACKGROUND", (0, 0), (-1, 0), NAVY),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("FONTNAME", (0, 1), (-1, -1), FONT_NUM),
        ("FONTSIZE", (0, 1), (-1, -1), font_size),
        ("LEADING", (0, 1), (-1, -1), font_size + 0.8),
        ("LEFT", (0, 1), (-1, -1)),
        ("LEFTPADDING", (0, 0), (-1, -1), 1.2),
        ("RIGHTPADDING", (0, 0), (-1, -1), 1.2),
        ("TOPPADDING", (0, 0), (-1, -1), 0.7),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 0.7),
        ("GRID", (0, 0), (-1, -1), 0.18, colors.HexColor("#B7C3CF")),
    ]
    for row_index in range(1, len(data)):
        if row_index % 2 == 0:
            style.append(
                ("BACKGROUND", (0, row_index), (-1, row_index), SAGE)
            )
    table.setStyle(TableStyle(style))
    return [table]


def build_pdf(
    path: Path,
    title: str,
    subtitle: str,
    sections: list[dict],
    pagesize=A3,
    margin_mm: float = 12,
    body_font: float = 8,
) -> None:
    pagesize = landscape(pagesize)
    doc = NumberedDocTemplate(
        str(path),
        pagesize=pagesize,
        leftMargin=margin_mm * mm,
        rightMargin=margin_mm * mm,
        topMargin=16 * mm,
        bottomMargin=13 * mm,
        title=title,
        author="Data verification package",
    )
    doc.title = title
    styles = make_styles(body_font)
    story = [
        Paragraph(title, styles["title"]),
        Paragraph(subtitle, styles["subtitle"]),
    ]
    available_width = pagesize[0] - 2 * margin_mm * mm
    for index, section in enumerate(sections):
        if index:
            story.append(Spacer(1, 4))
        story.append(Paragraph(section["heading"], styles["h1"]))
        if section.get("description"):
            story.append(Paragraph(section["description"], styles["body"]))
        if section.get("note"):
            story.append(Paragraph(section["note"], styles["note"]))
        frame = section.get("dataframe")
        if frame is not None:
            story.extend(
                dataframe_flowables(
                    frame,
                    available_width,
                    font_size=section.get("font_size"),
                    max_rows=section.get("max_rows"),
                )
            )
        for extra in section.get("flowables", []):
            story.append(extra)
    doc.build(story)


def read_str_csv(path: Path) -> pd.DataFrame:
    return pd.read_csv(path, dtype=str, keep_default_na=False)


def write_flat_json_sections() -> list[dict]:
    def flatten(obj, prefix=""):
        rows = []
        if isinstance(obj, dict):
            for key, value in obj.items():
                new_prefix = f"{prefix}.{key}" if prefix else str(key)
                rows.extend(flatten(value, new_prefix))
        elif isinstance(obj, list):
            if not obj:
                rows.append({"key": prefix, "value": "[]"})
            elif all(isinstance(item, dict) for item in obj):
                for i, item in enumerate(obj, 1):
                    child = flatten(item, "")
                    for row in child:
                        row["index"] = i
                        rows.append(row)
            else:
                rows.append(
                    {
                        "key": prefix,
                        "value": json.dumps(obj, ensure_ascii=False),
                    }
                )
        else:
            rows.append({"key": prefix, "value": obj})
        return rows

    sections = []
    for json_path in sorted(RESULTS.glob("*.json")):
        payload = json.loads(json_path.read_text(encoding="utf-8"))
        rows = flatten(payload)
        df = pd.DataFrame(rows)
        if "index" in df.columns:
            first = ["index", "key", "value"]
            df = df[first + [c for c in df.columns if c not in first]]
        sections.append(
            {
                "heading": json_path.name,
                "description": "该文件保存程序输出的嵌套统计结果。下表按路径展开，key表示字段路径，value表示原始值。",
                "dataframe": df,
            }
        )
    return sections


def value_count_rows(frame: pd.DataFrame, total: int) -> list[str]:
    parts = []
    for col in frame.columns:
        missing = frame[col].eq("").sum()
        parts.append(f"{col}: {missing}（{missing / total * 100:.2f}%）")
    return parts


print("Preparing CSV copies and patient-level PDFs...")
for directory in [WORK, TABLES, FIGDATA, RESULTS]:
    for file in directory.glob("*.csv"):
        shutil.copy2(file, CSV_OUT / file.name)
for file in (ROOT / "figures_v10_r").glob("*"):
    shutil.copy2(file, PACKAGE_FIGS / file.name)

mimic = read_str_csv(WORK / "mimic_cohort.csv")
eicu = read_str_csv(WORK / "eicu_cohort.csv")
mflag = read_str_csv(WORK / "mimic_diagnosis_flags.csv")
eflag = read_str_csv(WORK / "eicu_diagnosis_flags.csv")
mmech = read_str_csv(WORK / "mimic_mechanistic_outcomes.csv")
emech = read_str_csv(WORK / "eicu_mechanistic_outcomes.csv")

mimic_up_cols = [
    "subject_id","hadm_id","stay_id","gender","age","weight_kg","height_cm",
    "bmi","ideal_body_weight","target_weight","target_kcal_25","target_kcal_20",
    "target_kcal_30","vent_hours","nutrition_hours","crrt_procedure","ent_ml",
    "pn_ml","ent_kcal","pn_kcal","nominal_kcal"
]
mimic_down_cols = [
    "subject_id","hadm_id","stay_id","prop_kcal","dex_kcal","cit_kcal","nnc_kcal",
    "nnc_included_kcal","corrected_kcal","nnc_share_of_corrected",
    "nnc_share_of_nominal","nominal_supply_ratio","corrected_supply_ratio",
    "nominal_category","corrected_category","hospital_mortality","death_28d",
    "death_90d","days_to_death","icu_los_hours","hospital_los_days",
    "first_careunit","medical_surgical","admission_type","burn_flag",
    "pregnancy_flag","cooling_flag","nominal_kcal_d4","nnc_kcal_d4",
    "corrected_kcal_d4","nominal_supply_ratio_d4","corrected_supply_ratio_d4",
    "high_rate_hours"
]
eicu_up_cols = [
    "patientunitstayid","uniquepid","hospitalid","gender","age_num",
    "admissionweight","admissionheight","bmi","ideal_body_weight","target_weight",
    "target_kcal_25","target_kcal_20","target_kcal_30","vent_hours",
    "nutrition_hours","ent_ml","pn_ml","ent_kcal","pn_kcal","nominal_kcal"
]
eicu_down_cols = [
    "patientunitstayid","uniquepid","hospitalid","propofol","d5","d10","d50",
    "citrate","prop_kcal","dex_kcal","cit_kcal","nnc_kcal","nnc_included_kcal",
    "corrected_kcal","nnc_share_of_corrected","nnc_share_of_nominal",
    "nominal_supply_ratio","corrected_supply_ratio","nominal_category",
    "corrected_category","hospital_mortality","hospitaldischargeoffset",
    "icu_los_hours","unittype","apacheadmissiondx","apachescore",
    "acutephysiologyscore","predictedhospitalmortality","burn_flag",
    "pregnancy_flag","cooling_flag","nominal_kcal_d4","nnc_kcal_d4",
    "corrected_kcal_d4","nominal_supply_ratio_d4","corrected_supply_ratio_d4",
    "high_rate_hours"
]
for frame, cols, name in [
    (mimic, mimic_up_cols, "MIMIC upper"),
    (mimic, mimic_down_cols, "MIMIC lower"),
    (eicu, eicu_up_cols, "eICU upper"),
    (eicu, eicu_down_cols, "eICU lower"),
]:
    missing = [c for c in cols if c not in frame.columns]
    if missing:
        raise ValueError(f"{name} missing columns: {missing}")

build_pdf(
    OUT / "02_MIMIC-IV_患者级暴露与协变量.pdf",
    "MIMIC-IV 患者级分析数据：暴露与协变量（上）",
    f"V10手稿使用；{len(mimic):,}行，{len(mimic_up_cols)}列；所有值按分析CSV原样导出。",
    [{"heading":"MIMIC-IV：人口学、目标热卡、通气与营养供给",
      "description":"每行代表一个首次ICU stay。ID为去标识研究编号，不含直接患者身份信息。",
      "dataframe":mimic[mimic_up_cols]}],
)
build_pdf(
    OUT / "03_MIMIC-IV_患者级暴露与结局.pdf",
    "MIMIC-IV 患者级分析数据：暴露、分类与结局（下）",
    f"V10手稿使用；{len(mimic):,}行，{len(mimic_down_cols)}列。",
    [{"heading":"MIMIC-IV：NNC结构、供给分类、死亡与亚组标志",
      "description":"该表与上表通过subject_id、hadm_id、stay_id逐行对应。",
      "dataframe":mimic[mimic_down_cols]}],
)
build_pdf(
    OUT / "04_eICU-CRD_患者级暴露与协变量.pdf",
    "eICU-CRD 患者级分析数据：暴露与协变量（上）",
    f"V10手稿使用；{len(eicu):,}行，{len(eicu_up_cols)}列；所有值按分析CSV原样导出。",
    [{"heading":"eICU-CRD：人口学、目标热卡、通气与营养供给",
      "description":"每行代表一个首次ICU stay。ID为去标识研究编号。",
      "dataframe":eicu[eicu_up_cols]}],
)
build_pdf(
    OUT / "05_eICU-CRD_患者级暴露与结局.pdf",
    "eICU-CRD 患者级分析数据：暴露、分类与结局（下）",
    f"V10手稿使用；{len(eicu):,}行，{len(eicu_down_cols)}列。",
    [{"heading":"eICU-CRD：NNC结构、供给分类、死亡与严重度",
      "description":"该表与上表通过patientunitstayid逐行对应。",
      "dataframe":eicu[eicu_down_cols]}],
)

print("Building mechanistic and diagnosis PDF...")
build_pdf(
    OUT / "10_机制性结局与诊断标志_患者级数据.pdf",
    "患者级机制性结局、器官功能与诊断标志",
    "用于复核机制性结局、ARDS/神经重症亚组以及DVT/骨折阴性对照。",
    [
        {"heading":"MIMIC-IV 诊断标志","dataframe":mflag},
        {"heading":"eICU-CRD 诊断标志","dataframe":eflag},
        {"heading":"MIMIC-IV 首周机制性实验室结局","dataframe":mmech},
        {"heading":"eICU-CRD 首周机制性实验室结局","dataframe":emech},
    ],
)

print("Building table PDF...")
table_sections = []
for file in sorted(TABLES.glob("*.csv")):
    df = read_str_csv(file)
    table_sections.append(
        {
            "heading": file.name,
            "description": f"数据表：{len(df):,}行，{len(df.columns)}列。",
            "dataframe": df,
        }
    )
build_pdf(
    OUT / "06_全部正文与补充表格.pdf",
    "V10手稿全部表格与复核指标",
    "包括正文统计表、补充表、方法学指标和40篇文献核验表。",
    table_sections,
)

print("Building figure source data PDF...")
figure_meta = {
    "figure1_cohort_flow.csv": "图1 队列筛选流程：每个数据库各阶段样本量。",
    "figure2_nnc_share_distribution.csv": "图2 NNC占修正热卡分布：每行一个患者。",
    "figure2b_component_contribution.csv": "图2b 每100 kcal修正热卡的三成分贡献。",
    "figure11_measurement_error_agreement.csv": "图11 Nominal/corrected散点与Bland-Altman逐患者数据。",
    "figure8_threshold_proximity.csv": "图8 距喂养阈值不同区间的重分类比例。",
    "figure3_confusion_matrices.csv": "图3 名义与修正喂养分类热图单元。",
    "figure4_rcs_nominal_corrected.csv": "图4 限制性立方样条曲线逐点预测数据。",
    "figure12_rcs_bootstrap_bands.csv": "图12 R中300次bootstrap得到的逐点曲线上下界。",
    "figure5_eicu_hospital_nnc_share.csv": "图5 eICU医院层面气泡图数据。",
    "figure9_temporal_stability.csv": "图9 NNC占比与重分类的年度稳定性数据。",
    "figure7_mechanistic_outcomes.csv": "图7 发散条形图/气泡图的机制性结局数据。",
    "figure6_dose_response_sensitivity.csv": "图6 敏感性分析气泡图数据。",
    "figure10_regression_calibration.csv": "图10 回归校准哑铃图数据。",
}
figure_sections = []
for file in sorted(FIGDATA.glob("*.csv")):
    df = read_str_csv(file)
    figure_sections.append(
        {
            "heading": file.name,
            "description": figure_meta.get(file.name, "图件源数据。")
            + f" 共{len(df):,}行、{len(df.columns)}列。",
            "dataframe": df,
        }
    )
build_pdf(
    OUT / "07_全部图表源数据.pdf",
    "V10手稿13幅R图的逐点源数据",
    "每个CSV对应一个R图的输入或计算结果，可直接用于重绘图件和复核。",
    figure_sections,
)

print("Building JSON results PDF...")
build_pdf(
    OUT / "08_全部分析结果JSON.pdf",
    "V10手稿全部分析结果：JSON展开复核表",
    "将results目录中的机器可读结果逐字段展开，便于核对论文正文数值。",
    write_flat_json_sections(),
    body_font=7,
)

print("Building data dictionary PDF...")
definitions = {
    "subject_id": ("MIMIC患者去标识编号","文本","patients/icustays"),
    "hadm_id": ("MIMIC住院去标识编号","文本","admissions/icustays"),
    "stay_id": ("MIMIC ICU stay去标识编号","文本","icustays"),
    "gender": ("性别","类别","patients/patient"),
    "age": ("年龄","岁","patients.anchor_age与ICU年份"),
    "weight_kg": ("ICU入科实际体重","kg","chartevents"),
    "height_cm": ("身高","cm","chartevents"),
    "bmi": ("体重指数","kg/m²","weight_kg / (height_m)²"),
    "ideal_body_weight": ("Devine理想体重","kg","身高与性别"),
    "target_weight": ("目标体重","kg","BMI<30实际体重；BMI≥30理想体重"),
    "target_kcal_25": ("25 kcal/kg日目标","kcal/日","25×target_weight"),
    "target_kcal_20": ("20 kcal/kg敏感性目标","kcal/日","20×target_weight"),
    "target_kcal_30": ("30 kcal/kg敏感性目标","kcal/日","30×target_weight"),
    "vent_hours": ("有创机械通气累计时间","小时","procedureevents/respiratoryCare"),
    "nutrition_hours": ("EN/PN记录跨度","小时","inputevents/intakeOutput"),
    "crrt_procedure": ("CRRT程序标志","0/1","procedureevents"),
    "ent_ml": ("EN累计体积","mL","7日窗口"),
    "pn_ml": ("PN累计体积","mL","7日窗口"),
    "ent_kcal": ("EN累计热卡","kcal","ingredientevents/配方密度"),
    "pn_kcal": ("PN累计热卡","kcal","ingredientevents/配方密度"),
    "nominal_kcal": ("名义热卡","kcal","EN+PN"),
    "prop_kcal": ("丙泊酚热卡","kcal","丙泊酚体积×1.1 kcal/mL"),
    "dex_kcal": ("含糖液体热卡","kcal","葡萄糖克数×3.4 kcal/g"),
    "cit_kcal": ("枸橼酸热卡","kcal","枸橼酸mmol×0.59 kcal/mmol"),
    "nnc_kcal": ("非营养性热卡","kcal","propofol+dextrose+citrate"),
    "nnc_included_kcal": ("进入修正总热卡的NNC","kcal","同nnc_kcal"),
    "corrected_kcal": ("修正总热卡","kcal","nominal_kcal+nnc_kcal"),
    "nnc_share_of_corrected": ("NNC占修正热卡比例","比例","nnc_kcal/corrected_kcal"),
    "nnc_share_of_nominal": ("NNC相对于名义热卡的比例","比例","nnc_kcal/nominal_kcal"),
    "nominal_supply_ratio": ("名义供给比","比例","7日名义热卡/(日目标×7)"),
    "corrected_supply_ratio": ("修正供给比","比例","7日修正热卡/(日目标×7)"),
    "nominal_category": ("名义喂养分类","类别","<80%不足；80–110%达标；>110%过度"),
    "corrected_category": ("修正喂养分类","类别","<80%不足；80–110%达标；>110%过度"),
    "hospital_mortality": ("院内全因死亡","0/1","admissions/eICU discharge status"),
    "death_28d": ("28天死亡","0/1","MIMIC dod/discharge"),
    "death_90d": ("90天死亡","0/1","MIMIC dod/discharge"),
    "high_rate_hours": ("丙泊酚≥10 mL/h累计时长","小时","输入事件/输注速率"),
    "patientunitstayid": ("eICU ICU stay去标识编号","文本","patient"),
    "uniquepid": ("eICU患者去标识编号","文本","patient"),
    "hospitalid": ("eICU医院编号","文本","patient"),
    "age_num": ("eICU年龄","岁","patient.age转换"),
    "admissionweight": ("eICU入科体重","kg","patient"),
    "admissionheight": ("eICU入科身高","cm","patient"),
    "apachescore": ("APACHE IV评分","分","apachePatientResult"),
    "acutephysiologyscore": ("急性生理评分","分","apachePatientResult"),
    "predictedhospitalmortality": ("APACHE预测院内死亡概率","比例","apachePatientResult"),
    "hospitaldischargeoffset": ("出院偏移时间","分钟","patient"),
    "icu_los_hours": ("ICU住院时长","小时","icustays/eICU unitdischargeoffset"),
    "ards_flag": ("ARDS诊断标志","0/1","diagnoses_icd/diagnosis"),
    "neurocritical_flag": ("神经重症诊断标志","0/1","诊断编码与诊断路径"),
    "dvt_flag": ("DVT诊断标志","0/1","阴性对照结局"),
    "fracture_flag": ("骨折诊断标志","0/1","阴性对照结局"),
    "hyperglycemia_days": ("首周血糖>180 mg/dL的天数","天","labevents/lab"),
    "glucose_observed_days": ("有血糖记录的天数","天","labevents/lab"),
    "hyperglycemia_day_fraction": ("高血糖天数比例","比例","hyperglycemia_days/glucose_observed_days"),
    "hypertriglyceridemia_400": ("甘油三酯>400 mg/dL","0/1","labevents/lab"),
    "liver_enzyme_3uln": ("ALT或AST≥3倍ULN","0/1","labevents/lab"),
    "pco2_max": ("首周最高PaCO₂","mmHg","labevents/lab"),
    "modified_sofa_lab": ("三器官实验室改良SOFA","分","血小板、胆红素、肌酐"),
}
all_variables = sorted(
    set(mimic.columns)
    | set(eicu.columns)
    | set(mflag.columns)
    | set(eflag.columns)
    | set(mmech.columns)
    | set(emech.columns)
)
dictionary_rows = []
for var in all_variables:
    label, unit, source = definitions.get(
        var, (var, "按原始CSV", "analysis-ready cohort")
    )
    dictionary_rows.append(
        {"variable": var, "definition": label, "unit_or_value": unit, "source_or_formula": source}
    )
dictionary = pd.DataFrame(dictionary_rows)
figure_dictionary = pd.DataFrame(
    [
        {"figure_file": k, "source_definition": v}
        for k, v in figure_meta.items()
    ]
)
build_pdf(
    OUT / "09_字段字典与变量说明.pdf",
    "V10手稿字段字典、单位与图表数据映射",
    "定义患者级队列、诊断标志、机制性结局和13幅R图源数据。",
    [
        {
            "heading":"患者级变量字段字典",
            "description":"未特别列出的字段均保留原始分析表列名和数值。",
            "dataframe":dictionary,
        },
        {
            "heading":"R图源数据文件映射",
            "description":"CSV位于CSV源数据目录；图件位于figures_v10_r目录。",
            "dataframe":figure_dictionary,
        },
    ],
)

print("Building package index PDF...")
pdf_files = sorted(OUT.glob("*.pdf"))
index_rows = []
for pdf in pdf_files:
    reader = PdfReader(str(pdf))
    digest = hashlib.sha256(pdf.read_bytes()).hexdigest()
    index_rows.append(
        {
            "file": pdf.name,
            "pages": len(reader.pages),
            "bytes": pdf.stat().st_size,
            "sha256": digest,
        }
    )
index_df = pd.DataFrame(index_rows)
summary_sections = [
    {
        "heading":"复核包用途",
        "description":"本复核包覆盖V10手稿使用的患者级分析数据、表格、13幅R图源数据、JSON结果和字段字典。患者级数据按变量主题拆分为上下两份，并保持完整行数。",
    },
    {
        "heading":"核心样本量与文件覆盖",
        "description":f"MIMIC-IV {len(mimic):,}行；eICU-CRD {len(eicu):,}行；机制性结局 {len(mmech):,}与{len(emech):,}行；正文及补充表 {len(table_sections)}个CSV；R图源数据 {len(figure_sections)}个CSV；核对文献 {len(read_str_csv(TABLES/'reference_verification_40.csv'))}篇。",
    },
    {
        "heading":"校验说明",
        "description":"每个PDF已重新打开并统计页数；CSV源文件与V10绘图脚本生成的R源数据一一对应。sha256用于检查交付后文件是否被更改。",
        "dataframe":index_df,
        "font_size":6.5,
    },
    {
        "heading":"CSV与图件目录",
        "description":"CSV源数据目录保留患者级队列、表格和13幅图源CSV；figures_v10_r目录保留600 dpi PNG与矢量PDF。",
    },
]
build_pdf(
    OUT / "01_数据复核总报告.pdf",
    "非营养性热卡双库分析 V10 数据复核总报告",
    f"生成日期：{date.today().isoformat()}；对应手稿：非营养性热卡_双库分析报告_V10.docx",
    summary_sections,
    pagesize=A3,
    body_font=8,
)

print("PDF package complete:", OUT)
for pdf in sorted(OUT.glob("*.pdf")):
    print(pdf.name, len(PdfReader(str(pdf)).pages), pdf.stat().st_size)
