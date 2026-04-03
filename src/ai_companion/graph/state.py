from typing import Optional

from langgraph.graph import MessagesState


class AICompanionState(MessagesState):
    """State for the WACS conversation workflow.

    Simplified: text-only CS bot responses with per-bot memory.
    """

    summary: str
    memory_context: str
    bot_id: str
    bot_config: Optional[dict]
