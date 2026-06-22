import io
from PIL import Image
from google import genai
from google.genai import types
from app.config import GEMINI_API_KEY, GEMINI_MODEL

class DiagramService:
    @staticmethod
    def detect_and_convert(image_bytes: bytes) -> str | None:
        if not GEMINI_API_KEY:
            print("Warning: GEMINI_API_KEY not set, skipping diagram conversion.")
            return None
            
        try:
            client = genai.Client(api_key=GEMINI_API_KEY)
            
            # Use PIL to read bytes, as genai expects a PIL Image or local path
            pil_image = Image.open(io.BytesIO(image_bytes))
            
            prompt = """
            Analyze this image. If it is a diagram (like a flowchart, sequence diagram, class diagram, architecture diagram, etc.):
            1. Extract all text and logical relationships.
            2. Generate valid Mermaid.js code representing this diagram.
            3. Return ONLY the Mermaid code block, starting with ```mermaid and ending with ```. Do not include any other text.
            
            If the image is NOT a diagram (e.g., a photo, a logo, or abstract art), return exactly the word "NOT_A_DIAGRAM".
            """
            
            print(f"\n[GEMINI API] ➔ Sending image to Gemini {GEMINI_MODEL} for diagram detection...")
            response = client.models.generate_content(
                model=GEMINI_MODEL,
                contents=[pil_image, prompt],
            )
            
            result = response.text.strip()
            
            if result == "NOT_A_DIAGRAM" or not result.startswith("```mermaid"):
                print("[GEMINI API] ✗ Image is NOT a diagram or could not be converted.")
                return None
                
            print("[GEMINI API] ✓ Successfully generated Mermaid diagram code.")
            return result
        except Exception as e:
            print(f"[GEMINI API] ⚠ Conversion failed: {e}")
            return None
