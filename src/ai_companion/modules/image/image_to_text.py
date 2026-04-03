import base64
import logging
import os
from typing import Union

from langchain_core.messages import HumanMessage

from ai_companion.core.bot_config import BotConfig, LLMProvider

logger = logging.getLogger(__name__)


class ImageToText:
    """Image/video understanding using ChatGPT or Gemini multimodal vision.

    Uses the same LLM provider configured for the bot, so no extra API keys needed.
    """

    async def analyze_image(
        self,
        image_data: Union[str, bytes],
        prompt: str = "",
        bot_config: BotConfig = None,
    ) -> str:
        """Analyze an image using the bot's LLM multimodal vision.

        Args:
            image_data: File path (str) or binary image data (bytes).
            prompt: Prompt to guide the analysis.
            bot_config: Bot configuration for LLM selection.

        Returns:
            Text description/analysis of the image.
        """
        # Handle file path
        if isinstance(image_data, str):
            if not os.path.exists(image_data):
                raise ValueError(f"Image file not found: {image_data}")
            with open(image_data, "rb") as f:
                image_bytes = f.read()
        else:
            image_bytes = image_data

        if not image_bytes:
            raise ValueError("Image data cannot be empty")

        if not prompt:
            prompt = "Jelaskan apa yang kamu lihat di gambar ini secara detail."

        base64_image = base64.b64encode(image_bytes).decode("utf-8")

        # Use the bot's configured LLM for vision
        from ai_companion.graph.utils.helpers import get_chat_model

        model = get_chat_model(bot_config, temperature=0.3)

        # Create multimodal message (works with both ChatGPT and Gemini)
        message = HumanMessage(
            content=[
                {"type": "text", "text": prompt},
                {
                    "type": "image_url",
                    "image_url": {"url": f"data:image/jpeg;base64,{base64_image}"},
                },
            ]
        )

        try:
            response = await model.ainvoke([message])
            description = response.content
            logger.info(f"Image analyzed: {description[:100]}...")
            return description
        except Exception as e:
            logger.error(f"Failed to analyze image: {e}")
            raise RuntimeError(f"Image analysis failed: {str(e)}") from e
