# Preprocessing Report: IoMT CIC-BCCC 2024

Generated: 2026-11-19 20:40


## 1. Decisions

- Split: 70% train / 10% validation / 20% test, stratified by subtype (exact cut inside every subtype).
- Validation and test keep the real class distribution; balancing touches the training data only.
- Balancing: classes above the cap are undersampled at random; class weights cover the rest.
- Stage 3 leaves out subtypes with fewer than 100 samples in the whole dataset; they still count in Stages 1 and 2.
- Scaling: log(1 + x) then standardisation, fitted on the train split only and saved for the models. Stored data stays unscaled (XGBoost does not need scaling; KNN and CNN apply the saved scaler).


## 2. Split sizes

| Split | Rows | Share (%) |
|---|---|---|
| train | 1,835,902 | 70.00 |
| val | 262,271 | 10.00 |
| test | 524,543 | 20.00 |
| total | 2,622,716 | 100.00 |


### Per subtype

| Subtype | Train | Val | Test | Total | Stage 3 |
|---|---|---|---|---|---|
| dos_tcp_flood | 1,452,170 | 207,452 | 414,906 | 2,074,528 | yes |
| mqtt_dos_connect_flood | 158,652 | 22,665 | 45,329 | 226,646 | yes |
| mqtt_ddos_publish_flood | 118,808 | 16,973 | 33,945 | 169,726 | yes |
| recon_port_scan | 46,779 | 6,683 | 13,365 | 66,827 | yes |
| recon_os_scan | 29,496 | 4,214 | 8,427 | 42,137 | yes |
| benign | 22,588 | 3,226 | 6,454 | 32,268 | - |
| recon_vulnerability_scan | 5,232 | 747 | 1,495 | 7,474 | yes |
| mqtt_malformed | 1,510 | 216 | 431 | 2,157 | yes |
| mqtt_dos_publish_flood | 667 | 95 | 191 | 953 | yes |


## 3. Balanced training sets per stage


### Stage 1: benign / attack (cap: 200,000 per class)

| Class | Available in train | Used | Share (%) | Class weight |
|---|---|---|---|---|
| Attack | 1,813,314 | 200,330 | 89.87 | 0.5564 |
| Benign | 22,588 | 22,588 | 10.13 | 4.9344 |

Total: **222,918 rows**, imbalance (largest / smallest): **8.9x**.


### Stage 2: attack category (cap: 200,000 per class)

| Class | Available in train | Used | Share (%) | Class weight |
|---|---|---|---|---|
| mqtt | 279,637 | 199,984 | 41.55 | 0.8023 |
| dos | 1,452,170 | 199,866 | 41.52 | 0.8028 |
| recon | 81,507 | 81,507 | 16.93 | 1.9686 |

Total: **481,357 rows**, imbalance (largest / smallest): **2.5x**.


### Stage 3: attack subtype (cap: 100,000 per class)

| Class | Available in train | Used | Share (%) | Class weight |
|---|---|---|---|---|
| mqtt_ddos_publish_flood | 118,808 | 100,058 | 26.09 | 0.4791 |
| mqtt_dos_connect_flood | 158,652 | 99,982 | 26.07 | 0.4795 |
| dos_tcp_flood | 1,452,170 | 99,816 | 26.02 | 0.4803 |
| recon_port_scan | 46,779 | 46,779 | 12.20 | 1.0249 |
| recon_os_scan | 29,496 | 29,496 | 7.69 | 1.6254 |
| recon_vulnerability_scan | 5,232 | 5,232 | 1.36 | 9.1633 |
| mqtt_malformed | 1,510 | 1,510 | 0.39 | 31.75 |
| mqtt_dos_publish_flood | 667 | 667 | 0.17 | 71.8778 |

Total: **383,540 rows**, imbalance (largest / smallest): **150.0x**.


## 4. Scaling

`StandardScaler` fitted on **1,835,902 training rows** after `log(1 + x)`. 71 features. Validation and test never influence the scaler.


## 5. Stage 3 families (hierarchical)

Stage 3 has one model per attack category; it only chooses among the subtypes of the category predicted by Stage 2. A category with a single subtype needs no model.

| Category | Subtypes | Members |
|---|---|---|
| dos | 1 | dos_tcp_flood |
| mqtt | 4 | mqtt_ddos_publish_flood, mqtt_dos_connect_flood, mqtt_dos_publish_flood, mqtt_malformed |
| recon | 3 | recon_os_scan, recon_port_scan, recon_vulnerability_scan |


## 6. Consistency checks

| Check | Result | Detail |
|---|---|---|
| No identical rows shared by train and val | PASS | 0 shared |
| No identical rows shared by train and test | PASS | 0 shared |
| No identical rows shared by val and test | PASS | 0 shared |
| Every subtype split 70/10/20 (max deviation < 1 point) | PASS | max deviation 0.04 points |
| Every non-rare subtype present in train, val and test | PASS | all present |
| Split rows add up to the cleaned dataset | PASS | 2,622,716 rows |


## 7. Output files

- `data/splits/iomt2024/train/`, `val/`, `test/`: full splits, unscaled
- `data/splits/iomt2024/stage1_train.parquet`, `stage2_train.parquet`, `stage3_train.parquet`: balanced training sets
- `data/splits/iomt2024/scaler.joblib`: fitted scaler + feature order
- `data/splits/iomt2024/meta.json`: classes, class weights, decisions
- Run time: 19 s
