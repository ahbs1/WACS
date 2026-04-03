import base64
import logging
import os
from typing import Optional, Union

from ai_companion.core.bot_config import BotConfig, LLMProvider

logger = logging.getLogger(__name__)


class SpeechToText:
    """Speech-to-text using OpenAI Whisper API.

    Works with both ChatGPT and Gemini bot configs — uses OpenAI Whisper for STT
    since it's the most reliable. Requires OPENAI_API_KEY to be set.
    """

    def __init__(self):
        self._client = None

    @property
    def client(self):
        if self._client is None:
            from openai import OpenAI

            api_key = os.getenv("OPENAI_API_KEY", "")
            if not api_key:
                raise ValueError("OPENAI_API_KEY is required for speech-to-text")
            self._client = OpenAI(api_key=api_key)
        return self._client

    async def transcribe(self, audio_data: bytes) -> str:
        """Transcribe audio to text using OpenAI Whisper.

        Args:
            audio_data: Binary audio data (any format: ogg, mp3, wav, etc.)

        Returns:
            Transcribed text string.
        """
        if not audio_data:
            raise ValueError("Audio data cannot be empty")

        import tempfile

        try:
            with tempfile.NamedTemporaryFile(suffix=".ogg", delete=False) as temp_file:
                temp_file.write(audio_data)
                temp_file_path = temp_file.name

            try:
                with open(temp_file_path, "rb") as audio_file:
                    transcription = self.client.audio.transcriptions.create(
                        model="whisper-1",
                        file=audio_file,
                        response_format="text",
                    )

                if not transcription:
                    raise RuntimeError("Transcription result is empty")

                logger.info(f"Audio transcribed: {transcription[:100]}...")
                return transcription

            finally:
                os.unlink(temp_file_path)

        except Exception as e:
            logger.error(f"Speech-to-text failed: {e}")
            raise RuntimeError(f"Speech-to-text conversion failed: {str(e)}") from e
