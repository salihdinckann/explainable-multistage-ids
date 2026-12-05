# Cleaning Report: Edge-IIoTset 2022 (DNN-EdgeIIoT-dataset.csv)

Generated: 2026-10-29 14:21


## 1. Input file

| File | Size (MB) | Rows | Columns |
|---|---|---|---|
| DNN-EdgeIIoT-dataset.csv | 1217.4 | 2,219,201 | 63 |

This is the version prepared by the dataset authors for ML/DL experiments (a subset of the ~21M raw rows). It is the version used in most published work, so results stay comparable with the literature.


## 2. Label structure (multi-stage)

| Stage | New column | Source column | Description |
|---|---|---|---|
| Stage 1 | is_attack | Attack_label | 0 = benign, 1 = attack |
| Stage 2 | category | Attack_type (grouped) | 5 threat groups from the paper + benign |
| Stage 3 | subtype | Attack_type | 14 attack types + benign |

| Category | Attack types |
|---|---|
| benign | Normal |
| ddos | DDoS_UDP, DDoS_ICMP, DDoS_TCP, DDoS_HTTP |
| information_gathering | Port_Scanning, Fingerprinting, Vulnerability_scanner |
| mitm | MITM |
| injection | XSS, SQL_injection, Uploading |
| malware | Backdoor, Password, Ransomware |


## 3. Dropped columns

| Group | Count | Columns | Reason |
|---|---|---|---|
| Authors' preprocessing list | 15 | frame.time, ip.src_host, ip.dst_host, arp.src.proto_ipv4, arp.dst.proto_ipv4, http.file_data, http.request.full_uri, icmp.transmit_timestamp, http.request.uri.query, tcp.options, tcp.payload, tcp.srcport, tcp.dstport, udp.port, mqtt.msg | Timestamps, IPs, ports, payloads, URIs (leakage / free text) |
| Additional identifiers | 7 | tcp.ack_raw, tcp.checksum, icmp.checksum, icmp.seq_le, udp.stream, mbtcp.trans_id, dns.qry.name | Checksums, raw sequence numbers, stream/transaction ids are unique per connection |
| Original labels | 2 | Attack_label, Attack_type | Converted into the new label columns |


## 4. Data-quality problems found in the source file


### 4.1 Misaligned rows

**122,782** rows have shifted columns: `frame.time` contains an IP address or a small number instead of a timestamp. The raw per-attack CSVs of the dataset show the same problem, so it comes from the original export and cannot be repaired reliably.

| Attack type | Rows | Share of that class (%) |
|---|---|---|
| DDoS_UDP | 121,568 | 100.0 |
| MITM | 1,214 | 100.0 |

Decision: dropped (`DROP_MISALIGNED=True`). DDoS-UDP and MITM attacks are still covered by CIC-IoT-2023 and DataSense.


### 4.2 Label leakage through empty-value spelling

In the text columns an empty value is written as `0` in benign rows and as `0.0` in attack rows. One-hot encoding them without fixing this gives the label away (near-100% accuracy for the wrong reason). Both spellings were normalised to `0` before encoding.

| Column | Benign rows with '0' | Attack rows with '0.0' |
|---|---|---|
| http.request.method | 0 | 225,850 |
| http.referer | 0 | 364,840 |
| http.request.version | 0 | 225,850 |
| dns.qry.name.len | 1,613,798 | 480,776 |
| mqtt.conack.flags | 1,532,586 | 480,776 |
| mqtt.protoname | 1,532,608 | 480,776 |
| mqtt.topic | 1,532,627 | 480,776 |


## 5. Row cleaning steps

| Step | Before | Removed | After | Reason |
|---|---|---|---|---|
| Misaligned rows | 2,219,201 | 122,782 | 2,096,419 | Columns shifted in the source file (frame.time holds an IP/number): DDoS_UDP 121,568, MITM 1,214 |
| NaN / Inf | 2,096,419 | 0 | 2,096,419 | Rows with missing or infinite values |
| Duplicate rows | 2,096,419 | 1,722,306 | 374,113 | Rows with identical features and label |


Constant (single-value) columns removed: **4** ['icmp.unused', 'http.tls_port', 'dns.qry.type', 'mqtt.msg_decoded_as']

Rows with identical features but different labels: **1,535** (kept, informational only; indistinguishable for any model)


## 6. Summary

|  | Before | After | Note |
|---|---|---|---|
| Rows | 2,219,201 | 374,113 | 1,845,088 (83.1%) |
| Columns | 63 | 76 features + 3 labels | after one-hot encoding |
| Memory | - | 74.7 MB | - |


## 7. Per-subtype before / after

| Subtype | Before | After | Kept (%) |
|---|---|---|---|
| benign | 1,615,643 | 268,592 | 16.6 |
| ddos_udp | 121,568 | 0 | 0.0 |
| ddos_icmp | 116,436 | 3 | 0.0 |
| sql_injection | 51,203 | 1,633 | 3.2 |
| password | 50,153 | 65 | 0.1 |
| vulnerability_scanner | 50,110 | 19,612 | 39.1 |
| ddos_tcp | 50,062 | 29,153 | 58.2 |
| ddos_http | 49,911 | 14,151 | 28.4 |
| uploading | 37,634 | 274 | 0.7 |
| backdoor | 24,862 | 22,117 | 89.0 |
| port_scanning | 22,564 | 9,991 | 44.3 |
| xss | 15,915 | 226 | 1.4 |
| ransomware | 10,925 | 8,291 | 75.9 |
| mitm | 1,214 | 0 | 0.0 |
| fingerprinting | 1,001 | 5 | 0.5 |


## 8. Class distribution of the clean data


### Stage 1: benign / attack

| Class | Count | Share (%) |
|---|---|---|
| Benign | 268,592 | 71.79 |
| Attack | 105,521 | 28.21 |


### Stage 2: category

| Category | Count | Share (%) |
|---|---|---|
| benign | 268,592 | 71.79 |
| ddos | 43,307 | 11.58 |
| malware | 30,473 | 8.15 |
| information_gathering | 29,608 | 7.91 |
| injection | 2,133 | 0.57 |


### Stage 3: subtype (13 classes)

| Subtype | Count | Share (%) |
|---|---|---|
| benign | 268,592 | 71.79 |
| ddos_tcp | 29,153 | 7.79 |
| backdoor | 22,117 | 5.91 |
| vulnerability_scanner | 19,612 | 5.24 |
| ddos_http | 14,151 | 3.78 |
| port_scanning | 9,991 | 2.67 |
| ransomware | 8,291 | 2.22 |
| sql_injection | 1,633 | 0.44 |
| uploading | 274 | 0.07 |
| xss | 226 | 0.06 |
| password | 65 | 0.02 |
| fingerprinting | 5 | 0.00 |
| ddos_icmp | 3 | 0.00 |


## 9. Warnings

- Stage 3 subtypes with fewer than 100 samples: **3** password (65), fingerprinting (5), ddos_icmp (3)
- Stage 2 imbalance ratio (largest / smallest category): benign 268,592 / injection 2,133 = **125.9x**
- Rows are single packets (not flows), unlike the other three datasets.
- No normalisation at this step; it will be fitted on the training split only.


## 10. Remaining features

`arp.opcode`, `arp.hw.size`, `http.content_length`, `http.response`, `tcp.ack`, `tcp.connection.fin`, `tcp.connection.rst`, `tcp.connection.syn`, `tcp.connection.synack`, `tcp.flags`, `tcp.flags.ack`, `tcp.len`, `tcp.seq`, `udp.time_delta`, `dns.qry.qu`, `dns.retransmission`, `dns.retransmit_request`, `dns.retransmit_request_in`, `mqtt.conflag.cleansess`, `mqtt.conflags`, `mqtt.hdrflags`, `mqtt.len`, `mqtt.msgtype`, `mqtt.proto_len`, `mqtt.topic_len`, `mqtt.ver`, `mbtcp.len`, `mbtcp.unit_id`, `http.request.method=0`, `http.request.method=GET`, `http.request.method=OPTIONS`, `http.request.method=POST`, `http.request.method=PROPFIND`, `http.request.method=PUT`, `http.request.method=SEARCH`, `http.request.method=TRACE`, `http.referer=() { _; } >_[$($())] { echo 93e4r0-CVE-2014-6278: true; echo;echo; }`, `http.referer=0`, `http.referer=127.0.0.1`, `http.referer=TESTING_PURPOSES_ONLY`, `http.request.version=-a HTTP/1.1`, `http.request.version=-al&ABSOLUTE_PATH_STUDIP=http://cirt.net/rfiinc.txt?? HTTP/1.1`, `http.request.version=-al&_PHPLIB[libdir]=http://cirt.net/rfiinc.txt?? HTTP/1.1`, `http.request.version=/etc/passwd|?data=Download HTTP/1.1`, `http.request.version=0`, `http.request.version=> HTTP/1.1`, `http.request.version=By Dr HTTP/1.1`, `http.request.version=HTTP/1.0`, `http.request.version=HTTP/1.1`, `http.request.version=Src=javascript:alert('Vulnerable')><Img Src=\" HTTP/1.1`, `http.request.version=name=a><input name=i value=XSS>&lt;script>alert('Vulnerable')</script> HTTP/1.1`, `http.request.version=script>alert(1)/script><\" HTTP/1.1`, `dns.qry.name.len=0`, `dns.qry.name.len=0.debian.pool.ntp.org`, `dns.qry.name.len=1.debian.pool.ntp.org`, `dns.qry.name.len=2.debian.pool.ntp.org`, `dns.qry.name.len=3.debian.pool.ntp.org`, `dns.qry.name.len=_googlecast._tcp.local`, `dns.qry.name.len=null-null.local`, `dns.qry.name.len=raspberrypi.local`, `mqtt.conack.flags=0`, `mqtt.conack.flags=0x00000000`, `mqtt.conack.flags=1461073`, `mqtt.conack.flags=1461074`, `mqtt.conack.flags=1461383`, `mqtt.conack.flags=1461384`, `mqtt.conack.flags=1461589`, `mqtt.conack.flags=1461591`, `mqtt.conack.flags=1471198`, `mqtt.conack.flags=1471199`, `mqtt.conack.flags=1574358`, `mqtt.conack.flags=1574359`, `mqtt.protoname=0`, `mqtt.protoname=MQTT`, `mqtt.topic=0`, `mqtt.topic=Temperature_and_Humidity`


## 11. Output files

- `data/processed/edgeiiot2022.parquet`: clean data (3.4 MB)
- `data/processed/edgeiiot2022_sample.csv`: 1000-row random sample for Excel
- `results/reports/edgeiiot2022_class_counts.csv`: all class counts
