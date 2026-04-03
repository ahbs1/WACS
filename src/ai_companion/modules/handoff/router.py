import logging
from typing import Optional

from ai_companion.core.bot_config import BotConfig, get_config_manager

logger = logging.getLogger(__name__)


class HandoffRouter:
    """Routes messages between bot and human agent based on conversation state.

    Handles:
    - Detecting handoff triggers (#agent, keywords)
    - Detecting return triggers (#bot)
    - Tracking conversation mode (bot/human)
    """

    def __init__(self):
        self.config_manager = get_config_manager()

    def check_message(self, bot_id: str, sender_jid: str, content: str) -> dict:
        """Check if a message triggers a mode change.

        Returns:
            dict with keys:
                - action: "stay_bot" | "handoff_to_human" | "return_to_bot" | "forward_to_user"
                - reason: why the action was triggered
        """
        config = self.config_manager.get_config(bot_id)
        if not config or not config.enable_handoff:
            return {"action": "stay_bot", "reason": "handoff disabled"}

        state = self.config_manager.get_conversation_state(sender_jid, bot_id)
        content_lower = content.strip().lower()

        # If currently in human mode
        if state.mode == "human":
            # Check for return trigger
            if content_lower == config.return_trigger.lower():
                self.config_manager.set_conversation_mode(sender_jid, bot_id, "bot")
                logger.info(f"[{bot_id}] {sender_jid} returned to bot mode")
                return {"action": "return_to_bot", "reason": f"trigger: {config.return_trigger}"}

            # Stay in human mode — forward to operator
            return {"action": "forward_to_operator", "reason": "in human mode"}

        # If currently in bot mode
        # Check for explicit handoff trigger
        if content_lower == config.handoff_trigger.lower():
            self.config_manager.set_conversation_mode(
                sender_jid, bot_id, "human", operator_jid=config.handoff_forward_to
            )
            logger.info(f"[{bot_id}] {sender_jid} handed off to human (trigger)")
            return {"action": "handoff_to_human", "reason": f"trigger: {config.handoff_trigger}"}

        # Check for auto-handoff keywords
        for keyword in config.auto_handoff_keywords:
            if keyword.lower() in content_lower:
                self.config_manager.set_conversation_mode(
                    sender_jid, bot_id, "human", operator_jid=config.handoff_forward_to
                )
                logger.info(f"[{bot_id}] {sender_jid} auto-handoff (keyword: {keyword})")
                return {"action": "handoff_to_human", "reason": f"keyword: {keyword}"}

        return {"action": "stay_bot", "reason": "normal message"}

    def get_operator_jid(self, bot_id: str, sender_jid: str) -> Optional[str]:
        """Get the operator JID for a conversation in human mode."""
        state = self.config_manager.get_conversation_state(sender_jid, bot_id)
        return state.operator_jid

    def is_human_mode(self, bot_id: str, sender_jid: str) -> bool:
        """Check if a conversation is in human mode."""
        state = self.config_manager.get_conversation_state(sender_jid, bot_id)
        return state.mode == "human"


_handoff_router: Optional[HandoffRouter] = None


def get_handoff_router() -> HandoffRouter:
    """Get or create the global HandoffRouter."""
    global _handoff_router
    if _handoff_router is None:
        _handoff_router = HandoffRouter()
    return _handoff_router
