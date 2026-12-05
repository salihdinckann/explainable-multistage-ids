# Model Report: CIC-IoT-2023 - KNN

Generated: 2026-11-19 21:45

Scores are on the untouched test split (20%, real class distribution). Stage 2 and 3 scores assume the earlier stage was right; the chained scores send every test row through the whole pipeline.


## Stage scores

| Stage | Test rows | Accuracy | Macro precision | Macro recall | Macro F1 |
|---|---|---|---|---|---|
| Stage 1: benign / attack | 5,568,113 | 0.9784 | 0.8240 | 0.9819 | **0.8855** |
| Stage 2: attack category | 5,348,482 | 0.8332 | 0.6101 | 0.7551 | **0.6252** |
| Stage 3: attack subtype | 5,348,482 | 0.9585 | 0.7658 | 0.7948 | **0.7765** |

Stage 1: ROC-AUC 0.9819, false alarms on benign traffic 1.423%, missed attacks 2.192%.


## Chained multi-stage vs single-stage

| Metric | Multi-stage (chained) | Single-stage |
|---|---|---|
| Category macro F1 | 0.5924 | 0.6402 |
| Subtype macro F1 | 0.5563 | 0.6077 |
| Subtype accuracy | 0.8041 | 0.8346 |
| False alarms on benign | 1.423% | 27.797% |
| Missed attacks | 2.192% | 0.355% |


## Weakest subtypes (Stage 3, given the right category)

| Subtype | Precision | Recall | F1 | Test rows |
|---|---|---|---|---|
| uploading_attack | 0.128 | 0.144 | 0.136 | 250 |
| recon-pingsweep | 0.227 | 0.151 | 0.181 | 451 |
| xss | 0.244 | 0.261 | 0.253 | 769 |
| backdoor_malware | 0.301 | 0.306 | 0.304 | 644 |
| commandinjection | 0.419 | 0.433 | 0.426 | 1,082 |
| recon-portscan | 0.540 | 0.496 | 0.517 | 16,383 |
| sqlinjection | 0.601 | 0.576 | 0.588 | 1,049 |
| browserhijacking | 0.645 | 0.598 | 0.621 | 1,172 |


## Training details

| Model | Details |
|---|---|
| stage1 | {"k": 1, "reference_rows": 40000, "val_macro_f1_by_k": {"1": 0.879, "3": 0.8701, "5": 0.8661, "9": 0.8615}, "train_rows": 1769466, "classes": 2, "train_seconds": 3.5} |
| stage2 | {"k": 9, "reference_rows": 126524, "val_macro_f1_by_k": {"1": 0.6188, "3": 0.6238, "5": 0.6338, "9": 0.6354}, "train_rows": 2114518, "classes": 7, "train_seconds": 6.6} |
| stage3_bruteforce | {"note": "single subtype, no model needed"} |
| stage3_ddos | {"k": 1, "reference_rows": 236398, "val_macro_f1_by_k": {"1": 0.9434, "3": 0.9379, "5": 0.9357, "9": 0.9323}, "train_rows": 1037967, "classes": 12, "train_seconds": 8.2} |
| stage3_dos | {"k": 1, "reference_rows": 80000, "val_macro_f1_by_k": {"1": 0.9725, "3": 0.9669, "5": 0.9659, "9": 0.961}, "train_rows": 350639, "classes": 4, "train_seconds": 2.6} |
| stage3_mirai | {"k": 3, "reference_rows": 60000, "val_macro_f1_by_k": {"1": 0.8529, "3": 0.8558, "5": 0.8541, "9": 0.8548}, "train_rows": 298788, "classes": 3, "train_seconds": 1.0} |
| stage3_recon | {"k": 9, "reference_rows": 81578, "val_macro_f1_by_k": {"1": 0.5947, "3": 0.6206, "5": 0.608, "9": 0.6275}, "train_rows": 247624, "classes": 5, "train_seconds": 0.4} |
| stage3_spoofing | {"k": 9, "reference_rows": 40000, "val_macro_f1_by_k": {"1": 0.772, "3": 0.7745, "5": 0.7776, "9": 0.7852}, "train_rows": 200459, "classes": 2, "train_seconds": 0.3} |
| stage3_web | {"k": 1, "reference_rows": 17379, "val_macro_f1_by_k": {"1": 0.4423, "3": 0.4168, "5": 0.3778, "9": 0.413}, "train_rows": 17379, "classes": 6, "train_seconds": 0.0} |
| single_stage | {"k": 9, "reference_rows": 544500, "val_macro_f1_by_k": {"1": 0.5907, "3": 0.6044, "5": 0.6123, "9": 0.6123}, "train_rows": 2260694, "classes": 34, "train_seconds": 19.4} |


## Consistency checks

- PASS: Chained predictions use only known subtypes
- PASS: Chained subtype always belongs to the chained category
- PASS: All metrics within [0, 1]
- PASS: Stage 3 test rows = attack rows without rare subtypes
