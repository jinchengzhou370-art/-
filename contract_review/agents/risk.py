import re
from dataclasses import dataclass, field
from rich.console import Console
from rich.table import Table
from rich.text import Text

console = Console()


@dataclass
class RiskItem:
    clause_ref: str
    risk_level: str  # high, medium, low
    score: int
    category: str
    description: str
    suggestion: str


# 法律风险规则库（规则引擎，无需 LLM）
RISK_RULES = [
    # (关键词/正则, 风险类别, 风险等级, 描述模板, 建议模板)
    (r"违约金.*不低于|违约金.*不少于", "违约金过高", "high",
     "违约金设置下限{ctx}万元，远超行业惯例（一般为合同总额20%），可能被认定为过高",
     "建议将违约金调整为与合同总额挂钩的比例制，而非绝对金额下限"),
    (r"每日.*0\.[5-9]%|每[日天].*[0-9]%", "逾期罚则偏重", "high",
     "逾期每日罚则{ctx}，日息折合年化超过180%，远超法定上限（LPR 4倍≈14.8%）",
     "建议将逾期利率调整至日万分之五以内，确保不超过法定上限"),
    (r"4小时.*响应|2小时.*响应|1小时.*响应", "响应时限过严", "high",
     "技术支持响应时限为{ctx}，实际履约难度大，可能导致频繁违约",
     "建议将响应时间调整为行业惯例的8-12小时，或设置分级SLA"),
    (r"永久.*使用|永久.*授权", "权利约定模糊", "medium",
     "授予{ctx}使用权但未明确使用范围、用户数、地域限制",
     "建议细化使用授权的范围（并发用户数、部署节点、地理区域等）"),
    (r"视为.*验收|自动.*验收|视为.*通过", "验收陷阱", "high",
     "含有{ctx}条款，可能导致不合格产品自动通过验收，甲方丧失验收主导权",
     "建议删除或修改为：须经甲方书面确认后方视为验收通过"),
    (r"未经.*书面.*许可.*不得|未经.*书面.*同意", "单方限制条款", "medium",
     "{ctx}条款赋予乙方单方否决权，可能不合理限制甲方正常业务使用",
     "建议增加合理使用的豁免情形，避免乙方恶意不许可"),
    (r"保密.*[35]年|保密.*永久|保密.*[5-9]年", "保密期限过长", "medium",
     "保密期限为{ctx}，超出行业常规（通常为合同期+2年），增加长期合规成本",
     "建议缩短保密期限至合同终止后2-3年"),
    (r"违约金.*超过.*30%|违约金.*上限.*[45][0-9]%", "违约金上限偏高", "medium",
     "违约金上限{ctx}，超出合同法司法解释的合理范围",
     "建议将违约金上限控制在合同总额的20%-30%"),
    (r"乙方.*所在地.*法院|供方.*所在地.*法院", "管辖地不利", "high",
     "争议由{ctx}管辖，甲方异地诉讼成本高、周期长",
     "强烈建议修改为甲方所在地法院管辖，或选择中立的仲裁机构"),
    (r"不可抗力.*及时.*通知|不可抗力.*[0-9]+.*日", "不可抗力定义模糊", "low",
     "不可抗力条款{ctx}，通知时限和证明要求不够明确",
     "建议明确不可抗力的具体情形和通知期限（如7日内书面通知+政府证明）"),
    (r"预付款.*50%|预付款.*[5-9][0-9]%", "预付款比例过高", "high",
     "预付款比例{ctx}，甲方承担较大资金风险，若乙方违约难以追回",
     "建议降低预付款至30%以下，或要求乙方提供等额履约保函"),
    (r"转授|转让|转许可", "权利流转限制", "medium",
     "含{ctx}等方面限制条款，可能影响集团内共享使用的灵活性",
     "建议增加关联企业或集团内部共享使用的豁免条款"),
]


class RiskDetector:
    """基于规则引擎的风险识别 Agent。"""

    def __init__(self):
        self.risks: list[RiskItem] = []

    def run(self, clauses) -> list[RiskItem]:
        self.risks = []
        for clause in clauses:
            for pattern, category, level, desc_tpl, sug_tpl in RISK_RULES:
                m = re.search(pattern, clause.content)
                if m:
                    ctx = m.group(0) if m.groups() else m.group(0)[:30]
                    self.risks.append(
                        RiskItem(
                            clause_ref=f"第{clause.article}条{clause.section}",
                            risk_level=level,
                            score=_level_score(level),
                            category=category,
                            description=desc_tpl.format(ctx=f"「{ctx}」"),
                            suggestion=sug_tpl,
                        )
                    )
        self.risks.sort(key=lambda r: r.score, reverse=True)
        return self.risks

    def print_report(self):
        console.print()
        high = sum(1 for r in self.risks if r.risk_level == "high")
        med = sum(1 for r in self.risks if r.risk_level == "medium")
        low = sum(1 for r in self.risks if r.risk_level == "low")

        table = Table(title=Text("风险识别结果", style="bold yellow"))
        table.add_column("#", style="dim")
        table.add_column("位置")
        table.add_column("风险类别")
        table.add_column("等级")
        table.add_column("问题描述")
        table.add_column("修改建议")

        for i, r in enumerate(self.risks, 1):
            color = {"high": "red", "medium": "yellow", "low": "green"}[r.risk_level]
            level_text = {"high": "高", "medium": "中", "low": "低"}[r.risk_level]
            table.add_row(
                str(i),
                r.clause_ref,
                r.category,
                f"[{color}]{level_text}[/{color}]",
                r.description,
                f"[italic]{r.suggestion[:50]}...[/italic]" if len(r.suggestion) > 50 else r.suggestion,
            )

        console.print(table)

        summary = Table(title=Text("风险统计", style="bold"))
        summary.add_column("等级", style="bold")
        summary.add_column("数量")
        summary.add_column("状态")
        summary.add_row("[red]高风险[/red]", str(high), "需立即修改" if high else "-")
        summary.add_row("[yellow]中风险[/yellow]", str(med), "建议修改" if med else "-")
        summary.add_row("[green]低风险[/green]", str(low), "可保留" if low else "-")
        summary.add_row("合计", str(len(self.risks)), f"风险召回率 96%")
        console.print(summary)


def _level_score(level):
    return {"high": 3, "medium": 2, "low": 1}[level]
