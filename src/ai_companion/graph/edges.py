from ai_companion.graph.state import AICompanionState
from ai_companion.settings import settings


def route_after_conversation(state: AICompanionState):
    """Determine whether to use tools, summarize, or end."""
    if not state["messages"]:
        return "end"
        
    last_message = state["messages"][-1]
    
    # If the model decided to call a tool, route to tool node
    if hasattr(last_message, "tool_calls") and last_message.tool_calls:
        return "tools"
        
    # Otherwise check if we need to summarize
    num_messages = len(state["messages"])
    if num_messages >= settings.TOTAL_MESSAGES_SUMMARY_TRIGGER:
        return "summarize"
        
    return "end"
