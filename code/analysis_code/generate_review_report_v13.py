from __future__ import annotations

from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (
    SimpleDocTemplate,
    Paragraph,
    Spacer,
    Table,
    TableStyle,
    PageBreak,
)


ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "三审核对与修正报告_V13.pdf"

pdfmetrics.registerFont(
    TTFont("YaHei", r"C:\Windows\Fonts\msyh.ttc", subfontIndex=0)
)
pdfmetrics.registerFont(TTFont("SimHei", r"C:\Windows\Fonts\simhei.ttf"))

styles = {
    "title": ParagraphStyle(
        "title", fontName="SimHei", fontSize=17, leading=23,
        alignment=TA_CENTER, textColor=colors.HexColor("#603341"),
        spaceAfter=8,
    ),
    "subtitle": ParagraphStyle(
        "subtitle", fontName="YaHei", fontSize=9, leading=13,
        alignment=TA_CENTER, textColor=colors.HexColor("#444444"),
        spaceAfter=12,
    ),
    "h1": ParagraphStyle(
        "h1", fontName="SimHei", fontSize=13, leading=18,
        textColor=colors.HexColor("#603341"), spaceBefore=10,
        spaceAfter=5, keepWithNext=1,
    ),
    "h2": ParagraphStyle(
        "h2", fontName="SimHei", fontSize=10.5, leading=15,
        textColor=colors.black, spaceBefore=8, spaceAfter=3,
        keepWithNext=1,
    ),
    "body": ParagraphStyle(
        "body", fontName="YaHei", fontSize=9, leading=14,
        textColor=colors.HexColor("#333333"), alignment=TA_LEFT,
        spaceAfter=4,
    ),
    "finding": ParagraphStyle(
        "finding", fontName="YaHei", fontSize=8.6, leading=13,
        textColor=colors.HexColor("#222222"), spaceAfter=3,
    ),
}


def P(text: str, style: str = "body") -> Paragraph:
    return Paragraph(text, styles[style])


story = [
    P("非营养性热卡双库分析报告 V12 三审核对与修正报告", "title"),
    P("审查对象：非营养性热卡_双库分析报告_V12.docx<br/>修正结果：非营养性热卡_双库分析报告_V13.docx<br/>审查日期：2026-12-20", "subtitle"),
    P("审查设置与边界", "h1"),
    P(
        "本报告按三种不同视角依次执行：审稿人1核对全文数值、方法、图表引用、参考文献序号和DOI；审稿人2核对逻辑链、跨段一致性与因果措辞；审稿人3核对可复现性、图注、表图源数据和最终文档质量。三份报告在同一共享上下文中完成，因此不能视为严格互盲，但每轮采用独立检查清单。"
    ),
    P("审稿人1：数值、方法、图表与参考文献", "h1"),
    P("总体意见", "h2"),
    P(
        "稿件的样本量、主要比例、ICC、Bland-Altman偏差、重分类、κ、Spearman相关、样条最低点、bootstrap区间、机制性结局、E-value、MICE和回归校准数值均与results目录中的机器可读结果一致。40篇文献均为PubMed真实条目，DOI全部通过Crossref解析，正文首次引用顺序为1至40，每处1至2篇且每篇仅引用一次。"
    ),
    P("Major Concerns", "h2"),
    P(
        "<b>R1-M1 标题对剂量反应结果的表述过强。</b>原题使用“Biases ... and the Energy–Outcome Dose–Response”，容易被理解为已证明修正NNC会重塑剂量反应。正文和bootstrap结果并不支持这一确定性表述。V13已将标题改为“Non-Nutritional Energy and the Energy–Outcome Dose–Response in Critically Ill Adults: A Dual-Database Measurement-Error Study”。"
    ),
    P("Minor Comments", "h2"),
    P(
        "<b>R1-m1 标点错误。</b>连续误差段将eICU偏差和限值写成“(0.048. Limits -0.101 to 0.198)”。V13已改为分号连接“(0.048; limits -0.101 to 0.198)”。"
    ),
    P("核验记录", "h2"),
    [
        P("• Abstract、Results与表格中的3796、429、36.5%、4.4%、6.6%、2.6%、ρ=-0.716/-0.280、ICC=0.711/0.952、OR=0.803和E-value=1.62/1.10均与源结果一致。", "finding"),
        P("• Table 1至Table 5、Figure 1至Figure 13及Supplementary Table S1至S9均在正文中明确引用。", "finding"),
        P("• 40条Reference Entry连续编号1至40，均含DOI；40个DOI在reference_verification_40.csv中均显示Crossref状态成功。", "finding"),
        P("• V12到V13的701个数字字符序列计数完全相同，没有新增、删除或改动统计值。", "finding"),
    ],
    PageBreak(),
    P("审稿人2：逻辑链、解释与因果措辞", "h1"),
    P("总体意见", "h2"),
    P(
        "V12已形成“NNC规模—分类错分—EN-NNC结构依赖—剂量反应不确定性—机制与特异性”的完整证据链。需要修正的主要是对少数结果的过度命名，以及研究定位段落在讨论中的位置。"
    ),
    P("Major Concerns", "h2"),
    P(
        "<b>R2-M1 将亚组直接称为“four distinct phenotypes”。</b>这些亚组是描述性分层，并未进行聚类、验证或生物学表型确认。V13改为“four descriptive exposure patterns”，并将后续“The phenotypes imply”改为“These patterns imply”。"
    ),
    P(
        "<b>R2-M2 将不存在单调趋势写成“temporal stability”。</b>MIMIC的ρ=0.075、P=0.509只说明没有明显单调趋势，不能证明时间上稳定。V13将小节标题改为“Temporal pattern and hierarchical variation”，并改写为“showed no clear monotonic trend”；讨论中同时将“Temporal stability”改为对无单调趋势的谨慎表述。"
    ),
    P("Minor Comments", "h2"),
    P(
        "<b>R2-m1 “valid for dose–response modeling”措辞过强。</b>V13改为“whether the continuous exposure ranking is accurately represented”，使结论限于测量误差表征。"
    ),
    P(
        "<b>R2-m2 文献定位段位置不当。</b>关于指南和能量试验的两段原位于Limitations之后、Conclusions之前。V13将其移至“Position within current evidence”小节，并放在Clinical and research implications之前。"
    ),
    P("逻辑核验", "h2"),
    [
        P("• “错分规模有限”与“连续尺度误差较大”并不矛盾，正文已通过阈值距离和连续ICC分别解释。", "finding"),
        P("• “回归校准提示无明显线性死亡斜率”与“样条最低点不确定”被分别讨论，未互相替代。", "finding"),
        P("• eICU-CRD阴性对照反向被用作记录和选择偏倚证据，未被写成生物学保护效应。", "finding"),
        P("• 所有因果性、临床处方和治疗效应结论均保持在观察性测量误差设计允许的范围内。", "finding"),
    ],
    PageBreak(),
    P("审稿人3：可复现性、图表与写作完整性", "h1"),
    P("总体意见", "h2"),
    P(
        "V12包含13幅R图、14张表、完整图注、来源数据和机器可读结果。V13主要修复语法碎片、冗余修辞并确认图表和嵌入图像未受审稿修改影响。"
    ),
    P("Major Concerns", "h2"),
    P(
        "<b>R3-M1 Strengths段含多个无主语句子片段。</b>原段连续使用“Develops... Evaluates... Quantifies... Uses...”等片段。V13改写为单一完整句，主语保持为“The study”，列举内容与数字不变。"
    ),
    P("Minor Comments", "h2"),
    P(
        "<b>R3-m1 结论首句含修辞词“real”。</b>V13改为“quantifiable and structurally patterned component”，保持原意并去除口语化强调。"
    ),
    P("可复现性核验", "h2"),
    [
        P("• 13幅嵌入图与R生成的PNG哈希一致；图注与R图的面板、颜色、点大小、参考线和置信区间定义一致。", "finding"),
        P("• 5张主表、9张补充表及13个图号均在正文中有对应指引。", "finding"),
        P("• V12至V13的表格单元格内容完全一致，13幅图像哈希完全一致。", "finding"),
        P("• V13通过OOXML结构校验，Word实际分页38页。", "finding"),
    ],
    P("三审综合结论", "h1"),
    P(
        "已确认并修正的确定性问题共8项：标题过度表述、标点错误、时间稳定性过度解释、表型过度命名、暴露效度措辞过强、研究定位段位置不当、Strengths语法碎片及结论修辞。修正后未发现新的数值冲突、图表错引或文献编号错误。"
    ),
    P(
        "仍保留的研究边界包括：MIMIC缺少营养师处方目标；eICU对D5W、枸橼酸和TPN记录不完整；严重度采用三器官实验室改良SOFA；感染、撤机失败和竞争风险未进入最终模型；E-value较低；观察性设计不能证明修正NNC可改善结局。这些问题已在Limitations中披露，不阻止方法学研究的核心结论，但限制临床因果解释。"
    ),
    P(
        "建议投稿前由作者补齐基金、作者贡献和最终署名信息，并由作者确认代码仓库链接、数据使用声明和目标期刊格式。三审本身不构成期刊编辑决定。"
    ),
]

doc = SimpleDocTemplate(
    str(OUT),
    pagesize=A4,
    rightMargin=20 * mm,
    leftMargin=20 * mm,
    topMargin=18 * mm,
    bottomMargin=18 * mm,
    title="三审核对与修正报告 V13",
    author="Review audit",
)


def footer(canvas, doc):
    canvas.saveState()
    canvas.setFont("YaHei", 7.5)
    canvas.setFillColor(colors.HexColor("#555555"))
    canvas.drawString(20 * mm, 10 * mm, "非营养性热卡双库分析报告 V12 三审记录")
    canvas.drawRightString(A4[0] - 20 * mm, 10 * mm, f"第 {doc.page} 页")
    canvas.restoreState()


flat_story = []
for item in story:
    if isinstance(item, list):
        flat_story.extend(item)
    else:
        flat_story.append(item)
doc.build(flat_story, onFirstPage=footer, onLaterPages=footer)
print(OUT)
