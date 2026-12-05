# Model Report: CIC-IoT-2023 - XGBoost

Generated: 2026-11-19 21:11

Scores are on the untouched test split (20%, real class distribution). Stage 2 and 3 scores assume the earlier stage was right; the chained scores send every test row through the whole pipeline.


## Stage scores

| Stage | Test rows | Accuracy | Macro precision | Macro recall | Macro F1 |
|---|---|---|---|---|---|
| Stage 1: benign / attack | 5,568,113 | 0.9870 | 0.8762 | 0.9924 | **0.9257** |
| Stage 2: attack category | 5,348,482 | 0.8769 | 0.6914 | 0.8256 | **0.7215** |
| Stage 3: attack subtype | 5,348,482 | 0.9760 | 0.8297 | 0.8683 | **0.8377** |

Stage 1: ROC-AUC 0.9986, false alarms on benign traffic 0.163%, missed attacks 1.348%.


## Chained multi-stage vs single-stage

| Metric | Multi-stage (chained) | Single-stage |
|---|---|---|
| Category macro F1 | 0.6942 | 0.6941 |
| Subtype macro F1 | 0.6717 | 0.6830 |
| Subtype accuracy | 0.8587 | 0.8717 |
| False alarms on benign | 0.163% | 21.475% |
| Missed attacks | 1.348% | 0.199% |


## Weakest subtypes (Stage 3, given the right category)

| Subtype | Precision | Recall | F1 | Test rows |
|---|---|---|---|---|
| recon-pingsweep | 0.096 | 0.785 | 0.171 | 451 |
| uploading_attack | 0.221 | 0.372 | 0.278 | 250 |
| xss | 0.341 | 0.406 | 0.371 | 769 |
| backdoor_malware | 0.473 | 0.446 | 0.459 | 644 |
| commandinjection | 0.577 | 0.456 | 0.509 | 1,082 |
| recon-portscan | 0.622 | 0.632 | 0.627 | 16,383 |
| recon-osscan | 0.748 | 0.634 | 0.686 | 19,584 |
| sqlinjection | 0.735 | 0.770 | 0.752 | 1,049 |


## Training details

| Model | Details |
|---|---|
| stage1 | {"trees": 488, "train_rows": 1769466, "classes": 2, "train_seconds": 10.1} |
| stage2 | {"trees": 538, "train_rows": 2114518, "classes": 7, "train_seconds": 72.8} |
| stage3_bruteforce | {"note": "single subtype, no model needed"} |
| stage3_ddos | {"trees": 193, "train_rows": 1037967, "classes": 12, "train_seconds": 26.4} |
| stage3_dos | {"trees": 128, "train_rows": 350639, "classes": 4, "train_seconds": 4.2} |
| stage3_mirai | {"trees": 236, "train_rows": 298788, "classes": 3, "train_seconds": 5.8} |
| stage3_recon | {"trees": 111, "train_rows": 247624, "classes": 5, "train_seconds": 4.9} |
| stage3_spoofing | {"trees": 968, "train_rows": 200459, "classes": 2, "train_seconds": 7.3} |
| stage3_web | {"trees": 130, "train_rows": 17379, "classes": 6, "train_seconds": 5.1} |
| single_stage | {"trees": 351, "train_rows": 2260694, "classes": 34, "train_seconds": 328.1} |


## Consistency checks

- PASS: Chained predictions use only known subtypes
- PASS: Chained subtype always belongs to the chained category
- PASS: All metrics within [0, 1]
- PASS: Stage 3 test rows = attack rows without rare subtypes
