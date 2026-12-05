# Preprocessing Report: CIC-IoT-2023

Generated: 2026-11-19 20:42


## 1. Decisions

- Split: 70% train / 10% validation / 20% test, stratified by subtype (exact cut inside every subtype).
- Validation and test keep the real class distribution; balancing touches the training data only.
- Balancing: classes above the cap are undersampled at random; class weights cover the rest.
- Stage 3 leaves out subtypes with fewer than 100 samples in the whole dataset; they still count in Stages 1 and 2.
- Scaling: log(1 + x) then standardisation, fitted on the train split only and saved for the models. Stored data stays unscaled (XGBoost does not need scaling; KNN and CNN apply the saved scaler).


## 2. Split sizes

| Split | Rows | Share (%) |
|---|---|---|
| train | 19,488,397 | 70.00 |
| val | 2,784,060 | 10.00 |
| test | 5,568,113 | 20.00 |
| total | 27,840,570 | 100.00 |


### Per subtype

| Subtype | Train | Val | Test | Total | Stage 3 |
|---|---|---|---|---|---|
| ddos-udp_flood | 3,788,601 | 541,229 | 1,082,457 | 5,412,287 | yes |
| ddos-synonymousip_flood | 2,139,122 | 305,588 | 611,178 | 3,055,888 | yes |
| dos-udp_flood | 2,069,637 | 295,663 | 591,325 | 2,956,625 | yes |
| ddos-syn_flood | 1,320,626 | 188,660 | 377,322 | 1,886,608 | yes |
| dos-tcp_flood | 1,233,443 | 176,206 | 352,412 | 1,762,061 | yes |
| ddos-icmp_flood | 1,226,643 | 175,235 | 350,469 | 1,752,347 | yes |
| dos-syn_flood | 1,135,380 | 162,197 | 324,394 | 1,621,971 | yes |
| ddos-pshack_flood | 1,134,923 | 162,132 | 324,264 | 1,621,319 | yes |
| ddos-tcp_flood | 1,068,553 | 152,650 | 305,301 | 1,526,504 | yes |
| benign | 768,708 | 109,816 | 219,631 | 1,098,155 | - |
| ddos-rstfinflood | 737,535 | 105,363 | 210,724 | 1,053,622 | yes |
| mirai-udpplain | 623,403 | 89,058 | 178,115 | 890,576 | yes |
| mirai-greeth_flood | 459,627 | 65,661 | 131,322 | 656,610 | yes |
| mirai-greip_flood | 379,130 | 54,161 | 108,323 | 541,614 | yes |
| ddos-icmp_fragmentation | 309,537 | 44,220 | 88,439 | 442,196 | yes |
| mitm-arpspoofing | 215,311 | 30,759 | 61,517 | 307,587 | yes |
| ddos-udp_fragmentation | 200,848 | 28,692 | 57,385 | 286,925 | yes |
| ddos-ack_fragmentation | 191,276 | 27,326 | 54,650 | 273,252 | yes |
| dns_spoofing | 125,160 | 17,880 | 35,760 | 178,800 | yes |
| recon-hostdiscovery | 93,997 | 13,429 | 26,856 | 134,282 | yes |
| recon-osscan | 68,543 | 9,791 | 19,584 | 97,918 | yes |
| recon-portscan | 57,339 | 8,191 | 16,383 | 81,913 | yes |
| dos-http_flood | 50,248 | 7,178 | 14,357 | 71,783 | yes |
| vulnerabilityscan | 26,167 | 3,739 | 7,476 | 37,382 | yes |
| ddos-http_flood | 20,140 | 2,878 | 5,754 | 28,772 | yes |
| ddos-slowloris | 16,398 | 2,343 | 4,685 | 23,426 | yes |
| dictionarybruteforce | 9,145 | 1,306 | 2,613 | 13,064 | yes |
| browserhijacking | 4,101 | 586 | 1,172 | 5,859 | yes |
| commandinjection | 3,786 | 541 | 1,082 | 5,409 | yes |
| sqlinjection | 3,671 | 525 | 1,049 | 5,245 | yes |
| xss | 2,692 | 385 | 769 | 3,846 | yes |
| backdoor_malware | 2,253 | 321 | 644 | 3,218 | yes |
| recon-pingsweep | 1,578 | 225 | 451 | 2,254 | yes |
| uploading_attack | 876 | 126 | 250 | 1,252 | yes |


## 3. Balanced training sets per stage


### Stage 1: benign / attack (cap: 1,000,000 per class)

| Class | Available in train | Used | Share (%) | Class weight |
|---|---|---|---|---|
| Attack | 18,719,689 | 1,000,758 | 56.56 | 0.8841 |
| Benign | 768,708 | 768,708 | 43.44 | 1.1509 |

Total: **1,769,466 rows**, imbalance (largest / smallest): **1.3x**.


### Stage 2: attack category (cap: 500,000 per class)

| Class | Available in train | Used | Share (%) | Class weight |
|---|---|---|---|---|
| ddos | 12,154,202 | 500,431 | 23.67 | 0.6036 |
| dos | 4,488,708 | 500,150 | 23.65 | 0.604 |
| mirai | 1,462,160 | 499,318 | 23.61 | 0.605 |
| spoofing | 340,471 | 340,471 | 16.10 | 0.8872 |
| recon | 247,624 | 247,624 | 11.71 | 1.2199 |
| web | 17,379 | 17,379 | 0.82 | 17.3816 |
| bruteforce | 9,145 | 9,145 | 0.43 | 33.0316 |

Total: **2,114,518 rows**, imbalance (largest / smallest): **54.7x**.


### Stage 3: attack subtype (cap: 100,000 per class)

| Class | Available in train | Used | Share (%) | Class weight |
|---|---|---|---|---|
| ddos-tcp_flood | 1,068,553 | 101,133 | 4.68 | 0.6478 |
| ddos-rstfinflood | 737,535 | 100,622 | 4.65 | 0.6511 |
| dos-udp_flood | 2,069,637 | 100,489 | 4.65 | 0.652 |
| mitm-arpspoofing | 215,311 | 100,391 | 4.64 | 0.6526 |
| ddos-pshack_flood | 1,134,923 | 100,308 | 4.64 | 0.6531 |
| ddos-icmp_flood | 1,226,643 | 100,213 | 4.64 | 0.6538 |
| ddos-synonymousip_flood | 2,139,122 | 100,187 | 4.63 | 0.6539 |
| dos-syn_flood | 1,135,380 | 100,126 | 4.63 | 0.6543 |
| dns_spoofing | 125,160 | 100,068 | 4.63 | 0.6547 |
| ddos-udp_fragmentation | 200,848 | 100,057 | 4.63 | 0.6548 |
| ddos-syn_flood | 1,320,626 | 99,962 | 4.62 | 0.6554 |
| ddos-ack_fragmentation | 191,276 | 99,878 | 4.62 | 0.656 |
| mirai-greeth_flood | 459,627 | 99,806 | 4.62 | 0.6564 |
| dos-tcp_flood | 1,233,443 | 99,776 | 4.61 | 0.6566 |
| ddos-icmp_fragmentation | 309,537 | 99,709 | 4.61 | 0.6571 |
| mirai-udpplain | 623,403 | 99,496 | 4.60 | 0.6585 |
| mirai-greip_flood | 379,130 | 99,486 | 4.60 | 0.6585 |
| ddos-udp_flood | 3,788,601 | 99,360 | 4.60 | 0.6594 |
| recon-hostdiscovery | 93,997 | 93,997 | 4.35 | 0.697 |
| recon-osscan | 68,543 | 68,543 | 3.17 | 0.9558 |
| recon-portscan | 57,339 | 57,339 | 2.65 | 1.1426 |
| dos-http_flood | 50,248 | 50,248 | 2.32 | 1.3038 |
| vulnerabilityscan | 26,167 | 26,167 | 1.21 | 2.5037 |
| ddos-http_flood | 20,140 | 20,140 | 0.93 | 3.253 |
| ddos-slowloris | 16,398 | 16,398 | 0.76 | 3.9953 |
| dictionarybruteforce | 9,145 | 9,145 | 0.42 | 7.164 |
| browserhijacking | 4,101 | 4,101 | 0.19 | 15.9754 |
| commandinjection | 3,786 | 3,786 | 0.18 | 17.3046 |
| sqlinjection | 3,671 | 3,671 | 0.17 | 17.8467 |
| xss | 2,692 | 2,692 | 0.12 | 24.337 |
| backdoor_malware | 2,253 | 2,253 | 0.10 | 29.0791 |
| recon-pingsweep | 1,578 | 1,578 | 0.07 | 41.5179 |
| uploading_attack | 876 | 876 | 0.04 | 74.789 |

Total: **2,162,001 rows**, imbalance (largest / smallest): **115.4x**.


## 4. Scaling

`StandardScaler` fitted on **19,488,397 training rows** after `log(1 + x)`. 43 features. Validation and test never influence the scaler.


## 5. Stage 3 families (hierarchical)

Stage 3 has one model per attack category; it only chooses among the subtypes of the category predicted by Stage 2. A category with a single subtype needs no model.

| Category | Subtypes | Members |
|---|---|---|
| bruteforce | 1 | dictionarybruteforce |
| ddos | 12 | ddos-ack_fragmentation, ddos-http_flood, ddos-icmp_flood, ddos-icmp_fragmentation, ddos-pshack_flood, ddos-rstfinflood, ddos-slowloris, ddos-syn_flood, ddos-synonymousip_flood, ddos-tcp_flood, ddos-udp_flood, ddos-udp_fragmentation |
| dos | 4 | dos-http_flood, dos-syn_flood, dos-tcp_flood, dos-udp_flood |
| mirai | 3 | mirai-greeth_flood, mirai-greip_flood, mirai-udpplain |
| recon | 5 | recon-hostdiscovery, recon-osscan, recon-pingsweep, recon-portscan, vulnerabilityscan |
| spoofing | 2 | dns_spoofing, mitm-arpspoofing |
| web | 6 | backdoor_malware, browserhijacking, commandinjection, sqlinjection, uploading_attack, xss |


## 6. Consistency checks

| Check | Result | Detail |
|---|---|---|
| No identical rows shared by train and val | PASS | 0 shared |
| No identical rows shared by train and test | PASS | 0 shared |
| No identical rows shared by val and test | PASS | 0 shared |
| Every subtype split 70/10/20 (max deviation < 1 point) | PASS | max deviation 0.06 points |
| Every non-rare subtype present in train, val and test | PASS | all present |
| Split rows add up to the cleaned dataset | PASS | 27,840,570 rows |


## 7. Output files

- `data/splits/ciciot2023/train/`, `val/`, `test/`: full splits, unscaled
- `data/splits/ciciot2023/stage1_train.parquet`, `stage2_train.parquet`, `stage3_train.parquet`: balanced training sets
- `data/splits/ciciot2023/scaler.joblib`: fitted scaler + feature order
- `data/splits/ciciot2023/meta.json`: classes, class weights, decisions
- Run time: 156 s
