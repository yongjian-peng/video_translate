import logging
from argparse import Namespace
from typing import Optional

from video_translate.translators.openai_translator import OpenAISegmentTranslator
from video_translate.translators.segment_translators import (
    CopySegmentTranslator,
    DeepLSegmentTranslator,
    DeepLXSegmentTranslator,
    LibreTranslateSegmentTranslator,
    SegmentTranslator,
)


class TranslatorFactory:
    """翻译器工厂。新增翻译供应商时，只扩展这里和一个具体策略类。"""

    @staticmethod
    def create(args: Namespace) -> SegmentTranslator:
        translator_type = (args.translator or "deepl").lower()

        if translator_type == "deepl":
            logging.info(
                "使用 DeepL API 翻译：url=%s, source=%s, target=%s",
                args.deepl_api_url,
                args.deepl_source_lang,
                args.deepl_target_lang,
            )
            translator = DeepLSegmentTranslator(
                auth_key=args.deepl_auth_key,
                api_url=args.deepl_api_url,
                source_lang=args.deepl_source_lang,
                target_lang=args.deepl_target_lang,
                batch_size=args.translate_batch_size,
                timeout=args.translate_timeout,
                sleep_seconds=args.translate_sleep,
                formality=args.deepl_formality,
                model_type=args.deepl_model_type,
                glossary_id=args.deepl_glossary_id,
                context=args.deepl_context,
                show_billed_characters=args.deepl_show_billed_characters,
            )
            if not args.skip_translator_check:
                translator.check()
            return translator


        if translator_type in ("deeplx", "deepl-docker"):
            logging.info(
                "使用本地 Docker DeepL/DeepLX 翻译：url=%s, source=%s, target=%s",
                args.deeplx_url,
                args.deeplx_source_lang,
                args.deeplx_target_lang,
            )
            translator = DeepLXSegmentTranslator(
                api_url=args.deeplx_url,
                token=args.deeplx_token,
                source_lang=args.deeplx_source_lang,
                target_lang=args.deeplx_target_lang,
                batch_size=args.translate_batch_size,
                timeout=args.translate_timeout,
                sleep_seconds=args.translate_sleep,
            )
            if not args.skip_translator_check:
                translator.check()
            return translator

        if translator_type == "libretranslate":
            logging.info(
                "使用 LibreTranslate 翻译：url=%s, source=%s, target=%s",
                args.libretranslate_url,
                args.source_lang,
                args.target_lang,
            )
            translator = LibreTranslateSegmentTranslator(
                api_url=args.libretranslate_url,
                source_lang=args.source_lang,
                target_lang=args.target_lang,
                batch_size=args.translate_batch_size,
                timeout=args.translate_timeout,
                sleep_seconds=args.translate_sleep,
            )
            if not args.skip_translator_check:
                translator.check()
            return translator

        if translator_type == "openai":
            logging.info("使用 OpenAI 兼容接口翻译")
            return OpenAISegmentTranslator(batch_size=args.translate_batch_size)

        if translator_type == "none":
            logging.info("translator=none，将直接复制英文到 zh 字段")
            return CopySegmentTranslator()

        raise ValueError(f"不支持的翻译器类型：{args.translator}")
