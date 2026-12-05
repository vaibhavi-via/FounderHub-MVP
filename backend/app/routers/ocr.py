from io import BytesIO
from uuid import UUID

import pytesseract
from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from PIL import Image, UnidentifiedImageError
from sqlalchemy import text

from ..auth import require_current_user
from ..db import engine

router = APIRouter()
MAX_UPLOAD_BYTES = 10 * 1024 * 1024
MAX_IMAGE_PIXELS = 20_000_000


@router.post("/extract")
async def extract(
    file: UploadFile = File(...),
    startup_id: UUID = Form(...),
    user: dict = Depends(require_current_user),
):
    with engine.connect() as connection:
        owns_startup = connection.execute(
            text("SELECT 1 FROM startups WHERE id = :id AND owner_id = :owner_id"),
            {"id": startup_id, "owner_id": user["id"]},
        ).first()
    if owns_startup is None:
        raise HTTPException(status_code=404, detail="Startup not found.")

    if not file.content_type or not file.content_type.startswith("image/"):
        raise HTTPException(status_code=415, detail="Upload an image file.")
    if not file.filename:
        raise HTTPException(status_code=400, detail="The uploaded file must have a name.")

    content = await file.read(MAX_UPLOAD_BYTES + 1)
    if len(content) > MAX_UPLOAD_BYTES:
        raise HTTPException(status_code=413, detail="Image uploads must be 10 MB or smaller.")
    if not content:
        raise HTTPException(status_code=400, detail="The uploaded image is empty.")

    try:
        with Image.open(BytesIO(content)) as image:
            if image.format not in {"PNG", "JPEG", "WEBP", "TIFF", "BMP"}:
                raise HTTPException(
                    status_code=415,
                    detail="Supported image formats are PNG, JPEG, WebP, TIFF, and BMP.",
                )
            if image.width * image.height > MAX_IMAGE_PIXELS:
                raise HTTPException(
                    status_code=413,
                    detail="Image dimensions must not exceed 20 million pixels.",
                )
            image.load()
            extracted_text = pytesseract.image_to_string(image.convert("RGB")).strip()
    except HTTPException:
        raise
    except pytesseract.TesseractNotFoundError as error:
        raise HTTPException(
            status_code=503,
            detail="Tesseract OCR is not installed or is not available on the backend PATH.",
        ) from error
    except (UnidentifiedImageError, Image.DecompressionBombError, OSError, ValueError) as error:
        raise HTTPException(
            status_code=415,
            detail="The uploaded file is not a supported, readable image.",
        ) from error
    except pytesseract.TesseractError as error:
        raise HTTPException(
            status_code=502,
            detail="Tesseract could not process this image.",
        ) from error

    status = "Extracted" if extracted_text else "No text detected"
    with engine.begin() as connection:
        if connection.execute(
            text("SELECT 1 FROM startups WHERE id = :id AND owner_id = :owner_id"),
            {"id": startup_id, "owner_id": user["id"]},
        ).first() is None:
            raise HTTPException(status_code=404, detail="Startup not found.")
        row = connection.execute(
            text(
                """
                INSERT INTO startup_documents (startup_id, file_name, extracted_text, status)
                VALUES (:startup_id, :file_name, :extracted_text, :status)
                RETURNING id, startup_id, file_name, extracted_text, status, created_at
                """
            ),
            {
                "startup_id": startup_id,
                "file_name": file.filename[:255],
                "extracted_text": extracted_text,
                "status": status,
            },
        ).mappings().one()

    return dict(row)
