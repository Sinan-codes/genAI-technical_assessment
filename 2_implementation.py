"""Option A - Document Processing.

Reads a plain-text document, splits it into chunks if it exceeds a token
limit, and returns the chunks with metadata.

"""

import json
import math
import sys
from dataclasses import asdict, dataclass
from pathlib import Path

MAX_TOKENS = 5_000
OVERLAP_TOKENS = 200
CHARS_PER_TOKEN = 4  # Rough average for English text

# Preferred places to split, best first: paragraph, line, sentence, word.
SEPARATORS = ("\n\n", "\n", ". ", " ")


@dataclass
class Chunk:
    index: int
    text: str
    start_char: int  # Position in the original document, for traceability
    end_char: int
    character_count: int
    estimated_tokens: int


@dataclass
class ProcessedDocument:
    source: str
    was_chunked: bool
    chunk_count: int
    character_count: int
    estimated_tokens: int
    chunks: list[Chunk]


def estimate_tokens(text: str) -> int:
    """Estimate tokens from length, rounding up."""
    return math.ceil(len(text) / CHARS_PER_TOKEN)


def _find_split(text: str, start: int, limit: int) -> int:
    """Return the best split position in text[start:limit]."""
    # Only search the second half, so an early paragraph break
    # cannot produce a tiny chunk.
    earliest = start + (limit - start) // 2
    for separator in SEPARATORS:
        position = text.rfind(separator, earliest, limit)
        if position != -1:
            return position + len(separator)
    return limit  # No natural boundary: cut at the limit


def split_into_chunks(
    text: str,
    max_tokens: int = MAX_TOKENS,
    overlap_tokens: int = OVERLAP_TOKENS,
) -> list[Chunk]:
    """Split text into overlapping chunks of at most max_tokens each."""
    if max_tokens <= 0:
        raise ValueError("max_tokens must be positive")
    # Every chunk is at least half full, so an overlap below half
    # guarantees that the loop always moves forward.
    if not 0 <= overlap_tokens < max_tokens / 2:
        raise ValueError("overlap_tokens must be between 0 and half of max_tokens")

    max_chars = max_tokens * CHARS_PER_TOKEN
    overlap_chars = overlap_tokens * CHARS_PER_TOKEN
    chunks: list[Chunk] = []
    start = 0

    while start < len(text):
        limit = start + max_chars
        end = len(text) if limit >= len(text) else _find_split(text, start, limit)
        piece = text[start:end]
        chunks.append(
            Chunk(len(chunks), piece, start, end, len(piece), estimate_tokens(piece))
        )
        if end == len(text):
            break
        start = end - overlap_chars

    return chunks


def process_document(
    file_path: str,
    max_tokens: int = MAX_TOKENS,
    overlap_tokens: int = OVERLAP_TOKENS,
) -> ProcessedDocument:
    """Read a UTF-8 text file and return its chunks and metadata.

    Raises FileNotFoundError if the file is missing, and ValueError if it
    is empty or is not UTF-8 text.
    """
    path = Path(file_path)
    if not path.is_file():
        raise FileNotFoundError(f"Document not found: {file_path}")

    try:
        text = path.read_text(encoding="utf-8-sig")  # Also strips a BOM
    except UnicodeDecodeError as error:
        raise ValueError(f"Document is not UTF-8 text: {file_path}") from error

    if not text.strip():
        raise ValueError(f"Document is empty: {file_path}")

    chunks = split_into_chunks(text, max_tokens, overlap_tokens)
    return ProcessedDocument(
        source=path.name,
        was_chunked=len(chunks) > 1,
        chunk_count=len(chunks),
        character_count=len(text),
        estimated_tokens=estimate_tokens(text),
        chunks=chunks,
    )


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("Usage: python document_processor.py <file.txt>")
    try:
        result = asdict(process_document(sys.argv[1]))
    except (OSError, ValueError) as error:
        sys.exit(f"Error: {error}")
    for chunk in result["chunks"]:
        chunk["text"] = chunk["text"][:60] + "..."  # Shorten for display
    print(json.dumps(result, indent=2, ensure_ascii=False))