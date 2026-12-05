# Model Report: DataSense CIC-IIoT 2025 - 1D-CNN

Generated: 2026-11-19 20:44

Scores are on the untouched test split (20%, real class distribution). Stage 2 and 3 scores assume the earlier stage was right; the chained scores send every test row through the whole pipeline.


## Stage scores

| Stage | Test rows | Accuracy | Macro precision | Macro recall | Macro F1 |
|---|---|---|---|---|---|
| Stage 1: benign / attack | 29,465 | 0.9733 | 0.9722 | 0.9753 | **0.9731** |
| Stage 2: attack category | 16,089 | 0.9074 | 0.8608 | 0.9230 | **0.8828** |
| Stage 3: attack subtype | 16,023 | 0.6676 | 0.7637 | 0.7913 | **0.7539** |

Stage 1: ROC-AUC 0.9947, false alarms on benign traffic 0.224%, missed attacks 4.711%.


## Chained multi-stage vs single-stage

| Metric | Multi-stage (chained) | Single-stage |
|---|---|---|
| Category macro F1 | 0.8991 | 0.8125 |
| Subtype macro F1 | 0.7111 | 0.6790 |
| Subtype accuracy | 0.7919 | 0.6946 |
| False alarms on benign | 0.224% | 23.744% |
| Missed attacks | 4.668% | 1.123% |


## Weakest subtypes (Stage 3, given the right category)

| Subtype | Precision | Recall | F1 | Test rows |
|---|---|---|---|---|
| recon_host-disc-tcp-syn-ping | 0.000 | 0.000 | 0.000 | 670 |
| recon_host-disc-arp-ping | 0.227 | 0.008 | 0.015 | 655 |
| recon_port-scan | 0.143 | 0.114 | 0.127 | 677 |
| recon_host-disc-tcp-ack-ping | 0.191 | 0.107 | 0.137 | 646 |
| recon_host-disc-udp-ping | 0.209 | 0.119 | 0.152 | 673 |
| recon_host-disc-tcp-syn-stealth | 0.165 | 0.526 | 0.251 | 643 |
| recon_vuln-scan | 0.235 | 0.379 | 0.290 | 647 |
| recon_os-scan | 0.903 | 0.187 | 0.310 | 694 |


## Training details

| Model | Details |
|---|---|
| stage1 | {"epochs_run": 20, "best_epoch": 20, "train_rows": 103131, "classes": 2, "train_seconds": 13.8} |
| stage2 | {"epochs_run": 20, "best_epoch": 20, "train_rows": 56315, "classes": 7, "train_seconds": 5.8} |
| stage3_bruteforce | {"epochs_run": 20, "best_epoch": 20, "train_rows": 1021, "classes": 2, "train_seconds": 0.2} |
| stage3_ddos | {"epochs_run": 20, "best_epoch": 17, "train_rows": 11524, "classes": 12, "train_seconds": 1.3} |
| stage3_dos | {"epochs_run": 13, "best_epoch": 10, "train_rows": 12284, "classes": 12, "train_seconds": 0.9} |
| stage3_malware | {"epochs_run": 16, "best_epoch": 13, "train_rows": 5033, "classes": 2, "train_seconds": 0.5} |
| stage3_mitm | {"epochs_run": 16, "best_epoch": 13, "train_rows": 5142, "classes": 3, "train_seconds": 0.5} |
| stage3_recon | {"epochs_run": 12, "best_epoch": 9, "train_rows": 19460, "classes": 9, "train_seconds": 1.3} |
| stage3_web | {"epochs_run": 20, "best_epoch": 20, "train_rows": 1616, "classes": 4, "train_seconds": 0.2} |
| single_stage | {"epochs_run": 20, "best_epoch": 20, "train_rows": 102896, "classes": 45, "train_seconds": 10.8} |


## Consistency checks

- PASS: Chained predictions use only known subtypes
- PASS: Chained subtype always belongs to the chained category
- PASS: All metrics within [0, 1]
- PASS: Stage 3 test rows = attack rows without rare subtypes
