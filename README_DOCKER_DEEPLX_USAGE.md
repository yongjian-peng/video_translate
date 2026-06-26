# 使用本地 Docker DeepL / DeepLX 服务翻译

本版本新增 `--translator deeplx`，用于调用你本地部署的 Docker DeepL/DeepLX 服务。

你的服务测试示例：

```bash
curl -X POST http://127.0.0.1:1188/translate \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer <your-token>" \
  -d '{
    "text": "Hello, world!",
    "source_lang": "EN",
    "target_lang": "ZH"
  }'
```

返回：

```json
{"code":200,"data":"你好，世界！","source_lang":"EN","target_lang":"ZH"}
```

## 1. 配置 .env

不要把真实 token 提交到 GitHub。建议在 `.env` 中配置：

```env
TRANSLATOR=deeplx
DEEPLX_URL=http://192.168.126.135:1188/translate
DEEPLX_TOKEN=你的_DOCKER_DEEPL_TOKEN
DEEPLX_SOURCE_LANG=EN
DEEPLX_TARGET_LANG=ZH
```

## 2. 连通性测试

Windows PowerShell：

```powershell
$body = @{
  text = "Hello, world!"
  source_lang = "EN"
  target_lang = "ZH"
} | ConvertTo-Json -Compress

Invoke-RestMethod `
  -Method Post `
  -Uri "http://192.168.126.135:1188/translate" `
  -Headers @{ Authorization = "Bearer 你的_DOCKER_DEEPL_TOKEN" } `
  -ContentType "application/json; charset=utf-8" `
  -Body $body
```

## 3. 只执行 DeepLX 翻译阶段

前提：已经完成 `transcribe`，存在英文识别结果。

```powershell
.\run_video_translate.ps1 `
  -Video "E:\Git\X2Twitter.com_sv_4RtzvWcNQq5Oy_720p.mp4" `
  -Workdir "E:\Git\video_translate_pipeline\jobs" `
  -Stage translate `
  -Translator deeplx `
  -DeepLXUrl "http://192.168.126.135:1188/translate" `
  -ForceStep translate
```

如果不想把 token 写进 `.env`，也可以临时传入：

```powershell
.\run_video_translate.ps1 `
  -Video "E:\Git\X2Twitter.com_sv_4RtzvWcNQq5Oy_720p.mp4" `
  -Workdir "E:\Git\video_translate_pipeline\jobs" `
  -Stage translate `
  -Translator deeplx `
  -DeepLXUrl "http://192.168.126.135:1188/translate" `
  -DeepLXToken "你的_DOCKER_DEEPL_TOKEN" `
  -ForceStep translate
```

## 4. 一次从翻译到合成：英文原音 + 中文字幕

```powershell
.\run_video_translate.ps1 `
  -Video "E:\Git\X2Twitter.com_sv_4RtzvWcNQq5Oy_720p.mp4" `
  -Workdir "E:\Git\video_translate_pipeline\jobs" `
  -Stage translate-merge `
  -Translator deeplx `
  -OutputMode subtitle `
  -DeepLXUrl "http://192.168.126.135:1188/translate" `
  -BurnSubtitles `
  -ForceStep translate
```

输出：

```text
E:\Git\video_translate_pipeline\jobs\<job_id>\final\final_original_audio_zh_subtitle.mp4
```

## 5. 完整流程：识别 + Docker DeepL 翻译 + 两种视频输出

```powershell
.\run_video_translate.ps1 `
  -Video "E:\Git\X2Twitter.com_sv_4RtzvWcNQq5Oy_720p.mp4" `
  -Workdir "E:\Git\video_translate_pipeline\jobs" `
  -Stage all `
  -SegmentSeconds 60 `
  -Model small `
  -Translator deeplx `
  -OutputMode both `
  -DeepLXUrl "http://192.168.126.135:1188/translate" `
  -Voice zh-CN-XiaoxiaoNeural `
  -Rate "+5%" `
  -BurnSubtitles
```

输出：

```text
final/output_zh_dub.mp4
final/final_zh_dub_subtitle.mp4
final/final_original_audio_zh_subtitle.mp4
```

## 6. 参数说明

| 参数 | 说明 |
|---|---|
| `-Translator deeplx` | 使用本地 Docker DeepL/DeepLX 服务 |
| `-DeepLXUrl` | Docker DeepL/DeepLX API 地址 |
| `-DeepLXToken` | Authorization Bearer token，建议放 `.env` |
| `-DeepLXSourceLang EN` | 源语言英文 |
| `-DeepLXTargetLang ZH` | 目标语言中文 |
| `-Stage translate` | 只翻译 |
| `-Stage translate-merge` | 翻译后直接合成字幕视频 |
| `-OutputMode subtitle` | 保留英文原音 + 中文字幕 |
| `-OutputMode both` | 同时生成中文配音版和英文原音中文字幕版 |

## 7. 注意事项

1. `-Video` 必须始终指向原始视频，不要把已经生成的最终视频再次作为源视频。
2. `-Workdir` 必须保持一致，这样才能复用同一个 `state.json` 和中间结果。
3. 如果之前已经用官方 DeepL 或 LibreTranslate 翻译过，切换到 `deeplx` 时要加 `-ForceStep translate`。
4. 真实 token 不要提交到 GitHub。
