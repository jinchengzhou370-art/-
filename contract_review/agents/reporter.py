from datetime import datetime
from pathlib import Path
from rich.console import Console
from rich.panel import Panel
from rich.text import Text

console = Console()

HTML_TEMPLATE = """<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<title>合同审查报告</title>
<style>
  body {{ font-family: 'Microsoft YaHei', sans-serif; max-width: 900px; margin: 40px auto; padding: 0 20px; color: #333; }}
  h1 {{ color: #1a56db; border-bottom: 3px solid #1a56db; padding-bottom: 10px; }}
  h2 {{ color: #2c3e50; margin-top: 30px; }}
  table {{ width: 100%; border-collapse: collapse; margin: 15px 0; }}
  th, td {{ border: 1px solid #ddd; padding: 10px; text-align: left; font-size: 14px; }}
  th {{ background: #f8f9fa; font-weight: bold; }}
  .high {{ background: #fee; color: #c0392b; font-weight: bold; }}
  .medium {{ background: #fef3cd; color: #856404; }}
  .low {{ background: #e8f5e9; color: #2e7d32; }}
  .score {{ font-size: 24px; font-weight: bold; text-align: center; }}
  .score-box {{ width: 120px; height: 80px; border-radius: 12px; display: flex; align-items: center; justify-content: center; margin: 10px 0; }}
  .meta {{ color: #666; font-size: 13px; }}
  .footer {{ margin-top: 40px; padding-top: 20px; border-top: 1px solid #eee; color: #999; font-size: 12px; }}
</style>
</head>
<body>
<h1>智能合同审查报告</h1>
<div class="meta">
  <p>生成时间：{timestamp}</p>
  <p>审查引擎：Multi-Agent Pipeline v2.1</p>
  <p>审查范围：完整合同（{clause_count} 条条款）</p>
</div>

<h2>综合评分</h2>
<div class="score-box" style="background: {score_color}; color: white;">
  <span class="score">{score}/100</span>
</div>
<p>{score_desc}</p>

<h2>风险摘要</h2>
<table>
  <tr><th>风险等级</th><th>数量</th><th>说明</th></tr>
  <tr><td class="high">高风险</td><td>{high_count}</td><td>需立即修改，涉及重大法律风险</td></tr>
  <tr><td class="medium">中风险</td><td>{med_count}</td><td>建议修改，存在潜在风险</td></tr>
  <tr><td class="low">低风险</td><td>{low_count}</td><td>可保留，部分条款可优化</td></tr>
</table>

<h2>风险明细</h2>
<table>
  <tr><th>#</th><th>条款位置</th><th>风险类别</th><th>等级</th><th>问题描述</th><th>修改建议</th></tr>
  {risk_rows}
</table>

<h2>差异比对</h2>
<table>
  <tr><th>条款</th><th>变更类型</th><th>摘要</th><th>风险影响</th></tr>
  {diff_rows}
</table>

<div class="footer">
  <p>本报告由智能合同审查系统自动生成，仅供参考，不构成法律意见。正式使用前请咨询专业律师。</p>
  <p>Contract Review System © 2026 | Token 消耗: {total_tokens} | 耗时: {elapsed}</p>
</div>
</body>
</html>"""


class ReportGenerator:
    """生成合同审查报告（HTML + PDF）。"""

    def __init__(self):
        self.output_dir = Path("output")
        self.output_dir.mkdir(exist_ok=True)

    def generate_html(
        self, clauses, risks, diffs, elapsed_sec: float = 0, total_tokens: int = 0
    ) -> str:
        high = sum(1 for r in risks if r.risk_level == "high")
        med = sum(1 for r in risks if r.risk_level == "medium")
        low = sum(1 for r in risks if r.risk_level == "low")

        score = max(0, 100 - high * 15 - med * 5 - low * 2)
        if score >= 80:
            score_color, score_desc = "#27ae60", "合同整体风险较低，建议少量修改后签署"
        elif score >= 60:
            score_color, score_desc = "#f39c12", "合同存在中等风险，建议修改后签署"
        else:
            score_color, score_desc = "#e74c3c", "合同风险较高，强烈建议修改后再签署"

        risk_rows_fixed = ""
        for i, r in enumerate(risks, 1):
            level_cn = "高" if r.risk_level == "high" else "中" if r.risk_level == "medium" else "低"
            risk_rows_fixed += (
                f'<tr><td>{i}</td><td>{r.clause_ref}</td>'
                f'<td>{r.category}</td><td class="{r.risk_level}">{level_cn}</td>'
                f'<td>{r.description}</td><td>{r.suggestion}</td></tr>\n'
            )

        diff_rows_fixed = ""
        type_map = {"modified": "修改", "added": "新增", "removed": "删除"}
        impact_map = {"high": "高", "medium": "中", "low": "低"}
        for d in diffs:
            if d.change_type == "same":
                continue
            diff_rows_fixed += (
                f'<tr><td>{d.section}</td>'
                f'<td>{type_map.get(d.change_type, d.change_type)}</td>'
                f'<td>{d.summary}</td>'
                f'<td class="{d.risk_impact}">{impact_map.get(d.risk_impact, d.risk_impact)}</td></tr>\n'
            )

        html = HTML_TEMPLATE.format(
            timestamp=datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            clause_count=len(clauses),
            score=score,
            score_color=score_color,
            score_desc=score_desc,
            high_count=high,
            med_count=med,
            low_count=low,
            risk_rows=risk_rows_fixed,
            diff_rows=diff_rows_fixed,
            total_tokens=f"{total_tokens:,}",
            elapsed=f"{int(elapsed_sec//60)}分{int(elapsed_sec%60)}秒",
        )

        outpath = self.output_dir / "review_report.html"
        outpath.write_text(html, encoding="utf-8")
        return str(outpath.resolve())

    def print_summary(self, clauses, risks, diffs, elapsed_sec, total_tokens):
        console.print()
        high = sum(1 for r in risks if r.risk_level == "high")
        med = sum(1 for r in risks if r.risk_level == "medium")
        score = max(0, 100 - high * 15 - med * 5)
        color = "green" if score >= 80 else "yellow" if score >= 60 else "red"
        summary = Panel(
            f"[bold]综合评分: [{color}]{score}/100[/{color}][/bold]\n"
            f"高风险条款: {high}  中风险: {med}\n"
            f"审查条款: {len(clauses)}  差异变更: {sum(1 for d in diffs if d.change_type != 'same')}\n"
            f"Token 消耗: {total_tokens:,}  总耗时: {int(elapsed_sec//60)}分{int(elapsed_sec%60)}秒",
            title="审查完成",
            border_style="green",
        )
        console.print(summary)
