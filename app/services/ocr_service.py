import pytesseract
from PIL import Image

# Point directly to the user's Tesseract installation
pytesseract.pytesseract.tesseract_cmd = r'C:\Program Files\Tesseract-OCR\tesseract.exe'

class OCRService:
    @staticmethod
    def extract_text(image: Image.Image) -> str:
        try:
            print("[OCR] ➔ Running Tesseract OCR on scanned image...")
            # Basic preprocessing (grayscale)
            img_gray = image.convert("L")
            try:
                # Try with common multi-language packs
                text = pytesseract.image_to_string(
                    img_gray, 
                    lang="eng+chi_sim+chi_tra+jpn+kor", 
                    config="--psm 3 -c preserve_interword_spaces=1"
                )
            except Exception as e:
                # Fallback if language packs are not installed
                print(f"Multi-language OCR failed, falling back to default: {e}")
                text = pytesseract.image_to_string(
                    img_gray,
                    config="--psm 3 -c preserve_interword_spaces=1"
                )
            
            cleaned_text = text.strip()
            if cleaned_text:
                print(f"[OCR] ✓ Extracted {len(cleaned_text)} characters.")
            else:
                print("[OCR] ⚠ Extracted empty text.")
                
            return cleaned_text
        except Exception as e:
            print(f"[OCR] ✗ OCR failed (Tesseract may not be installed correctly): {e}")
            return ""
