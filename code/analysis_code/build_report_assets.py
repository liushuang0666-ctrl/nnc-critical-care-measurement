from __future__ import annotations

from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch

plt.rcParams["font.sans-serif"] = ["Microsoft YaHei", "SimHei", "DejaVu Sans"]
plt.rcParams["axes.unicode_minus"] = False


ROOT = Path(__file__).resolve().parents[1]
WORK = ROOT / "work"
FIGURES = ROOT / "figures"
FIGURES.mkdir(exist_ok=True)


def draw_flow(ax, title: str, steps: list[str]) -> None:
    ax.set_axis_off()
    ax.set_title(title, fontsize=13, fontweight="bold", pad=10)
    y_positions = [0.88 - i * 0.15 for i in range(len(steps))]
    box_h = 0.095
    for index, (text, y) in enumerate(zip(steps, y_positions)):
        color = "#DCEAF7" if index not in (1, len(steps) - 1) else "#BFD3E6"
        if index == len(steps) - 1:
            color = "#C7E9C0"
        box = FancyBboxPatch(
            (0.12, y - box_h / 2),
            0.76,
            box_h,
            boxstyle="round,pad=0.01,rounding_size=0.02",
            facecolor=color,
            edgecolor="#315B7D",
            linewidth=1,
        )
        ax.add_patch(box)
        ax.text(0.5, y, text, ha="center", va="center", fontsize=9)
        if index < len(steps) - 1:
            ax.add_patch(
                FancyArrowPatch(
                    (0.5, y - box_h / 2),
                    (0.5, y - 0.15 + box_h / 2),
                    arrowstyle="-|>",
                    mutation_scale=11,
                    color="#315B7D",
                    linewidth=1.1,
                )
            )
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)


mimic_flow = pd.read_csv(WORK / "mimic_cohort_flow.csv")
eicu_flow = pd.read_csv(WORK / "eicu_cohort_flow.csv")
labels = {
    "all_icustays": "全部 ICU stay",
    "first_icu_stay_per_patient": "每位患者首次 ICU stay",
    "adult_first_icu": "成人首次 ICU stay",
    "icu_los_ge_48h": "ICU stay ≥48 h",
    "invasive_ventilation_ge_48h": "有创机械通气 ≥48 h",
    "enteral_or_parenteral_ge_24h": "EN 或 PN ≥24 h",
    "available_body_weight": "有可用体重",
    "available_weight_and_height": "有可用体重和身高",
    "after_protocol_exclusions": "排除烧伤、妊娠和低温治疗等后",
}


def step_texts(flow: pd.DataFrame) -> list[str]:
    return [f"{labels.get(row.step, row.step)}  n={row.n:,}" for row in flow.itertuples()]


fig, axes = plt.subplots(1, 2, figsize=(13, 5.6))
draw_flow(axes[0], "MIMIC-IV v3.1", step_texts(mimic_flow))
draw_flow(axes[1], "eICU-CRD v2.0", step_texts(eicu_flow))
fig.tight_layout()
fig.savefig(FIGURES / "figure1_cohort_flow.png", dpi=220)
plt.close(fig)

feasibility = pd.DataFrame(
    [
        ["NNC规模", "完成", "MIMIC=3,796；eICU=429", "前7日累计热卡；eICU 输液覆盖不足"],
        ["分类错分", "完成", "3×3 混淆矩阵、敏感度/特异度/PPV/NPV、κ、NRI、误差影响IDI", "IDI为暴露测量误差影响模型，不等同临床独立预测"],
        ["EN-NNC耦合", "完成", "Spearman 与 0.25/0.50/0.75 分位回归", "协变量限于可得年龄、BMI和通气时长"],
        ["剂量反应敏感性", "完成", "4节点RCS Logistic；系统敏感性分析", "eICU样本小，部分bootstrap未收敛；最低点区间宽"],
        ["50重MICE", "完成", "IterativeImputer链式插补50次", "插补间SD不替代抽样bootstrap"],
        ["机制性结局", "部分完成", "血糖、甘油三酯、PaCO₂、肝酶、三器官实验室改良SOFA", "新发感染和撤机失败未纳入"],
        ["E-value与阴性对照", "完成", "最高/最低NNC三分位；DVT、骨折", "eICU阴性对照显著反向，提示记录/选择偏倚"],
        ["目标20/30 kcal/kg", "完成", "重分类比例", "H2均未达到25%阈值"],
        ["E-value与阴性对照", "未完成", "需另行建模", "当前未报告因果效应不强行计算"],
    ],
    columns=["分析项", "状态", "已完成内容", "说明"],
)
feasibility.to_csv(ROOT / "tables" / "table6_feasibility_and_deviations.csv", index=False)
