import hashlib
import json
import logging
import re
import shutil
import subprocess
import time
from datetime import datetime
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, TypeVar

T = TypeVar("T")


def now_iso() -> str:
    return datetime.now().isoformat(timespec="seconds")


def ensure_dir(path: Path) -> Path:
    path.mkdir(parents=True, exist_ok=True)
    return path


def atomic_write_text(path: Path, text: str, encoding: str = "utf-8") -> None:
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(text, encoding=encoding)
    tmp.replace(path)


def atomic_write_json(path: Path, data: Dict[str, Any]) -> None:
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp.replace(path)


def file_ok(path: Path, min_size: int = 1) -> bool:
    return path.exists() and path.is_file() and path.stat().st_size >= min_size


def run_cmd(cmd: List[str], cwd: Optional[Path] = None, timeout: Optional[int] = None) -> str:
    logging.info("RUN CMD: %s", " ".join([f'\"{x}\"' if " " in str(x) else str(x) for x in cmd]))
    result = subprocess.run(
        cmd,
        cwd=str(cwd) if cwd else None,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        encoding="utf-8",
        errors="ignore",
        timeout=timeout,
    )
    if result.returncode != 0:
        logging.error("CMD FAILED:\n%s", result.stdout)
        raise RuntimeError(f"命令执行失败：{' '.join(cmd)}")
    if result.stdout:
        logging.debug(result.stdout)
    return result.stdout


def check_binary(name: str) -> None:
    if shutil.which(name) is None:
        raise RuntimeError(f"未找到 {name}，请安装并加入 PATH。")


def sha1_short(text: str) -> str:
    return hashlib.sha1(text.encode("utf-8", errors="ignore")).hexdigest()[:10]


def seconds_to_ms(seconds: float) -> int:
    return int(round(seconds * 1000))


def clean_text(text: str) -> str:
    text = text.replace("\n", " ").strip()
    text = re.sub(r"\s+", " ", text)
    return text


def retry_call(fn: Callable[[], T], *, retries: int = 3, base_sleep: float = 2.0, name: str = "operation") -> T:
    last_error: Optional[Exception] = None
    for attempt in range(1, retries + 1):
        try:
            return fn()
        except Exception as e:  # noqa: BLE001 - 保留原项目宽泛重试语义
            last_error = e
            logging.warning("%s failed, attempt %s/%s: %s", name, attempt, retries, e)
            if attempt < retries:
                time.sleep(base_sleep * attempt)
    if last_error is not None:
        raise last_error
    raise RuntimeError(f"{name} failed")
