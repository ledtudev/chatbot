import asyncio
from contextlib import asynccontextmanager
from typing import AsyncIterator

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
import httpx
import os

DIFY_API_URL = os.getenv("DIFY_API_URL", "http://api:5001")
DIFY_WORKFLOW_URL = f"{DIFY_API_URL}/v1/workflows/run"
DIFY_OCR_TOKEN = os.getenv("DIFY_OCR_TOKEN", "app-7jKaWVGDtSF4ogT6tIKOBovo")
DIFY_EMBEDDING_TOKEN = os.getenv("DIFY_EMBEDDING_TOKEN", "app-B5cxQJIsBoGD5LthJgvN5Up2")
DIFY_DETECT_TASKS_TOKEN = os.getenv("DIFY_DETECT_TASKS_TOKEN", "app-0GRTU4KgNhFNNZwTrMioxu5u")

http_client: httpx.AsyncClient


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    global http_client
    http_client = httpx.AsyncClient(timeout=120.0)
    yield
    await http_client.aclose()


app = FastAPI(lifespan=lifespan)


async def _upload_file(filename: str, content: bytes, content_type: str, user: str) -> str:
    url = f"{DIFY_API_URL}/v1/files/upload"
    try:
        resp = await http_client.post(
            url,
            headers={"Authorization": f"Bearer {DIFY_OCR_TOKEN}"},
            data={"user": user},
            files={"file": (filename, content, content_type)},
        )
        resp.raise_for_status()
        return resp.json()["id"]
    except Exception as e:
        detail = e.response.text if hasattr(e, "response") and e.response is not None else str(e)
        raise HTTPException(status_code=500, detail=f"Upload failed: {detail}")


async def _run_embedding(full_text: str, segmented_text: str, file_name: str, user: str) -> None:
    payload = {
        "inputs": {
            "full_text": full_text,
            "segmented_text": segmented_text,
            "file_name": file_name,
        },
        "response_mode": "blocking",
        "user": user,
    }
    try:
        await http_client.post(
            DIFY_WORKFLOW_URL,
            headers={"Authorization": f"Bearer {DIFY_EMBEDDING_TOKEN}"},
            json=payload,
        )
    except Exception:
        pass  # background task — errors are silently ignored


@app.post("/process")
async def process_document(
    file: UploadFile = File(...),
    user: str = Form("muckhotieu"),
):
    """Upload a file, run OCR workflow (blocking), fire embedding workflow in background,
    and return OCR text immediately."""
    filename = file.filename or "document"
    content = await file.read()
    content_type = file.content_type or "application/octet-stream"

    file_id = await _upload_file(filename, content, content_type, user)

    ocr_payload = {
        "inputs": {
            "docs": {
                "type": "document",
                "transfer_method": "local_file",
                "upload_file_id": file_id,
            }
        },
        "response_mode": "blocking",
        "user": user,
    }

    try:
        resp = await http_client.post(
            DIFY_WORKFLOW_URL,
            headers={"Authorization": f"Bearer {DIFY_OCR_TOKEN}"},
            json=ocr_payload,
        )
        resp.raise_for_status()
    except Exception as e:
        detail = e.response.text if hasattr(e, "response") and e.response is not None else str(e)
        raise HTTPException(status_code=500, detail=f"OCR workflow failed: {detail}")

    body = resp.json()
    data = body.get("data", {})

    if data.get("status") != "succeeded":
        error = data.get("error") or "unknown error"
        raise HTTPException(status_code=500, detail=f"OCR workflow failed: {error}")

    result = data.get("outputs", {}).get("result", {})
    if not result.get("ocr_success", False):
        raise HTTPException(status_code=422, detail="OCR failed: could not extract text from document")

    full_text: str = result.get("full_text", "")
    segmented_text: str = result.get("segmented_text", "")
    pages: list = result.get("pages", [])

    if not pages:
        raise HTTPException(status_code=422, detail="OCR returned no pages")

    asyncio.create_task(_run_embedding(full_text, segmented_text, filename, user))

    return {
        "message": "Successfully recognized!",
        "payload": pages,
    }


@app.post("/extract-tasks")
async def extract_tasks(
    file: UploadFile = File(...),
    user: str = Form("muckhotieu"),
):
    filename = file.filename or "document"
    content = await file.read()
    content_type = file.content_type or "application/octet-stream"

    # Step 1: OCR
    file_id = await _upload_file(filename, content, content_type, user)
    ocr_payload = {
        "inputs": {"docs": {"type": "document", "transfer_method": "local_file", "upload_file_id": file_id}},
        "response_mode": "blocking",
        "user": user,
    }

    try:
        ocr_resp = await http_client.post(
            DIFY_WORKFLOW_URL,
            headers={"Authorization": f"Bearer {DIFY_OCR_TOKEN}"},
            json=ocr_payload,
        )
        ocr_resp.raise_for_status()
    except Exception as e:
        detail = e.response.text if hasattr(e, "response") and e.response is not None else str(e)
        raise HTTPException(status_code=500, detail=f"OCR failed: {detail}")

    ocr_data = ocr_resp.json().get("data", {})
    if ocr_data.get("status") != "succeeded":
        raise HTTPException(status_code=500, detail=f"OCR failed: {ocr_data.get('error') or 'unknown error'}")

    full_text = ocr_data.get("outputs", {}).get("result", {}).get("full_text", "")
    segmented_text = ocr_data.get("outputs", {}).get("result", {}).get("segmented_text", "")

    if not full_text:
        raise HTTPException(status_code=422, detail="OCR returned no text")

    # Step 2: Extract tasks
    try:
        resp = await http_client.post(
            DIFY_WORKFLOW_URL,
            headers={"Authorization": f"Bearer {DIFY_DETECT_TASKS_TOKEN}"},
            json={
                "inputs": {"full_text": full_text, "segmented_text": segmented_text, "file_name": filename},
                "response_mode": "blocking",
                "user": user,
            },
        )
        resp.raise_for_status()
    except Exception as e:
        detail = e.response.text if hasattr(e, "response") and e.response is not None else str(e)
        raise HTTPException(status_code=500, detail=f"Extract tasks failed: {detail}")

    data = resp.json().get("data", {})
    if data.get("status") != "succeeded":
        raise HTTPException(status_code=500, detail=f"Extract tasks failed: {data.get('error') or 'unknown error'}")

    tasks = data.get("outputs", {}).get("task_extraction", {}).get("tasks", [])
    return {"tasks": tasks}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8010)
