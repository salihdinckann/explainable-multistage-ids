# Model Report: IoMT CIC-BCCC 2024 - KNN

Generated: 2026-11-19 21:13

Scores are on the untouched test split (20%, real class distribution). Stage 2 and 3 scores assume the earlier stage was right; the chained scores send every test row through the whole pipeline.


## Stage scores

| Stage | Test rows | Accuracy | Macro precision | Macro recall | Macro F1 |
|---|---|---|---|---|---|
| Stage 1: benign / attack | 524,543 | 0.9959 | 0.8755 | 0.9950 | **0.9268** |
| Stage 2: attack category | 518,089 | 0.9990 | 0.9953 | 0.9987 | **0.9970** |
| Stage 3: attack subtype | 518,089 | 0.9718 | 0.7561 | 0.7476 | **0.6822** |

Stage 1: ROC-AUC 0.9986, false alarms on benign traffic 0.589%, missed attacks 0.410%.


## Chained multi-stage vs single-stage

| Metric | Multi-stage (chained) | Single-stage |
|---|---|---|
| Category macro F1 | 0.9597 | 0.9855 |
| Subtype macro F1 | 0.6592 | 0.6915 |
| Subtype accuracy | 0.9684 | 0.9706 |
| False alarms on benign | 0.589% | 1.069% |
| Missed attacks | 0.410% | 0.112% |


## Weakest subtypes (Stage 3, given the right category)

| Subtype | Precision | Recall | F1 | Test rows |
|---|---|---|---|---|
| recon_vulnerability_scan | 0.554 | 0.110 | 0.183 | 1,495 |
| recon_port_scan | 0.830 | 0.143 | 0.244 | 13,365 |
| recon_os_scan | 0.401 | 0.986 | 0.570 | 8,427 |
| mqtt_malformed | 0.569 | 0.891 | 0.694 | 431 |
| mqtt_dos_publish_flood | 0.733 | 0.890 | 0.804 | 191 |
| mqtt_ddos_publish_flood | 0.967 | 0.993 | 0.980 | 33,945 |
| mqtt_dos_connect_flood | 0.995 | 0.969 | 0.982 | 45,329 |
| dos_tcp_flood | 1.000 | 1.000 | 1.000 | 414,906 |


## Training details

| Model | Details |
|---|---|
| stage1 | {"k": 9, "reference_rows": 40000, "val_macro_f1_by_k": {"1": 0.9185, "3": 0.9271, "5": 0.9183, "9": 0.9297}, "train_rows": 222918, "classes": 2, "train_seconds": 2.8} |
| stage2 | {"k": 1, "reference_rows": 60000, "val_macro_f1_by_k": {"1": 0.996, "3": 0.9947, "5": 0.9945, "9": 0.9935}, "train_rows": 481357, "classes": 3, "train_seconds": 2.4} |
| stage3_dos | {"note": "single subtype, no model needed"} |
| stage3_mqtt | {"k": 1, "reference_rows": 42177, "val_macro_f1_by_k": {"1": 0.8744, "3": 0.873, "5": 0.8711, "9": 0.8553}, "train_rows": 202217, "classes": 4, "train_seconds": 1.7} |
| stage3_recon | {"k": 9, "reference_rows": 45232, "val_macro_f1_by_k": {"1": 0.2492, "3": 0.2784, "5": 0.2898, "9": 0.3346}, "train_rows": 81507, "classes": 3, "train_seconds": 0.4} |
| single_stage | {"k": 9, "reference_rows": 127409, "val_macro_f1_by_k": {"1": 0.6627, "3": 0.6655, "5": 0.6712, "9": 0.6837}, "train_rows": 405704, "classes": 9, "train_seconds": 5.7} |


## Consistency checks

- PASS: Chained predictions use only known subtypes
- PASS: Chained subtype always belongs to the chained category
- PASS: All metrics within [0, 1]
- PASS: Stage 3 test rows = attack rows without rare subtypes
