# Synthetic author-emotion train plan

**Status:** IN_PROGRESS. Synthetic data разрешены только для train; real news остаются для dev/locked evaluation.

## Почему synthetic

Real-news targeted pilot показывает низкий author-emotion yield: даже lexical cues обычно относятся к участникам или событию, а не к оценке автора. Поэтому для supervised head training используются явно synthetic news-style примеры с прямой авторской/редакционной эмоцией. Это не изменение определения эмоций и не подмена evaluation.

## Pilot

- 14 examples: по 2 на каждый класс `joy/sadness/fear/anger/surprise/disgust/neutral`.
- Каждый example — один аспект и один opinion span, один из 12 theme aspects или реалистичный entity-aspect.
- Текст — короткая русская новостная/editorial формулировка, 20–80 слов.
- Эмоция должна быть выражена самим автором/редакцией, не только участником или событием.
- Neutral включает hard cases: эмоция участника в цитате, отрицание, негативное событие без авторской оценки.

## Data contract

External files: `C:\Users\nikki\AppData\Local\absea-emotion\cache\ru-jev-synthetic-train`.

- `input.jsonl`: `document_id`, `text`, `aspect_id`, `aspect_type`, `aspect_label`; без gold emotion.
- `gold.jsonl`: те же ключи + `aspect_span`, `aspect_quote`, `opinion_span`, `opinion_quote`, `emotion`, `mentions[]`, `synthetic=true`, `provenance`.
- Offsets — zero-based/end-exclusive Unicode code points; quotes восстанавливаются точно; opinion span содержит aspect span.
- IDs могут содержать generation index, но generation label не используется как model input feature.
- Manifest фиксирует synthetic provenance, counts, hashes и validation evidence.

## Blind validation

Второй независимый annotator получает только text+aspect и taxonomy, не исходный label. Он заново выбирает author emotion и spans.

Scale gate:

1. 14/14 valid schemas и exact offsets/quotes/containment.
2. ≥12/14 independent emotion agreement.
3. Каждый класс имеет ≥2 accepted examples после review.
4. Нет systematic participant→author attribution errors.
5. Если gate не пройден, generation prompt исправляется до повторного pilot, а не масштабируется.

## Scale

После PASS: 50 accepted examples/class = 350 synthetic training examples. При нехватке accepted examples генерируется дополнительный batch с новыми entities/aspects; нельзя дублировать тексты или копировать один шаблон с заменой слов.

## Evaluation isolation

- Synthetic examples используются только в train/fit/calibration split, никогда в dev/locked test.
- Existing 20-doc dev-consensus остаётся neutral-FPR slice.
- Current 50-doc held-out остаётся legacy regression и не используется для обучения.
- Новый real-news locked test обязателен для любого production claim; synthetic dev metrics не достаточны.
