#!/usr/bin/env python3
from __future__ import annotations

import argparse
import concurrent.futures
import dataclasses
import datetime as _dt
import hashlib
import http.server
import io
import json
import os
import pathlib
import queue
import shutil
import socketserver
import sys
import tempfile
import threading
import time
import traceback
import mimetypes
import urllib.error
import urllib.parse
import urllib.request
import uuid
import webbrowser
import zipfile
import xml.etree.ElementTree as ET
from typing import Any, Callable, Iterable


APP_NAME = "Jarvis-translation"
BASE_DIR = pathlib.Path(__file__).resolve().parent
CONFIG_PATH = BASE_DIR / "config.local.json"
CONFIG_EXAMPLE_PATH = BASE_DIR / "config.example.json"
GLOSSARY_DIR = BASE_DIR / "glossaries"
DEFAULT_GLOSSARY_PATH = GLOSSARY_DIR / "default_terms.json"
JOBS_DIR = BASE_DIR / "jobs"
WEB_DIR = BASE_DIR / "web"
UPLOADS_DIR = JOBS_DIR / "uploads"

TEXT_EXTENSIONS = {
    ".txt",
    ".md",
    ".markdown",
    ".rpy",
    ".json",
    ".jsonl",
    ".csv",
    ".tsv",
    ".srt",
    ".vtt",
    ".ass",
    ".ssa",
    ".html",
    ".htm",
    ".xml",
    ".xhtml",
    ".yml",
    ".yaml",
    ".ini",
    ".po",
    ".pot",
}
ARCHIVE_EXTENSIONS = {".epub"}
DOCX_EXTENSIONS = {".docx"}
PDF_EXTENSIONS = {".pdf"}
TRANSLATABLE_EXTENSIONS = TEXT_EXTENSIONS | ARCHIVE_EXTENSIONS | DOCX_EXTENSIONS | PDF_EXTENSIONS

LANGUAGE_LABELS = {
    "auto": "auto-detect",
    "en": "English",
    "tr": "Turkish",
    "english": "English",
    "turkish": "Turkish",
    "ingilizce": "English",
    "turkce": "Turkish",
    "türkçe": "Turkish",
}


DEFAULT_GLOSSARY = {
    "version": 1,
    "description": "Jarvis-translation default EN/TR glossary. Add your own terms here or pass --glossary.",
    "terms": [
        {"en": "Witch Factor", "tr": "Cadı Faktörü", "note": "Re:Zero term"},
        {"en": "Authority", "tr": "Yetki", "note": "Power title; keep capitalization if used as a named ability"},
        {"en": "Divine Protection", "tr": "İlahi Koruma", "note": "Re:Zero term"},
        {"en": "Royal Selection", "tr": "Kraliyet Seçimi", "note": "Re:Zero term"},
        {"en": "Dragon Kingdom of Lugunica", "tr": "Lugunica Ejderha Krallığı", "note": "Re:Zero term"},
        {"en": "Return by Death", "tr": "Ölümden Dönüş", "note": "Re:Zero term"},
        {"en": "Gospel", "tr": "İncil", "note": "Re:Zero term"},
        {"en": "Witch Cult", "tr": "Cadı Tarikatı", "note": "Re:Zero term"},
        {"en": "Sin Archbishop", "tr": "Günah Başpiskoposu", "note": "Re:Zero term"},
        {"en": "Half-elf", "tr": "Yarı elf", "note": "Fantasy term"},
        {"en": "spirit", "tr": "ruh", "note": "Fantasy term"},
        {"en": "mana", "tr": "mana", "note": "Keep as mana"},
        {"en": "miasma", "tr": "miasma", "note": "Keep if used as established term"},
        {"en": "checkpoint", "tr": "kayıt noktası", "note": "Game/localization term"},
        {"en": "save file", "tr": "kayıt dosyası", "note": "Game/localization term"},
        {"en": "quest", "tr": "görev", "note": "Game/localization term"},
        {"en": "chapter", "tr": "bölüm", "note": "Novel/project term"},
        {"en": "route", "tr": "rota", "note": "VN/game term"},
        {"en": "scene", "tr": "sahne", "note": "Script term"},
        {"en": "line", "tr": "satır", "note": "Script term"},
        {"en": "placeholder", "tr": "yer tutucu", "note": "Do not translate actual placeholders"},
        {"en": "tag", "tr": "etiket", "note": "Do not translate actual tags"},
        {"en": "Subaru", "tr": "Subaru", "note": "Name; preserve"},
        {"en": "Emilia", "tr": "Emilia", "note": "Name; preserve"},
        {"en": "Rem", "tr": "Rem", "note": "Name; preserve"},
        {"en": "Ram", "tr": "Ram", "note": "Name; preserve"},
        {"en": "Beatrice", "tr": "Beatrice", "note": "Name; preserve"},
        {"en": "Roswaal", "tr": "Roswaal", "note": "Name; preserve"},
        {"en": "Puck", "tr": "Puck", "note": "Name; preserve"},
        {"en": "Echidna", "tr": "Echidna", "note": "Name; preserve"},
        {"en": "Satella", "tr": "Satella", "note": "Name; preserve"},
        {"en": "Reinhard", "tr": "Reinhard", "note": "Name; preserve"},
        {"en": "Crusch", "tr": "Crusch", "note": "Name; preserve"},
        {"en": "Anastasia", "tr": "Anastasia", "note": "Name; preserve"},
        {"en": "Priscilla", "tr": "Priscilla", "note": "Name; preserve"},
        {"en": "Felt", "tr": "Felt", "note": "Name; preserve"},
    ],
}


def default_config() -> dict[str, Any]:
    return {
        "version": 1,
        "providers": [
            {
                "id": "openai",
                "display_name": "ChatGPT / OpenAI",
                "kind": "openai",
                "enabled": False,
                "api_key": "",
                "api_key_env": "OPENAI_API_KEY",
                "model": "gpt-4.1-mini",
                "base_url": "https://api.openai.com/v1/chat/completions",
                "priority": 1,
            },
            {
                "id": "deepseek",
                "display_name": "DeepSeek",
                "kind": "openai_compatible",
                "enabled": False,
                "api_key": "",
                "api_key_env": "DEEPSEEK_API_KEY",
                "model": "deepseek-chat",
                "base_url": "https://api.deepseek.com/chat/completions",
                "priority": 2,
            },
            {
                "id": "gemini",
                "display_name": "Gemini",
                "kind": "gemini",
                "enabled": False,
                "api_key": "",
                "api_key_env": "GEMINI_API_KEY",
                "model": "gemini-1.5-flash",
                "base_url": "https://generativelanguage.googleapis.com/v1beta",
                "priority": 3,
            },
            {
                "id": "custom",
                "display_name": "Custom OpenAI-compatible",
                "kind": "openai_compatible",
                "enabled": False,
                "api_key": "",
                "api_key_env": "",
                "model": "",
                "base_url": "http://127.0.0.1:11434/v1/chat/completions",
                "priority": 4,
            },
            {
                "id": "openrouter",
                "display_name": "OpenRouter",
                "kind": "openai_compatible",
                "enabled": False,
                "api_key": "",
                "api_key_env": "OPENROUTER_API_KEY",
                "model": "openai/gpt-4.1-mini",
                "base_url": "https://openrouter.ai/api/v1/chat/completions",
                "priority": 5,
            },
            {
                "id": "mistral",
                "display_name": "Mistral",
                "kind": "openai_compatible",
                "enabled": False,
                "api_key": "",
                "api_key_env": "MISTRAL_API_KEY",
                "model": "mistral-small-latest",
                "base_url": "https://api.mistral.ai/v1/chat/completions",
                "priority": 6,
            },
            {
                "id": "groq",
                "display_name": "Groq",
                "kind": "openai_compatible",
                "enabled": False,
                "api_key": "",
                "api_key_env": "GROQ_API_KEY",
                "model": "llama-3.3-70b-versatile",
                "base_url": "https://api.groq.com/openai/v1/chat/completions",
                "priority": 7,
            },
            {
                "id": "together",
                "display_name": "Together AI",
                "kind": "openai_compatible",
                "enabled": False,
                "api_key": "",
                "api_key_env": "TOGETHER_API_KEY",
                "model": "meta-llama/Llama-3.3-70B-Instruct-Turbo",
                "base_url": "https://api.together.xyz/v1/chat/completions",
                "priority": 8,
            },
            {
                "id": "xai",
                "display_name": "xAI",
                "kind": "openai_compatible",
                "enabled": False,
                "api_key": "",
                "api_key_env": "XAI_API_KEY",
                "model": "grok-3-mini",
                "base_url": "https://api.x.ai/v1/chat/completions",
                "priority": 9,
            },
        ],
        "translation": {
            "source_lang": "auto",
            "target_lang": "tr",
            "mode": "hybrid",
            "chunk_chars": 9000,
            "timeout_seconds": 180,
            "max_retries": 3,
            "temperature": 0.1,
            "copy_unsupported_in_directories": True,
            "glossary_path": str(DEFAULT_GLOSSARY_PATH),
        },
        "server": {"host": "127.0.0.1", "port": 8765},
    }


def now_iso() -> str:
    return _dt.datetime.now().isoformat(timespec="seconds")


def ensure_default_files() -> None:
    GLOSSARY_DIR.mkdir(parents=True, exist_ok=True)
    JOBS_DIR.mkdir(parents=True, exist_ok=True)
    UPLOADS_DIR.mkdir(parents=True, exist_ok=True)
    WEB_DIR.mkdir(parents=True, exist_ok=True)
    if not DEFAULT_GLOSSARY_PATH.exists():
        DEFAULT_GLOSSARY_PATH.write_text(json.dumps(DEFAULT_GLOSSARY, ensure_ascii=False, indent=2), encoding="utf-8")
    if not CONFIG_EXAMPLE_PATH.exists():
        example = default_config()
        CONFIG_EXAMPLE_PATH.write_text(json.dumps(example, ensure_ascii=False, indent=2), encoding="utf-8")
    if not CONFIG_PATH.exists():
        CONFIG_PATH.write_text(json.dumps(default_config(), ensure_ascii=False, indent=2), encoding="utf-8")


def deep_merge(base: dict[str, Any], incoming: dict[str, Any]) -> dict[str, Any]:
    result = dict(base)
    for key, value in incoming.items():
        if isinstance(value, dict) and isinstance(result.get(key), dict):
            result[key] = deep_merge(result[key], value)
        else:
            result[key] = value
    return result


def load_config(path: pathlib.Path = CONFIG_PATH) -> dict[str, Any]:
    ensure_default_files()
    base = default_config()
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        data = {}
    except json.JSONDecodeError as exc:
        raise RuntimeError(f"Config JSON bozuk: {path} ({exc})") from exc

    merged = deep_merge(base, data)
    default_providers = {p["id"]: p for p in base["providers"]}
    incoming_providers = {p.get("id"): p for p in data.get("providers", []) if p.get("id")}
    providers: list[dict[str, Any]] = []
    for pid, provider in default_providers.items():
        providers.append(deep_merge(provider, incoming_providers.get(pid, {})))
    for pid, provider in incoming_providers.items():
        if pid not in default_providers:
            providers.append(provider)
    merged["providers"] = sorted(providers, key=lambda item: item.get("priority", 999))
    return merged


def save_config(config: dict[str, Any], path: pathlib.Path = CONFIG_PATH) -> None:
    ensure_default_files()
    path.write_text(json.dumps(config, ensure_ascii=False, indent=2), encoding="utf-8")


@dataclasses.dataclass
class ProviderConfig:
    id: str
    display_name: str
    kind: str
    enabled: bool
    api_key: str
    api_key_env: str
    model: str
    base_url: str
    priority: int = 999

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "ProviderConfig":
        api_key = str(data.get("api_key") or "")
        env_name = str(data.get("api_key_env") or "")
        if not api_key and env_name:
            api_key = os.environ.get(env_name, "")
        return cls(
            id=str(data.get("id") or data.get("display_name") or "provider"),
            display_name=str(data.get("display_name") or data.get("id") or "Provider"),
            kind=str(data.get("kind") or "openai_compatible"),
            enabled=bool(data.get("enabled")),
            api_key=api_key,
            api_key_env=env_name,
            model=str(data.get("model") or ""),
            base_url=str(data.get("base_url") or ""),
            priority=int(data.get("priority") or 999),
        )


def active_providers(config: dict[str, Any]) -> list[ProviderConfig]:
    providers = [ProviderConfig.from_dict(item) for item in config.get("providers", [])]
    providers = [p for p in providers if p.enabled and (p.api_key or p.kind == "openai_compatible")]
    providers.sort(key=lambda item: item.priority)
    return providers


def language_name(code: str) -> str:
    return LANGUAGE_LABELS.get((code or "").strip().lower(), code or "auto-detect")


def load_glossary(path: str | pathlib.Path | None) -> list[dict[str, str]]:
    if not path:
        path = DEFAULT_GLOSSARY_PATH
    glossary_path = pathlib.Path(path)
    if not glossary_path.exists():
        return []
    data = json.loads(glossary_path.read_text(encoding="utf-8"))
    terms = data.get("terms", data if isinstance(data, list) else [])
    clean_terms: list[dict[str, str]] = []
    for term in terms:
        if not isinstance(term, dict):
            continue
        en = str(term.get("en") or term.get("source") or "").strip()
        tr = str(term.get("tr") or term.get("target") or "").strip()
        note = str(term.get("note") or "").strip()
        if en or tr:
            clean_terms.append({"en": en, "tr": tr, "note": note})
    return clean_terms


def render_glossary(terms: list[dict[str, str]], source_lang: str, target_lang: str, limit: int = 80) -> str:
    if not terms:
        return "No glossary entries were provided."
    source = language_name(source_lang).lower()
    target = language_name(target_lang).lower()
    reverse = source.startswith("turkish") or target.startswith("english")
    lines = []
    for term in terms[:limit]:
        left = term.get("tr" if reverse else "en", "")
        right = term.get("en" if reverse else "tr", "")
        note = term.get("note", "")
        if not left or not right:
            continue
        suffix = f" ({note})" if note else ""
        lines.append(f"- {left} => {right}{suffix}")
    return "\n".join(lines) if lines else "No glossary entries matched this direction."


def format_bytes(size: int | float) -> str:
    units = ["B", "KB", "MB", "GB", "TB"]
    value = float(size)
    for unit in units:
        if value < 1024 or unit == units[-1]:
            if unit == "B":
                return f"{int(value)} {unit}"
            return f"{value:.1f} {unit}"
        value /= 1024
    return f"{value:.1f} TB"


def format_duration(seconds: float | None) -> str:
    if seconds is None or seconds < 0 or seconds == float("inf"):
        return "hesaplanıyor"
    seconds = int(seconds)
    hours, rem = divmod(seconds, 3600)
    minutes, secs = divmod(rem, 60)
    if hours:
        return f"{hours}s {minutes}dk {secs}sn"
    if minutes:
        return f"{minutes}dk {secs}sn"
    return f"{secs}sn"


def detect_text_encoding(path: pathlib.Path) -> str:
    sample = path.read_bytes()[:8192]
    if sample.startswith(b"\xef\xbb\xbf"):
        return "utf-8-sig"
    if sample.startswith(b"\xff\xfe") or sample.startswith(b"\xfe\xff"):
        return "utf-16"
    for encoding in ("utf-8", "cp1254", "latin-1"):
        try:
            sample.decode(encoding)
            return encoding
        except UnicodeDecodeError:
            continue
    return "utf-8"


def looks_binary(path: pathlib.Path) -> bool:
    try:
        sample = path.read_bytes()[:4096]
    except OSError:
        return True
    if not sample:
        return False
    if b"\x00" in sample:
        return True
    control = sum(1 for b in sample if b < 9 or (13 < b < 32))
    return control / max(1, len(sample)) > 0.25


def split_long_text(text: str, max_chars: int) -> Iterable[str]:
    start = 0
    while start < len(text):
        end = min(len(text), start + max_chars)
        if end < len(text):
            break_at = max(text.rfind("\n", start, end), text.rfind(". ", start, end), text.rfind(" ", start, end))
            if break_at > start + max_chars // 2:
                end = break_at + 1
        yield text[start:end]
        start = end


def chunk_text_stream(reader: io.TextIOBase, max_chars: int) -> Iterable[str]:
    buffer: list[str] = []
    current_chars = 0
    for line in reader:
        if len(line) > max_chars:
            if buffer:
                yield "".join(buffer)
                buffer.clear()
                current_chars = 0
            yield from split_long_text(line, max_chars)
            continue
        buffer.append(line)
        current_chars += len(line)
        if current_chars >= max_chars and (line.endswith("\n") or line.endswith("\r\n")):
            yield "".join(buffer)
            buffer.clear()
            current_chars = 0
    if buffer:
        yield "".join(buffer)


def chunk_text(text: str, max_chars: int) -> Iterable[str]:
    stream = io.StringIO(text)
    yield from chunk_text_stream(stream, max_chars)


def clean_model_output(text: str) -> str:
    value = text.strip()
    if value.startswith("```"):
        lines = value.splitlines()
        if lines and lines[0].startswith("```"):
            lines = lines[1:]
        if lines and lines[-1].startswith("```"):
            lines = lines[:-1]
        value = "\n".join(lines).strip()
    for prefix in ("Translation:", "Çeviri:", "Final:", "Sonuç:"):
        if value.lower().startswith(prefix.lower()):
            value = value[len(prefix) :].lstrip()
    return value


def build_translation_messages(
    text: str,
    source_lang: str,
    target_lang: str,
    glossary_text: str,
    file_hint: str = "",
) -> list[dict[str, str]]:
    source = language_name(source_lang)
    target = language_name(target_lang)
    system = f"""You are Jarvis-translation, a strict professional translation engine.
Translate from {source} to {target}. Return only the translated file content.

Quality rules:
- Preserve the original line order, blank lines, Markdown, HTML/XML tags, JSON/YAML keys, Ren'Py labels, variables, placeholders, escape sequences, code blocks, timecodes, and speaker names.
- Translate natural-language prose and dialogue only. Do not translate file paths, IDs, commands, placeholders like {{name}}, %s, $variable, [tag], <tag>, or Python/Ren'Py code.
- Use natural Turkish when target is Turkish and natural English when target is English. Avoid stiff literal wording.
- Keep names consistent. Follow the glossary exactly unless it would break grammar.
- Do not summarize, censor, add notes, or explain your answer.

Glossary:
{glossary_text}
"""
    user = f"""File hint: {file_hint or "plain text"}

Translate this chunk:
<JARVIS_TRANSLATION_CHUNK>
{text}
</JARVIS_TRANSLATION_CHUNK>"""
    return [{"role": "system", "content": system}, {"role": "user", "content": user}]


def build_proofread_messages(
    original: str,
    translated: str,
    source_lang: str,
    target_lang: str,
    glossary_text: str,
    file_hint: str = "",
) -> list[dict[str, str]]:
    source = language_name(source_lang)
    target = language_name(target_lang)
    system = f"""You are Jarvis-translation proofreader.
Compare the {source} source with the {target} translation and return a corrected final translation only.

Proofread rules:
- Fix mistranslations, missing lines, unnatural wording, broken grammar, inconsistent glossary usage, and formatting drift.
- Preserve line count and structure as much as possible.
- Preserve tags, variables, commands, code, placeholders, speaker labels, and timecodes.
- Do not add comments or explanations.

Glossary:
{glossary_text}
"""
    user = f"""File hint: {file_hint or "plain text"}

SOURCE:
<SOURCE_CHUNK>
{original}
</SOURCE_CHUNK>

TRANSLATION TO FIX:
<TRANSLATION_CHUNK>
{translated}
</TRANSLATION_CHUNK>"""
    return [{"role": "system", "content": system}, {"role": "user", "content": user}]


def build_synthesis_messages(
    original: str,
    candidates: list[tuple[str, str]],
    source_lang: str,
    target_lang: str,
    glossary_text: str,
    file_hint: str = "",
) -> list[dict[str, str]]:
    source = language_name(source_lang)
    target = language_name(target_lang)
    rendered_candidates = []
    for name, text in candidates:
        rendered_candidates.append(f"### Candidate from {name}\n{text}")
    system = f"""You are Jarvis-translation final editor.
You will receive one {source} source chunk and multiple {target} translation candidates.
Return one final best translation only.

Final-edit rules:
- Choose the most accurate meaning from all candidates.
- Fix grammar, tone, missing lines, and glossary mistakes.
- Preserve original formatting, tags, variables, code, placeholders, speaker labels, and timecodes.
- Do not include comments, ratings, or explanations.

Glossary:
{glossary_text}
"""
    user = f"""File hint: {file_hint or "plain text"}

SOURCE:
<SOURCE_CHUNK>
{original}
</SOURCE_CHUNK>

CANDIDATES:
{chr(10).join(rendered_candidates)}
"""
    return [{"role": "system", "content": system}, {"role": "user", "content": user}]


class ProviderClient:
    def __init__(self, timeout_seconds: int, max_retries: int, temperature: float, log: Callable[[str], None] | None = None):
        self.timeout_seconds = timeout_seconds
        self.max_retries = max_retries
        self.temperature = temperature
        self.log = log or (lambda _msg: None)

    def chat(self, provider: ProviderConfig, messages: list[dict[str, str]]) -> str:
        last_error: Exception | None = None
        for attempt in range(1, self.max_retries + 1):
            try:
                if provider.kind == "gemini":
                    return self._chat_gemini(provider, messages)
                return self._chat_openai_compatible(provider, messages)
            except Exception as exc:  # noqa: BLE001 - user needs robust retries across providers
                last_error = exc
                if attempt < self.max_retries:
                    sleep_time = min(12, 2 ** attempt)
                    self.log(f"{provider.display_name} hata verdi, tekrar deneniyor ({attempt}/{self.max_retries}): {exc}")
                    time.sleep(sleep_time)
        raise RuntimeError(f"{provider.display_name} cevap veremedi: {last_error}") from last_error

    def _chat_openai_compatible(self, provider: ProviderConfig, messages: list[dict[str, str]]) -> str:
        if not provider.base_url:
            raise RuntimeError(f"{provider.display_name} base_url boş")
        if not provider.model:
            raise RuntimeError(f"{provider.display_name} model boş")
        url = normalize_openai_chat_url(provider.base_url)
        payload = {
            "model": provider.model,
            "messages": messages,
            "temperature": self.temperature,
        }
        headers = {"Content-Type": "application/json"}
        if provider.api_key:
            headers["Authorization"] = f"Bearer {provider.api_key}"
        data = self._post_json(url, payload, headers)
        try:
            text = data["choices"][0]["message"]["content"]
        except (KeyError, IndexError, TypeError) as exc:
            raise RuntimeError(f"{provider.display_name} beklenmeyen yanıt: {short_json(data)}") from exc
        return clean_model_output(str(text))

    def _chat_gemini(self, provider: ProviderConfig, messages: list[dict[str, str]]) -> str:
        if not provider.api_key:
            raise RuntimeError(f"{provider.display_name} API anahtarı boş")
        if not provider.model:
            raise RuntimeError(f"{provider.display_name} model boş")
        base_url = provider.base_url or "https://generativelanguage.googleapis.com/v1beta"
        if "{model}" in base_url:
            url = base_url.format(model=provider.model)
            joiner = "&" if "?" in url else "?"
            url = f"{url}{joiner}key={provider.api_key}"
        else:
            url = f"{base_url.rstrip('/')}/models/{provider.model}:generateContent?key={provider.api_key}"
        prompt = "\n\n".join(f"{m['role'].upper()}:\n{m['content']}" for m in messages)
        payload = {
            "contents": [{"role": "user", "parts": [{"text": prompt}]}],
            "generationConfig": {"temperature": self.temperature},
        }
        data = self._post_json(url, payload, {"Content-Type": "application/json"})
        try:
            parts = data["candidates"][0]["content"]["parts"]
            text = "".join(str(part.get("text", "")) for part in parts)
        except (KeyError, IndexError, TypeError) as exc:
            raise RuntimeError(f"{provider.display_name} beklenmeyen yanıt: {short_json(data)}") from exc
        return clean_model_output(text)

    def _post_json(self, url: str, payload: dict[str, Any], headers: dict[str, str]) -> dict[str, Any]:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        request = urllib.request.Request(url, data=body, headers=headers, method="POST")
        try:
            with urllib.request.urlopen(request, timeout=self.timeout_seconds) as response:
                response_body = response.read()
        except urllib.error.HTTPError as exc:
            detail = exc.read().decode("utf-8", errors="replace")
            raise RuntimeError(f"HTTP {exc.code}: {detail[:800]}") from exc
        except urllib.error.URLError as exc:
            raise RuntimeError(str(exc)) from exc
        return json.loads(response_body.decode("utf-8"))


def normalize_openai_chat_url(base_url: str) -> str:
    url = base_url.rstrip("/")
    if url.endswith("/chat/completions"):
        return url
    if url.endswith("/v1"):
        return f"{url}/chat/completions"
    return url


def short_json(data: Any, limit: int = 600) -> str:
    try:
        text = json.dumps(data, ensure_ascii=False)
    except TypeError:
        text = repr(data)
    return text[:limit]


@dataclasses.dataclass
class ProgressSnapshot:
    processed: int
    total: int
    message: str
    chunk_index: int
    elapsed: float
    eta: float | None

    @property
    def percent(self) -> float:
        if self.total <= 0:
            return 0.0
        return max(0.0, min(100.0, (self.processed / self.total) * 100))

    @property
    def speed(self) -> float:
        if self.elapsed <= 0:
            return 0.0
        return self.processed / self.elapsed


class ProgressTracker:
    def __init__(self, total: int, callback: Callable[[ProgressSnapshot], None] | None = None):
        self.total = max(0, int(total))
        self.callback = callback
        self.start = time.monotonic()
        self.processed = 0
        self.chunk_index = 0

    def emit(self, processed: int | None = None, message: str = "", chunk_index: int | None = None) -> None:
        if processed is not None:
            self.processed = max(self.processed, int(processed))
        if chunk_index is not None:
            self.chunk_index = chunk_index
        elapsed = max(0.001, time.monotonic() - self.start)
        eta = None
        if self.total > 0 and self.processed > 0:
            rate = self.processed / elapsed
            if rate > 0:
                eta = max(0.0, (self.total - self.processed) / rate)
        snapshot = ProgressSnapshot(
            processed=self.processed,
            total=self.total,
            message=message,
            chunk_index=self.chunk_index,
            elapsed=elapsed,
            eta=eta,
        )
        if self.callback:
            self.callback(snapshot)


class TranslationEngine:
    def __init__(
        self,
        config: dict[str, Any],
        log: Callable[[str], None] | None = None,
        progress: Callable[[ProgressSnapshot], None] | None = None,
        cancel_event: threading.Event | None = None,
        dry_run: bool = False,
        translator_provider_ids: list[str] | None = None,
        proofreader_provider_ids: list[str] | None = None,
    ):
        self.config = config
        self.translation_config = config.get("translation", {})
        self.log = log or (lambda _msg: None)
        self.progress_callback = progress
        self.cancel_event = cancel_event or threading.Event()
        self.dry_run = dry_run
        self.providers = active_providers(config)
        self.translator_providers = self._select_providers(translator_provider_ids) or self.providers[:1]
        self.proofreader_providers = self._select_providers(proofreader_provider_ids)
        if not self.proofreader_providers and len(self.providers) > 1:
            translator_ids = {provider.id for provider in self.translator_providers}
            self.proofreader_providers = [provider for provider in self.providers if provider.id not in translator_ids]
        self.glossary_terms = load_glossary(self.translation_config.get("glossary_path"))
        self.client = ProviderClient(
            timeout_seconds=int(self.translation_config.get("timeout_seconds", 180)),
            max_retries=int(self.translation_config.get("max_retries", 3)),
            temperature=float(self.translation_config.get("temperature", 0.1)),
            log=self.log,
        )

    def _select_providers(self, provider_ids: list[str] | None) -> list[ProviderConfig]:
        if not provider_ids:
            return []
        wanted = {str(pid) for pid in provider_ids if str(pid).strip()}
        return [provider for provider in self.providers if provider.id in wanted]

    def check_cancelled(self) -> None:
        if self.cancel_event.is_set():
            raise RuntimeError("İş kullanıcı tarafından durduruldu.")

    def translate_text(
        self,
        text: str,
        source_lang: str = "auto",
        target_lang: str = "tr",
        mode: str = "hybrid",
        file_hint: str = "",
    ) -> str:
        self.check_cancelled()
        if self.dry_run:
            return text
        if not self.providers:
            raise RuntimeError("Aktif API sağlayıcısı yok. Ayarlardan en az bir API anahtarı girip sağlayıcıyı etkinleştir.")
        if not self.translator_providers:
            raise RuntimeError("Çeviri için seçilmiş aktif AI yok.")
        glossary_text = render_glossary(self.glossary_terms, source_lang, target_lang)
        mode = (mode or "hybrid").lower()
        if mode == "fast":
            return self._provider_translate(self.translator_providers[0], text, source_lang, target_lang, glossary_text, file_hint)
        if mode == "proofread":
            return self._translate_then_proofread(text, source_lang, target_lang, glossary_text, file_hint)
        if mode in {"parallel", "consensus"}:
            return self._parallel_translate(text, source_lang, target_lang, glossary_text, file_hint, proofread=False)
        return self._parallel_translate(text, source_lang, target_lang, glossary_text, file_hint, proofread=True)

    def _provider_translate(
        self,
        provider: ProviderConfig,
        text: str,
        source_lang: str,
        target_lang: str,
        glossary_text: str,
        file_hint: str,
    ) -> str:
        self.log(f"{provider.display_name}: çeviri başladı")
        messages = build_translation_messages(text, source_lang, target_lang, glossary_text, file_hint)
        translated = self.client.chat(provider, messages)
        self.log(f"{provider.display_name}: çeviri tamam")
        return translated

    def _provider_proofread(
        self,
        provider: ProviderConfig,
        original: str,
        translated: str,
        source_lang: str,
        target_lang: str,
        glossary_text: str,
        file_hint: str,
    ) -> str:
        self.log(f"{provider.display_name}: proofread başladı")
        messages = build_proofread_messages(original, translated, source_lang, target_lang, glossary_text, file_hint)
        corrected = self.client.chat(provider, messages)
        self.log(f"{provider.display_name}: proofread tamam")
        return corrected

    def _translate_then_proofread(
        self,
        text: str,
        source_lang: str,
        target_lang: str,
        glossary_text: str,
        file_hint: str,
    ) -> str:
        primary = self.translator_providers[0]
        translated = self._provider_translate(primary, text, source_lang, target_lang, glossary_text, file_hint)
        proofreaders = self.proofreader_providers or [primary]
        for provider in proofreaders:
            self.check_cancelled()
            translated = self._provider_proofread(provider, text, translated, source_lang, target_lang, glossary_text, file_hint)
        return translated

    def _parallel_translate(
        self,
        text: str,
        source_lang: str,
        target_lang: str,
        glossary_text: str,
        file_hint: str,
        proofread: bool,
    ) -> str:
        candidates: list[tuple[str, str]] = []
        errors: list[str] = []
        translators = self.translator_providers or self.providers[:1]
        with concurrent.futures.ThreadPoolExecutor(max_workers=max(1, len(translators))) as executor:
            futures = {
                executor.submit(
                    self._provider_translate,
                    provider,
                    text,
                    source_lang,
                    target_lang,
                    glossary_text,
                    file_hint,
                ): provider
                for provider in translators
            }
            for future in concurrent.futures.as_completed(futures):
                provider = futures[future]
                self.check_cancelled()
                try:
                    candidates.append((provider.display_name, future.result()))
                except Exception as exc:  # noqa: BLE001 - keep other providers alive
                    errors.append(f"{provider.display_name}: {exc}")
                    self.log(f"{provider.display_name} başarısız: {exc}")
        if not candidates:
            raise RuntimeError("Tüm sağlayıcılar başarısız oldu: " + " | ".join(errors))
        if len(candidates) == 1:
            final_text = candidates[0][1]
        else:
            primary = self.proofreader_providers[0] if self.proofreader_providers else translators[0]
            self.log(f"{primary.display_name}: aday çevirileri birleştiriyor")
            messages = build_synthesis_messages(text, candidates, source_lang, target_lang, glossary_text, file_hint)
            final_text = self.client.chat(primary, messages)
        if proofread:
            for proofreader in self.proofreader_providers:
                self.check_cancelled()
                final_text = self._provider_proofread(proofreader, text, final_text, source_lang, target_lang, glossary_text, file_hint)
        return final_text

    def translate_path(
        self,
        input_path: pathlib.Path,
        output_path: pathlib.Path,
        source_lang: str,
        target_lang: str,
        mode: str,
        chunk_chars: int,
    ) -> pathlib.Path:
        input_path = input_path.resolve()
        output_path = output_path.resolve()
        if input_path.is_dir():
            return self.translate_directory(input_path, output_path, source_lang, target_lang, mode, chunk_chars)
        suffix = input_path.suffix.lower()
        if suffix in ARCHIVE_EXTENSIONS:
            return self.translate_epub(input_path, output_path, source_lang, target_lang, mode, chunk_chars)
        if suffix in DOCX_EXTENSIONS:
            return self.translate_docx(input_path, output_path, source_lang, target_lang, mode, chunk_chars)
        if suffix in PDF_EXTENSIONS:
            return self.translate_pdf(input_path, output_path, source_lang, target_lang, mode, chunk_chars)
        return self.translate_text_file(input_path, output_path, source_lang, target_lang, mode, chunk_chars)

    def translate_directory(
        self,
        input_dir: pathlib.Path,
        output_dir: pathlib.Path,
        source_lang: str,
        target_lang: str,
        mode: str,
        chunk_chars: int,
    ) -> pathlib.Path:
        output_dir.mkdir(parents=True, exist_ok=True)
        files = [path for path in input_dir.rglob("*") if path.is_file()]
        total = sum(path.stat().st_size for path in files)
        tracker = ProgressTracker(total, self.progress_callback)
        processed_before = 0
        for path in files:
            self.check_cancelled()
            rel = path.relative_to(input_dir)
            out = output_dir / rel
            out.parent.mkdir(parents=True, exist_ok=True)
            if self.is_translatable_file(path):
                self.log(f"Dosya çevriliyor: {rel}")
                sub_progress = lambda snap, base=processed_before: tracker.emit(base + snap.processed, snap.message, snap.chunk_index)
                previous_callback = self.progress_callback
                self.progress_callback = sub_progress
                try:
                    self.translate_path(path, out, source_lang, target_lang, mode, chunk_chars)
                finally:
                    self.progress_callback = previous_callback
            else:
                if self.translation_config.get("copy_unsupported_in_directories", True):
                    shutil.copy2(path, out)
                    self.log(f"Desteklenmeyen dosya kopyalandı: {rel}")
                else:
                    self.log(f"Desteklenmeyen dosya atlandı: {rel}")
            processed_before += path.stat().st_size
            tracker.emit(processed_before, f"{rel} tamam")
        return output_dir

    def is_translatable_file(self, path: pathlib.Path) -> bool:
        suffix = path.suffix.lower()
        if suffix in TRANSLATABLE_EXTENSIONS:
            return True
        return not looks_binary(path)

    def translate_text_file(
        self,
        input_path: pathlib.Path,
        output_path: pathlib.Path,
        source_lang: str,
        target_lang: str,
        mode: str,
        chunk_chars: int,
    ) -> pathlib.Path:
        if looks_binary(input_path):
            raise RuntimeError(f"Bu dosya ikili/binary görünüyor, metin olarak çevrilmedi: {input_path}")
        total = input_path.stat().st_size
        tracker = ProgressTracker(total, self.progress_callback)
        output_path.parent.mkdir(parents=True, exist_ok=True)
        encoding = detect_text_encoding(input_path)
        tmp_path = output_path.with_suffix(output_path.suffix + ".jarvis-tmp")
        self.log(f"Metin dosyası: {input_path.name} ({format_bytes(total)}, {encoding})")
        chunk_index = 0
        processed_bytes = 0
        with input_path.open("rb") as raw, tmp_path.open("w", encoding="utf-8", newline="") as writer:
            reader = io.TextIOWrapper(raw, encoding=encoding, errors="replace", newline="")
            for chunk in chunk_text_stream(reader, max(1000, int(chunk_chars))):
                self.check_cancelled()
                chunk_index += 1
                chunk_bytes = len(chunk.encode(encoding, errors="replace"))
                tracker.emit(processed_bytes, f"Parça {chunk_index} çevriliyor", chunk_index)
                translated = self.translate_text(chunk, source_lang, target_lang, mode, file_hint=input_path.name)
                writer.write(translated)
                if chunk.endswith(("\n", "\r\n")) and not translated.endswith(("\n", "\r\n")):
                    writer.write("\n")
                writer.flush()
                processed_bytes = min(total, processed_bytes + chunk_bytes)
                tracker.emit(processed_bytes, f"Parça {chunk_index} tamam", chunk_index)
        os.replace(tmp_path, output_path)
        tracker.emit(total, "Dosya tamam", chunk_index)
        self.log(f"Çıktı yazıldı: {output_path}")
        return output_path

    def translate_epub(
        self,
        input_path: pathlib.Path,
        output_path: pathlib.Path,
        source_lang: str,
        target_lang: str,
        mode: str,
        chunk_chars: int,
    ) -> pathlib.Path:
        total = input_path.stat().st_size
        tracker = ProgressTracker(total, self.progress_callback)
        output_path.parent.mkdir(parents=True, exist_ok=True)
        tmp_path = output_path.with_suffix(output_path.suffix + ".jarvis-tmp")
        self.log(f"EPUB çevriliyor: {input_path.name}")
        processed = 0
        chunk_index = 0
        with zipfile.ZipFile(input_path, "r") as zin, zipfile.ZipFile(tmp_path, "w") as zout:
            for info in zin.infolist():
                self.check_cancelled()
                data = zin.read(info.filename)
                processed += info.file_size
                suffix = pathlib.Path(info.filename).suffix.lower()
                if suffix in {".xhtml", ".html", ".htm", ".xml", ".txt"} and data.strip():
                    encoding = "utf-8"
                    try:
                        text = data.decode(encoding)
                    except UnicodeDecodeError:
                        encoding = "cp1254"
                        text = data.decode(encoding, errors="replace")
                    translated_parts = []
                    for part in chunk_text(text, max(1000, int(chunk_chars))):
                        chunk_index += 1
                        tracker.emit(processed, f"EPUB {info.filename} parça {chunk_index}", chunk_index)
                        translated_parts.append(self.translate_text(part, source_lang, target_lang, mode, file_hint=info.filename))
                    out_data = "".join(translated_parts).encode("utf-8")
                    zout.writestr(clone_zip_info(info), out_data)
                else:
                    zout.writestr(clone_zip_info(info), data)
                tracker.emit(processed, f"EPUB öğesi tamam: {info.filename}", chunk_index)
        os.replace(tmp_path, output_path)
        tracker.emit(total, "EPUB tamam", chunk_index)
        self.log(f"EPUB çıktısı yazıldı: {output_path}")
        return output_path

    def translate_docx(
        self,
        input_path: pathlib.Path,
        output_path: pathlib.Path,
        source_lang: str,
        target_lang: str,
        mode: str,
        chunk_chars: int,
    ) -> pathlib.Path:
        total = input_path.stat().st_size
        tracker = ProgressTracker(total, self.progress_callback)
        output_path.parent.mkdir(parents=True, exist_ok=True)
        tmp_path = output_path.with_suffix(output_path.suffix + ".jarvis-tmp")
        self.log(f"DOCX çevriliyor: {input_path.name}")
        processed = 0
        chunk_index = 0
        with zipfile.ZipFile(input_path, "r") as zin, zipfile.ZipFile(tmp_path, "w") as zout:
            for info in zin.infolist():
                self.check_cancelled()
                data = zin.read(info.filename)
                processed += info.file_size
                if info.filename.startswith("word/") and info.filename.endswith(".xml") and data.strip():
                    try:
                        out_data, used_chunks = self._translate_docx_xml(data, source_lang, target_lang, mode, chunk_chars, info.filename)
                        chunk_index += used_chunks
                        zout.writestr(clone_zip_info(info), out_data)
                    except Exception as exc:  # noqa: BLE001 - keep package valid
                        self.log(f"DOCX XML çevrilemedi, orijinal bırakıldı: {info.filename}: {exc}")
                        zout.writestr(clone_zip_info(info), data)
                else:
                    zout.writestr(clone_zip_info(info), data)
                tracker.emit(processed, f"DOCX öğesi tamam: {info.filename}", chunk_index)
        os.replace(tmp_path, output_path)
        tracker.emit(total, "DOCX tamam", chunk_index)
        self.log(f"DOCX çıktısı yazıldı: {output_path}")
        return output_path

    def _translate_docx_xml(
        self,
        data: bytes,
        source_lang: str,
        target_lang: str,
        mode: str,
        chunk_chars: int,
        file_hint: str,
    ) -> tuple[bytes, int]:
        ns = {"w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main"}
        ET.register_namespace("w", ns["w"])
        root = ET.fromstring(data)
        paragraphs = root.findall(".//w:p", ns)
        used_chunks = 0
        for paragraph in paragraphs:
            nodes = paragraph.findall(".//w:t", ns)
            if not nodes:
                continue
            original = "".join(node.text or "" for node in nodes)
            if not original.strip():
                continue
            used_chunks += 1
            translated = self.translate_text(original, source_lang, target_lang, mode, file_hint=file_hint)
            nodes[0].text = translated
            for node in nodes[1:]:
                node.text = ""
        return ET.tostring(root, encoding="utf-8", xml_declaration=True), used_chunks

    def translate_pdf(
        self,
        input_path: pathlib.Path,
        output_path: pathlib.Path,
        source_lang: str,
        target_lang: str,
        mode: str,
        chunk_chars: int,
    ) -> pathlib.Path:
        try:
            from pypdf import PdfReader
            from reportlab.lib.pagesizes import A4
            from reportlab.lib.units import mm
            from reportlab.pdfbase import pdfmetrics
            from reportlab.pdfbase.ttfonts import TTFont
            from reportlab.pdfgen import canvas
        except Exception as exc:  # noqa: BLE001
            raise RuntimeError("PDF desteği için pypdf ve reportlab gerekli. Bu ortamda biri eksik.") from exc

        total = input_path.stat().st_size
        tracker = ProgressTracker(total, self.progress_callback)
        output_path.parent.mkdir(parents=True, exist_ok=True)
        tmp_path = output_path.with_suffix(output_path.suffix + ".jarvis-tmp")
        reader = PdfReader(str(input_path))
        page_count = len(reader.pages)
        self.log(f"PDF çevriliyor: {input_path.name} ({page_count} sayfa)")

        font_name = "Helvetica"
        for font_path in (
            pathlib.Path("C:/Windows/Fonts/arial.ttf"),
            pathlib.Path("C:/Windows/Fonts/calibri.ttf"),
            pathlib.Path("C:/Windows/Fonts/segoeui.ttf"),
        ):
            if font_path.exists():
                try:
                    pdfmetrics.registerFont(TTFont("JarvisUnicode", str(font_path)))
                    font_name = "JarvisUnicode"
                    break
                except Exception:
                    pass

        pdf = canvas.Canvas(str(tmp_path), pagesize=A4)
        width, height = A4
        margin_x = 18 * mm
        margin_top = 18 * mm
        margin_bottom = 16 * mm
        line_height = 13
        max_width = width - (margin_x * 2)
        chunk_index = 0

        for page_number, page in enumerate(reader.pages, start=1):
            self.check_cancelled()
            text = page.extract_text() or ""
            translated_parts: list[str] = []
            if text.strip():
                for part in chunk_text(text, max(1000, int(chunk_chars))):
                    chunk_index += 1
                    processed = int(total * ((page_number - 1) / max(1, page_count)))
                    tracker.emit(processed, f"PDF sayfa {page_number}/{page_count} parça {chunk_index}", chunk_index)
                    translated_parts.append(self.translate_text(part, source_lang, target_lang, mode, file_hint=f"{input_path.name} page {page_number}"))
            else:
                translated_parts.append("[Bu PDF sayfasından seçilebilir metin çıkarılamadı.]")
            self._draw_pdf_page(
                pdf,
                "\n".join(translated_parts),
                page_number,
                page_count,
                font_name,
                width,
                height,
                margin_x,
                margin_top,
                margin_bottom,
                max_width,
                line_height,
            )
            tracker.emit(int(total * (page_number / max(1, page_count))), f"PDF sayfa {page_number}/{page_count} tamam", chunk_index)

        pdf.save()
        os.replace(tmp_path, output_path)
        tracker.emit(total, "PDF tamam", chunk_index)
        self.log(f"PDF çıktısı yazıldı: {output_path}")
        return output_path

    def _draw_pdf_page(
        self,
        pdf: Any,
        text: str,
        page_number: int,
        page_count: int,
        font_name: str,
        width: float,
        height: float,
        margin_x: float,
        margin_top: float,
        margin_bottom: float,
        max_width: float,
        line_height: int,
    ) -> None:
        pdf.setFont(font_name, 12)
        y = height - margin_top
        header = f"{APP_NAME} - sayfa {page_number}/{page_count}"
        pdf.setFont(font_name, 9)
        pdf.drawString(margin_x, height - (margin_top / 2), header)
        pdf.setFont(font_name, 12)
        y -= line_height
        for raw_line in text.splitlines() or [""]:
            for line in wrap_pdf_line(raw_line, max_width, font_name, 12):
                if y <= margin_bottom:
                    pdf.showPage()
                    pdf.setFont(font_name, 12)
                    y = height - margin_top
                pdf.drawString(margin_x, y, line)
                y -= line_height
        pdf.showPage()


def wrap_pdf_line(line: str, max_width: float, font_name: str, font_size: int) -> list[str]:
    try:
        from reportlab.pdfbase.pdfmetrics import stringWidth
    except Exception:
        stringWidth = None
    if not line:
        return [""]
    words = line.replace("\t", "    ").split(" ")
    lines: list[str] = []
    current = ""
    for word in words:
        candidate = word if not current else f"{current} {word}"
        width = stringWidth(candidate, font_name, font_size) if stringWidth else len(candidate) * font_size * 0.55
        if width <= max_width or not current:
            current = candidate
        else:
            lines.append(current)
            current = word
    if current:
        lines.append(current)
    return lines or [line]


def clone_zip_info(info: zipfile.ZipInfo) -> zipfile.ZipInfo:
    cloned = zipfile.ZipInfo(info.filename, info.date_time)
    cloned.compress_type = info.compress_type
    cloned.comment = info.comment
    cloned.extra = info.extra
    cloned.internal_attr = info.internal_attr
    cloned.external_attr = info.external_attr
    return cloned


class JobStore:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._jobs: dict[str, dict[str, Any]] = {}

    def create(self, payload: dict[str, Any]) -> str:
        job_id = str(uuid.uuid4())
        with self._lock:
            self._jobs[job_id] = {
                "id": job_id,
                "status": "queued",
                "created_at": now_iso(),
                "updated_at": now_iso(),
                "payload": payload,
                "progress": 0,
                "message": "queued",
                "output_path": payload.get("output_path"),
                "error": None,
            }
        return job_id

    def update(self, job_id: str, **fields: Any) -> None:
        with self._lock:
            if job_id in self._jobs:
                self._jobs[job_id].update(fields)
                self._jobs[job_id]["updated_at"] = now_iso()

    def get(self, job_id: str) -> dict[str, Any] | None:
        with self._lock:
            job = self._jobs.get(job_id)
            return dict(job) if job else None

    def list(self) -> list[dict[str, Any]]:
        with self._lock:
            return [dict(job) for job in self._jobs.values()]


JOB_STORE = JobStore()


class JarvisHTTPServer(socketserver.ThreadingMixIn, http.server.HTTPServer):
    daemon_threads = True

    def __init__(self, server_address: tuple[str, int], request_handler: type[http.server.BaseHTTPRequestHandler], config: dict[str, Any]):
        super().__init__(server_address, request_handler)
        self.config = config


class JarvisRequestHandler(http.server.BaseHTTPRequestHandler):
    server: JarvisHTTPServer

    def end_headers(self) -> None:
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        super().end_headers()

    def do_OPTIONS(self) -> None:  # noqa: N802
        self.send_response(204)
        self.end_headers()

    def do_GET(self) -> None:  # noqa: N802
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path
        if path in {"/", "/index.html"}:
            self.serve_static(WEB_DIR / "index.html")
            return
        if path in {"/app.js", "/styles.css"}:
            self.serve_static(WEB_DIR / path.lstrip("/"))
            return
        if path == "/api/config":
            self.write_json(load_config())
            return
        if self.path == "/health":
            self.write_json({"ok": True, "name": APP_NAME, "time": now_iso()})
            return
        if path == "/jobs":
            self.write_json({"jobs": JOB_STORE.list()})
            return
        if path.startswith("/jobs/") and path.endswith("/download"):
            job_id = path.split("/")[2]
            self.download_job_output(job_id)
            return
        if path.startswith("/jobs/"):
            job_id = path.split("/", 2)[2]
            job = JOB_STORE.get(job_id)
            if not job:
                self.write_json({"error": "job not found"}, status=404)
                return
            self.write_json(job)
            return
        self.write_json({"error": "not found"}, status=404)

    def do_POST(self) -> None:  # noqa: N802
        try:
            if self.path == "/upload":
                self.handle_upload()
                return
            payload = self.read_json()
            if self.path == "/api/config":
                save_config(payload)
                self.server.config = load_config()
                self.write_json({"ok": True, "config": self.server.config})
                return
            if self.path == "/estimate":
                self.handle_estimate(payload)
                return
            if self.path == "/translate":
                self.handle_translate(payload)
                return
            if self.path == "/translate-file":
                self.handle_translate_file(payload)
                return
            self.write_json({"error": "not found"}, status=404)
        except Exception as exc:  # noqa: BLE001
            self.write_json({"error": str(exc), "trace": traceback.format_exc(limit=4)}, status=500)

    def handle_translate(self, payload: dict[str, Any]) -> None:
        text = str(payload.get("text") or "")
        source_lang = str(payload.get("source_lang") or "auto")
        target_lang = str(payload.get("target_lang") or "tr")
        mode = str(payload.get("mode") or self.server.config.get("translation", {}).get("mode", "hybrid"))
        if not text:
            self.write_json({"error": "text is required"}, status=400)
            return
        engine = TranslationEngine(
            self.server.config,
            log=lambda msg: print(f"[api] {msg}"),
            translator_provider_ids=list(payload.get("translator_provider_ids") or []),
            proofreader_provider_ids=list(payload.get("proofreader_provider_ids") or []),
        )
        translated = engine.translate_text(text, source_lang, target_lang, mode, file_hint="api-text")
        self.write_json({"translation": translated})

    def handle_translate_file(self, payload: dict[str, Any]) -> None:
        if not payload.get("input_path"):
            self.write_json({"error": "input_path is required"}, status=400)
            return
        input_path = pathlib.Path(str(payload["input_path"]))
        output_path = pathlib.Path(str(payload.get("output_path") or default_output_path(input_path, str(payload.get("target_lang") or "tr"))))
        job_payload = {
            "input_path": str(input_path),
            "output_path": str(output_path),
            "source_lang": str(payload.get("source_lang") or "auto"),
            "target_lang": str(payload.get("target_lang") or "tr"),
            "mode": str(payload.get("mode") or self.server.config.get("translation", {}).get("mode", "hybrid")),
            "chunk_chars": int(payload.get("chunk_chars") or self.server.config.get("translation", {}).get("chunk_chars", 9000)),
            "translator_provider_ids": list(payload.get("translator_provider_ids") or []),
            "proofreader_provider_ids": list(payload.get("proofreader_provider_ids") or []),
            "confirmed": bool(payload.get("confirmed")),
        }
        estimate = estimate_translation_job(
            input_path,
            job_payload["chunk_chars"],
            len(job_payload["translator_provider_ids"]) or 1,
            len(job_payload["proofreader_provider_ids"]),
            job_payload["mode"],
        )
        if estimate["requires_confirmation"] and not job_payload["confirmed"]:
            self.write_json({"error": "confirmation_required", "estimate": estimate}, status=409)
            return
        job_id = JOB_STORE.create(job_payload)
        JOB_STORE.update(job_id, estimate=estimate)
        thread = threading.Thread(target=run_api_file_job, args=(job_id, self.server.config), daemon=True)
        thread.start()
        self.write_json({"job_id": job_id, "status_url": f"/jobs/{job_id}", "download_url": f"/jobs/{job_id}/download", "estimate": estimate}, status=202)

    def handle_estimate(self, payload: dict[str, Any]) -> None:
        input_path = pathlib.Path(str(payload.get("input_path") or ""))
        if not input_path.exists():
            self.write_json({"error": "input_path not found"}, status=404)
            return
        chunk_chars = int(payload.get("chunk_chars") or self.server.config.get("translation", {}).get("chunk_chars", 9000))
        estimate = estimate_translation_job(
            input_path,
            chunk_chars,
            len(payload.get("translator_provider_ids") or []) or 1,
            len(payload.get("proofreader_provider_ids") or []),
            str(payload.get("mode") or self.server.config.get("translation", {}).get("mode", "hybrid")),
        )
        self.write_json(estimate)

    def handle_upload(self) -> None:
        filename = self.headers.get("X-Filename") or f"upload-{uuid.uuid4().hex}.txt"
        safe_name = safe_filename(urllib.parse.unquote(filename))
        upload_dir = UPLOADS_DIR / _dt.datetime.now().strftime("%Y%m%d-%H%M%S")
        upload_dir.mkdir(parents=True, exist_ok=True)
        target = upload_dir / safe_name
        length = int(self.headers.get("Content-Length", "0"))
        written = 0
        with target.open("wb") as handle:
            remaining = length
            while remaining > 0:
                chunk = self.rfile.read(min(1024 * 1024, remaining))
                if not chunk:
                    break
                handle.write(chunk)
                written += len(chunk)
                remaining -= len(chunk)
        self.write_json(
            {
                "ok": True,
                "input_path": str(target),
                "bytes": written,
                "suggested_output_path": str(default_output_path(target, "tr")),
            },
            status=201,
        )

    def read_json(self) -> dict[str, Any]:
        length = int(self.headers.get("Content-Length", "0"))
        if length <= 0:
            return {}
        raw = self.rfile.read(length)
        return json.loads(raw.decode("utf-8"))

    def write_json(self, data: dict[str, Any], status: int = 200) -> None:
        body = json.dumps(data, ensure_ascii=False, indent=2).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def serve_static(self, path: pathlib.Path) -> None:
        if not path.exists() or not path.is_file():
            self.write_json({"error": "static file not found"}, status=404)
            return
        body = path.read_bytes()
        content_type = mimetypes.guess_type(str(path))[0] or "application/octet-stream"
        self.send_response(200)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def download_job_output(self, job_id: str) -> None:
        job = JOB_STORE.get(job_id)
        if not job:
            self.write_json({"error": "job not found"}, status=404)
            return
        output_path = pathlib.Path(str(job.get("output_path") or ""))
        if job.get("status") != "done" or not output_path.exists():
            self.write_json({"error": "output not ready"}, status=409)
            return
        content_type = mimetypes.guess_type(str(output_path))[0] or "application/octet-stream"
        self.send_response(200)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Disposition", f'attachment; filename="{output_path.name}"')
        self.send_header("Content-Length", str(output_path.stat().st_size))
        self.end_headers()
        with output_path.open("rb") as handle:
            shutil.copyfileobj(handle, self.wfile)

    def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
        print(f"[api] {self.address_string()} - {format % args}")


def run_api_file_job(job_id: str, config: dict[str, Any]) -> None:
    job = JOB_STORE.get(job_id)
    if not job:
        return
    payload = job["payload"]
    JOB_STORE.update(job_id, status="running", message="started")

    def progress(snapshot: ProgressSnapshot) -> None:
        JOB_STORE.update(
            job_id,
            progress=round(snapshot.percent, 2),
            message=snapshot.message,
            processed=snapshot.processed,
            total=snapshot.total,
            eta_seconds=snapshot.eta,
        )

    try:
        engine = TranslationEngine(
            config,
            log=lambda msg: JOB_STORE.update(job_id, message=msg),
            progress=progress,
            translator_provider_ids=list(payload.get("translator_provider_ids") or []),
            proofreader_provider_ids=list(payload.get("proofreader_provider_ids") or []),
        )
        engine.translate_path(
            pathlib.Path(payload["input_path"]),
            pathlib.Path(payload["output_path"]),
            payload["source_lang"],
            payload["target_lang"],
            payload["mode"],
            payload["chunk_chars"],
        )
        JOB_STORE.update(job_id, status="done", progress=100, message="done")
    except Exception as exc:  # noqa: BLE001
        JOB_STORE.update(job_id, status="error", error=str(exc), message="error")


def start_server(config: dict[str, Any], host: str | None = None, port: int | None = None) -> JarvisHTTPServer:
    server_config = config.get("server", {})
    host = host or str(server_config.get("host") or "127.0.0.1")
    port = int(port or server_config.get("port") or 8765)
    server = JarvisHTTPServer((host, port), JarvisRequestHandler, config)
    return server


def start_server_with_fallback(config: dict[str, Any], host: str | None, port: int | None, attempts: int = 20) -> JarvisHTTPServer:
    server_config = config.get("server", {})
    host = host or str(server_config.get("host") or "127.0.0.1")
    start_port = int(port or server_config.get("port") or 8765)
    last_error: Exception | None = None
    for candidate in range(start_port, start_port + attempts):
        try:
            return start_server(config, host, candidate)
        except OSError as exc:
            last_error = exc
    raise RuntimeError(f"Boş port bulunamadı ({start_port}-{start_port + attempts - 1}): {last_error}") from last_error


def default_output_path(input_path: pathlib.Path, target_lang: str) -> pathlib.Path:
    suffix = input_path.suffix
    stem = input_path.stem
    if input_path.is_dir():
        return input_path.with_name(f"{input_path.name}_{target_lang}")
    return input_path.with_name(f"{stem}.{target_lang}{suffix}")


def safe_filename(name: str) -> str:
    cleaned = "".join(ch if ch.isalnum() or ch in "._- ()[]" else "_" for ch in pathlib.Path(name).name)
    return cleaned.strip(" .") or f"upload-{uuid.uuid4().hex}"


def path_total_size(input_path: pathlib.Path) -> tuple[int, int]:
    if input_path.is_dir():
        files = [path for path in input_path.rglob("*") if path.is_file()]
        return sum(path.stat().st_size for path in files), len(files)
    return input_path.stat().st_size, 1


def estimate_translation_job(
    input_path: pathlib.Path,
    chunk_chars: int,
    translator_count: int,
    proofreader_count: int,
    mode: str,
) -> dict[str, Any]:
    total_size, file_count = path_total_size(input_path)
    chunk_chars = max(1000, int(chunk_chars or 9000))
    estimated_chunks = max(1, int((total_size + chunk_chars - 1) // chunk_chars))
    translator_count = max(1, int(translator_count or 1))
    proofreader_count = max(0, int(proofreader_count or 0))
    mode = (mode or "hybrid").lower()
    per_chunk_seconds = 22
    if mode == "fast":
        effective_steps = 1
        api_calls = estimated_chunks
    elif mode == "proofread":
        effective_steps = 1 + proofreader_count
        api_calls = estimated_chunks * (1 + proofreader_count)
    else:
        synthesis_step = 1 if translator_count > 1 else 0
        effective_steps = 1 + synthesis_step + proofreader_count
        api_calls = estimated_chunks * (translator_count + synthesis_step + proofreader_count)
    estimated_seconds = int(estimated_chunks * effective_steps * per_chunk_seconds)
    requires_confirmation = total_size >= 50 * 1024 * 1024 or estimated_seconds >= 3600
    if estimated_seconds >= 86400:
        risk_label = "Bu iş günler sürebilir."
    elif estimated_seconds >= 3600:
        risk_label = "Bu iş saatler sürebilir."
    elif total_size >= 50 * 1024 * 1024:
        risk_label = "Dosya çok büyük; API kotası ve maliyeti yüksek olabilir."
    else:
        risk_label = "Normal boyutlu iş."
    return {
        "input_path": str(input_path),
        "bytes": total_size,
        "formatted_size": format_bytes(total_size),
        "file_count": file_count,
        "chunk_chars": chunk_chars,
        "estimated_chunks": estimated_chunks,
        "translator_count": translator_count,
        "proofreader_count": proofreader_count,
        "mode": mode,
        "estimated_api_calls": api_calls,
        "estimated_seconds": estimated_seconds,
        "estimated_duration": format_duration(estimated_seconds),
        "requires_confirmation": requires_confirmation,
        "risk_label": risk_label,
    }


def hash_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:12]


def run_selftest() -> None:
    ensure_default_files()
    config = load_config()
    with tempfile.TemporaryDirectory(prefix="jarvis_translation_selftest_") as tmp:
        root = pathlib.Path(tmp)
        source = root / "sample_en.txt"
        output = root / "sample_tr.txt"
        source.write_text(
            "Chapter 1\n\nSubaru opened the door and said, \"This checkpoint feels strange.\"\n",
            encoding="utf-8",
        )
        events: list[ProgressSnapshot] = []
        engine = TranslationEngine(config, progress=events.append, dry_run=True)
        engine.translate_path(source, output, "en", "tr", "fast", 1000)
        assert output.exists(), "output missing"
        assert "Subaru" in output.read_text(encoding="utf-8"), "dry run content mismatch"
        assert events, "progress callback did not run"
    print("selftest ok")


def cli_translate(args: argparse.Namespace) -> None:
    config = load_config(pathlib.Path(args.config) if args.config else CONFIG_PATH)
    if args.glossary:
        config.setdefault("translation", {})["glossary_path"] = str(pathlib.Path(args.glossary).resolve())
    if args.chunk_chars:
        config.setdefault("translation", {})["chunk_chars"] = int(args.chunk_chars)
    input_path = pathlib.Path(args.input)
    output_path = pathlib.Path(args.output) if args.output else default_output_path(input_path, args.target)
    mode = args.mode or config.get("translation", {}).get("mode", "hybrid")
    start = time.monotonic()

    def log(message: str) -> None:
        print(f"[{now_iso()}] {message}")

    def progress(snapshot: ProgressSnapshot) -> None:
        print(
            f"\r{snapshot.percent:6.2f}% | {format_bytes(snapshot.processed)}/{format_bytes(snapshot.total)} "
            f"| ETA {format_duration(snapshot.eta)} | {snapshot.message}",
            end="",
            flush=True,
        )

    engine = TranslationEngine(
        config,
        log=log,
        progress=progress,
        dry_run=bool(args.dry_run),
        translator_provider_ids=list(args.translator or []),
        proofreader_provider_ids=list(args.proofreader or []),
    )
    result = engine.translate_path(input_path, output_path, args.source, args.target, mode, int(args.chunk_chars or config["translation"]["chunk_chars"]))
    print()
    print(f"Tamamlandı: {result}")
    print(f"Süre: {format_duration(time.monotonic() - start)}")


def cli_serve(args: argparse.Namespace) -> None:
    config = load_config(pathlib.Path(args.config) if args.config else CONFIG_PATH)
    server = start_server(config, args.host, args.port)
    host, port = server.server_address
    (BASE_DIR / "server.url").write_text(f"http://{host}:{port}/", encoding="utf-8")
    print(f"{APP_NAME} yerel API çalışıyor: http://{host}:{port}")
    print("Durdurmak için Ctrl+C.")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nAPI kapatılıyor...")
    finally:
        server.shutdown()
        server.server_close()


def cli_web(args: argparse.Namespace) -> None:
    config = load_config(pathlib.Path(args.config) if args.config else CONFIG_PATH)
    server = start_server_with_fallback(config, args.host, args.port)
    host, port = server.server_address
    url = f"http://{host}:{port}/"
    (BASE_DIR / "server.url").write_text(url, encoding="utf-8")
    print(f"{APP_NAME} sitesi açılıyor: {url}")
    threading.Timer(0.7, lambda: webbrowser.open(url)).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nSite kapatılıyor...")
    finally:
        server.shutdown()
        server.server_close()


def cli_gui(_args: argparse.Namespace) -> None:
    run_gui()


def build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog=APP_NAME, description="Large-file EN/TR AI translation app with GUI, CLI, and local API.")
    sub = parser.add_subparsers(dest="command")

    gui = sub.add_parser("gui", help="Masaüstü arayüzünü aç")
    gui.set_defaults(func=cli_gui)

    translate = sub.add_parser("translate", help="Dosya veya klasör çevir")
    translate.add_argument("--input", "-i", required=True, help="Girdi dosyası veya klasörü")
    translate.add_argument("--output", "-o", help="Çıktı dosyası veya klasörü")
    translate.add_argument("--source", default="auto", help="Kaynak dil: auto, en, tr")
    translate.add_argument("--target", default="tr", help="Hedef dil: tr veya en")
    translate.add_argument("--mode", default=None, choices=["fast", "proofread", "parallel", "hybrid"], help="Çeviri modu")
    translate.add_argument("--chunk-chars", type=int, default=None, help="Parça boyutu")
    translate.add_argument("--glossary", help="Glossary JSON yolu")
    translate.add_argument("--config", help="Config JSON yolu")
    translate.add_argument("--translator", action="append", help="Çeviri yapacak sağlayıcı id'si. Birden çok kez kullanılabilir.")
    translate.add_argument("--proofreader", action="append", help="Proofreading yapacak sağlayıcı id'si. Birden çok kez kullanılabilir.")
    translate.add_argument("--dry-run", action="store_true", help="API çağırmadan test için içeriği kopyalar")
    translate.set_defaults(func=cli_translate)

    serve = sub.add_parser("serve", help="Yerel HTTP API başlat")
    serve.add_argument("--host", default=None)
    serve.add_argument("--port", type=int, default=None)
    serve.add_argument("--config", help="Config JSON yolu")
    serve.set_defaults(func=cli_serve)

    web_cmd = sub.add_parser("web", help="Yerel internet sitesini aç")
    web_cmd.add_argument("--host", default=None)
    web_cmd.add_argument("--port", type=int, default=None)
    web_cmd.add_argument("--config", help="Config JSON yolu")
    web_cmd.set_defaults(func=cli_web)

    selftest = sub.add_parser("selftest", help="API gerektirmeyen hızlı doğrulama")
    selftest.set_defaults(func=lambda _args: run_selftest())
    return parser


def run_gui() -> None:
    import tkinter as tk
    from tkinter import filedialog, messagebox, ttk

    class JarvisApp(tk.Tk):
        def __init__(self) -> None:
            super().__init__()
            ensure_default_files()
            self.config_data = load_config()
            self.title(APP_NAME)
            self.geometry("1040x760")
            self.minsize(900, 640)
            self.queue: queue.Queue[tuple[str, Any]] = queue.Queue()
            self.cancel_event = threading.Event()
            self.worker: threading.Thread | None = None
            self.api_server: JarvisHTTPServer | None = None
            self.api_thread: threading.Thread | None = None
            self.provider_vars: dict[str, dict[str, Any]] = {}
            self.build_vars()
            self.build_ui(ttk, tk, filedialog, messagebox)
            self.after(150, self.drain_queue)

        def build_vars(self) -> None:
            tr_conf = self.config_data.get("translation", {})
            self.input_var = tk.StringVar()
            self.output_var = tk.StringVar()
            self.source_var = tk.StringVar(value=str(tr_conf.get("source_lang", "auto")))
            self.target_var = tk.StringVar(value=str(tr_conf.get("target_lang", "tr")))
            self.mode_var = tk.StringVar(value=str(tr_conf.get("mode", "hybrid")))
            self.chunk_var = tk.IntVar(value=int(tr_conf.get("chunk_chars", 9000)))
            self.status_var = tk.StringVar(value="Hazır")
            self.progress_var = tk.DoubleVar(value=0)
            self.eta_var = tk.StringVar(value="ETA: hesaplanıyor")
            self.api_status_var = tk.StringVar(value="Yerel API kapalı")

        def build_ui(self, ttk: Any, tk: Any, filedialog: Any, messagebox: Any) -> None:
            self.filedialog = filedialog
            self.messagebox = messagebox
            self.columnconfigure(0, weight=1)
            self.rowconfigure(0, weight=1)

            notebook = ttk.Notebook(self)
            notebook.grid(row=0, column=0, sticky="nsew", padx=10, pady=10)

            translate_tab = ttk.Frame(notebook, padding=12)
            settings_tab = ttk.Frame(notebook, padding=12)
            log_tab = ttk.Frame(notebook, padding=12)
            notebook.add(translate_tab, text="Çeviri")
            notebook.add(settings_tab, text="API Ayarları")
            notebook.add(log_tab, text="Log")

            self.build_translate_tab(translate_tab, ttk)
            self.build_settings_tab(settings_tab, ttk)
            self.build_log_tab(log_tab, ttk, tk)

        def build_translate_tab(self, parent: Any, ttk: Any) -> None:
            parent.columnconfigure(1, weight=1)

            ttk.Label(parent, text="Girdi dosyası / klasörü").grid(row=0, column=0, sticky="w", pady=4)
            ttk.Entry(parent, textvariable=self.input_var).grid(row=0, column=1, sticky="ew", padx=6)
            ttk.Button(parent, text="Dosya Seç", command=self.pick_input_file).grid(row=0, column=2, padx=3)
            ttk.Button(parent, text="Klasör Seç", command=self.pick_input_dir).grid(row=0, column=3, padx=3)

            ttk.Label(parent, text="Çıktı").grid(row=1, column=0, sticky="w", pady=4)
            ttk.Entry(parent, textvariable=self.output_var).grid(row=1, column=1, sticky="ew", padx=6)
            ttk.Button(parent, text="Çıktı Seç", command=self.pick_output).grid(row=1, column=2, padx=3)
            ttk.Button(parent, text="Otomatik", command=self.set_default_output).grid(row=1, column=3, padx=3)

            lang_frame = ttk.Frame(parent)
            lang_frame.grid(row=2, column=0, columnspan=4, sticky="ew", pady=8)
            for idx in range(8):
                lang_frame.columnconfigure(idx, weight=1 if idx in {1, 3, 5, 7} else 0)
            ttk.Label(lang_frame, text="Kaynak").grid(row=0, column=0, sticky="w")
            ttk.Combobox(lang_frame, textvariable=self.source_var, values=["auto", "en", "tr"], width=10, state="readonly").grid(row=0, column=1, sticky="w", padx=5)
            ttk.Label(lang_frame, text="Hedef").grid(row=0, column=2, sticky="w")
            ttk.Combobox(lang_frame, textvariable=self.target_var, values=["tr", "en"], width=10, state="readonly").grid(row=0, column=3, sticky="w", padx=5)
            ttk.Label(lang_frame, text="Mod").grid(row=0, column=4, sticky="w")
            ttk.Combobox(lang_frame, textvariable=self.mode_var, values=["hybrid", "proofread", "parallel", "fast"], width=14, state="readonly").grid(row=0, column=5, sticky="w", padx=5)
            ttk.Label(lang_frame, text="Parça karakter").grid(row=0, column=6, sticky="w")
            ttk.Spinbox(lang_frame, from_=1000, to=50000, increment=1000, textvariable=self.chunk_var, width=10).grid(row=0, column=7, sticky="w", padx=5)

            mode_text = (
                "hybrid: tüm aktif AI'lar aday üretir, sonra final edit/proofread yapılır.\n"
                "proofread: ilk AI çevirir, diğerleri sırayla düzeltir.\n"
                "parallel: tüm AI'lar çevirir, ilk AI tek final metin seçer.\n"
                "fast: sadece ilk aktif AI ile en hızlı çeviri."
            )
            ttk.Label(parent, text=mode_text, justify="left").grid(row=3, column=0, columnspan=4, sticky="w", pady=8)

            button_frame = ttk.Frame(parent)
            button_frame.grid(row=4, column=0, columnspan=4, sticky="ew", pady=8)
            ttk.Button(button_frame, text="Çeviriyi Başlat", command=self.start_translation).pack(side="left", padx=3)
            ttk.Button(button_frame, text="Durdur", command=self.cancel_translation).pack(side="left", padx=3)
            ttk.Button(button_frame, text="Yerel API Başlat", command=self.start_local_api).pack(side="left", padx=3)
            ttk.Button(button_frame, text="Ayarları Kaydet", command=self.save_from_ui).pack(side="left", padx=3)

            ttk.Progressbar(parent, variable=self.progress_var, maximum=100).grid(row=5, column=0, columnspan=4, sticky="ew", pady=8)
            ttk.Label(parent, textvariable=self.status_var).grid(row=6, column=0, columnspan=4, sticky="w")
            ttk.Label(parent, textvariable=self.eta_var).grid(row=7, column=0, columnspan=4, sticky="w")
            ttk.Label(parent, textvariable=self.api_status_var).grid(row=8, column=0, columnspan=4, sticky="w", pady=(0, 10))

            tips = (
                "Büyük dosyalarda çıktı geçici .jarvis-tmp dosyasına yazılır; iş bitince gerçek çıktı dosyasına çevrilir.\n"
                "1GB metin dosyası desteklenir, fakat süre ve maliyet API hızına/kotasına bağlıdır."
            )
            ttk.Label(parent, text=tips, justify="left").grid(row=9, column=0, columnspan=4, sticky="w", pady=12)

        def build_settings_tab(self, parent: Any, ttk: Any) -> None:
            parent.columnconfigure(3, weight=1)
            ttk.Label(parent, text="Aktif").grid(row=0, column=0, sticky="w")
            ttk.Label(parent, text="Sağlayıcı").grid(row=0, column=1, sticky="w")
            ttk.Label(parent, text="Model").grid(row=0, column=2, sticky="w")
            ttk.Label(parent, text="API Key").grid(row=0, column=3, sticky="w")
            ttk.Label(parent, text="Base URL").grid(row=0, column=4, sticky="w")
            for row, provider in enumerate(self.config_data.get("providers", []), start=1):
                pid = provider.get("id", f"provider_{row}")
                enabled = tk.BooleanVar(value=bool(provider.get("enabled")))
                model = tk.StringVar(value=str(provider.get("model", "")))
                key = tk.StringVar(value=str(provider.get("api_key", "")))
                base_url = tk.StringVar(value=str(provider.get("base_url", "")))
                self.provider_vars[pid] = {
                    "enabled": enabled,
                    "model": model,
                    "api_key": key,
                    "base_url": base_url,
                    "raw": provider,
                }
                ttk.Checkbutton(parent, variable=enabled).grid(row=row, column=0, sticky="w", padx=2, pady=3)
                ttk.Label(parent, text=str(provider.get("display_name", pid))).grid(row=row, column=1, sticky="w", padx=2, pady=3)
                ttk.Entry(parent, textvariable=model, width=20).grid(row=row, column=2, sticky="ew", padx=2, pady=3)
                ttk.Entry(parent, textvariable=key, show="*", width=36).grid(row=row, column=3, sticky="ew", padx=2, pady=3)
                ttk.Entry(parent, textvariable=base_url, width=48).grid(row=row, column=4, sticky="ew", padx=2, pady=3)

            glossary_frame = ttk.LabelFrame(parent, text="Glossary / Dictionary", padding=8)
            glossary_frame.grid(row=20, column=0, columnspan=5, sticky="ew", pady=14)
            glossary_frame.columnconfigure(1, weight=1)
            self.glossary_var = tk.StringVar(value=str(self.config_data.get("translation", {}).get("glossary_path", DEFAULT_GLOSSARY_PATH)))
            ttk.Label(glossary_frame, text="Glossary JSON").grid(row=0, column=0, sticky="w")
            ttk.Entry(glossary_frame, textvariable=self.glossary_var).grid(row=0, column=1, sticky="ew", padx=6)
            ttk.Button(glossary_frame, text="Seç", command=self.pick_glossary).grid(row=0, column=2)
            ttk.Button(glossary_frame, text="Dosyayı Aç", command=self.open_glossary_file).grid(row=0, column=3, padx=4)

            server_frame = ttk.LabelFrame(parent, text="Yerel API", padding=8)
            server_frame.grid(row=21, column=0, columnspan=5, sticky="ew", pady=8)
            self.host_var = tk.StringVar(value=str(self.config_data.get("server", {}).get("host", "127.0.0.1")))
            self.port_var = tk.IntVar(value=int(self.config_data.get("server", {}).get("port", 8765)))
            ttk.Label(server_frame, text="Host").grid(row=0, column=0, sticky="w")
            ttk.Entry(server_frame, textvariable=self.host_var, width=18).grid(row=0, column=1, sticky="w", padx=6)
            ttk.Label(server_frame, text="Port").grid(row=0, column=2, sticky="w")
            ttk.Entry(server_frame, textvariable=self.port_var, width=8).grid(row=0, column=3, sticky="w", padx=6)
            ttk.Label(server_frame, text="BAT dosyalarından: Jarvis-translation-API.bat veya python jarvis_translation.py serve").grid(row=1, column=0, columnspan=4, sticky="w", pady=6)

        def build_log_tab(self, parent: Any, ttk: Any, tk: Any) -> None:
            parent.columnconfigure(0, weight=1)
            parent.rowconfigure(0, weight=1)
            self.log_text = tk.Text(parent, wrap="word", height=20)
            self.log_text.grid(row=0, column=0, sticky="nsew")
            scroll = ttk.Scrollbar(parent, orient="vertical", command=self.log_text.yview)
            scroll.grid(row=0, column=1, sticky="ns")
            self.log_text.configure(yscrollcommand=scroll.set)

        def log(self, message: str) -> None:
            self.queue.put(("log", f"[{now_iso()}] {message}\n"))

        def pick_input_file(self) -> None:
            path = self.filedialog.askopenfilename(title="Çevrilecek dosyayı seç")
            if path:
                self.input_var.set(path)
                self.set_default_output()

        def pick_input_dir(self) -> None:
            path = self.filedialog.askdirectory(title="Çevrilecek klasörü seç")
            if path:
                self.input_var.set(path)
                self.set_default_output()

        def pick_output(self) -> None:
            input_path = pathlib.Path(self.input_var.get()) if self.input_var.get() else None
            if input_path and input_path.is_dir():
                path = self.filedialog.askdirectory(title="Çıktı klasörü seç")
            else:
                path = self.filedialog.asksaveasfilename(title="Çıktı dosyası seç")
            if path:
                self.output_var.set(path)

        def pick_glossary(self) -> None:
            path = self.filedialog.askopenfilename(title="Glossary JSON seç", filetypes=[("JSON", "*.json"), ("All files", "*.*")])
            if path:
                self.glossary_var.set(path)

        def open_glossary_file(self) -> None:
            path = pathlib.Path(self.glossary_var.get() or DEFAULT_GLOSSARY_PATH)
            if not path.exists():
                self.messagebox.showerror(APP_NAME, f"Glossary bulunamadı: {path}")
                return
            os.startfile(str(path))  # type: ignore[attr-defined]

        def set_default_output(self) -> None:
            value = self.input_var.get().strip()
            if not value:
                return
            self.output_var.set(str(default_output_path(pathlib.Path(value), self.target_var.get())))

        def config_from_ui(self) -> dict[str, Any]:
            config = load_config()
            providers = []
            for provider in config.get("providers", []):
                pid = provider.get("id")
                vars_for_provider = self.provider_vars.get(pid)
                if vars_for_provider:
                    provider = dict(provider)
                    provider["enabled"] = bool(vars_for_provider["enabled"].get())
                    provider["model"] = vars_for_provider["model"].get()
                    provider["api_key"] = vars_for_provider["api_key"].get()
                    provider["base_url"] = vars_for_provider["base_url"].get()
                providers.append(provider)
            config["providers"] = providers
            config.setdefault("translation", {})
            config["translation"]["source_lang"] = self.source_var.get()
            config["translation"]["target_lang"] = self.target_var.get()
            config["translation"]["mode"] = self.mode_var.get()
            config["translation"]["chunk_chars"] = int(self.chunk_var.get())
            config["translation"]["glossary_path"] = self.glossary_var.get()
            config.setdefault("server", {})
            config["server"]["host"] = self.host_var.get()
            config["server"]["port"] = int(self.port_var.get())
            return config

        def save_from_ui(self) -> None:
            config = self.config_from_ui()
            save_config(config)
            self.config_data = config
            self.log("Ayarlar kaydedildi.")
            self.messagebox.showinfo(APP_NAME, "Ayarlar kaydedildi.")

        def start_translation(self) -> None:
            if self.worker and self.worker.is_alive():
                self.messagebox.showwarning(APP_NAME, "Zaten çalışan bir çeviri var.")
                return
            input_text = self.input_var.get().strip()
            if not input_text:
                self.messagebox.showerror(APP_NAME, "Girdi dosyası veya klasörü seç.")
                return
            input_path = pathlib.Path(input_text)
            if not input_path.exists():
                self.messagebox.showerror(APP_NAME, f"Girdi bulunamadı: {input_path}")
                return
            output_text = self.output_var.get().strip()
            if not output_text:
                output_text = str(default_output_path(input_path, self.target_var.get()))
                self.output_var.set(output_text)
            config = self.config_from_ui()
            save_config(config)
            self.cancel_event = threading.Event()
            self.progress_var.set(0)
            self.status_var.set("Başlıyor...")
            self.eta_var.set("ETA: hesaplanıyor")
            self.worker = threading.Thread(
                target=self.run_translation_worker,
                args=(config, input_path, pathlib.Path(output_text)),
                daemon=True,
            )
            self.worker.start()

        def run_translation_worker(self, config: dict[str, Any], input_path: pathlib.Path, output_path: pathlib.Path) -> None:
            start = time.monotonic()

            def progress(snapshot: ProgressSnapshot) -> None:
                self.queue.put(("progress", snapshot))

            try:
                engine = TranslationEngine(config, log=self.log, progress=progress, cancel_event=self.cancel_event)
                result = engine.translate_path(
                    input_path,
                    output_path,
                    self.source_var.get(),
                    self.target_var.get(),
                    self.mode_var.get(),
                    int(self.chunk_var.get()),
                )
                self.queue.put(("done", (result, time.monotonic() - start)))
            except Exception as exc:  # noqa: BLE001
                self.queue.put(("error", str(exc)))

        def cancel_translation(self) -> None:
            self.cancel_event.set()
            self.status_var.set("Durdurma istendi...")
            self.log("Durdurma istendi.")

        def start_local_api(self) -> None:
            if self.api_server:
                self.messagebox.showinfo(APP_NAME, "Yerel API zaten çalışıyor.")
                return
            config = self.config_from_ui()
            save_config(config)
            try:
                self.api_server = start_server(config, self.host_var.get(), int(self.port_var.get()))
                self.api_thread = threading.Thread(target=self.api_server.serve_forever, daemon=True)
                self.api_thread.start()
                host, port = self.api_server.server_address
                self.api_status_var.set(f"Yerel API açık: http://{host}:{port}")
                self.log(f"Yerel API açık: http://{host}:{port}")
            except Exception as exc:  # noqa: BLE001
                self.api_server = None
                self.messagebox.showerror(APP_NAME, f"API başlatılamadı: {exc}")

        def drain_queue(self) -> None:
            try:
                while True:
                    kind, payload = self.queue.get_nowait()
                    if kind == "log":
                        self.log_text.insert("end", payload)
                        self.log_text.see("end")
                    elif kind == "progress":
                        snap: ProgressSnapshot = payload
                        self.progress_var.set(snap.percent)
                        self.status_var.set(
                            f"{snap.percent:.1f}% | {format_bytes(snap.processed)}/{format_bytes(snap.total)} | {snap.message}"
                        )
                        self.eta_var.set(f"ETA: {format_duration(snap.eta)} | hız: {format_bytes(snap.speed)}/sn | parça: {snap.chunk_index}")
                    elif kind == "done":
                        result, elapsed = payload
                        self.progress_var.set(100)
                        self.status_var.set(f"Tamamlandı: {result}")
                        self.eta_var.set(f"Toplam süre: {format_duration(elapsed)}")
                        self.log(f"Tamamlandı: {result} ({format_duration(elapsed)})")
                        self.messagebox.showinfo(APP_NAME, f"Çeviri tamamlandı:\n{result}")
                    elif kind == "error":
                        self.status_var.set("Hata")
                        self.log(f"Hata: {payload}")
                        self.messagebox.showerror(APP_NAME, str(payload))
            except queue.Empty:
                pass
            self.after(150, self.drain_queue)

        def destroy(self) -> None:
            try:
                if self.api_server:
                    self.api_server.shutdown()
                    self.api_server.server_close()
            finally:
                super().destroy()

    app = JarvisApp()
    app.mainloop()


def main(argv: list[str] | None = None) -> int:
    ensure_default_files()
    parser = build_arg_parser()
    args = parser.parse_args(argv)
    if not args.command:
        args = parser.parse_args(["web"])
    try:
        args.func(args)
        return 0
    except Exception as exc:  # noqa: BLE001
        print(f"Hata: {exc}", file=sys.stderr)
        if os.environ.get("JARVIS_DEBUG"):
            traceback.print_exc()
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
