"""大模型调用客户端：OpenAI 兼容协议，适配主流厂商。"""
import httpx

from .schemas import ModelConfig


class LLMClient:
    def __init__(self, config: ModelConfig):
        self.config = config

    def chat(self, system_prompt: str, user_prompt: str, timeout: int = 60) -> str:
        url = self.config.base_url.rstrip("/") + "/chat/completions"
        headers = {
            "Authorization": f"Bearer {self.config.api_key}",
            "Content-Type": "application/json",
        }
        body = {
            "model": self.config.model_name,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            "temperature": self.config.temperature,
            "max_tokens": self.config.max_tokens,
        }
        if self._supports_json_mode():
            body["response_format"] = {"type": "json_object"}
        with httpx.Client(timeout=timeout) as client:
            resp = client.post(url, headers=headers, json=body)
            resp.raise_for_status()
            data = resp.json()
        msg = data.get("choices", [{}])[0].get("message", {})
        content = msg.get("content", "") or ""
        # 推理模型 fallback：content 为空但 reasoning_content 存在时，尝试从中提取 JSON
        if not content.strip():
            reasoning = msg.get("reasoning_content", "") or ""
            if reasoning.strip():
                content = reasoning
            else:
                raise RuntimeError(
                    "大模型返回内容为空。请检查：1) API Key 是否正确；"
                    "2) 模型名是否正确；3) 如使用推理模型（deepseek-v4-flash/"
                    "deepseek-reasoner 等），请增大 max_tokens（建议 8000+），"
                    "或改用非推理模型（如 deepseek-chat）。"
                )
        return content

    def _supports_json_mode(self) -> bool:
        return self.config.provider in {"openai", "deepseek", "qwen"}
