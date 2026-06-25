from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict

from video_translate.core.utils import ensure_dir, sha1_short


@dataclass(frozen=True)
class JobPaths:
    video_path: Path
    job_dir: Path
    chunks_dir: Path
    subtitles_dir: Path
    audio_dir: Path
    final_dir: Path
    logs_dir: Path

    @classmethod
    def create(cls, video: str, workdir: str) -> "JobPaths":
        video_path = Path(video).resolve()
        if not video_path.exists():
            raise FileNotFoundError(f"视频不存在：{video_path}")
        job_id = f"{video_path.stem}_{sha1_short(str(video_path.resolve()))}"
        job_dir = Path(workdir).resolve() / job_id
        paths = cls(
            video_path=video_path,
            job_dir=job_dir,
            chunks_dir=job_dir / "chunks",
            subtitles_dir=job_dir / "subtitles",
            audio_dir=job_dir / "audio",
            final_dir=job_dir / "final",
            logs_dir=job_dir / "logs",
        )
        for path in [paths.job_dir, paths.chunks_dir, paths.subtitles_dir, paths.audio_dir, paths.final_dir, paths.logs_dir]:
            ensure_dir(path)
        return paths

    def chunk_dir(self, chunk: Dict[str, Any]) -> Path:
        return ensure_dir(self.chunks_dir / chunk["name"])

    def chunk_files(self, chunk: Dict[str, Any]) -> Dict[str, Path]:
        d = self.chunk_dir(chunk)
        return {
            "audio": d / "audio.wav",
            "segments_en": d / "segments.en.json",
            "segments_zh": d / "segments.zh.json",
            "en_srt": d / "chunk.en.srt",
            "zh_srt": d / "chunk.zh.srt",
            "voice": d / "chunk.zh_voice.wav",
            "tts_tmp": d / "tts_parts",
        }
