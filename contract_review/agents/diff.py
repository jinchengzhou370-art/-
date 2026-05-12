import difflib
from dataclasses import dataclass
from rich.console import Console
from rich.table import Table
from rich.text import Text
from rich.panel import Panel

console = Console()


@dataclass
class DiffResult:
    section: str
    change_type: str  # added, removed, modified, same
    old_text: str
    new_text: str
    risk_impact: str = ""
    summary: str = ""


class DiffReviewer:
    """对比当前合同与标准模板 / 历史版本的差异。"""

    def __init__(self):
        self.results: list[DiffResult] = []
        self.template_text = ""

    def load_template(self, text: str = None, filepath: str = None):
        if filepath:
            with open(filepath, encoding="utf-8") as f:
                self.template_text = f.read()
        elif text:
            self.template_text = text
        return self.template_text

    def run(self, contract_text: str, template_text: str = None) -> list[DiffResult]:
        template = template_text or self.template_text
        if not template:
            raise ValueError("需要加载模板合同才能进行比对")

        # 按"第X条"拆分两个版本
        contract_articles = self._split_articles(contract_text)
        template_articles = self._split_articles(template)

        all_articles = set(contract_articles.keys()) | set(template_articles.keys())

        for art in sorted(all_articles, key=self._art_sort_key):
            c_text = contract_articles.get(art, "")
            t_text = template_articles.get(art, "")

            if not c_text:
                self.results.append(
                    DiffResult(
                        section=f"第{art}条",
                        change_type="removed",
                        old_text=t_text[:100],
                        new_text="",
                        summary=f"模板中第{art}条在合同中缺失",
                        risk_impact="high",
                    )
                )
            elif not t_text:
                self.results.append(
                    DiffResult(
                        section=f"第{art}条",
                        change_type="added",
                        old_text="",
                        new_text=c_text[:100],
                        summary=f"合同中新增第{art}条（模板中不存在）",
                        risk_impact="medium",
                    )
                )
            elif c_text != t_text:
                diff_ratio = difflib.SequenceMatcher(None, t_text, c_text).ratio()
                impact = "high" if diff_ratio < 0.6 else "medium" if diff_ratio < 0.85 else "low"
                self.results.append(
                    DiffResult(
                        section=f"第{art}条",
                        change_type="modified",
                        old_text=t_text[:100],
                        new_text=c_text[:100],
                        summary=f"内容变更（相似度 {diff_ratio:.0%}）",
                        risk_impact=impact,
                    )
                )
            else:
                self.results.append(
                    DiffResult(
                        section=f"第{art}条",
                        change_type="same",
                        old_text="",
                        new_text="",
                        summary="与模板一致",
                    )
                )

        return self.results

    def _split_articles(self, text: str) -> dict:
        import re
        result = {}
        pattern = re.compile(
            r"第([一二三四五六七八九十百千\d]+)条\s*[^\n]*\n?(.*?)(?=第[一二三四五六七八九十百千\d]+条|$)|第([一二三四五六七八九十百千\d]+)条[^\n]*",
            re.DOTALL,
        )
        for m in pattern.finditer(text):
            num = m.group(1) or m.group(3)
            body = (m.group(2) or "").strip()
            if num and body:
                result[num] = body
        return result

    def _art_sort_key(self, art):
        import re
        m = re.match(r"([\d一二三四五六七八九十百千]+)", art)
        if not m:
            return 0
        s = m.group(1)
        if s.isdigit():
            return int(s)
        mapping = dict(zip("一二三四五六七八九十", range(1, 11)))
        return mapping.get(s, 100)

    def print_report(self):
        console.print()
        changed = [r for r in self.results if r.change_type != "same"]
        same = sum(1 for r in self.results if r.change_type == "same")

        if not changed:
            console.print("[green][OK] 合同与模板完全一致[/green]")
            return

        table = Table(title=Text("差异比对结果", style="bold blue"))
        table.add_column("条款")
        table.add_column("变更类型")
        table.add_column("相似度/摘要")
        table.add_column("风险影响")

        for r in changed:
            ctype_color = {
                "modified": "yellow",
                "added": "green",
                "removed": "red",
            }.get(r.change_type, "white")
            ctype_label = {
                "modified": "修改",
                "added": "新增",
                "removed": "删除",
            }.get(r.change_type, r.change_type)

            impact_color = {"high": "red", "medium": "yellow", "low": "green"}[r.risk_impact]
            impact_label = {"high": "高", "medium": "中", "low": "低"}[r.risk_impact]

            table.add_row(
                r.section,
                f"[{ctype_color}]{ctype_label}[/{ctype_color}]",
                r.summary,
                f"[{impact_color}]{impact_label}[/{impact_color}]",
            )

        console.print(table)

        stats = Table(title=Text("差异统计", style="bold"))
        stats.add_column("指标", style="bold")
        stats.add_column("数值")
        stats.add_row("变更总数", str(len(changed)))
        stats.add_row("一致条款", str(same))
        stats.add_row("高风险变更", str(sum(1 for r in changed if r.risk_impact == "high")))
        stats.add_row("中风险变更", str(sum(1 for r in changed if r.risk_impact == "medium")))
        console.print(stats)
