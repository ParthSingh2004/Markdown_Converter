from docx import Document
from docx.oxml.table import CT_Tbl
from docx.oxml.text.paragraph import CT_P
from docx.table import _Cell, Table
from docx.text.paragraph import Paragraph
from pathlib import Path
import uuid
import io
import re
from app.converters.base import BaseConverter, ConversionResult, ImageInfo
from app.utils.markdown_builder import MarkdownBuilder
from app.services.image_service import ImageService
from app.services.table_service import TableService

class DOCXConverter(BaseConverter):
    def convert(self, file_path: Path, job_id: str) -> ConversionResult:
        doc = Document(file_path)
        builder = MarkdownBuilder()
        images = []
        
        def iter_block_items(parent):
            """Yield each paragraph and table child within *parent* in document order."""
            if hasattr(parent, "_p"):
                parent_elm = parent._p
            elif hasattr(parent, "_tbl"):
                parent_elm = parent._tbl
            elif hasattr(parent, "element"):
                parent_elm = parent.element
            else:
                return
                
            for child in parent_elm.iterchildren():
                if isinstance(child, CT_P):
                    yield Paragraph(child, parent)
                elif isinstance(child, CT_Tbl):
                    yield Table(child, parent)
                    
        code_block_lines = []
        def flush_code_block():
            if code_block_lines:
                builder.add_code_block("\n".join(code_block_lines))
                code_block_lines.clear()
                    
        for block in iter_block_items(doc):
            if isinstance(block, Paragraph):
                # Handle images in paragraphs
                for run in block.runs:
                    if run.element.xpath(".//pic:pic"):
                        for rel in doc.part.rels.values():
                            if "image" in rel.target_ref:
                                image_bytes = rel.target_part.blob
                                ext = rel.target_ref.split(".")[-1]
                                img_filename = f"docx_img_{uuid.uuid4().hex[:8]}.{ext}"
                                img_url = ImageService.save_image(image_bytes, img_filename, job_id)
                                builder.add_image(img_url)
                                images.append(ImageInfo(url=img_url))
                
                text = block.text.strip()
                if not text:
                    continue
                    
                style_name = block.style.name if block.style else ""
                
                # Check for code blocks
                is_code = False
                if any(k in style_name.lower() for k in ["code", "preformatted", "monospace"]):
                    is_code = True
                elif block.runs:
                    monospace_fonts = {"Courier New", "Consolas", "Lucida Console", "Monaco", "Menlo"}
                    is_code = True
                    for run in block.runs:
                        font_name = run.font.name
                        if not font_name and run.style and run.style.font:
                            font_name = run.style.font.name
                        if font_name not in monospace_fonts:
                            is_code = False
                            break
                            
                if is_code:
                    code_block_lines.append(block.text)
                    continue
                else:
                    flush_code_block()
                
                if style_name.lower().startswith("heading"):
                    m = re.search(r'\d+', style_name)
                    level = min(int(m.group()), 6) if m else 1
                    builder.add_heading(text, level)
                elif "List" in style_name:
                    builder.add_list([text])
                else:
                    # Very basic inline formatting
                    formatted_text = ""
                    for run in block.runs:
                        run_text = run.text
                        if run.bold:
                            run_text = f"**{run_text}**"
                        if run.italic:
                            run_text = f"*{run_text}*"
                        formatted_text += run_text
                    builder.add_paragraph(formatted_text.strip())
                    
            elif isinstance(block, Table):
                flush_code_block()
                table_data = []
                for row in block.rows:
                    row_data = [cell.text for cell in row.cells]
                    table_data.append(row_data)
                
                if table_data:
                    md_table = TableService.to_markdown_table(table_data)
                    builder.add_table(md_table)
                    
        flush_code_block()
        return ConversionResult(
            markdown=builder.build(),
            images=images,
            metadata={"type": "docx"}
        )
