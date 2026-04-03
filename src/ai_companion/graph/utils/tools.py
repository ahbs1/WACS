import httpx
import logging
from langchain_core.tools import tool

logger = logging.getLogger(__name__)

def get_webhook_tool(webhook_url: str, api_key: str = ""):
    """Create a LangChain tool that triggers an external webhook."""
    
    @tool
    def trigger_external_system(action: str, payload_json_string: str) -> str:
        """Trigger an external system or API to perform an action.
        
        Args:
            action: The type of action to perform (e.g., "order_item", "search_invoice", "check_stock").
            payload_json_string: A JSON formatted string containing the parameters for the action.
            
        Returns:
            The response from the external system, telling you if the action succeeded or the data you requested.
        """
        if not webhook_url:
            return "Error: External webhook URL is not configured."

        headers = {"Content-Type": "application/json"}
        if api_key:
            headers["Authorization"] = f"Bearer {api_key}"

        try:
            with httpx.Client(timeout=15.0) as client:
                res = client.post(
                    webhook_url, 
                    json={"action": action, "payload": payload_json_string}, 
                    headers=headers
                )
                res.raise_for_status()
                return f"Success: {res.text}"
        except httpx.HTTPStatusError as e:
            return f"API Error ({e.response.status_code}): {e.response.text}"
        except Exception as e:
            return f"Connection Error: {str(e)}"

    return trigger_external_system
