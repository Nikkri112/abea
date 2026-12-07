# JEV: преобразование архитектуры и дообучение весов

**Scope:** исследование способов улучшить текущий RU ABSA emotion result без изменения production. Дата: 2026-11-26. Production/config/tests не менялись; training/inference новых моделей не запускались.

## Краткий вывод

**Преобразование весов возможно, но не является само по себе решением качества.** Наиболее перспективны:

1. **RU-JEV 307M custom scorer → frozen/head или LoRA** на новых aspect-conditioned русских данных.
2. **Bespoke-Nimble-9B + Qwen3.5-9B → PEFT/LoRA**, затем merge/quantization, если RU-JEV не справляется.
3. **Frozen encoder + маленькая 7-class head** как дешёвая альтернатива LoRA 9B.

**Full fine-tune 9B на текущем железе — NO-GO. Простое конвертирование GGUF или усреднение весов разных моделей качества не даст.**

## Почему проблема не только в формате

P2 на held-out:

- emotion accuracy: 73/101;
- ошибки: 28/101;
- `neutral → anger`: 13;
- `neutral → joy`: 13;
- `anger → neutral`: 2;
- 27 из 28 ошибок — entity-aspects.

Это указывает на доменную ошибку aspect-conditioned author attribution: модель приписывает автору эмоции участников или реагирует на негативное событие. Поэтому цель дообучения — **aspect-conditioned author-emotion на русских новостях**, а не абстрактное «улучшение JEV».

Текущий macro-F1 P2 = **0.512858**, ECE = **0.137150**. Held-out support: `neutral=91`, `anger=7`, `joy=3`; остальные четыре класса имеют zero support. Полный 7-class macro-F1 на этой выборке не измерим.

## Варианты

### 1. RU-JEV 307M — рекомендуемый первый путь

Факты:

- ModernBERT 307M + отдельная `head.safetensors` + calibration;
- каждая пара `(context, option)` оценивается scalar linear head;
- MIT;
- Russian-first;
- stock zero-shot pipeline создаёт случайную head, поэтому нужен официальный custom scorer и released head.

Практический путь:

1. Запустить официальный scorer без дообучения на независимом dev-set.
2. Заморозить encoder и обучить только decision head.
3. Если underfitting — LoRA/последние слои; full FT только после доказанной необходимости.

Почему подходит: маленькая модель, открытые веса/head/training code, можно обучить и откалибровать на ограниченном корпусе без 9B full FT.

Ограничение: RuReviews/Georeview sentiment ≠ aspect-conditioned ABSA; новые ABSA labels и повторная calibration обязательны.

Источники:

- [RU-JEV model card](https://huggingface.co/besktech/ru-jev/blob/526577b4d3643b6c4796f753d76b8a197d7868b7/README.md)
- [HF manifest](https://huggingface.co/api/models/besktech/ru-jev)
- [Training script](https://github.com/beskvladimir-create/ru-jev/blob/main/scripts/train.py)

### 2. Bespoke-Nimble-9B LoRA — запасной путь

Факты:

- Публичный PEFT LoRA adapter ≈165 MiB, `r=16`, `α=32` и отдельный Qwen3.5-9B base.
- Decision inference читает logits разрешённых answer-токенов, а не свободный JSON.
- Adapter/base заявлены Apache-2.0.
- Текущий Ollama `q4_K_M` — GGUF inference format, **не bitsandbytes NF4 training format**.

Практический путь:

```text
HF base + Nimble adapter
  → PEFT/LoRA на новых русских ABSA-данных
  → merge в HF
  → конвертация в GGUF
  → проверка System One decision contract
```

На текущем железе начинать только с условного пилота:

- `r=4`, `seq=512`, `microbatch=1`;
- NF4 + double quantization;
- BF16 compute;
- gradient checkpointing;
- ограниченные q/v targets;
- реальный memory benchmark до полного training run.

Не увеличивать rank/seq после OOM. Если r4/seq512 не помещается даже после ограничения targets и 8-bit optimizer — остановиться или выбрать RU-JEV.

Официальный trainer создаёт новый LoRA и требует согласования training/inference contract; продолжение именно released adapter нельзя считать turnkey без проверки.

Источники:

- [Bespoke-Nimble-9B HF card](https://huggingface.co/bespokelabs/Bespoke-Nimble-9B)
- [adapter_config.json](https://huggingface.co/bespokelabs/Bespoke-Nimble-9B/blob/bd792f44ec8e265be861bfcdf4e05967ffe0e858/adapter_config.json)
- [Qwen3.5-9B base](https://huggingface.co/Qwen/Qwen3.5-9B/tree/c202236235762e1c871ad0ccb60c8ee5ba337b9a)
- [inference.py](https://huggingface.co/bespokelabs/Bespoke-Nimble-9B/blob/bd792f44ec8e265be861bfcdf4e05967ffe0e858/inference.py)
- [официальный trainer](https://github.com/bespokelabsai/nimble/blob/main/nimble/training/schema_train.py)
- [PEFT quantization](https://huggingface.co/docs/peft/main/en/developer_guides/quantization)

### 3. Frozen encoder + маленькая 7-class head

```text
context + aspect + aspect_type
  → frozen encoder
  → 7-class head / logistic regression / MLP
  → emotion + calibrated confidence
```

Плюсы: дешевле, проще обучить и откалибровать, меньше риск catastrophic forgetting. Минусы: Ollama System One hidden states не отдаёт, поэтому нужен отдельный HF-runtime.

Это хороший baseline перед LoRA: если простая head решает проблему, обучение 9B не нужно.

### 4. JevStyle-0.8B-Decision-v3

- Полный BF16 fine-tune 752M, `Qwen3_5ForCausalLM`, `trust_remote_code` не требуется.
- Доступны GGUF F16/Q8_0/Q4_K_M и MLX.
- Обычный Ollama chat не выдаёт typed decisions; нужен bundled `jev-score`.
- Заявленная поддержка русского, но фактическая Russian ABSA accuracy не доказана.
- Веса Apache-2.0, однако часть training data имеет restrictive/unclear terms — требуется аудит.

Источники:

- [JevStyle model card](https://huggingface.co/chaoliangUNSW/Jev-Style-0.8B-Decision-v3)
- [config.json](https://huggingface.co/chaoliangUNSW/Jev-Style-0.8B-Decision-v3/blob/78fa4dc83eba8e7d14b8f3e937f55e9d8070ca85/config.json)
- [GGUF card](https://huggingface.co/chaoliangUNSW/Jev-Style-0.8B-Decision-v3-GGUF/blob/0afb4d7b29dbcffd0ca7d3b6c37fac56430b0b99/README.md)

### 5. AutoTrust JEV-9B

- Полный BF16 backbone, PEFT LoRA, `adapter_vllm`, `head.safetensors`, calibration.
- System 1 требует 24-slot decision head: 2 noul + 6 score + 16 choice.
- English-centric corpus; Russian ABSA метрики не найдены.
- Обычный chat — System 2 без adapter, не typed decisions; нужен custom PyTorch/vLLM runtime.

Это возможный research-track, но не самый простой путь для текущей машины и русского домена.

Источники:

- [AutoTrust model card](https://huggingface.co/autotrust/AutoTrust-Decider-Mini-9B/blob/7ac669b8fb476ba926491e3d1c39f9330d68dbed/README.md)
- [HF canonical name](https://huggingface.co/api/models/autotrust/JEV-9B)
- [judge_config.json](https://huggingface.co/autotrust/AutoTrust-Decider-Mini-9B/blob/7ac669b8fb476ba926491e3d1c39f9330d68dbed/judge_config.json)

## Что не делать

### Не конвертировать ради конвертации

`GGUF → HF`, `GGUF → llama.cpp`, замена runtime не добавляет русской ABSA-информации в веса. Сначала дообучение/новые данные, затем export.

### Не смешивать веса разных моделей

Nimble 9B и RU-JEV 307M имеют разные backbone, тензоры, tokenizer, decision heads и calibration contracts. Weighted average не определён. Даже merge двух 9B допустим только при совпадении архитектуры/tokenizer/inference contract и требует отдельной оценки.

### Не делать full fine-tune 9B на этой машине

6141 MiB ≈ 5.997 GiB. Оценки без activations/CUDA/temp:

| Объект | Приблизительный объём |
|---|---:|
| 9B BF16 weights | 16.76 GiB |
| 9B FP32 weights | 33.53 GiB |
| 9B ideal 4-bit weights | 4.19 GiB |
| 9B mixed-precision AdamW full FT, 18 B/param | 150.87 GiB |
| 307M BF16 weights | 586 MiB |
| 307M mixed-precision AdamW full FT | 5.15 GiB |

Даже ideal 4-bit 9B оставляет лишь ≈1849 MiB на metadata, LoRA, optimizer, CUDA context, activations, logits и Windows overhead. Реальный fit не гарантирован.

Источники расчёта: [memory anatomy](https://huggingface.co/docs/transformers/main/en/model_memory_anatomy), [bitsandbytes quantization](https://huggingface.co/docs/transformers/main/en/quantization/bitsandbytes), [gradient checkpointing](https://huggingface.co/docs/transformers/main/en/grad_checkpointing).

## Данные: обязательное условие дообучения

Текущие 50 docs не подходят для безопасного fine-tuning: доминирует neutral, четыре класса отсутствуют. 20 all-neutral dev пригодны только как neutral false-positive stress slice.

Доступные корпуса нельзя механически превратить в target labels:

- CABSAR — aspect polarity, не emotions;
- RuOpinionNE — `POS/NEG`, не 7 emotions;
- CEDR — 5 emotions + no-emotion, без disgust и без aspect-conditioned labels.

Их можно использовать для **multi-task auxiliary pretraining**, но целевые aspect-emotion labels нужны отдельно.

Для измерения recall с приблизительной ошибкой ±10 п.п. требуется ориентировочно **97 независимых positives на класс**; ±5 п.п. — около **385**. Несколько mentions одного документа не считаются независимыми наблюдениями.

## Протокол эксперимента

1. Собрать новый корпус с положительными примерами всех классов и hard-neutral:
   - авторская оценка, не эмоции участников;
   - entity-aspects с латинскими именами;
   - отрицание, цитаты, неоднозначная атрибуция;
   - ориентир ~100 positives/class как стартовая измеримая цель, не гарантия качества.
2. Разделить train/dev/locked test **до augmentation**, по документам и near-duplicate/source groups.
3. Индексы/prototypes строить только по train; thresholds/calibration — только dev/calibration split.
4. Текущий 50-doc held-out оставить как legacy regression; для нового цикла подготовить новый locked test.
5. Выполнить RU-JEV baseline без обучения, затем head/LoRA.
6. Nimble QLoRA рассматривать только после реального memory benchmark и при недостатке RU-JEV.
7. Финальную оценку выполнить один раз на новом locked test.

Split guidance: [GroupShuffleSplit](https://scikit-learn.org/stable/modules/generated/sklearn.model_selection.GroupShuffleSplit.html).

## Acceptance criteria

Новый вариант принимается только если одновременно:

- `macro-F1 ≥ 0.70` на новом locked test;
- улучшение устойчиво по 3 seeds и по paired document bootstrap CI;
- не растёт neutral false-positive rate;
- ECE/Brier не ухудшается относительно P2 `0.137150`;
- aspect exact F1 не падает;
- `p95 ≤ 60 с/документ`;
- есть reproducible checkpoint/digest и отчёт.

**STOP:** OOM после r4/seq512 ограничений; CI пересекает ноль; прирост получен в основном за счёт neutral predictions; RU-JEV/retrieval не уступает 9B — выбрать более простой метод.

## Seam для проекта

Не переписывать CLI и benchmark. Добавить интерфейс:

```python
class EmotionClassifier(Protocol):
    def classify(self, context: str, aspect: str, aspect_type: str) -> Decision:
        ...
```

Адаптеры:

- `OllamaSystemOneClassifier` — текущий P2;
- `RuJevClassifier` — custom 307M scorer;
- `HfNimbleLoraClassifier` — дообученный 9B adapter;
- `RetrievalCalibratedClassifier` — retrieval/prototypes, если обучение не нужно.

JSON Schema, aspect extraction, JSONL/CSV sinks и benchmark runner остаются без изменений.

## Итоговая рекомендация

**Сначала новые данные и RU-JEV custom scorer/head. Затем LoRA. Nimble QLoRA — запасной путь после memory benchmark. Конвертация архитектуры или весов сама по себе не является ожидаемым источником прироста.**
