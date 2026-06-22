from abc import ABC, abstractmethod
from dataclasses import dataclass
from pathlib import Path
from typing import List, Dict, Any

@dataclass
class ImageInfo:
    url: str
    alt_text: str = "image"
    is_diagram: bool = False

@dataclass
class ConversionResult:
    markdown: str
    images: List[ImageInfo]
    metadata: Dict[str, Any]

class BaseConverter(ABC):
    @abstractmethod
    def convert(self, file_path: Path, job_id: str) -> ConversionResult:
        pass
