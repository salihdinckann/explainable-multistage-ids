# Cleaning Report: CIC-IoT-2023 (all 169 files)

Generated: 2026-11-19 20:39


## 1. Input files

**169** CSV files (`part-00000` … `part-00168`), 13.75 GB in total, **46,686,579 rows**, 47 columns (46 features + `label`). All files share the same columns. Processed file by file because the data does not fit in memory at once.


## 2. Label structure (multi-stage)

| Stage | New column | Source column | Description |
|---|---|---|---|
| Stage 1 | is_attack | label | 0 = BenignTraffic, 1 = any attack |
| Stage 2 | category | label (grouped) | 7 attack families of the CIC-IoT-2023 paper + benign |
| Stage 3 | subtype | label | 33 attacks + benign |

| Category | Labels |
|---|---|
| web | Backdoor_Malware, BrowserHijacking, CommandInjection, SqlInjection, Uploading_Attack, XSS |
| benign | BenignTraffic |
| ddos | DDoS-ACK_Fragmentation, DDoS-HTTP_Flood, DDoS-ICMP_Flood, DDoS-ICMP_Fragmentation, DDoS-PSHACK_Flood, DDoS-RSTFINFlood, DDoS-SYN_Flood, DDoS-SlowLoris, DDoS-SynonymousIP_Flood, DDoS-TCP_Flood, DDoS-UDP_Flood, DDoS-UDP_Fragmentation |
| spoofing | DNS_Spoofing, MITM-ArpSpoofing |
| bruteforce | DictionaryBruteForce |
| dos | DoS-HTTP_Flood, DoS-SYN_Flood, DoS-TCP_Flood, DoS-UDP_Flood |
| mirai | Mirai-greeth_flood, Mirai-greip_flood, Mirai-udpplain |
| recon | Recon-HostDiscovery, Recon-OSScan, Recon-PingSweep, Recon-PortScan, VulnerabilityScan |


## 3. Data-quality finding: leaking features

`IAT` has an almost unique value per row and each attack occupies its own narrow IAT band (e.g. DoS-TCP_Flood ≈ 8.294e7, DoS-SYN_Flood ≈ 8.298e7), so it encodes when the attack was captured. `Number` and `Weight` take a handful of fixed values set by the aggregation window: 98% of attack rows have Number = 9.5 while benign rows never do. A decision tree trained on single features shows the effect (sample of 300,000 rows, 70/30 split):

| Features | 34-class accuracy | 34-class macro F1 | Benign/attack macro F1 |
|---|---|---|---|
| IAT | 0.9898 | 0.8596 | 0.9121 |
| Number | 0.1779 | 0.0298 | 0.8581 |
| Weight | 0.1779 | 0.0297 | 0.8581 |
| Tot sum (normal feature, for comparison) | 0.4482 | 0.2249 | 0.6804 |
| All 43 kept features | 0.8732 | 0.5881 | 0.9065 |
| All 43 kept features + IAT | 0.9917 | 0.8218 | 0.9565 |

A single column (IAT) classifying 34 classes better than all real traffic features together is a leak. Decision: drop IAT, Number, Weight.


## 4. Dropped columns

| Group | Count | Columns | Reason |
|---|---|---|---|
| Capture artefacts (data leakage) | 3 | IAT, Number, Weight | See section 3 |
| Constant over all 46.7M rows | 0 | - | Single value, no information |


## 5. Row cleaning steps

| Step | Before | Removed | After | Reason |
|---|---|---|---|---|
| NaN / Inf | 46,686,579 | 0 | 46,686,579 | Rows with missing or infinite values |
| Negative values | 46,686,579 | 0 | 46,686,579 | Impossible negative counter/size/duration |
| Duplicate rows | 46,686,579 | 18,846,009 | 27,840,570 | Identical features and label, searched across all 169 files |


Duplicates were found with 64-bit row hashes over all files at once (chance of a false match is negligible at this size).

Rows with identical features but different labels: **99,627** (kept, informational only)

| Labels sharing the same features | Feature vectors |
|---|---|
| DDoS-TCP_Flood + DoS-TCP_Flood | 14,802 |
| DDoS-SYN_Flood + DoS-SYN_Flood | 13,937 |
| DDoS-SYN_Flood + DDoS-SynonymousIP_Flood | 13,444 |
| DDoS-SynonymousIP_Flood + DoS-SYN_Flood | 3,908 |
| DDoS-SYN_Flood + DDoS-SynonymousIP_Flood + DoS-SYN_Flood | 2,477 |
| Recon-OSScan + Recon-PortScan | 2 |
| DDoS-PSHACK_Flood + DDoS-SYN_Flood + DoS-SYN_Flood | 2 |
| DDoS-SYN_Flood + DoS-HTTP_Flood | 1 |


## 6. Summary

|  | Before | After | Difference |
|---|---|---|---|
| Rows | 46,686,579 | 27,840,570 | 18,846,009 (40.4%) |
| Columns | 47 | 43 features + 3 labels | 3 dropped |
| Size on disk | 13.75 GB (CSV) | 1.44 GB (Parquet) | - |
| Run time | - | 5.7 min | - |


## 7. Per-subtype before / after

| Subtype | Before | After | Kept (%) |
|---|---|---|---|
| ddos-icmp_flood | 7,200,504 | 1,752,347 | 24.3 |
| ddos-udp_flood | 5,412,287 | 5,412,287 | 100.0 |
| ddos-tcp_flood | 4,497,667 | 1,526,504 | 33.9 |
| ddos-pshack_flood | 4,094,755 | 1,621,319 | 39.6 |
| ddos-syn_flood | 4,059,190 | 1,886,608 | 46.5 |
| ddos-rstfinflood | 4,045,285 | 1,053,622 | 26.0 |
| ddos-synonymousip_flood | 3,598,138 | 3,055,888 | 84.9 |
| dos-udp_flood | 3,318,595 | 2,956,625 | 89.1 |
| dos-tcp_flood | 2,671,445 | 1,762,061 | 66.0 |
| dos-syn_flood | 2,028,834 | 1,621,971 | 79.9 |
| benign | 1,098,195 | 1,098,155 | 100.0 |
| mirai-greeth_flood | 991,866 | 656,610 | 66.2 |
| mirai-udpplain | 890,576 | 890,576 | 100.0 |
| mirai-greip_flood | 751,682 | 541,614 | 72.1 |
| ddos-icmp_fragmentation | 452,489 | 442,196 | 97.7 |
| mitm-arpspoofing | 307,593 | 307,587 | 100.0 |
| ddos-udp_fragmentation | 286,925 | 286,925 | 100.0 |
| ddos-ack_fragmentation | 285,104 | 273,252 | 95.8 |
| dns_spoofing | 178,911 | 178,800 | 99.9 |
| recon-hostdiscovery | 134,378 | 134,282 | 99.9 |
| recon-osscan | 98,259 | 97,918 | 99.7 |
| recon-portscan | 82,284 | 81,913 | 99.5 |
| dos-http_flood | 71,864 | 71,783 | 99.9 |
| vulnerabilityscan | 37,382 | 37,382 | 100.0 |
| ddos-http_flood | 28,790 | 28,772 | 99.9 |
| ddos-slowloris | 23,426 | 23,426 | 100.0 |
| dictionarybruteforce | 13,064 | 13,064 | 100.0 |
| browserhijacking | 5,859 | 5,859 | 100.0 |
| commandinjection | 5,409 | 5,409 | 100.0 |
| sqlinjection | 5,245 | 5,245 | 100.0 |
| xss | 3,846 | 3,846 | 100.0 |
| backdoor_malware | 3,218 | 3,218 | 100.0 |
| recon-pingsweep | 2,262 | 2,254 | 99.6 |
| uploading_attack | 1,252 | 1,252 | 100.0 |


## 8. Class distribution of the clean data


### Stage 1: benign / attack

| Class | Count | Share (%) |
|---|---|---|
| Benign | 1,098,155 | 3.94 |
| Attack | 26,742,415 | 96.06 |


### Stage 2: category

| Category | Count | Share (%) |
|---|---|---|
| ddos | 17,363,146 | 62.37 |
| dos | 6,412,440 | 23.03 |
| mirai | 2,088,800 | 7.50 |
| benign | 1,098,155 | 3.94 |
| spoofing | 486,387 | 1.75 |
| recon | 353,749 | 1.27 |
| web | 24,829 | 0.09 |
| bruteforce | 13,064 | 0.05 |


### Stage 3: subtype (34 classes)

| Subtype | Count | Share (%) |
|---|---|---|
| ddos-udp_flood | 5,412,287 | 19.44 |
| ddos-synonymousip_flood | 3,055,888 | 10.98 |
| dos-udp_flood | 2,956,625 | 10.62 |
| ddos-syn_flood | 1,886,608 | 6.78 |
| dos-tcp_flood | 1,762,061 | 6.33 |
| ddos-icmp_flood | 1,752,347 | 6.29 |
| dos-syn_flood | 1,621,971 | 5.83 |
| ddos-pshack_flood | 1,621,319 | 5.82 |
| ddos-tcp_flood | 1,526,504 | 5.48 |
| benign | 1,098,155 | 3.94 |
| ddos-rstfinflood | 1,053,622 | 3.78 |
| mirai-udpplain | 890,576 | 3.20 |
| mirai-greeth_flood | 656,610 | 2.36 |
| mirai-greip_flood | 541,614 | 1.95 |
| ddos-icmp_fragmentation | 442,196 | 1.59 |
| mitm-arpspoofing | 307,587 | 1.10 |
| ddos-udp_fragmentation | 286,925 | 1.03 |
| ddos-ack_fragmentation | 273,252 | 0.98 |
| dns_spoofing | 178,800 | 0.64 |
| recon-hostdiscovery | 134,282 | 0.48 |
| recon-osscan | 97,918 | 0.35 |
| recon-portscan | 81,913 | 0.29 |
| dos-http_flood | 71,783 | 0.26 |
| vulnerabilityscan | 37,382 | 0.13 |
| ddos-http_flood | 28,772 | 0.10 |
| ddos-slowloris | 23,426 | 0.08 |
| dictionarybruteforce | 13,064 | 0.05 |
| browserhijacking | 5,859 | 0.02 |
| commandinjection | 5,409 | 0.02 |
| sqlinjection | 5,245 | 0.02 |
| xss | 3,846 | 0.01 |
| backdoor_malware | 3,218 | 0.01 |
| recon-pingsweep | 2,254 | 0.01 |
| uploading_attack | 1,252 | 0.00 |


## 9. Warnings

- Stage 3 subtypes with fewer than 100 samples: **0** 
- Benign traffic is **3.94%** of the clean data; Stage 1 needs balanced sampling.
- Stage 2 imbalance ratio (largest / smallest category): ddos 17,363,146 / bruteforce 13,064 = **1329.1x**
- The full clean data is too large for KNN; models will be trained on stratified samples.
- No normalisation at this step; it will be fitted on the training split only.


## 10. Remaining features

`flow_duration`, `Header_Length`, `Protocol Type`, `Duration`, `Rate`, `Srate`, `Drate`, `fin_flag_number`, `syn_flag_number`, `rst_flag_number`, `psh_flag_number`, `ack_flag_number`, `ece_flag_number`, `cwr_flag_number`, `ack_count`, `syn_count`, `fin_count`, `urg_count`, `rst_count`, `HTTP`, `HTTPS`, `DNS`, `Telnet`, `SMTP`, `SSH`, `IRC`, `TCP`, `UDP`, `DHCP`, `ARP`, `ICMP`, `IPv`, `LLC`, `Tot sum`, `Min`, `Max`, `AVG`, `Std`, `Tot size`, `Magnitue`, `Radius`, `Covariance`, `Variance`


## 11. Output files

- `data/processed/ciciot2023/part-000.parquet` … `part-168.parquet`: clean data (1.44 GB); read all with `pd.read_parquet('data/processed/ciciot2023')`
- `data/processed/ciciot2023_sample.csv`: 1000-row random sample for Excel
- `results/reports/ciciot2023_class_counts.csv`: all class counts
