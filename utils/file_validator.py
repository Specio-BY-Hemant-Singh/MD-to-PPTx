"""
utils/file_validator.py — Input file validation (existence, size, extension).
"""
from pathlib import Path
from config import MAX_INPUT_SIZE_BYTES
from utils.error_handler import FileValidationError


def validate_input_file(path: str) -> Path:
    """
    Validate that *path* is a readable .md file within the 5 MB limit.
    Returns a resolved Path object on success.
    Raises FileValidationError on any problem.
    """
    p = Path(path).resolve()

    if not p.exists():
        raise FileValidationError(f"File not found: {p}")

    if p.suffix.lower() != ".md":
        raise FileValidationError(
            f"Expected a .md file, got: {p.suffix!r}"
        )

    size = p.stat().st_size
    if size == 0:
        raise FileValidationError("Input file is empty.")

    if size > MAX_INPUT_SIZE_BYTES:
        mb = size / (1024 * 1024)
        raise FileValidationError(
            f"File too large: {mb:.1f} MB (max 5 MB). "
            "Use --chunk flag for large files."
        )

    return p


def validate_master_file(path: str) -> Path:
    """Validate that the Slide Master .pptx exists and is readable."""
    p = Path(path).resolve()
    if not p.exists():
        raise FileValidationError(f"Slide master not found: {p}")
    if p.suffix.lower() != ".pptx":
        raise FileValidationError(
            f"Slide master must be a .pptx file, got: {p.suffix!r}"
        )
    return p
