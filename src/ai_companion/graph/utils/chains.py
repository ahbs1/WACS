from langchain_core.prompts import ChatPromptTemplate, MessagesPlaceholder

from ai_companion.core.bot_config import BotConfig
from ai_companion.graph.utils.helpers import get_chat_model
from ai_companion.graph.utils.tools import get_webhook_tool


def get_character_response_chain(bot_config: BotConfig = None, summary: str = ""):
    """Create a chain for generating CS/admin text responses."""
    model = get_chat_model(bot_config)

    # Bind external webhook tool if enabled
    if bot_config and bot_config.enable_tools and bot_config.tools_webhook_url:
        webhook_tool = get_webhook_tool(bot_config.tools_webhook_url, bot_config.api_key_webhook)
        model = model.bind_tools([webhook_tool])

    # Use bot-specific system prompt (aturan CS)
    if bot_config and bot_config.system_prompt:
        system_message = bot_config.system_prompt
    else:
        system_message = (
            "Kamu adalah customer service yang ramah dan profesional. "
            "Jawab pertanyaan pelanggan dengan sopan dan informatif."
        )

    if summary:
        system_message += f"\n\nRingkasan percakapan sebelumnya: {summary}"

    # Add memory placeholder
    if "{memory_context}" not in system_message:
        system_message += "\n\n## Informasi Pelanggan\n{memory_context}"

    prompt = ChatPromptTemplate.from_messages(
        [
            ("system", system_message),
            MessagesPlaceholder(variable_name="messages"),
        ]
    )

    return prompt | model
