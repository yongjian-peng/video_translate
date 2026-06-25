"""兼容旧入口的轻量 CLI。

主业务已拆分到 video_translate 包：
- video_translate.cli：参数解析和入口
- video_translate.pipeline：阶段编排
- video_translate.services：Whisper / TTS / 合并服务
- video_translate.translators：翻译策略
"""

from video_translate.cli import main


if __name__ == "__main__":
    main()
