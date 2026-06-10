import dashscope
import logging
from dashscope import Generation, TextEmbedding
from tenacity import retry, stop_after_attempt, wait_exponential
from src.config import settings
from http import HTTPStatus
from typing import List

logger = logging.getLogger(__name__)

class DashScopeLLM:
    def __init__(self, model=None, api_key=None, enable_thinking=None):
        self.model = model or settings.DASHSCOPE_MODEL
        self.enable_thinking = settings.DASHSCOPE_ENABLE_THINKING if enable_thinking is None else enable_thinking
        self.api_key = api_key or settings.DASHSCOPE_API_KEY
        dashscope.api_key = self.api_key

    @retry(stop=stop_after_attempt(3), wait=wait_exponential(multiplier=1, min=2, max=10))
    def generate(self, prompt: str, system_prompt: str = None, temperature: float = 0.6) -> str:
        logger.info(
            f"Generating with model {self.model}, temperature={temperature}, thinking={self.enable_thinking}..."
        )
        
        messages = []
        if system_prompt:
            messages.append({'role': 'system', 'content': system_prompt})
        messages.append({'role': 'user', 'content': prompt})

        call_kwargs = {
            "model": self.model,
            "messages": messages,
            "result_format": "message",
            "temperature": temperature
        }
        response = None
        if self.enable_thinking:
            try:
                response = Generation.call(**call_kwargs, enable_thinking=True)
            except TypeError:
                response = Generation.call(**call_kwargs)
        else:
            response = Generation.call(**call_kwargs)
        logger.info(f"DashScope response status: {response.status_code}")

        if (
            self.enable_thinking
            and response.status_code != HTTPStatus.OK
            and "thinking" in f"{response.code} {response.message}".lower()
        ):
            logger.warning("Thinking mode rejected by endpoint, fallback to normal generation.")
            response = Generation.call(**call_kwargs)
            logger.info(f"DashScope fallback response status: {response.status_code}")

        if response.status_code == HTTPStatus.OK:
            return response.output.choices[0].message.content
        else:
            raise Exception(f"DashScope API Error: {response.code} - {response.message}")

    @retry(stop=stop_after_attempt(3), wait=wait_exponential(multiplier=1, min=2, max=10))
    def get_embeddings(self, text: str) -> List[float]:
        """Get vector embeddings for text using text-embedding-v1"""
        logger.info("Generating embeddings...")
        resp = TextEmbedding.call(
            model=TextEmbedding.Models.text_embedding_v1,
            input=text
        )
        if resp.status_code == HTTPStatus.OK:
            return resp.output.embeddings[0].embedding
        else:
            raise Exception(f"DashScope Embedding Error: {resp.code} - {resp.message}")
