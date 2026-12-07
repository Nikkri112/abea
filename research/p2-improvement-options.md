# research/p2-improvement-options.md

## Задача и ограничения
Read-only анализ путей превзойти P2 baseline 0.535 (blind dev, task-115): макро-F1 0.535488, accuracy 0.616822, ECE 0.195027, aspect exact F1 0.995434; 80 doc / 107 aspects, 1 разметчик, agreement NOT_AVAILABLE, disgust support = 0 (все 7 классов недостижимы, all-7 claim запрещён).
Разрыв до цели 0.70: +0.1645 макро-F1. На старой held-out Q4 P2 = 0.512858 (разрыв 0.1871).
Ограничения: не запускать inference/training, не использовать reserve, не менять production/config; только цифры из research/*.md.

## STATUS: где теряется качество
Confusion (строки gold, столбцы pred, 107 aspectos): anger→neutral 12, neutral→anger 6, neutral→surprise 4, neutral→sadness 1, neutral→fear 1, joy→neutral 3. Per-class F1: surprise 0.308, anger 0.522, fear 0.500, sadness 0.545, joy 0.625, neutral 0.713. Aspect detection практически решён (FP=1, отвергнутый ревьюером аспект) — весь рост в классификации эмоции.
Confidence: ECE 0.195; бины 0.7–1.0 дают точность 0.47–0.80 при confidence 0.744–0.945 — избыточная конфидентность.
Q4/Q8 (старое золото, 50 doc): Q4 0.433193/ECE 0.210947; Q8 0.456696/ECE 0.257487 (+0.0235 макро-F1, хуже ECE); Q8 детерминизм не измерялся (1 run). P2 с Q8 на blind dev не запускался.
RU-JEV: zero-shot хуже P2 (CEDR макро-F1 0.165476, neutral FPR 0.833); дообученный head: acc 0.8218/ECE 0.0672 лучше P2, но макро-F1 0.3744 < 0.5129 — не принят. Reserve task-140: P2 макро-F1 0.311099 FAIL, согласие судей по эмоции 3/44 = 0.068 — шумная ссылка, не используется.

## RECOMMENDATION: ≤3 эксперимента в порядке приоритета

### 1. Document context (first)
`--classification-context document` уже реализован (opt-in, default sentence не меняется): полный документ + все mentions аспекта вместо sentence-окна. Гипотеза: вернёт авторские привлечения, обрезанные sentence-контекстом; основные ошибки — привязка эмоции к сущности (anger→neutral, neutral→anger/surprise).
Ожидание: рост макро-F1/accuracy на anger, fear, surprise, sadness. Это **метка/F1, не калибровка** — ECE может не улучшиться; про ECE не утверждать.
Fresh validation: один run на свежем dev-срезе (не blind dev, не locked), повтор на втором срезе перед сменой default; параметров нет, подбора нет. Резерв не используется по условию задачи.

### 2. Q8 на blind dev (second)
Одна инференсная пара Q8_0 vs сохранённые P2 q4_K_M на тех же 80 doc / 107 aspects. Гипотеза: перенос плюса +0.0235 макро-F1 со старого золота.
Ожидание: макро-F1 +0.02–0.03, недостаточно для 0.70 в одиночку; ECE может ухудшиться (как на старом золоте). Детерминизм Q8 измерить повтором на том же срезе; не выбирать Q8 в production по одному run (D-Q1/D-Q2). Риски: больше RAM/offload, p95 5.6 с vs ~3.7–4.6 с, та же базовая модель → коррелированные ошибки.

### 3. Точный output-level ensemble и/или калибровка (third, только после 1–2)
Комбинировать точные outputs Q4+Q8 на уровне aspect (confidence-взвешенное голосование эмоция+confidence) или temperature/Platt калибровку confidence.
Критическое различие: калибровка чинит **ECE (надёжность confidence), но не меняет argmax-метки без правила решения** («< τ → neutral»), поэтому калибровка одна **не поднимает макро-F1**; правило решения меняет coverage и валидируется по макро-F1, не по ECE.
Ожидание: ensemble может снизить флипы anger↔neutral где Q4≠Q8 (потолок низок — одна модель, коррелированные ошибки); калибровка+selective prediction — возможный рост макро-F1 за счёт покрытия со снижением coverage.
Fresh validation: веса/порог/температура только на отдельном calibration-срезе; измерение макро-F1 + ECE на fresh held-out; coverage отдельной метрикой. Запрет: fit и eval на одном срезе (blind dev/reserve) — leakage.

## TRADE_OFFS
- Document context: без новых данных/обучения, обратная совместимость, но выше latency/VRAM (оба тега уже с offload на 6.14 GiB) и риск размытия аспект-сигнала; эффект не подтверждён цифрами.
- Q8: самый дешёвый эксперимент (один run, код не меняется), но прирост мал, детерминизм неизвестен, не закрывает 0.70.
- Ensemble/калибровка: наибольший концептуальный потолок, но требует fresh calibration/validation сплитов, иначе leakage; выгода ансамбля одной модели ограничена.
- Общее: ни один эксперимент не обещает 0.70 (разрыв +0.1645); структурный рычаг — исправление anger↔neutral и данные под disgust.

## RISKS
1. Leakage: подбор порогов/весов на blind dev и оценка там же завышает качество; нужны непересекающиеся fit/eval/locked срезы.
2. Reference noise: single annotator на dev и согласие судей 3/44 на reserve — макро-F1 недточен.
3. Среда: 6.14 GiB VRAM, CPU/GPU offload уже по умолчанию; документ-контекст и Q8 усилят pressure/latency.
4. Ожидания: путь prompt/inference-time исчерпан; без новых aspect-level author-emotion данных цель 0.70 не имеет подтверждённого пути; P2 frozen до fresh dev evidence.

## ACCEPTANCE
Документ принят, если: файл research/p2-improvement-options.md существует, ≤120 строк, только read-only утверждения и ссылки на research/*; ровно ≤3 эксперимента с гипотезой, ожидаемой метрикой (макро-F1 против ECE), требованием fresh validation и отказом от reserve; нет цифр от нового inference/training; production/config не изменены; записано, что P2 remains frozen pending fresh dev evidence.
