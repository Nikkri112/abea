# RU-JEV train/dev corpus selection

- Documents: **100** (CABSAR 50, RuOpinionNE 50).
- Seed: `ru-jev-train-v1`.
- Held-out and existing dev exact normalized overlap: **0**.
- Near-duplicate gate: char 5-gram Jaccard `<0.85`; max selected Jaccard `0.24175824175824176`.
- Source sentiment/emotion/ABSA labels were not copied into model input.
- Worklists: **10 batches ×10 documents**, 12 theme candidates + detected entities.
- Input SHA-256: `b5219533081b363406a37d9e2c1c847eac4db1e11a860029201bb18d6452cfcd`.
- External manifest: `C:\Users\nikki\AppData\Local\absea-emotion\cache\ru-jev-train\manifest.json`.

Raw texts and labels remain in external cache only.
