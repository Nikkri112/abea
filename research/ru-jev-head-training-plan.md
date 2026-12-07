# RU-JEV frozen-backbone decision-head plan

**Status:** PLANNED, запускается только после synthetic data gate.

## Цель

Обучить только decision head поверх замороженного RU-JEV backbone, не меняя backbone, tokenizer или System One output contract.

## Почему precompute

- 350 synthetic examples ×7 options = 2 450 пар `(context+aspect, emotion option)`.
- Backbone выполняется один раз в `eval/no_grad` режиме; activations и gradients backbone не хранятся.
- Полученные first-token embeddings сохраняются во внешний cache.
- Linear head обучается отдельно на CPU; GPU/9B fine-tune не нужен.

## Training contract

1. State и criteria строятся по production P2 format: text+aspect и 7 emotion descriptions.
2. Для каждого example формируются 7 pairs; scores одной группы нормализуются softmax.
3. Loss — grouped cross-entropy по gold emotion; backbone frozen.
4. Старт — released linear head; fitting только её weight/bias.
5. Synthetic train/dev split стратифицирован по классу и группам шаблонов/entities.
6. Real 20-doc dev-consensus используется только для neutral-FPR selection/calibration, не для fitting.
7. Current 50-doc held-out не используется до финального candidate selection.

## Outputs

External versioned directory с исходными config/tokenizer/backbone references, новой `head.pt`, `head.safetensors`, `calibration.json`, training metrics и SHA-256. Для inference используется тот же официальный RU-JEV server с `RU_JEV_MODEL` на candidate directory.

## Gates

- Synthetic validation: ≥12/14 independent agreement, 14/14 exact offsets, все классы покрыты.
- Scale: 50 accepted examples/class.
- Synthetic dev: macro-F1 выше trivial neutral baseline; per-class support сохранён.
- Real neutral-FPR: не хуже P2 `FPR=0.25`, neutral recall не ниже `0.75`.
- Только после этих gates — одна locked evaluation на существующем 50-doc regression set с явной пометкой, что там поддержаны только neutral/anger/joy.

## Ограничения

Synthetic macro-F1 не является proof real-news качества. Полный 7-class production claim требует нового real-news locked test с положительными примерами всех классов.
