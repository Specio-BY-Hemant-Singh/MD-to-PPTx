"""utils/nvidia_client.py — Shared factory for NVIDIA NIM OpenAI-compatible clients."""
from __future__ import annotations

from openai import OpenAI, AsyncOpenAI
from config import NVIDIA_API_KEY, NVIDIA_BASE_URL


def get_nvidia_client() -> OpenAI:
    """Return a synchronous OpenAI client pointed at NVIDIA NIM."""
    if not NVIDIA_API_KEY:
        raise RuntimeError(
            "NVIDIA_API_KEY is not set. "
            "Add it to your .env file: NVIDIA_API_KEY=nvapi-..."
        )
    return OpenAI(api_key=NVIDIA_API_KEY, base_url=NVIDIA_BASE_URL)


def get_async_nvidia_client() -> AsyncOpenAI:
    """Return an asynchronous OpenAI client pointed at NVIDIA NIM."""
    if not NVIDIA_API_KEY:
        raise RuntimeError("NVIDIA_API_KEY is not set.")
    return AsyncOpenAI(api_key=NVIDIA_API_KEY, base_url=NVIDIA_BASE_URL)
