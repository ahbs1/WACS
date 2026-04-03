from functools import lru_cache

from langgraph.graph import END, START, StateGraph

from ai_companion.graph.edges import route_after_conversation
from ai_companion.graph.nodes import (
    conversation_node,
    dynamic_tool_node,
    memory_extraction_node,
    memory_injection_node,
    summarize_conversation_node,
)
from ai_companion.graph.state import AICompanionState


@lru_cache(maxsize=1)
def create_workflow_graph():
    graph_builder = StateGraph(AICompanionState)

    graph_builder.add_node("memory_extraction_node", memory_extraction_node)
    graph_builder.add_node("memory_injection_node", memory_injection_node)
    graph_builder.add_node("conversation_node", conversation_node)
    graph_builder.add_node("dynamic_tool_node", dynamic_tool_node)
    graph_builder.add_node("summarize_conversation_node", summarize_conversation_node)

    graph_builder.add_edge(START, "memory_extraction_node")
    graph_builder.add_edge("memory_extraction_node", "memory_injection_node")
    graph_builder.add_edge("memory_injection_node", "conversation_node")

    # If conversation_node returns a tool call, route to dynamic_tool_node
    # If not, and it needs summarizing, route to summarize. Otherwise END.
    graph_builder.add_conditional_edges(
        "conversation_node", 
        route_after_conversation,
        {
            "tools": "dynamic_tool_node",
            "summarize": "summarize_conversation_node",
            "end": END
        }
    )
    
    # After tool execution, go back to conversation_node so the model can read the tool result and answer the user
    graph_builder.add_edge("dynamic_tool_node", "conversation_node")
    
    graph_builder.add_edge("summarize_conversation_node", END)

    return graph_builder


# Compiled without a checkpointer. Used for LangGraph Studio
graph = create_workflow_graph().compile()
