import asyncio
import logging
import os
from typing import Callable, Optional

from neonize.aioze.client import NewAClient
from neonize.aioze.events import ConnectedEv, DisconnectedEv, MessageEv, QRCodeEv
from neonize.utils.jid import build_jid

logger = logging.getLogger(__name__)


class NeonizeWhatsAppClient:
    """A single WhatsApp client instance using neonize for QR code device linking.

    Each bot gets its own instance with a separate session DB and QR code.
    """

    def __init__(self, bot_id: str, session_db: str):
        self.bot_id = bot_id
        os.makedirs(os.path.dirname(session_db), exist_ok=True)

        self.client = NewAClient(f"wacs-{bot_id}", database=session_db)
        self.qr_code: Optional[str] = None
        self.is_connected: bool = False
        self.device_info: Optional[str] = None
        self.message_handler: Optional[Callable] = None

        self._register_events()
        logger.info(f"[{bot_id}] NeonizeWhatsAppClient initialized (session: {session_db})")

    def _register_events(self):
        """Register neonize event handlers."""

        @self.client.event(QRCodeEv)
        async def on_qr(client: NewAClient, event: QRCodeEv):
            self.qr_code = ",".join(event.codes)
            self.is_connected = False
            logger.info(f"[{self.bot_id}] QR code received, waiting for scan...")

        @self.client.event(ConnectedEv)
        async def on_connected(client: NewAClient, event: ConnectedEv):
            self.is_connected = True
            self.qr_code = None
            self.device_info = str(event) if event else "Connected"
            logger.info(f"[{self.bot_id}] WhatsApp connected! Device: {self.device_info}")

        @self.client.event(DisconnectedEv)
        async def on_disconnected(client: NewAClient, event: DisconnectedEv):
            self.is_connected = False
            self.device_info = None
            logger.warning(f"[{self.bot_id}] WhatsApp disconnected")

        @self.client.event(MessageEv)
        async def on_message(client: NewAClient, event: MessageEv):
            try:
                await self._handle_message(client, event)
            except Exception as e:
                logger.error(f"[{self.bot_id}] Error handling message: {e}", exc_info=True)

    async def _handle_message(self, client: NewAClient, event: MessageEv):
        """Process incoming WhatsApp message and dispatch to handler."""
        if event.Info.MessageSource.IsFromMe:
            return
        if event.Info.MessageSource.IsGroup:
            return

        sender_jid = event.Info.MessageSource.Chat
        message = event.Message

        content = ""
        message_type = "text"
        media_bytes = None

        if message.conversation:
            content = message.conversation
        elif message.extendedTextMessage and message.extendedTextMessage.text:
            content = message.extendedTextMessage.text
        elif message.imageMessage:
            message_type = "image"
            caption = message.imageMessage.caption or ""
            try:
                media_bytes = await client.download_any(message)
                content = caption
            except Exception as e:
                logger.error(f"[{self.bot_id}] Failed to download image: {e}")
                content = caption or "[Image received but failed to download]"
        elif message.audioMessage:
            message_type = "audio"
            try:
                media_bytes = await client.download_any(message)
            except Exception as e:
                logger.error(f"[{self.bot_id}] Failed to download audio: {e}")
                content = "[Audio received but failed to download]"
        else:
            logger.debug(f"[{self.bot_id}] Skipping unsupported message type from {sender_jid}")
            return

        if self.message_handler:
            await self.message_handler(
                bot_id=self.bot_id,
                sender_jid=str(sender_jid),
                content=content,
                message_type=message_type,
                media_bytes=media_bytes,
            )

    async def start(self):
        """Start the neonize WhatsApp client."""
        logger.info(f"[{self.bot_id}] Starting WhatsApp client...")
        await self.client.connect()

    async def disconnect(self):
        """Disconnect the WhatsApp client."""
        logger.info(f"[{self.bot_id}] Disconnecting WhatsApp client...")
        try:
            await self.client.disconnect()
        except Exception as e:
            logger.error(f"[{self.bot_id}] Error disconnecting: {e}")
        self.is_connected = False

    async def send_text(self, jid_str: str, text: str):
        """Send a text message."""
        try:
            jid = build_jid(jid_str)
            await self.client.send_message(jid, text)
            logger.info(f"[{self.bot_id}] Text sent to {jid_str}")
        except Exception as e:
            logger.error(f"[{self.bot_id}] Failed to send text to {jid_str}: {e}")
            raise

    async def send_image(self, jid_str: str, image_bytes: bytes, caption: str = ""):
        """Send an image message."""
        try:
            jid = build_jid(jid_str)
            image_msg = self.client.build_image_message(
                image_bytes,
                caption=caption,
                mime_type="image/png",
            )
            await self.client.send_message(jid, message=image_msg)
            logger.info(f"[{self.bot_id}] Image sent to {jid_str}")
        except Exception as e:
            logger.error(f"[{self.bot_id}] Failed to send image to {jid_str}: {e}")
            raise

    async def send_audio(self, jid_str: str, audio_bytes: bytes):
        """Send an audio message (voice note)."""
        try:
            jid = build_jid(jid_str)
            audio_msg = self.client.build_audio_message(
                audio_bytes,
                mime_type="audio/mpeg",
                ptt=True,
            )
            await self.client.send_message(jid, message=audio_msg)
            logger.info(f"[{self.bot_id}] Audio sent to {jid_str}")
        except Exception as e:
            logger.error(f"[{self.bot_id}] Failed to send audio to {jid_str}: {e}")
            raise

    async def send_document(self, jid_str: str, doc_bytes: bytes, filename: str, mime_type: str = "application/pdf"):
        """Send a document message."""
        try:
            jid = build_jid(jid_str)
            doc_msg = self.client.build_document_message(
                doc_bytes,
                mimetype=mime_type,
                filename=filename,
            )
            await self.client.send_message(jid, message=doc_msg)
            logger.info(f"[{self.bot_id}] Document sent to {jid_str}")
        except Exception as e:
            logger.error(f"[{self.bot_id}] Failed to send document to {jid_str}: {e}")
            raise

    def get_status(self) -> dict:
        """Get current connection status."""
        if self.is_connected:
            status = "connected"
        elif self.qr_code:
            status = "waiting_qr"
        else:
            status = "disconnected"

        return {
            "bot_id": self.bot_id,
            "status": status,
            "is_connected": self.is_connected,
            "qr_code": self.qr_code,
            "device_info": self.device_info,
        }
