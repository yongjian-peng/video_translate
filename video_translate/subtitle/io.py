import json
import re
from pathlib import Path
from typing import Any, Dict, List, Tuple

from video_translate.core.utils import atomic_write_text


def srt_time(seconds: float) -> str:
    if seconds < 0:
        seconds = 0
    millis = int(round((seconds - int(seconds)) * 1000))
    seconds = int(seconds)
    if millis >= 1000:
        seconds += 1
        millis -= 1000
    h = seconds // 3600
    m = (seconds % 3600) // 60
    s = seconds % 60
    return f"{h:02}:{m:02}:{s:02},{millis:03}"


def _safe_float(value: Any, default: float = 0.0) -> float:
    try:
        return float(value)
    except Exception:
        return default


def _dedupe_key(text: str) -> str:
    """用于字幕去重的轻量归一化。

    注意：这里只做完全/近似重复判断，不做语义改写，避免误删正常字幕。
    """
    text = (text or "").strip().lower()
    text = re.sub(r"\s+", "", text)
    text = re.sub(r"[，。！？、,.!?;；:：'\"“”‘’（）()\[\]{}<>《》…-]", "", text)
    return text


def sanitize_subtitle_items(
    items: List[Dict[str, Any]],
    text_key: str,
    *,
    min_duration: float = 0.35,
    gap: float = 0.03,
    duplicate_window: float = 1.2,
) -> Tuple[List[Dict[str, Any]], Dict[str, int]]:
    """整理字幕时间轴，避免 FFmpeg 烧录时同一时间显示多条中文字幕。

    当前项目按 60 秒切片识别，Whisper 偶尔会产生轻微重叠的 segment；
    SRT 一旦存在时间重叠，FFmpeg subtitles 滤镜会把多条字幕同时画出来，
    画面上就会出现“中文重复/叠字幕”。

    处理策略：
    1. 按 start/end 排序。
    2. 空文本丢弃。
    3. 时间完全或近似重复的相同文本合并。
    4. 不同文本发生重叠时，优先把上一条 end 截断到下一条 start 之前，保证同一时间只显示一条字幕。
    5. 保留最小显示时长，避免字幕一闪而过。
    """
    stats = {"input": len(items), "empty_removed": 0, "duplicates_merged": 0, "overlaps_fixed": 0, "invalid_fixed": 0}
    prepared: List[Dict[str, Any]] = []

    for raw in items:
        text = str(raw.get(text_key, "")).strip()
        if not text:
            stats["empty_removed"] += 1
            continue

        start = _safe_float(raw.get("start"), 0.0)
        end = _safe_float(raw.get("end"), start + min_duration)
        if end <= start:
            end = start + min_duration
            stats["invalid_fixed"] += 1

        item = dict(raw)
        item["start"] = start
        item["end"] = end
        item[text_key] = text
        prepared.append(item)

    prepared.sort(key=lambda x: (_safe_float(x.get("start")), _safe_float(x.get("end"))))

    cleaned: List[Dict[str, Any]] = []
    for item in prepared:
        start = _safe_float(item.get("start"))
        end = _safe_float(item.get("end"))
        text = str(item.get(text_key, "")).strip()
        key = _dedupe_key(text)

        if cleaned:
            prev = cleaned[-1]
            prev_start = _safe_float(prev.get("start"))
            prev_end = _safe_float(prev.get("end"))
            prev_key = _dedupe_key(str(prev.get(text_key, "")))

            # 同一句字幕在很短时间内重复出现，合并时间范围，避免重复显示。
            if key and key == prev_key and start <= prev_end + duplicate_window:
                prev["end"] = max(prev_end, end)
                stats["duplicates_merged"] += 1
                continue

            # 关键修复：不同字幕时间重叠时，截断上一条，保证同一时刻只出现一条中文字幕。
            if start < prev_end + gap:
                desired_prev_end = max(prev_start + min_duration, start - gap)
                if desired_prev_end < prev_end:
                    prev["end"] = desired_prev_end
                    stats["overlaps_fixed"] += 1
                # 如果上一条因为最小时长无法再缩短，就把当前字幕顺延一点点。
                prev_end_after = _safe_float(prev.get("end"))
                if start < prev_end_after + gap:
                    shift = prev_end_after + gap - start
                    start += shift
                    end += shift
                    item["start"] = start
                    item["end"] = end
                    stats["overlaps_fixed"] += 1

        if end <= start + 0.05:
            item["end"] = start + min_duration
            stats["invalid_fixed"] += 1

        cleaned.append(item)

    stats["output"] = len(cleaned)
    return cleaned, stats


def write_srt_items(items: List[Dict[str, Any]], path: Path, text_key: str, *, sanitize: bool = True) -> None:
    if sanitize:
        items, _stats = sanitize_subtitle_items(items, text_key)

    lines: List[str] = []
    n = 1
    for item in items:
        text = str(item.get(text_key, "")).strip()
        if not text:
            continue
        lines.append(str(n))
        lines.append(f"{srt_time(float(item['start']))} --> {srt_time(float(item['end']))}")
        lines.append(text)
        lines.append("")
        n += 1
    atomic_write_text(path, "\n".join(lines).strip() + "\n")


def read_segments_json(path: Path) -> List[Dict[str, Any]]:
    return json.loads(path.read_text(encoding="utf-8"))


def write_segments_json(path: Path, segments: List[Dict[str, Any]]) -> None:
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(segments, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp.replace(path)
