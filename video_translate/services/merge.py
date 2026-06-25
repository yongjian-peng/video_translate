import logging
from pathlib import Path
from typing import Any, Dict, List

from video_translate.core.utils import file_ok
from video_translate.core.paths import JobPaths
from video_translate.media.ffmpeg import MediaTools
from video_translate.subtitle.io import read_segments_json, sanitize_subtitle_items, write_srt_items


class MergeService:
    """最终产物合成服务：字幕合并、中文配音视频、原音中文字幕视频。"""

    def __init__(self, paths: JobPaths, state: Dict[str, Any], args):
        self.paths = paths
        self.state = state
        self.args = args

    def should_generate_tts(self) -> bool:
        if self.args.skip_tts:
            return False
        return self.args.output_mode in ("dub", "both")

    def expected_outputs(self) -> List[Path]:
        outputs: List[Path] = []
        if self.args.output_mode in ("dub", "both") and not self.args.skip_tts:
            outputs.append(self.paths.final_dir / "output_zh_dub.mp4")
            if self.args.burn_subtitles:
                outputs.append(self.paths.final_dir / "final_zh_dub_subtitle.mp4")
        if self.args.output_mode in ("subtitle", "both"):
            if self.args.burn_subtitles:
                outputs.append(self.paths.final_dir / "final_original_audio_zh_subtitle.mp4")
            else:
                outputs.append(self.paths.final_dir / "output_original_audio_zh_softsub.mp4")
        return outputs

    def collect_assets(self):
        all_en: List[Dict[str, Any]] = []
        all_zh: List[Dict[str, Any]] = []
        voice_files: List[Path] = []

        for chunk in self.state["chunks"]:
            files = self.paths.chunk_files(chunk)
            if file_ok(files["segments_en"], 16):
                all_en.extend(read_segments_json(files["segments_en"]))
            if file_ok(files["segments_zh"], 16):
                all_zh.extend(read_segments_json(files["segments_zh"]))
            if self.should_generate_tts() and file_ok(files["voice"], 1024):
                voice_files.append(files["voice"])
        return all_en, all_zh, voice_files

    def merge(self) -> None:
        logging.info("开始合并全部字幕和配音，output_mode=%s, burn_subtitles=%s", self.args.output_mode, self.args.burn_subtitles)
        all_en, all_zh, voice_files = self.collect_assets()

        en_all = self.paths.subtitles_dir / "en_all.srt"
        zh_all = self.paths.subtitles_dir / "zh_all.srt"

        # 合并阶段统一修复字幕时间轴，避免 Whisper 切片识别产生重叠字幕，
        # 导致 FFmpeg 烧录时同一画面出现两条中文字幕。
        all_en, en_stats = sanitize_subtitle_items(all_en, "en")
        all_zh, zh_stats = sanitize_subtitle_items(all_zh, "zh")
        logging.info("英文字幕时间轴整理：%s", en_stats)
        logging.info("中文字幕时间轴整理：%s", zh_stats)

        write_srt_items(all_en, en_all, "en", sanitize=False)
        write_srt_items(all_zh, zh_all, "zh", sanitize=False)
        logging.info("字幕合并完成：%s, %s", en_all, zh_all)

        if self.args.output_mode in ("dub", "both") and not self.args.skip_tts:
            self._merge_dub_video(voice_files, zh_all)

        if self.args.output_mode in ("subtitle", "both"):
            self._merge_original_audio_subtitle_video(zh_all)

    def _merge_dub_video(self, voice_files: List[Path], zh_all: Path) -> None:
        if not voice_files:
            raise RuntimeError("未找到中文配音分段文件，无法生成中文配音视频。请不要使用 --skip-tts，或改用 --output-mode subtitle。")
        zh_voice = self.paths.audio_dir / "zh_voice.wav"
        MediaTools.concat_wavs(voice_files, zh_voice, self.paths.audio_dir / "voice_concat.txt")
        dub_video = self.paths.final_dir / "output_zh_dub.mp4"
        MediaTools.mux_video_audio(self.paths.video_path, zh_voice, dub_video)
        logging.info("中文配音视频完成：%s", dub_video)
        if self.args.burn_subtitles:
            final_dub_subtitle = self.paths.final_dir / "final_zh_dub_subtitle.mp4"
            MediaTools.burn_subtitles(dub_video, zh_all, final_dub_subtitle, self.paths.final_dir)
            logging.info("中文配音 + 中文字幕视频完成：%s", final_dub_subtitle)

    def _merge_original_audio_subtitle_video(self, zh_all: Path) -> None:
        if self.args.burn_subtitles:
            original_audio_subtitle = self.paths.final_dir / "final_original_audio_zh_subtitle.mp4"
            MediaTools.burn_subtitles(self.paths.video_path, zh_all, original_audio_subtitle, self.paths.final_dir)
            logging.info("原英文音频 + 硬烧录中文字幕视频完成：%s", original_audio_subtitle)
        else:
            soft_subtitle_video = self.paths.final_dir / "output_original_audio_zh_softsub.mp4"
            MediaTools.attach_soft_subtitles(self.paths.video_path, zh_all, soft_subtitle_video)
            logging.info("原英文音频 + 中文字幕软字幕视频完成：%s", soft_subtitle_video)
