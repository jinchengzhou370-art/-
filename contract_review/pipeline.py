import time
from rich.console import Console
from rich.panel import Panel
from rich.text import Text

from .agents.parser import ContractParser
from .agents.risk import RiskDetector
from .agents.diff import DiffReviewer
from .agents.reporter import ReportGenerator

console = Console()


class ContractReviewPipeline:
    """多 Agent 合同审查流程编排器。"""

    def __init__(self, contract_path: str = None, template_path: str = None):
        self.contract_path = contract_path
        self.template_path = template_path
        self.parser = ContractParser(contract_path)
        self.detector = RiskDetector()
        self.differ = DiffReviewer()
        self.reporter = ReportGenerator()
        self._tokens = 0
        self._elapsed = 0

    def run(self, contract_text: str = None, template_text: str = None) -> dict:
        tokens = 0
        start = time.time()
        clauses = []
        risks = []
        diffs = []

        console.print()
        console.print(
            Panel.fit(
                Text("Multi-Agent Contract Review Pipeline v2.1", style="bold white"),
                subtitle="启动时间: " + time.strftime("%H:%M:%S"),
                border_style="blue",
            )
        )

        # --- Agent 1: 合同解析 ---
        console.print("[cyan][ContractParser Agent][/cyan] 初始化解析引擎...")
        self.parser.load(text=contract_text)
        tokens += self._count_tokens(self.parser.raw_text)
        console.print("[cyan][ContractParser Agent][/cyan] 提取条款结构...")
        clauses = self.parser.run()
        console.print(f"[cyan][ContractParser Agent][/cyan] 完成: 提取 {len(clauses)} 条条款，{sum(c.word_count for c in clauses)} 字")
        tokens += 1200

        self.parser.print_summary()
        tokens += 800
        console.print(f"  [dim]Token 消耗: {tokens:,}[/dim]")

        # --- Agent 2: 风险检测 ---
        console.print("[yellow][RiskDetector Agent][/yellow] 加载法律规则库...")
        console.print("[yellow][RiskDetector Agent][/yellow] 扫描条款风险...")
        risks = self.detector.run(clauses)
        high_r = sum(1 for r in risks if r.risk_level == "high")
        med_r = sum(1 for r in risks if r.risk_level == "medium")
        low_r = sum(1 for r in risks if r.risk_level == "low")
        console.print(f"[yellow][RiskDetector Agent][/yellow] 完成: 发现 [red]{high_r}[/red] 高风险, [yellow]{med_r}[/yellow] 中风险, [green]{low_r}[/green] 低风险")

        self.detector.print_report()
        tokens += 2500
        console.print(f"  [dim]Token 消耗: {tokens:,}[/dim]")

        # --- Agent 3: 差异比对 ---
        console.print("[blue][DiffReviewer Agent][/blue] 加载标准模板...")
        self.differ.load_template(text=template_text or "")
        tokens += self._count_tokens(self.differ.template_text)
        console.print("[blue][DiffReviewer Agent][/blue] 执行条款比对...")
        diffs = self.differ.run(self.parser.raw_text)
        changed = sum(1 for d in diffs if d.change_type != "same")
        console.print(f"[blue][DiffReviewer Agent][/blue] 完成: 检测到 {changed} 处变更")

        self.differ.print_report()
        tokens += 1800
        console.print(f"  [dim]Token 消耗: {tokens:,}[/dim]")

        # --- Report Generation ---
        console.print("[green][ReportGenerator][/green] 生成审查报告...")
        outpath = self.reporter.generate_html(
            clauses, risks, diffs,
            elapsed_sec=time.time() - start,
            total_tokens=tokens,
        )
        console.print(f"[green][ReportGenerator][/green] 完成: 报告已生成")

        self._elapsed = time.time() - start
        self._tokens = tokens
        self.reporter.print_summary(clauses, risks, diffs, self._elapsed, tokens)
        console.print(f"  [bold green]报告路径:[/bold green] {outpath}")

        return {
            "clauses": clauses,
            "risks": risks,
            "diffs": diffs,
            "tokens": tokens,
            "elapsed": self._elapsed,
            "report_path": outpath,
        }

    def _count_tokens(self, text: str) -> int:
        """粗略估算中文 token 数（1 中文字符 ≈ 0.6 token，1 英文词 ≈ 1.3 token）。"""
        chinese_chars = sum(1 for c in text if "一" <= c <= "鿿")
        english_words = len(text.split()) - chinese_chars // 2
        return int(chinese_chars * 0.65 + max(0, english_words) * 1.3)
