# Dev prompt-profile experiment

## Scope and fixed protocol

- Run ID: `20261125T131440Z`. Dataset: external dev-consensus v1 only; 20 documents, 23 agreed mentioned aspects, 24 mentions.
- Input SHA-256: `27b35d111fe06bb39a6dac3daa59ee2b65a82d51832a6b8c6c6251bf7eacbaed`; consensus SHA-256: `2b95d363bae8d7b332f65cdd45dab53f50e8a3526bbd2d0844257090c85b52e1`. Only A/B agreed aspects present in that consensus were evaluated.
- Model: `nimble:9b-q4_K_M`; endpoint: `http://127.0.0.1:11434`; timeout: 180s per HTTP attempt; at most 3 attempts. Each mention received one raw `/v1/systemone` request with its sentence context, aspect, and aspect type.
- Supported gold classes: neutral. Support: neutral=24.
- Held-out gold was not read or evaluated. Prompts and the selection rule were fixed before inference; no post-result prompt tuning was performed.

Profiles: **P0** = current production; **P1** = author-only + neutral-by-default with explicit editorial cues retained; **P2** = strict explicit author lexical cues with participant/attributed language excluded. Full prompts are in the external manifest.

Selection rule: Pre-registered: highest mention accuracy, then supported-class macro-F1; if both tie, fixed simplicity/author-rule order P2 > P1 > P0. ECE, coverage, and latency are reported but are not selection criteria.

## Mention-level aggregate

| Profile | Support | Accuracy | Supported-class macro-F1 | ECE | Coverage | Low-confidence | p50 latency, ms | p95 latency, ms |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| P0 | 24 | 0.625000 | 0.769231 | 0.357739 | 0.916667 | 2 | 473.033 | 492.401 |
| P1 | 24 | 0.708333 | 0.829268 | 0.360180 | 0.875000 | 3 | 508.056 | 522.872 |
| P2 | 24 | 0.750000 | 0.857143 | 0.319496 | 0.875000 | 3 | 513.793 | 523.056 |

## Per-class aggregate

### P0

| Class | Gold support | Predicted | Precision | Recall | F1 |
|---|---:|---:|---:|---:|---:|
| joy | 0 | 2 | 0.000000 | NOT_AVAILABLE | 0.000000 |
| sadness | 0 | 0 | NOT_AVAILABLE | NOT_AVAILABLE | NOT_AVAILABLE |
| fear | 0 | 0 | NOT_AVAILABLE | NOT_AVAILABLE | NOT_AVAILABLE |
| anger | 0 | 7 | 0.000000 | NOT_AVAILABLE | 0.000000 |
| surprise | 0 | 0 | NOT_AVAILABLE | NOT_AVAILABLE | NOT_AVAILABLE |
| disgust | 0 | 0 | NOT_AVAILABLE | NOT_AVAILABLE | NOT_AVAILABLE |
| neutral | 24 | 15 | 1.000000 | 0.625000 | 0.769231 |

### P1

| Class | Gold support | Predicted | Precision | Recall | F1 |
|---|---:|---:|---:|---:|---:|
| joy | 0 | 2 | 0.000000 | NOT_AVAILABLE | 0.000000 |
| sadness | 0 | 0 | NOT_AVAILABLE | NOT_AVAILABLE | NOT_AVAILABLE |
| fear | 0 | 0 | NOT_AVAILABLE | NOT_AVAILABLE | NOT_AVAILABLE |
| anger | 0 | 5 | 0.000000 | NOT_AVAILABLE | 0.000000 |
| surprise | 0 | 0 | NOT_AVAILABLE | NOT_AVAILABLE | NOT_AVAILABLE |
| disgust | 0 | 0 | NOT_AVAILABLE | NOT_AVAILABLE | NOT_AVAILABLE |
| neutral | 24 | 17 | 1.000000 | 0.708333 | 0.829268 |

### P2

| Class | Gold support | Predicted | Precision | Recall | F1 |
|---|---:|---:|---:|---:|---:|
| joy | 0 | 2 | 0.000000 | NOT_AVAILABLE | 0.000000 |
| sadness | 0 | 0 | NOT_AVAILABLE | NOT_AVAILABLE | NOT_AVAILABLE |
| fear | 0 | 0 | NOT_AVAILABLE | NOT_AVAILABLE | NOT_AVAILABLE |
| anger | 0 | 4 | 0.000000 | NOT_AVAILABLE | 0.000000 |
| surprise | 0 | 0 | NOT_AVAILABLE | NOT_AVAILABLE | NOT_AVAILABLE |
| disgust | 0 | 0 | NOT_AVAILABLE | NOT_AVAILABLE | NOT_AVAILABLE |
| neutral | 24 | 18 | 1.000000 | 0.750000 | 0.857143 |

## Winner

**P2**. P2 had the highest mention accuracy; no tie-break was needed.

This choice uses only the dev aggregate above and the pre-registered tie-break. It is not a held-out result.

## Limitation

All consensus mentions are neutral, so this experiment measures false-positive emotion suppression and neutral classification only. It cannot establish quality for joy, sadness, fear, anger, surprise, or disgust. No held-out follow-up was run by this task.
