from __future__ import annotations

import json
from pathlib import Path

import pandas as pd
from PIL import Image


ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "results"
TABLES = ROOT / "tables"
FIGURES = ROOT / "figures"

summary = json.loads(
    (RESULTS / "analysis_summary.json").read_text(encoding="utf-8")
)
advanced = json.loads(
    (RESULTS / "advanced_summary.json").read_text(encoding="utf-8")
)
mice = json.loads(
    (RESULTS / "mice50_summary.json").read_text(encoding="utf-8")
)
h1 = summary["nnc"]
h2 = summary["reclassification"]
h3 = summary["h3"]
h4 = summary["h4"]
mechanistic = pd.DataFrame(advanced["mechanistic"])
sensitivity = pd.DataFrame(advanced["dose_response_sensitivity"])
evalues = advanced["evalues_negative_controls"]


def pct(value: float, digits: int = 1) -> str:
    return f"{100 * value:.{digits}f}%"


def p(text: str, style: str = "Normal") -> dict:
    return {"type": "paragraph", "text": text, "styleId": style}


def heading(text: str, level: int = 1) -> dict:
    return {
        "type": "paragraph",
        "text": text,
        "styleId": "Heading1" if level == 1 else "Heading2",
    }


def table(rows: list[list[str]]) -> dict:
    converted = [rows[0]]
    for row in rows[1:]:
        converted.append(
            [
                [
                    {
                        "type": "paragraph",
                        "styleId": "TableBody",
                        "text": str(cell),
                    }
                ]
                for cell in row
            ]
        )
    return {
        "type": "table",
        "headerRows": 1,
        "headerStyle": "TableHeader",
        "rows": converted,
        "borders": "three-line",
        "alignment": "center",
        "vAlign": "center",
        "padding": "3pt",
        "layout": "autofit",
    }


def caption(caption_id: str, text: str) -> dict:
    return {"type": "caption", "captionId": caption_id, "text": text}


def image(name: str, width_cm: float = 14.8) -> dict:
    path = FIGURES / name
    with Image.open(path) as img:
        w, h = img.size
    return {
        "type": "image",
        "src": str(path),
        "width": f"{width_cm:.2f}cm",
        "height": f"{width_cm * h / w:.2f}cm",
        "styleId": "FigureImage",
    }


blocks: list[dict] = []
blocks.append(
    p(
        "非营养性能量来源对重症患者能量供给评估的系统性错分\n及能量—结局剂量反应关系的重构",
        "Title",
    )
)
blocks.append(
    p(
        "阶段研究报告｜MIMIC-IV v3.1、eICU-CRD v2.0｜2026-12-20",
        "Subtitle",
    )
)

blocks.append(heading("研究结论摘要"))
blocks.append(
    p(
        "双库分析将丙泊酚、含糖液体和CRRT枸橼酸统一定义为非营养性热卡（NNC），并按“测量规模—分类错分—结构耦合—剂量反应—机制与特异性”的顺序形成闭合证据链。现有结果支持NNC必须被测量和报告，但不支持据此自动调整EN处方或宣称修正暴露已改变死亡风险。"
    )
)
blocks.append(
    p(
        f"MIMIC-IV纳入{summary['cohort_n']['MIMIC-IV']:,}例、eICU-CRD纳入{summary['cohort_n']['eICU-CRD']:,}例。MIMIC中NNC占修正热卡中位{pct(h1['MIMIC-IV']['share_corrected_median'])}（IQR {pct(h1['MIMIC-IV']['share_corrected_q1'])}–{pct(h1['MIMIC-IV']['share_corrected_q3'])}），eICU为{pct(h1['eICU-CRD']['share_corrected_median'])}（IQR {pct(h1['eICU-CRD']['share_corrected_q1'])}–{pct(h1['eICU-CRD']['share_corrected_q3'])}）。",
        "ListBullet",
    )
)
blocks.append(
    p(
        f"名义口径相对修正口径的跨类别重分类仅{pct(h2['MIMIC-IV']['reclassified_pct'])}和{pct(h2['eICU-CRD']['reclassified_pct'])}，且全部为向上重分类；κ分别为{h2['MIMIC-IV']['kappa_3cat']:.3f}和{h2['eICU-CRD']['kappa_3cat']:.3f}。误差真实存在，但其分类后果小于方案预设的25%强效应规模。",
        "ListBullet",
    )
)
blocks.append(
    p(
        f"NNC占比与EN供给量呈负相关：MIMIC ρ={h3['MIMIC-IV']['spearman_rho']:.3f}，eICU ρ={h3['eICU-CRD']['spearman_rho']:.3f}。EN供给不足者承担更高的NNC占比和更大的测量误差。",
        "ListBullet",
    )
)
blocks.append(
    p(
        f"50重插补后MIMIC最低风险点平均移动{mice['mean_shift_points']:.1f}个百分点（插补间SD {mice['sd_shift_points']:.1f}），但主模型和多数敏感性分析bootstrap区间跨零，eICU方向和边界不稳定，不能将最低点解释为临床最佳供能点。",
        "ListBullet",
    )
)
blocks.append(
    p(
        "MIMIC中甘油三酯>400 mg/dL、肝酶>3×ULN、PaCO₂和改良SOFA随NNC小幅升高，支持机制合理性；但效应量小、死亡关联E-value低，eICU阴性对照显著反向，因果解释仍弱。",
        "ListBullet",
    )
)

blocks.append(heading("一、数据可行性与分析队列"))
blocks.append(
    p(
        "MIMIC-IV作为主分析库，提供营养配方、丙泊酚mg/mL单位、CRRT、实验室及完整住院死亡信息；eICU-CRD作为多中心复现库，能捕捉不同医院记录实践，但D5W、枸橼酸和部分TPN严重漏记。两库均限定为成人首次ICU、ICU stay≥48 h、有创机械通气≥48 h、EN或PN≥24 h且有体重记录，并排除烧伤、妊娠与低温/目标温度管理。"
    )
)
blocks.append(
    p(
        "主分析窗口为ICU入科后前7日累计热卡；另构建第4天landmark热卡。MIMIC有3,796例完成主分析，eICU有429例；eICU样本偏小反映的是营养与输液记录的交叉可行性，而不是机械通气人群本身不足。"
    )
)
blocks.append(caption("Table", "三个分析数据库的数据角色、样本规模与主要用途"))
blocks.append(
    table(
        [
            ["数据源", "分析角色", "主分析样本", "主要用途"],
            [
                "MIMIC-IV v3.1",
                "主分析库",
                f"{summary['cohort_n']['MIMIC-IV']:,}例",
                "NNC量化、分类错分、死亡曲线、机制指标、E-value与阴性对照",
            ],
            [
                "eICU-CRD v2.0",
                "多中心复现库",
                f"{summary['cohort_n']['eICU-CRD']:,}例",
                "NNC与错分复现、医院异质性、聚类稳健死亡模型与记录质量检验",
            ],
            [
                "双库联合",
                "一致性评价",
                "4,225例",
                "比较方向是否一致、效应是否被单一数据库结构或记录实践驱动",
            ],
        ]
    )
)
blocks.append(image("figure1_cohort_flow.png", 14.5))
blocks.append(caption("Figure", "双库队列筛选流程与各阶段样本量"))

blocks.append(heading("二、暴露定义与测量架构"))
blocks.append(
    p(
        "名义热卡定义为EN与PN热卡之和；NNC包括丙泊酚、单纯含糖液体和CRRT枸橼酸；修正热卡定义为名义热卡+NNC。丙泊酚按1%制剂10 mg/mL、1.1 kcal/mL换算，含糖液体按葡萄糖克数×3.4 kcal/g，枸橼酸按136 mmol/L×0.59 kcal/mmol。"
    )
)
blocks.append(
    p(
        "目标热卡为25 kcal/kg/日；BMI<30采用实际体重，BMI≥30采用Devine理想体重。供给比=7日累计热卡/（目标热卡×7），<80%为不足、80%–110%为达标、>110%为过度喂养。名义与修正口径分别分类，差异用于评价测量误差。"
    )
)

blocks.append(heading("三、MIMIC-IV：非营养性热卡规模与结构"))
blocks.append(
    p(
        f"MIMIC中NNC占修正热卡的中位比例为{pct(h1['MIMIC-IV']['share_corrected_median'])}，{pct(h1['MIMIC-IV']['share_ge_15pct'])}患者达到15%、{pct(h1['MIMIC-IV']['share_ge_20pct'])}达到20%。丙泊酚和葡萄糖液体使用比例分别为{pct(h1['MIMIC-IV']['any_propofol'])}和{pct(h1['MIMIC-IV']['any_dextrose'])}，枸橼酸集中于CRRT患者。"
    )
)
blocks.append(
    p(
        "按每100 kcal修正热卡计算，丙泊酚、葡萄糖液体和枸橼酸平均分别贡献18.3、14.7和3.9 kcal。NNC不是边缘性记录误差，而是同时来自镇静、维持输液和抗凝三个治疗过程的结构性暴露。"
    )
)
blocks.append(image("figure2_nnc_share_distribution.png", 14.8))
blocks.append(caption("Figure", "MIMIC-IV与eICU-CRD中NNC占修正热卡比例的分布"))

blocks.append(heading("四、分类错分、EN-NNC耦合与剂量反应"))
blocks.append(heading("4.1 喂养分类错分", 2))
blocks.append(
    p(
        f"MIMIC共{h2['MIMIC-IV']['off_diagonal_n']}例发生跨类别重分类，eICU共{h2['eICU-CRD']['off_diagonal_n']}例；重分类比例分别为{pct(h2['MIMIC-IV']['reclassified_pct'])}和{pct(h2['eICU-CRD']['reclassified_pct'])}。所有重分类均由名义类别向更高类别移动，特异度均为1.000，说明NNC不会把真正的过度喂养误判为较低类别，主要影响80%/110%阈值附近患者。"
    )
)
blocks.append(caption("Table", "MIMIC-IV与eICU-CRD的NNC规模、阈值比例及分类错分指标"))
blocks.append(
    table(
        [
            ["队列", "NNC/修正热卡", "≥15%", "≥20%", "重分类", "κ", "过度喂养敏感度"],
            [
                "MIMIC-IV",
                f"{pct(h1['MIMIC-IV']['share_corrected_median'])}（{pct(h1['MIMIC-IV']['share_corrected_q1'])}–{pct(h1['MIMIC-IV']['share_corrected_q3'])}）",
                pct(h1["MIMIC-IV"]["share_ge_15pct"]),
                pct(h1["MIMIC-IV"]["share_ge_20pct"]),
                pct(h2["MIMIC-IV"]["reclassified_pct"]),
                f"{h2['MIMIC-IV']['kappa_3cat']:.3f}",
                f"{h2['MIMIC-IV']['overfed_sensitivity']:.3f}",
            ],
            [
                "eICU-CRD",
                f"{pct(h1['eICU-CRD']['share_corrected_median'])}（{pct(h1['eICU-CRD']['share_corrected_q1'])}–{pct(h1['eICU-CRD']['share_corrected_q3'])}）",
                pct(h1["eICU-CRD"]["share_ge_15pct"]),
                pct(h1["eICU-CRD"]["share_ge_20pct"]),
                pct(h2["eICU-CRD"]["reclassified_pct"]),
                f"{h2['eICU-CRD']['kappa_3cat']:.3f}",
                f"{h2['eICU-CRD']['overfed_sensitivity']:.3f}",
            ],
        ]
    )
)
blocks.append(image("figure3_confusion_matrices.png", 14.0))
blocks.append(caption("Figure", "名义分类相对修正分类的3×3混淆矩阵"))

blocks.append(heading("4.2 EN-NNC结构耦合", 2))
blocks.append(
    p(
        f"EN热卡越低，NNC占修正热卡比例越高。MIMIC的Spearman ρ={h3['MIMIC-IV']['spearman_rho']:.3f}，约五成变异可由秩相关解释；eICU ρ={h3['eICU-CRD']['spearman_rho']:.3f}，方向一致但幅度较弱。分位回归显示MIMIC中每增加1,000 kcal EN，NNC占比在中位数处下降约{abs(h3['MIMIC-IV']['quantile_regression']['0.5']['beta_per_1000_kcal']):.3f}（约7.7个百分点）。这一结构意味着低EN组同时承受更严重的暴露误差。"
    )
)

blocks.append(heading("4.3 死亡剂量反应", 2))
blocks.append(
    p(
        f"4节点限制性立方样条显示，MIMIC最低风险点由名义供给比{h4['MIMIC-IV']['nominal']['minimum_supply_ratio']:.3f}移动至修正后的{h4['MIMIC-IV']['corrected']['minimum_supply_ratio']:.3f}，相差{h4['MIMIC-IV']['minimum_shift_points']:.1f}个百分点，但bootstrap 95%区间为{h4['MIMIC-IV']['minimum_shift_ci_low']:.1f}至{h4['MIMIC-IV']['minimum_shift_ci_high']:.1f}。eICU点估计为{h4['eICU-CRD']['minimum_shift_points']:.1f}个百分点，且名义模型最低点位于网格边界。"
    )
)
blocks.append(image("figure4_rcs_nominal_corrected.png", 14.8))
blocks.append(caption("Figure", "名义与修正供给比的调整后院内死亡样条曲线"))

blocks.append(heading("五、eICU-CRD：多中心复现与记录边界"))
blocks.append(
    p(
        "eICU中NNC中位占比仅4.4%，D5W使用识别率3.9%，枸橼酸未能可靠识别。医院层面NNC占比从接近0到超过60%，但同一中心内样本量、记录模板和单位转换差异可与真实治疗实践混在一起，不能直接解释为处方异质性。"
    )
)
blocks.append(
    p(
        "eICU死亡模型未观察到NNC三分位关联，但最高NNC三分位的DVT与骨折风险显著降低。阴性对照本应接近零，这一反向结果提示eICU的选择、记录或生存偏倚很强，也解释了为何eICU的NNC规模与曲线位移不能作为高质量外部验证。"
    )
)

blocks.append(heading("六、机制性结局、E-value与特异性检验"))
blocks.append(
    p(
        "每增加10个百分点NNC，MIMIC甘油三酯>400 mg/dL的OR为1.084（1.022–1.149），ALT/AST>3×ULN的OR为1.074（1.042–1.106），最高PaCO₂升高0.196 mmHg（0.012–0.381），三器官实验室改良SOFA升高0.055分（0.035–0.075）。效应量均较小，但方向与脂质负荷、肝细胞应激、CO₂生成和器官功能受损一致。高血糖天数比例反而略低，更可能反映治疗和监测差异。"
    )
)
mechanism_rows = [["队列", "结局", "调整效应（95% CI）", "P值"]]
name_map = {
    "any_hyperglycemia": "任一高血糖日",
    "hyperglycemia_day_fraction": "高血糖天数比例",
    "hypertriglyceridemia_400": "甘油三酯>400",
    "liver_enzyme_3uln": "肝酶>3×ULN",
    "pco2_max": "最高PaCO₂",
    "modified_sofa_lab": "改良SOFA",
}
for r in mechanistic.itertuples(index=False):
    effect = (
        f"OR {r.odds_ratio:.3f}（{r.ci_low:.3f}–{r.ci_high:.3f}）"
        if r.kind == "binary"
        else f"β {r.beta:.3f}（{r.ci_low:.3f}–{r.ci_high:.3f}）"
    )
    mechanism_rows.append(
        [r.cohort, name_map.get(r.outcome, r.outcome), effect, f"{r.p_value:.4g}"]
    )
blocks.append(caption("Table", "NNC占比每增加10个百分点的机制性结局"))
blocks.append(table(mechanism_rows))
blocks.append(image("figure7_mechanistic_outcomes.png", 14.8))
blocks.append(caption("Figure", "二元机制性结局的调整OR森林图"))

blocks.append(
    p(
        f"MIMIC最高相对最低NNC三分位与院内死亡呈负相关（OR {evalues['MIMIC-IV']['hospital_mortality']['odds_ratio']:.3f}，95% CI {evalues['MIMIC-IV']['hospital_mortality']['ci_low']:.3f}–{evalues['MIMIC-IV']['hospital_mortality']['ci_high']:.3f}）；点估计E-value {evalues['MIMIC-IV']['hospital_mortality']['e_value_point']:.2f}、CI界限E-value {evalues['MIMIC-IV']['hospital_mortality']['e_value_ci_limit']:.2f}。MIMIC的DVT和骨折阴性对照均为空结果；eICU则显著反向，说明双库特异性不一致。"
    )
)

blocks.append(heading("七、稳健性与敏感性分析"))
blocks.append(
    p(
        f"50重MICE后MIMIC最低点平均移动{mice['mean_shift_points']:.1f}个百分点，插补间SD {mice['sd_shift_points']:.1f}，与完整病例结果一致。丙泊酚单独修正的跨类别重分类仅2.6%左右；排除CRRT、高剂量持续丙泊酚、第4天landmark及eICU多数模型均不能产生不跨零的位移。仅MIMIC排除ARDS/神经重症后移动26.8个百分点（bootstrap 1.2–85.1），但该结果处于多重亚组检验背景，需谨慎解释。"
    )
)
selected_sensitivity = sensitivity[
    sensitivity["label"].isin(
        [
            "MIMIC propofol-only",
            "eICU propofol-only",
            "MIMIC exclude CRRT",
            "MIMIC exclude ARDS/neurocritical",
            "MIMIC day-4 landmark",
            "eICU day-4 landmark",
        ]
    )
]
table_rows = [["分析情境", "n", "最低点移动", "Bootstrap 95%区间", "ΔAIC"]]
for r in selected_sensitivity.itertuples(index=False):
    table_rows.append(
        [
            r.label,
            f"{int(r.n):,}",
            f"{r.shift_points:.1f}",
            f"{r.ci_low:.1f}至{r.ci_high:.1f}",
            f"{r.delta_aic:.1f}",
        ]
    )
blocks.append(caption("Table", "剂量反应重构的主要稳健性与敏感性分析"))
blocks.append(table(table_rows))
blocks.append(image("figure6_dose_response_sensitivity.png", 14.8))
blocks.append(caption("Figure", "不同分析情境下最低风险点移动及bootstrap区间"))

blocks.append(heading("八、解释与论文定位"))
blocks.append(
    p(
        "第一，最稳健的结论是NNC必须被测量和报告。MIMIC中NNC规模大、与低EN供给高度耦合，并与脂质、肝酶和器官功能小幅相关；这说明暴露误差具有结构性，而非随机噪声。"
    )
)
blocks.append(
    p(
        "第二，NNC的分类后果有限。跨类别重分类约6.6%，丙泊酚单独修正更低，且主要集中在阈值附近；因此固定地把EN目标统一下调并不合理。更合适的临床路径是识别高风险阈值患者并人工复核。"
    )
)
blocks.append(
    p(
        "第三，剂量反应曲线位移目前不具备确认性。50重插补使点估计稳定，但抽样bootstrap区间宽，eICU方向相反，代表记录质量、病例构成和极端最低点识别的不确定性仍占主导。论文应把位移写成方法学敏感性结果，而不是“最佳热量点”。"
    )
)
blocks.append(
    p(
        "建议论文定位为“重症营养暴露测量误差与结构依赖研究”，核心贡献是建立可复现的能量核算框架、双库证据闭合矩阵和系统偏倚检验，而不是宣称NNC修正改变死亡风险。"
    )
)

blocks.append(heading("九、局限与下一步"))
for text in [
    "MIMIC缺少营养师处方目标，目标热卡、7日窗口和配方能量密度均为操作性定义。",
    "eICU的D5W、枸橼酸和TPN漏记严重，且部分输液单位不可解释；对异常丙泊酚速率设置了60 mL/h上限，可能仍有单位误判。",
    "MIMIC严重度采用三器官实验室改良SOFA，而非完整临床SOFA；eICU以APACHE IV、医院固定效应和聚类稳健方差近似。",
    "机制终点限于首周实验室阈值和血糖天数，新发感染、撤机失败、28/90天死亡与竞争风险尚未形成最终结果。",
    "最高NNC三分位死亡关联的E-value点估计仅1.62、CI界限1.10，残余混杂不能排除；观察性设计不能证明因果。",
    "下一步应完成eICU逐院单位审计、完整SOFA与感染终点、竞争风险/多水平模型，并在记录完整的前瞻性ICU队列外部验证。",
]:
    blocks.append(p(text, "ListBullet"))

blocks.append(heading("附：主要依据与可复现材料"))
blocks.append(
    p(
        "研究定义依据protcol.docx；论证结构参考OUTLINE V5；MIMIC-IV表包括icustays、inputevents、ingredientevents、procedureevents、labevents、diagnoses_icd及字典；eICU表包括patient、intakeOutput、infusionDrug、respiratoryCare、diagnosis、lab和apachePatientResult。"
    )
)
blocks.append(
    p(
        "分析代码位于analysis_code目录；主结果表位于tables目录；图件位于figures目录；机器可读统计结果与敏感性分析位于results目录。高级分析包括50重MICE、第4天landmark、高剂量丙泊酚、CRRT/ARDS/神经重症排除、机制终点、E-value和阴性对照。"
    )
)

config = {
    "output": str(ROOT / "非营养性热卡_双库分析报告_V3.docx"),
    "pageSetup": {
        "paperSize": "Letter",
        "orientation": "portrait",
        "margins": {
            "top": "2.54cm",
            "bottom": "2.54cm",
            "left": "2.54cm",
            "right": "2.54cm",
        },
    },
    "theme": {
        "fonts": {
            "majorLatin": "Calibri",
            "majorEastAsia": "等线",
            "minorLatin": "Calibri",
            "minorEastAsia": "等线",
        }
    },
    "styles": [
        {
            "id": "Normal",
            "name": "Normal",
            "fontLatin": "Calibri",
            "fontCJK": "等线",
            "size": 11.5,
            "lineSpacing": 1.3,
            "spaceAfter": 5,
        },
        {
            "id": "Title",
            "name": "Title",
            "fontLatin": "Calibri",
            "fontCJK": "等线",
            "size": 18,
            "bold": True,
            "alignment": "center",
            "lineSpacing": 1.25,
            "spaceAfter": 8,
        },
        {
            "id": "Subtitle",
            "name": "Subtitle",
            "fontLatin": "Calibri",
            "fontCJK": "等线",
            "size": 11,
            "italic": True,
            "color": "505050",
            "alignment": "center",
            "spaceAfter": 12,
        },
        {
            "id": "Heading1",
            "name": "heading 1",
            "fontLatin": "Calibri",
            "fontCJK": "等线",
            "size": 14,
            "bold": True,
            "color": "000000",
            "spaceBefore": 14,
            "spaceAfter": 6,
            "outlineLevel": 0,
        },
        {
            "id": "Heading2",
            "name": "heading 2",
            "fontLatin": "Calibri",
            "fontCJK": "等线",
            "size": 12,
            "bold": True,
            "color": "000000",
            "spaceBefore": 10,
            "spaceAfter": 4,
            "outlineLevel": 1,
        },
        {
            "id": "ListBullet",
            "name": "List Bullet",
            "fontLatin": "Calibri",
            "fontCJK": "等线",
            "size": 11.5,
            "lineSpacing": 1.25,
            "spaceAfter": 4,
        },
        {
            "id": "FigureImage",
            "name": "Figure Image",
            "alignment": "center",
            "spaceBefore": 5,
            "spaceAfter": 3,
        },
        {
            "id": "FigureCaption",
            "name": "Figure Caption",
            "fontLatin": "Times New Roman",
            "fontCJK": "等线",
            "size": 9.5,
            "italic": True,
            "alignment": "center",
            "spaceAfter": 8,
        },
        {
            "id": "TableCaption",
            "name": "Table Caption",
            "fontLatin": "Times New Roman",
            "fontCJK": "等线",
            "size": 9.5,
            "italic": True,
            "alignment": "center",
            "spaceBefore": 7,
            "spaceAfter": 3,
        },
        {
            "id": "TableHeader",
            "name": "Table Header",
            "fontLatin": "Times New Roman",
            "fontCJK": "等线",
            "size": 9.5,
            "bold": True,
            "alignment": "center",
            "lineSpacing": 1,
        },
        {
            "id": "TableBody",
            "name": "Table Body",
            "fontLatin": "Times New Roman",
            "fontCJK": "等线",
            "size": 9,
            "alignment": "center",
            "lineSpacing": 1,
        },
    ],
    "numbering": [
        {
            "levels": [
                {
                    "level": 0,
                    "numFmt": "bullet",
                    "lvlText": "",
                    "suff": "tab",
                    "styleId": "ListBullet",
                }
            ]
        }
    ],
    "captions": {
        "Figure": {
            "prefix": "图",
            "bodySeparator": ". ",
            "styleId": "FigureCaption",
        },
        "Table": {
            "prefix": "表",
            "bodySeparator": ". ",
            "styleId": "TableCaption",
        },
    },
    "edits": [
        {
            "op": "replace",
            "at": {"type": "paragraph", "index": 1},
            "with": blocks,
        }
    ],
}

config_path = ROOT / "_report_v3_config.json"
config_path.write_text(
    json.dumps(config, ensure_ascii=False, indent=2), encoding="utf-8"
)
print(config_path)
print("blocks", len(blocks))
