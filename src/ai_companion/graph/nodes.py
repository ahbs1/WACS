from langchain_core.messages import AIMessage, HumanMessage, RemoveMessage, ToolMessage
from langchain_core.runnables import RunnableConfig

from ai_companion.core.bot_config import BotConfig
from ai_companion.graph.state import AICompanionState
from ai_companion.graph.utils.chains import get_character_response_chain
from ai_companion.graph.utils.helpers import get_chat_model
from ai_companion.graph.utils.tools import get_webhook_tool
from ai_companion.modules.memory.long_term.memory_manager import get_memory_manager
from ai_companion.settings import settings


def _get_bot_config(state: AICompanionState) -> BotConfig:
    """Extract BotConfig from state, or return None."""
    config_dict = state.get("bot_config")
    if config_dict:
        return BotConfig(**config_dict)
    return None


async def dynamic_tool_node(state: AICompanionState):
    """Execute dynamic tools bound to the specific bot."""
    bot_config = _get_bot_config(state)
    if not bot_config or not bot_config.enable_tools or not bot_config.tools_webhook_url:
        return {}
    
    webhook_tool = get_webhook_tool(bot_config.tools_webhook_url, bot_config.api_key_webhook)
    last_message = state["messages"][-1]
    
    if not hasattr(last_message, "tool_calls") or not last_message.tool_calls:
        return {}
        
    outputs = []
    for tool_call in last_message.tool_calls:
        if tool_call["name"] == "trigger_external_system":
            try:
                # the tool takes 'action' and 'payload_json_string'
                result = webhook_tool.invoke(tool_call["args"])
            except Exception as e:
                result = f"Error: {e}"
            outputs.append(ToolMessage(content=str(result), name=tool_call["name"], tool_call_id=tool_call["id"]))
            
    return {"messages": outputs}


async def conversation_node(state: AICompanionState, config: RunnableConfig):
    """Generate a text response using the bot's LLM and system prompt."""
    bot_config = _get_bot_config(state)
    memory_context = state.get("memory_context", "")

    chain = get_character_response_chain(bot_config, state.get("summary", ""))

    response = await chain.ainvoke(
        {
            "messages": state["messages"],
            "memory_context": memory_context,
        },
        config,
    )
    
    # We clean asterisks if it's just text
    if getattr(response, "content", None) and isinstance(response.content, str) and not getattr(response, "tool_calls", None):
        response.content = response.content.replace("*", "")
        
    return {"messages": response}


async def summarize_conversation_node(state: AICompanionState):
    """Summarize long conversations to keep context window manageable."""
    bot_config = _get_bot_config(state)
    model = get_chat_model(bot_config)
    summary = state.get("summary", "")

    if summary:
        summary_message = (
            f"This is summary of the conversation to date: {summary}\n\n"
            "Extend the summary by taking into account the new messages above:"
        )
    else:
        summary_message = (
            "Create a summary of the conversation above. "
            "The summary must be a short description of the conversation so far, "
            "but that captures all the relevant information shared:"
        )

    messages = state["messages"] + [HumanMessage(content=summary_message)]
    response = await model.ainvoke(messages)

    delete_messages = [RemoveMessage(id=m.id) for m in state["messages"][: -settings.TOTAL_MESSAGES_AFTER_SUMMARY]]
    return {"summary": response.content, "messages": delete_messages}


async def memory_extraction_node(state: AICompanionState):
    """Extract and store important information from the last message."""
    bot_config = _get_bot_config(state)

    if bot_config and not bot_config.enable_memory:
        return {}

    if not state["messages"]:
        return {}

    collection_name = bot_config.memory_collection if bot_config else "long_term_memory"
    memory_manager = get_memory_manager(collection_name, bot_config)
    await memory_manager.extract_and_store_memories(state["messages"][-1])
    return {}


def memory_injection_node(state: AICompanionState):
    """Retrieve and inject relevant memories into the conversation context."""
    bot_config = _get_bot_config(state)

    if bot_config and not bot_config.enable_memory:
        return {"memory_context": ""}

    collection_name = bot_config.memory_collection if bot_config else "long_term_memory"
    memory_manager = get_memory_manager(collection_name, bot_config)

    recent_context = " ".join([m.content for m in state["messages"][-3:]])
    memories = memory_manager.get_relevant_memories(recent_context)
    memory_context = memory_manager.format_memories_for_prompt(memories)

    return {"memory_context": memory_context}
