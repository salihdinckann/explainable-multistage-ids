# Cleaning Report: DataSense CIC-IIoT 2025 (1-second window)

Generated: 2026-11-19 20:32


## 1. Input files

| File | Size (MB) | Rows | Columns |
|---|---|---|---|
| attack_samples_1sec.csv | 759.1 | 90,391 | 94 |
| benign_samples_1sec.csv | 97.7 | 136,800 | 94 |

Merged data: **227,191 rows, 94 columns**.


## 2. Label structure (multi-stage)

| Stage | New column | Source column | Description |
|---|---|---|---|
| Stage 1 | is_attack | label1 | 0 = benign, 1 = attack |
| Stage 2 | category | label2 | Attack category (8 classes incl. benign) |
| Stage 3 | subtype | label4 | Category + attack name (e.g. ddos_syn-flood-port-80) |

`label3` is not used: the same attack name can appear under different categories (e.g. icmp-flood under both dos and ddos). `label4` includes the category, so it is unique.


## 3. Dropped columns

| Group | Count | Columns | Reason |
|---|---|---|---|
| Identity / time (data leakage) | 5 | device_name, device_mac, timestamp, timestamp_start, timestamp_end | The model could memorise the device or the time instead of the attack |
| Original labels | 5 | label_full, label1, label2, label3, label4 | Converted into the new label columns |
| Sensor log features | 8 | log_data-ranges_avg, log_data-ranges_max, log_data-ranges_min, log_data-ranges_std_deviation, log_data-types, log_data-types_count, log_interval-messages, log_messages_count | Not network traffic; project is network-based (KEEP_LOG_FEATURES=False) |
| Text (list) columns | 12 | network_ips_all, network_ips_dst, network_ips_src, network_macs_all, network_macs_dst, network_macs_src, network_ports_all, network_ports_dst, network_ports_src, network_protocols_all, network_protocols_dst, network_protocols_src | IP/MAC/port lists; their numeric counts (*_count) are kept |


## 4. Row cleaning steps

| Step | Before | Removed | After | Reason |
|---|---|---|---|---|
| NaN / Inf | 227,191 | 0 | 227,191 | Rows with missing or infinite values |
| Empty window | 227,191 | 79,133 | 148,058 | network_packets_all_count = 0 (attack: 9,876, benign: 69,257) |
| Duplicate rows | 148,058 | 730 | 147,328 | Rows with identical features and label |


Constant (single-value) columns: **0** 

Rows with identical features but different labels: **74** (kept, informational only; indistinguishable for any model)


## 5. Summary

|  | Before | After | Difference |
|---|---|---|---|
| Rows | 227,191 | 147,328 | 79,863 (35.2%) |
| Columns | 94 | 64 features + 3 labels | 30 |
| Memory | - | 39.9 MB | - |


## 6. Per-category before / after

| Category | Before | After | Kept (%) |
|---|---|---|---|
| benign | 136,800 | 66,880 | 48.9 |
| recon | 33,648 | 27,800 | 82.6 |
| dos | 18,420 | 17,670 | 95.9 |
| ddos | 18,056 | 16,585 | 91.9 |
| mitm | 8,062 | 7,345 | 91.1 |
| malware | 7,541 | 7,190 | 95.3 |
| web | 2,796 | 2,399 | 85.8 |
| bruteforce | 1,868 | 1,459 | 78.1 |


## 7. Class distribution of the clean data


### Stage 1: benign / attack

| Class | Count | Share (%) |
|---|---|---|
| Attack | 80,448 | 54.60 |
| Benign | 66,880 | 45.40 |


### Stage 2: category

| Category | Count | Share (%) |
|---|---|---|
| benign | 66,880 | 45.40 |
| recon | 27,800 | 18.87 |
| dos | 17,670 | 11.99 |
| ddos | 16,585 | 11.26 |
| mitm | 7,345 | 4.99 |
| malware | 7,190 | 4.88 |
| web | 2,399 | 1.63 |
| bruteforce | 1,459 | 0.99 |


### Stage 3: subtype (84 classes)

| Subtype | Count | Share (%) |
|---|---|---|
| benign | 66,880 | 45.40 |
| malware_mirai-udp-flood | 3,831 | 2.60 |
| mitm_arp-spoofing | 3,710 | 2.52 |
| recon_os-scan | 3,468 | 2.35 |
| recon_port-scan | 3,384 | 2.30 |
| recon_host-disc-udp-ping | 3,367 | 2.29 |
| malware_mirai-syn-flood | 3,359 | 2.28 |
| recon_host-disc-tcp-syn-ping | 3,349 | 2.27 |
| recon_host-disc-arp-ping | 3,275 | 2.22 |
| recon_vuln-scan | 3,234 | 2.20 |
| recon_host-disc-tcp-ack-ping | 3,232 | 2.19 |
| recon_host-disc-tcp-syn-stealth | 3,214 | 2.18 |
| mitm_ip-spoofing | 3,037 | 2.06 |
| dos_udp-flood | 1,668 | 1.13 |
| dos_icmp-flood | 1,641 | 1.11 |
| dos_icmp-frag-flood | 1,551 | 1.05 |
| dos_udp-frag-flood | 1,551 | 1.05 |
| ddos_udp-frag-flood | 1,485 | 1.01 |
| ddos_icmp-flood | 1,480 | 1.00 |
| ddos_icmp-frag-flood | 1,457 | 0.99 |
| recon_ping-sweep | 1,277 | 0.87 |
| dos_rst-fin-flood-port-1883 | 1,220 | 0.83 |
| web_sql-injection-blind | 975 | 0.66 |
| web_command-injection | 958 | 0.65 |
| dos_push-ack-flood-port-1883 | 917 | 0.62 |
| dos_tcp-flood-port-1883 | 913 | 0.62 |
| dos_syn-flood-port-1883 | 912 | 0.62 |
| dos_synonymousip-flood-port-1883 | 912 | 0.62 |
| dos_ack-frag-flood-port-1883 | 912 | 0.62 |
| ddos_synonymousip-flood-port-1883 | 892 | 0.61 |
| ddos_push-ack-flood-port-1883 | 891 | 0.60 |
| ddos_syn-flood-port-1883 | 890 | 0.60 |
| ddos_rst-fin-flood-port-1883 | 888 | 0.60 |
| ddos_udp-flood-port-1883 | 887 | 0.60 |
| ddos_ack-frag-flood-port-1883 | 887 | 0.60 |
| ddos_tcp-flood-port-1883 | 885 | 0.60 |
| ddos_http-flood-port-1883 | 882 | 0.60 |
| bruteforce_dictionary-telnet | 786 | 0.53 |
| dos_synonymousip-flood-port-80 | 680 | 0.46 |
| bruteforce_dictionary-ssh | 673 | 0.46 |
| dos_syn-flood-port-80 | 644 | 0.44 |
| dos_tcp-flood-port-80 | 643 | 0.44 |
| dos_ack-frag-flood-port-80 | 618 | 0.42 |
| dos_push-ack-flood-port-80 | 615 | 0.42 |
| ddos_http-flood-port-80 | 611 | 0.41 |
| mitm_impersonation | 598 | 0.41 |
| ddos_udp-flood-port-80 | 593 | 0.40 |
| ddos_ack-frag-flood-port-80 | 585 | 0.40 |
| ddos_rst-fin-flood-port-80 | 583 | 0.40 |
| ddos_push-ack-flood-port-80 | 581 | 0.39 |
| ddos_tcp-flood-port-80 | 579 | 0.39 |
| ddos_syn-flood-port-80 | 574 | 0.39 |
| ddos_synonymousip-flood-port-80 | 570 | 0.39 |
| dos_http-flood-port-80 | 299 | 0.20 |
| dos_rst-fin-flood-port-80 | 298 | 0.20 |
| dos_http-flood-port-6668 | 236 | 0.16 |
| web_xss | 213 | 0.14 |
| dos_tcp-flood-port-554 | 175 | 0.12 |
| web_backdoor-upload | 163 | 0.11 |
| dos_syn-flood-port-554 | 150 | 0.10 |
| ddos_slowloris-port-80 | 130 | 0.09 |
| dos_syn-flood-port-443 | 121 | 0.08 |
| dos_tcp-flood-port-443 | 121 | 0.08 |
| dos_slowloris-port-80 | 102 | 0.07 |
| web_sql-injection | 90 | 0.06 |
| dos_syn-flood-port-22 | 62 | 0.04 |
| dos_http-flood-port-1883 | 62 | 0.04 |
| ddos_mqtt-publish-flood | 61 | 0.04 |
| ddos_connect-flood | 61 | 0.04 |
| dos_connect-flood | 61 | 0.04 |
| ddos_slowloris-port-1883 | 61 | 0.04 |
| dos_mqtt-publish-flood | 61 | 0.04 |
| ddos_slowloris-port-554 | 61 | 0.04 |
| dos_slowloris-port-1883 | 61 | 0.04 |
| dos_http-flood-port-554 | 61 | 0.04 |
| dos_slowloris-port-554 | 61 | 0.04 |
| dos_http-flood-port-443 | 61 | 0.04 |
| dos_syn-flood-port-23 | 60 | 0.04 |
| dos_tcp-flood-port-23 | 60 | 0.04 |
| dos_tcp-flood-port-22 | 60 | 0.04 |
| dos_http-flood-port-9595 | 59 | 0.04 |
| dos_syn-flood-port-557 | 31 | 0.02 |
| ddos_slowloris-port-8000 | 11 | 0.01 |
| dos_slowloris-port-8000 | 11 | 0.01 |


## 8. Warnings

- Stage 3 has **20** subtypes with fewer than 100 samples: web_sql-injection (90), dos_syn-flood-port-22 (62), dos_http-flood-port-1883 (62), ddos_mqtt-publish-flood (61), ddos_connect-flood (61), dos_connect-flood (61), ddos_slowloris-port-1883 (61), dos_mqtt-publish-flood (61), ddos_slowloris-port-554 (61), dos_slowloris-port-1883 (61), dos_http-flood-port-554 (61), dos_slowloris-port-554 (61), dos_http-flood-port-443 (61), dos_syn-flood-port-23 (60), dos_tcp-flood-port-23 (60), dos_tcp-flood-port-22 (60), dos_http-flood-port-9595 (59), dos_syn-flood-port-557 (31), ddos_slowloris-port-8000 (11), dos_slowloris-port-8000 (11)
- Stage 2 imbalance ratio (largest / smallest category): benign 66,880 / bruteforce 1,459 = **45.8x**
- Many subtypes differ only by destination port (e.g. ddos_syn-flood-port-80 vs -port-1883); port columns were dropped, so these may be hard to separate.
- No normalisation at this step; it will be fitted on the training split only.


## 9. Remaining features

`network_fragmentation-score`, `network_fragmented-packets`, `network_header-length_avg`, `network_header-length_max`, `network_header-length_min`, `network_header-length_std_deviation`, `network_interval-packets`, `network_ip-flags_avg`, `network_ip-flags_max`, `network_ip-flags_min`, `network_ip-flags_std_deviation`, `network_ip-length_avg`, `network_ip-length_max`, `network_ip-length_min`, `network_ip-length_std_deviation`, `network_ips_all_count`, `network_ips_dst_count`, `network_ips_src_count`, `network_macs_all_count`, `network_macs_dst_count`, `network_macs_src_count`, `network_mss_avg`, `network_mss_max`, `network_mss_min`, `network_mss_std_deviation`, `network_packet-size_avg`, `network_packet-size_max`, `network_packet-size_min`, `network_packet-size_std_deviation`, `network_packets_all_count`, `network_packets_dst_count`, `network_packets_src_count`, `network_payload-length_avg`, `network_payload-length_max`, `network_payload-length_min`, `network_payload-length_std_deviation`, `network_ports_all_count`, `network_ports_dst_count`, `network_ports_src_count`, `network_protocols_all_count`, `network_protocols_dst_count`, `network_protocols_src_count`, `network_tcp-flags-ack_count`, `network_tcp-flags-fin_count`, `network_tcp-flags-psh_count`, `network_tcp-flags-rst_count`, `network_tcp-flags-syn_count`, `network_tcp-flags-urg_count`, `network_tcp-flags_avg`, `network_tcp-flags_max`, `network_tcp-flags_min`, `network_tcp-flags_std_deviation`, `network_time-delta_avg`, `network_time-delta_max`, `network_time-delta_min`, `network_time-delta_std_deviation`, `network_ttl_avg`, `network_ttl_max`, `network_ttl_min`, `network_ttl_std_deviation`, `network_window-size_avg`, `network_window-size_max`, `network_window-size_min`, `network_window-size_std_deviation`


## 10. Output files

- `data/processed/datasense2025.parquet`: clean data (10.2 MB)
- `data/processed/datasense2025_sample.csv`: 1000-row random sample for Excel
- `results/reports/datasense2025_class_counts.csv`: all class counts
