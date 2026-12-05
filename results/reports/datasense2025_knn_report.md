# Model Report: DataSense CIC-IIoT 2025 - KNN

Generated: 2026-11-19 20:44

Scores are on the untouched test split (20%, real class distribution). Stage 2 and 3 scores assume the earlier stage was right; the chained scores send every test row through the whole pipeline.


## Stage scores

| Stage | Test rows | Accuracy | Macro precision | Macro recall | Macro F1 |
|---|---|---|---|---|---|
| Stage 1: benign / attack | 29,465 | 0.9482 | 0.9473 | 0.9509 | **0.9480** |
| Stage 2: attack category | 16,089 | 0.9182 | 0.8742 | 0.8766 | **0.8753** |
| Stage 3: attack subtype | 16,023 | 0.6772 | 0.7758 | 0.7757 | **0.7750** |

Stage 1: ROC-AUC 0.9763, false alarms on benign traffic 2.011%, missed attacks 7.813%.


## Chained multi-stage vs single-stage

| Metric | Multi-stage (chained) | Single-stage |
|---|---|---|
| Category macro F1 | 0.8729 | 0.8744 |
| Subtype macro F1 | 0.7237 | 0.7241 |
| Subtype accuracy | 0.7852 | 0.7875 |
| False alarms on benign | 2.011% | 2.176% |
| Missed attacks | 7.789% | 6.977% |


## Weakest subtypes (Stage 3, given the right category)

| Subtype | Precision | Recall | F1 | Test rows |
|---|---|---|---|---|
| recon_port-scan | 0.160 | 0.112 | 0.132 | 677 |
| recon_host-disc-tcp-ack-ping | 0.176 | 0.198 | 0.186 | 646 |
| recon_host-disc-tcp-syn-stealth | 0.189 | 0.188 | 0.189 | 643 |
| recon_host-disc-udp-ping | 0.216 | 0.201 | 0.208 | 673 |
| recon_host-disc-tcp-syn-ping | 0.211 | 0.228 | 0.219 | 670 |
| recon_host-disc-arp-ping | 0.196 | 0.275 | 0.229 | 655 |
| recon_vuln-scan | 0.282 | 0.221 | 0.248 | 647 |
| recon_os-scan | 0.372 | 0.334 | 0.352 | 694 |


## Training details

| Model | Details |
|---|---|
| stage1 | {"k": 5, "reference_rows": 40000, "val_macro_f1_by_k": {"1": 0.9433, "3": 0.948, "5": 0.9482, "9": 0.9444}, "train_rows": 103131, "classes": 2, "train_seconds": 1.8} |
| stage2 | {"k": 5, "reference_rows": 56315, "val_macro_f1_by_k": {"1": 0.8785, "3": 0.8759, "5": 0.88, "9": 0.8746}, "train_rows": 56315, "classes": 7, "train_seconds": 0.4} |
| stage3_bruteforce | {"k": 5, "reference_rows": 1021, "val_macro_f1_by_k": {"1": 0.774, "3": 0.7944, "5": 0.8288, "9": 0.7877}, "train_rows": 1021, "classes": 2, "train_seconds": 0.0} |
| stage3_ddos | {"k": 1, "reference_rows": 11524, "val_macro_f1_by_k": {"1": 0.9103, "3": 0.9064, "5": 0.9062, "9": 0.9017}, "train_rows": 11524, "classes": 12, "train_seconds": 0.0} |
| stage3_dos | {"k": 1, "reference_rows": 12284, "val_macro_f1_by_k": {"1": 0.9507, "3": 0.9503, "5": 0.9473, "9": 0.9468}, "train_rows": 12284, "classes": 12, "train_seconds": 0.0} |
| stage3_malware | {"k": 3, "reference_rows": 5033, "val_macro_f1_by_k": {"1": 0.7072, "3": 0.7108, "5": 0.7047, "9": 0.6939}, "train_rows": 5033, "classes": 2, "train_seconds": 0.0} |
| stage3_mitm | {"k": 3, "reference_rows": 5142, "val_macro_f1_by_k": {"1": 0.8989, "3": 0.9276, "5": 0.9234, "9": 0.9047}, "train_rows": 5142, "classes": 3, "train_seconds": 0.0} |
| stage3_recon | {"k": 9, "reference_rows": 19460, "val_macro_f1_by_k": {"1": 0.246, "3": 0.2354, "5": 0.2479, "9": 0.2634}, "train_rows": 19460, "classes": 9, "train_seconds": 0.1} |
| stage3_web | {"k": 3, "reference_rows": 1616, "val_macro_f1_by_k": {"1": 0.9506, "3": 0.9719, "5": 0.9708, "9": 0.9693}, "train_rows": 1616, "classes": 4, "train_seconds": 0.0} |
| single_stage | {"k": 5, "reference_rows": 76080, "val_macro_f1_by_k": {"1": 0.7104, "3": 0.7177, "5": 0.7264, "9": 0.7243}, "train_rows": 102896, "classes": 45, "train_seconds": 0.8} |


## Consistency checks

- PASS: Chained predictions use only known subtypes
- PASS: Chained subtype always belongs to the chained category
- PASS: All metrics within [0, 1]
- PASS: Stage 3 test rows = attack rows without rare subtypes
