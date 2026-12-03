# Adaptive gaze benchmark

Use the deep_compare Python environment, Godot 4 on PATH, Tesseract English data and `pip install tesserocr==2.13.0`. Run from the parent experiment directory. Set TESSDATA_PREFIX to the directory containing eng.traineddata if it differs from /usr/share/tesseract-ocr/5/tessdata. Confirm the output says adaptive gaze. The benchmark falls back to sheet gaze when the optional binding or model is unavailable.

```sh
python complete_extraction.py --seed 982366
python complete_extraction.py --seed 982366 --sheet
python complete_extraction.py --seed 718362
python complete_extraction.py --seed 718362 --sheet
```

Each run processes 24 three-page synthetic scans and their selectable counterparts. Timings include local Godot request and response, document parsing, extraction and an encryption round trip. Model loading is separate. Completion requires all nine requested fields. Gaze visits each mapped row. A persistent line reader trims white margins, reuses identical crops within a document and retries disagreements with both engines at another scale. Release after retry requires agreement with at least one initial reading.

| Scan seed | Reader | Median ms | p95 ms | Correct / 216 | Wrong | Complete / 24 |
|---|---|---:|---:|---:|---:|---:|
|982366|Earlier sheet benchmark|457.7|535.5|209|0|18|
|982366|Adaptive|255.5|332.2|216|0|24|
|718362|Sheet|461.3|554.1|209|0|17|
|718362|Adaptive|252.1|316.4|216|0|24|

The second seed changes values, station order and positions within the same template family. The service uses scripted permissions and ephemeral keys. These figures measure extraction on clean rendered scans. Independent real scans, other templates and production key storage require separate evaluation.
