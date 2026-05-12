import re
from dataclasses import dataclass, field
from typing import Optional
from rich.console import Console

console = Console()


@dataclass
class Clause:
    article: str
    section: str
    content: str
    clause_type: str = "general"
    word_count: int = 0

    def __post_init__(self):
        self.word_count = len(self.content)


class ContractParser:
    """解析合同文件，提取并分类条款。"""

    TYPE_KEYWORDS = {
        "付款与金额": ["金额", "支付", "付款", "预付款", "保证金", "价款", "费用", "总金额"],
        "交付与验收": ["交付", "验收", "安装", "部署", "期限", "逾期未验收"],
        "知识产权": ["知识产权", "专利", "著作权", "商标", "反向工程", "反编译", "转授权"],
        "保密": ["保密", "商业秘密", "技术秘密", "机密", "泄露", "保密义务"],
        "违约责任": ["违约", "违约金", "赔偿", "损失", "不可抗力", "罚款"],
        "争议解决": ["争议", "仲裁", "诉讼", "管辖", "法律适用", "协商"],
        "服务与维护": ["服务", "维护", "支持", "响应", "技术", "升级"],
        "其他": [],
    }

    def __init__(self, filepath: str = None):
        self.filepath = filepath
        self.raw_text = ""
        self.clauses: list[Clause] = []

    def load(self, text: str = None, filepath: str = None) -> str:
        path = filepath or self.filepath
        if path:
            ext = path.rsplit(".", 1)[-1].lower() if "." in path else ""
            if ext == "pdf":
                return self._read_pdf(path)
            elif ext == "docx":
                return self._read_docx(path)
            else:
                with open(path, encoding="utf-8") as f:
                    self.raw_text = f.read()
        elif text:
            self.raw_text = text
        return self.raw_text

    def _read_pdf(self, path: str) -> str:
        try:
            import pdfplumber
            parts = []
            with pdfplumber.open(path) as pdf:
                for page in pdf.pages:
                    t = page.extract_text()
                    if t:
                        parts.append(t)
            self.raw_text = "\n".join(parts)
        except ImportError:
            raise RuntimeError("pdfplumber not installed. pip install pdfplumber")
        return self.raw_text

    def _read_docx(self, path: str) -> str:
        try:
            from docx import Document
            doc = Document(path)
            self.raw_text = "\n".join(p.text for p in doc.paragraphs)
        except ImportError:
            raise RuntimeError("python-docx not installed. pip install python-docx")
        return self.raw_text

    def run(self) -> list[Clause]:
        """解析合同文本，提取和分类所有条款。"""
        text = self.raw_text

        # 按"第X条"拆分条款
        article_pattern = re.compile(
            r"第([一二三四五六七八九十百千\d]+)条\s*(.*?)(?=第[一二三四五六七八九十百千\d]+条|$)",
            re.DOTALL,
        )
        articles = article_pattern.findall(text)

        if not articles:
            # Fallback: split by blank lines
            blocks = [b.strip() for b in text.split("\n\n") if len(b.strip()) > 20]
            for i, block in enumerate(blocks):
                ctype = self._classify(block)
                self.clauses.append(
                    Clause(article=f"条款{i+1}", section="-", content=block, clause_type=ctype)
                )
        else:
            for article_num, body in articles:
                sections = re.split(r"\n(?=\d+\.\d+)", body.strip())
                for sec in sections:
                    sec = sec.strip()
                    if len(sec) < 8:
                        continue
                    # 提取分条编号
                    sec_match = re.match(r"(\d+\.\d+)", sec)
                    sec_id = sec_match.group(1) if sec_match else "-"
                    ctype = self._classify(sec)
                    self.clauses.append(
                        Clause(
                            article=article_num.strip(),
                            section=sec_id,
                            content=sec,
                            clause_type=ctype,
                        )
                    )

        return self.clauses

    def _classify(self, text: str) -> str:
        scores = {}
        for ctype, keywords in self.TYPE_KEYWORDS.items():
            score = sum(1 for kw in keywords if kw in text)
            if score:
                scores[ctype] = score
        return max(scores, key=scores.get) if scores else "其他"

    def print_summary(self):
        """打印解析结果摘要。"""
        from collections import Counter

        type_counts = Counter(c.clause_type for c in self.clauses)
        total_words = sum(c.word_count for c in self.clauses)

        console.print()
        table = _make_table("合同解析结果", ["条款类型", "数量", "占比"])
        for ctype, count in type_counts.most_common():
            pct = f"{count / len(self.clauses) * 100:.1f}%"
            table.add_row(ctype, str(count), pct)
        table.add_row("合计", str(len(self.clauses)), "100%")
        table.add_row("总字数", str(total_words), "")
        console.print(table)


def _make_table(title, columns):
    from rich.table import Table
    from rich.text import Text
    table = Table(title=Text(title, style="bold cyan"))
    for col in columns:
        table.add_column(col, style="green" if col == columns[0] else "white")
    return table
