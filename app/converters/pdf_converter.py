import fitz
from pathlib import Path
from PIL import Image
import io
import uuid
from app.converters.base import BaseConverter, ConversionResult, ImageInfo
from app.utils.markdown_builder import MarkdownBuilder
from app.services.image_service import ImageService
from app.services.diagram_service import DiagramService
from app.services.ocr_service import OCRService
from app.services.ollama_service import OllamaService
from app.services.table_service import TableService
import asyncio

class PDFConverter(BaseConverter):
    def convert(self, file_path: Path, job_id: str) -> ConversionResult:
        doc = fitz.open(file_path)
        builder = MarkdownBuilder()
        images = []
        
        # Check if Ollama is available synchronously (just run the event loop)
        try:
            loop = asyncio.get_event_loop()
        except RuntimeError:
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
            
        ollama_available = loop.run_until_complete(OllamaService.is_available())
        
        code_block_lines = []
        def flush_code_block():
            if code_block_lines:
                builder.add_code_block("\n".join(code_block_lines))
                code_block_lines.clear()

        for page_num in range(len(doc)):
            page = doc[page_num]
            
            # Find tables on this page
            page_tables = []
            if hasattr(page, "find_tables"):
                table_finder = page.find_tables()
                if table_finder and table_finder.tables:
                    page_tables = table_finder.tables
            processed_tables = set()
            
            # Process Vector Diagrams
            diagram_rects = []
            drawings = page.get_drawings()
            filtered_drawings = [d for d in drawings if not any(fitz.Rect(t.bbox).intersects(fitz.Rect(d["rect"])) for t in page_tables)]
            
            # Detect horizontal rules (thin wide lines) before filtering
            hr_y_positions = []
            for d in filtered_drawings:
                r = fitz.Rect(d["rect"])
                # Must span >50% page width, be thin, and not be a page border
                if (r.width > page.rect.width * 0.5 and r.height < 8
                        and r.x0 > page.rect.width * 0.05
                        and r.x1 < page.rect.width * 0.95):
                    hr_y_positions.append(r.y0)
            hr_y_positions.sort()
            
            # Exclude thin decorative lines from diagram detection
            # (blockquote bars, underlines, horizontal rules)
            filtered_drawings = [d for d in filtered_drawings 
                                 if not (fitz.Rect(d["rect"]).height < 8 and fitz.Rect(d["rect"]).width > 30)
                                 and not (fitz.Rect(d["rect"]).width < 8 and fitz.Rect(d["rect"]).height > 30)]
            
            if len(filtered_drawings) > 5:
                # Group intersecting drawings
                from typing import List
                clusters: List[fitz.Rect] = []
                for d in filtered_drawings:
                    dr = fitz.Rect(d["rect"])
                    if dr.is_empty or dr.is_infinite or dr.width < 2 or dr.height < 2:
                        continue
                    dr.x0 = max(0, dr.x0 - 20)
                    dr.y0 = max(0, dr.y0 - 20)
                    dr.x1 = min(page.rect.width, dr.x1 + 20)
                    dr.y1 = min(page.rect.height, dr.y1 + 20)
                    
                    matched = False
                    for i, cluster in enumerate(clusters):
                        if cluster.intersects(dr):
                            clusters[i] |= dr
                            matched = True
                            break
                    if not matched:
                        clusters.append(dr)
                
                # Consolidate overlapping clusters
                consolidated = True
                while consolidated:
                    consolidated = False
                    for i in range(len(clusters)):
                        for j in range(i + 1, len(clusters)):
                            if clusters[i].intersects(clusters[j]):
                                clusters[i] |= clusters[j]
                                del clusters[j]
                                consolidated = True
                                break
                        if consolidated:
                            break
                            
                for cluster in clusters:
                    if cluster.width > 50 and cluster.height > 50:
                        diagram_rects.append(cluster)
                        
                        try:
                            pix = page.get_pixmap(clip=cluster, matrix=fitz.Matrix(2, 2))
                            image_bytes = pix.tobytes("png")
                            
                            # Skip Gemini, save the screenshot as a normal image
                            img_filename = f"page_{page_num}_vector_{uuid.uuid4().hex[:8]}.png"
                            img_url = ImageService.save_image(image_bytes, img_filename, job_id)
                            
                            builder.add_image(img_url, "Vector Diagram")
                            images.append(ImageInfo(url=img_url, is_diagram=True))
                        except Exception as e:
                            print(f"Failed to process vector diagram on page {page_num}: {e}")
            
            # Extract text blocks
            flags = fitz.TEXT_PRESERVE_LIGATURES | getattr(fitz, "TEXT_PRESERVE_WHITESPACE", 0) | getattr(fitz, "TEXT_PRESERVE_IMAGES", 2)
            blocks = page.get_text("dict", flags=flags)["blocks"]
            has_text = False
            
            # Compute body size heuristic
            font_sizes = []
            for b in blocks:
                if b.get("type") == 0:
                    for l in b.get("lines", []):
                        for s in l.get("spans", []):
                            font_sizes.append(s["size"])
            unique_sizes = sorted(list(set(font_sizes)), reverse=True)
            body_size = max(set(font_sizes), key=font_sizes.count) if font_sizes else 11
            
            heading_sizes = [s for s in unique_sizes if s > body_size + 0.5]
            h1_size = heading_sizes[0] if len(heading_sizes) > 0 else 999
            h2_size = heading_sizes[1] if len(heading_sizes) > 1 else 999
            h3_size = heading_sizes[2] if len(heading_sizes) > 2 else 999
            
            for block in blocks:
                # Check if block belongs to a table
                intersecting_table_idx = -1
                in_diagram = False
                
                if block.get("type") in (0, 1):
                    block_rect = fitz.Rect(block.get("bbox"))
                    for t_idx, table in enumerate(page_tables):
                        if block_rect.intersects(fitz.Rect(table.bbox)):
                            intersecting_table_idx = t_idx
                            break
                    for d_rect in diagram_rects:
                        if block_rect.intersects(d_rect):
                            in_diagram = True
                            break
                            
                if in_diagram:
                    continue
                
                # Insert horizontal rules at correct y-positions
                block_top = block.get("bbox", [0, 0, 0, 0])[1]
                while hr_y_positions and hr_y_positions[0] < block_top:
                    flush_code_block()
                    builder.add_horizontal_rule()
                    hr_y_positions.pop(0)
                            
                if intersecting_table_idx != -1:
                    if intersecting_table_idx not in processed_tables:
                        processed_tables.add(intersecting_table_idx)
                        flush_code_block()
                        t = page_tables[intersecting_table_idx]
                        extracted = t.extract()
                        if extracted:
                            cleaned_table = []
                            for row in extracted:
                                cleaned_row = []
                                for cell in row:
                                    val = str(cell) if cell is not None else ""
                                    # Fix tick marks that render as \x13
                                    cleaned_row.append(val.replace('\x13', '✓'))
                                cleaned_table.append(cleaned_row)
                            builder.add_table(TableService.to_markdown_table(cleaned_table))
                    continue

                if block.get("type") == 0:  # Text block
                    has_text = True
                    text = ""
                    is_code = True
                    max_size = 0
                    is_bold = False
                    
                    monospace_fonts = {"Courier", "Consolas", "Monaco", "Menlo", "Lucida Console", "Liberation Mono"}
                    
                    for line in block.get("lines", []):
                        for span in line.get("spans", []):
                            span_text = span.get("text", "")
                            max_size = max(max_size, span.get("size", 0))
                            font_name = span.get("font", "")
                            
                            if not any(mono.lower() in font_name.lower() for mono in monospace_fonts):
                                is_code = False
                                
                            span_flags = span.get("flags", 0)
                            if span_flags & 16:
                                span_text = f"**{span_text.strip()}** " if span_text.strip() else span_text
                                is_bold = True
                            elif span_flags & 2:
                                span_text = f"*{span_text.strip()}* " if span_text.strip() else span_text
                            
                            # Superscript / Subscript detection via font size
                            span_size = span.get("size", 0)
                            if (span_text.strip() and span_size > 0
                                    and span_size < body_size * 0.8
                                    and not any(mono.lower() in font_name.lower() for mono in monospace_fonts)):
                                if span_flags & 1:  # PyMuPDF superscript flag
                                    span_text = f"^{span_text.strip()}^"
                                else:  # Small text without superscript flag → subscript
                                    span_text = f"~{span_text.strip()}~"
                                
                            text += span_text
                        text += "\n"
                    
                    if is_code:
                        if text.strip():
                            code_block_lines.append(text.rstrip('\n'))
                        continue
                    else:
                        text = text.strip()
                        if not text:
                            continue
                        flush_code_block()
                        
                        # List detection
                        import re
                        ordered_match = re.match(r"^(\d+)\.\s+(.*)", text, re.DOTALL)
                        if ordered_match:
                            builder.add_list([ordered_match.group(2).strip()], ordered=True)
                            continue
                        if re.match(r"^(\x13|■|⬛|◼|•|\-|\*)\s+", text):
                            text = re.sub(r"^(\x13|■|⬛|◼)\s+", "[ ] ", text)
                            text = re.sub(r"^(•|\-|\*)\s+", "", text)
                            builder.add_list([text])
                            continue
                            
                        if max_size >= h1_size - 0.1:
                            builder.add_heading(text, level=1)
                        elif max_size >= h2_size - 0.1:
                            builder.add_heading(text, level=2)
                        elif max_size >= h3_size - 0.1:
                            builder.add_heading(text, level=3)
                        elif max_size >= body_size * 1.2 or (is_bold and max_size > body_size):
                            builder.add_heading(text, level=4)
                        else:
                            builder.add_paragraph(text)
                            
                elif block.get("type") == 1:  # Image block
                    flush_code_block()
                    img_dict = block
                    try:
                        image_bytes = img_dict.get("image")
                        if not image_bytes:
                            continue
                        ext = img_dict.get("ext", "png")
                        img_filename = f"page_{page_num}_img_{uuid.uuid4().hex[:8]}.{ext}"
                        
                        # Check if it's a diagram using the local filter
                        is_diagram = ImageService.is_likely_diagram(image_bytes)
                        
                        # Save the image locally (bypassing Gemini entirely)
                        img_url = ImageService.save_image(image_bytes, img_filename, job_id)
                        
                        alt_text = "Diagram from page" if is_diagram else "Image from page"
                        builder.add_image(img_url, f"{alt_text} {page_num}")
                        images.append(ImageInfo(url=img_url, is_diagram=is_diagram))
                        
                    except Exception as e:
                        print(f"Failed to extract image on page {page_num}: {e}")
            
            # If no text blocks found, it might be a scanned PDF
            if not has_text:
                try:
                    pix = page.get_pixmap()
                    img = Image.open(io.BytesIO(pix.tobytes("png")))
                    raw_text = OCRService.extract_text(img)
                    
                    if raw_text:
                        if ollama_available:
                            cleaned_text = loop.run_until_complete(OllamaService.cleanup_ocr_text(raw_text))
                            builder.add_paragraph(cleaned_text)
                        else:
                            builder.add_paragraph(raw_text)
                except Exception as e:
                    print(f"Failed to process scanned page {page_num}: {e}")

            # Output any remaining tables
            for t_idx, t in enumerate(page_tables):
                if t_idx not in processed_tables:
                    flush_code_block()
                    extracted = t.extract()
                    if extracted:
                        cleaned_table = []
                        for row in extracted:
                            cleaned_row = []
                            for cell in row:
                                val = str(cell) if cell is not None else ""
                                cleaned_row.append(val.replace('\x13', '✓'))
                            cleaned_table.append(cleaned_row)
                        builder.add_table(TableService.to_markdown_table(cleaned_table))

            # Insert any remaining horizontal rules detected from drawings
            while hr_y_positions:
                flush_code_block()
                builder.add_horizontal_rule()
                hr_y_positions.pop(0)

        flush_code_block()
        num_pages = len(doc)
        doc.close()
        return ConversionResult(
            markdown=builder.build(),
            images=images,
            metadata={"pages": num_pages, "type": "pdf"}
        )
