# RU-JEV runtime bootstrap и released-head smoke

Дата: **2026-11-26**, Asia/Novosibirsk (UTC+07:00).  
Task: **task-62**, исполнитель `coder-23`.  
Статус: **DONE** — отдельный CPU runtime создан, pinned official snapshot загружен и проверен, released `head.safetensors` загружена, direct decision smoke и официальный localhost `serve.app` smoke прошли.

## 1. Границы

- В workspace добавлен только этот файл: `research/ru-jev-runtime-bootstrap.md`.
- Production-код, config и tests не изменялись. `src/absa_emotion/systemone.py` только прочитан для анализа contract mismatch ниже.
- Training не запускался; новые модели, datasets и base model отдельно не скачивались. Скачан только `besktech/ru-jev` и Python dependencies.
- Все venv/cache/weights/logs/scripts находятся вне workspace:
  - runtime: `C:\Users\nikki\AppData\Local\absea-emotion\runtime\ru-jev`;
  - model cache: `C:\Users\nikki\AppData\Local\absea-emotion\cache\models`.

## 2. Официальные источники и pins

| Объект | Pin / источник |
|---|---|
| HF model | `besktech/ru-jev`, revision `526577b4d3643b6c4796f753d76b8a197d7868b7` |
| HF manifest | <https://huggingface.co/api/models/besktech/ru-jev/revision/526577b4d3643b6c4796f753d76b8a197d7868b7> |
| HF tree с LFS digest | <https://huggingface.co/api/models/besktech/ru-jev/tree/526577b4d3643b6c4796f753d76b8a197d7868b7?recursive=true&expand=true> |
| Model card / official Scorer | <https://huggingface.co/besktech/ru-jev/blob/526577b4d3643b6c4796f753d76b8a197d7868b7/README.md> |
| Official train/serve code | `beskvladimir-create/ru-jev`, commit `6dc3c2d2d5597b7de8e60d78ee6c4d063385fcce` |
| Training Scorer | <https://github.com/beskvladimir-create/ru-jev/blob/6dc3c2d2d5597b7de8e60d78ee6c4d063385fcce/scripts/train.py> |
| Official localhost server | <https://github.com/beskvladimir-create/ru-jev/blob/6dc3c2d2d5597b7de8e60d78ee6c4d063385fcce/serve/app.py> |
| Published environment | <https://github.com/beskvladimir-create/ru-jev/blob/6dc3c2d2d5597b7de8e60d78ee6c4d063385fcce/ENVIRONMENT.md> |
| Official weight checksums | <https://github.com/beskvladimir-create/ru-jev/blob/6dc3c2d2d5597b7de8e60d78ee6c4d063385fcce/SHA256SUMS.weights> |
| License | <https://github.com/beskvladimir-create/ru-jev/blob/6dc3c2d2d5597b7de8e60d78ee6c4d063385fcce/LICENSE> |

Manifest подтверждает `sha=526577b4d3643b6c4796f753d76b8a197d7868b7`, `lastModified=2026-11-14T11:05:45.000Z`, `cardData.license=mit`. Model card прямо запрещает stock zero-shot pipeline: он создаёт случайную classification head. Поэтому использованы официальные `AutoModel + nn.Linear + released head`, first-token pooling и temperature из `calibration.json`, а не stock pipeline.

Официальные source snapshots сохранены в `runtime\ru-jev\sources`. SHA-256 загруженных source files:

```text
train.py  F24D2739084353CAD89634BDC05595AAF7A78C968CA556CFCB1C189DC4F33987
app.py    6E321FECA0BF01607D432EC7726AE932F2172674EB41A35BE78DC6A8626CA3C8
calib.py  FE09D1E412439B75594EE0163B8BE68596014D7B5AC63E3C50FCFB44BC0D473E
LICENSE   75971B421493179F94795C027F7285E242F551F38381B6FA041A3AC8E15F634D
```

## 3. Отдельный runtime и pinned dependencies

Base interpreter: официальный `C:\Users\nikki\AppData\Local\Programs\Python\Python312\python.exe`, Python `3.12.10`.  
Venv: `C:\Users\nikki\AppData\Local\absea-emotion\runtime\ru-jev\venv`.  
Project production `.venv` не использовался и не изменялся.

Опубликованные upstream inference pins сохранены: `torch 2.8.0`, `transformers 5.22.1`, `safetensors 0.8.0`, `numpy 2.5.4`. На Windows установлен официальный CPU build `torch==2.8.0+cpu`; `torch.cuda.is_available()=False`, inference выполнен на CPU float32.

Фактические install commands:

```powershell
& 'C:\Users\nikki\AppData\Local\Programs\Python\Python312\python.exe' `
  -m venv 'C:\Users\nikki\AppData\Local\absea-emotion\runtime\ru-jev\venv'

& 'C:\Users\nikki\AppData\Local\absea-emotion\runtime\ru-jev\venv\Scripts\python.exe' `
  -m pip install --index-url https://download.pytorch.org/whl/cpu 'torch==2.8.0'

& 'C:\Users\nikki\AppData\Local\absea-emotion\runtime\ru-jev\venv\Scripts\python.exe' `
  -m pip install --index-url https://pypi.tuna.tsinghua.edu.cn/simple `
  'transformers==5.22.1' 'safetensors==0.8.0' 'huggingface_hub==2.4.0' `
  'numpy==2.5.4' 'fastapi==0.165.0' 'uvicorn==0.54.0' 'pydantic==2.14.4'

& 'C:\Users\nikki\AppData\Local\absea-emotion\runtime\ru-jev\venv\Scripts\python.exe' -m pip check
```

Результат: `Successfully installed ...`, `No broken requirements found.`, `PIP_CHECK_EXIT=0`. Полный exact lock находится во внешнем `runtime\ru-jev\requirements-freeze.txt`:

```text
annotated-doc==0.0.7
annotated-types==0.8.0
anyio==4.16.0
click==8.5.1
colorama==0.4.6
fastapi==0.165.0
filelock==4.2.4
fsspec==2026.9.0
h11==0.16.0
hf-xet==1.8.0
httpcore2==2.16.2
httpx2==2.16.2
huggingface_hub==2.4.0
idna==3.20
Jinja2==3.1.6
markdown-it-py==4.3.0
MarkupSafe==3.0.3
mdurl==0.1.2
mpmath==1.3.0
networkx==3.7
numpy==2.5.4
opentelemetry-api==1.45.2
packaging==26.4
pip==25.0.1
pydantic==2.14.4
pydantic_core==2.50.5
Pygments==2.21.0
PyYAML==6.0.4
regex==2026.11.24
rich==15.0.0
safetensors==0.8.0
setuptools==78.1.0
shellingham==1.5.4
starlette==1.10.0
sympy==1.14.0
tokenizers==0.23.3
torch==2.8.0+cpu
tqdm==4.70.1
transformers==5.22.1
truststore==0.10.5
typer==0.29.2
typing_extensions==4.16.0
typing-inspection==0.4.5
uvicorn==0.54.0
```

## 4. Pinned download, license и hashes

Скачивание выполнено через `huggingface_hub.snapshot_download` с `repo_id="besktech/ru-jev"`, полным `revision`, `allow_patterns` только из 10 official siblings, без base-model fallback:

```powershell
$env:HF_HOME = 'C:\Users\nikki\AppData\Local\absea-emotion\cache\models\hf-home'
$env:HF_HUB_CACHE = 'C:\Users\nikki\AppData\Local\absea-emotion\cache\models\hub'
& 'C:\Users\nikki\AppData\Local\absea-emotion\runtime\ru-jev\venv\Scripts\python.exe' `
  'C:\Users\nikki\AppData\Local\absea-emotion\runtime\ru-jev\download_snapshot.py'
```

Результат: exit `0`, `Fetching 10 files: 100%`. Snapshot path:

```text
C:\Users\nikki\AppData\Local\absea-emotion\cache\models\ru-jev\526577b4d3643b6c4796f753d76b8a197d7868b7
```

Проверка запущена как:

```powershell
& 'C:\Users\nikki\AppData\Local\absea-emotion\runtime\ru-jev\venv\Scripts\python.exe' `
  'C:\Users\nikki\AppData\Local\absea-emotion\runtime\ru-jev\verify_snapshot.py'
```

Все 10 файлов существуют, sizes совпадают с pinned HF tree. LFS files проверены по SHA-256; обычные files — по Git blob SHA-1 из того же pinned tree. Итог: `SNAPSHOT_VERIFICATION_PASS files=10 license=mit revision=526577...`.

| Файл | Bytes | SHA-256 / digest результат |
|---|---:|---|
| `model.safetensors` | 1,227,771,776 | `7e07664cf8bb677a9285a034c73920cc96853c0aebdc885e10e3b98812e3596d` — MATCH official LFS + `SHA256SUMS.weights` |
| `head.safetensors` | 3,244 | `724740455841c6c4c14ff53489b8c9e3956952d2cbf32ab1884b1f0855508bcf` — MATCH official LFS + `SHA256SUMS.weights` |
| `head.pt` | 4,877 | `95d7f5f7217a440868c8838c33a64770e7ac2fccd158063227c7a2bbeaa67121` — MATCH official LFS + `SHA256SUMS.weights` |
| `tokenizer.json` | 34,363,441 | `0a5069feab370ece9f452dcda41c0ba2c216eebf6cb49b06893698f53cdc2b0b` — MATCH official LFS |
| `calibration.json` | 219 | Git blob `527fae3ee7a25d65fb2a7c3edf9939c9e0dffb00` — MATCH |
| `config.json` | 1,898 | Git blob `18ed4b7edad366c6c2ba6f0a07df5c0d72c7ac52` — MATCH |

License PASS по трем независимым полям: HF `cardData.license=mit`; model card: «MIT covers the code and the weights»; official repository `LICENSE`: `MIT License`. Training data сохраняет licenses исходных datasets; это отдельный data-governance вопрос, а не ограничение весов.

Полное evidence: `runtime\ru-jev\snapshot-verification.json`, logs в `runtime\ru-jev\logs\snapshot-download.log` и `snapshot-verification.log`.

## 5. Direct released-head decision smoke — PASS

Offline flags: `HF_HUB_OFFLINE=1`, `TRANSFORMERS_OFFLINE=1`, `HF_HUB_DISABLE_TELEMETRY=1`, `TOKENIZERS_PARALLELISM=false`. Model/tokenizer загружены только из local snapshot с `local_files_only=True`.

```powershell
& 'C:\Users\nikki\AppData\Local\absea-emotion\runtime\ru-jev\venv\Scripts\python.exe' `
  'C:\Users\nikki\AppData\Local\absea-emotion\runtime\ru-jev\direct_smoke.py'
```

Released head загружена именно как `safetensors.torch.load_file(head.safetensors)` → `nn.Linear.load_state_dict(strict=True)`: `weight=[1,768]`, `bias=[1]`, no missing/unexpected keys. `head.pt` прочитан с `weights_only=True`; оба released head formats содержат побитово одинаковые tensors. Calibration: `temperature=1.864`, `max_len=256`, `calibrated=true`, `epoch=2` (третья epoch из четырёх).

Синтетический state:

```text
Автор в восторге от нового сервиса: он быстрый, удобный и вызывает радость.
```

Instruction: `Определи основную эмоцию автора текста по отношению к предмету оценки.` Выбор из 7 классов:

| Choice | Probability |
|---|---:|
| **joy** | **0.5499185919761658** |
| sadness | 0.04619288817048073 |
| fear | 0.018325287848711014 |
| anger | 0.05136744678020477 |
| surprise | 0.23729445040225983 |
| disgust | 0.01909889280796051 |
| neutral | 0.07780247181653976 |

Assertions PASS:

- probabilities finite, сумма = 1, output не uniform;
- повторный released-head decision и decision после восстановления released head побитово совпали;
- contrast state `Автор разгневан ... злость и раздражение.` дал `anger=0.45106610655784607`; raw scores изменились;
- pre-load seeded random head дал другой output (`disgust=0.15810875594615936`), released head отличается от random tensors и random output;
- official card control (`Приложение падает при входе после обновления.`) выбрал `техническая проблема` с `p=0.9474092721939087 > 0.90`; это воспроизводит заявленные card `≈0.95`.

Полное evidence, включая raw scores и все controls: `runtime\ru-jev\direct-smoke.json` и `logs\direct-smoke.log`.

## 6. Официальный localhost `serve.app` smoke — PASS

Запущен неизменённый official server из pinned code commit; `RU_JEV_MODEL` указывает на local pinned snapshot, offline flags выставлены:

```powershell
$env:RU_JEV_MODEL = 'C:\Users\nikki\AppData\Local\absea-emotion\cache\models\ru-jev\526577b4d3643b6c4796f753d76b8a197d7868b7'
& 'C:\Users\nikki\AppData\Local\absea-emotion\runtime\ru-jev\venv\Scripts\python.exe' `
  -m uvicorn serve.app:app --host 127.0.0.1 --port 8765 --log-level info
```

Server process PID `2656`; `Uvicorn running on http://127.0.0.1:8765`. `GET /health` → HTTP 200:

```text
status=ok; device=cpu; max_len=256; temperature=1.864; biases={};
model/path=C:\Users\nikki\AppData\Local\absea-emotion\cache\models\ru-jev\526577b4d3643b6c4796f753d76b8a197d7868b7
```

Тот же Russian state/instruction/criteria отправлен UTF-8 JSON через `Invoke-WebRequest` на `POST http://127.0.0.1:8765/v1/systemone`. HTTP 200, response:

```json
{"model":"ru-jev-v1.3","answers":{"emotion":{"type":"choice","choice":"joy","probabilities":{"joy":0.5499185639507845,"sadness":0.04619289033480371,"fear":0.018325286466215684,"anger":0.0513674414623949,"surprise":0.23729444776277678,"disgust":0.01909889278741943,"neutral":0.07780247723560502}}},"usage":{"input_tokens":22,"output_tokens":0},"providerMetadata":{"ru_jev":{"confidence":{"emotion":0.5499185639507845},"review":[]}}}
```

`probability_sum=1`; `providerMetadata.ru_jev.confidence.emotion` равен max probability. Официальный server использует `head.pt`; его probabilities совпали с direct `head.safetensors` result с max absolute delta `2.80253812379172E-08 < 1e-7`. Evidence: `runtime\ru-jev\server-smoke.json` и `logs\server.log`.

После smoke executable, exact `uvicorn serve.app:app` command line и listener owner были проверены; только PID 2656 остановлен. `LISTENER_REMAINS=False`. Background exit `4294967295` является принудительной остановкой temporary server, не test failure.

## 7. Network/operational errors без оставшегося runtime blocker

1. Официальный `pypi.org/simple/...` из локального processes несколько раз завершался `ReadTimeoutError` и `ConnectionResetError(10054)`; pip затем сообщал `No matching distribution found`, потому что index недоступен, а не потому что versions отсутствуют. `files.pythonhosted.org`, HF и `download.pytorch.org` были доступны. Для остальных packages использован reachable Tsinghua PyPI mirror; versions полностью зафиксированы выше и `pip check` PASS. Независимая сверка всех transitive wheel hashes с official PyPI не выполнялась. **Model weights этим mirror не скачивались** — только official HF, с official digest verification.
2. HF download выдал warning `unauthenticated requests`; download завершился успешно, credential не требовался.
3. Torch на Windows выдал `Redirects are currently not supported in Windows or MacOs`; это single-process CPU smoke, на загрузку/forward это не повлияло.
4. Первая stop guard ожидал venv executable, тогда как Windows process показал base `Python312\python.exe`. Процесс не был остановлен этой командой. После проверки executable allowlist, exact uvicorn command line и listener owner temporary server остановлен отдельной командой.

## 8. Integration blocker и следующий шаг

**RU-JEV runtime compatibility blocker отсутствует. Есть отдельный project client contract mismatch перед baseline.**

Официальный response не содержит `answers.emotion.confidence`; confidence находится в `providerMetadata.ru_jev.confidence.emotion`. Текущий `src/absa_emotion/systemone.py:54` читает `answer["confidence"]`, поэтому без adapter получит `KeyError`; общий handler на строке 83 классифицирует его как `transport_or_malformed_response`. Production CLI специально не запускался, production не изменялся.

Следующий шаг: маленький adapter fix в `SystemOneClient._request` с regression test на официальный response shape (включая fallback/validation policy), затем запуск подготовленного dataset baseline на этом external server/runtime. Не менять scorer/head/calibration и не запускать training для этого шага.
