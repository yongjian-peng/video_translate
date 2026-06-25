# video_translate_prod 分阶段执行说明

本补丁在 DeepL 版本基础上新增 `--stage` / `-Stage`，可以把长视频流程拆成多个阶段执行。

## 支持的 Stage

| Stage | 作用 |
|---|---|
| `all` | 完整流程：切音频 → Whisper 英文识别 → 翻译中文 → Edge TTS → 合并/烧录 |
| `transcribe` | 只切音频并用 Whisper 识别英文，不翻译、不配音、不合并 |
| `translate` | 只把已识别英文翻译成中文，不配音、不合并 |
| `tts` | 只根据中文字幕生成 Edge TTS 中文配音分段，不合并 |
| `merge` | 只合并字幕/音频/视频，按 `-OutputMode` 决定输出 |
| `translate-merge` | 翻译中文后直接合并/烧录，适合英文原音 + 中文字幕 |
| `tts-merge` | 生成中文配音后直接合并/烧录，适合中文配音版本 |

## 常用参数

```powershell
-Translator deepl
-OutputMode both       # both / dub / subtitle
-Stage transcribe      # all / transcribe / translate / tts / merge / translate-merge / tts-merge
-ForceStep translate   # 可选，强制重跑某阶段
```

## 1. 只执行 Whisper 英文识别

```powershell
.\run_video_translate.ps1 -Stage transcribe
```

会生成每个 chunk 的：

```text
chunks/chunk_xxxxx/segments.en.json
chunks/chunk_xxxxx/chunk.en.srt
```

## 2. 只执行 DeepL 英文转中文

如果英文识别已经完成：

```powershell
.\run_video_translate.ps1 -Stage translate -Translator deepl -ForceStep translate
```

会生成：

```text
chunks/chunk_xxxxx/segments.zh.json
chunks/chunk_xxxxx/chunk.zh.srt
```

## 3. 只执行 Edge TTS 中文配音分段

如果中文字幕已经完成：

```powershell
.\run_video_translate.ps1 -Stage tts -OutputMode dub -ForceStep tts
```

会生成每个 chunk 的：

```text
chunks/chunk_xxxxx/chunk.zh_voice.wav
```

## 4. 只合成/烧录：保留英文原声 + 中文字幕

如果中文字幕已经完成：

```powershell
.\run_video_translate.ps1 -Stage merge -OutputMode subtitle -ForceStep merge
```

会生成：

```text
final/final_original_audio_zh_subtitle.mp4
```

## 5. 翻译中文后，直接合成/烧录英文原声 + 中文字幕

适合已经有英文识别结果，但还没有 DeepL 中文字幕：

```powershell
.\run_video_translate.ps1 -Stage translate-merge -Translator deepl -OutputMode subtitle -ForceStep translate
```

输出：

```text
subtitles/zh_all.srt
final/final_original_audio_zh_subtitle.mp4
```

## 6. Edge TTS 中文配音后，直接合成/烧录字幕

适合已经有中文字幕，但还没有中文配音视频：

```powershell
.\run_video_translate.ps1 -Stage tts-merge -OutputMode dub -ForceStep tts
```

输出：

```text
audio/zh_voice.wav
final/output_zh_dub.mp4
final/final_zh_dub_subtitle.mp4
```

## 7. 一次生成两种结果

```powershell
.\run_video_translate.ps1 -Stage all -Translator deepl -OutputMode both
```

输出：

```text
final/output_zh_dub.mp4
final/final_zh_dub_subtitle.mp4
final/final_original_audio_zh_subtitle.mp4
```

## 注意事项

1. `-ForceStep translate` 会重置所有 chunk 的翻译状态，适合从 LibreTranslate 切换到 DeepL 后重新翻译。
2. `-ForceStep tts` 会重置所有 chunk 的中文配音状态，适合换声音或语速后重新配音。
3. `-ForceStep merge` 会重置最终合并状态，适合只重新生成最终 mp4。
4. `-Stage translate` 需要 `segments.en.json` 已存在。
5. `-Stage tts` 需要 `segments.zh.json` 已存在。
6. `-Stage merge -OutputMode dub` 需要中文配音分段 `chunk.zh_voice.wav` 已存在。
