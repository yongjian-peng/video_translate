# 中文字幕重复/叠字幕修复说明

## 修复的问题

执行 `-Stage merge -OutputMode subtitle -BurnSubtitles` 后，画面上可能同时出现两条中文字幕。

原因通常不是 DeepL 重复翻译，而是 Whisper 分段识别后的字幕时间轴存在重叠：

```text
字幕 A：00:00:50,100 --> 00:00:54,000
字幕 B：00:00:51,200 --> 00:00:53,800
```

FFmpeg 的 `subtitles` 滤镜会把同一时刻有效的多条 SRT 字幕一起烧录到画面上，所以看起来像“中文重复”。

## 本次修复

新增 `sanitize_subtitle_items()`：

1. 合并短时间内完全重复的字幕。
2. 修复无效时间段。
3. 对不同字幕的时间重叠做截断，保证同一时刻只显示一条中文字幕。
4. 在最终 merge 阶段统一整理 `en_all.srt` 和 `zh_all.srt`。

同时修复 `-ForceStep translate` 的下游状态：重新翻译后会自动把 `tts` 和 `merge` 标记为 pending，避免 `translate-merge` 时使用旧视频产物。

## 推荐重跑命令

只生成“英文原音 + 中文字幕”：

```powershell
.\run_video_translate.ps1 `
  -Video "E:\Git\X2Twitter.com_sv_4RtzvWcNQq5Oy_720p.mp4" `
  -Workdir "E:\Git\video_translate_pipeline\jobs" `
  -Stage translate-merge `
  -Translator deepl `
  -OutputMode subtitle `
  -BurnSubtitles `
  -ForceStep translate
```

如果 DeepL 翻译已经完成，只想重新生成无重叠字幕视频：

```powershell
.\run_video_translate.ps1 `
  -Video "E:\Git\X2Twitter.com_sv_4RtzvWcNQq5Oy_720p.mp4" `
  -Workdir "E:\Git\video_translate_pipeline\jobs" `
  -Stage merge `
  -OutputMode subtitle `
  -BurnSubtitles `
  -ForceStep merge
```

最终输出：

```text
E:\Git\video_translate_pipeline\jobs\<job_id>\final\final_original_audio_zh_subtitle.mp4
```
