class TableService:
    @staticmethod
    def to_markdown_table(rows: list[list[str]]) -> str:
        if not rows:
            return ""

        markdown_rows = []
        for i, row in enumerate(rows):
            # Clean newlines within cells
            cleaned_row = [str(cell).replace("\n", " ").strip() if cell else "" for cell in row]
            
            # Propagate spanning headers for the first row
            if i == 0:
                for j in range(1, len(cleaned_row)):
                    if not cleaned_row[j] and cleaned_row[j-1]:
                        cleaned_row[j] = cleaned_row[j-1]
                        
            markdown_rows.append("| " + " | ".join(cleaned_row) + " |")

            # Add header separator
            if i == 0:
                separator = "| " + " | ".join(["---"] * len(row)) + " |"
                markdown_rows.append(separator)

        return "\n".join(markdown_rows) + "\n"
