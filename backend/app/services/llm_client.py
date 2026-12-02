"""
Pluggable LLM client with strict offline/fallback awareness.

FindMate never requires an external LLM key to operate safely: all similarity
scoring is performed by deterministic Python functions (Sentence Transformers,
CLIP, NumPy, Pandas, RapidFuzz). When an LLM provider is configured, it can
assist with planning rationale, phrasing, and semantic checks.
"""
import json
import re
from typing import Any, Dict

from app.config import settings


def is_llm_configured() -> bool:
    provider = (settings.llm_provider or "none").lower().strip()
    if provider == "gemini":
        return bool(settings.gemini_api_key and settings.gemini_api_key != "your_gemini_key_here")
    if provider == "openai":
        return bool(settings.openai_api_key and settings.openai_api_key != "your_openai_key_here")
    if provider == "openrouter":
        return bool(settings.open_router_api_key)
    if provider == "ollama":
        return True
    return False


def _strip_fences(text: str) -> str:
    return re.sub(r"^```(json)?|```$", "", text.strip(), flags=re.MULTILINE).strip()


def generate_text(system_prompt: str, user_prompt: str) -> str:
    provider = (settings.llm_provider or "none").lower().strip()
    if not is_llm_configured():
        raise RuntimeError("No external LLM provider configured")

    if provider == "gemini":
        import google.generativeai as genai

        genai.configure(api_key=settings.gemini_api_key)
        model = genai.GenerativeModel(
            "models/gemini-2.0-flash",
            system_instruction=system_prompt,
        )
        response = model.generate_content(user_prompt)
        return response.text

    if provider == "ollama":
        import ollama

        client = ollama.Client(host="http://127.0.0.1:11434")
        response = client.chat(
            model="gemma4:12b",
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
        )
        return response["message"]["content"]

    if provider == "openrouter":
        from openai import OpenAI

        client = OpenAI(
            api_key=settings.open_router_api_key,
            base_url="https://openrouter.ai/api/v1",
            timeout=settings.tool_timeout_seconds,
        )
        response = client.chat.completions.create(
            model="openai/gpt-oss-20b:free",
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
        )
        return response.choices[0].message.content

    if provider == "openai":
        from openai import OpenAI

        client = OpenAI(
            api_key=settings.openai_api_key,
            timeout=settings.tool_timeout_seconds,
        )
        response = client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
        )
        return response.choices[0].message.content

    raise RuntimeError(f"Unsupported LLM provider: {provider}")


def generate_json(system_prompt: str, user_prompt: str) -> Dict[str, Any]:
    raw = generate_text(system_prompt, user_prompt)
    cleaned = _strip_fences(raw)
    try:
        return json.loads(cleaned)
    except json.JSONDecodeError:
        match = re.search(r"(\{.*\}|\[.*\])", cleaned, re.DOTALL)
        if match:
            return json.loads(match.group(1))
        raise
