# Aspect-encoder training contract (R9, research only)

## Статус и границы
Контракт для следующего real-data trainer aspect-encoder. Обучение corpus не запускалось; production/src/config/README/DELIVERY-PLAN не меняются; старые locked/synthetic corpora не используются; ансамбли и QLoRA не рассматриваются; макро-F1 0.70 не обещается. Все цифры памяти — observed из task-89/91, а не оценки.

## 1. Target метка
Ровно 7 canonical эмоций автора/редакции к аспекту: joy, sadness, fear, anger, surprise, disgust, neutral. Целевой лейбл — человеческий агрегированный на пару document×aspect (все mentions сводятся к одному). Без авторской оценки — neutral; противоречие — needs_adjudication (флаг, не 8-й класс, не gold).

## 2. Вход модели
Полный короткий документ, а не выдуманный SystemOne-контекст. Все mentions целевого document×aspect размечаются точными маркерами `<aspect>…</aspect>` внутри текста (подход tools/encoder_memory_smoke.py). Параметры: seq256, padding=max_length, truncation, batch=1, FP32, без autocast.

## 3. Архитектура и обучение (primary)
- Encoder: кэшированный ModernBERT/mmBERT 307M (`cache\models\ru-jev\526577b4d3643b6c4796f753d76b8a197d7868b7`, `model.safetensors` SHA256 `7e07664cf8bb677a9285a034c73920cc96853c0aebdc885e10e3b98812e3596d`), только local_files_only/HF_HUB_OFFLINE.
- Голова: `nn.Linear(768, 7)`; стандартный 7-классовый softmax cross-entropy.
- Pooling: **mean по non-padding токенам** — основной вариант (`classifier_pooling=mean` в ModernBERT config; mean над эмбеддингами там, где attention_mask=1). First-token (`hidden[:, 0]`) оставить только для memory-gate.
- Обучаемые параметры: **last-2 слоя backbone + голова** (primary); frozen backbone не цель обучения.
- Веса классов: только по train-сплиту (train-only class weights); не считать по dev/locked.
- Оптимизатор: AdamW lr=1e-4, foreach=False, фиксированный seed; batch=1 + gradient accumulation; gradient checkpointing опционально.

## 4. Observed memory gates (факты)
| Режим | Trainable | Peak reserved после оптимизатора | Device total | Вердикт |
| last-2 seq256 | 10,035,463 | 1,457,520,640 B (~1390 MiB) | 6,438,780,928 B | **PASS** (`temp\encoder-gpu-last2-smoke\results.json`, status=success, headroom ~4 981 260 288 B ≈ 4751 MiB) |
| full-all seq256 | 306,945,031 | 6,641,680,384 B (~6334 MiB) | 6,438,780,928 B | **operational NO-GO** (reserved превысил total на 202 899 456 B, без запаса, повтор не выполнялся) |

Вывод: last-2+head — primary operational режим на этой GPU (RTX 4050 Laptop, 6,438,780,928 B); full-all fine-tuning вне контракта. Это memory contract, не доказательство quality.

## 5. Разделение данных и граница locked
train → fresh blind dev → optional calibration → locked. Planned dev-pool task-92 (seed `seven-class-blind-dev-r9-v1`, `cache\seven-class-blind-dev-pool`) допускается только после фактического build/review и blind human labels. Отбор кандидатов — только по dev: macro-F1 + per-class recall; locked не используется для подбора весов, порогов, калибровки или архитектуры. Optional temperature calibration выполняется после заморозки кандидата по всем 7 классам на заранее выделенном calibration slice, который не использовался для early selection; если отдельного slice нет, калибровку пропускаем и честно отмечаем. Locked остаётся замороженным после human verify.

## 6. Выходы
Checkpoint весов + конфиг, manifest со SHA-256 весов, конфига, сида, версий кэша данных, dev-метрики и buckets ошибок: span miss, neutral default, confusion pairs, needs_adjudication.

## 7. Stop/go
GO: macro-F1 на новом dev растёт относительно P2, измеренного на том же dev; нет нулевого per-class recall, neutral FPR не деградирует. STOP: OOM/нестабильность обучения; candidate хуже P2 на том же dev без нового обоснованного эксперимента; любое касание locked при подборе. Старый numeric P2 score не является gate для нового corpus. 0.70 — цель, не гарантия.

## 8. Явные исключения
Не ансамбли, не QLoRA, не старый synthetic training, не locked tuning, не SystemOne-контекст вместо размеченного документа.
