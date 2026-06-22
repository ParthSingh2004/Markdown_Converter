from pptx import Presentation
from pathlib import Path
import uuid
from app.converters.base import BaseConverter, ConversionResult, ImageInfo
from app.utils.markdown_builder import MarkdownBuilder
from app.services.image_service import ImageService
from app.services.table_service import TableService

class PPTXConverter(BaseConverter):
    def convert(self, file_path: Path, job_id: str) -> ConversionResult:
        prs = Presentation(file_path)
        builder = MarkdownBuilder()
        images = []
        
        for i, slide in enumerate(prs.slides):
            builder.add_heading(f"Slide {i + 1}", level=1)
            
            code_block_lines = []
            def flush_code_block():
                if code_block_lines:
                    builder.add_code_block("\n".join(code_block_lines))
                    code_block_lines.clear()
            
            for shape in slide.shapes:
                if shape.has_text_frame:
                    is_title = shape.is_placeholder and shape.placeholder_format.idx == 0
                    for paragraph in shape.text_frame.paragraphs:
                        text = paragraph.text.strip()
                        if text:
                            monospace_fonts = {"Courier New", "Consolas", "Monaco", "Menlo", "Lucida Console"}
                            is_code = False
                            if paragraph.runs:
                                is_code = True
                                for run in paragraph.runs:
                                    if run.font and run.font.name and run.font.name not in monospace_fonts:
                                        is_code = False
                                        break
                            
                            if is_code:
                                code_block_lines.append(text)
                                continue
                            else:
                                flush_code_block()
                                
                            if is_title:
                                builder.add_heading(text, level=2)
                            # If it's part of a list
                            elif paragraph.level > 0 or (hasattr(paragraph, "_pPr") and paragraph._pPr is not None and getattr(paragraph._pPr, "buNone", True) is False):
                                builder.add_list([text])
                            else:
                                builder.add_paragraph(text)
                                
                elif shape.has_table:
                    flush_code_block()
                    table_data = []
                    for row in shape.table.rows:
                        row_data = [cell.text_frame.text.replace("\n", " ").strip() for cell in row.cells]
                        table_data.append(row_data)
                    
                    if table_data:
                        md_table = TableService.to_markdown_table(table_data)
                        builder.add_table(md_table)
                        
                elif shape.shape_type == 13:  # 13 is msoPicture
                    flush_code_block()
                    image = shape.image
                    image_bytes = image.blob
                    ext = image.ext
                    img_filename = f"slide_{i+1}_img_{uuid.uuid4().hex[:8]}.{ext}"
                    img_url = ImageService.save_image(image_bytes, img_filename, job_id)
                    builder.add_image(img_url)
                    images.append(ImageInfo(url=img_url))
            
            flush_code_block()
            builder.add_horizontal_rule()
            
        return ConversionResult(
            markdown=builder.build(),
            images=images,
            metadata={"slides": len(prs.slides), "type": "pptx"}
        )
