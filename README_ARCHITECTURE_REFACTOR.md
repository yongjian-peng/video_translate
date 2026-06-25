# video_translate_prod 架构重构说明

本次重构目标：**不改变原业务逻辑和命令参数**，将 `long_video_translate.py` 从 1000 行左右的“大脚本”拆成可维护的分层结构。

## 设计原则

1. **单一职责**：识别、翻译、TTS、合并、状态管理、SRT 读写分别放到独立模块。
2. **策略模式**：DeepL、LibreTranslate、OpenAI、none 都实现统一的 `translate_segments()` 接口。
3. **工厂模式**：`TranslatorFactory` 根据 `--translator` 创建对应翻译器。
4. **管道编排**：`LongVideoPipeline` 只负责阶段流转和断点续跑，不实现具体工具细节。
5. **兼容旧命令**：保留 `python .\long_video_translate.py ...` 和 `run_video_translate.ps1` 的使用方式。

## 新目录结构

```text
video_translate_prod
├── long_video_translate.py             # 轻量入口，只调用 video_translate.cli.main
├── run_video_translate.ps1             # 仍保留原脚本用法
├── requirements.txt
├── .env.deepl.example
└── video_translate
    ├── cli.py                          # argparse 参数解析
    ├── core
    │   ├── paths.py                    # JobPaths / chunk 文件路径
    │   ├── state.py                    # state.json 断点续跑
    │   └── utils.py                    # 通用工具函数
    ├── media
    │   └── ffmpeg.py                   # FFmpeg / ffprobe 操作
    ├── pipeline
    │   └── pipeline.py                 # LongVideoPipeline 阶段编排
    ├── services
    │   ├── transcriber.py              # faster-whisper 识别服务
    │   ├── tts.py                      # Edge TTS 配音服务
    │   └── merge.py                    # 最终视频/字幕合并服务
    ├── subtitle
    │   └── io.py                       # SRT 和 segments JSON 读写
    └── translators
        ├── factory.py                  # TranslatorFactory
        ├── segment_translators.py      # DeepL/Libre/OpenAI 适配器
        ├── deepl_translator.py         # DeepL HTTP API
        ├── libretranslate_translator.py# LibreTranslate HTTP API
        ├── openai_translator.py        # OpenAI 兼容翻译
        └── text_utils.py               # 术语修正/中文字幕断行
```

## 业务流程保持不变

```text
视频
  ↓
按 segment-seconds 切音频
  ↓
Whisper 识别英文 segments.en.json / chunk.en.srt
  ↓
DeepL / LibreTranslate / OpenAI 翻译 segments.zh.json / chunk.zh.srt
  ↓
Edge TTS 生成 chunk.zh_voice.wav
  ↓
合并字幕和音频
  ↓
输出中文配音版 / 英文原声中文字幕版 / 两者都生成
```

## 分阶段执行仍然支持

```powershell
.\run_video_translate.ps1 -Stage transcribe
.\run_video_translate.ps1 -Stage translate -Translator deepl -ForceStep translate
.\run_video_translate.ps1 -Stage tts -OutputMode dub -ForceStep tts
.\run_video_translate.ps1 -Stage merge -OutputMode subtitle -ForceStep merge
.\run_video_translate.ps1 -Stage tts-merge -OutputMode both -ForceStep tts
```

## 扩展新翻译器的方法

1. 在 `video_translate/translators/` 新增一个翻译客户端，例如 `google_translator.py`。
2. 在 `segment_translators.py` 新增一个 `GoogleSegmentTranslator`，实现：

```python
translate_segments(self, segments: list[dict]) -> list[dict]
```

3. 在 `factory.py` 里新增分支。
4. 在 `cli.py` 里把 `--translator` choices 增加对应值。

这样不会再改动 `pipeline.py` 的业务编排逻辑。
