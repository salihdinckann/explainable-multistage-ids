# Cleaning Report: IoMT CIC-BCCC 2024

Generated: 2026-11-19 20:34


## 1. Input files

| File | Size (MB) | Rows | Columns |
|---|---|---|---|
| Benign Traffic.csv | 22.2 | 32,620 | 85 |
| DDoS ICMP Flood.csv | 1.7 | 2,552 | 85 |
| DDoS UDP Flood.csv | 1.7 | 2,576 | 85 |
| DoS ICMP Flood.csv | 1.4 | 2,107 | 85 |
| DoS TCP Flood.csv | 1105.9 | 2,106,916 | 85 |
| DoS UDP Flood.csv | 2.0 | 3,115 | 85 |
| MITM ARP Spoofing.csv | 0.7 | 1,053 | 85 |
| MQTT DDoS Publish Flood.csv | 200.8 | 413,913 | 85 |
| MQTT DoS Connect Flood.csv | 142.4 | 238,031 | 85 |
| MQTT DoS Publish Flood.csv | 0.7 | 953 | 85 |
| MQTT Malformed.csv | 1.3 | 2,246 | 85 |
| Recon OS Scan.csv | 37.5 | 85,317 | 85 |
| Recon Ping Sweep.csv | 0.0 | 71 | 85 |
| Recon Port Scan.csv | 214.0 | 485,522 | 85 |
| Recon Vulnerability Scan.csv | 3.8 | 8,321 | 85 |

Merged data: **3,385,313 rows, 85 columns**. All files share the same columns.


## 2. Label structure (multi-stage)

| Stage | New column | Source column | Description |
|---|---|---|---|
| Stage 1 | is_attack | Label | 0 = benign, 1 = attack |
| Stage 2 | category | Attack Name (grouped) | Attack family from the CICIoMT2024 paper |
| Stage 3 | subtype | Attack Name | Individual attack |

| Category | Attack names |
|---|---|
| benign | Benign Traffic |
| dos | DoS TCP Flood, DoS ICMP Flood, DoS UDP Flood |
| ddos | DDoS ICMP Flood, DDoS UDP Flood |
| mqtt | MQTT DDoS Publish Flood, MQTT DoS Connect Flood, MQTT DoS Publish Flood, MQTT Malformed |
| recon | Recon OS Scan, Recon Port Scan, Recon Vulnerability Scan, Recon Ping Sweep |
| spoofing | MITM ARP Spoofing |


## 3. Data-quality finding: background traffic labelled as attack

Every flow has `Protocol = 6` (TCP). ICMP, UDP and ARP attacks do not create TCP flows, so the rows in those files cannot be the attack itself. The table shows they look like benign traffic: most are MQTT sessions to the broker (10.0.0.254:1883) with the same packet counts as benign flows.

| Attack name | Rows | To MQTT broker (%) | Median fwd packets | Median duration (s) | Non-TCP attack |
|---|---|---|---|---|---|
| DoS TCP Flood | 2,106,916 | 0.1 | 25 | 117.73 |  |
| Recon Port Scan | 485,522 | 0.1 | 1 | 0.29 |  |
| MQTT DDoS Publish Flood | 413,913 | 0.0 | 2 | 0.00 |  |
| MQTT DoS Connect Flood | 238,031 | 0.1 | 5 | 0.44 |  |
| Recon OS Scan | 85,317 | 0.4 | 1 | 0.28 |  |
| Benign Traffic | 32,620 | 69.2 | 9 | 116.00 |  |
| Recon Vulnerability Scan | 8,321 | 0.6 | 1 | 0.20 |  |
| DoS UDP Flood | 3,115 | 52.9 | 7 | 60.01 | yes |
| DDoS UDP Flood | 2,576 | 55.9 | 8 | 61.05 | yes |
| DDoS ICMP Flood | 2,552 | 59.6 | 8 | 61.04 | yes |
| MQTT Malformed | 2,246 | 7.9 | 5 | 0.01 |  |
| DoS ICMP Flood | 2,107 | 67.2 | 9 | 91.00 | yes |
| MITM ARP Spoofing | 1,053 | 59.1 | 8 | 60.01 | yes |
| MQTT DoS Publish Flood | 953 | 18.9 | 4225 | 119.84 |  |
| Recon Ping Sweep | 71 | 70.4 | 7 | 60.00 | yes |

Decision: non-TCP attack classes dropped (`DROP_NON_TCP_ATTACKS=True`). Keeping them would let the model separate them by capture-session artefacts (e.g. flow duration) and report accuracy that does not reflect attack detection.


## 4. Dropped columns

| Group | Count | Columns | Reason |
|---|---|---|---|
| Identity / time (data leakage) | 6 | Flow ID, Src IP, Src Port, Dst IP, Dst Port, Timestamp | Hosts, ports and capture time identify the attack session instead of the attack |
| Original labels | 2 | Attack Name, Label | Converted into the new label columns |


## 5. Row cleaning steps

| Step | Before | Removed | After | Reason |
|---|---|---|---|---|
| Non-TCP attack rows | 3,385,313 | 11,474 | 3,373,839 | Background TCP traffic mislabelled as ICMP/UDP/ARP attacks |
| NaN / Inf | 3,373,839 | 0 | 3,373,839 | Rows with missing or infinite values |
| Negative IAT | 3,373,839 | 16 | 3,373,823 | Negative inter-arrival time (timing error in the flow meter) |
| Duplicate rows | 3,373,823 | 751,107 | 2,622,716 | Rows with identical features and label |


Constant (single-value) columns removed: **6** ['Protocol', 'Bwd PSH Flags', 'Bwd URG Flags', 'Fwd Bytes/Bulk Avg', 'Fwd Packet/Bulk Avg', 'Fwd Bulk Rate Avg']

Rows with identical features but different labels: **65,433** (kept, informational only; indistinguishable for any model)


### Most common label combinations among those rows

| Subtypes sharing the same features | Feature vectors |
|---|---|
| recon_os_scan + recon_port_scan | 26,929 |
| mqtt_ddos_publish_flood + mqtt_dos_connect_flood | 4,894 |
| recon_port_scan + recon_vulnerability_scan | 364 |
| recon_os_scan + recon_vulnerability_scan | 240 |
| mqtt_dos_connect_flood + mqtt_malformed | 97 |
| recon_os_scan + recon_port_scan + recon_vulnerability_scan | 25 |
| dos_tcp_flood + mqtt_ddos_publish_flood | 21 |
| benign + mqtt_ddos_publish_flood | 20 |

Almost all conflicts are inside one category (OS scan vs port scan, MQTT flood variants): single-packet probes look the same on the wire. This caps Stage 3 accuracy for these subtypes but hardly affects Stage 1 and Stage 2.


### Duplicate share per subtype (before removal)

| Subtype | Duplicates (%) |
|---|---|
| recon_port_scan | 86.2 |
| mqtt_ddos_publish_flood | 59.0 |
| recon_os_scan | 50.6 |
| recon_vulnerability_scan | 10.2 |
| mqtt_dos_connect_flood | 4.8 |
| mqtt_malformed | 4.0 |
| dos_tcp_flood | 1.5 |
| benign | 1.0 |
| mqtt_dos_publish_flood | 0.0 |

Scan and flood flows are often identical (one tiny packet per port), so high duplicate shares there are expected.


## 6. Summary

|  | Before | After | Difference |
|---|---|---|---|
| Rows | 3,385,313 | 2,622,716 | 762,597 (22.5%) |
| Columns | 85 | 71 features + 3 labels | 14 |
| Memory | - | 1028.0 MB | - |


## 7. Per-subtype before / after

| Subtype | Before | After | Kept (%) |
|---|---|---|---|
| dos_tcp_flood | 2,106,916 | 2,074,528 | 98.5 |
| recon_port_scan | 485,522 | 66,827 | 13.8 |
| mqtt_ddos_publish_flood | 413,913 | 169,726 | 41.0 |
| mqtt_dos_connect_flood | 238,031 | 226,646 | 95.2 |
| recon_os_scan | 85,317 | 42,137 | 49.4 |
| benign | 32,620 | 32,268 | 98.9 |
| recon_vulnerability_scan | 8,321 | 7,474 | 89.8 |
| dos_udp_flood | 3,115 | 0 | 0.0 |
| ddos_udp_flood | 2,576 | 0 | 0.0 |
| ddos_icmp_flood | 2,552 | 0 | 0.0 |
| mqtt_malformed | 2,246 | 2,157 | 96.0 |
| dos_icmp_flood | 2,107 | 0 | 0.0 |
| mitm_arp_spoofing | 1,053 | 0 | 0.0 |
| mqtt_dos_publish_flood | 953 | 953 | 100.0 |
| recon_ping_sweep | 71 | 0 | 0.0 |


## 8. Class distribution of the clean data


### Stage 1: benign / attack

| Class | Count | Share (%) |
|---|---|---|
| Attack | 2,590,448 | 98.77 |
| Benign | 32,268 | 1.23 |


### Stage 2: category

| Category | Count | Share (%) |
|---|---|---|
| dos | 2,074,528 | 79.10 |
| mqtt | 399,482 | 15.23 |
| recon | 116,438 | 4.44 |
| benign | 32,268 | 1.23 |


### Stage 3: subtype (9 classes)

| Subtype | Count | Share (%) |
|---|---|---|
| dos_tcp_flood | 2,074,528 | 79.10 |
| mqtt_dos_connect_flood | 226,646 | 8.64 |
| mqtt_ddos_publish_flood | 169,726 | 6.47 |
| recon_port_scan | 66,827 | 2.55 |
| recon_os_scan | 42,137 | 1.61 |
| benign | 32,268 | 1.23 |
| recon_vulnerability_scan | 7,474 | 0.28 |
| mqtt_malformed | 2,157 | 0.08 |
| mqtt_dos_publish_flood | 953 | 0.04 |


## 9. Warnings

- Stage 3 subtypes with fewer than 100 samples: **0** 
- Benign traffic is only **1.23%** of the clean data; Stage 1 needs balanced sampling.
- Stage 2 imbalance ratio (largest / smallest category): dos 2,074,528 / benign 32,268 = **64.3x**
- No normalisation at this step; it will be fitted on the training split only.


## 10. Remaining features

`Flow Duration`, `Total Fwd Packet`, `Total Bwd packets`, `Total Length of Fwd Packet`, `Total Length of Bwd Packet`, `Fwd Packet Length Max`, `Fwd Packet Length Min`, `Fwd Packet Length Mean`, `Fwd Packet Length Std`, `Bwd Packet Length Max`, `Bwd Packet Length Min`, `Bwd Packet Length Mean`, `Bwd Packet Length Std`, `Flow Bytes/s`, `Flow Packets/s`, `Flow IAT Mean`, `Flow IAT Std`, `Flow IAT Max`, `Flow IAT Min`, `Fwd IAT Total`, `Fwd IAT Mean`, `Fwd IAT Std`, `Fwd IAT Max`, `Fwd IAT Min`, `Bwd IAT Total`, `Bwd IAT Mean`, `Bwd IAT Std`, `Bwd IAT Max`, `Bwd IAT Min`, `Fwd PSH Flags`, `Fwd URG Flags`, `Fwd Header Length`, `Bwd Header Length`, `Fwd Packets/s`, `Bwd Packets/s`, `Packet Length Min`, `Packet Length Max`, `Packet Length Mean`, `Packet Length Std`, `Packet Length Variance`, `FIN Flag Count`, `SYN Flag Count`, `RST Flag Count`, `PSH Flag Count`, `ACK Flag Count`, `URG Flag Count`, `CWR Flag Count`, `ECE Flag Count`, `Down/Up Ratio`, `Average Packet Size`, `Fwd Segment Size Avg`, `Bwd Segment Size Avg`, `Bwd Bytes/Bulk Avg`, `Bwd Packet/Bulk Avg`, `Bwd Bulk Rate Avg`, `Subflow Fwd Packets`, `Subflow Fwd Bytes`, `Subflow Bwd Packets`, `Subflow Bwd Bytes`, `FWD Init Win Bytes`, `Bwd Init Win Bytes`, `Fwd Act Data Pkts`, `Fwd Seg Size Min`, `Active Mean`, `Active Std`, `Active Max`, `Active Min`, `Idle Mean`, `Idle Std`, `Idle Max`, `Idle Min`


## 11. Output files

- `data/processed/iomt2024.parquet`: clean data (239.2 MB)
- `data/processed/iomt2024_sample.csv`: 1000-row random sample for Excel
- `results/reports/iomt2024_class_counts.csv`: all class counts
