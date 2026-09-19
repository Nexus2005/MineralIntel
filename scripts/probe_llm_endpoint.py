"""Live probe: does the configured LLM endpoint accept our key? Dev-only diagnostic."""

import sys

import httpx

sys.path.insert(0, r"C:\Users\Omkar Ahirrao\Desktop\Critical Minerals\backend")

from app.core.config import settings  # noqa: E402

out = []

bases = [
    settings.llm_base_url,
    settings.llm_base_url.replace("tokenharbor.ai", "api.tokenharbor.ai")
    if settings.llm_base_url
    else None,
    "https://tokenharbor.ai/v1",
]
key = settings.llm_api_key
model = settings.llm_model

out.append(f"configured base={settings.llm_base_url!r} model={model!r} key={'set' if key else 'MISSING'}")

for base in bases:
    if not base:
        continue
    try:
        response = httpx.post(
            base.rstrip("/") + "/chat/completions",
            headers={"Authorization": f"Bearer {key}"},
            json={
                "model": model,
                "messages": [{"role": "user", "content": "Reply with the single word: alive"}],
                "max_tokens": 10,
            },
            timeout=30,
        )
        out.append(f"{base} -> {response.status_code} {response.text[:240]}")
    except Exception as exc:  # noqa: BLE001
        out.append(f"{base} -> EXC {type(exc).__name__} {str(exc)[:140]}")

with open(r"C:\Users\Omkar Ahirrao\AppData\Local\Temp\th_c.txt", "w", encoding="utf-8") as handle:
    handle.write("\n".join(out) + "\n")
print("\n".join(out))

