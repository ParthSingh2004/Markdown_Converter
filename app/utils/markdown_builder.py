class MarkdownBuilder:
    def __init__(self):
        self.lines = []

    def add_heading(self, text: str, level: int = 1):
        self.lines.append(f"\n{'#' * level} {text}\n")

    def add_paragraph(self, text: str):
        self.lines.append(f"{text}\n")

    def add_blockquote(self, text: str, level: int = 1):
        prefix = "> " * level
        for line in text.strip().split("\n"):
            self.lines.append(f"{prefix}{line}")
        self.lines.append("")

    def add_code_block(self, code: str, lang: str = ""):
        if not lang:
            c = code.lower()
            if "#!/bin/bash" in c or "#!/usr/bin/env bash" in c or "echo " in c:
                lang = "bash"
            elif "import " in c and ("def " in c or "class " in c or "np." in c):
                lang = "python"
            elif "select " in c and "from " in c:
                lang = "sql"
            elif "{" in c and '"' in c and ":" in c:
                lang = "json"
        self.lines.append(f"```{lang}\n{code.strip()}\n```\n")

    def add_image(self, url: str, alt_text: str = "image"):
        self.lines.append(f"![{alt_text}]({url})\n")



    def add_mermaid(self, code: str):
        self.lines.append("```mermaid\n" + code.strip() + "\n```\n")

    def add_table(self, markdown_table_str: str):
        self.lines.append(f"{markdown_table_str}\n")

    def add_horizontal_rule(self):
        self.lines.append("---\n")

    def add_list(self, items: list[str], ordered: bool = False):
        for i, item in enumerate(items):
            prefix = f"{i + 1}." if ordered else "-"
            self.lines.append(f"{prefix} {item}")
        self.lines.append("")

    def build(self) -> str:
        import unicodedata
        return unicodedata.normalize("NFC", "\n".join(self.lines))
