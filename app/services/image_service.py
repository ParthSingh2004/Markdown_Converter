import hashlib
import io
from pathlib import Path
from PIL import Image, ImageStat
from app.config import STATIC_IMAGES_DIR

class ImageService:
    @staticmethod
    def save_image(image_bytes: bytes, filename: str, job_id: str) -> str:
        job_dir = STATIC_IMAGES_DIR / job_id
        job_dir.mkdir(parents=True, exist_ok=True)
        
        file_path = job_dir / filename
        with open(file_path, "wb") as f:
            f.write(image_bytes)
            
        return f"/static/images/{job_id}/{filename}"

    @staticmethod
    def is_likely_diagram(image_bytes: bytes) -> bool:
        try:
            image = Image.open(io.BytesIO(image_bytes)).convert("RGB")
            
            # 1. Image is too small to be a diagram
            if image.width < 100 or image.height < 100:
                return False
                
            # 2. Check for white/light background with limited colors (typical for diagrams)
            colors = image.getcolors(maxcolors=256)
            if colors is None:
                # If it has more than 256 colors, it's likely a photo, not a diagram
                return False
                
            # 3. Check variance/stddev (photos have high variance, diagrams have low)
            stat = ImageStat.Stat(image)
            avg_stddev = sum(stat.stddev) / len(stat.stddev)
            if avg_stddev > 60: # Threshold for "too noisy/photo-like"
                return False
                
            return True
        except Exception as e:
            print(f"Error analyzing image: {e}")
            return False
