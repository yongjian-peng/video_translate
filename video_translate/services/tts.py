import asyncio
from pathlib import Path
from typing import Any, Dict, List

import edge_tts
from pydub import AudioSegment
from tqdm import tqdm

from video_translate.core.utils import ensure_dir, file_ok, retry_call, seconds_to_ms
from video_translate.media.ffmpeg import MediaTools


class TTSEngine:
    """Edge TTS 中文配音服务。"""

    def __init__(self, voice: str, rate: str, retries: int = 3):
        self.voice = voice
        self.rate = rate
        self.retries = retries

    async def _save_once(self, text: str, out_path: Path) -> None:
        communicate = edge_tts.Communicate(text=text, voice=self.voice, rate=self.rate)
        await communicate.save(str(out_path))

    def synthesize_to_file(self, text: str, out_path: Path) -> Path:
        ensure_dir(out_path.parent)

        def call() -> Path:
            asyncio.run(self._save_once(text, out_path))
            if not file_ok(out_path, 128):
                raise RuntimeError("TTS 输出文件为空")
            return out_path

        return retry_call(call, retries=self.retries, base_sleep=2, name="edge_tts")

    def build_chunk_voice(self, segments: List[Dict[str, Any]], chunk_start: float, chunk_end: float, out_wav: Path, tmp_dir: Path) -> Path:
        ensure_dir(tmp_dir)
        chunk_duration_ms = max(300, seconds_to_ms(chunk_end - chunk_start))
        final_audio = AudioSegment.silent(duration=chunk_duration_ms, frame_rate=44100).set_channels(2)

        for idx, seg in enumerate(tqdm(segments, desc=f"TTS {out_wav.parent.name}"), start=1):
            text = str(seg.get("zh", "")).strip()
            if not text:
                continue
            local_start_ms = max(0, seconds_to_ms(float(seg["start"]) - chunk_start))
            target_ms = max(300, seconds_to_ms(float(seg["end"]) - float(seg["start"])))
            raw_mp3 = tmp_dir / f"{idx:05d}_raw.mp3"
            fit_wav = tmp_dir / f"{idx:05d}_fit.wav"
            if not file_ok(raw_mp3, 128):
                self.synthesize_to_file(text, raw_mp3)
            if not file_ok(fit_wav, 128):
                MediaTools.fit_audio_if_too_long(raw_mp3, fit_wav, target_ms)
            part = AudioSegment.from_file(fit_wav).set_frame_rate(44100).set_channels(2)
            final_audio = final_audio.overlay(part, position=local_start_ms)

        final_audio.export(out_wav, format="wav")
        if not file_ok(out_wav, 1024):
            raise RuntimeError("chunk 中文配音生成失败")
        return out_wav
