"""Input sanitization, XSS escaping, and path-traversal-safe ZIP archive extraction."""

from __future__ import annotations

import html
import os
import re
import zipfile
from pathlib import Path

from app.core.config import get_settings
from app.core.exceptions import ValidationDomainError

CONTROL_CHARS_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")


def sanitize_text(value: str, max_length: int = 10_000) -> str:
    cleaned = CONTROL_CHARS_RE.sub("", value).strip()
    return cleaned[:max_length]


def escape_html(value: str) -> str:
    return html.escape(value, quote=True)


def sanitize_filename(name: str) -> str:
    base = os.path.basename(name)
    cleaned = re.sub(r"[^A-Za-z0-9._-]", "_", base)
    return cleaned[:120] or "upload"


def safe_extract_zip(zip_path: Path, target_dir: Path) -> list[Path]:
    """
    Safely extract a ZIP archive with protection against:
    - Zip Slip (path traversal via .. or absolute paths)
    - Symlinks inside ZIP
    - Zip Bombs (excessive file counts, total uncompressed bytes, or extreme compression ratio)
    """
    settings = get_settings()
    target_resolved = target_dir.resolve()
    target_resolved.mkdir(parents=True, exist_ok=True)

    extracted: list[Path] = []
    total_uncompressed = 0

    if not zipfile.is_zipfile(zip_path):
        raise ValidationDomainError("Uploaded file is not a valid ZIP archive.", code="INVALID_ZIP")

    with zipfile.ZipFile(zip_path, "r") as zf:
        infos = zf.infolist()
        if len(infos) > settings.max_zip_file_count:
            raise ValidationDomainError(
                f"ZIP exceeds maximum allowed file count ({settings.max_zip_file_count}).",
                code="ZIP_TOO_MANY_FILES",
            )

        for info in infos:
            # Skip directories
            if info.is_dir():
                continue

            # Reject symlinks (external_attr Unix symlink bit 0120000)
            unix_mode = (info.external_attr >> 16) & 0o170000
            if unix_mode == 0o120000:
                raise ValidationDomainError(
                    f"Symbolic link detected in ZIP archive: {info.filename}",
                    code="ZIP_SYMLINK_REJECTED",
                )

            if info.file_size < 0:
                raise ValidationDomainError("Invalid negative file size in ZIP entry.", code="INVALID_ZIP_ENTRY")

            total_uncompressed += info.file_size
            if total_uncompressed > settings.max_extracted_zip_bytes:
                raise ValidationDomainError(
                    "ZIP uncompressed size exceeds security limit.",
                    code="ZIP_BOMB_DETECTED",
                )

            if info.compress_size > 0 and (info.file_size / info.compress_size) > 200 and info.file_size > 10_000_000:
                raise ValidationDomainError(
                    "Suspicious compression ratio detected in ZIP archive.",
                    code="ZIP_RATIO_REJECTED",
                )

            candidate = (target_resolved / info.filename).resolve()
            if os.path.commonpath([str(target_resolved), str(candidate)]) != str(target_resolved):
                raise ValidationDomainError(
                    f"Path traversal attempt detected in ZIP entry: {info.filename}",
                    code="ZIP_PATH_TRAVERSAL",
                )

            candidate.parent.mkdir(parents=True, exist_ok=True)
            with zf.open(info, "r") as src, open(candidate, "wb") as dst:
                remaining = info.file_size
                while remaining > 0:
                    chunk = src.read(min(65536, remaining))
                    if not chunk:
                        break
                    dst.write(chunk)
                    remaining -= len(chunk)
            extracted.append(candidate)

    return extracted
