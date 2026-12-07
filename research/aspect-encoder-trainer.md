# Minimal last-2 aspect encoder trainer (task-94)

Дата: 2026-11-27. Статус: **DONE, research tooling only**. Реальный corpus training, human/pilot/dev/test-reserve inference/fitting и locked evaluation не запускались. Production `src/`, `config/`, README, DELIVERY-PLAN и чужие tools/tests, включая task-92, не изменялись.

## 1. Реализованный seam

- `tools/aspect_encoder.py`: семь canonical labels; exact `aspect_span`/`aspect_quote` validation; reverse-span insertion `<aspect>…</aspect>` для всех mentions; overlap/empty guards; mean pool по `attention_mask`; train-only balanced class weights с нулевым весом при нулевом support; strict human-verified JSONL loader (locked/adjudication/missing или non-canonical label/missing human fields/duplicate и cross-split document×aspect keys отклоняются).
- `tools/train_aspect_encoder.py`: lazy torch/transformers imports, cached-only mmBERT, last-2+head freeze через существующий `configure_trainable_parameters`, batch 1, seq 256, `padding=max_length`, truncation, FP32 без autocast, AdamW `lr=1e-4, foreach=False`, fixed seed, gradient accumulation и bounded epochs/steps. Dev loop выдаёт per-class metrics, supported-class macro-F1, minimum supported recall, neutral FPR и error buckets. Best state выбирается по macro-F1, затем min recall; точная ничья сохраняет более ранний checkpoint.
- Для zero-support классов precision/recall/F1 = `null`; macro-F1 усредняется только по supported classes. Манифест явно содержит `supported_classes` и `all_classes_supported`. Real-data candidate gate отклоняет dev без gold support всех семи классов до загрузки torch. `neutral_fpr=null`, если нет neutral gold или нет non-neutral denominator.
- Сохраняются только `changed-weights.safetensors` (last-2 backbone + новая head), минимальный `config.json` и `manifest.json`; полный backbone, optimizer state и старые head/backbone копии не сохраняются. Manifest содержит base model SHA-256, data source hashes для real-data mode, seed, runtime, dev metrics/buckets, checkpoint history и hashes выходных weights/config.

Synthetic offline tests используют list-backed tensor и fake backbone без torch. Фактический torch запускался только из isolated encoder runtime.

## 2. Test-first и offline verification

Наблюдались ожидаемые RED на отсутствующих seams: сначала `ModuleNotFoundError` для marker module, затем отсутствующие `mean_pool`, labels/weights/loader и trainer module. После вертикальных реализаций каждый seam стал зелёным. Отдельный RED на zero-support regression дал 3 failures; после исправления metrics/gate — PASS.

Один расчёт expected macro-F1 в самом worked example был исправлен до независимо пересчитанного значения: для поддержанных joy/sadness/fear/neutral итог `7/12`, а не усреднение несуществующих классов.

Команды из `C:\Users\nikki\Downloads\absea`:

```powershell
& '.\.venv\Scripts\python.exe' -m pytest tests/test_aspect_encoder.py tests/test_train_aspect_encoder.py -q
# 20 passed in 0.10s

& '.\.venv\Scripts\python.exe' -m py_compile tools/aspect_encoder.py tools/train_aspect_encoder.py
# exit 0, no output

& '.\.venv\Scripts\python.exe' -m pytest -q
# 83 passed, 1 skipped in 1.22s
# SKIP tests/test_real_smoke.py: set ABSA_REAL_SMOKE=1 for local q4_K_M inference
```

Full suite запускался после финального metric fix. Никакие real-smoke flags не устанавливались.

Isolated torch mean-pool check (без модели и corpus):

```powershell
$env:HF_HUB_OFFLINE='1'
$env:TRANSFORMERS_OFFLINE='1'
& 'C:\Users\nikki\AppData\Local\absea-emotion\runtime\encoder\venv\Scripts\python.exe' -c "import torch; from tools.aspect_encoder import mean_pool; h=torch.tensor([[[1.,2.],[3.,4.],[90.,90.]],[[2.,4.],[80.,80.],[8.,12.]]]); m=torch.tensor([[1,1,0],[1,0,1]]); actual=mean_pool(h,m); expected=torch.tensor([[2.,3.],[5.,8.]]); torch.testing.assert_close(actual,expected); print('ISOLATED_TORCH_MEAN_POOL_PASS', actual.tolist())"
# ISOLATED_TORCH_MEAN_POOL_PASS [[2.0, 3.0], [5.0, 8.0]]
```

## 3. Один bounded self-contained invented smoke

Использованы четыре новых примера, встроенные в trainer и придуманные для task-94: 3 train (`joy`, `fear`, `anger`) и 1 invented dev (`joy`). Это не human gold, не corpus и не старый synthetic/locked. В каждом примере два mentions размечены по exact spans. Полные тексты и marked inputs сохранены в manifest; `data.sources={}` подтверждает отсутствие внешнего dataset.

Финальная exact command:

```powershell
$env:HF_HUB_OFFLINE='1'
$env:TRANSFORMERS_OFFLINE='1'
$env:HF_HUB_DISABLE_TELEMETRY='1'
$env:TOKENIZERS_PARALLELISM='false'
& 'C:\Users\nikki\AppData\Local\absea-emotion\runtime\encoder\venv\Scripts\python.exe' tools/train_aspect_encoder.py `
  --model-dir 'C:\Users\nikki\AppData\Local\absea-emotion\cache\models\ru-jev\526577b4d3643b6c4796f753d76b8a197d7868b7' `
  --output-dir 'C:\Users\nikki\AppData\Local\absea-emotion\runtime\encoder\trainer-smoke' `
  --smoke --epochs 1 --max-steps 1 --gradient-accumulation 4 --seed 94
# exit 0; status=INVENTED_SMOKE_PASS_NOT_QUALITY
```

До этого первый direct CLI запуск завершился `ModuleNotFoundError: tools` до загрузки модели и до создания output; direct-script import path исправлен. Первый technically completed smoke имел некорректный zero-support macro over 7 и был отклонён после review. Только собственный generated pre-fix output был удалён после exact path/file verification; финальный smoke перегенерирован с corrected metrics. Эти промежуточные результаты не используются как evidence качества.

Наблюдения финального run:

- base `model.safetensors` SHA256: `7e07664cf8bb677a9285a034c73920cc96853c0aebdc885e10e3b98812e3596d` (совпал с contract);
- trainable: **10,035,463**, backbone layers **20,21** + `nn.Linear(768,7)`;
- 1 epoch, **1 optimizer step**, 3 train forwards/backwards + 1 dev forward, batch 1, padded seq 256, accumulation 4;
- torch `2.8.0+cu128`, transformers `5.22.1`, NVIDIA GeForce RTX 4050 Laptop GPU;
- peak reserved **1,457,520,640 B**;
- weights SHA256 `9f53002be302ec06b6f55e79467dce2a4ef1ed951f5bb8172b45ae73d856d01f`;
- config SHA256 `022864775b3096a1d6c39aa60814fe27ca37bb786a51dff6ccb19558a4a5f64e`;
- joy-only invented dev: macro-F1 `1.0`, min supported recall `1.0`, `supported_classes=["joy"]`, `all_classes_supported=false`, `candidate_gate_eligible=false`, `neutral_fpr=null`; zero-support metrics все `null`.

**Эти метрики одного invented dev примера не являются quality/training claim и не candidate gate.**

Финальные artifacts:

```text
C:\Users\nikki\AppData\Local\absea-emotion\runtime\encoder\trainer-smoke\changed-weights.safetensors
C:\Users\nikki\AppData\Local\absea-emotion\runtime\encoder\trainer-smoke\config.json
C:\Users\nikki\AppData\Local\absea-emotion\runtime\encoder\trainer-smoke\manifest.json
```

Отдельная assertion-команда в isolated runtime проверила manifest bounds/metrics, exact three files, hashes и safetensors keys. Результат:

```text
FINAL_ARTIFACT_ASSERTIONS_PASS files=3 tensors=14 changed_backbone=12 layers=20,21 hashes=match gate=false
```

Всего 14 tensors: 12 backbone tensors только из layers 20/21 и два head tensors. Все 12 backbone tensors отличаются от corresponding cached base tensors; embeddings и остальные layers отсутствуют.

## 4. Завершение процессов и ограничения

После финальных проверок:

```text
ENCODER_TRAINER_PYTHON_PROCESSES=0
NVIDIA compute apps: пусто
nvidia-smi: 0 MiB used, 5920 MiB free
DSH background jobs: none
```

Ограничения / residual risks:

1. GPU проверен только на одной epoch/одном optimizer step и четырёх invented examples; sustained real-data training, fragmentation и качество не проверялись.
2. Real-data CLI и strict loader реализованы, но human-verified train/fresh blind dev files не существовали в scope и не запускались. Candidate selection на всех семи классах фактически не выполнялся.
3. Best-checkpoint selection и delta tensor scope проверены synthetic tests и artifact assertions; downstream restore/resume inference integration в задачу не входил.
4. Не проводились locked tuning/eval, calibration, P2 comparison, macro-F1 gate или вывод о достижении 0.70.
