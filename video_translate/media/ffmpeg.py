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
    def burn_subtitles(video_path: Path, srt_path: Path, out_path: Path, workdir: Path) -> None:
        """硬烧录中文字幕。

        修复点：
        - 只输出一路视频 + 原音频；
        - 强制丢弃源视频已有字幕流（-sn）；
        - 不再把源视频软字幕带到输出文件里。

        这样播放器只会看到本方法烧录进去的 Microsoft YaHei 中文字幕，
        不会再叠加显示源视频自带的模糊中文/英文软字幕。
        """
        ensure_dir(out_path.parent)
        local_srt = workdir / "zh_all.srt"
        shutil.copyfile(srt_path, local_srt)
        subtitle_filter = "subtitles=zh_all.srt:force_style='FontName=Microsoft YaHei,FontSize=18,Outline=1,Shadow=0,MarginV=28'"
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
        ], cwd=workdir)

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
