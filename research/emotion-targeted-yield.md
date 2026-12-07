# Emotion-targeted diagnostic yield

- Documents: **60**, aspects **854**, mentioned aspects **140**, mentions **141**.
- Actual author-emotion counts: `{'neutral': 136, 'joy': 4}`.
- Low-confidence aspect aggregates: 0.
- Merged SHA-256: `884027e0019584713d1ac8c66b9aa9b15d004e8c47b1ee2aee04f427ebca72bb`.
- All 12 batches present; exact offsets/quotes/containment, 12 themes/document, enums/confidence and aggregate/tie-break **PASS**.
- BOM normalized in merged file for: `['batch-08.jsonl']`.
- This is diagnostic annotation, **not training gold**.

## Cue → actual author-emotion yield

| Cue | Docs | Mentioned aspects | Actual emotions | Docs with target emotion | Docs with any non-neutral |
|---|---:|---:|---|---:|---:|
| joy | 10 | 24 | `{'neutral': 24}` | 0 | 0 |
| sadness | 10 | 27 | `{'neutral': 27}` | 0 | 0 |
| fear | 10 | 15 | `{'neutral': 14, 'joy': 1}` | 0 | 1 |
| anger | 10 | 28 | `{'neutral': 28}` | 0 | 0 |
| surprise | 10 | 24 | `{'neutral': 24}` | 0 | 0 |
| disgust | 10 | 22 | `{'neutral': 19, 'joy': 3}` | 0 | 1 |

**Decision:** real-news targeting has low author-emotion yield; proceed with synthetic training-only pilot and keep real data for evaluation. No training or locked evaluation has run.
