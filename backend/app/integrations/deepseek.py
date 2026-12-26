import json
import os
import urllib.request

from backend.app.core.config import settings
from backend.app.core.prompts import prompt


def generate(question, evidence, fallback, enabled):
    if not enabled:
        return fallback
    key = os.environ.get("DEEPSEEK_API_KEY", settings.deepseek_api_key.get_secret_value())
    if not key:
        return "未配置密钥，已使用本地结果。\n\n" + fallback
    payload = dict(
        model=settings.deepseek_model,
        messages=[
            dict(
                role="system",
                content=prompt("answer"),
            ),
            dict(role="user", content=question + "\n资料\n" + evidence),
        ],
    )
    req = urllib.request.Request(
        "https://api.deepseek.com/chat/completions",
        json.dumps(payload).encode(),
        {"Authorization": "Bearer " + key, "Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return "DeepSeek · 请核对引用\n\n" + json.load(r)["choices"][0]["message"]["content"]
    except Exception:
        return "模型调用失败，已使用本地结果。\n\n" + fallback
