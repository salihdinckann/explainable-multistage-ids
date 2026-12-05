# Model Report: DataSense CIC-IIoT 2025 - XGBoost

Generated: 2026-11-19 20:43

Scores are on the untouched test split (20%, real class distribution). Stage 2 and 3 scores assume the earlier stage was right; the chained scores send every test row through the whole pipeline.


## Stage scores

| Stage | Test rows | Accuracy | Macro precision | Macro recall | Macro F1 |
|---|---|---|---|---|---|
| Stage 1: benign / attack | 29,465 | 0.9818 | 0.9808 | 0.9831 | **0.9817** |
| Stage 2: attack category | 16,089 | 0.9707 | 0.9549 | 0.9723 | **0.9631** |
| Stage 3: attack subtype | 16,023 | 0.7333 | 0.8182 | 0.8353 | **0.8240** |

Stage 1: ROC-AUC 0.9970, false alarms on benign traffic 0.277%, missed attacks 3.101%.


## Chained multi-stage vs single-stage

| Metric | Multi-stage (chained) | Single-stage |
|---|---|---|
| Category macro F1 | 0.9665 | 0.9235 |
| Subtype macro F1 | 0.8114 | 0.7619 |
| Subtype accuracy | 0.8433 | 0.7868 |
| False alarms on benign | 0.277% | 12.702% |
| Missed attacks | 3.064% | 1.211% |


## Weakest subtypes (Stage 3, given the right category)

| Subtype | Precision | Recall | F1 | Test rows |
|---|---|---|---|---|
| recon_port-scan | 0.262 | 0.245 | 0.253 | 677 |
| recon_host-disc-tcp-ack-ping | 0.318 | 0.232 | 0.268 | 646 |
| recon_host-disc-udp-ping | 0.274 | 0.276 | 0.275 | 673 |
| recon_host-disc-tcp-syn-ping | 0.304 | 0.303 | 0.303 | 670 |
| recon_host-disc-arp-ping | 0.329 | 0.289 | 0.307 | 655 |
| recon_host-disc-tcp-syn-stealth | 0.304 | 0.341 | 0.321 | 643 |
| recon_vuln-scan | 0.344 | 0.394 | 0.367 | 647 |
| recon_os-scan | 0.450 | 0.389 | 0.417 | 694 |


## Training details

| Model | Details |
|---|---|
| stage1 | {"trees": 133, "train_rows": 103131, "classes": 2, "train_seconds": 2.5} |
| stage2 | {"trees": 159, "train_rows": 56315, "classes": 7, "train_seconds": 5.0} |
| stage3_bruteforce | {"trees": 56, "train_rows": 1021, "classes": 2, "train_seconds": 0.2} |
| stage3_ddos | {"trees": 69, "train_rows": 11524, "classes": 12, "train_seconds": 2.8} |
| stage3_dos | {"trees": 80, "train_rows": 12284, "classes": 12, "train_seconds": 2.8} |
| stage3_malware | {"trees": 90, "train_rows": 5033, "classes": 2, "train_seconds": 0.4} |
| stage3_mitm | {"trees": 63, "train_rows": 5142, "classes": 3, "train_seconds": 0.6} |
| stage3_recon | {"trees": 113, "train_rows": 19460, "classes": 9, "train_seconds": 4.9} |
| stage3_web | {"trees": 77, "train_rows": 1616, "classes": 4, "train_seconds": 0.5} |
| single_stage | {"trees": 88, "train_rows": 102896, "classes": 45, "train_seconds": 18.9} |


## Consistency checks

- PASS: Chained predictions use only known subtypes
- PASS: Chained subtype always belongs to the chained category
- PASS: All metrics within [0, 1]
- PASS: Stage 3 test rows = attack rows without rare subtypes
