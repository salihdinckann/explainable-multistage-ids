# An Explainable Multi-Stage Hybrid Machine Learning Framework for Network Intrusion Detection and Cyberattack Classification

Graduation project, Department of Computer Engineering, Hasan Kalyoncu University (2026–2027).

**Team:** Salih Dinçkan, Faruk Esendemir, Elinur Çekiç · **Supervisor:** Dr. Ali Karabaş

The framework detects malicious traffic in IoT, medical IoT (IoMT) and industrial IoT (IIoT) networks, names the attack
and explains each decision. It works in three stages:

1. **Stage 1:** benign or attack
2. **Stage 2:** attack category (for example DDoS, reconnaissance, spoofing)
3. **Stage 3:** attack subtype, with one model per category

Each stage is trained with XGBoost, k-nearest neighbours (KNN) and a one-dimensional convolutional network (1D-CNN).
SHAP and LIME explain the decisions. The multi-stage pipeline is compared with a single-stage classifier that
predicts the subtype directly.

## Datasets

The three datasets are cleaned, trained and evaluated separately; they are never merged. They are not stored in this
repository. Download them from Kaggle into the folders below.

| Dataset | Kaggle | Files used | Folder |
|---|---|---|---|
| CIC-IoT-2023 | [akashdogra/cic-iot-2023](https://www.kaggle.com/datasets/akashdogra/cic-iot-2023) | all 169 `part-*.csv` | `data/raw/ciciot2023/` |
| IoMT CIC-BCCC 2024 | [amineipad/iomt-cic-bccc-dataset-2024](https://www.kaggle.com/datasets/amineipad/iomt-cic-bccc-dataset-2024) | all CSV files | `data/raw/iomt2024/` |
| DataSense CIC-IIoT 2025 | [baderbotaiban/cic-iiot-2025-datasense-csv-mirror](https://www.kaggle.com/datasets/baderbotaiban/cic-iiot-2025-datasense-csv-mirror) | `attack_samples_1sec.csv`, `benign_samples_1sec.csv` | `data/raw/datasense2025/` |

Data-quality findings that shaped the cleaning:

- **CIC-IoT-2023:** the `IAT` column leaks the label (a single decision tree on `IAT` alone reaches about 99% accuracy);
  `IAT`, `Number` and `Weight` are removed. About 19.6 million duplicate rows are dropped across the three datasets.
- **IoMT:** every flow is TCP, so the rows in the ICMP, UDP and ARP attack files are background traffic recorded during
  the attack. These six classes are removed.
- **DataSense:** identity and time columns, sensor-log features and windows without traffic are removed; subtypes that
  differ only by destination port are merged.
- **Edge-IIoTset (2022)** was evaluated and excluded: shifted columns, label leakage through number formatting and 83%
  duplicates. See `archive/edgeiiot2022/`.

## Pipeline

| Step | Script | Output |
|---|---|---|
| Cleaning | `src/01_clean_datasense.py`, `02_clean_iomt.py`, `03_clean_ciciot.py` | `data/processed/`, cleaning reports in `results/reports/` |
| Split and balancing | `src/04_preprocess.py` | stratified 70/10/20 split and per-stage training sets in `data/splits/` |
| CSV export | `src/05_export_csv.py` | clean data as CSV |
| Training | `src/06_train_models.py <xgboost\|knn\|cnn> <dataset\|all>` | `results/metrics/`, `results/reports/` |
| SHAP | `src/07_shap_xgboost.py` | `results/metrics/shap_*.json`, `results/figures/shap/` |
| Results report | `src/08_results_report.py` | `docs/Results_Report.pdf` |
| Figure portfolio | `src/12_figure_portfolio.py` | `docs/Figure_Portfolio.pdf`, `results/tables/` |
| Interim report | `src/13_interim_report.py` | `docs/Interim_Report.pdf` |
| Other documents | `src/09_presentation_guide.py`, `src/11_proposal.py` | project overview and proposal |

### Revision experiments

These scripts answer the supervisor's review for a journal paper. The baseline results above are kept unchanged.

| Step | Script | What it does |
|---|---|---|
| Diagnostic | `src/14_matched_operating_point.py` | compares the saved baseline models at the same attack detection rate |
| Splits | `src/15_revision_splits.py` | recovers device and time information as metadata; adds time-based and device-based splits |
| Experiments | `src/16_revision_experiments.py <dataset> <random\|time\|device> [seeds]` | fair single-stage vs multi-stage comparison, calibration, soft routing, adaptive verification |
| Statistics | `src/17_revision_stats.py` | paired bootstrap confidence intervals and McNemar tests |
| Explainability and speed | `src/18_revision_xai_latency.py <xai\|latency>` | SHAP stability, LIME, inference latency and throughput |
| Report | `src/19_revision_report.py` | `docs/Revision_Results_Report.pdf` |

`results/revision/run_all.sh` runs all 28 experiment runs; finished runs are skipped.

## Main results

Baseline (random 70/10/20 split, XGBoost, the best model on every dataset):

| Dataset | Stage 1 macro F1 | End-to-end subtype macro F1 |
|---|---|---|
| CIC-IoT-2023 | 0.926 | 0.672 |
| IoMT CIC-BCCC 2024 | 0.981 | 0.782 |
| DataSense CIC-IIoT 2025 | 0.982 | 0.811 |

Revision experiments (`docs/Revision_Results_Report.pdf`):

- **The single-stage vs multi-stage false-alarm gap of the baseline came mainly from class weights and the decision
  threshold.** With the same training rows, the same weights and the same detection rate, neither design wins
  everywhere.
- **Soft routing** gives a useful gain only on CIC-IoT-2023. **Adaptive verification** of low-confidence decisions with
  a second XGBoost model improves on hard routing in three of six settings. Its gain over the equally trained
  single-stage model is clear only on CIC-IoT-2023, and very small there.
- **Random splits overstate generalisation.** The multi-stage subtype macro F1 drops from 0.768 to 0.645 (time split)
  and 0.609 (new devices) on DataSense, and from 0.750 to 0.653 (time split) on IoMT.
- **SHAP rankings** are mostly stable across training seeds; **LIME** is less stable and fits stage 1 poorly.

Limitations: CIC-IoT-2023 has no device, session or time information, and in DataSense and IoMT benign and attack
traffic were recorded on different days. Details are in Section 11 of the revision report.

## Reports

| File | Content |
|---|---|
| `docs/Interim_Report.pdf` | interim graduation report |
| `docs/Results_Report.pdf` | baseline results |
| `docs/Revision_Results_Report.pdf` | revision experiments |
| `docs/Figure_Portfolio.pdf` | figures and tables |
| `docs/Project_Proposal.pdf`, `docs/Project_Overview_EN.pdf` | proposal and overview |

## Setup

Tested with Python 3.13 on Windows with an NVIDIA RTX 3060 (6 GB).

```
python -m pip install -r requirements.txt
python -m pip install torch --index-url https://download.pytorch.org/whl/cu128
```

The training scripts use the GPU (XGBoost and PyTorch with CUDA). The report scripts also need Node.js
(`npm install` once in `tools/docx_builder/`) and Microsoft Word on Windows for the PDF export; the interim report also
needs the university's Word template, which is not included.

## Repository layout

```
src/                  Python code (run from the project root: python src/<script>.py)
results/metrics/      metrics of every model and dataset (JSON)
results/reports/      cleaning, preprocessing and model reports (Markdown)
results/tables/       summary tables (CSV)
results/figures/      figures
results/revision/     revision runs, statistics, SHAP/LIME and latency results, figures
docs/                 reports (PDF and Word)
tools/docx_builder/   renders the report specs to Word files
archive/              excluded dataset (Edge-IIoTset)
data/                 not included: raw, cleaned and split data
```

Trained models and per-record predictions are not included because of their size; the scripts reproduce them.
