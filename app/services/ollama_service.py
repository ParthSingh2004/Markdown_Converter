import httpx
from app.config import OLLAMA_BASE_URL, OLLAMA_MODEL

class OllamaService:
    @staticmethod
    async def is_available() -> bool:
        try:
            async with httpx.AsyncClient() as client:
                response = await client.get(f"{OLLAMA_BASE_URL}/api/tags", timeout=2.0)
                return response.status_code == 200
        except httpx.RequestError:
            return False

    @staticmethod
    async def cleanup_ocr_text(raw_text: str) -> str:
        if not raw_text.strip():
            return raw_text
            
        try:
            prompt = """Clean up the following OCR-extracted text. Fix spelling errors, broken words, garbled characters, and reconstruct proper paragraph structure. Preserve the original meaning. Do not add or remove content. Return ONLY the cleaned text, without any conversational padding.
            
            Raw text:
            """ + raw_text
            
            print(f"\n[OLLAMA] ➔ Sending {len(raw_text)} chars of OCR text to local {OLLAMA_MODEL} for cleanup...")
            async with httpx.AsyncClient() as client:
                response = await client.post(
                    f"{OLLAMA_BASE_URL}/api/generate",
                    json={
                        "model": OLLAMA_MODEL,
                        "prompt": prompt,
                        "stream": False
                    },
                    timeout=60.0
                )
                
                if response.status_code == 200:
                    cleaned = response.json().get("response", raw_text).strip()
                    print(f"[OLLAMA] ✓ Successfully cleaned OCR text (Length changed: {len(raw_text)} -> {len(cleaned)})")
                    return cleaned
                
                print(f"[OLLAMA] ⚠ API returned status code {response.status_code}, using raw text.")
                return raw_text
        except Exception as e:
            print(f"[OLLAMA] ✗ Cleanup failed: {e}")
            return raw_text
