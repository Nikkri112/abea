# Gold-set inter-pass agreement (Pass A vs Pass B)

Pre-adjudication agreement only. No gold labels were created, no adjudication was performed, and neither pass is treated as ground truth.

## Scope and method

- Documents: **50**; candidates and both passes are hash-pinned below.
- Detection units are document × aspect ID; entity and theme denominators are separate. Theme status agreement covers all 12 theme aspects per document.
- Exact mention key: `(document_id, aspect_id, aspect_start, aspect_end)` with zero-based, end-exclusive code-point offsets.
- Overlap matching is one-to-one, restricted to the same document and aspect ID, with non-empty interval intersection; matching maximizes cardinality.
- Opinion and mention-emotion metrics use only one-to-one identical aspect-span keys. Opinion character/token F1 is pooled micro F1; tokens are whitespace-delimited.
- Mention-emotion and dominant-emotion Cohen's kappa use all 7 fixed emotion classes; kappa is undefined when `1-p_e=0`. Macro-F1 is the standard unweighted mean over emotion classes observed in either aligned label set; fixed-7 macro-F1 is also reported as a sensitivity metric.
- Confidence is not an agreement label. ECE is not computed because adjudicated gold does not exist.

## Input validation

| Pass | Rows | Unique docs | Schema errors | Row review flags | Aspect review flags | Mention review flags |
|---|---:|---:|---:|---:|---:|---:|
| pass a | 50 | 50 | 0 | 1 | 1 | 1 |
| pass b | 50 | 50 | 0 | 0 | 0 | 0 |

## Overall detection

| Scope | A positives | B positives | Matched | A→B P/R/F1 | B→A P/R/F1 | Symmetric micro F1 | A-only | B-only |
|---|---:|---:|---:|---|---|---|---:|---:|
| entity | 93 | 93 | 93 | 1.000 / 1.000 / 1.000 | 1.000 / 1.000 / 1.000 | 1.000 | 0 | 0 |
| theme | 14 | 8 | 8 | 0.571 / 1.000 / 0.727 | 1.000 / 0.571 / 0.727 | 0.727 | 6 | 0 |

Theme document×aspect status agreement: **594/600 (0.990)**; disagreements: **6**.

## Mention spans

| Match | Scope | A mentions | B mentions | Matched | Unmatched A/B | A→B P/R/F1 | B→A P/R/F1 | Symmetric micro F1 |
|---|---|---:|---:|---:|---|---|---|---|
| exact | overall | 111 | 103 | 103 | 8/0 | 0.928 / 1.000 / 0.963 | 1.000 / 0.928 / 0.963 | 0.963 |
| exact | entity | 93 | 93 | 93 | 0/0 | 1.000 / 1.000 / 1.000 | 1.000 / 1.000 / 1.000 | 1.000 |
| exact | theme | 18 | 10 | 10 | 8/0 | 0.556 / 1.000 / 0.714 | 1.000 / 0.556 / 0.714 | 0.714 |
| overlap | overall | 111 | 103 | 103 | 8/0 | 0.928 / 1.000 / 0.963 | 1.000 / 0.928 / 0.963 | 0.963 |
| overlap | entity | 93 | 93 | 93 | 0/0 | 1.000 / 1.000 / 1.000 | 1.000 / 1.000 / 1.000 | 1.000 |
| overlap | theme | 18 | 10 | 10 | 8/0 | 0.556 / 1.000 / 0.714 | 1.000 / 0.556 / 0.714 | 0.714 |

## Opinion spans (aligned aspect mention keys only)

| Scope | Aligned n | Exact span | Exact rate | Character micro P/R/F1 | Token micro P/R/F1 | Mean pairwise char F1 |
|---|---:|---:|---:|---|---|---:|
| overall | 103 | 100 | 0.971 | 1.000 / 0.998 / 0.999 | 0.999 / 0.998 / 0.998 | 0.997 |
| entity | 93 | 91 | 0.978 | 1.000 / 1.000 / 1.000 | 0.999 / 0.999 / 0.999 | 1.000 |
| theme | 10 | 9 | 0.900 | 1.000 / 0.980 / 0.990 | 1.000 / 0.981 / 0.990 | 0.970 |

## Mention emotion (aligned identical aspect-span keys)

| Scope | n | Raw agreement | Disagreements | Cohen κ (7-class) | A→B macro-F1 | B→A macro-F1 | Fixed-7 macro-F1 A→B/B→A |
|---|---:|---:|---:|---:|---:|---:|---:|
| overall | 103 | 103/103 (1.000) | 0 | 1.000 | 1.000 | 1.000 | 0.429/0.429 |
| entity | 93 | 93/93 (1.000) | 0 | 1.000 | 1.000 | 1.000 | 0.429/0.429 |
| theme | 10 | 10/10 (1.000) | 0 | 1.000 | 1.000 | 1.000 | 0.286/0.286 |

Overall mention-emotion confusion counts (rows A, columns B):

| A \ B | joy | sadness | fear | anger | surprise | disgust | neutral | Total |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| joy | 3 | 0 | 0 | 0 | 0 | 0 | 0 | 3 |
| sadness | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| fear | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| anger | 0 | 0 | 0 | 7 | 0 | 0 | 0 | 7 |
| surprise | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| disgust | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| neutral | 0 | 0 | 0 | 0 | 0 | 0 | 93 | 93 |

## Aspect dominant emotion

| Scope | Both-mentioned n | Raw agreement | Disagreements | Cohen κ (7-class) | A-only mentioned | B-only mentioned |
|---|---:|---:|---:|---:|---:|---:|
| overall | 101 | 101/101 (1.000) | 0 | 1.000 | 6 | 0 |
| entity | 93 | 93/93 (1.000) | 0 | 1.000 | 0 | 0 |
| theme | 8 | 8/8 (1.000) | 0 | 1.000 | 6 | 0 |

## Status disagreements and reason codes

| Scope | Document×aspect n | Agreement | Disagreements | Rate |
|---|---:|---:|---:|---:|
| overall | 693 | 687 | 6 | 0.991 |
| entity | 93 | 93 | 0 | 1.000 |
| theme | 600 | 594 | 6 | 0.990 |

| Reason code | Count |
|---|---:|
| status_disagreements:a_mentioned_b_not_mentioned | 6 |
| status_disagreements:both_mentioned | 101 |
| status_disagreements:both_not_mentioned | 586 |
| mention_span:exact_match | 103 |
| mention_span:overlap_match_but_not_exact | 0 |
| mention_span:unmatched_a_exact | 8 |
| mention_span:unmatched_b_exact | 0 |
| mention_span:unmatched_a_overlap | 8 |
| mention_span:unmatched_b_overlap | 0 |
| opinion_span:exact_opinion_span | 100 |
| opinion_span:different_opinion_span | 3 |
| mention_emotion:emotion_agreement | 103 |
| mention_emotion:emotion_disagreement | 0 |

## Confidence distributions

| Pass | Level | n | Mean | Median | p25 | p75 | Min | Max | Low-confidence n/rate |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| pass a | mention_confidence | 111 | 0.934 | 0.950 | 0.930 | 0.960 | 0.580 | 0.990 | 1/0.009 |
| pass a | aspect_dominant_confidence | 107 | 0.933 | 0.950 | 0.930 | 0.960 | 0.580 | 0.990 | 1/0.009 |
| pass b | mention_confidence | 103 | 0.963 | 0.970 | 0.950 | 0.980 | 0.820 | 0.990 | 0/0.000 |
| pass b | aspect_dominant_confidence | 101 | 0.962 | 0.970 | 0.950 | 0.980 | 0.820 | 0.990 | 0/0.000 |

## Per-stratum counts and denominators

### Detection

| Stratum | Docs | Entity A/B/matched | Entity symmetric F1 | Theme A/B/matched | Theme symmetric F1 | Theme status agree/n |
|---|---:|---|---|---|---|---:|
| CABSAR/test | 5 | 14/14/14 | 1.000 | 1/1/1 | 1.000 | 60/60 |
| CABSAR/train | 20 | 45/45/45 | 1.000 | 7/4/4 | 0.727 | 237/240 |
| RuOpinionNE-2024/test | 5 | 4/4/4 | 1.000 | 0/0/0 | n/a | 60/60 |
| RuOpinionNE-2024/train | 15 | 24/24/24 | 1.000 | 5/3/3 | 0.750 | 178/180 |
| RuOpinionNE-2024/validation | 5 | 6/6/6 | 1.000 | 1/0/0 | n/a | 59/60 |

### Mention spans and aligned opinions

| Stratum | Exact A/B/matched | Exact sym F1 | Overlap A/B/matched | Overlap sym F1 | Opinion aligned/exact | Character micro F1 | Token micro F1 |
|---|---|---:|---|---:|---:|---:|---:|---:|
| CABSAR/test | 15/15/15 | 1.000 | 15/15/15 | 1.000 | 15/15 | 1.000 | 1.000 |
| CABSAR/train | 54/51/51 | 0.971 | 54/51/51 | 0.971 | 51/50 | 1.000 | 1.000 |
| RuOpinionNE-2024/test | 4/4/4 | 1.000 | 4/4/4 | 1.000 | 4/4 | 1.000 | 1.000 |
| RuOpinionNE-2024/train | 31/27/27 | 0.931 | 31/27/27 | 0.931 | 27/25 | 0.995 | 0.993 |
| RuOpinionNE-2024/validation | 7/6/6 | 0.923 | 7/6/6 | 0.923 | 6/6 | 1.000 | 1.000 |

### Emotion, dominant emotion, and status

| Stratum | Mention emotion n/agree/κ | Macro-F1 A→B/B→A | Fixed-7 macro-F1 A→B/B→A | Dominant n/agree/κ | Status disagree/n |
|---|---|---|---|---|---:|
| CABSAR/test | 15/15/1.000 | 1.000/1.000 | 0.286/0.286 | 15/15/1.000 | 0/74 |
| CABSAR/train | 51/51/1.000 | 1.000/1.000 | 0.286/0.286 | 49/49/1.000 | 3/285 |
| RuOpinionNE-2024/test | 4/4/n/a | 1.000/1.000 | 0.143/0.143 | 4/4/n/a | 0/64 |
| RuOpinionNE-2024/train | 27/27/1.000 | 1.000/1.000 | 0.429/0.429 | 27/27/1.000 | 2/204 |
| RuOpinionNE-2024/validation | 6/6/n/a | 1.000/1.000 | 0.143/0.143 | 6/6/n/a | 1/66 |

### Confidence counts by stratum

| Stratum | Pass | Mention conf n/mean/low | Dominant conf n/mean/low |
|---|---|---|---|
| CABSAR/test | pass a | 15/0.932/0 | 15/0.932/0 |
| CABSAR/test | pass b | 15/0.945/0 | 15/0.945/0 |
| CABSAR/train | pass a | 54/0.944/0 | 52/0.944/0 |
| CABSAR/train | pass b | 51/0.972/0 | 49/0.971/0 |
| RuOpinionNE-2024/test | pass a | 4/0.970/0 | 4/0.970/0 |
| RuOpinionNE-2024/test | pass b | 4/0.980/0 | 4/0.980/0 |
| RuOpinionNE-2024/train | pass a | 31/0.905/1 | 29/0.902/1 |
| RuOpinionNE-2024/train | pass b | 27/0.947/0 | 27/0.947/0 |
| RuOpinionNE-2024/validation | pass a | 7/0.966/0 | 7/0.966/0 |
| RuOpinionNE-2024/validation | pass b | 6/0.985/0 | 6/0.985/0 |

## Hashes and output integrity

- Script SHA-256: `ca26375362abc9f96a2a9919b47792b1c6cf300b6bdc34e67c1569d0b74d26eb`
- Output JSON SHA-256: `c4799391461ec28ae934029aa390049196148357abe490e3de469a9a81d91446`
- Pass A manifest SHA-256: `d63a5cec02001e80fba56ccdf211f014f6c377982e3d25296859d91a944ae023`
- Pass B manifest SHA-256: `85797734af6f62258d003c55e82635d5dc41268520a0fe79db2bb6d13acc9d6b`
- Candidates SHA-256: `5d1e8ad23f206a383f719141e75e18e7569df93046fbc8ca3f37a3102174d30b`
- Guide SHA-256: `eb043e80161fb87da464811fd78744764db5edfcaef4d2cb95b55d16ae2ee100`
- Combined input-manifest SHA-256: `c2bcc935738a6f3a4cc22215affb1595525c1ea2d2a1888b9ab8d4e1e7575c9a`
- Integrity: aggregate/counts/reason codes/hashes only; no raw texts, quotes, document IDs, or label rows.

### Batch hashes

| Pass | File | Rows | Bytes | SHA-256 |
|---|---|---:|---:|---|
| pass a | pass-a/batch-01.jsonl | 5 | 19203 | `33392b177c7c8d09d8b2cb469f4be29b546b900897d7eb426e7fc95e8227706d` |
| pass a | pass-a/batch-02.jsonl | 5 | 20340 | `22d3c6719c95815c47658d0237fb846c941e678840be3b6e35da0c0aea3e2821` |
| pass a | pass-a/batch-03.jsonl | 5 | 22458 | `91944f7e673a2dab5e6187a027e2e65296f842585603555bb7764a8f54ef2ac6` |
| pass a | pass-a/batch-04.jsonl | 5 | 25583 | `690d2d005c88eceb89c731e6686f56485317b5c4fde82fea28565dbd625fdec5` |
| pass a | pass-a/batch-05.jsonl | 5 | 21686 | `6b88a7a5adbdec0cd32ad854fa4f85260308b9ca52b4de5c30f46debcbc8114c` |
| pass a | pass-a/batch-06.jsonl | 5 | 23434 | `481505763bd17bb577290aac86466f52cfd416a75358281c462d590bcdaacf86` |
| pass a | pass-a/batch-07.jsonl | 5 | 20296 | `4ecdf46c6abc93603bd50a01ae9d96c8d05c3f2b3edfa9942f723b395e3198fc` |
| pass a | pass-a/batch-08.jsonl | 5 | 18929 | `510af84d945189f36e44cdeee08057cd7d268cf9fb37aa55c14e0f3d268cd448` |
| pass a | pass-a/batch-09.jsonl | 5 | 24959 | `60664a47046d3fe3e0c8479398bbee3a8983adb29296f78af2e2be0bfb99dac2` |
| pass a | pass-a/batch-10.jsonl | 5 | 24969 | `ba7ee7104ae8690b351c7790af7d2efa593bcc0985990dbf063ddb406c18071f` |
| pass b | pass-b/batch-01.jsonl | 5 | 19394 | `15f29138efbe1c9551942d0f6af24a1765eac0c2e80a61be75b2ef9bf19cd31f` |
| pass b | pass-b/batch-02.jsonl | 5 | 20443 | `c53d8fc5b8976693627b9b42cd86121304cf1828459e2be029f08fb572555dc9` |
| pass b | pass-b/batch-03.jsonl | 5 | 20407 | `49b739690856abdfc9e340e6152f941de8535f0384fcd7ade0b3e7ec3cdbb188` |
| pass b | pass-b/batch-04.jsonl | 5 | 23716 | `93ab4ecabedad8d774c0516ce94e92550eee64c5bdc343a778aa315b7fad9b0d` |
| pass b | pass-b/batch-05.jsonl | 5 | 21667 | `15b74c6858b42984fb5734d4931a6ab0993871cdd3916e4a0fea3027bd5f602f` |
| pass b | pass-b/batch-06.jsonl | 5 | 23491 | `6c00af41d53368f01bb00c39b97e40946c605d1e8c9f66a3ed4c21405370a24c` |
| pass b | pass-b/batch-07.jsonl | 5 | 16354 | `0fa93d8e311d85d2aff4b4f8bb58b152074ea536fa4912c9262810752d3cb691` |
| pass b | pass-b/batch-08.jsonl | 5 | 18845 | `b15303bbe036eccdadc6ef490abed3a2015c208da3943ddd3977d789d2bb52fc` |
| pass b | pass-b/batch-09.jsonl | 5 | 24401 | `c964f20bbd9a973c22bdb6fc0a44d42351b247be5ddbd477cd89791c11d4991a` |
| pass b | pass-b/batch-10.jsonl | 5 | 24992 | `a9aca72ef3108bdcdf3818f6ebcd915eef86925272fc638488fef9ed5d61eb32` |
