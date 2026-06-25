import logging
import time
from typing import List

import requests


class LibreTranslateTranslator:
    """LibreTranslate HTTP API 翻译器。

    用于 video_translate_prod 的长视频字幕翻译：
    - 只翻译字幕正文，不处理时间轴。
    - 默认英文 en -> 中文 zh。
    - 通过 response.encoding = "utf-8" 避免 Windows 中文乱码。
    """

    def __init__(
        self,
        api_url: str,
        source_lang: str = "en",
        target_lang: str = "zh",
        timeout: int = 120,
        max_retries: int = 3,
        sleep_seconds: float = 0.2,
    ):
        self.api_url = api_url.rstrip("/")
        self.source_lang = source_lang
        self.target_lang = target_lang
        self.timeout = timeout
        self.max_retries = max_retries
        self.sleep_seconds = sleep_seconds

    def translate_one(self, text: str) -> str:
        text = (text or "").strip()
        if not text:
            return ""

        payload = {
            "q": text,
            "source": self.source_lang,
            "target": self.target_lang,
            "format": "text",
        }

        last_error = None
        for attempt in range(1, self.max_retries + 1):
            try:
                response = requests.post(
                    self.api_url,
                    json=payload,
                    timeout=self.timeout,
                )
                response.encoding = "utf-8"
                response.raise_for_status()

                data = response.json()
                translated = str(data.get("translatedText", "")).strip()
                if not translated:
                    raise RuntimeError(f"LibreTranslate 返回为空: {data}")

                if self.sleep_seconds > 0:
                    time.sleep(self.sleep_seconds)
                return translated

            except Exception as exc:
                last_error = exc
                wait = min(2 ** attempt, 10)
                logging.warning(
                    "LibreTranslate 翻译失败，attempt %s/%s，%ss 后重试：%s",
                    attempt,
                    self.max_retries,
                    wait,
                    exc,
                )
                if attempt < self.max_retries:
                    time.sleep(wait)

        raise RuntimeError(f"LibreTranslate 翻译失败: {last_error}")

    def translate_texts(self, texts: List[str]) -> List[str]:
        return [self.translate_one(text) for text in texts]


def normalize_terms(text: str) -> str:
    """修正常见技术词误翻译。"""
    replace_map = {
        "开放人工智能": "OpenAI",
        "聊天GPT": "ChatGPT",
        "聊天 GPT": "ChatGPT",
        "蟒蛇": "Python",
        "码头工人": "Docker",
        "吉特哈布": "GitHub",
        "应用程序接口": "API",
        "命令提示": "命令行",
    }
    for wrong, right in replace_map.items():
        text = text.replace(wrong, right)
    return text


def wrap_zh_text(text: str, max_len: int = 22) -> str:
    """控制中文字幕每行长度，避免字幕太长挡住画面。"""
    text = (text or "").strip()
    if len(text) <= max_len:
        return text

    lines = []
    while len(text) > max_len:
        lines.append(text[:max_len])
        text = text[max_len:]
    if text:
        lines.append(text)
    return "\n".join(lines)
