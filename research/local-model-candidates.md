# research/local-model-candidates — lokalniee modeli Qwen3.5 (Ollama)

## STATUS
- `qwen3.5:9b` EST' v biblioteke Ollama i yavlyaetsya tagom `latest` semeistva qwen3.5. Provereno 2026-11-29 po istochnikam pervogo ruka: registry.ollama.com/library/qwen3.5:9b (27.8M skachaniy, obnovleno mesyac nazad). Model NE skachivana — proverka tolko chitatel'naya cherez registreestr.
- Imena dlya puxxa: `qwen3.5:9b` (alias `qwen3.5:latest`). Komanda: `ollama pull qwen3.5:9b`.
- Istochniki: registry.ollama.com (Ollama biblioteka); oficial'naya kartochka vevov: huggingface.co/Qwen/Qwen3.5-9B (Apache-2.0).

## Kandidaty (Ollama biblioteka, istochnik pervogo ruka)
| pull name | razmer | params | kontekst | vvod | primetaniya |
|---|---|---|---|---|---|
| `qwen3.5:9b` (latest) | 6.6–7.6 GB | 8.95B | 256K | text + image | Q4_K_M model ~5.6 GB + CLIP proyektor 456 M BF16 (~0.9 GB); znachki vision/tools/thinking; Apache-2.0 |
| `qwen3.5:4b` | 3.3–4.0 GB | ~4B | 256K | text + image | legkaya rezervnaya variant |
| `qwen3.5:27b` | 17–20 GB | ~27B | 256K | text + image | tiazhelo dlya lokal'nogo razrabotchicheskogo zaleza |
| `qwen3.5:122b` | 81 GB | ~122B | 256K | text + image | ne podhodit dlya mestnogo zaleza |
| `qwen3.5:9b-mlx` | 8.9 GB | 8.95B | 256K | text + image | tolko Apple Silicon |

Oficial'naya kartochka Qwen/Qwen3.5-9B: 9 B parametrov, vision encoder + causal LM, 32 sloya, MTP, kontekst 262 144 rodnogo / rasshiryaetsya do 1 010 000; thinking vklyuchen po umolchaniyu; tool calling cherez Qwen-Agent / vLLM (parser qwen3_coder) / SGLang; Apache-2.0.

## Strukturnyi transport (vyvod strukturovannykh dannych)
- Ollama JSON-rezhim: `format: "json"` ili JSON-schema v `format` zaprosa /api/chat (docs.ollama.com/capabilities/structured-outputs).
- Tool calling (function calling): massiv `tools` v /api/chat (docs.ollama.com/capabilities/tool-calling); biblioteka Ollama otmechaet qwen3.5 tegom `tools`.
- Opcional'noe otkluchenie duma po oficial'noy kartochke: `chat_template_kwargs: {"enable_thinking": False}` (v Ollama proverit nuzhno posle puxxa).
- Omeglenie: v primere docs.ollama.com tool calling pokazan na modeli `qwen3`, a ne `qwen3.5` — podderzhka qwen3.5 v Ollama oznachaetsya tegom biblioteki, no ne pokryta primerom dokumentatsii.

## Resursnaya sokhvatimost'
- `qwen3.5:9b` (Q4_K_M) ~6.6 GB na diske / v RAM plus KV-kesh, masshtabiruemyi s kontekstom (rodno 256K). Vmeščaetsya v 8 GB GPU / edinoy pamyati dlja tekstovogo ispol'zovaniya; 16 GB+ rekomenduetsya dlinno-kontekstnyy rezhim. Proyektor vision ~0.9 GB, no podderzhka vision dlja Qwen 3.5 v Ollama nepodtverzhdena (sm. RISKS).

## Alternativy
- `qwen3.5:4b` — polovina resursov, verostat'no nizhe kachestvo; rezerva, esli 9b ne vlezet.
- `qwen3:8b` — vozrelyi opyt Ollama, stabil'nyi tool calling po otchetu storonnego guida (qwen-ai.com); starshoe pokolenie, kontekst menshe (tret'i istochnik).
- `qwen3.5:27b` — luchshee kachestvo, 17–20 GB, nuzhna 24 GB+ VRAM/RAM.

## RISKI (netverzhdeno ili okezhdeniya)
- Storonniy guid qwen-ai.com/ru... (qwen-ai.com/run-qwen-ollama) claimuet, chto tool calling Qwen 3.5 ne rabotayet v Ollama, a format mmproj (vision) ne sovmestim — NE podtverzhdeno ofitsial'noj dokumentaciej Ollama; risk, ktoryy nuzhno proverit' posle puxxa (skachivaniya ne prokhodilo).
- Semeistvo qwen3.5 na Ollama novoe (obnovleno mesyac nazad); ogranichennye nezavisymye dannye po kachestvu 9B.
- Duma vklyuchena po umolchaniyu — uvelichivaet rashod vyhodnyh tokenov.
- Kontekst 256K trebuyut viel'm pamyati KV-kesha pri dlinnom kontekste; vozmozhen OOM (oficial'naya kartochka sovetuyut sokhranyat' kontekst ≥128K).

## RECOMMENDATION
Kandidat k puxxa (odin): `qwen3.5:9b` (Ollama `latest`, Q4_K_M ~6.6 GB). Edinostvennyy 9B-klass qwen3.5 v Ollama, vmeščaetsya na obychnom lokal'nom zaleze, licenziya Apache-2.0, s zaiavlennoj Ollama podderzhkoj tool/thinking. Alternativy — rezervnye.

## ACCEPTANCE
- Fajl research/local-model-candidates.md ≤120 strok (tot fajl).
- Vse faktu ob modeлях citiruyut istochniki pervogo ruka: registry.ollama.com, huggingface.co/Qwen/Qwen3.5-9B, docs.ollama.com.
- Model' ne puxxala/ne skachivana; nalichie potverzhdeno tolko chitayushchim zaprosom k registreстру Ollama.
- Imenovan odin kandidat k puxxa: `qwen3.5:9b`.
