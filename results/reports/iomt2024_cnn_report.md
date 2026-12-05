# Model Report: IoMT CIC-BCCC 2024 - 1D-CNN

Generated: 2026-11-19 21:48

Scores are on the untouched test split (20%, real class distribution). Stage 2 and 3 scores assume the earlier stage was right; the chained scores send every test row through the whole pipeline.


## Stage scores

| Stage | Test rows | Accuracy | Macro precision | Macro recall | Macro F1 |
|---|---|---|---|---|---|
| Stage 1: benign / attack | 524,543 | 0.9975 | 0.9157 | 0.9964 | **0.9524** |
| Stage 2: attack category | 518,089 | 0.9991 | 0.9969 | 0.9992 | **0.9981** |
| Stage 3: attack subtype | 518,089 | 0.9740 | 0.6956 | 0.8544 | **0.7237** |

Stage 1: ROC-AUC 0.9998, false alarms on benign traffic 0.465%, missed attacks 0.251%.


## Chained multi-stage vs single-stage

| Metric | Multi-stage (chained) | Single-stage |
|---|---|---|
| Category macro F1 | 0.9737 | 0.9892 |
| Subtype macro F1 | 0.7493 | 0.7141 |
| Subtype accuracy | 0.9724 | 0.9732 |
| False alarms on benign | 0.465% | 1.906% |
| Missed attacks | 0.251% | 0.062% |


## Weakest subtypes (Stage 3, given the right category)

| Subtype | Precision | Recall | F1 | Test rows |
|---|---|---|---|---|
| recon_port_scan | 0.774 | 0.293 | 0.425 | 13,365 |
| recon_os_scan | 0.441 | 0.763 | 0.559 | 8,427 |
| mqtt_malformed | 0.413 | 0.914 | 0.569 | 431 |
| recon_vulnerability_scan | 0.409 | 0.993 | 0.579 | 1,495 |
| mqtt_dos_publish_flood | 0.565 | 0.916 | 0.699 | 191 |
| mqtt_dos_connect_flood | 0.998 | 0.961 | 0.979 | 45,329 |
| mqtt_ddos_publish_flood | 0.966 | 0.995 | 0.980 | 33,945 |
| dos_tcp_flood | 1.000 | 1.000 | 1.000 | 414,906 |


## Training details

| Model | Details |
|---|---|
| stage1 | {"epochs_run": 13, "best_epoch": 10, "train_rows": 222918, "classes": 2, "train_seconds": 24.5} |
| stage2 | {"epochs_run": 15, "best_epoch": 12, "train_rows": 481357, "classes": 3, "train_seconds": 47.6} |
| stage3_dos | {"note": "single subtype, no model needed"} |
| stage3_mqtt | {"epochs_run": 12, "best_epoch": 9, "train_rows": 202217, "classes": 4, "train_seconds": 15.4} |
| stage3_recon | {"epochs_run": 8, "best_epoch": 5, "train_rows": 81507, "classes": 3, "train_seconds": 3.9} |
| single_stage | {"epochs_run": 12, "best_epoch": 9, "train_rows": 405704, "classes": 9, "train_seconds": 33.8} |


## Consistency checks

- PASS: Chained predictions use only known subtypes
- PASS: Chained subtype always belongs to the chained category
- PASS: All metrics within [0, 1]
- PASS: Stage 3 test rows = attack rows without rare subtypes
