import asyncio
import logging
from typing import Callable, Dict, List, Optional

from ai_companion.core.bot_config import BotConfig, BotConfigManager, get_config_manager
from ai_companion.interfaces.whatsapp.neonize_client import NeonizeWhatsAppClient

logger = logging.getLogger(__name__)


class WhatsAppInstanceManager:
    """Manages multiple WhatsApp client instances, one per bot configuration."""

    _instance: Optional["WhatsAppInstanceManager"] = None

    def __new__(cls, *args, **kwargs):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._initialized = False
        return cls._instance

    def __init__(self):
        if self._initialized:
            return
        self._initialized = True

        self.instances: Dict[str, NeonizeWhatsAppClient] = {}
        self.config_manager: BotConfigManager = get_config_manager()
        self.message_handler: Optional[Callable] = None
        logger.info("WhatsAppInstanceManager initialized")

    def load_configs(self) -> Dict[str, BotConfig]:
        """Load all bot configs from disk."""
        return self.config_manager.load_all()

    async def start_all(self):
        """Start all configured bot instances."""
        configs = self.load_configs()

        if not configs:
            logger.warning("No bot configs found! Create a config in data/bots/*.json")
            return

        tasks = []
        for bot_id, config in configs.items():
            tasks.append(self.start_instance(bot_id, config))

        await asyncio.gather(*tasks, return_exceptions=True)
        logger.info(f"Started {len(self.instances)} bot instance(s)")

    async def start_instance(self, bot_id: str, config: Optional[BotConfig] = None):
        """Start a single bot instance."""
        if config is None:
            config = self.config_manager.get_config(bot_id)
            if config is None:
                logger.error(f"No config found for bot: {bot_id}")
                return

        if bot_id in self.instances:
            logger.warning(f"Instance {bot_id} already running, stopping first...")
            await self.stop_instance(bot_id)

        try:
            client = NeonizeWhatsAppClient(
                bot_id=bot_id,
                session_db=config.session_db,
            )
            client.message_handler = self.message_handler
            self.instances[bot_id] = client

            # Start in background (non-blocking)
            asyncio.create_task(client.start())
            logger.info(f"Instance {bot_id} ({config.name}) started")
        except Exception as e:
            logger.error(f"Failed to start instance {bot_id}: {e}", exc_info=True)

    async def stop_instance(self, bot_id: str):
        """Stop a single bot instance."""
        client = self.instances.pop(bot_id, None)
        if client:
            await client.disconnect()
            logger.info(f"Instance {bot_id} stopped")

    async def stop_all(self):
        """Stop all running instances."""
        for bot_id in list(self.instances.keys()):
            await self.stop_instance(bot_id)
        logger.info("All instances stopped")

    def get_instance(self, bot_id: str) -> Optional[NeonizeWhatsAppClient]:
        """Get a specific client instance."""
        return self.instances.get(bot_id)

    def get_all_statuses(self) -> List[dict]:
        """Get status of all instances."""
        statuses = []
        for bot_id, client in self.instances.items():
            config = self.config_manager.get_config(bot_id)
            status = client.get_status()
            status["name"] = config.name if config else bot_id
            statuses.append(status)
        return statuses

    def get_config(self, bot_id: str) -> Optional[BotConfig]:
        """Get config for a specific bot."""
        return self.config_manager.get_config(bot_id)


def get_instance_manager() -> WhatsAppInstanceManager:
    """Get or create the global WhatsAppInstanceManager."""
    return WhatsAppInstanceManager()
