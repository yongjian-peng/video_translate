import logging
from typing import Any, Dict, List, Protocol

from tqdm import tqdm

from video_translate.translators.deepl_translator import DeepLTranslator
from video_translate.translators.deeplx_translator import DeepLXTranslator
from video_translate.translators.libretranslate_translator import LibreTranslateTranslator
from video_translate.translators.openai_translator import OpenAISegmentTranslator
from video_translate.translators.text_utils import normalize_terms, wrap_zh_text


class SegmentTranslator(Protocol):
    def translate_segments(self, segments: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        ...


class CopySegmentTranslator:
    """translator=none 时使用：把英文复制到 zh 字段。"""

    def translate_segments(self, segments: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        return [dict(seg, zh=str(seg.get("en", "")).strip()) for seg in segments]


class LibreTranslateSegmentTranslator:
    """把 LibreTranslateTranslator 适配成 pipeline 需要的 translate_segments 接口。"""

    def __init__(
        self,
        api_url: str,
        source_lang: str = "en",
        target_lang: str = "zh",
        batch_size: int = 20,
        timeout: int = 120,
        sleep_seconds: float = 0.2,
        max_retries: int = 3,
    ):
        self.batch_size = batch_size
        self.client = LibreTranslateTranslator(
            api_url=api_url,
            source_lang=source_lang,
            target_lang=target_lang,
            timeout=timeout,
            sleep_seconds=sleep_seconds,
            max_retries=max_retries,
        )

    def check(self) -> str:
        result = self.client.translate_one("Hello, this is a test.")
        logging.info("LibreTranslate 连通性测试成功：%s", result)
        return result

    def translate_texts(self, texts: List[str]) -> List[str]:
        zh_texts = self.client.translate_texts(texts)
        return [wrap_zh_text(normalize_terms(x), max_len=22) for x in zh_texts]

    def translate_segments(self, segments: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        out: List[Dict[str, Any]] = []
        for i in tqdm(range(0, len(segments), self.batch_size), desc="LibreTranslate 翻译 chunk"):
            batch = segments[i:i + self.batch_size]
            texts = [str(x.get("en", "")).strip() for x in batch]
            try:
                zh_texts = self.translate_texts(texts)
            except Exception as e:
                logging.warning("LibreTranslate 批量翻译失败，降级为逐条翻译：%s", e)
                zh_texts = [self.translate_texts([text])[0] if text else "" for text in texts]

            if len(zh_texts) != len(batch):
                raise RuntimeError(f"LibreTranslate 翻译返回数量不一致：输入 {len(batch)}，返回 {len(zh_texts)}")

            for seg, zh in zip(batch, zh_texts):
                item = dict(seg)
                item["zh"] = zh
                out.append(item)
        return out


class DeepLXSegmentTranslator:
    """把本地 Docker DeepL/DeepLX 接口适配成 pipeline 需要的 translate_segments 接口。"""

    def __init__(
        self,
        api_url: str,
        token: str = "",
        source_lang: str = "EN",
        target_lang: str = "ZH",
        batch_size: int = 20,
        timeout: int = 120,
        sleep_seconds: float = 0.2,
        max_retries: int = 3,
    ):
        self.batch_size = batch_size
        self.client = DeepLXTranslator(
            api_url=api_url,
            token=token,
            source_lang=source_lang,
            target_lang=target_lang,
            timeout=timeout,
            sleep_seconds=sleep_seconds,
            max_retries=max_retries,
        )

    def check(self) -> str:
        return self.client.check()

    def translate_texts(self, texts: List[str]) -> List[str]:
        zh_texts = self.client.translate_texts(texts)
        return [wrap_zh_text(normalize_terms(x), max_len=22) for x in zh_texts]

    def translate_segments(self, segments: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        out: List[Dict[str, Any]] = []
        for i in tqdm(range(0, len(segments), self.batch_size), desc="Docker DeepL 翻译 chunk"):
            batch = segments[i:i + self.batch_size]
            texts = [str(x.get("en", "")).strip() for x in batch]
            try:
                zh_texts = self.translate_texts(texts)
            except Exception as e:
                logging.warning("Docker DeepL 批量翻译失败，降级为逐条翻译：%s", e)
                zh_texts = [self.translate_texts([text])[0] if text else "" for text in texts]

            if len(zh_texts) != len(batch):
                raise RuntimeError(f"Docker DeepL 翻译返回数量不一致：输入 {len(batch)}，返回 {len(zh_texts)}")

            for seg, zh in zip(batch, zh_texts):
                item = dict(seg)
                item["zh"] = zh
                out.append(item)
        return out


class DeepLSegmentTranslator:
    """把 DeepLTranslator 适配成 pipeline 需要的 translate_segments 接口。"""

    def __init__(
        self,
        auth_key: str,
        api_url: str = "https://api-free.deepl.com/v2/translate",
        source_lang: str = "EN",
        target_lang: str = "ZH",
        batch_size: int = 20,
        timeout: int = 120,
        sleep_seconds: float = 0.2,
        max_retries: int = 3,
        formality: str = "",
        model_type: str = "",
        glossary_id: str = "",
        context: str = "",
        show_billed_characters: bool = False,
    ):
        self.batch_size = batch_size
        self.client = DeepLTranslator(
            auth_key=auth_key,
            api_url=api_url,
            source_lang=source_lang,
            target_lang=target_lang,
            timeout=timeout,
            sleep_seconds=sleep_seconds,
            max_retries=max_retries,
            formality=formality,
            model_type=model_type,
            glossary_id=glossary_id,
            context=context,
            show_billed_characters=show_billed_characters,
        )

    def check(self) -> str:
        return self.client.check()

    def translate_texts(self, texts: List[str]) -> List[str]:
        zh_texts = self.client.translate_texts(texts)
        return [wrap_zh_text(normalize_terms(x), max_len=22) for x in zh_texts]

    def translate_segments(self, segments: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        out: List[Dict[str, Any]] = []
        for i in tqdm(range(0, len(segments), self.batch_size), desc="DeepL 翻译 chunk"):
            batch = segments[i:i + self.batch_size]
            texts = [str(x.get("en", "")).strip() for x in batch]
            try:
                zh_texts = self.translate_texts(texts)
            except Exception as e:
                logging.warning("DeepL 批量翻译失败，降级为逐条翻译：%s", e)
                zh_texts = [self.translate_texts([text])[0] if text else "" for text in texts]

            if len(zh_texts) != len(batch):
                raise RuntimeError(f"DeepL 翻译返回数量不一致：输入 {len(batch)}，返回 {len(zh_texts)}")

            for seg, zh in zip(batch, zh_texts):
                item = dict(seg)
                item["zh"] = zh
                out.append(item)
        return out
