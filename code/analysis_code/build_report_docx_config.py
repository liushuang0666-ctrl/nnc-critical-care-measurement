from __future__ import annotations

import json
from pathlib import Path

import pandas as pd
from PIL import Image


ROOT = Path(__file__).resolve().parents[1]
WORK = ROOT / "work"
RESULTS = ROOT / "results"
TABLES = ROOT / "tables"
FIGURES = ROOT / "figures"

summary = json.loads(
    (RESULTS / "analysis_summary.json").read_text(encoding="utf-8")
)
mimic_n = summary["cohort_n"]["MIMIC-IV"]
eicu_n = summary["cohort_n"]["eICU-CRD"]
h1 = summary["nnc"]
h2 = summary["reclassification"]
h3 = summary["h3"]
h4 = summary["h4"]
advanced = json.loads(
    (RESULTS / "advanced_summary.json").read_text(encoding="utf-8")
)
mice = json.loads(
    (RESULTS / "mice50_summary.json").read_text(encoding="utf-8")
)
sensitivity = pd.DataFrame(advanced["dose_response_sensitivity"])
mechanistic = pd.DataFrame(advanced["mechanistic"])
propofol_only = pd.DataFrame(advanced["propofol_only"])
evalues = advanced["evalues_negative_controls"]


def pct(value: float, digits: int = 1) -> str:
    return f"{100 * value:.{digits}f}%"


def par(text: str, style: str = "BodyText") -> dict:
    return {"type": "paragraph", "text": text, "styleId": style}


def rich_par(nodes: list[dict], style: str = "AbstractBody") -> dict:
    return {"type": "paragraph", "text": nodes, "styleId": style}


def table_header_and_body(rows: list[list[str]]) -> dict:
    converted = []
    for row_index, row in enumerate(rows):
        if row_index == 0:
            converted.append(row)
        else:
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
        "padding": "4pt",
        "layout": "autofit",
    }


def image_block(name: str, width_cm: float = 15.2) -> tuple[dict, dict]:
    path = FIGURES / name
    with Image.open(path) as image:
        w, h = image.size
    height_cm = width_cm * h / w
    return (
        {
            "type": "image",
            "src": str(path),
            "width": f"{width_cm:.2f}cm",
            "height": f"{height_cm:.2f}cm",
            "styleId": "FigureImage",
        },
        {"type": "caption", "captionId": "Figure", "text": ""},
    )


blocks: list[dict] = []
blocks.append(
    {
        "type": "paragraph",
        "styleId": "Title",
        "text": "非营养性能量来源对重症患者能量供给评估的系统性错分及其对能量—结局剂量反应关系的重构",
    }
)
blocks.append(
    {
        "type": "paragraph",
        "styleId": "Subtitle",
        "text": "基于MIMIC-IV v3.1与eICU-CRD v2.0的双库分析报告",
    }
)
blocks.append(
    {
        "type": "paragraph",
        "styleId": "Meta",
        "text": "依据protcol.docx的研究定义与OUTLINE V5的论证结构生成；核心结果截止日期：2026-12-20",
    }
)

blocks.append(par("摘要", "HeadingNoNum"))
blocks.append(
    rich_par(
        [
            {"text": "背景：", "format": {"bold": True}},
            {
                "text": "重症营养研究常以肠内与肠外营养热卡之和定义能量供给，但丙泊酚、含糖液体及CRRT枸橼酸同样提供可代谢能量。忽略这些非营养性热卡（NNC）可能低估真实供能，并改变喂养充分性判断与能量—死亡曲线。"
            },
        ]
    )
)
blocks.append(
    rich_par(
        [
            {"text": "方法：", "format": {"bold": True}},
            {
                "text": "在MIMIC-IV和eICU-CRD构建成人、首次ICU、有创机械通气≥48 h、EN或PN≥24 h且具备体重记录的队列。以ICU前7日累计热卡计算名义热卡（EN+PN）、NNC（丙泊酚、葡萄糖液体、枸橼酸）及修正热卡（名义+NNC）。分析包括NNC量化、错分矩阵、Spearman与分位回归、4节点限制性立方样条、50重多重插补、第4天landmark、高剂量丙泊酚、排除CRRT/ARDS/神经重症等系统敏感性分析，并评价血糖、甘油三酯、PaCO₂、肝酶、DVT和骨折等机制及阴性对照结局。"
            },
        ]
    )
)
blocks.append(
    rich_par(
        [
            {"text": "结果：", "format": {"bold": True}},
            {
                "text": f"最终纳入MIMIC-IV {mimic_n:,}例、eICU-CRD {eicu_n:,}例。MIMIC中NNC占修正热卡的中位比例为{pct(h1['MIMIC-IV']['share_corrected_median'])}（IQR {pct(h1['MIMIC-IV']['share_corrected_q1'])}–{pct(h1['MIMIC-IV']['share_corrected_q3'])}），eICU为{pct(h1['eICU-CRD']['share_corrected_median'])}（IQR {pct(h1['eICU-CRD']['share_corrected_q1'])}–{pct(h1['eICU-CRD']['share_corrected_q3'])}）。名义口径的跨类别重分类仅{pct(h2['MIMIC-IV']['reclassified_pct'])}和{pct(h2['eICU-CRD']['reclassified_pct'])}，且全部为向上重分类。NNC占比与EN供给量呈负相关（ρ={h3['MIMIC-IV']['spearman_rho']:.3f}和{h3['eICU-CRD']['spearman_rho']:.3f}）。MIMIC中修正后最低风险点平均移动{mice['mean_shift_points']:.1f}个百分点（50次插补间SD {mice['sd_shift_points']:.1f}），但因bootstrap区间宽、第4天landmark及eICU方向不一致，该移动目前不能视为稳健发现。MIMIC中每增加10个百分点NNC，甘油三酯>400 mg/dL（OR 1.08）和肝酶>3×ULN（OR 1.07）风险较高；eICU机制指标多为空结果。最高NNC三分位的MIMIC死亡风险较低（OR 0.80），E-value 1.62，而DVT/骨折阴性对照为无关联；eICU阴性对照出现明显反向关联，提示选择或记录偏倚。"
            },
        ]
    )
)
blocks.append(
    rich_par(
        [
            {"text": "结论：", "format": {"bold": True}},
            {
                "text": "NNC在高质量电子记录中可达到相当规模，并呈现EN越少、NNC占比越高的结构性依赖；但高NNC占比并未转化为大规模阈值错分，也没有形成跨分析稳健的死亡曲线位移。机制性指标仅提供有限支持，eICU阴性对照提示记录完整性可制造强关联。因此，当前证据支持将NNC纳入暴露审计与模型敏感性分析，尚不足以为固定、自动的EN处方调整提供依据。"
            },
        ]
    )
)
blocks.append(par("关键词：非营养性热卡；丙泊酚；葡萄糖；枸橼酸；能量供给；MIMIC-IV；eICU-CRD", "Note"))

blocks.append(par("引言", "Heading1"))
blocks.append(
    par(
        "重症患者的能量处方通常围绕目标热卡、EN与PN供给量展开。然而，镇静用丙泊酚本身是脂质乳剂，含糖维持液提供葡萄糖，区域性枸橼酸抗凝也具有可代谢能量。若这些来源未被纳入热量核算，研究中的“供给不足、达标或过度喂养”可能只是记录口径形成的分类假象。本研究不把NNC视为干预，而是把其作为慢性测量误差来源，依次评估其规模、造成的错分和对死亡剂量反应曲线的影响。"
    )
)
blocks.append(
    par(
        "本研究围绕三个连续问题展开：第一，NNC在真实ICU记录中的规模与构成是什么；第二，忽略NNC是否足以改变喂养充分性分类及其方向；第三，修正暴露后，NNC与EN的耦合、死亡风险曲线及器官代谢指标会如何变化。只有在测量误差规模、分类偏倚、剂量反应和机制/特异性证据方向一致时，才能形成“错分具有临床与病因学后果”的闭合证据链。"
    )
)

blocks.append(par("方法", "Heading1"))
blocks.append(par("研究设计与数据源", "Heading2"))
blocks.append(
    par(
        "MIMIC-IV v3.1作为主分析库，eICU-CRD v2.0作为多中心复现库。本研究为回顾性观察性测量误差分析，不估计NNC的因果治疗效应。分析只读取公开去标识数据，并保留全部队列流程、变量映射和统计代码。"
    )
)
blocks.append(par("研究人群", "Heading2"))
blocks.append(
    par(
        "入选标准为成人、每位患者首次ICU stay、ICU stay≥48 h、有创机械通气≥48 h、ICU内EN或PN持续至少24 h且有可用体重。排除烧伤、妊娠和接受低温/目标温度管理或对应急救后低温治疗者。MIMIC中有创通气由procedureevents的Invasive Ventilation区间计算；eICU由respiratoryCare的当前及前次通气区间合并计算。"
    )
)
blocks.append(par("暴露构建", "Heading2"))
blocks.append(
    par(
        "名义热卡为EN与PN热卡之和。NNC包括：丙泊酚按1%制剂10 mg/mL、1.1 kcal/mL换算；D5W、D10W、D50W等单纯含糖液体按葡萄糖克数×3.4 kcal/g计算；CRRT枸橼酸按136 mmol/L×0.59 kcal/mmol换算。修正热卡定义为名义热卡加NNC。主分析采用ICU入科后前7日累计热卡，供给比=7日累计热卡/（25 kcal/kg×7）。目标体重在BMI<30时采用实际体重，BMI≥30时采用Devine理想体重。"
    )
)
blocks.append(par("喂养分类与比较框架", "Heading2"))
blocks.append(
    par(
        "供给比<80%定义为喂养不足，80%–110%为达标，>110%为过度喂养。分别用名义热卡与修正热卡计算分类。以修正分类为参考，评价名义分类的重分类比例、敏感度、特异度、PPV、NPV、Cohen κ、净向上重分类指数及误差影响IDI。NNC与EN的关系采用Spearman相关和τ=0.25、0.50、0.75分位回归；死亡风险采用4节点限制性立方样条Logistic回归，并以1,000次bootstrap或400次敏感性bootstrap识别最低风险点位置。为检验曲线移动是否只是缺失数据、特殊人群或早期死亡造成，进一步完成50重MICE、丙泊酚单独修正、排除CRRT/ARDS/神经重症、丙泊酚≥10 mL/h持续≥24 h及第4天landmark分析。"
    )
)
blocks.append(par("结局、协变量与软件", "Heading2"))
blocks.append(
    par(
        "主要结局为院内全因死亡。样条模型调整年龄、性别、BMI、通气时长、外科属性及CRRT；eICU另调整APACHE IV评分并以医院固定效应近似中心差异。最高与最低NNC三分位的死亡、深静脉血栓及骨折关联用于E-value与阴性对照评价；eICU模型采用医院聚类稳健方差。机制性指标包括首周血糖>180 mg/dL天数、甘油三酯>400 mg/dL、ALT/AST>3×ULN、PaCO₂最高值及三器官实验室改良SOFA评分。分析使用Python 3.14、pandas 3.1.1、NumPy 2.5.5、SciPy 1.18.1、statsmodels 0.15.0、scikit-learn 1.9.1和Matplotlib 3.11.2。"
    )
)

blocks.append(par("结果", "Heading1"))
blocks.append(par("队列形成与数据完整性", "Heading2"))
blocks.append(
    par(
        f"协议化流程在MIMIC中形成{mimic_n:,}例、eICU中形成{eicu_n:,}例主分析队列。MIMIC队列年龄中位数68岁，女性47.0%，院内死亡28.2%；eICU年龄中位数64岁，女性44.5%，院内死亡28.0%。eICU最终样本较预期小，主要受通气时长、营养记录跨度和排除标准共同影响。"
    )
)
image, caption = image_block("figure1_cohort_flow.png", 15.0)
blocks.extend(
    [
        image,
        {
            "type": "caption",
            "captionId": "Figure",
            "text": "双库队列筛选流程图。eICU的EN/PN时长采用可记录时间跨度估计。",
        },
    ]
)

blocks.append(par("非营养性热卡的规模与构成", "Heading2"))
blocks.append(
    par(
        f"MIMIC中NNC占修正热卡的中位比例为{pct(h1['MIMIC-IV']['share_corrected_median'])}（IQR {pct(h1['MIMIC-IV']['share_corrected_q1'])}–{pct(h1['MIMIC-IV']['share_corrected_q3'])}），{pct(h1['MIMIC-IV']['share_ge_15pct'])}患者达到15%阈值，{pct(h1['MIMIC-IV']['share_ge_20pct'])}达到20%阈值。eICU中位比例仅{pct(h1['eICU-CRD']['share_corrected_median'])}（IQR {pct(h1['eICU-CRD']['share_corrected_q1'])}–{pct(h1['eICU-CRD']['share_corrected_q3'])}），但仍有{pct(h1['eICU-CRD']['share_ge_15pct'])}达到15%。MIMIC的NNC中位累计量为{h1['MIMIC-IV']['nnc_kcal_median']:.0f} kcal/7日，其中丙泊酚和葡萄糖液体的使用比例分别为{pct(h1['MIMIC-IV']['any_propofol'])}和{pct(h1['MIMIC-IV']['any_dextrose'])}。"
    )
)
table2 = [
    ["队列", "n", "NNC/修正热卡，中位数（IQR）", "≥15%", "≥20%", "丙泊酚 kcal", "葡萄糖 kcal", "枸橼酸 kcal"],
]
for label in ["MIMIC-IV", "eICU-CRD"]:
    row = h1[label]
    table2.append(
        [
            label,
            f"{row['n']:,}",
            f"{pct(row['share_corrected_median'])}（{pct(row['share_corrected_q1'])}–{pct(row['share_corrected_q3'])}）",
            pct(row["share_ge_15pct"]),
            pct(row["share_ge_20pct"]),
            f"{row['propofol_kcal_median']:.0f}",
            f"{row['dextrose_kcal_median']:.0f}",
            f"{row['citrate_kcal_median']:.0f}",
        ]
    )
blocks.append(
    {
        "type": "caption",
        "captionId": "Table",
        "text": "双库NNC占修正总热卡的分布、阈值比例及三成分累计热卡。",
    }
)
blocks.append(table_header_and_body(table2))
image, _ = image_block("figure2_nnc_share_distribution.png", 15.2)
blocks.extend(
    [
        image,
        {
            "type": "caption",
            "captionId": "Figure",
            "text": "双库NNC占修正热卡比例分布；虚线为15%方案阈值。",
        },
    ]
)
image, _ = image_block("figure2b_component_contribution.png", 14.7)
blocks.extend(
    [
        image,
        {
            "type": "caption",
            "captionId": "Figure",
            "text": "每100 kcal修正热卡中丙泊酚、葡萄糖液体和枸橼酸的平均贡献。",
        },
    ]
)

blocks.append(par("名义热卡造成的分类错分", "Heading2"))
blocks.append(
    par(
        f"MIMIC中共有{h2['MIMIC-IV']['off_diagonal_n']}例发生跨类别重分类，占{pct(h2['MIMIC-IV']['reclassified_pct'])}；全部为名义口径低估供给类别、修正后向上移动，反向重分类为0。eICU重分类{pct(h2['eICU-CRD']['reclassified_pct'])}。以修正分类的过度喂养为参考，名义分类的敏感度分别为{h2['MIMIC-IV']['overfed_sensitivity']:.3f}和{h2['eICU-CRD']['overfed_sensitivity']:.3f}，特异度均为1.000；三分类κ为{h2['MIMIC-IV']['kappa_3cat']:.3f}和{h2['eICU-CRD']['kappa_3cat']:.3f}。"
    )
)
table3 = [
    ["队列", "n", "重分类 n（%）", "过度喂养敏感度", "特异度", "PPV", "NPV", "3类κ", "净向上NRI"],
]
for label in ["MIMIC-IV", "eICU-CRD"]:
    r = h2[label]
    table3.append(
        [
            label,
            f"{r['n']:,}",
            f"{r['off_diagonal_n']}（{pct(r['reclassified_pct'])}）",
            f"{r['overfed_sensitivity']:.3f}",
            f"{r['overfed_specificity']:.3f}",
            f"{r['overfed_ppv']:.3f}",
            f"{r['overfed_npv']:.3f}",
            f"{r['kappa_3cat']:.3f}",
            f"{r['net_upward_reclassification_index']:.3f}",
        ]
    )
blocks.append(
    {
        "type": "caption",
        "captionId": "Table",
        "text": "名义热卡相对修正热卡的分类表现与向上重分类指标。",
    }
)
blocks.append(table_header_and_body(table3))
image, _ = image_block("figure3_confusion_matrices.png", 14.8)
blocks.extend(
    [
        image,
        {
            "type": "caption",
            "captionId": "Figure",
            "text": "双库3×3混淆矩阵。横轴为修正后的参考分类，纵轴为名义分类。",
        },
    ]
)
blocks.append(
    par(
        f"探索性的误差影响IDI由连续供给比模型得到：MIMIC为{h2['MIMIC-IV']['idi_error_impact']:.3f}，eICU为{h2['eICU-CRD']['idi_error_impact']:.3f}，ΔAUC分别为{h2['MIMIC-IV']['delta_auc']:.3f}和{h2['eICU-CRD']['delta_auc']:.3f}。该IDI比较的是名义与修正测量对同一参考分类的概率分离度，代表测量误差影响，不能解释为新的独立临床预测模型增量。"
    )
)

blocks.append(par("低EN供给下的能量结构耦合", "Heading2"))
blocks.append(
    par(
        f"NNC占修正热卡比例与7日EN热卡在MIMIC中呈强负相关（ρ={h3['MIMIC-IV']['spearman_rho']:.3f}，P<0.001；可分析n={h3['MIMIC-IV']['n']:,}），在eICU中方向相同但幅度较弱（ρ={h3['eICU-CRD']['spearman_rho']:.3f}，P<0.001；n={h3['eICU-CRD']['n']}）。MIMIC分位回归显示每增加1,000 kcal EN，NNC占比在τ=0.25、0.50、0.75分别下降{abs(h3['MIMIC-IV']['quantile_regression']['0.25']['beta_per_1000_kcal']):.3f}、{abs(h3['MIMIC-IV']['quantile_regression']['0.5']['beta_per_1000_kcal']):.3f}和{abs(h3['MIMIC-IV']['quantile_regression']['0.75']['beta_per_1000_kcal']):.3f}。"
    )
)

blocks.append(par("修正前后的剂量反应曲线", "Heading2"))
blocks.append(
    par(
        f"调整模型的最低预测死亡点从名义供给比{h4['MIMIC-IV']['nominal']['minimum_supply_ratio']:.3f}移动到修正后的{h4['MIMIC-IV']['corrected']['minimum_supply_ratio']:.3f}，相差{h4['MIMIC-IV']['minimum_shift_points']:.1f}个百分点；bootstrap 95%区间为{h4['MIMIC-IV']['minimum_shift_ci_low']:.1f}至{h4['MIMIC-IV']['minimum_shift_ci_high']:.1f}个百分点。eICU点估计为{h4['eICU-CRD']['minimum_shift_points']:.1f}个百分点（区间{h4['eICU-CRD']['minimum_shift_ci_low']:.1f}至{h4['eICU-CRD']['minimum_shift_ci_high']:.1f}），但名义曲线最低点位于网格上界，部分重采样未收敛。AIC在MIMIC中分别为{h4['MIMIC-IV']['nominal']['aic']:.1f}和{h4['MIMIC-IV']['corrected']['aic']:.1f}，在eICU中为{h4['eICU-CRD']['nominal']['aic']:.1f}和{h4['eICU-CRD']['corrected']['aic']:.1f}。"
    )
)
table4 = [
    ["队列", "模型", "n", "AIC", "最低风险供给比", "最低点移动（百分点）", "Bootstrap 95%区间"],
]
for label in ["MIMIC-IV", "eICU-CRD"]:
    for model in ["nominal", "corrected"]:
        row = h4[label][model]
        shift = (
            f"{h4[label]['minimum_shift_points']:.1f}"
            if model == "corrected"
            else "参考"
        )
        ci = (
            f"{h4[label]['minimum_shift_ci_low']:.1f}至{h4[label]['minimum_shift_ci_high']:.1f}"
            if model == "corrected"
            else "—"
        )
        table4.append(
            [
                label,
                "名义" if model == "nominal" else "修正",
                f"{row['n']:,}",
                f"{row['aic']:.1f}",
                f"{row['minimum_supply_ratio']:.3f}",
                shift,
                ci,
            ]
        )
blocks.append(
    {
        "type": "caption",
        "captionId": "Table",
        "text": "4节点限制性立方样条Logistic模型的最低风险点与不确定性。",
    }
)
blocks.append(table_header_and_body(table4))
image, _ = image_block("figure4_rcs_nominal_corrected.png", 15.0)
blocks.extend(
    [
        image,
        {
            "type": "caption",
            "captionId": "Figure",
            "text": "名义与修正供给比的调整后院内死亡曲线；圆点为各模型的最低点。",
        },
    ]
)

blocks.append(par("eICU院间差异", "Heading2"))
blocks.append(
    par(
        "eICU医院层面的NNC占比存在明显异质性。保留至少5例的医院中，部分医院中位占比接近0，个别医院超过60%；但多数医院样本量仍小，且枸橼酸记录几乎完全缺失。因此，院间差异同时反映真实临床实践和电子记录粒度，不能直接解释为处方差异。"
    )
)
image, _ = image_block("figure5_eicu_hospital_nnc_share.png", 13.8)
blocks.extend(
    [
        image,
        {
            "type": "caption",
            "captionId": "Figure",
            "text": "eICU医院层面NNC占比中位数；点大小表示纳入例数，虚线为15%。",
        },
    ]
)

blocks.append(par("目标热卡敏感性分析", "Heading2"))
sens = pd.read_csv(TABLES / "table5_target_sensitivity.csv")
table5 = [["队列", "目标热卡", "名义→修正重分类比例", "名义过度喂养", "修正过度喂养"]]
target_names = {
    "target_kcal_20": "20 kcal/kg",
    "target_kcal_25": "25 kcal/kg",
    "target_kcal_30": "30 kcal/kg",
}
for r in sens.itertuples(index=False):
    table5.append(
        [
            r.cohort,
            target_names[r.target],
            pct(r.reclassified_pct),
            pct(r.nominal_overfed_pct),
            pct(r.corrected_overfed_pct),
        ]
    )
blocks.append(
    {
        "type": "caption",
        "captionId": "Table",
        "text": "目标热卡设为主要20、25和30 kcal/kg时的分类敏感性。",
    }
)
blocks.append(table_header_and_body(table5))
blocks.append(
    par(
        "当目标降至20 kcal/kg时，MIMIC重分类比例升至14.2%，但eICU仅6.5%；目标升至30 kcal/kg时重分类更低。所有目标设定下，跨类别错分均未接近方案预设的25%强效应阈值，说明“错分规模有限”的判断不依赖25 kcal/kg这一单点。"
    )
)

blocks.append(par("多重插补与系统敏感性分析", "Heading2"))
blocks.append(
    par(
        f"在MIMIC中，50重链式方程组插补后，修正相对名义模型的最低风险点平均移动{mice['mean_shift_points']:.1f}个百分点（插补间SD {mice['sd_shift_points']:.1f}；中位数{mice['median_shift_points']:.1f}，IQR {mice['q1_shift_points']:.1f}–{mice['q3_shift_points']:.1f}），与完整病例分析的15.8个百分点高度一致。这说明BMI缺失本身并未驱动点估计；但插补间变异只反映缺失数据不确定性，不包含抽样不确定性，不能替代bootstrap。"
    )
)
blocks.append(
    par(
        f"将修正暴露限制为丙泊酚单一成分后，MIMIC和eICU的跨类别重分类分别为{pct(propofol_only.loc[propofol_only['cohort'].eq('MIMIC-IV'),'reclassified_pct'].iloc[0])}和{pct(propofol_only.loc[propofol_only['cohort'].eq('eICU-CRD'),'reclassified_pct'].iloc[0])}，均低于全NNC口径。系统敏感性分析中，MIMIC排除ARDS/神经重症后最低点移动26.8个百分点，bootstrap区间1.2–85.1；但排除CRRT、丙泊酚高剂量亚组、第4天landmark及所有eICU模型均区间跨零。eICU丙泊酚单成分和排除ARDS/神经重症模型点估计方向为负。曲线位移对分析人群和成分定义高度敏感，未形成跨情境一致的稳健证据。"
    )
)
table7 = [["队列与分析", "n", "最低点移动（百分点）", "Bootstrap 95%区间", "ΔAIC"]]
for r in sensitivity.itertuples(index=False):
    table7.append(
        [
            r.label,
            f"{int(r.n):,}",
            f"{r.shift_points:.1f}",
            f"{r.ci_low:.1f}至{r.ci_high:.1f}",
            f"{r.delta_aic:.1f}",
        ]
    )
blocks.append(
    {
        "type": "caption",
        "captionId": "Table",
        "text": "丙泊酚单独修正、排除特殊人群、高剂量暴露和第4天landmark等系统敏感性分析。",
    }
)
blocks.append(table_header_and_body(table7))
image, _ = image_block("figure6_dose_response_sensitivity.png", 15.0)
blocks.extend(
    [
        image,
        {
            "type": "caption",
            "captionId": "Figure",
            "text": "各敏感性情境下修正相对名义模型的最低风险点移动及bootstrap 95%区间。",
        },
    ]
)

blocks.append(par("机制性结局与器官功能", "Heading2"))
blocks.append(
    par(
        "MIMIC中每增加10个百分点NNC，甘油三酯>400 mg/dL的调整OR为1.084（95% CI 1.022–1.149），ALT/AST>3×ULN的OR为1.074（1.042–1.106），最高PaCO₂平均升高0.196 mmHg（0.012–0.381），三器官实验室改良SOFA平均升高0.055分（0.035–0.075）。这些效应量均较小，但方向符合脂质负荷、肝细胞应激、CO₂生成与器官功能受损的机制链。高血糖天数比例反而略低（每10个百分点β=−0.007），可能受胰岛素治疗、监测频率和幸存者结构影响，不能解释为保护效应。eICU仅有高血糖和有限甘油三酯数据，所有机制指标区间均跨零。"
    )
)
mechanism_rows = []
for r in mechanistic.itertuples(index=False):
    if r.kind == "binary":
        effect = f"OR {r.odds_ratio:.3f} ({r.ci_low:.3f}–{r.ci_high:.3f})"
        n_text = f"{int(r.n):,} / {int(r.events):,}"
    else:
        effect = f"β {r.beta:.3f} ({r.ci_low:.3f}–{r.ci_high:.3f})"
        n_text = f"{int(r.n):,}"
    mechanism_rows.append(
        [r.cohort, r.outcome, n_text, effect, f"{r.p_value:.4g}"]
    )
blocks.append(
    {
        "type": "caption",
        "captionId": "Table",
        "text": "NNC占比每增加10个百分点的首周机制性结局：调整效应、95%区间和P值。",
    }
)
blocks.append(
    table_header_and_body(
        [["队列", "结局", "n/事件", "调整效应（95% CI）", "P值"]] + mechanism_rows
    )
)
if (FIGURES / "figure7_mechanistic_outcomes.png").exists():
    image, _ = image_block("figure7_mechanistic_outcomes.png", 15.0)
    blocks.extend(
        [
            image,
            {
                "type": "caption",
                "captionId": "Figure",
                "text": "二元机制性结局的调整OR森林图；横轴按对数刻度显示。",
            },
        ]
    )

blocks.append(par("E-value与阴性对照", "Heading2"))
mm = evalues["MIMIC-IV"]["hospital_mortality"]
ed = evalues["MIMIC-IV"]["dvt_flag"]
ef = evalues["MIMIC-IV"]["fracture_flag"]
em = evalues["eICU-CRD"]["hospital_mortality"]
ed2 = evalues["eICU-CRD"]["dvt_flag"]
ef2 = evalues["eICU-CRD"]["fracture_flag"]
blocks.append(
    par(
        f"最高相对最低NNC三分位与MIMIC院内死亡呈负相关（OR {mm['odds_ratio']:.3f}，95% CI {mm['ci_low']:.3f}–{mm['ci_high']:.3f}）；将OR近似转换为RR后，点估计E-value为{mm['e_value_point']:.2f}，CI界限对应E-value为{mm['e_value_ci_limit']:.2f}。这意味着未测混杂需同时与NNC和死亡保持至少约1.6倍关联才能完全解释点估计，若强调显著性则仅需约1.1倍，因此关联的因果解释很脆弱。MIMIC的DVT（OR {ed['odds_ratio']:.2f}）和骨折（OR {ef['odds_ratio']:.2f}）阴性对照均为空结果。相反，eICU死亡为零结果（OR {em['odds_ratio']:.2f}），但DVT（OR {ed2['odds_ratio']:.2f}）与骨折（OR {ef2['odds_ratio']:.2f}）均显著降低，提示eICU中存在强烈选择、记录或生存相关偏倚。"
    )
)
eval_rows = [
    ["队列", "结局", "n/事件", "OR（95% CI）", "E-value点估计", "CI界限E-value"]
]
for cohort in ["MIMIC-IV", "eICU-CRD"]:
    for outcome in ["hospital_mortality", "dvt_flag", "fracture_flag"]:
        r = evalues[cohort][outcome]
        eval_rows.append(
            [
                cohort,
                outcome,
                f"{r['n']:,} / {r['events']:,}",
                f"{r['odds_ratio']:.3f} ({r['ci_low']:.3f}–{r['ci_high']:.3f})",
                f"{r['e_value_point']:.2f}",
                f"{r['e_value_ci_limit']:.2f}",
            ]
        )
blocks.append(
    {
        "type": "caption",
        "captionId": "Table",
        "text": "最高相对最低NNC三分位的死亡、深静脉血栓和骨折关联及E-value。",
    }
)
blocks.append(table_header_and_body(eval_rows))

blocks.append(par("证据闭合汇总", "Heading2"))
blocks.append(
    par(
        "综合各层结果，可以闭合出一条非线性的证据链：MIMIC中NNC规模很大，且与低EN供给、甘油三酯和肝酶升高同向，说明其具有真实的代谢与测量意义；但NNC主要改变阈值附近患者的类别，跨类别错分仅约6.6%，不足以单独重构全院死亡曲线。50重插补使点估计几乎不变，却不能缩小主模型bootstrap的不确定性；排除ARDS/神经重症后位移增强，而其他亚组与eICU方向不一致。死亡关联的E-value较低，机制效应量较小，eICU阴性对照显著反向，表明残余混杂与记录偏倚仍是主要解释竞争者。因此，本研究最稳健的结论是“NNC必须被测量和报告”，而不是“修正NNC已证明可以改变死亡风险或指导常规处方”。"
    )
)

blocks.append(par("讨论", "Heading1"))
blocks.append(par("主要发现", "Heading2"))
blocks.append(
    par(
        "本研究把NNC从“未被记录的营养细节”转化为可计算、可比较的测量误差，并进一步连接了规模、分类、剂量反应、机制与特异性五个证据层。MIMIC中NNC占修正热卡的36.5%，但高占比并未自动转化为大规模喂养分类错分，因为同一队列整体供能不足，许多患者即使加上NNC仍未跨越80%或110%阈值。"
    )
)
blocks.append(par("NNC规模的临床含义", "Heading2"))
blocks.append(
    par(
        "MIMIC中丙泊酚和葡萄糖液体均对NNC有实质贡献，枸橼酸主要集中于CRRT患者。eICU仅观察到低中位NNC占比，且D5W与枸橼酸记录比例很低；这更可能是外围记录不完整，而非eICU临床不使用这些能量来源。双库对照因此提供了方法学诊断：MIMIC适合量化NNC，eICU适合检验记录完整时的稳健性，但目前不能作为等强度外部验证。"
    )
)
blocks.append(par("分类错分的方向与限度", "Heading2"))
blocks.append(
    par(
        "方案将25%重分类设为强效应阈值，而实际重分类仅6.6%和2.6%，且NRI均低于0.10。因此更准确的结论不是“没有测量误差”，而是“误差存在但分类后果有限”。错分方向具有明确结构性：所有重分类均由名义类别向更高类别移动，特异度保持1.0，提示名义热卡不会把真正过度喂养者误判为较低类别；它的主要问题是在80%/110%阈值附近低估喂养强度。κ从MIMIC的0.45到eICU的0.83也说明错分程度依赖病例分布和NNC记录质量。"
    )
)
blocks.append(par("EN与NNC的结构耦合", "Heading2"))
blocks.append(
    par(
        "两库均显示EN供给越低，NNC在修正热卡中的占比越高。该结果在MIMIC很强，在eICU较弱但方向一致。可能机制包括：EN不足者更依赖丙泊酚镇静和含糖维持液、CRRT比例或记录密度更高，以及重症严重度同时影响进食与NNC使用。本研究不将这种负相关解释为临床有意“补偿”，它更准确地描述一种结构性暴露相关。"
    )
)
blocks.append(par("剂量反应重构的证据边界", "Heading2"))
blocks.append(
    par(
        "MIMIC点估计显示最低风险点向高供给比方向移动15.8个百分点，50重插补后几乎不变，且排除ARDS/神经重症后移动更大；但主模型1,000次bootstrap区间从−28.1到105.0个百分点，多数敏感性区间跨零，eICU方向和边界位置不稳定。因此不能把校正后的最低点解释为“风险最优点”。目前证据只提示曲线形状可能受测量误差影响，而且这种影响小于抽样、病例构成和记录质量造成的不确定性。"
    )
)
blocks.append(par("临床意义", "Heading2"))
blocks.append(
    par(
        "结果支持在高质量电子记录中计算丙泊酚和含糖液体能量，并在80%/110%阈值附近触发人工复核，而不是用固定换算规则自动下调EN处方。NNC与甘油三酯、肝酶和PaCO₂的小幅关联说明它不只是算术误差，也可能是代谢负荷标记；但E-value较低、机制效应较小且eICU阴性对照不通过，均不支持将其直接解释为因果治疗靶点。"
    )
)
blocks.append(par("局限", "Heading2"))
blocks.append(
    par(
        "第一，7日累计窗口、EN能量密度映射及目标体重均为操作性定义；MIMIC缺少营养师处方目标。第二，eICU输液记录粒度和单位异质性较大，D5W、枸橼酸和TPN记录显著不足，且对异常丙泊酚速率设置了60 mL/h的合理性上限；其阴性对照显著反向进一步说明记录质量可造成强偏倚。第三，MIMIC使用三器官实验室改良SOFA而非完整临床SOFA，eICU以APACHE IV和医院固定效应/聚类稳健方差近似严重度与中心效应。第四，机制性指标是首周实验室阈值和天数比例，未包括新发感染、28/90天竞争风险或撤机失败。第五，最高NNC三分位与死亡负相关的E-value点估计仅1.62、CI界限1.10，残余混杂不能排除；观察性测量误差分析也不能证明修正暴露或调整处方可改善结局。"
    )
)

blocks.append(par("结论", "Heading1"))
for text in [
    "在高完整性记录中，NNC可占修正热卡的36.5%，但eICU中位比例仅4.4%，说明NNC规模高度依赖记录基础设施而非单纯临床实践。",
    "名义热卡的跨类别错分仅6.6%（MIMIC）和2.6%（eICU），方向一致向上，但未达到25%的强效应规模；NNC主要影响阈值附近患者。",
    "EN供给越低，NNC占修正热卡比例越高；两库方向一致，提示能量供给不足者更依赖非营养性来源并承担更高的测量误差。",
    "MIMIC中修正后最低风险点平均移动15.7个百分点、50重插补稳定，但主模型与多数敏感性bootstrap区间跨零，eICU方向相反；不能将最低点解释为临床最佳供能点。",
    "MIMIC中甘油三酯>400 mg/dL、肝酶>3×ULN、PaCO₂和改良SOFA随NNC小幅变化，支持机制合理性；但死亡关联E-value低，eICU阴性对照明显失败，因果解释仍弱。",
    "下一步应优先审计eICU逐院单位与D5W/枸橼酸记录，补充完整SOFA、混合效应、感染和竞争风险结局，并在记录完整的前瞻队列中外部验证；当前不建议依据NNC自动调整EN处方。",
]:
    blocks.append(par(text, "ListBullet"))

blocks.append(par("附录：交付文件说明", "HeadingNoNum"))
blocks.append(
    par(
        "analysis_code目录保存从原始表生成队列、统计分析和报告配置的全部脚本；tables目录保存CSV结果表；figures目录保存PNG图件；results目录保存机器可读JSON结果；work目录包含中间队列、映射表和运行日志。_report_config.json为报告生成配置，可重复执行。"
    )
)

config = {
    "output": str(ROOT / "非营养性热卡_双库分析报告_V2.docx"),
    "pageSetup": {
        "paperSize": "A4",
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
            "majorLatin": "Times New Roman",
            "majorEastAsia": "黑体",
            "minorLatin": "Times New Roman",
            "minorEastAsia": "宋体",
        }
    },
    "styles": [
        {
            "id": "Normal",
            "name": "Normal",
            "fontLatin": "Times New Roman",
            "fontCJK": "宋体",
            "size": 10.5,
            "lineSpacing": 1.5,
            "spaceAfter": 0,
        },
        {
            "id": "Title",
            "name": "Title",
            "fontLatin": "Times New Roman",
            "fontCJK": "黑体",
            "size": 18,
            "bold": True,
            "alignment": "center",
            "lineSpacing": 1.25,
            "spaceAfter": 10,
        },
        {
            "id": "Subtitle",
            "name": "Subtitle",
            "fontLatin": "Times New Roman",
            "fontCJK": "黑体",
            "size": 12,
            "bold": True,
            "alignment": "center",
            "spaceAfter": 5,
        },
        {
            "id": "Meta",
            "name": "Meta",
            "fontLatin": "Times New Roman",
            "fontCJK": "宋体",
            "size": 9.5,
            "italic": True,
            "alignment": "center",
            "spaceAfter": 12,
        },
        {
            "id": "HeadingNoNum",
            "name": "Heading No Number",
            "fontLatin": "Times New Roman",
            "fontCJK": "黑体",
            "size": 15,
            "bold": True,
            "color": "14324B",
            "spaceBefore": 12,
            "spaceAfter": 6,
            "outlineLevel": 0,
        },
        {
            "id": "Heading1",
            "name": "heading 1",
            "fontLatin": "Times New Roman",
            "fontCJK": "黑体",
            "size": 15,
            "bold": True,
            "color": "14324B",
            "spaceBefore": 14,
            "spaceAfter": 6,
            "outlineLevel": 0,
        },
        {
            "id": "Heading2",
            "name": "heading 2",
            "fontLatin": "Times New Roman",
            "fontCJK": "黑体",
            "size": 12,
            "bold": True,
            "color": "194655",
            "spaceBefore": 10,
            "spaceAfter": 4,
            "outlineLevel": 1,
        },
        {
            "id": "BodyText",
            "name": "Body Text",
            "fontLatin": "Times New Roman",
            "fontCJK": "宋体",
            "size": 10.5,
            "lineSpacing": 1.5,
            "firstLineIndent": "2char",
            "spaceAfter": 4,
        },
        {
            "id": "AbstractBody",
            "name": "Abstract Body",
            "fontLatin": "Times New Roman",
            "fontCJK": "宋体",
            "size": 10.5,
            "lineSpacing": 1.4,
            "firstLineIndent": "2char",
            "spaceAfter": 4,
        },
        {
            "id": "Note",
            "name": "Note",
            "fontLatin": "Times New Roman",
            "fontCJK": "宋体",
            "size": 9,
            "italic": True,
            "color": "46505A",
            "spaceBefore": 3,
            "spaceAfter": 5,
        },
        {
            "id": "FigureImage",
            "name": "Figure Image",
            "alignment": "center",
            "spaceBefore": 4,
            "spaceAfter": 3,
        },
        {
            "id": "FigureCaption",
            "name": "Figure Caption",
            "fontLatin": "Times New Roman",
            "fontCJK": "宋体",
            "size": 9,
            "alignment": "center",
            "spaceAfter": 8,
        },
        {
            "id": "TableCaption",
            "name": "Table Caption",
            "fontLatin": "Times New Roman",
            "fontCJK": "宋体",
            "size": 9,
            "bold": True,
            "alignment": "center",
            "spaceBefore": 8,
            "spaceAfter": 3,
        },
        {
            "id": "TableHeader",
            "name": "Table Header",
            "fontLatin": "Times New Roman",
            "fontCJK": "黑体",
            "size": 8.5,
            "bold": True,
            "alignment": "center",
            "lineSpacing": 1,
        },
        {
            "id": "TableBody",
            "name": "Table Body",
            "fontLatin": "Times New Roman",
            "fontCJK": "宋体",
            "size": 8.5,
            "alignment": "center",
            "lineSpacing": 1,
        },
        {
            "id": "ListBullet",
            "name": "List Bullet",
            "fontLatin": "Times New Roman",
            "fontCJK": "宋体",
            "size": 10.5,
            "lineSpacing": 1.4,
            "spaceAfter": 4,
        },
    ],
    "numbering": [
        {
            "levels": [
                {
                    "level": 0,
                    "numFmt": "decimal",
                    "lvlText": "%1",
                    "suff": "tab",
                    "styleId": "Heading1",
                },
                {
                    "level": 1,
                    "numFmt": "decimal",
                    "lvlText": "%1.%2",
                    "suff": "tab",
                    "styleId": "Heading2",
                },
            ]
        },
        {
            "levels": [
                {
                    "level": 0,
                    "numFmt": "bullet",
                    "lvlText": "•",
                    "suff": "tab",
                    "styleId": "ListBullet",
                }
            ]
        },
    ],
    "captions": {
        "Figure": {
            "prefix": "图",
            "bodySeparator": " ",
            "styleId": "FigureCaption",
        },
        "Table": {
            "prefix": "表",
            "bodySeparator": " ",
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

config_path = ROOT / "_report_v2_config.json"
config_path.write_text(json.dumps(config, ensure_ascii=False, indent=2), encoding="utf-8")
print(config_path)
print("blocks", len(blocks))
