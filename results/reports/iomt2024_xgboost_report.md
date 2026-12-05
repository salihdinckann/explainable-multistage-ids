# Model Report: IoMT CIC-BCCC 2024 - XGBoost

Generated: 2026-11-19 20:48

Scores are on the untouched test split (20%, real class distribution). Stage 2 and 3 scores assume the earlier stage was right; the chained scores send every test row through the whole pipeline.


## Stage scores

| Stage | Test rows | Accuracy | Macro precision | Macro recall | Macro F1 |
|---|---|---|---|---|---|
| Stage 1: benign / attack | 524,543 | 0.9991 | 0.9654 | 0.9984 | **0.9813** |
| Stage 2: attack category | 518,089 | 0.9995 | 0.9984 | 0.9996 | **0.9990** |
| Stage 3: attack subtype | 518,089 | 0.9774 | 0.7556 | 0.8774 | **0.7799** |

Stage 1: ROC-AUC 0.9999, false alarms on benign traffic 0.232%, missed attacks 0.092%.


## Chained multi-stage vs single-stage

| Metric | Multi-stage (chained) | Single-stage |
|---|---|---|
| Category macro F1 | 0.9889 | 0.9931 |
| Subtype macro F1 | 0.7819 | 0.7769 |
| Subtype accuracy | 0.9766 | 0.9765 |
| False alarms on benign | 0.232% | 0.511% |
| Missed attacks | 0.092% | 0.047% |


## Weakest subtypes (Stage 3, given the right category)

| Subtype | Precision | Recall | F1 | Test rows |
|---|---|---|---|---|
| recon_port_scan | 0.817 | 0.356 | 0.496 | 13,365 |
| recon_os_scan | 0.475 | 0.821 | 0.602 | 8,427 |
| recon_vulnerability_scan | 0.503 | 0.973 | 0.663 | 1,495 |
| mqtt_malformed | 0.507 | 0.972 | 0.667 | 431 |
| mqtt_dos_publish_flood | 0.774 | 0.932 | 0.846 | 191 |
| mqtt_ddos_publish_flood | 0.969 | 0.998 | 0.983 | 33,945 |
| mqtt_dos_connect_flood | 1.000 | 0.968 | 0.984 | 45,329 |
| dos_tcp_flood | 1.000 | 1.000 | 1.000 | 414,906 |


## Training details

| Model | Details |
|---|---|
| stage1 | {"trees": 134, "train_rows": 222918, "classes": 2, "train_seconds": 3.0} |
| stage2 | {"trees": 135, "train_rows": 481357, "classes": 3, "train_seconds": 4.5} |
| stage3_dos | {"note": "single subtype, no model needed"} |
| stage3_mqtt | {"trees": 73, "train_rows": 202217, "classes": 4, "train_seconds": 2.7} |
| stage3_recon | {"trees": 157, "train_rows": 81507, "classes": 3, "train_seconds": 2.7} |
| single_stage | {"trees": 111, "train_rows": 405704, "classes": 9, "train_seconds": 9.7} |


## Consistency checks

- PASS: Chained predictions use only known subtypes
- PASS: Chained subtype always belongs to the chained category
- PASS: All metrics within [0, 1]
- PASS: Stage 3 test rows = attack rows without rare subtypes
