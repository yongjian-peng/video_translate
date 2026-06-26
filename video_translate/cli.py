import argparse
import logging
import os
import sys

from dotenv import load_dotenv

from video_translate.pipeline.pipeline import LongVideoPipeline


def parse_args():
    load_dotenv()
    p = argparse.ArgumentParser(description="长视频英文转中文：分段识别、翻译、配音、合并，支持断点续跑。")
    p.add_argument("--video", required=True, help="输入视频路径")
    p.add_argument("--workdir", required=True, help="任务输出目录")
    p.add_argument("--segment-seconds", type=int, default=600, help="每个片段秒数，默认 600 秒")
    p.add_argument("--whisper-model", default="small", help="tiny/base/small/medium/large-v3 或本地模型目录")
    p.add_argument("--device", default="cpu", help="cpu 或 cuda")
    p.add_argument("--compute-type", default="int8", help="CPU 推荐 int8；CUDA 推荐 float16")
    p.add_argument("--beam-size", type=int, default=1, help="CPU 建议 1，质量优先可设为 5")
    p.add_argument("--translate-batch-size", type=int, default=20, help="每批翻译字幕数量")
    p.add_argument("--voice", default="zh-CN-XiaoxiaoNeural", help="Edge TTS 声音")
    p.add_argument("--rate", default="+5%", help="Edge TTS 语速，如 +5%、+10%、-10%")
    p.add_argument("--tts-retries", type=int, default=3, help="TTS 失败重试次数")
    p.add_argument("--burn-subtitles", action="store_true", help="烧录中文字幕到最终视频。不加该参数时 subtitle 模式会生成软字幕 mp4。")
    p.add_argument(
        "--output-mode",
        default=os.getenv("OUTPUT_MODE", "dub"),
        choices=["dub", "subtitle", "both"],
        help="输出模式：dub=中文配音视频；subtitle=保留原英文音频+中文字幕；both=两种都生成。",
    )
    p.add_argument(
        "--stage",
        default=os.getenv("PIPELINE_STAGE", "all"),
        choices=["all", "transcribe", "translate", "tts", "merge", "translate-merge", "tts-merge"],
        help=(
            "分阶段执行：all=完整流程；transcribe=只切音频并 Whisper 识别英文；"
            "translate=只翻译英文到中文；tts=只生成中文配音分段；"
            "merge=只合并/烧录字幕；translate-merge=翻译后直接合并；tts-merge=TTS 后直接合并。"
        ),
    )
    p.add_argument("--skip-translate", action="store_true", help="跳过翻译，只生成英文字幕")
    p.add_argument("--skip-tts", action="store_true", help="跳过 TTS，只生成字幕")
    p.add_argument("--skip-merge", action="store_true", help="跳过最终合并")
    p.add_argument("--force-step", choices=["audio", "transcribe", "translate", "tts", "merge"], help="强制重跑某个阶段")
    p.add_argument(
        "--translator",
        default=os.getenv("TRANSLATOR", "deepl"),
        choices=["deepl", "deeplx", "deepl-docker", "libretranslate", "openai", "none"],
        help="翻译器类型：deepl=官方 DeepL；deeplx/deepl-docker=本地 Docker DeepL/DeepLX；libretranslate/openai/none。",
    )

    p.add_argument(
        "--deepl-auth-key",
        default=os.getenv("DEEPL_AUTH_KEY", ""),
        help="DeepL API Key。建议配置在 .env 的 DEEPL_AUTH_KEY，不建议写进命令行。",
    )
    p.add_argument(
        "--deepl-api-url",
        default=os.getenv("DEEPL_API_URL", "https://api-free.deepl.com/v2/translate"),
        help="DeepL 翻译接口。Free Key 用 https://api-free.deepl.com/v2/translate，付费 Key 用 https://api.deepl.com/v2/translate。",
    )
    p.add_argument("--deepl-source-lang", default=os.getenv("DEEPL_SOURCE_LANG", "EN"), help="DeepL 源语言，英文用 EN。")
    p.add_argument("--deepl-target-lang", default=os.getenv("DEEPL_TARGET_LANG", "ZH"), help="DeepL 目标语言，中文用 ZH。")
    p.add_argument("--deepl-formality", default=os.getenv("DEEPL_FORMALITY", ""), help="DeepL 语气参数，可留空。")
    p.add_argument("--deepl-model-type", default=os.getenv("DEEPL_MODEL_TYPE", ""), help="DeepL 模型类型，可留空。")
    p.add_argument("--deepl-glossary-id", default=os.getenv("DEEPL_GLOSSARY_ID", ""), help="DeepL glossary_id，可留空。")
    p.add_argument("--deepl-context", default=os.getenv("DEEPL_CONTEXT", ""), help="DeepL context，上下文文本，不参与计费，可留空。")
    p.add_argument(
        "--deepl-show-billed-characters",
        action="store_true",
        default=os.getenv("DEEPL_SHOW_BILLED_CHARACTERS", "false").lower() in ("1", "true", "yes"),
        help="请求 DeepL 返回 billed_characters，便于估算字符消耗。",
    )


    p.add_argument(
        "--deeplx-url",
        default=os.getenv("DEEPLX_URL", "http://127.0.0.1:1188/translate"),
        help="本地 Docker DeepL/DeepLX 翻译接口，例如 http://192.168.126.135:1188/translate。",
    )
    p.add_argument(
        "--deeplx-token",
        default=os.getenv("DEEPLX_TOKEN", ""),
        help="本地 Docker DeepL/DeepLX Authorization Bearer token。建议配置在 .env 的 DEEPLX_TOKEN。",
    )
    p.add_argument("--deeplx-source-lang", default=os.getenv("DEEPLX_SOURCE_LANG", "EN"), help="Docker DeepL 源语言，英文用 EN。")
    p.add_argument("--deeplx-target-lang", default=os.getenv("DEEPLX_TARGET_LANG", "ZH"), help="Docker DeepL 目标语言，中文用 ZH。")

    p.add_argument(
        "--libretranslate-url",
        default=os.getenv("LIBRETRANSLATE_URL", "http://127.0.0.1:5000/translate"),
        help="LibreTranslate API 地址，例如 http://192.168.126.135:5000/translate",
    )
    p.add_argument("--source-lang", default=os.getenv("SOURCE_LANG", "en"), help="LibreTranslate 源语言，英文用 en。")
    p.add_argument("--target-lang", default=os.getenv("TARGET_LANG", "zh"), help="LibreTranslate 目标语言，中文用 zh。")
    p.add_argument(
        "--translate-timeout",
        type=int,
        default=int(os.getenv("TRANSLATE_TIMEOUT", "120")),
        help="单次翻译请求超时时间，单位秒。",
    )
    p.add_argument(
        "--translate-sleep",
        type=float,
        default=float(os.getenv("TRANSLATE_SLEEP_SECONDS", "0.2")),
        help="每条翻译后的等待时间，避免请求太密集。",
    )
    p.add_argument("--skip-translator-check", action="store_true", help="跳过启动时的 DeepL/LibreTranslate 连通性测试。")
    return p.parse_args()


def main() -> None:
    args = parse_args()
    try:
        LongVideoPipeline(args).run()
    except KeyboardInterrupt:
        logging.warning("用户中断。下次运行同一命令会从 state.json 继续。")
        sys.exit(130)
    except Exception as e:  # noqa: BLE001 - CLI 统一兜底输出
        logging.exception("任务失败：%s", e)
        print(f"\n任务失败：{e}")
        print("不要删除输出目录。修复问题后重新执行同一条命令，会从失败点继续。")
        sys.exit(1)


if __name__ == "__main__":
    main()
