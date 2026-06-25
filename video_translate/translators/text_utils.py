def normalize_terms(text: str) -> str:
    """修正常见技术词误翻译。"""
    replace_map = {
        "开放人工智能": "OpenAI",
        "聊天GPT": "ChatGPT",
        "聊天 GPT": "ChatGPT",
        "蟒蛇": "Python",
        "码头工人": "Docker",
        "吉特哈布": "GitHub",
        "应用程序接口": "API",
        "命令提示": "命令行",
    }
    for wrong, right in replace_map.items():
        text = text.replace(wrong, right)
    return text


def wrap_zh_text(text: str, max_len: int = 22) -> str:
    """控制中文字幕每行长度，避免字幕太长挡住画面。"""
    text = (text or "").strip()
    if len(text) <= max_len:
        return text

    lines = []
    while len(text) > max_len:
        lines.append(text[:max_len])
        text = text[max_len:]
    if text:
        lines.append(text)
    return "\n".join(lines)
