"""
utils/error_handler.py — Custom exceptions and graceful error wrappers.
"""


class MDtoPPTXError(Exception):
    """Base exception for all pipeline errors."""


class FileValidationError(MDtoPPTXError):
    """Raised when the input file fails validation."""


class ParseError(MDtoPPTXError):
    """Raised when markdown parsing fails."""


class PlannerError(MDtoPPTXError):
    """Raised when the Claude API call or plan validation fails."""


class AssetGenerationError(MDtoPPTXError):
    """Raised when chart/table/infographic generation fails."""


class BuilderError(MDtoPPTXError):
    """Raised when PPTX assembly fails."""
