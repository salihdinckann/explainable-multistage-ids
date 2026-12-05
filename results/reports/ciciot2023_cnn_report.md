# Model Report: CIC-IoT-2023 - 1D-CNN

Generated: 2026-11-19 22:10

Scores are on the untouched test split (20%, real class distribution). Stage 2 and 3 scores assume the earlier stage was right; the chained scores send every test row through the whole pipeline.


## Stage scores

| Stage | Test rows | Accuracy | Macro precision | Macro recall | Macro F1 |
|---|---|---|---|---|---|
| Stage 1: benign / attack | 5,568,113 | 0.9820 | 0.8434 | 0.9901 | **0.9023** |
| Stage 2: attack category | 5,348,482 | 0.8684 | 0.6453 | 0.7820 | **0.6377** |
| Stage 3: attack subtype | 5,348,482 | 0.9701 | 0.8105 | 0.8424 | **0.7994** |

Stage 1: ROC-AUC 0.9975, false alarms on benign traffic 0.110%, missed attacks 1.870%.


## Chained multi-stage vs single-stage

| Metric | Multi-stage (chained) | Single-stage |
|---|---|---|
| Category macro F1 | 0.6148 | 0.6428 |
| Subtype macro F1 | 0.5948 | 0.6172 |
| Subtype accuracy | 0.8469 | 0.8352 |
| False alarms on benign | 0.110% | 27.131% |
| Missed attacks | 1.870% | 0.246% |


## Weakest subtypes (Stage 3, given the right category)

| Subtype | Precision | Recall | F1 | Test rows |
|---|---|---|---|---|
| recon-pingsweep | 0.041 | 0.867 | 0.079 | 451 |
| uploading_attack | 0.113 | 0.592 | 0.190 | 250 |
| xss | 0.327 | 0.212 | 0.257 | 769 |
| commandinjection | 0.886 | 0.245 | 0.384 | 1,082 |
| backdoor_malware | 0.343 | 0.492 | 0.405 | 644 |
| recon-portscan | 0.552 | 0.545 | 0.548 | 16,383 |
| recon-osscan | 0.694 | 0.457 | 0.551 | 19,584 |
| ddos-slowloris | 0.495 | 0.995 | 0.661 | 4,685 |


## Training details

| Model | Details |
|---|---|
| stage1 | {"epochs_run": 4, "best_epoch": 1, "train_rows": 1769466, "classes": 2, "train_seconds": 35.2} |
| stage2 | {"epochs_run": 7, "best_epoch": 4, "train_rows": 2114518, "classes": 7, "train_seconds": 68.2} |
| stage3_bruteforce | {"note": "single subtype, no model needed"} |
| stage3_ddos | {"epochs_run": 12, "best_epoch": 9, "train_rows": 1037967, "classes": 12, "train_seconds": 55.9} |
| stage3_dos | {"epochs_run": 11, "best_epoch": 8, "train_rows": 350639, "classes": 4, "train_seconds": 17.6} |
| stage3_mirai | {"epochs_run": 7, "best_epoch": 4, "train_rows": 298788, "classes": 3, "train_seconds": 9.4} |
| stage3_recon | {"epochs_run": 10, "best_epoch": 7, "train_rows": 247624, "classes": 5, "train_seconds": 10.9} |
| stage3_spoofing | {"epochs_run": 20, "best_epoch": 17, "train_rows": 200459, "classes": 2, "train_seconds": 17.6} |
| stage3_web | {"epochs_run": 20, "best_epoch": 19, "train_rows": 17379, "classes": 6, "train_seconds": 1.7} |
| single_stage | {"epochs_run": 14, "best_epoch": 11, "train_rows": 2260694, "classes": 34, "train_seconds": 140.6} |


## Consistency checks

- PASS: Chained predictions use only known subtypes
- PASS: Chained subtype always belongs to the chained category
- PASS: All metrics within [0, 1]
- PASS: Stage 3 test rows = attack rows without rare subtypes
