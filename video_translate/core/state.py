from pathlib import Path
from typing import Any, Dict, Optional
import json

from video_translate.core.utils import atomic_write_json, now_iso


class StateManager:
    """断点续跑状态管理。只负责 state.json 的读写和阶段状态更新。"""

    def __init__(self, state_path: Path):
        self.state_path = state_path
        self.state: Dict[str, Any] = {}

    def load_or_create(self, initial: Dict[str, Any]) -> Dict[str, Any]:
        if self.state_path.exists():
            self.state = json.loads(self.state_path.read_text(encoding="utf-8"))
            return self.state
        self.state = initial
        self.save()
        return self.state

    def save(self) -> None:
        self.state["updated_at"] = now_iso()
        atomic_write_json(self.state_path, self.state)

    def set_chunk_status(self, chunk_index: int, step: str, status: str, error: Optional[str] = None) -> None:
        chunk = self.state["chunks"][chunk_index]
        chunk.setdefault("status", {})
        chunk["status"][step] = status
        chunk["updated_at"] = now_iso()
        if error:
            chunk.setdefault("errors", [])
            chunk["errors"].append({"step": step, "time": now_iso(), "message": str(error)})
        self.save()

    def is_chunk_done(self, chunk_index: int, step: str) -> bool:
        return self.state["chunks"][chunk_index].get("status", {}).get(step) == "done"

    def set_step_done(self, step: str) -> None:
        self.state.setdefault("steps", {})
        self.state["steps"][step] = "done"
        self.save()

    def is_step_done(self, step: str) -> bool:
        return self.state.get("steps", {}).get(step) == "done"

    def reset_step(self, step: str) -> None:
        if step == "merge":
            self.state.setdefault("steps", {})["merge"] = "pending"
        else:
            for chunk in self.state.get("chunks", []):
                chunk.setdefault("status", {})[step] = "pending"
        self.save()

    def reset_from_step(self, step: str) -> None:
        """按依赖关系重置阶段。

        例如：重新翻译后，已有 TTS 和 merge 产物都已经过期，必须一起标记为 pending。
        这样 `-Stage translate-merge -ForceStep translate` 能真正重新翻译并重新合成，
        不会因为 merge 之前是 done 而跳过最终视频生成。
        """
        dependencies = {
            "audio": ["audio", "transcribe", "translate", "tts", "merge"],
            "transcribe": ["transcribe", "translate", "tts", "merge"],
            "translate": ["translate", "tts", "merge"],
            "tts": ["tts", "merge"],
            "merge": ["merge"],
        }
        for affected in dependencies.get(step, [step]):
            self.reset_step(affected)
