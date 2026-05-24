---
name: jarvis-translation
description: Use the local Jarvis-translation server for EN/TR translation jobs, especially large files, Re:Zero chapter batches, proofreading pipelines, and outputs that should be reusable by BAT or other projects.
---

# Jarvis Translation

Use this skill when the user wants Codex to translate files through the local Jarvis-translation API instead of doing the translation inline.

## Server

The local server is expected at:

`http://127.0.0.1:8765`

Start it with:

`C:\Users\Akif\Desktop\Jarvis-translation-API.bat`

## Workflow

1. Confirm the local API is alive with `GET /health`.
2. For text snippets, call `POST /translate`.
3. For files or folders, call `POST /translate-file`.
4. Pass `translator_provider_ids` and `proofreader_provider_ids` when the user specifies which AI should translate and which should proofread.
5. For large files, call `POST /estimate` first and require explicit user confirmation if `requires_confirmation` is true.
6. Poll `GET /jobs/{job_id}` until the status is `done` or `error`.
7. Download or report the `output_path`.

## File Job Payload

```json
{
  "input_path": "C:\\rezero\\chapter01.txt",
  "output_path": "C:\\rezero_tr\\chapter01.tr.txt",
  "source_lang": "en",
  "target_lang": "tr",
  "mode": "hybrid",
  "translator_provider_ids": ["openai", "deepseek"],
  "proofreader_provider_ids": ["gemini"],
  "confirmed": true
}
```

## Notes

- The Jarvis website is the preferred UI for adding API keys and providers.
- Keep Re:Zero glossary files in the Jarvis workspace under `glossaries/`.
- PDF outputs are supported as translated text PDFs; exact visual layout is not guaranteed.
