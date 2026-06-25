import shutil
from pathlib import Path
from typing import List

from video_translate.core.utils import atomic_write_text, ensure_dir, run_cmd, seconds_to_ms


class MediaTools:
    """FFmpeg/ffprobe 相关媒体处理工具。

    重要约定：
    - 生成硬字幕视频时，只保留视频流和音频流，强制丢弃源视频自带字幕流；
    - 避免播放器同时显示“源视频软字幕”和“本程序烧录的中文字幕”，造成双层中文字幕。
    """

    @staticmethod
    def duration_seconds(media_path: Path) -> float:
        out = run_cmd([
            "ffprobe", "-v", "error", "-show_entries", "format=duration",
            "-of", "default=noprint_wrappers=1:nokey=1", str(media_path)
        ])
        return float(out.strip())

    @staticmethod
    def extract_chunk_audio(video_path: Path, start: float, duration: float, out_wav: Path) -> None:
        ensure_dir(out_wav.parent)
        run_cmd([
            "ffmpeg", "-y", "-ss", f"{start:.3f}", "-t", f"{duration:.3f}",
            "-i", str(video_path), "-vn", "-ac", "1", "-ar", "16000",
            "-acodec", "pcm_s16le", str(out_wav)
        ])

    @staticmethod
    def audio_duration_ms(media_path: Path) -> int:
        return seconds_to_ms(MediaTools.duration_seconds(media_path))

    @staticmethod
    def fit_audio_if_too_long(input_audio: Path, output_audio: Path, target_ms: int) -> None:
        duration_ms = MediaTools.audio_duration_ms(input_audio)
        if target_ms <= 300 or duration_ms <= int(target_ms * 1.05):
            shutil.copyfile(input_audio, output_audio)
            return

        tempo = duration_ms / max(target_ms, 1)
        filters: List[str] = []
        while tempo > 2.0:
            filters.append("atempo=2.0")
            tempo /= 2.0
        while tempo < 0.5:
            filters.append("atempo=0.5")
            tempo /= 0.5
        filters.append(f"atempo={tempo:.4f}")
        run_cmd(["ffmpeg", "-y", "-i", str(input_audio), "-filter:a", ",".join(filters), "-vn", str(output_audio)])

    @staticmethod
    def concat_wavs(wav_files: List[Path], out_wav: Path, list_path: Path) -> None:
        ensure_dir(out_wav.parent)
        lines = [f"file '{str(w.resolve()).replace(chr(92), '/')}'" for w in wav_files]
        atomic_write_text(list_path, "\n".join(lines) + "\n")
        run_cmd(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(list_path), "-c:a", "pcm_s16le", str(out_wav)])

    @staticmethod
    def mux_video_audio(video_path: Path, audio_path: Path, out_path: Path) -> None:
        """把源视频画面和中文配音合成。

        使用显式 map，只取源视频的第一路视频流和中文配音音频，
        并使用 -sn 丢弃源视频里可能存在的字幕流。
        """
        ensure_dir(out_path.parent)
        run_cmd([
            "ffmpeg", "-y",
            "-i", str(video_path),
            "-i", str(audio_path),
            "-map", "0:v:0",
            "-map", "1:a:0",
            "-sn",
            "-c:v", "copy",
            "-c:a", "aac",
            "-shortest",
            str(out_path)
        ])

    @staticmethod
    def _cleanup_subtitle_sidecars(workdir: Path, out_path: Path) -> None:
        """清理可能被播放器自动加载的外挂字幕文件。

        之前版本在 final 目录留下 zh_all.srt。Windows Media Player、PotPlayer、VLC
        等播放器可能会自动加载同目录外挂字幕，导致画面同时出现：
        1. FFmpeg 已经硬烧录进去的清晰 Microsoft YaHei 中文字幕；
        2. 播放器自动加载的模糊/另一种样式的外挂中文字幕。

        这里仅清理 final 工作目录中的临时字幕，不删除 subtitles/ 目录下的正式字幕文件。
        """
        candidates = [
            workdir / "zh_all.srt",
            workdir / "burn_zh_all.srt",
            workdir / "subtitle_burn.srt",
            out_path.with_suffix(".srt"),
        ]
        for item in candidates:
            try:
                if item.exists() and item.is_file():
                    item.unlink()
            except Exception:
                # 清理失败不应该影响主流程。
                pass

    @staticmethod
    def burn_subtitles(video_path: Path, srt_path: Path, out_path: Path, workdir: Path) -> None:
        """硬烧录中文字幕。

        关键修复：
        - 不再把 zh_all.srt 复制到 final 目录；
        - 使用隐藏临时目录 .subtitle_burn_tmp 作为 FFmpeg 工作目录；
        - 烧录完成后删除临时 srt；
        - 同时清理旧版本遗留在 final 目录的 zh_all.srt。

        原因：如果 final 目录残留 zh_all.srt，播放器可能自动加载外挂字幕，
        于是画面会同时显示“硬烧录清晰中文字幕”和“播放器外挂模糊中文字幕”。
        这不是 DeepL 重复翻译，也不是 SRT 时间轴重叠，而是播放器自动加载了旁边的 srt 文件。
        """
        ensure_dir(out_path.parent)
        ensure_dir(workdir)

        # 先清掉旧版本可能残留的外挂字幕，避免本次输出后播放器继续自动加载。
        MediaTools._cleanup_subtitle_sidecars(workdir, out_path)

        burn_tmp_dir = ensure_dir(workdir / ".subtitle_burn_tmp")
        local_srt = burn_tmp_dir / "subtitle_burn.srt"
        shutil.copyfile(srt_path, local_srt)

        subtitle_filter = "subtitles=subtitle_burn.srt:force_style='FontName=Microsoft YaHei,FontSize=18,Outline=1,Shadow=0,MarginV=28'"
        try:
            run_cmd([
                "ffmpeg", "-y",
                "-i", str(video_path),
                "-map", "0:v:0",
                "-map", "0:a?",
                "-sn",
                "-vf", subtitle_filter,
                "-c:v", "libx264",
                "-preset", "veryfast",
                "-crf", "20",
                "-c:a", "copy",
                str(out_path)
            ], cwd=burn_tmp_dir)
        finally:
            try:
                if local_srt.exists():
                    local_srt.unlink()
                # 删除空临时目录；如果里面还有文件则保留，便于排查。
                burn_tmp_dir.rmdir()
            except Exception:
                pass
            MediaTools._cleanup_subtitle_sidecars(workdir, out_path)

    @staticmethod
    def attach_soft_subtitles(video_path: Path, srt_path: Path, out_path: Path) -> None:
        """输出软字幕版本。

        只保留源视频的视频/音频，丢弃源视频原有字幕流，
        然后挂载本次生成的中文字幕软字幕。
        """
        ensure_dir(out_path.parent)
        run_cmd([
            "ffmpeg", "-y",
            "-i", str(video_path),
            "-i", str(srt_path),
            "-map", "0:v:0",
            "-map", "0:a?",
            "-map", "1:0",
            "-c:v", "copy",
            "-c:a", "copy",
            "-c:s", "mov_text",
            "-metadata:s:s:0", "language=chi",
            "-metadata:s:s:0", "title=Chinese",
            str(out_path),
        ])
