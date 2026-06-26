# 修复：播放器自动加载 final/zh_all.srt 导致中文字幕重复

## 问题现象

最终视频中出现两层中文字幕：

- 一层是 FFmpeg 已经硬烧录进去的清晰 `Microsoft YaHei` 中文字幕；
- 另一层是播放器自动加载同目录外挂字幕后渲染出来的模糊中文字幕。

截图中看到的“重复中文”通常不是 DeepL 重复翻译，也不是源视频字幕流没有删除，而是旧版本在 `final` 目录留下了：

```text
final/zh_all.srt
```

Windows Media Player、PotPlayer、VLC 等播放器可能会自动加载同目录 `.srt`，于是你会同时看到：

```text
硬烧录中文字幕 + 播放器外挂中文字幕
```

## 本次修复

修改文件：

```text
video_translate/media/ffmpeg.py
```

修复点：

1. `burn_subtitles()` 不再把 `zh_all.srt` 复制到 `final` 目录；
2. 改为复制到隐藏临时目录：

```text
final/.subtitle_burn_tmp/subtitle_burn.srt
```

3. FFmpeg 在隐藏临时目录中烧录字幕；
4. 烧录完成后删除临时 `.srt`；
5. 自动清理旧版本残留的：

```text
final/zh_all.srt
final/burn_zh_all.srt
final/subtitle_burn.srt
final/final_original_audio_zh_subtitle.srt
```

这样最终 `final` 目录里只保留 MP4，不再有会被播放器自动加载的临时字幕文件。

## 覆盖方式

把补丁包解压覆盖到项目目录：

```powershell
E:\Git\video_translate_prod
```

主要覆盖：

```text
video_translate/media/ffmpeg.py
README_PLAYER_SIDE_SRT_FIX.md
```

保留自己的 `.env`。

## 只重跑合成阶段

DeepL 已经翻译完成时，不需要重新消耗 DeepL 字符，只重跑 merge：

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

## 手动清理旧文件

如果播放器仍然显示重复字幕，先确认最终视频同目录下有没有 `.srt`：

```powershell
Get-ChildItem "E:\Git\video_translate_pipeline\jobs" -Recurse -Filter "*.srt" |
  Where-Object { $_.FullName -like "*\final\*" } |
  Select-Object FullName
```

可以手动删除 final 目录里的外挂字幕：

```powershell
Get-ChildItem "E:\Git\video_translate_pipeline\jobs" -Recurse -Filter "*.srt" |
  Where-Object { $_.FullName -like "*\final\*" } |
  Remove-Item -Force
```

注意：不要删除 `subtitles/zh_all.srt`，它是正式字幕备份。
