# video_translate_prod：长视频英文转中文字幕/配音工具

`video_translate` 是一个面向长视频的英文转中文处理工具，支持把英文视频自动识别成英文字幕，再通过 **DeepL 官方 API**、**Docker DeepLX/DeepL 自建服务**、**LibreTranslate** 或 **OpenAI** 翻译成中文字幕，并可以生成两种最终视频：

1. **中文配音版**：中文字幕 + Edge TTS 中文语音 + 合成新视频。
2. **英文原音中文字幕版**：保留原英文语音，只烧录中文字幕。

项目支持断点续跑和分阶段执行，适合处理几十分钟甚至更长的视频。

---

## 1. 功能特性

- 使用 `faster-whisper` 识别英文语音。
- 支持 DeepL 官方 API 翻译英文字幕为中文。
- 支持 Docker 部署的 DeepLX / DeepL 兼容服务，适合本地或内网翻译服务。
- 支持 LibreTranslate 自建免费翻译 API。
- 保留 OpenAI 翻译扩展能力。
- 支持 Edge TTS 中文配音。
- 支持原英文音频 + 中文字幕输出。
- 支持中文配音 + 中文字幕输出。
- 支持 `all / transcribe / translate / tts / merge / translate-merge / tts-merge` 分阶段执行。
- 支持 `state.json` 断点续跑。
- 支持 `-ForceStep` 强制重跑指定阶段。
- 自动清理最终目录外挂字幕，避免播放器重复显示字幕。

---

## 2. 工作流程

```text
原始英文视频
  ↓
切分音频片段
  ↓
Whisper 识别英文字幕
  ↓
DeepL 官方 API / Docker DeepLX / LibreTranslate / OpenAI 翻译中文字幕
  ↓
可选：Edge TTS 生成中文配音
  ↓
合成最终视频
  ├─ 中文配音 + 中文字幕
  └─ 原英文语音 + 中文字幕
```

---

## 3. 目录结构

重构后的推荐结构如下：

```text
video_translate
├── long_video_translate.py              # Python 主入口，保持原命令兼容
├── run_video_translate.ps1              # PowerShell 运行脚本
├── requirements.txt                     # Python 依赖
├── .env                                 # 本地配置，不建议提交 GitHub
├── .env.deepl.example                   # DeepL / DeepLX 示例配置
├── README.md                            # 项目说明
└── video_translate
    ├── cli.py                           # 命令行参数解析
    ├── core
    │   ├── paths.py                     # 任务路径和 chunk 文件路径
    │   ├── state.py                     # state.json 断点续跑
    │   └── utils.py                     # 通用工具函数
    ├── media
    │   └── ffmpeg.py                    # FFmpeg / ffprobe 封装
    ├── pipeline
    │   └── pipeline.py                  # 长视频管道编排
    ├── services
    │   ├── transcriber.py               # Whisper 识别
    │   ├── tts.py                       # Edge TTS
    │   └── merge.py                     # 视频、字幕、音频合成
    ├── subtitle
    │   └── io.py                        # SRT / JSON 读写和时间轴整理
    └── translators
        ├── factory.py                   # 翻译器工厂
        ├── segment_translators.py       # 字幕翻译策略适配器
        ├── deepl_translator.py          # DeepL 官方 HTTP API 翻译器
        ├── deeplx_translator.py         # Docker DeepLX / DeepL 兼容服务翻译器
        ├── libretranslate_translator.py # LibreTranslate 翻译器
        ├── openai_translator.py         # OpenAI 翻译器
        └── text_utils.py                # 中文断行、术语修正
```

---

## 4. 环境要求

建议环境：

- Windows 10 / Windows 11
- Python 3.10 或更高版本
- FFmpeg / FFprobe
- DeepL API Key，使用 DeepL 官方 API 时需要
- 可选：Docker DeepLX / DeepL 兼容服务
- 可选：LibreTranslate 本地服务
- 可选：CUDA GPU，CPU 也可以运行，但速度较慢

---

## 5. 安装教程

### 5.1 克隆项目

```powershell
git clone <your-repo-url> video_translate_prod
cd video_translate_prod
```

如果你已经有项目目录：

```powershell
cd E:\Git\video_translate_prod
```

---

### 5.2 创建 Python 虚拟环境

```powershell
python -m venv .venv
.\.venv\Scripts\activate
```

升级 pip：

```powershell
python -m pip install --upgrade pip
```

安装依赖：

```powershell
python -m pip install -r requirements.txt
```

如果没有 `requirements.txt`，可以手动安装：

```powershell
python -m pip install edge-tts faster-whisper openai pydub tqdm python-dotenv requests
```

> 建议始终使用 `python -m pip install`，不要直接用 `pip install`，避免虚拟环境路径错误。

---

### 5.3 安装 FFmpeg

可以使用 `winget` 安装：

```powershell
winget install Gyan.FFmpeg
```

安装后重新打开 PowerShell，验证：

```powershell
ffmpeg -version
ffprobe -version
```

如果提示找不到命令，需要把 FFmpeg 的 `bin` 目录加入系统 PATH。

---

## 6. 翻译器选择

`-Translator` 支持以下值：

| 参数值 | 说明 | 是否需要外部服务 |
|---|---|---|
| `deepl` | DeepL 官方 API | 需要 DeepL API Key |
| `deeplx` | Docker DeepLX / DeepL 兼容服务 | 需要本地或内网 Docker 服务 |
| `deepl-docker` | `deeplx` 的兼容别名 | 需要本地或内网 Docker 服务 |
| `libretranslate` | LibreTranslate 自建 API | 需要 LibreTranslate 服务 |
| `openai` | OpenAI 兼容接口翻译 | 需要 OpenAI 兼容 API |
| `none` | 不翻译，直接复制英文文本 | 不需要 |

---

## 7. 配置 DeepL 官方 API 翻译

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

如果你使用的是 DeepL 付费 API，可以改成：

```env
DEEPL_API_URL=https://api.deepl.com/v2/translate
```

---

## 8. 配置 Docker DeepLX / DeepL 兼容服务

如果你已经在 Linux 或 Docker 中部署了 DeepLX / DeepL 兼容服务，可以使用 `-Translator deeplx`。

示例服务地址：

```text
http://192.168.126.135:1188/translate
```

服务请求格式示例：

```bash
curl -X POST http://127.0.0.1:1188/translate \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer <你的_TOKEN>" \
  -d '{
    "text": "Hello, world!",
    "source_lang": "EN",
    "target_lang": "ZH"
  }'
```

期望返回示例：

```json
{
  "code": 200,
  "data": "你好，世界！",
  "source_lang": "EN",
  "target_lang": "ZH"
}
```

### 8.1 `.env` 推荐配置

不要把 token 直接写进命令历史，推荐写入 `.env`：

```env
TRANSLATOR=deeplx
DEEPLX_URL=http://192.168.126.135:1188/translate
DEEPLX_TOKEN=你的_DOCKER_DEEPL_TOKEN
DEEPLX_SOURCE_LANG=EN
DEEPLX_TARGET_LANG=ZH
```

如果服务没有鉴权，`DEEPLX_TOKEN` 可以留空。

### 8.2 PowerShell 测试 Docker DeepLX 服务

```powershell
$body = @{
  text = "Hello, world!"
  source_lang = "EN"
  target_lang = "ZH"
} | ConvertTo-Json -Compress

Invoke-RestMethod `
  -Method Post `
  -Uri "http://192.168.126.135:1188/translate" `
  -Headers @{ Authorization = "Bearer <你的_TOKEN>" } `
  -ContentType "application/json; charset=utf-8" `
  -Body $body
```

正常应返回中文翻译结果。

---

## 9. 可选：配置 LibreTranslate

如果你不想使用 DeepL，也可以使用自建 LibreTranslate。

`.env` 示例：

```env
TRANSLATOR=libretranslate
LIBRETRANSLATE_URL=http://192.168.126.135:5000/translate
SOURCE_LANG=en
TARGET_LANG=zh
```

Docker 启动示例：

```bash
docker run -it -p 5000:5000 libretranslate/libretranslate
```

测试：

```powershell
$body = @{
  q = "Hello, this is a test."
  source = "en"
  target = "zh"
  format = "text"
} | ConvertTo-Json -Compress

Invoke-RestMethod `
  -Method Post `
  -Uri "http://192.168.126.135:5000/translate" `
  -ContentType "application/json; charset=utf-8" `
  -Body $body
```

---

## 10. 输出模式说明

`-OutputMode` 支持三种模式：

| 模式 | 说明 | 输出结果 |
|---|---|---|
| `subtitle` | 保留原英文语音，只烧录中文字幕 | `final_original_audio_zh_subtitle.mp4` |
| `dub` | 生成中文配音视频 | `output_zh_dub.mp4`、`final_zh_dub_subtitle.mp4` |
| `both` | 同时生成两种视频 | 三个最终文件都生成 |

---

## 11. 阶段参数说明

`-Stage` 支持以下阶段：

| Stage | 作用 |
|---|---|
| `all` | 完整执行：识别、翻译、TTS、合成 |
| `transcribe` | 只执行音频切分和 Whisper 英文识别 |
| `translate` | 只把英文字幕翻译成中文 |
| `tts` | 只根据中文字幕生成中文配音 |
| `merge` | 只执行最终合成和字幕烧录 |
| `translate-merge` | 翻译完成后直接合成/烧录字幕 |
| `tts-merge` | TTS 完成后直接合成/烧录字幕 |

> 新视频第一次处理时，不能直接执行 `translate-merge`。  
> 因为 `translate-merge` 依赖 `segments.en.json`，必须先运行 `-Stage transcribe`，或者直接运行 `-Stage all`。

---

## 12. 完整流程命令

下面使用示例视频：

```powershell
-Video "E:\Git\X2Twitter.com_QIQw1XDP2rDuTCoE_720p.mp4"
```

输出目录：

```powershell
-Workdir "E:\Git\video_translate_prod\jobs"
```

### 12.1 使用 Docker DeepLX，完整生成英文原音中文字幕版

```powershell
.\run_video_translate.ps1 `
  -Video "E:\Git\X2Twitter.com_QIQw1XDP2rDuTCoE_720p.mp4" `
  -Workdir "E:\Git\video_translate_prod\jobs" `
  -Stage all `
  -SegmentSeconds 60 `
  -WhisperModel small `
  -Device cpu `
  -ComputeType int8 `
  -Translator deeplx `
  -OutputMode subtitle `
  -DeepLXUrl "http://192.168.126.135:1188/translate" `
  -DeepLXToken "<你的_TOKEN>" `
  -BurnSubtitles
```

如果 `.env` 已配置 `DEEPLX_URL` 和 `DEEPLX_TOKEN`，命令可以简化为：

```powershell
.\run_video_translate.ps1 `
  -Video "E:\Git\X2Twitter.com_QIQw1XDP2rDuTCoE_720p.mp4" `
  -Workdir "E:\Git\video_translate_prod\jobs" `
  -Stage all `
  -Translator deeplx `
  -OutputMode subtitle `
  -BurnSubtitles
```

### 12.2 使用 DeepL 官方 API，完整生成两种视频

```powershell
.\run_video_translate.ps1 `
  -Video "E:\Git\X2Twitter.com_sv_4RtzvWcNQq5Oy_720p.mp4" `
  -Workdir "E:\Git\video_translate_pipeline\jobs" `
  -Stage all `
  -SegmentSeconds 60 `
  -WhisperModel small `
  -Device cpu `
  -ComputeType int8 `
  -Translator deepl `
  -OutputMode both `
  -Voice zh-CN-XiaoxiaoNeural `
  -Rate "+5%" `
  -BurnSubtitles
```

---

## 13. 分阶段执行命令

### 13.1 只执行 Whisper 英文识别

```powershell
.\run_video_translate.ps1 `
  -Video "E:\Git\X2Twitter.com_QIQw1XDP2rDuTCoE_720p.mp4" `
  -Workdir "E:\Git\video_translate_prod\jobs" `
  -Stage transcribe `
  -SegmentSeconds 60 `
  -WhisperModel small `
  -Device cpu `
  -ComputeType int8
```

生成：

```text
jobs\<job_id>\chunks\chunk_xxxxx\segments.en.json
jobs\<job_id>\chunks\chunk_xxxxx\chunk.en.srt
```

---

### 13.2 使用 Docker DeepLX 翻译英文到中文

前提：已经执行过 `-Stage transcribe`。

```powershell
.\run_video_translate.ps1 `
  -Video "E:\Git\X2Twitter.com_QIQw1XDP2rDuTCoE_720p.mp4" `
  -Workdir "E:\Git\video_translate_prod\jobs" `
  -Stage translate `
  -Translator deeplx `
  -DeepLXUrl "http://192.168.126.135:1188/translate" `
  -DeepLXToken "<你的_TOKEN>" `
  -ForceStep translate
```

如果 `.env` 已经配置 DeepLX：

```powershell
.\run_video_translate.ps1 `
  -Video "E:\Git\X2Twitter.com_QIQw1XDP2rDuTCoE_720p.mp4" `
  -Workdir "E:\Git\video_translate_prod\jobs" `
  -Stage translate `
  -Translator deeplx `
  -ForceStep translate
```

生成：

```text
jobs\<job_id>\chunks\chunk_xxxxx\segments.zh.json
jobs\<job_id>\chunks\chunk_xxxxx\chunk.zh.srt
```

---

### 13.3 使用 Docker DeepLX 翻译后直接合成英文原音中文字幕版

前提：已经执行过 `-Stage transcribe`。

```powershell
.\run_video_translate.ps1 `
  -Video "E:\Git\X2Twitter.com_QIQw1XDP2rDuTCoE_720p.mp4" `
  -Workdir "E:\Git\video_translate_prod\jobs" `
  -Stage translate-merge `
  -Translator deeplx `
  -OutputMode subtitle `
  -DeepLXUrl "http://192.168.126.135:1188/translate" `
  -DeepLXToken "<你的_TOKEN>" `
  -BurnSubtitles `
  -ForceStep translate
```

最终输出：

```text
jobs\<job_id>\final\final_original_audio_zh_subtitle.mp4
```

如果报错：

```text
缺少英文识别结果 segments.en.json，请先运行 -Stage transcribe
```

说明当前视频还没有跑过 Whisper 识别。先执行 `13.1`，或者直接使用 `-Stage all`。

---

### 13.4 使用 DeepL 官方 API 翻译英文到中文

```powershell
.\run_video_translate.ps1 `
  -Video "E:\Git\X2Twitter.com_sv_4RtzvWcNQq5Oy_720p.mp4" `
  -Workdir "E:\Git\video_translate_pipeline\jobs" `
  -Stage translate `
  -Translator deepl `
  -ForceStep translate
```

如果之前用 LibreTranslate 或 DeepLX 翻译过，必须加：

```powershell
-ForceStep translate
```

否则程序会认为翻译阶段已经完成，并跳过本次翻译。

---

### 13.5 只执行 Edge TTS 中文配音

```powershell
.\run_video_translate.ps1 `
  -Video "E:\Git\X2Twitter.com_sv_4RtzvWcNQq5Oy_720p.mp4" `
  -Workdir "E:\Git\video_translate_pipeline\jobs" `
  -Stage tts `
  -OutputMode dub `
  -Voice zh-CN-XiaoxiaoNeural `
  -Rate "+5%" `
  -ForceStep tts
```

生成：

```text
jobs\<job_id>\chunks\chunk_xxxxx\chunk.zh_voice.wav
```

---

### 13.6 保留英文原声，只烧录中文字幕

```powershell
.\run_video_translate.ps1 `
  -Video "E:\Git\X2Twitter.com_QIQw1XDP2rDuTCoE_720p.mp4" `
  -Workdir "E:\Git\video_translate_prod\jobs" `
  -Stage merge `
  -OutputMode subtitle `
  -BurnSubtitles `
  -ForceStep merge
```

最终输出：

```text
jobs\<job_id>\final\final_original_audio_zh_subtitle.mp4
```

---

### 13.7 中文配音后合成并烧录字幕

```powershell
.\run_video_translate.ps1 `
  -Video "E:\Git\X2Twitter.com_sv_4RtzvWcNQq5Oy_720p.mp4" `
  -Workdir "E:\Git\video_translate_pipeline\jobs" `
  -Stage tts-merge `
  -OutputMode both `
  -Voice zh-CN-XiaoxiaoNeural `
  -Rate "+5%" `
  -BurnSubtitles `
  -ForceStep tts
```

最终输出：

```text
jobs\<job_id>\final\output_zh_dub.mp4
jobs\<job_id>\final\final_zh_dub_subtitle.mp4
jobs\<job_id>\final\final_original_audio_zh_subtitle.mp4
```

---

## 14. 输出文件说明

最终结果会生成在：

```text
<Workdir>\<job_id>\final
```

常见文件：

| 文件 | 说明 |
|---|---|
| `output_zh_dub.mp4` | 中文配音视频，不烧录字幕 |
| `final_zh_dub_subtitle.mp4` | 中文配音 + 中文字幕视频 |
| `final_original_audio_zh_subtitle.mp4` | 原英文语音 + 中文字幕视频 |

字幕备份在：

```text
<Workdir>\<job_id>\subtitles
```

| 文件 | 说明 |
|---|---|
| `en_all.srt` | Whisper 识别出的英文字幕 |
| `zh_all.srt` | DeepL / DeepLX / LibreTranslate 翻译后的中文字幕 |

---

## 15. 断点续跑和强制重跑

项目会在任务目录下生成：

```text
state.json
```

用于记录每个 chunk 的阶段状态。

如果某个阶段失败，修复问题后重新执行相同命令即可继续。

如果需要强制重跑某个阶段，使用：

```powershell
-ForceStep translate
-ForceStep tts
-ForceStep merge
```

示例：

```powershell
.\run_video_translate.ps1 `
  -Video "E:\Git\X2Twitter.com_QIQw1XDP2rDuTCoE_720p.mp4" `
  -Workdir "E:\Git\video_translate_prod\jobs" `
  -Stage translate `
  -Translator deeplx `
  -ForceStep translate
```

注意：

```text
-ForceStep translate 会重新翻译，并把后续 tts / merge 阶段标记为 pending。
-ForceStep tts 会重新生成中文配音，并把 merge 阶段标记为 pending。
-ForceStep merge 只重新合成最终视频，不会重新消耗翻译字符额度。
```

---

## 16. 清理重复字幕问题

如果最终视频里出现两层中文字幕，通常是播放器自动加载了 `final` 目录里的外挂字幕。

检查：

```powershell
Get-ChildItem "E:\Git\video_translate_prod\jobs" -Recurse -Filter "*.srt" |
  Where-Object { $_.FullName -like "*\final\*" } |
  Select-Object FullName
```

如果看到：

```text
...\final\zh_all.srt
```

删除：

```powershell
Get-ChildItem "E:\Git\video_translate_prod\jobs" -Recurse -Filter "*.srt" |
  Where-Object { $_.FullName -like "*\final\*" } |
  Remove-Item -Force
```

然后重新合成：

```powershell
.\run_video_translate.ps1 `
  -Video "E:\Git\X2Twitter.com_QIQw1XDP2rDuTCoE_720p.mp4" `
  -Workdir "E:\Git\video_translate_prod\jobs" `
  -Stage merge `
  -OutputMode subtitle `
  -BurnSubtitles `
  -ForceStep merge
```

注意不要删除：

```text
...\subtitles\zh_all.srt
```

它是正式中文字幕备份。

---

## 17. 常见问题

### 17.1 ModuleNotFoundError: No module named 'edge_tts'

说明当前虚拟环境缺依赖。

执行：

```powershell
python -m pip install edge-tts faster-whisper openai pydub tqdm python-dotenv requests
```

---

### 17.2 pip 安装报 Fatal error in launcher

不要使用 `pip install`，改用：

```powershell
python -m pip install 包名
```

如果虚拟环境损坏，重建：

```powershell
deactivate
Remove-Item -Recurse -Force .\.venv
python -m venv .venv
.\.venv\Scripts\activate
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

---

### 17.3 ffmpeg not found

执行：

```powershell
ffmpeg -version
ffprobe -version
```

如果找不到命令，请安装 FFmpeg 并加入 PATH。

---

### 17.4 DeepL 官方 API 翻译失败

检查 `.env`：

```env
DEEPL_AUTH_KEY=你的_DeepL_API_Key
DEEPL_API_URL=https://api-free.deepl.com/v2/translate
```

如果使用付费 Key：

```env
DEEPL_API_URL=https://api.deepl.com/v2/translate
```

---

### 17.5 Docker DeepLX 翻译失败

先在部署 Docker 服务的机器上测试：

```bash
curl -X POST http://127.0.0.1:1188/translate \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer <你的_TOKEN>" \
  -d '{
    "text": "Hello, world!",
    "source_lang": "EN",
    "target_lang": "ZH"
  }'
```

然后在 Windows 上测试：

```powershell
Test-NetConnection 192.168.126.135 -Port 1188
```

如果端口通，但程序报 401 或 403，检查：

```env
DEEPLX_TOKEN=你的_DOCKER_DEEPL_TOKEN
```

如果程序报缺少英文识别结果：

```text
缺少英文识别结果 segments.en.json，请先运行 -Stage transcribe
```

说明这个视频还没有跑过 Whisper 识别，先执行：

```powershell
.\run_video_translate.ps1 `
  -Video "E:\Git\X2Twitter.com_QIQw1XDP2rDuTCoE_720p.mp4" `
  -Workdir "E:\Git\video_translate_prod\jobs" `
  -Stage transcribe
```

---

### 17.6 中文字幕重复显示

常见原因是播放器加载了外挂 `.srt`。清理 `final` 目录下的 `.srt`，然后重新 `merge`。

---

### 17.7 不想重新消耗翻译字符额度

不要执行：

```powershell
-ForceStep translate
```

只重跑合成：

```powershell
.\run_video_translate.ps1 `
  -Video "E:\Git\X2Twitter.com_QIQw1XDP2rDuTCoE_720p.mp4" `
  -Workdir "E:\Git\video_translate_prod\jobs" `
  -Stage merge `
  -OutputMode subtitle `
  -BurnSubtitles `
  -ForceStep merge
```

---

## 18. 推荐使用顺序

第一次处理视频，推荐分阶段执行：

```powershell
# 1. Whisper 英文识别
.\run_video_translate.ps1 `
  -Video "E:\Git\X2Twitter.com_QIQw1XDP2rDuTCoE_720p.mp4" `
  -Workdir "E:\Git\video_translate_prod\jobs" `
  -Stage transcribe `
  -SegmentSeconds 60 `
  -WhisperModel small `
  -Device cpu `
  -ComputeType int8

# 2. Docker DeepLX 翻译中文
.\run_video_translate.ps1 `
  -Video "E:\Git\X2Twitter.com_QIQw1XDP2rDuTCoE_720p.mp4" `
  -Workdir "E:\Git\video_translate_prod\jobs" `
  -Stage translate `
  -Translator deeplx `
  -DeepLXUrl "http://192.168.126.135:1188/translate" `
  -DeepLXToken "<你的_TOKEN>" `
  -ForceStep translate

# 3. 生成英文原声 + 中文字幕视频
.\run_video_translate.ps1 `
  -Video "E:\Git\X2Twitter.com_QIQw1XDP2rDuTCoE_720p.mp4" `
  -Workdir "E:\Git\video_translate_prod\jobs" `
  -Stage merge `
  -OutputMode subtitle `
  -BurnSubtitles `
  -ForceStep merge
```

如果 `.env` 已配置 DeepLX，第二步可以简化为：

```powershell
.\run_video_translate.ps1 `
  -Video "E:\Git\X2Twitter.com_QIQw1XDP2rDuTCoE_720p.mp4" `
  -Workdir "E:\Git\video_translate_prod\jobs" `
  -Stage translate `
  -Translator deeplx `
  -ForceStep translate
```

如果还需要中文配音版：

```powershell
.\run_video_translate.ps1 `
  -Video "E:\Git\X2Twitter.com_QIQw1XDP2rDuTCoE_720p.mp4" `
  -Workdir "E:\Git\video_translate_prod\jobs" `
  -Stage tts-merge `
  -OutputMode both `
  -Voice zh-CN-XiaoxiaoNeural `
  -Rate "+5%" `
  -BurnSubtitles `
  -ForceStep tts
```

---

## 19. GitHub 提交建议

建议提交：

```text
long_video_translate.py
run_video_translate.ps1
requirements.txt
README.md
video_translate/
.env.deepl.example
```

不要提交：

```text
.env
.venv/
jobs/
*.mp4
*.wav
*.mp3
__pycache__/
```

`.gitignore` 推荐：

```gitignore
.env
.venv/
jobs/
*.mp4
*.wav
*.mp3
*.log
__pycache__/
*.pyc
```

---

## 20. 一句话说明

`video_translate_prod` 可以把英文长视频自动处理成中文字幕视频，也可以进一步生成中文配音版本；推荐使用 Docker DeepLX 做内网快速翻译，或使用 DeepL 官方 API 做高质量翻译。分阶段命令适合长视频处理，方便排错、重跑和控制成本。
