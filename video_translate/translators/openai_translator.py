import json
import logging
import os
import re
from typing import Any, Dict, List

from dotenv import load_dotenv
from tqdm import tqdm

from video_translate.core.utils import retry_call

try:
    from openai import OpenAI
except ImportError:  # DeepL/LibreTranslate 模式不强制依赖 OpenAI SDK
    OpenAI = None


class OpenAISegmentTranslator:
    """OpenAI 兼容接口字幕翻译器。

    保留原项目逻辑，便于已有 deepseek/openai 兼容接口继续使用。
    """

    def __init__(self, batch_size: int = 20):
        load_dotenv()
        api_key = os.getenv("OPENAI_API_KEY", "").strip()
        base_url = os.getenv("OPENAI_BASE_URL", "").strip()
        self.model = os.getenv("OPENAI_MODEL", "deepseek-chat").strip()
        self.batch_size = batch_size
        if OpenAI is None:
            raise RuntimeError("当前环境未安装 openai 包。若使用 OpenAI 翻译，请先安装 openai；若使用 DeepL/LibreTranslate，请设置 --translator deepl 或 --translator libretranslate。")
        if not api_key:
            raise RuntimeError("缺少 OPENAI_API_KEY，请在 .env 或系统环境变量中配置。")
        kwargs = {"api_key": api_key}
        if base_url:
            kwargs["base_url"] = base_url
        self.client = OpenAI(**kwargs)

    @staticmethod
    def _extract_json_array(text: str) -> List[str]:
        text = text.strip()
        text = re.sub(r"^```json\s*", "", text, flags=re.I)
        text = re.sub(r"^```\s*", "", text)
        text = re.sub(r"\s*```$", "", text)
        try:
            data = json.loads(text)
            if isinstance(data, list):
                return [str(x) for x in data]
            if isinstance(data, dict):
                for value in data.values():
                    if isinstance(value, list):
                        return [str(x) for x in value]
        except Exception:
            pass
        match = re.search(r"\[[\s\S]*\]", text)
        if match:
            data = json.loads(match.group(0))
            return [str(x) for x in data]
        raise ValueError("翻译接口没有返回 JSON 数组")

    def translate_texts(self, texts: List[str]) -> List[str]:
        system_prompt = (
            "你是专业字幕翻译助手。请把英文字幕翻译为自然、口语化、适合视频配音的简体中文。"
            "必须只返回 JSON 数组，数组长度必须和输入一致。不要返回 Markdown，不要解释，不要合并，不要拆分。"
            "技术名词、产品名、命令行、路径、数字不要乱翻译。"
        )
        payload = {"task": "translate_subtitles", "source_language": "English", "target_language": "Simplified Chinese", "items": texts}

        def call() -> List[str]:
            resp = self.client.chat.completions.create(
                model=self.model,
                temperature=0.2,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": json.dumps(payload, ensure_ascii=False)},
                ],
            )
            arr = self._extract_json_array(resp.choices[0].message.content or "")
            if len(arr) != len(texts):
                raise RuntimeError(f"翻译返回数量不一致：输入 {len(texts)}，返回 {len(arr)}")
            return [x.strip() for x in arr]

        return retry_call(call, retries=3, base_sleep=3, name="translate_batch")

    def translate_segments(self, segments: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        out: List[Dict[str, Any]] = []
        for i in tqdm(range(0, len(segments), self.batch_size), desc="OpenAI 翻译 chunk"):
            batch = segments[i:i + self.batch_size]
            texts = [x["en"] for x in batch]
            try:
                zh_texts = self.translate_texts(texts)
            except Exception as e:
                logging.warning("批量翻译失败，降级为逐条翻译：%s", e)
                zh_texts = [self.translate_texts([text])[0] for text in texts]
            for seg, zh in zip(batch, zh_texts):
                item = dict(seg)
                item["zh"] = zh
                out.append(item)
        return out
