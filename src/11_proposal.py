"""Build docs/Project_Proposal.pdf (English) with the same renderer as the results report.

Run: python src/11_proposal.py
"""
import importlib.util
import json
import subprocess
import sys
from pathlib import Path

SRC = Path(__file__).resolve().parent
sys.path.insert(0, str(SRC))
spec08 = importlib.util.spec_from_file_location("rr", SRC / "08_results_report.py")
rr = importlib.util.module_from_spec(spec08)
spec08.loader.exec_module(rr)
from config import FIGURES, RESULTS, ROOT

B = []
a = B.append
h1 = lambda t: a({"type": "h1", "text": t})
p = lambda t: a({"type": "p", "text": t})
bl = lambda items: a({"type": "bullets", "items": items})

a({"type": "table", "size": 19, "header": ["Item", "Details"], "widths": [2.2, 7.4], "rows": [
    ["Project title", "An Explainable Multi-Stage Hybrid Machine Learning Framework for Network Intrusion Detection and Cyberattack Classification"],
    ["Students", "Salih Dinçkan (221501027), Faruk Esendemir (221501029), Elinur Çekiç (231501031)"],
    ["Supervisor", "Dr. Ali KARAH BASH"],
    ["Department", "Computer Engineering, Hasan Kalyoncu University"],
    ["Project type", "Graduation project (research and software development)"],
    ["Keywords", "intrusion detection, IoT security, multi-stage classification, XGBoost, KNN, 1D-CNN, SHAP, LIME"],
]})

h1("1. Summary")
p("Internet of Things (IoT) devices are numerous, weakly protected and a frequent target of large-scale attacks such as the Mirai "
  "botnet [1]. Machine-learning intrusion detection systems (IDS) often report near-perfect accuracy, but many of these results are "
  "inflated by duplicate records and leaking features in public datasets [5], [6], [7], and they rarely explain their decisions. "
  "This project proposes a **multi-stage, explainable IDS** for IoT traffic: Stage 1 separates benign from malicious traffic, Stage 2 "
  "identifies the attack category, and Stage 3 identifies the exact attack subtype with one specialised model per category. "
  "Three model families (KNN, XGBoost and a 1D convolutional neural network) are compared at every stage on three recent IoT datasets "
  "(CIC-IoT-2023 [3], CIC IoMT 2024 [10], DataSense CIC-IIoT 2025 [11]). Decisions are explained with SHAP [8] and LIME [9].")

h1("2. Problem statement and motivation")
bl([
    "**Alarm fatigue:** a single model that must choose among dozens of classes at once tends to raise many false alarms on benign "
    "traffic. In a real network, every false alarm costs analyst time.",
    "**Unreliable evaluation:** IoT datasets contain many identical rows and columns that encode the capture time or set-up rather "
    "than the traffic itself. Models trained on such data learn shortcuts and their scores do not hold in practice [5], [7].",
    "**Lack of transparency:** security analysts need to know why a record was flagged. Most published IDS models are black boxes.",
    "**Fine-grained classification:** knowing that traffic is malicious is not enough; the response to a DDoS flood differs from the "
    "response to reconnaissance or a web attack, so the attack type and subtype must be identified.",
])

h1("3. Objectives")
bl([
    "**O1.** Build a clean, leak-free and reproducible data pipeline for three recent IoT/IIoT intrusion datasets "
    "(duplicate removal, leakage tests, label checks, stratified 70/10/20 train/validation/test split).",
    "**O2.** Design a hierarchical three-stage detection pipeline (benign/attack → category → subtype) in which Stage 3 uses one "
    "model per attack category.",
    "**O3.** Implement and compare KNN, XGBoost [4] and 1D-CNN at every stage under identical conditions, and compare the "
    "multi-stage design with a single-stage baseline.",
    "**O4.** Explain model decisions globally and locally with SHAP and LIME, and check that explanations rely on genuine traffic "
    "properties rather than shortcuts.",
    "**O5.** Report results with metrics suited to imbalanced data (macro F1, false-alarm rate, missed-attack rate, ROC-AUC) and "
    "publish the findings as a thesis and a research paper.",
])

h1("4. Background and related work")
p("Flow-based IDS research has long relied on public datasets produced by the Canadian Institute for Cybersecurity, starting with "
  "CICIDS2017 [2]. Later IoT-specific datasets include CIC-IoT-2023 with 33 attacks on 105 devices [3], CIC IoMT 2024 for medical IoT "
  "[10] and DataSense CIC-IIoT 2025 for industrial IoT [11]. Studies of these datasets have shown labelling errors and artefacts that "
  "make classifiers look better than they are [5]; general guidelines for machine learning in security warn against data snooping, "
  "spurious correlations and inappropriate metrics [6]; and leakage is a well-known cause of over-optimistic results [7]. "
  "Gradient-boosted trees such as XGBoost [4] are strong baselines on tabular traffic features, while SHAP [8] and LIME [9] are the "
  "most widely used tools for explaining individual predictions. This project combines these lines of work: a careful, leak-free "
  "evaluation, a hierarchical detection design, and explanations for every decision.")

h1("5. Methodology")
a(rr.image(FIGURES / "multistage_flowchart.png", 380))
a({"type": "caption", "text": "Figure 1. Proposed multi-stage detection pipeline."})
bl([
    "**Data:** CIC-IoT-2023 (46.7 M raw rows, 43 features), CIC IoMT 2024 (3.4 M rows, 71 features), DataSense CIC-IIoT 2025 "
    "(227 k rows, 64 features).",
    "**Cleaning:** removal of identifiers (IP, port, timestamps), leaking columns found by single-feature tests (e.g. IAT, Number, "
    "Weight in CIC-IoT-2023), mislabelled records, invalid values and exact duplicates.",
    "**Splitting and balancing:** stratified 70% train / 10% validation / 20% test per attack subtype; verified zero overlap between "
    "splits; class caps and class weights in training only; log(1+x) and standard scaling fitted on the training split.",
    "**Models:** KNN (exact, GPU, k chosen on validation), XGBoost (GPU, early stopping on validation), 1D-CNN (three convolution "
    "blocks, class-weighted loss, early stopping). Each model family is trained separately for every stage and every Stage 3 category.",
    "**Evaluation:** per-stage and end-to-end (chained) macro precision, recall and F1, weighted F1, accuracy, false-alarm rate, "
    "missed-attack rate, ROC-AUC, confusion matrices; comparison against a single-stage model on the same test rows.",
    "**Explainability:** exact TreeSHAP for XGBoost (global importance, beeswarm, local explanations) and LIME for model-agnostic "
    "local explanations; comparison of the two methods.",
    "**Tools:** Python, pandas, scikit-learn, XGBoost, PyTorch, SHAP, LIME; NVIDIA GPU for training.",
])

h1("6. Expected outputs")
bl([
    "Cleaned, leak-free versions of three IoT datasets with documented cleaning reports.",
    "Open, reproducible code for the full pipeline (cleaning → splitting → training → evaluation → explanation → reporting).",
    "A comparison of KNN, XGBoost and 1D-CNN at three classification levels on three datasets.",
    "Evidence on whether a multi-stage design reduces false alarms compared with a single-stage classifier.",
    "Global and local explanations of IDS decisions with SHAP and LIME.",
    "Graduation thesis and a research paper submitted to a conference or journal.",
])

h1("7. Work plan")
a({"type": "table", "size": 18, "header": ["Period", "Work package", "Status"], "widths": [2, 5.6, 2], "rows": [
    ["Sep – Oct 2026", "Literature review; dataset selection; data cleaning and leakage analysis", "Completed"],
    ["Oct – Nov 2026", "Preprocessing, 70/10/20 split, consistency checks; training and testing of KNN, XGBoost, 1D-CNN; SHAP analysis", "Completed"],
    ["Dec 2026", "LIME explanations; SHAP vs LIME comparison; error analysis of hard classes (DDoS vs DoS, scan types)", "Planned"],
    ["Dec 2026 – Jan 2027", "Thesis chapters: Methodology, Results and Discussion; paper draft", "Planned"],
    ["Jan 2027", "Complete thesis draft and supervisor review; paper submission", "Planned"],
    ["Feb 2027", "Final thesis, presentation and project defence", "Planned"],
]})

h1("8. Current status")
p("The data pipeline and the three model families have already been implemented and evaluated on all three datasets. With XGBoost, "
  "the multi-stage design reduced false alarms on benign traffic from 21.47% to 0.16% on CIC-IoT-2023, from 0.51% to 0.23% on "
  "CIC IoMT 2024 and from 12.70% to 0.28% on DataSense, at the cost of a small increase in missed attacks. XGBoost was the best model "
  "on every dataset (end-to-end subtype macro F1 0.672, 0.782 and 0.811). Detailed results are given in the separate Results Report.")

h1("9. Risks and mitigation")
a({"type": "table", "size": 18, "header": ["Risk", "Mitigation"], "widths": [3.6, 6], "rows": [
    ["Very large data (27.8 M clean rows) exceeds memory", "File-by-file processing, Parquet storage, per-class caps in training, GPU computation"],
    ["Data leakage inflates the scores", "Single-feature leakage tests, duplicate removal across all files, zero-overlap check between splits"],
    ["Class imbalance hides failures on small classes", "Macro metrics, class weights, per-class reporting"],
    ["Similar attacks (DDoS vs DoS, scan types) are hard to separate", "Hierarchical Stage 3, error analysis, reported openly as a limitation"],
]})

h1("References")
refs = [
    '[1] M. Antonakakis et al., "Understanding the Mirai botnet," in Proc. 26th USENIX Security Symposium, 2017, pp. 1093–1110.',
    '[2] I. Sharafaldin, A. H. Lashkari, and A. A. Ghorbani, "Toward generating a new intrusion detection dataset and intrusion traffic characterization," in Proc. ICISSP, 2018, pp. 108–116.',
    '[3] E. C. P. Neto et al., "CICIoT2023: A real-time dataset and benchmark for large-scale attacks in IoT environment," Sensors, vol. 23, no. 13, p. 5941, 2023.',
    '[4] T. Chen and C. Guestrin, "XGBoost: A scalable tree boosting system," in Proc. 22nd ACM SIGKDD, 2016, pp. 785–794.',
    '[5] G. Engelen, V. Rimmer, and W. Joosen, "Troubleshooting an intrusion detection dataset: the CICIDS2017 case study," in Proc. IEEE SPW, 2021, pp. 7–12.',
    '[6] D. Arp et al., "Dos and don\'ts of machine learning in computer security," in Proc. 31st USENIX Security Symposium, 2022, pp. 3971–3988.',
    '[7] S. Kaufman, S. Rosset, C. Perlich, and O. Stitelman, "Leakage in data mining: Formulation, detection, and avoidance," ACM TKDD, vol. 6, no. 4, pp. 1–21, 2012.',
    '[8] S. M. Lundberg and S.-I. Lee, "A unified approach to interpreting model predictions," in NeurIPS 30, 2017, pp. 4765–4774.',
    '[9] M. T. Ribeiro, S. Singh, and C. Guestrin, "\'Why should I trust you?\': Explaining the predictions of any classifier," in Proc. 22nd ACM SIGKDD, 2016, pp. 1135–1144.',
    '[10] S. Dadkhah et al., "CICIoMT2024: A benchmark dataset for multi-protocol security assessment in IoMT," Internet of Things, vol. 28, p. 101351, 2024.',
    '[11] A. Firouzi, S. Dadkhah, S. A. Maret, and A. A. Ghorbani, "DataSense: A real-time sensor-based benchmark dataset for attack analysis in IIoT with multi-objective feature selection," Electronics, vol. 14, p. 4095, 2025.',
]
# renumber without the unused entry so citations stay continuous
refs = [r for r in refs if "not used" not in r]
for r in refs:
    a({"type": "p", "text": r})

spec = {"title": "Project Proposal", "subtitle": ["An Explainable Multi-Stage Hybrid Machine Learning Framework for Network Intrusion Detection and Cyberattack Classification"],
        "blocks": B}
sp = RESULTS / "proposal_spec.json"
sp.write_text(json.dumps(spec, indent=1, ensure_ascii=False), encoding="utf-8")
docx, pdf = ROOT / "docs" / "Project_Proposal.docx", ROOT / "docs" / "Project_Proposal.pdf"
subprocess.run(["node", str(rr.DOC_JS), str(sp), str(docx)], check=True, cwd=rr.DOC_JS.parent)
rr.to_pdf(docx, pdf)
print("written", pdf)
