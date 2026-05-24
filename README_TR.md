# Jarvis-translation

Yerel internet sitesi + arka plan API + BAT/CLI çeviri sistemi. Amaç: büyük dosyaları, Re:Zero gibi bölüm klasörlerini, PDF/EPUB/DOCX/metin dosyalarını seçtiğin AI sağlayıcılarıyla İngilizce -> Türkçe veya Türkçe -> İngilizce çevirmek.

## Başlatma

- Site: `C:\Users\Akif\Desktop\Jarvis-translation.bat`
- Arka plan API: `C:\Users\Akif\Desktop\Jarvis-translation-API.bat`
- CLI/BAT işleri: `C:\Users\Akif\Desktop\Jarvis-translation-CLI.bat`

Site açıldığında adres: `http://127.0.0.1:8765`

Eğer 8765 doluysa site başlatıcısı sonraki boş porta geçer. Son açılan adres `server.url` dosyasına yazılır.

## AI API ekleme

Sitede `AI API'ları` sekmesinden istediğin kadar sağlayıcı ekleyebilirsin.

Hazır şablonlar:

- ChatGPT / OpenAI
- DeepSeek
- Gemini
- OpenRouter
- Mistral
- Groq
- Together AI
- xAI
- Custom OpenAI-compatible

Çeviri ekranında hangi AI'ın çeviri yapacağını ve hangi AI'ın proofreading yapacağını ayrı ayrı seçersin.

## Büyük dosya onayı

Site, işi başlatmadan önce şunları hesaplar:

- dosya/klasör boyutu
- yaklaşık parça sayısı
- yaklaşık API çağrısı
- tahmini süre
- saatler/günler sürebilecek işlerde onay gerekip gerekmediği

Büyük işlerde onay kutusunu işaretlemeden çeviri başlamaz.

## Desteklenen dosyalar

- Metin: `.txt`, `.md`, `.rpy`, `.json`, `.csv`, `.srt`, `.vtt`, `.html`, `.xml`, `.yaml`, `.po`
- Kitap/belge: `.epub`, temel `.docx`
- PDF: `.pdf`

PDF çıktısı yine PDF olarak üretilir. PDF tarafında metin çıkarılır ve çevrilmiş metinle yeni PDF yazılır; karmaşık görsel yerleşim birebir korunmayabilir.

## Re:Zero / bölüm çevirileri

Varsayılan glossary:

`glossaries/default_terms.json`

Re:Zero terimleri ve isimleri burada duruyor. İstersen kendi terimlerini aynı dosyaya ekleyebilirsin.

## CLI örnekleri

```bat
Jarvis-translation-CLI.bat translate ^
  --input "C:\rezero\chapter01.txt" ^
  --output "C:\rezero_tr\chapter01.tr.txt" ^
  --source en --target tr --mode hybrid ^
  --translator openai --translator deepseek ^
  --proofreader gemini
```

```bat
Jarvis-translation-CLI.bat translate ^
  --input "C:\rezero\chapters" ^
  --output "C:\rezero_tr\chapters" ^
  --source en --target tr --mode proofread ^
  --translator openai ^
  --proofreader deepseek --proofreader gemini
```

## Yerel API

Sağlık kontrolü:

```powershell
Invoke-RestMethod http://127.0.0.1:8765/health
```

Metin çeviri:

```powershell
Invoke-RestMethod -Method Post -Uri http://127.0.0.1:8765/translate -ContentType "application/json" -Body '{"text":"Hello world","source_lang":"en","target_lang":"tr","translator_provider_ids":["openai"],"proofreader_provider_ids":["gemini"]}'
```

Dosya tahmini:

```powershell
Invoke-RestMethod -Method Post -Uri http://127.0.0.1:8765/estimate -ContentType "application/json" -Body '{"input_path":"C:\\rezero\\chapter01.txt","chunk_chars":9000,"translator_provider_ids":["openai","deepseek"],"proofreader_provider_ids":["gemini"]}'
```

Dosya işi:

```powershell
Invoke-RestMethod -Method Post -Uri http://127.0.0.1:8765/translate-file -ContentType "application/json" -Body '{"input_path":"C:\\rezero\\chapter01.txt","output_path":"C:\\rezero_tr\\chapter01.tr.txt","source_lang":"en","target_lang":"tr","mode":"hybrid","translator_provider_ids":["openai","deepseek"],"proofreader_provider_ids":["gemini"],"confirmed":true}'
```

İşler:

```powershell
Invoke-RestMethod http://127.0.0.1:8765/jobs
```

## Codex plugin iskeleti

Codex eklenti iskeleti:

`codex-plugin\jarvis-translation`

Validasyon geçti. Bu eklenti, Codex içinden yerel Jarvis API'sini kullanmak için hazır bir skill tarifi içerir.

## Test

API anahtarı olmadan:

```bat
Jarvis-translation-CLI.bat selftest
```
