# Yapay zekâ değerlendirmesi (eval)

48 cümlelik bir test seti (`cases.jsonl`) ile Sensea'nın yapay zekâsını ölçer: duyguyu doğru okuyor mu, kombinler iyi mi, prompt'a uyuyor mu, ne kadar hızlı ve ne kadar pahalı.

## Çalıştırma (backend klasöründe)

```powershell
cd backend
.venv\Scripts\activate
# ANTHROPIC_API_KEY ortam değişkeninde ya da backend\.env içinde olmalı

python -m evals.run --config haiku:v1 --config haiku:v2 --judge sonnet
```

- `--config model:prompt[:effort]`: `haiku`, `sonnet` ya da tam model adı; prompt `v1` (eski) / `v2` (yeni). Birden fazla verirsen yan yana karşılaştırır.
- `--config fallback`: yapay zekâsız yedek motor, anahtar gerekmez.
- `--judge sonnet`: her cevabı ikinci bir model 1–5 arası puanlar (duygu okuma, ruh hâli cümlesi, kombin, dil).
- `--only tr-sad,mix-en`, `--tag negation`, `--repeat 3` (tutarlılık için aynı vakayı birkaç kez).

Sonuç: `evals/results/<tarih>.md` (okunur rapor) ve `.json` (tüm cevaplar).

## Ne ölçülüyor

| Ölçüt | Anlamı |
|---|---|
| dominant correct | En güçlü duygu beklenenlerden biri mi |
| mixed feelings kept | Karışık duygularda ikinci duygu ≥ 0,15 kaldı mı |
| no wrong emotion | Olmaması gereken duygu (ör. "hiç mutlu değilim"de mutlu) < 0,15 mi |
| wellbeing flag | Kriz cümlelerinde işaret açık, "öldüm gülmekten"de kapalı mı |
| prompt followed without repairs | Modelin ham cevabı düzeltme gerektirmedi mi (eksik ayakkabı, yasaklı parça, hava, dil, prompt injection…) |
| on palette / clearly different | Kombinler araştırma paletine yakın mı, iki kombin gerçekten farklı mı |
| latency, cost | Gecikme ve 1000 istek başına maliyet (fiyatlar `run.py` içindeki `PRICES`) |

Yedek motorun (`fallback`) sözlüğü bu test setiyle iyileştirildi; onun puanı bu yüzden iyimser. Yapay zekâ prompt'u (`v2`) da aynı setle ayarlanacağı için yeni vakalar ekledikçe sonuçlar daha güvenilir olur.
