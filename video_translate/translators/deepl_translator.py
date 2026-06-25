import logging
import time
from typing import Dict, List, Optional

import requests


class DeepLTranslator:
    """DeepL HTTP API 翻译器。

    说明：
    - 使用 DeepL REST API，不依赖 deepl 官方 SDK。
    - 适合 video_translate_prod 的字幕分段翻译。
    - 支持批量 text 数组，返回顺序与输入顺序一致。
    - API Key 建议放在 .env 的 DEEPL_AUTH_KEY，不建议写进命令行历史。
    """

    def __init__(
        self,
        auth_key: str,
        api_url: str = "https://api-free.deepl.com/v2/translate",
        source_lang: str = "EN",
        target_lang: str = "ZH",
        timeout: int = 120,
        max_retries: int = 3,
        sleep_seconds: float = 0.2,
        formality: str = "",
        model_type: str = "",
        glossary_id: str = "",
        context: str = "",
        preserve_formatting: bool = True,
        split_sentences: str = "1",
        show_billed_characters: bool = False,
    ):
        self.auth_key = (auth_key or "").strip()
        if not self.auth_key:
            raise RuntimeError("缺少 DEEPL_AUTH_KEY，请在 .env 或系统环境变量中配置 DeepL API Key。")

        self.api_url = (api_url or "https://api-free.deepl.com/v2/translate").strip()
        self.source_lang = (source_lang or "EN").upper()
        self.target_lang = (target_lang or "ZH").upper()
        self.timeout = timeout
        self.max_retries = max_retries
        self.sleep_seconds = sleep_seconds
        self.formality = (formality or "").strip()
        self.model_type = (model_type or "").strip()
        self.glossary_id = (glossary_id or "").strip()
        self.context = context or ""
        self.preserve_formatting = preserve_formatting
        self.split_sentences = split_sentences or "1"
        self.show_billed_characters = show_billed_characters

    def _build_payload(self, texts: List[str]) -> Dict[str, object]:
        payload: Dict[str, object] = {
            "text": texts,
            "target_lang": self.target_lang,
            "source_lang": self.source_lang,
            "preserve_formatting": self.preserve_formatting,
            "split_sentences": self.split_sentences,
        }
        if self.formality:
            payload["formality"] = self.formality
        if self.model_type:
            payload["model_type"] = self.model_type
        if self.glossary_id:
            payload["glossary_id"] = self.glossary_id
        if self.context:
            payload["context"] = self.context
        if self.show_billed_characters:
            payload["show_billed_characters"] = True
        return payload

    def translate_texts(self, texts: List[str]) -> List[str]:
        texts = [(text or "").strip() for text in texts]
        if not texts:
            return []

        # DeepL 会对空字符串报错，这里用占位方式保持返回数量一致。
        non_empty_map = []
        non_empty_texts = []
        for idx, text in enumerate(texts):
            if text:
                non_empty_map.append(idx)
                non_empty_texts.append(text)

        if not non_empty_texts:
            return ["" for _ in texts]

        headers = {
            "Authorization": f"DeepL-Auth-Key {self.auth_key}",
            "Content-Type": "application/json",
            "User-Agent": "video_translate_prod/1.0",
        }
        payload = self._build_payload(non_empty_texts)

        last_error: Optional[Exception] = None
        for attempt in range(1, self.max_retries + 1):
            try:
                response = requests.post(
                    self.api_url,
                    headers=headers,
                    json=payload,
                    timeout=self.timeout,
                )
                response.encoding = "utf-8"

                if response.status_code == 456:
                    raise RuntimeError("DeepL 额度已用完或达到账户限制，HTTP 456。")
                if response.status_code == 403:
                    raise RuntimeError("DeepL 认证失败或 API URL 与 Key 类型不匹配。Free Key 用 api-free.deepl.com，付费 Key 用 api.deepl.com。")
                if response.status_code == 429:
                    raise RuntimeError("DeepL 请求过于频繁，HTTP 429。")

                response.raise_for_status()
                data = response.json()
                translations = data.get("translations", [])
                if len(translations) != len(non_empty_texts):
                    raise RuntimeError(
                        f"DeepL 返回数量不一致：输入 {len(non_empty_texts)}，返回 {len(translations)}，响应={data}"
                    )

                result = ["" for _ in texts]
                for original_idx, item in zip(non_empty_map, translations):
                    result[original_idx] = str(item.get("text", "")).strip()

                billed = data.get("billed_characters")
                if billed is not None:
                    logging.info("DeepL billed_characters=%s", billed)

                if self.sleep_seconds > 0:
                    time.sleep(self.sleep_seconds)
                return result

            except Exception as exc:
                last_error = exc
                wait = min(2 ** attempt, 20)
                logging.warning(
                    "DeepL 翻译失败，attempt %s/%s，%ss 后重试：%s",
                    attempt,
                    self.max_retries,
                    wait,
                    exc,
                )
                if attempt < self.max_retries:
                    time.sleep(wait)

        raise RuntimeError(f"DeepL 翻译失败: {last_error}")

    def check(self) -> str:
        result = self.translate_texts(["Hello, this is a test."])[0]
        logging.info("DeepL 连通性测试成功：%s", result)
        return result
