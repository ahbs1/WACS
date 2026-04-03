import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI

from ai_companion.interfaces.whatsapp.instance_manager import get_instance_manager
from ai_companion.interfaces.whatsapp.qr_dashboard import dashboard_router
from ai_companion.interfaces.whatsapp.whatsapp_response import process_incoming_message

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Manage the lifecycle of all WhatsApp bot instances."""
    manager = get_instance_manager()
    manager.message_handler = process_incoming_message

    logger.info("Starting WACS Multi-Bot Engine...")
    await manager.start_all()

    yield

    logger.info("Shutting down WACS...")
    await manager.stop_all()


from pydantic import BaseModel
import httpx

app = FastAPI(
    title="WACS - WhatsApp Agent Customer Service",
    description="Multi-instance WhatsApp CS/Admin Bot powered by LangGraph",
    lifespan=lifespan,
)

app.include_router(dashboard_router)


# --- Inbound Webhook Models ---
class TextMessagePayload(BaseModel):
    jid: str  # Format: "628xxx@s.whatsapp.net" or just "628xxx"
    text: str

class MediaMessagePayload(BaseModel):
    jid: str
    media_url: str  # URL to download the media from
    media_type: str = "image"  # "image" or "document"
    caption: str = ""
    filename: str = "file.pdf"


@app.post("/api/bots/{bot_id}/send/text")
async def send_text_message(bot_id: str, payload: TextMessagePayload):
    """External API to send a text message to a user via WACS bot."""
    manager = get_instance_manager()
    client = manager.get_instance(bot_id)
    if not client:
        return {"status": "error", "message": f"Bot {bot_id} not running or not found"}
    
    # Ensure correct format
    jid_str = payload.jid if "@s.whatsapp.net" in payload.jid else f"{payload.jid}@s.whatsapp.net"
    
    try:
        await client.send_text(jid_str, payload.text)
        return {"status": "success", "message": "Message sent"}
    except Exception as e:
        logger.error(f"Failed to send inbound text: {e}")
        return {"status": "error", "message": str(e)}

@app.post("/api/bots/{bot_id}/send/media")
async def send_media_message(bot_id: str, payload: MediaMessagePayload):
    """External API to send an image or document to a user via WACS bot."""
    manager = get_instance_manager()
    client = manager.get_instance(bot_id)
    if not client:
        return {"status": "error", "message": f"Bot {bot_id} not running or not found"}
    
    jid_str = payload.jid if "@s.whatsapp.net" in payload.jid else f"{payload.jid}@s.whatsapp.net"
    
    try:
        # Download the file from the provided URL
        async with httpx.AsyncClient() as http_client:
            response = await http_client.get(payload.media_url)
            response.raise_for_status()
            media_bytes = response.content
        
        # Send via WhatsApp
        if payload.media_type == "document":
            await client.send_document(
                jid_str=jid_str, 
                doc_bytes=media_bytes, 
                filename=payload.filename
            )
        else:
            await client.send_image(
                jid_str=jid_str, 
                image_bytes=media_bytes, 
                caption=payload.caption
            )
        
        return {"status": "success", "message": f"{payload.media_type} sent"}
    except Exception as e:
        logger.error(f"Failed to send inbound media: {e}")
        return {"status": "error", "message": str(e)}

