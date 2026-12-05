import uuid
from dataclasses import dataclass
from pathlib import Path

from fastapi import status

from app.core.exceptions import AppException

ALLOWED_MIME_TYPES: dict[str, str] = {
    "image/jpeg": ".jpg",
    "image/png": ".png",
    "image/webp": ".webp",
    "application/pdf": ".pdf",
}


def detect_mime_from_signature(data: bytes) -> str | None:
    """Detect actual file type from magic-byte signatures, ignoring filename extensions."""
    if data.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    if len(data) >= 12 and data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "image/webp"
    if data.startswith(b"%PDF-"):
        return "application/pdf"
    return None


@dataclass(frozen=True)
class StoredAttachment:
    attachment_id: str
    storage_key: str
    original_filename: str
    mime_type: str
    size_bytes: int


class PrivateStorageService:
    """Private local object storage abstraction for receipt attachments."""

    def __init__(self, base_dir: str, max_size_bytes: int) -> None:
        self._base_path = Path(base_dir).resolve()
        self._max_size_bytes = max_size_bytes

    def validate_and_store(
        self,
        *,
        user_id: str,
        original_filename: str,
        declared_content_type: str | None,
        data: bytes,
    ) -> StoredAttachment:
        if len(data) == 0:
            raise AppException(
                code="EMPTY_FILE",
                message="Uploaded file is empty",
                status_code=status.HTTP_400_BAD_REQUEST,
            )
        if len(data) > self._max_size_bytes:
            raise AppException(
                code="FILE_TOO_LARGE",
                message=f"File exceeds maximum allowed size of {self._max_size_bytes} bytes",
                status_code=status.HTTP_413_CONTENT_ENTITY_TOO_LARGE
                if hasattr(status, "HTTP_413_CONTENT_ENTITY_TOO_LARGE")
                else 413,
            )

        detected_mime = detect_mime_from_signature(data)
        if detected_mime is None or detected_mime not in ALLOWED_MIME_TYPES:
            raise AppException(
                code="INVALID_FILE_SIGNATURE",
                message="Only valid JPEG, PNG, WebP, or PDF files are permitted",
                status_code=status.HTTP_400_BAD_REQUEST,
            )

        if declared_content_type and declared_content_type.lower() not in ALLOWED_MIME_TYPES:
            raise AppException(
                code="UNSUPPORTED_MEDIA_TYPE",
                message="Unsupported MIME type",
                status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            )

        ext = ALLOWED_MIME_TYPES[detected_mime]
        attachment_id = uuid.uuid4().hex
        safe_key = f"{user_id}/{attachment_id}{ext}"
        target_path = (self._base_path / safe_key).resolve()
        if not str(target_path).startswith(str(self._base_path)):
            raise AppException(
                code="INVALID_STORAGE_PATH",
                message="Invalid attachment storage path",
                status_code=status.HTTP_400_BAD_REQUEST,
            )

        target_path.parent.mkdir(parents=True, exist_ok=True)
        target_path.write_bytes(data)

        safe_name = Path(original_filename or f"receipt{ext}").name[:120]
        return StoredAttachment(
            attachment_id=attachment_id,
            storage_key=safe_key,
            original_filename=safe_name,
            mime_type=detected_mime,
            size_bytes=len(data),
        )

    def read_bytes(self, storage_key: str) -> bytes:
        target_path = (self._base_path / storage_key).resolve()
        if not str(target_path).startswith(str(self._base_path)) or not target_path.is_file():
            raise AppException(
                code="ATTACHMENT_NOT_FOUND",
                message="Attachment file not found",
                status_code=status.HTTP_404_NOT_FOUND,
            )
        return target_path.read_bytes()

    def delete(self, storage_key: str) -> None:
        target_path = (self._base_path / storage_key).resolve()
        if str(target_path).startswith(str(self._base_path)) and target_path.is_file():
            target_path.unlink()
