from fastapi import APIRouter, File, Form, UploadFile, status
from fastapi.responses import FileResponse

from app.schemas.escalations import Attachment
from app.services import upload_service

router = APIRouter(prefix="/api/attachments", tags=["Attachments (proof for escalations)"])


@router.post("", response_model=Attachment, status_code=status.HTTP_201_CREATED,
             summary="Upload a PNG, JPG or PDF (max 5 MB); send its attachment_id with a chat message")
async def upload(file: UploadFile = File(...), conversation_id: str | None = Form(None)):
    data = await file.read(upload_service.max_bytes() + 1)  # one byte more than allowed is enough to refuse it
    return upload_service.save_upload(file.filename or "file", data, conversation_id).public()


@router.get("/{attachment_id}", summary="Download one of your attachments")
def download(attachment_id: str):
    f = upload_service.get_upload(attachment_id)
    # nosniff: the browser must use the checked content type, never guess one from the bytes;
    # filename= makes it a download (Content-Disposition: attachment), so a PDF never opens inline here
    return FileResponse(f.path, media_type=f.content_type, filename=f.filename,
                        headers={"X-Content-Type-Options": "nosniff"})
