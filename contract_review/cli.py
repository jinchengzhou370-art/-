"""CLI 入口——智能合同审查系统。"""

import sys
import time
from pathlib import Path
from rich.console import Console
from rich.panel import Panel
from rich.text import Text

from .pipeline import ContractReviewPipeline
from .demo import DEMO_CONTRACT, TEMPLATE_CONTRACT

console = Console()


def main():
    args = sys.argv[1:]

    # 帮助
    if "--help" in args or "-h" in args:
        print_help()
        return

    # Demo 模式
    if "--demo" in args or not args:
        run_demo()
        return

    # 文件模式
    contract_path = None
    template_path = None

    for a in args:
        if a.startswith("--template="):
            template_path = a.split("=", 1)[1]
        elif not a.startswith("--"):
            contract_path = a

    if not contract_path:
        console.print("[red]请指定合同文件路径，或使用 --demo 运行演示[/red]")
        return

    pipeline = ContractReviewPipeline(contract_path, template_path)
    pipeline.run()


def run_demo():
    """Demo 模式：用内置示例合同运行完整流程。"""
    console.clear()
    console.print(
        Panel.fit(
            Text("""\
智能合同审查系统 — Multi-Agent Pipeline

基于 Claude Agent SDK 的多 Agent 协作架构
合同解析 → 风险识别 → 差异比对 → 报告生成\
""", style="bold cyan", justify="center"),
            border_style="cyan",
        )
    )

    if not DEMO_CONTRACT.strip():
        console.print("[red]Demo 合同为空，请检查 demo.py[/red]")
        return

    pipeline = ContractReviewPipeline()
    result = pipeline.run(
        contract_text=DEMO_CONTRACT,
        template_text=TEMPLATE_CONTRACT,
    )

    console.print()
    console.print("[bold green][OK] 审查完成！[/bold green] 报告已保存到 output/ 目录")


def print_help():
    console.print(
        """
[bold cyan]智能合同审查系统[/bold cyan] — Multi-Agent Pipeline v2.1

[bold]用法:[/bold]
  python -m contract_review.cli [选项] [合同文件路径]

[bold]选项:[/bold]
  --demo              使用内置演示合同运行完整流程
  --template=FILE     指定标准合同模板路径（用于差异比对）
  -h, --help          显示此帮助信息

[bold]示例:[/bold]
  python -m contract_review.cli --demo
  python -m contract_review.cli contract.pdf --template=template.docx
  python -m contract_review.cli contract.docx

[bold]支持格式:[/bold] PDF, DOCX, TXT
"""
    )


if __name__ == "__main__":
    main()
