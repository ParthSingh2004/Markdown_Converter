import uuid
import shutil
from pathlib import Path
from fastapi import FastAPI, UploadFile, File, HTTPException
from fastapi.responses import JSONResponse, FileResponse
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware
import asyncio

from app.config import UPLOAD_DIR, OUTPUT_DIR, STATIC_IMAGES_DIR, MAX_UPLOAD_SIZE, SUPPORTED_EXTENSIONS
from app.converters.pdf_converter import PDFConverter
from app.converters.docx_converter import DOCXConverter
from app.converters.pptx_converter import PPTXConverter

app = FastAPI(title="Document to Markdown Converter")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.mount("/static/images", StaticFiles(directory=STATIC_IMAGES_DIR), name="images")
# Frontend will be mounted at the bottom of the file

@app.post("/api/convert")
async def convert_document(file: UploadFile = File(...)):
    if file.size > MAX_UPLOAD_SIZE:
        raise HTTPException(status_code=413, detail="File too large")
        
    ext = Path(file.filename).suffix.lower()
    if ext not in SUPPORTED_EXTENSIONS:
        raise HTTPException(status_code=400, detail=f"Unsupported file type. Allowed: {SUPPORTED_EXTENSIONS}")
        
    job_id = str(uuid.uuid4())
    upload_path = UPLOAD_DIR / f"{job_id}{ext}"
    
    with open(upload_path, "wb") as buffer:
        shutil.copyfileobj(file.file, buffer)
        
    try:
        import time
        start_time = time.time()
        print(f"\n{'='*50}\n[API] ➔ New Job [{job_id}] started: Converting {file.filename} ({file.size} bytes)")

        # Run conversion in a threadpool to not block the event loop
        result = await asyncio.to_thread(_process_conversion, upload_path, ext, job_id)
        
        # Save output markdown
        output_path = OUTPUT_DIR / f"{job_id}.md"
        with open(output_path, "w", encoding="utf-8") as f:
            f.write(result.markdown)
            
        elapsed = time.time() - start_time
        print(f"[API] ✓ Job [{job_id}] completed in {elapsed:.2f} seconds. Output: {output_path.name}")
        print(f"{'='*50}\n")
            
        return {
            "job_id": job_id,
            "markdown": result.markdown,
            "images": [img.__dict__ for img in result.images],
            "metadata": result.metadata
        }
    except Exception as e:
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=f"Conversion failed: {str(e)}")
    finally:
        # Cleanup upload
        if upload_path.exists():
            upload_path.unlink()

def _process_conversion(file_path: Path, ext: str, job_id: str):
    if ext == ".pdf":
        converter = PDFConverter()
    elif ext == ".docx":
        converter = DOCXConverter()
    elif ext == ".pptx":
        converter = PPTXConverter()
    else:
        raise ValueError("Unsupported extension")
        
    return converter.convert(file_path, job_id)

@app.get("/api/download/{job_id}")
async def download_markdown(job_id: str):
    file_path = OUTPUT_DIR / f"{job_id}.md"
    if not file_path.exists():
        raise HTTPException(status_code=404, detail="File not found")
        
    return FileResponse(
        path=file_path, 
        filename=f"converted_{job_id}.md",
        media_type="text/markdown"
    )

# Mount frontend at the root (must be done after API routes so it doesn't intercept them)
app.mount("/", StaticFiles(directory="frontend", html=True), name="frontend")
