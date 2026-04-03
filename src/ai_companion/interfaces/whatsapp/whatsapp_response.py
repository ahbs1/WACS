import logging

from langchain_core.messages import HumanMessage
from langgraph.checkpoint.sqlite.aio import AsyncSqliteSaver

from ai_companion.core.bot_config import BotConfig, get_config_manager
from ai_companion.graph import graph_builder
from ai_companion.interfaces.whatsapp.instance_manager import get_instance_manager
from ai_companion.modules.handoff.router import get_handoff_router
from ai_companion.modules.image.image_to_text import ImageToText
from ai_companion.modules.speech.speech_to_text import SpeechToText
from ai_companion.settings import settings

logger = logging.getLogger(__name__)

speech_to_text = SpeechToText()
image_to_text = ImageToText()


async def process_incoming_message(
    bot_id: str,
    sender_jid: str,
    content: str,
    message_type: str = "text",
    media_bytes: bytes = None,
):
    """Process an incoming WhatsApp message. Bot always responds with TEXT only.

    Flow: media understanding → handoff check → LangGraph → text response.
    """
    manager = get_instance_manager()
    config_mgr = get_config_manager()
    handoff_router = get_handoff_router()

    bot_config = config_mgr.get_config(bot_id)
    if not bot_config:
        logger.error(f"No config found for bot {bot_id}")
        return

    client = manager.get_instance(bot_id)
    if not client:
        logger.error(f"No client instance for bot {bot_id}")
        return

    try:
        # --- Step 1: Understand incoming media (convert to text) ---
        if message_type == "audio" and media_bytes:
            try:
                content = await speech_to_text.transcribe(media_bytes)
            except Exception as e:
                logger.error(f"[{bot_id}] STT failed: {e}")
                await client.send_text(sender_jid, "Maaf, saya tidak bisa memproses audio tersebut.")
                return

        elif message_type == "image" and media_bytes:
            if bot_config.enable_vision:
                try:
                    description = await image_to_text.analyze_image(
                        media_bytes,
                        prompt="Jelaskan gambar ini secara detail untuk konteks percakapan customer service.",
                        bot_config=bot_config,
                    )
                    caption = content or ""
                    content = f"{caption}\n[Analisis Gambar: {description}]" if caption else f"[Analisis Gambar: {description}]"
                except Exception as e:
                    logger.warning(f"[{bot_id}] Vision failed: {e}")
                    if not content:
                        content = "[Pelanggan mengirim gambar]"
            else:
                if not content:
                    content = "[Pelanggan mengirim gambar]"

        if not content or not content.strip():
            return

        # --- Step 2: Handoff check ---
        handoff_result = handoff_router.check_message(bot_id, sender_jid, content)
        action = handoff_result["action"]

        if action == "handoff_to_human":
            await client.send_text(
                sender_jid,
                f"Baik, saya akan menghubungkan Anda dengan agen kami. "
                f"Ketik `{bot_config.return_trigger}` untuk kembali ke bot."
            )
            if bot_config.handoff_forward_to:
                await client.send_text(
                    bot_config.handoff_forward_to,
                    f"[Handoff dari {sender_jid} | Bot: {bot_config.name}]\n{content}"
                )
            return

        elif action == "return_to_bot":
            await client.send_text(sender_jid, "Anda kembali ke mode bot. Ada yang bisa saya bantu? 🤖")
            return

        elif action == "forward_to_operator":
            if bot_config.handoff_forward_to:
                await client.send_text(
                    bot_config.handoff_forward_to,
                    f"[Dari {sender_jid}]\n{content}"
                )
            return

        # --- Step 3: Process through LangGraph ---
        session_id = f"{bot_id}:{sender_jid}"

        async with AsyncSqliteSaver.from_conn_string(settings.SHORT_TERM_MEMORY_DB_PATH) as short_term_memory:
            graph = graph_builder.compile(checkpointer=short_term_memory)
            await graph.ainvoke(
                {
                    "messages": [HumanMessage(content=content)],
                    "bot_id": bot_id,
                    "bot_config": bot_config.model_dump(),
                },
                {"configurable": {"thread_id": session_id}},
            )

            output_state = await graph.aget_state(config={"configurable": {"thread_id": session_id}})

        response_message = output_state.values["messages"][-1].content

        # --- Step 4: Always respond with TEXT ---
        await client.send_text(sender_jid, response_message)
        logger.info(f"[{bot_id}] Response sent to {sender_jid}")

    except Exception as e:
        logger.error(f"[{bot_id}] Error: {e}", exc_info=True)
        try:
            await client.send_text(sender_jid, "Maaf, terjadi kesalahan. Coba lagi nanti ya! 😅")
        except Exception:
            pass
