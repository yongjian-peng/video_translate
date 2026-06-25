import logging
import sys
from argparse import Namespace
from typing import Any, Dict, List, Optional

from video_translate.core.paths import JobPaths
from video_translate.core.state import StateManager
from video_translate.core.utils import check_binary, file_ok, now_iso, sha1_short
from video_translate.media.ffmpeg import MediaTools
from video_translate.services.merge import MergeService
from video_translate.services.transcriber import WhisperTranscriber
from video_translate.services.tts import TTSEngine
from video_translate.subtitle.io import read_segments_json, write_segments_json, write_srt_items
from video_translate.translators.factory import TranslatorFactory
from video_translate.translators.segment_translators import SegmentTranslator


class LongVideoPipeline:
    """长视频翻译管道编排器。

    职责边界：
    - 只负责阶段编排、状态切换、断点续跑；
    - 不直接实现翻译、TTS、FFmpeg、SRT 细节；
    - 具体能力通过服务类和策略类注入/延迟创建。
    """

    def __init__(self, args: Namespace):
        self.args = args
        self.paths = JobPaths.create(args.video, args.workdir)
        self.setup_logging()
        self.state_mgr = StateManager(self.paths.job_dir / "state.json")
        self.state: Optional[Dict[str, Any]] = None
        self.transcriber: Optional[WhisperTranscriber] = None
        self.translator: Optional[SegmentTranslator] = None
        self.tts: Optional[TTSEngine] = None

    def setup_logging(self) -> None:
        log_path = self.paths.logs_dir / "run.log"
        logging.basicConfig(
            level=logging.INFO,
            format="%(asctime)s [%(levelname)s] %(message)s",
            handlers=[logging.FileHandler(log_path, encoding="utf-8"), logging.StreamHandler(sys.stdout)],
            force=True,
        )

    def init_state(self) -> None:
        duration = MediaTools.duration_seconds(self.paths.video_path)
        seg_len = int(self.args.segment_seconds)
        chunks: List[Dict[str, Any]] = []
        start = 0.0
        index = 0
        while start < duration:
            end = min(start + seg_len, duration)
            chunks.append({
                "index": index,
                "name": f"chunk_{index:05d}",
                "start": start,
                "end": end,
                "duration": end - start,
                "status": {"audio": "pending", "transcribe": "pending", "translate": "pending", "tts": "pending"},
                "created_at": now_iso(),
                "updated_at": now_iso(),
            })
            start = end
            index += 1

        initial = {
            "version": 1,
            "video_path": str(self.paths.video_path),
            "video_name": self.paths.video_path.name,
            "video_hash": sha1_short(str(self.paths.video_path.resolve())),
            "duration_seconds": duration,
            "segment_seconds": seg_len,
            "created_at": now_iso(),
            "updated_at": now_iso(),
            "steps": {"merge": "pending"},
            "chunks": chunks,
        }
        self.state = self.state_mgr.load_or_create(initial)
        if self.args.force_step:
            logging.warning("强制重跑阶段及其下游阶段：%s", self.args.force_step)
            self.state_mgr.reset_from_step(self.args.force_step)
            self.state = self.state_mgr.state
        logging.info("Job dir: %s", self.paths.job_dir)
        logging.info("Video duration: %.2f seconds, chunks: %s", self.state["duration_seconds"], len(self.state["chunks"]))

    def get_transcriber(self) -> WhisperTranscriber:
        if self.transcriber is None:
            self.transcriber = WhisperTranscriber(
                model_name=self.args.whisper_model,
                device=self.args.device,
                compute_type=self.args.compute_type,
                beam_size=self.args.beam_size,
            )
        return self.transcriber

    def get_translator(self) -> SegmentTranslator:
        if self.translator is None:
            self.translator = TranslatorFactory.create(self.args)
        return self.translator

    def should_generate_tts(self) -> bool:
        if self.args.skip_tts:
            return False
        return self.args.output_mode in ("dub", "both")

    def get_tts(self) -> TTSEngine:
        if self.tts is None:
            self.tts = TTSEngine(voice=self.args.voice, rate=self.args.rate, retries=self.args.tts_retries)
        return self.tts

    def prepare_audio_chunk(self, chunk: Dict[str, Any]) -> None:
        idx = chunk["index"]
        files = self.paths.chunk_files(chunk)
        if self.state_mgr.is_chunk_done(idx, "audio") and file_ok(files["audio"], 1024):
            return
        try:
            self.state_mgr.set_chunk_status(idx, "audio", "running")
            MediaTools.extract_chunk_audio(self.paths.video_path, float(chunk["start"]), float(chunk["duration"]), files["audio"])
            if not file_ok(files["audio"], 1024):
                raise RuntimeError("音频片段文件无效")
            self.state_mgr.set_chunk_status(idx, "audio", "done")
        except Exception as e:
            self.state_mgr.set_chunk_status(idx, "audio", "failed", str(e))
            raise

    def transcribe_chunk(self, chunk: Dict[str, Any]) -> None:
        idx = chunk["index"]
        files = self.paths.chunk_files(chunk)
        if self.state_mgr.is_chunk_done(idx, "transcribe") and file_ok(files["segments_en"], 16) and file_ok(files["en_srt"], 16):
            return
        try:
            self.state_mgr.set_chunk_status(idx, "transcribe", "running")
            segments = self.get_transcriber().transcribe_audio(
                audio_path=files["audio"],
                offset=float(chunk["start"]),
                desc=f"识别 {chunk['name']}",
            )
            write_segments_json(files["segments_en"], segments)
            write_srt_items(segments, files["en_srt"], "en")
            self.state_mgr.set_chunk_status(idx, "transcribe", "done")
        except Exception as e:
            self.state_mgr.set_chunk_status(idx, "transcribe", "failed", str(e))
            raise

    def translate_chunk(self, chunk: Dict[str, Any]) -> None:
        idx = chunk["index"]
        files = self.paths.chunk_files(chunk)
        if self.args.skip_translate:
            return
        if self.state_mgr.is_chunk_done(idx, "translate") and file_ok(files["segments_zh"], 16) and file_ok(files["zh_srt"], 16):
            return
        try:
            self.state_mgr.set_chunk_status(idx, "translate", "running")
            segments = read_segments_json(files["segments_en"])
            zh_segments = [] if not segments else self.get_translator().translate_segments(segments)
            write_segments_json(files["segments_zh"], zh_segments)
            write_srt_items(zh_segments, files["zh_srt"], "zh")
            self.state_mgr.set_chunk_status(idx, "translate", "done")
        except Exception as e:
            self.state_mgr.set_chunk_status(idx, "translate", "failed", str(e))
            raise

    def tts_chunk(self, chunk: Dict[str, Any]) -> None:
        idx = chunk["index"]
        files = self.paths.chunk_files(chunk)
        if not self.should_generate_tts():
            return
        if self.state_mgr.is_chunk_done(idx, "tts") and file_ok(files["voice"], 1024):
            return
        try:
            self.state_mgr.set_chunk_status(idx, "tts", "running")
            segments = read_segments_json(files["segments_zh"])
            self.get_tts().build_chunk_voice(segments, float(chunk["start"]), float(chunk["end"]), files["voice"], files["tts_tmp"])
            self.state_mgr.set_chunk_status(idx, "tts", "done")
        except Exception as e:
            self.state_mgr.set_chunk_status(idx, "tts", "failed", str(e))
            raise

    def process_chunks(self) -> None:
        assert self.state is not None
        for chunk in self.state["chunks"]:
            logging.info("处理 %s [%.2f - %.2f]", chunk["name"], chunk["start"], chunk["end"])
            self.prepare_audio_chunk(chunk)
            self.transcribe_chunk(chunk)
            self.translate_chunk(chunk)
            self.tts_chunk(chunk)

    def process_transcribe_only(self) -> None:
        assert self.state is not None
        for chunk in self.state["chunks"]:
            logging.info("识别阶段 %s [%.2f - %.2f]", chunk["name"], chunk["start"], chunk["end"])
            self.prepare_audio_chunk(chunk)
            self.transcribe_chunk(chunk)

    def process_translate_only(self) -> None:
        assert self.state is not None
        for chunk in self.state["chunks"]:
            logging.info("翻译阶段 %s [%.2f - %.2f]", chunk["name"], chunk["start"], chunk["end"])
            files = self.paths.chunk_files(chunk)
            if not file_ok(files["segments_en"], 16):
                raise RuntimeError(f"缺少英文识别结果：{files['segments_en']}。请先运行 -Stage transcribe。")
            self.translate_chunk(chunk)

    def process_tts_only(self) -> None:
        if not self.should_generate_tts():
            raise RuntimeError("当前 output_mode 不需要生成 TTS。请使用 -OutputMode dub 或 both，且不要使用 --skip-tts。")
        assert self.state is not None
        for chunk in self.state["chunks"]:
            logging.info("TTS 阶段 %s [%.2f - %.2f]", chunk["name"], chunk["start"], chunk["end"])
            files = self.paths.chunk_files(chunk)
            if not file_ok(files["segments_zh"], 16):
                raise RuntimeError(f"缺少中文字幕翻译结果：{files['segments_zh']}。请先运行 -Stage translate。")
            self.tts_chunk(chunk)

    def merge_all(self) -> None:
        if self.args.skip_merge:
            logging.info("skip_merge=true，跳过合并")
            return
        assert self.state is not None
        merge_service = MergeService(self.paths, self.state, self.args)
        expected_outputs = merge_service.expected_outputs()
        if self.state_mgr.is_step_done("merge") and expected_outputs and all(file_ok(p, 1024) for p in expected_outputs):
            logging.info("merge 已完成，跳过")
            return
        merge_service.merge()
        self.state_mgr.set_step_done("merge")

    def run(self) -> None:
        check_binary("ffmpeg")
        check_binary("ffprobe")
        self.init_state()

        stage = (self.args.stage or "all").lower()
        logging.info("Pipeline stage: %s", stage)

        if stage == "all":
            self.process_chunks()
            self.merge_all()
        elif stage == "transcribe":
            self.process_transcribe_only()
        elif stage == "translate":
            self.process_translate_only()
        elif stage == "tts":
            self.process_tts_only()
        elif stage == "merge":
            self.merge_all()
        elif stage == "translate-merge":
            self.process_translate_only()
            self.merge_all()
        elif stage == "tts-merge":
            self.process_tts_only()
            self.merge_all()
        else:
            raise ValueError(f"不支持的 stage：{stage}")

        logging.info("任务完成。输出目录：%s", self.paths.job_dir)
