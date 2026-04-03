import logging
import os
import uuid
from datetime import datetime
from typing import Dict, List, Optional

from langchain_core.messages import BaseMessage
from pydantic import BaseModel, Field

from ai_companion.core.bot_config import BotConfig
from ai_companion.core.prompts import MEMORY_ANALYSIS_PROMPT
from ai_companion.modules.memory.long_term.vector_store import get_vector_store
from ai_companion.settings import settings


class MemoryAnalysis(BaseModel):
    """Result of analyzing a message for memory-worthy content."""

    is_important: bool = Field(
        ...,
        description="Whether the message is important enough to be stored as a memory",
    )
    formatted_memory: Optional[str] = Field(..., description="The formatted memory to be stored")


class MemoryManager:
    """Manager class for handling long-term memory operations.

    Now supports per-bot collection names and LLM providers.
    """

    def __init__(self, collection_name: str = "long_term_memory", bot_config: BotConfig = None):
        self.vector_store = get_vector_store(collection_name)
        self.logger = logging.getLogger(__name__)
        self.bot_config = bot_config

        # Use bot-specific LLM for memory analysis
        from ai_companion.graph.utils.helpers import get_chat_model

        self.llm = get_chat_model(bot_config, temperature=0.1).with_structured_output(MemoryAnalysis)

    async def _analyze_memory(self, message: str) -> MemoryAnalysis:
        """Analyze a message to determine importance and format if needed."""
        prompt = MEMORY_ANALYSIS_PROMPT.format(message=message)
        return await self.llm.ainvoke(prompt)

    async def extract_and_store_memories(self, message: BaseMessage) -> None:
        """Extract important information from a message and store in vector store."""
        if message.type != "human":
            return

        analysis = await self._analyze_memory(message.content)
        if analysis.is_important and analysis.formatted_memory:
            similar = self.vector_store.find_similar_memory(analysis.formatted_memory)
            if similar:
                self.logger.info(f"Similar memory already exists: '{analysis.formatted_memory}'")
                return

            self.logger.info(f"Storing new memory: '{analysis.formatted_memory}'")
            self.vector_store.store_memory(
                text=analysis.formatted_memory,
                metadata={
                    "id": str(uuid.uuid4()),
                    "timestamp": datetime.now().isoformat(),
                },
            )

    def get_relevant_memories(self, context: str) -> List[str]:
        """Retrieve relevant memories based on the current context."""
        top_k = self.bot_config.knowledge_top_k if self.bot_config else settings.MEMORY_TOP_K
        memories = self.vector_store.search_memories(context, k=top_k)
        if memories:
            for memory in memories:
                self.logger.debug(f"Memory: '{memory.text}' (score: {memory.score:.2f})")
        return [memory.text for memory in memories]

    def format_memories_for_prompt(self, memories: List[str]) -> str:
        """Format retrieved memories as bullet points."""
        if not memories:
            return ""
        return "\n".join(f"- {memory}" for memory in memories)


# Cache memory managers per collection
_memory_managers: Dict[str, MemoryManager] = {}


def get_memory_manager(collection_name: str = "long_term_memory", bot_config: BotConfig = None) -> MemoryManager:
    """Get or create a MemoryManager for the given collection."""
    if collection_name not in _memory_managers:
        _memory_managers[collection_name] = MemoryManager(collection_name, bot_config)
    return _memory_managers[collection_name]
