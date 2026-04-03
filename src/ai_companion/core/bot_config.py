import json
import logging
import os
from enum import Enum
from pathlib import Path
from typing import Dict, List, Optional

from pydantic import BaseModel, Field

logger = logging.getLogger(__name__)


class LLMProvider(str, Enum):
    CHATGPT = "chatgpt"
    GEMINI = "gemini"


class LLMAuthType(str, Enum):
    API_KEY = "api_key"
    OAUTH = "oauth"


class BotConfig(BaseModel):
    """Configuration for a single WACS bot instance."""

    # Identity
    bot_id: str = Field(..., description="Unique identifier for this bot")
    name: str = Field(..., description="Display name (e.g., 'CS Toko A')")
    phone_label: str = Field(default="", description="Phone number label for reference")

    # WhatsApp session
    session_db: str = Field(default="", description="Path to neonize session DB. Auto-generated if empty.")

    # LLM Configuration
    llm_provider: LLMProvider = Field(default=LLMProvider.GEMINI, description="LLM provider: chatgpt or gemini")
    llm_model: str = Field(default="gemini-2.0-flash", description="Model name")
    llm_api_key_env: str = Field(
        default="GEMINI_API_KEY",
        description="Environment variable name containing the API key or OAuth token",
    )
    llm_temperature: float = Field(default=0.7, description="LLM temperature")

    # OpenAI-specific: OAuth & custom endpoint
    llm_auth_type: LLMAuthType = Field(
        default=LLMAuthType.API_KEY,
        description="Auth type: 'api_key' (standard) or 'oauth' (bearer token from OAuth flow)",
    )
    llm_base_url: str = Field(
        default="",
        description="Custom OpenAI-compatible base URL (e.g., Azure OpenAI, self-hosted). Leave empty for default.",
    )
    llm_organization: str = Field(
        default="",
        description="OpenAI organization ID (optional)",
    )

    # Character / System Prompt (aturan CS per bot)
    system_prompt: str = Field(
        default="Kamu adalah customer service yang ramah dan profesional. Jawab pertanyaan pelanggan dengan sopan dan informatif.",
        description="System prompt / aturan CS untuk bot ini",
    )

    # Knowledge Base
    knowledge_collection: str = Field(
        default="",
        description="PostgreSQL table suffix for knowledge base. Auto-generated if empty.",
    )
    knowledge_top_k: int = Field(default=5, description="Number of knowledge results to retrieve")

    # Memory
    memory_collection: str = Field(
        default="",
        description="PostgreSQL table suffix for user memories. Auto-generated if empty.",
    )
    enable_memory: bool = Field(default=True, description="Enable long-term memory")
    enable_vision: bool = Field(default=True, description="Enable vision capability for images/videos")

    # Webhook & Tools Support
    enable_tools: bool = Field(default=False, description="Enable tool calling for external actions")
    tools_webhook_url: str = Field(default="", description="External URL to trigger on tool calls")
    api_key_webhook: str = Field(default="", description="API key to pass in headers to webhook URL")

    # Human Handoff
    enable_handoff: bool = Field(default=True, description="Enable human agent handoff")
    handoff_trigger: str = Field(default="#agent", description="Message trigger for handoff")
    return_trigger: str = Field(default="#bot", description="Message trigger to return to bot")
    handoff_forward_to: str = Field(default="", description="Operator phone number (JID)")
    auto_handoff_keywords: List[str] = Field(
        default_factory=lambda: ["komplain", "refund", "marah", "kecewa"],
        description="Keywords that auto-trigger handoff",
    )

    def model_post_init(self, __context):
        """Auto-generate derived fields if not set."""
        if not self.session_db:
            self.session_db = f"/app/data/sessions/{self.bot_id}.db"
        if not self.knowledge_collection:
            self.knowledge_collection = f"kb_{self.bot_id}"
        if not self.memory_collection:
            self.memory_collection = f"memory_{self.bot_id}"


class ConversationState(BaseModel):
    """Tracks the current state of a conversation (bot vs human mode)."""

    mode: str = Field(default="bot", description="Current mode: 'bot' or 'human'")
    bot_id: str = Field(default="", description="Which bot handles this conversation")
    operator_jid: Optional[str] = Field(default=None, description="Operator JID if in human mode")
    handoff_time: Optional[str] = Field(default=None, description="ISO timestamp of handoff")
    user_jid: Optional[str] = Field(default=None, description="Original user JID")


class BotConfigManager:
    """Manages loading and saving bot configurations from JSON files."""

    def __init__(self, config_dir: str = "/app/data/bots"):
        self.config_dir = Path(config_dir)
        self.configs: Dict[str, BotConfig] = {}
        self.conversation_states: Dict[str, ConversationState] = {}

    def ensure_config_dir(self):
        self.config_dir.mkdir(parents=True, exist_ok=True)

    def load_all(self) -> Dict[str, BotConfig]:
        self.ensure_config_dir()
        self.configs.clear()

        for config_file in self.config_dir.glob("*.json"):
            try:
                with open(config_file, "r", encoding="utf-8") as f:
                    data = json.load(f)
                config = BotConfig(**data)
                self.configs[config.bot_id] = config
                logger.info(f"Loaded bot config: {config.bot_id} ({config.name})")
            except Exception as e:
                logger.error(f"Failed to load config {config_file}: {e}")

        logger.info(f"Loaded {len(self.configs)} bot config(s)")
        return self.configs

    def save_config(self, config: BotConfig):
        self.ensure_config_dir()
        filepath = self.config_dir / f"{config.bot_id}.json"
        with open(filepath, "w", encoding="utf-8") as f:
            json.dump(config.model_dump(), f, indent=2, ensure_ascii=False)
        self.configs[config.bot_id] = config

    def delete_config(self, bot_id: str):
        filepath = self.config_dir / f"{bot_id}.json"
        if filepath.exists():
            filepath.unlink()
        self.configs.pop(bot_id, None)

    def get_config(self, bot_id: str) -> Optional[BotConfig]:
        return self.configs.get(bot_id)

    def list_configs(self) -> List[BotConfig]:
        return list(self.configs.values())

    def get_conversation_state(self, chat_jid: str, bot_id: str) -> ConversationState:
        key = f"{bot_id}:{chat_jid}"
        if key not in self.conversation_states:
            self.conversation_states[key] = ConversationState(bot_id=bot_id, user_jid=chat_jid)
        return self.conversation_states[key]

    def set_conversation_mode(self, chat_jid: str, bot_id: str, mode: str, operator_jid: str = None):
        from datetime import datetime

        key = f"{bot_id}:{chat_jid}"
        state = self.get_conversation_state(chat_jid, bot_id)
        state.mode = mode
        state.operator_jid = operator_jid
        state.handoff_time = datetime.now().isoformat() if mode == "human" else None
        self.conversation_states[key] = state


_config_manager: Optional[BotConfigManager] = None


def get_config_manager(config_dir: str = None) -> BotConfigManager:
    global _config_manager
    if _config_manager is None:
        from ai_companion.settings import settings
        dir_path = config_dir or getattr(settings, "BOTS_CONFIG_DIR", "/app/data/bots")
        _config_manager = BotConfigManager(config_dir=dir_path)
    return _config_manager
