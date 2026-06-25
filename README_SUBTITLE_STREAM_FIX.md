# 字幕双层/模糊字幕修复说明

## 问题现象

生成 `final_original_audio_zh_subtitle.mp4` 后，画面上出现两层中文字幕：

- 上面一层比较清晰，是本程序通过 `Microsoft YaHei` 硬烧录进去的中文字幕；
- 下面一层比较模糊，通常是源视频自带的软字幕流或旧输出文件残留的字幕流，被播放器再次显示出来。

## 原因

旧版 FFmpeg 合成命令只做了 `-vf subtitles=...`，但没有明确丢弃源视频里已有的字幕流。部分播放器会同时显示：

1. 已经烧录进画面的视频字幕；
2. MP4 内部保留的软字幕轨道。

于是看起来像“中文重复”“一层清晰，一层模糊”。

## 修复方式

这版修改了：

```text
video_translate/media/ffmpeg.py
```

核心修复：

```text
-map 0:v:0
-map 0:a?
-sn
```

含义：

- 只保留第一路视频流；
- 保留音频流；
- `-sn` 强制丢弃所有源视频字幕流；
- 最终只保留本程序烧录进去的 Microsoft YaHei 中文字幕。

## 覆盖方式

把补丁包解压后覆盖到：

```powershell
E:\Git\video_translate_prod
```

主要覆盖：

```text
video_translate/media/ffmpeg.py
README_SUBTITLE_STREAM_FIX.md
```

## 推荐重跑命令

如果 DeepL 翻译已经完成，只需要重新合成最终视频：

```powershell
.\run_video_translate.ps1 `
  -Video "E:\Git\X2Twitter.com_sv_4RtzvWcNQq5Oy_720p.mp4" `
  -Workdir "E:\Git\video_translate_pipeline\jobs" `
  -Stage merge `
  -OutputMode subtitle `
  -BurnSubtitles `
  -ForceStep merge
```

输出：

```text
E:\Git\video_translate_pipeline\jobs\<job_id>\final\final_original_audio_zh_subtitle.mp4
```

## 一次从翻译到合成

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

## 注意

如果你拿“已经烧录过模糊字幕的视频”当作 `-Video` 源文件，那么模糊字幕已经变成视频像素，无法通过 `-sn` 删除。

必须确保 `-Video` 指向最原始的源视频，例如：

```powershell
-Video "E:\Git\X2Twitter.com_sv_4RtzvWcNQq5Oy_720p.mp4"
```

不要把 `final_original_audio_zh_subtitle.mp4` 或 `final_zh_dub_subtitle.mp4` 再拿去当源视频。
