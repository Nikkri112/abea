# RU-JEV head trainer: implementation and memory smoke

**Status:** DONE — external trainer implemented, actual 2×7 backbone smoke PASS. Fitting not run.

## Implementation

- Script: `C:\Users\nikki\AppData\Local\absea-emotion\runtime\ru-jev\head_trainer.py`
- SHA-256: `d1cf518a63d1a5b9447415fd7761358046c078120dc9750a5a67bf9ffc8a1be5`
- Uses official pinned backbone, production P2 criteria and official serve state serialization.
- Precomputes first-token embeddings under `torch.no_grad()`.
- Grouped 7-option softmax cross-entropy.
- Fitting is possible only with explicit `--mode fit --allow-fit`.
- Outputs head.pt/head.safetensors, metrics and candidate directory via hardlinks.
- No production/config/tests/gold changes.

## Actual smoke command

```powershell
$env:HF_HUB_OFFLINE='1'
$env:TRANSFORMERS_OFFLINE='1'
$model='C:\Users\nikki\AppData\Local\absea-emotion\cache\models\ru-jev\526577b4d3643b6c4796f753d76b8a197d7868b7'
$gold='C:\Users\nikki\AppData\Local\absea-emotion\cache\ru-jev-synthetic-train\gold.jsonl'
$out='C:\Users\nikki\AppData\Local\absea-emotion\cache\ru-jev-head-smoke'
& 'C:\Users\nikki\AppData\Local\absea-emotion\runtime\ru-jev\venv\Scripts\python.exe' `
  'C:\Users\nikki\AppData\Local\absea-emotion\runtime\ru-jev\head_trainer.py' `
  --gold $gold --model-dir $model --output-dir $out --mode smoke
```

## Observed result

- examples: 2
- context+option pairs: 14
- embedding shape: **[2, 7, 768]**
- finite embeddings: **true**
- backbone gradients: **false**
- precompute elapsed: **1211.846 ms**
- working set: not available through the attempted Windows API; no memory amount is claimed
- fitting: **NOT RUN**
- model SHA-256: `7e07664cf8bb677a9285a034c73920cc96853c0aebdc885e10e3b98812e3596d`
- gold SHA-256: `f3ea21a581697f4cd3a6ae4ef383a7da68fab32130aae20e50b6c6ae6374abc1`

Evidence file: `C:\Users\nikki\AppData\Local\absea-emotion\cache\ru-jev-head-smoke\smoke-evidence.json`.

**Next:** fit only after all 350 synthetic examples pass independent validation. No quality claim is made from this smoke.
