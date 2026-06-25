# video_translate_prod：DeepL API 翻译 + 两种视频输出模式

本版本在原 LibreTranslate 版本基础上新增了 DeepL HTTP API 翻译器，并优化了最终合并流程。

## 1. 新增能力

### 翻译器

支持：

```text
--translator deepl
--translator libretranslate
--translator openai
--translator none
```

其中 `deepl` 使用 DeepL REST API 请求方式，不依赖 DeepL SDK。

### 输出模式

新增：

```text
--output-mode dub
--output-mode subtitle
--output-mode both
```

说明：

| 模式 | 输出结果 | 是否生成中文语音 | 是否保留原英文声音 |
|---|---|---:|---:|
| `dub` | 中文配音视频 | 是 | 否，替换为中文语音 |
| `subtitle` | 原英文音频 + 中文字幕视频 | 否 | 是 |
| `both` | 同时生成以上两种 | 是 | 同时生成两份视频 |

如果加 `--burn-subtitles`，会硬烧录中文字幕。
如果不加 `--burn-subtitles`，`subtitle` 模式会生成软字幕 mp4。

---

## 2. 文件说明

```text
video_translate_prod
├── long_video_translate.py
├── run_video_translate.ps1
├── requirements.txt
├── .env.deepl.example
└── translators
    ├── __init__.py
    ├── deepl_translator.py
    ├── libretranslate_translator.py
    └── text_utils.py
```

---

## 3. 配置 DeepL API Key

复制示例配置：

```powershell
copy .env.deepl.example .env
```

编辑 `.env`：

```env
TRANSLATOR=deepl
DEEPL_AUTH_KEY=你的_DeepL_API_Key
DEEPL_API_URL=https://api-free.deepl.com/v2/translate
DEEPL_SOURCE_LANG=EN
DEEPL_TARGET_LANG=ZH
OUTPUT_MODE=both
```

说明：

- DeepL API Free Key 通常使用：`https://api-free.deepl.com/v2/translate`
- DeepL 付费 / Developer / Growth Key 通常使用：`https://api.deepl.com/v2/translate`
- 不建议把真实 Key 写到命令行参数里，因为 PowerShell 历史记录可能保存命令。

---

## 4. 安装依赖

```powershell
cd E:\Git\video_translate_prod
.\.venv\Scripts\activate
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

如果之前虚拟环境坏了：

```powershell
cd E:\Git\video_translate_prod
Remove-Item -Recurse -Force .\.venv
python -m venv .venv
.\.venv\Scripts\activate
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

还需要确认 FFmpeg：

```powershell
ffmpeg -version
ffprobe -version
```

---

## 5. 方式一：DeepL 翻译 + 中文语音配音 + 中文字幕

```powershell
python .\long_video_translate.py `
  --video "E:\Git\X2Twitter.com_DbeY8lP-ftPUS0YL_720p.mp4" `
  --workdir "E:\Git\video_translate_pipeline\jobs" `
  --segment-seconds 60 `
  --whisper-model small `
  --device cpu `
  --compute-type int8 `
  --translator deepl `
  --output-mode dub `
  --deepl-source-lang EN `
  --deepl-target-lang ZH `
  --voice zh-CN-XiaoxiaoNeural `
  --rate "+5%" `
  --burn-subtitles
```

输出目录：

```text
E:\Git\video_translate_pipeline\jobs\<job_id>\final
```

核心输出：

```text
output_zh_dub.mp4
final_zh_dub_subtitle.mp4
```

---

## 6. 方式二：DeepL 翻译 + 保留原英文语音 + 中文字幕

```powershell
python .\long_video_translate.py `
  --video "E:\Git\X2Twitter.com_DbeY8lP-ftPUS0YL_720p.mp4" `
  --workdir "E:\Git\video_translate_pipeline\jobs" `
  --segment-seconds 60 `
  --whisper-model small `
  --device cpu `
  --compute-type int8 `
  --translator deepl `
  --output-mode subtitle `
  --deepl-source-lang EN `
  --deepl-target-lang ZH `
  --burn-subtitles
```

核心输出：

```text
final_original_audio_zh_subtitle.mp4
```

这个视频会保留原来的英文声音，只把中文字幕烧录到画面上。

---

## 7. 两种视频同时生成

```powershell
python .\long_video_translate.py `
  --video "E:\Git\X2Twitter.com_DbeY8lP-ftPUS0YL_720p.mp4" `
  --workdir "E:\Git\video_translate_pipeline\jobs" `
  --segment-seconds 60 `
  --whisper-model small `
  --device cpu `
  --compute-type int8 `
  --translator deepl `
  --output-mode both `
  --deepl-source-lang EN `
  --deepl-target-lang ZH `
  --voice zh-CN-XiaoxiaoNeural `
  --rate "+5%" `
  --burn-subtitles
```

输出：

```text
output_zh_dub.mp4
final_zh_dub_subtitle.mp4
final_original_audio_zh_subtitle.mp4
```

---

## 8. 使用 PowerShell 脚本

默认 `run_video_translate.ps1` 会使用：

```text
Translator = deepl
OutputMode = both
BurnSubtitles = true
```

执行：

```powershell
.\run_video_translate.ps1
```

只生成原英文语音 + 中文字幕：

```powershell
.\run_video_translate.ps1 -OutputMode subtitle
```

只生成中文配音版：

```powershell
.\run_video_translate.ps1 -OutputMode dub
```

重跑翻译阶段：

```powershell
.\run_video_translate.ps1 -ForceStep translate
```

重跑合并阶段：

```powershell
.\run_video_translate.ps1 -ForceStep merge
```

---

## 9. 断点续跑说明

项目会在 job 目录下保存 `state.json`。失败后不要删除 job 目录，修复问题后重新执行同一命令即可。

如果改了翻译器或翻译参数，建议强制重跑翻译和合并：

```powershell
.\run_video_translate.ps1 -ForceStep translate
.\run_video_translate.ps1 -ForceStep tts
.\run_video_translate.ps1 -ForceStep merge
```

如果只是从中文配音版改成原英文语音 + 中文字幕，可以只重跑合并：

```powershell
.\run_video_translate.ps1 -OutputMode subtitle -ForceStep merge
```

---

## 10. 常见问题

### DeepL 认证失败

检查 `.env`：

```env
DEEPL_AUTH_KEY=你的真实key
```

如果是 Free Key，确认：

```env
DEEPL_API_URL=https://api-free.deepl.com/v2/translate
```

如果是付费 / Developer / Growth Key，尝试：

```env
DEEPL_API_URL=https://api.deepl.com/v2/translate
```

### DeepL HTTP 456

表示 DeepL 额度用完或达到账户限制。

### 想切回 LibreTranslate

```powershell
python .\long_video_translate.py `
  --video "E:\Git\X2Twitter.com_DbeY8lP-ftPUS0YL_720p.mp4" `
  --workdir "E:\Git\video_translate_pipeline\jobs" `
  --segment-seconds 60 `
  --whisper-model small `
  --device cpu `
  --compute-type int8 `
  --translator libretranslate `
  --libretranslate-url "http://192.168.126.135:5000/translate" `
  --source-lang en `
  --target-lang zh `
  --output-mode subtitle `
  --burn-subtitles
```

---

# 分阶段执行补充

本版本新增 `-Stage` 参数，支持：

```text
all / transcribe / translate / tts / merge / translate-merge / tts-merge
```

详细用法见 `README_STAGE_USAGE.md`。
