# Preprocessing Report: DataSense CIC-IIoT 2025

Generated: 2026-11-19 20:39


## 1. Decisions

- Split: 70% train / 10% validation / 20% test, stratified by subtype (exact cut inside every subtype).
- Validation and test keep the real class distribution; balancing touches the training data only.
- Balancing: classes above the cap are undersampled at random; class weights cover the rest.
- Stage 3 leaves out subtypes with fewer than 100 samples in the whole dataset; they still count in Stages 1 and 2.
- Scaling: log(1 + x) then standardisation, fitted on the train split only and saved for the models. Stored data stays unscaled (XGBoost does not need scaling; KNN and CNN apply the saved scaler).
- DataSense: subtypes that differ only by destination port were merged (84 → 50 subtypes), because port columns were dropped as leakage.


## 2. Split sizes

| Split | Rows | Share (%) |
|---|---|---|
| train | 103,131 | 70.00 |
| val | 14,732 | 10.00 |
| test | 29,465 | 20.00 |
| total | 147,328 | 100.00 |


### Per subtype

| Subtype | Train | Val | Test | Total | Stage 3 |
|---|---|---|---|---|---|
| benign | 46,816 | 6,688 | 13,376 | 66,880 | - |
| malware_mirai-udp-flood | 2,682 | 383 | 766 | 3,831 | yes |
| mitm_arp-spoofing | 2,597 | 371 | 742 | 3,710 | yes |
| recon_os-scan | 2,428 | 346 | 694 | 3,468 | yes |
| recon_port-scan | 2,369 | 338 | 677 | 3,384 | yes |
| recon_host-disc-udp-ping | 2,357 | 337 | 673 | 3,367 | yes |
| malware_mirai-syn-flood | 2,351 | 336 | 672 | 3,359 | yes |
| recon_host-disc-tcp-syn-ping | 2,344 | 335 | 670 | 3,349 | yes |
| recon_host-disc-arp-ping | 2,292 | 328 | 655 | 3,275 | yes |
| recon_vuln-scan | 2,264 | 323 | 647 | 3,234 | yes |
| recon_host-disc-tcp-ack-ping | 2,262 | 324 | 646 | 3,232 | yes |
| recon_host-disc-tcp-syn-stealth | 2,250 | 321 | 643 | 3,214 | yes |
| mitm_ip-spoofing | 2,126 | 304 | 607 | 3,037 | yes |
| dos_syn-flood | 1,386 | 198 | 396 | 1,980 | yes |
| dos_tcp-flood | 1,380 | 198 | 394 | 1,972 | yes |
| dos_udp-flood | 1,168 | 166 | 334 | 1,668 | yes |
| dos_icmp-flood | 1,149 | 164 | 328 | 1,641 | yes |
| dos_synonymousip-flood | 1,114 | 160 | 318 | 1,592 | yes |
| dos_udp-frag-flood | 1,086 | 155 | 310 | 1,551 | yes |
| dos_icmp-frag-flood | 1,086 | 155 | 310 | 1,551 | yes |
| dos_push-ack-flood | 1,072 | 154 | 306 | 1,532 | yes |
| dos_ack-frag-flood | 1,071 | 153 | 306 | 1,530 | yes |
| dos_rst-fin-flood | 1,063 | 151 | 304 | 1,518 | yes |
| ddos_http-flood | 1,045 | 149 | 299 | 1,493 | yes |
| ddos_udp-frag-flood | 1,040 | 148 | 297 | 1,485 | yes |
| ddos_udp-flood | 1,036 | 148 | 296 | 1,480 | yes |
| ddos_icmp-flood | 1,036 | 148 | 296 | 1,480 | yes |
| ddos_ack-frag-flood | 1,030 | 148 | 294 | 1,472 | yes |
| ddos_push-ack-flood | 1,030 | 148 | 294 | 1,472 | yes |
| ddos_rst-fin-flood | 1,030 | 147 | 294 | 1,471 | yes |
| ddos_syn-flood | 1,025 | 146 | 293 | 1,464 | yes |
| ddos_tcp-flood | 1,025 | 146 | 293 | 1,464 | yes |
| ddos_synonymousip-flood | 1,023 | 147 | 292 | 1,462 | yes |
| ddos_icmp-frag-flood | 1,020 | 146 | 291 | 1,457 | yes |
| recon_ping-sweep | 894 | 128 | 255 | 1,277 | yes |
| web_sql-injection-blind | 682 | 98 | 195 | 975 | yes |
| web_command-injection | 671 | 95 | 192 | 958 | yes |
| bruteforce_dictionary-telnet | 550 | 79 | 157 | 786 | yes |
| dos_http-flood | 545 | 77 | 156 | 778 | yes |
| bruteforce_dictionary-ssh | 471 | 67 | 135 | 673 | yes |
| mitm_impersonation | 419 | 59 | 120 | 598 | yes |
| ddos_slowloris | 184 | 26 | 53 | 263 | yes |
| dos_slowloris | 164 | 24 | 47 | 235 | yes |
| web_xss | 149 | 21 | 43 | 213 | yes |
| web_backdoor-upload | 114 | 16 | 33 | 163 | yes |
| web_sql-injection | 63 | 9 | 18 | 90 | left out (rare) |
| ddos_connect-flood | 43 | 6 | 12 | 61 | left out (rare) |
| ddos_mqtt-publish-flood | 43 | 6 | 12 | 61 | left out (rare) |
| dos_connect-flood | 43 | 6 | 12 | 61 | left out (rare) |
| dos_mqtt-publish-flood | 43 | 6 | 12 | 61 | left out (rare) |


## 3. Balanced training sets per stage


### Stage 1: benign / attack (cap: none)

| Class | Available in train | Used | Share (%) | Class weight |
|---|---|---|---|---|
| Attack | 56,315 | 56,315 | 54.61 | 0.9157 |
| Benign | 46,816 | 46,816 | 45.39 | 1.1015 |

Total: **103,131 rows**, imbalance (largest / smallest): **1.2x**.


### Stage 2: attack category (cap: none)

| Class | Available in train | Used | Share (%) | Class weight |
|---|---|---|---|---|
| recon | 19,460 | 19,460 | 34.56 | 0.4134 |
| dos | 12,370 | 12,370 | 21.97 | 0.6504 |
| ddos | 11,610 | 11,610 | 20.62 | 0.6929 |
| mitm | 5,142 | 5,142 | 9.13 | 1.5646 |
| malware | 5,033 | 5,033 | 8.94 | 1.5985 |
| web | 1,679 | 1,679 | 2.98 | 4.7915 |
| bruteforce | 1,021 | 1,021 | 1.81 | 7.8795 |

Total: **56,315 rows**, imbalance (largest / smallest): **19.1x**.


### Stage 3: attack subtype (cap: none)

| Class | Available in train | Used | Share (%) | Class weight |
|---|---|---|---|---|
| malware_mirai-udp-flood | 2,682 | 2,682 | 4.78 | 0.4752 |
| mitm_arp-spoofing | 2,597 | 2,597 | 4.63 | 0.4908 |
| recon_os-scan | 2,428 | 2,428 | 4.33 | 0.5249 |
| recon_port-scan | 2,369 | 2,369 | 4.22 | 0.538 |
| recon_host-disc-udp-ping | 2,357 | 2,357 | 4.20 | 0.5407 |
| malware_mirai-syn-flood | 2,351 | 2,351 | 4.19 | 0.5421 |
| recon_host-disc-tcp-syn-ping | 2,344 | 2,344 | 4.18 | 0.5437 |
| recon_host-disc-arp-ping | 2,292 | 2,292 | 4.09 | 0.5561 |
| recon_vuln-scan | 2,264 | 2,264 | 4.04 | 0.563 |
| recon_host-disc-tcp-ack-ping | 2,262 | 2,262 | 4.03 | 0.5635 |
| recon_host-disc-tcp-syn-stealth | 2,250 | 2,250 | 4.01 | 0.5665 |
| mitm_ip-spoofing | 2,126 | 2,126 | 3.79 | 0.5995 |
| dos_syn-flood | 1,386 | 1,386 | 2.47 | 0.9196 |
| dos_tcp-flood | 1,380 | 1,380 | 2.46 | 0.9236 |
| dos_udp-flood | 1,168 | 1,168 | 2.08 | 1.0912 |
| dos_icmp-flood | 1,149 | 1,149 | 2.05 | 1.1093 |
| dos_synonymousip-flood | 1,114 | 1,114 | 1.99 | 1.1441 |
| dos_icmp-frag-flood | 1,086 | 1,086 | 1.94 | 1.1736 |
| dos_udp-frag-flood | 1,086 | 1,086 | 1.94 | 1.1736 |
| dos_push-ack-flood | 1,072 | 1,072 | 1.91 | 1.1889 |
| dos_ack-frag-flood | 1,071 | 1,071 | 1.91 | 1.1901 |
| dos_rst-fin-flood | 1,063 | 1,063 | 1.90 | 1.199 |
| ddos_http-flood | 1,045 | 1,045 | 1.86 | 1.2197 |
| ddos_udp-frag-flood | 1,040 | 1,040 | 1.85 | 1.2255 |
| ddos_icmp-flood | 1,036 | 1,036 | 1.85 | 1.2303 |
| ddos_udp-flood | 1,036 | 1,036 | 1.85 | 1.2303 |
| ddos_push-ack-flood | 1,030 | 1,030 | 1.84 | 1.2374 |
| ddos_rst-fin-flood | 1,030 | 1,030 | 1.84 | 1.2374 |
| ddos_ack-frag-flood | 1,030 | 1,030 | 1.84 | 1.2374 |
| ddos_tcp-flood | 1,025 | 1,025 | 1.83 | 1.2435 |
| ddos_syn-flood | 1,025 | 1,025 | 1.83 | 1.2435 |
| ddos_synonymousip-flood | 1,023 | 1,023 | 1.82 | 1.2459 |
| ddos_icmp-frag-flood | 1,020 | 1,020 | 1.82 | 1.2496 |
| recon_ping-sweep | 894 | 894 | 1.59 | 1.4257 |
| web_sql-injection-blind | 682 | 682 | 1.22 | 1.8688 |
| web_command-injection | 671 | 671 | 1.20 | 1.8995 |
| bruteforce_dictionary-telnet | 550 | 550 | 0.98 | 2.3174 |
| dos_http-flood | 545 | 545 | 0.97 | 2.3386 |
| bruteforce_dictionary-ssh | 471 | 471 | 0.84 | 2.706 |
| mitm_impersonation | 419 | 419 | 0.75 | 3.0419 |
| ddos_slowloris | 184 | 184 | 0.33 | 6.9269 |
| dos_slowloris | 164 | 164 | 0.29 | 7.7716 |
| web_xss | 149 | 149 | 0.27 | 8.554 |
| web_backdoor-upload | 114 | 114 | 0.20 | 11.1802 |

Total: **56,080 rows**, imbalance (largest / smallest): **23.5x**.


## 4. Scaling

`StandardScaler` fitted on **103,131 training rows** after `log(1 + x)`. 64 features. Validation and test never influence the scaler.


## 5. Stage 3 families (hierarchical)

Stage 3 has one model per attack category; it only chooses among the subtypes of the category predicted by Stage 2. A category with a single subtype needs no model.

| Category | Subtypes | Members |
|---|---|---|
| bruteforce | 2 | bruteforce_dictionary-ssh, bruteforce_dictionary-telnet |
| ddos | 12 | ddos_ack-frag-flood, ddos_http-flood, ddos_icmp-flood, ddos_icmp-frag-flood, ddos_push-ack-flood, ddos_rst-fin-flood, ddos_slowloris, ddos_syn-flood, ddos_synonymousip-flood, ddos_tcp-flood, ddos_udp-flood, ddos_udp-frag-flood |
| dos | 12 | dos_ack-frag-flood, dos_http-flood, dos_icmp-flood, dos_icmp-frag-flood, dos_push-ack-flood, dos_rst-fin-flood, dos_slowloris, dos_syn-flood, dos_synonymousip-flood, dos_tcp-flood, dos_udp-flood, dos_udp-frag-flood |
| malware | 2 | malware_mirai-syn-flood, malware_mirai-udp-flood |
| mitm | 3 | mitm_arp-spoofing, mitm_impersonation, mitm_ip-spoofing |
| recon | 9 | recon_host-disc-arp-ping, recon_host-disc-tcp-ack-ping, recon_host-disc-tcp-syn-ping, recon_host-disc-tcp-syn-stealth, recon_host-disc-udp-ping, recon_os-scan, recon_ping-sweep, recon_port-scan, recon_vuln-scan |
| web | 4 | web_backdoor-upload, web_command-injection, web_sql-injection-blind, web_xss |


## 6. Consistency checks

| Check | Result | Detail |
|---|---|---|
| No identical rows shared by train and val | PASS | 0 shared |
| No identical rows shared by train and test | PASS | 0 shared |
| No identical rows shared by val and test | PASS | 0 shared |
| Every subtype split 70/10/20 (max deviation < 1 point) | PASS | max deviation 0.25 points |
| Every non-rare subtype present in train, val and test | PASS | all present |
| Split rows add up to the cleaned dataset | PASS | 147,328 rows |


## 7. Output files

- `data/splits/datasense2025/train/`, `val/`, `test/`: full splits, unscaled
- `data/splits/datasense2025/stage1_train.parquet`, `stage2_train.parquet`, `stage3_train.parquet`: balanced training sets
- `data/splits/datasense2025/scaler.joblib`: fitted scaler + feature order
- `data/splits/datasense2025/meta.json`: classes, class weights, decisions
- Run time: 1 s
