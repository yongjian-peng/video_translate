import logging
from pathlib import Path
from typing import Any, Dict, List, Optional

from faster_whisper import WhisperModel
from tqdm import tqdm

from video_translate.core.utils import clean_text


class WhisperTranscriber:
    """Whisper 识别服务。负责加载 faster-whisper 并输出英文 segments。"""

    def __init__(self, model_name: str, device: str, compute_type: str, beam_size: int):
        self.model_name = model_name
        self.device = device
        self.compute_type = compute_type
        self.beam_size = beam_size
        self._model: Optional[WhisperModel] = None

    def _get_model(self) -> WhisperModel:
        if self._model is None:
            logging.info("加载 faster-whisper 模型：%s", self.model_name)
            self._model = WhisperModel(self.model_name, device=self.device, compute_type=self.compute_type)
        return self._model

    def transcribe_audio(self, audio_path: Path, offset: float, desc: str) -> List[Dict[str, Any]]:
        model = self._get_model()
        segments_iter, info = model.transcribe(
            str(audio_path),
            language="en",
            vad_filter=True,
            beam_size=self.beam_size,
            condition_on_previous_text=False,
        )
        segments: List[Dict[str, Any]] = []
        for seg in tqdm(segments_iter, desc=desc):
            text = clean_text(seg.text)
            if text:
                segments.append({"start": float(seg.start) + offset, "end": float(seg.end) + offset, "en": text})
        logging.info("%s 识别完成，segments=%s, lang=%s", desc, len(segments), getattr(info, "language", "unknown"))
        return segments
