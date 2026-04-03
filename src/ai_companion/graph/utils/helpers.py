import os
import re

from langchain_core.output_parsers import StrOutputParser

from ai_companion.core.bot_config import BotConfig, LLMAuthType, LLMProvider


def get_chat_model(bot_config: BotConfig = None, temperature: float = None):
    """Create a chat model based on the bot configuration.

    Supports:
    - ChatGPT (OpenAI) with API key or OAuth token
    - ChatGPT with custom base URL (Azure OpenAI, self-hosted)
    - Gemini (Google) with API key
    """
    if bot_config is None:
        from langchain_google_genai import ChatGoogleGenerativeAI

        return ChatGoogleGenerativeAI(
            google_api_key=os.getenv("GEMINI_API_KEY", ""),
            model="gemini-2.0-flash",
            temperature=temperature or 0.7,
        )

    temp = temperature if temperature is not None else bot_config.llm_temperature
    api_key = os.getenv(bot_config.llm_api_key_env, "")

    if bot_config.llm_provider == LLMProvider.CHATGPT:
        from langchain_openai import ChatOpenAI

        kwargs = {
            "model": bot_config.llm_model,
            "temperature": temp,
        }

        # Handle auth type
        if bot_config.llm_auth_type == LLMAuthType.OAUTH:
            # OAuth: use the token as api_key (OpenAI SDK accepts bearer tokens)
            kwargs["api_key"] = api_key
        else:
            kwargs["api_key"] = api_key

        # Custom base URL (Azure OpenAI, self-hosted, etc.)
        if bot_config.llm_base_url:
            kwargs["base_url"] = bot_config.llm_base_url

        # Organization (optional)
        if bot_config.llm_organization:
            kwargs["organization"] = bot_config.llm_organization

        return ChatOpenAI(**kwargs)

    elif bot_config.llm_provider == LLMProvider.GEMINI:
        from langchain_google_genai import ChatGoogleGenerativeAI

        return ChatGoogleGenerativeAI(
            google_api_key=api_key,
            model=bot_config.llm_model,
            temperature=temp,
        )

    else:
        raise ValueError(f"Unsupported LLM provider: {bot_config.llm_provider}")


def remove_asterisk_content(text: str) -> str:
    """Remove content between asterisks from the text."""
    return re.sub(r"\*.*?\*", "", text).strip()


class AsteriskRemovalParser(StrOutputParser):
    def parse(self, text):
        return remove_asterisk_content(super().parse(text))
