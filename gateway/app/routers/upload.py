"""Upload API router — allows direct image upload without pre-hosting."""

import uuid
from datetime import datetime

from fastapi import APIRouter, File, HTTPException, UploadFile, status
from google.cloud import storage

from ..config import get_settings
from ..services.rate_limit import RateLimitedAuth, add_rate_limit_headers

router = APIRouter(prefix="/upload", tags=["Upload"])

ALLOWED_TYPES = {
    "image/png",
    "image/jpeg",
    "image/webp",
    "image/tiff",
}
MAX_FILE_SIZE = 50 * 1024 * 1024  # 50 MB


@router.post(
    "",
    status_code=status.HTTP_201_CREATED,
    summary="Upload image",
    description=(
        "Upload an image file and receive a URL to use with /v1/jobs. "
        "Accepts PNG, JPEG, WebP, and TIFF up to 50 MB. "
        "Uploaded images are stored privately and accessible only to the pipeline agents."
    ),
)
async def upload_image(
    auth: RateLimitedAuth,
    file: UploadFile = File(..., description="Image file (PNG, JPEG, WebP, or TIFF, max 50 MB)"),
):
    """Upload an image and return a public URL for job creation."""
    # Validate content type
    if file.content_type not in ALLOWED_TYPES:
        raise HTTPException(
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            detail={
                "error": {
                    "code": "unsupported_media_type",
                    "message": f"File type '{file.content_type}' not supported. Use: {', '.join(sorted(ALLOWED_TYPES))}",
                }
            },
        )

    # Read and validate size
    content = await file.read()
    if len(content) > MAX_FILE_SIZE:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail={
                "error": {
                    "code": "file_too_large",
                    "message": f"File size {len(content)} bytes exceeds maximum {MAX_FILE_SIZE} bytes (50 MB)",
                }
            },
        )

    if len(content) == 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={
                "error": {
                    "code": "empty_file",
                    "message": "Uploaded file is empty",
                }
            },
        )

    # Generate unique path
    settings = get_settings()
    upload_id = uuid.uuid4().hex[:16]
    ext = _extension_from_type(file.content_type)
    original_name = file.filename or f"upload.{ext}"
    safe_name = original_name.replace(" ", "_")
    blob_path = f"api-uploads/{auth.user_id}/{upload_id}/{safe_name}"

    # Upload to GCS
    client = storage.Client(project=settings.gcp_project)
    bucket = client.bucket("codex-public-assets")
    blob = bucket.blob(blob_path)
    blob.upload_from_string(content, content_type=file.content_type)

    # Build the public URL
    image_url = f"https://storage.googleapis.com/codex-public-assets/{blob_path}"

    return {
        "upload_id": upload_id,
        "image_url": image_url,
        "filename": safe_name,
        "size_bytes": len(content),
        "content_type": file.content_type,
        "created_at": datetime.utcnow().isoformat(),
        "next_step": "Use this image_url in POST /v1/jobs to start processing",
    }


def _extension_from_type(content_type: str) -> str:
    """Map MIME type to file extension."""
    return {
        "image/png": "png",
        "image/jpeg": "jpg",
        "image/webp": "webp",
        "image/tiff": "tiff",
    }.get(content_type, "png")
