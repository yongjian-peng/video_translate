import logging
import time
from typing import List, Optional

import requests


class DeepLXTranslator:
    """本地 Docker DeepL / DeepLX HTTP API 翻译器。

    适配接口示例：
        POST http://192.168.126.135:1188/translate
        Authorization: Bearer <token>
        {
          "text": "Hello, world!",
          "source_lang": "EN",
          "target_lang": "ZH"
        }

    返回示例：
        {"code": 200, "data": "你好，世界！", ...}

    说明：
    - 该接口一次请求翻译一段文本；为了最大兼容性，这里按字幕逐条请求。
    - 与官方 DeepL API 不同，它不需要 DEEPL_AUTH_KEY，而是使用 DEEPLX_TOKEN。
    - Token 建议放到 .env，不建议写入命令行历史。
    """

    def __init__(
        self,
        api_url: str = "http://127.0.0.1:1188/translate",
        token: str = "",
        source_lang: str = "EN",
        target_lang: str = "ZH",
        timeout: int = 120,
        max_retries: int = 3,
        sleep_seconds: float = 0.2,
    ):
        self.api_url = (api_url or "http://127.0.0.1:1188/translate").strip()
        self.token = (token or "").strip()
        self.source_lang = (source_lang or "EN").upper()
        self.target_lang = (target_lang or "ZH").upper()
        self.timeout = timeout
        self.max_retries = max_retries
        self.sleep_seconds = sleep_seconds

    def _headers(self) -> dict:
        headers = {
            "Content-Type": "application/json",
            "User-Agent": "video_translate_prod/1.0",
        }
        if self.token:
            headers["Authorization"] = f"Bearer {self.token}"
        return headers

    def translate_one(self, text: str) -> str:
        text = (text or "").strip()
        if not text:
            return ""

        payload = {
            "text": text,
            "source_lang": self.source_lang,
            "target_lang": self.target_lang,
        }

        last_error: Optional[Exception] = None
        for attempt in range(1, self.max_retries + 1):
            try:
                response = requests.post(
                    self.api_url,
                    headers=self._headers(),
                    json=payload,
                    timeout=self.timeout,
                )
                response.encoding = "utf-8"

                if response.status_code == 401:
                    raise RuntimeError("DeepLX Docker 服务认证失败：HTTP 401，请检查 DEEPLX_TOKEN。")
                if response.status_code == 403:
                    raise RuntimeError("DeepLX Docker 服务拒绝访问：HTTP 403，请检查 token 或服务权限配置。")
                if response.status_code == 429:
                    raise RuntimeError("DeepLX Docker 服务请求过于频繁：HTTP 429。")

                response.raise_for_status()
                data = response.json()

                code = data.get("code")
                if code not in (None, 200):
                    raise RuntimeError(f"DeepLX Docker 服务返回异常：{data}")

                translated = data.get("data")
                if translated is None:
                    # 兼容极少数实现可能使用 translatedText 字段。
                    translated = data.get("translatedText")

                translated = str(translated or "").strip()
                if not translated:
                    raise RuntimeError(f"DeepLX Docker 服务返回空翻译：{data}")

                if self.sleep_seconds > 0:
                    time.sleep(self.sleep_seconds)
                return translated

            except Exception as exc:  # noqa: BLE001 - 翻译器统一重试
                last_error = exc
                wait = min(2 ** attempt, 20)
                logging.warning(
                    "DeepLX Docker 翻译失败，attempt %s/%s，%ss 后重试：%s",
                    attempt,
                    self.max_retries,
                    wait,
                    exc,
                )
                if attempt < self.max_retries:
                    time.sleep(wait)

        raise RuntimeError(f"DeepLX Docker 翻译失败: {last_error}")

    def translate_texts(self, texts: List[str]) -> List[str]:
        return [self.translate_one(text) if str(text or "").strip() else "" for text in texts]

    def check(self) -> str:
        result = self.translate_one("Hello, world!")
        logging.info("DeepLX Docker 连通性测试成功：%s", result)
        return result
