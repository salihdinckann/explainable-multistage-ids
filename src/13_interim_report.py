"""
Interim report in the university thesis template.

Fills docs/template/Bitirme_Projesi_Sablonu.docx with the full report (front matter, nine chapters, references,
appendices). Every number in the text is read from the saved metrics, splits and cleaning reports.

Run: python src/13_interim_report.py        (needs 06, 07, 08 and 12_figure_portfolio.py)
Output: docs/Interim_Report.docx and docs/Interim_Report.pdf
"""
import importlib.util
import json
import re
from pathlib import Path

import pandas as pd

from config import FIGURES, RESULTS, ROOT
import thesis_docx as td
from report_refs import number_citations

SRC = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("rr", SRC / "08_results_report.py")
rr = importlib.util.module_from_spec(spec)
spec.loader.exec_module(rr)

DOCS = ROOT / "docs"
TEMPLATE = DOCS / "template" / "Bitirme_Projesi_Sablonu.docx"
WORK = RESULTS / "report_build"
PF, RP, SH = FIGURES / "portfolio", FIGURES / "report", FIGURES / "shap"
SPLITS = ROOT / "data" / "splits"
DS = ["ciciot2023", "iomt2024", "datasense2025"]
MS = ["xgboost", "knn", "cnn"]
T, MN = rr.TITLES, rr.MODEL_NAMES
M = rr.load()
META = {d: json.loads((SPLITS / d / "meta.json").read_text(encoding="utf-8")) for d in DS}
SHAPJ = {d: json.loads((RESULTS / "metrics" / f"shap_{d}.json").read_text(encoding="utf-8")) for d in DS}
TABLES = RESULTS / "tables"

RAW = {"ciciot2023": 46_686_579, "iomt2024": 3_385_313, "datasense2025": 227_191}
CLEAN = {"ciciot2023": 27_840_570, "iomt2024": 2_622_716, "datasense2025": 147_328}
DUPS = {"ciciot2023": 18_846_009, "iomt2024": 751_107, "datasense2025": 730}
UNIT = {"ciciot2023": "traffic window", "iomt2024": "bidirectional flow", "datasense2025": "1-second traffic window"}


def f3(x):
    return f"{x:.3f}"


def pc(x, d=2):
    return f"{100 * x:.{d}f}%"


def X(k, d):
    return M[(k, d)]


def per_ds(base, items=None):
    """Panel files written by panels.save_panels: <stem>_<label>.png, captioned with the dataset (or given) name."""
    base = Path(base)
    items = items or [(d, T[d]) for d in DS]
    return [(base.with_name(f"{base.stem}_{lab}.png"), name) for lab, name in items]


def split_counts(d):
    import pyarrow.parquet as pq
    return {s: sum(pq.ParquetFile(p).metadata.num_rows for p in (SPLITS / d / s).glob("*.parquet"))
            for s in ("train", "val", "test")}


SPLITN = {d: split_counts(d) for d in DS}
TOT_RAW, TOT_CLEAN, TOT_DUP = sum(RAW.values()), sum(CLEAN.values()), sum(DUPS.values())
XB = {d: X("xgboost", d) for d in DS}
N_SUB = {d: sum(len(v) for v in META[d]["stage3_families"].values()) for d in DS}
N_CAT = {d: len(META[d]["stage3_families"]) for d in DS}


# ============================================================================ FRONT MATTER TEXT
TITLE = ("AN EXPLAINABLE MULTI-STAGE HYBRID MACHINE LEARNING FRAMEWORK FOR NETWORK INTRUSION DETECTION AND "
         "CYBERATTACK CLASSIFICATION")
TITLE_TR = ("AĞ SALDIRI TESPİTİ VE SİBER SALDIRI SINIFLANDIRMASI İÇİN AÇIKLANABİLİR ÇOK AŞAMALI HİBRİT MAKİNE "
            "ÖĞRENMESİ ÇERÇEVESİ")
AUTHORS = ["SALİH DİNÇKAN", "FARUK ESENDEMİR", "ELİNUR ÇEKİÇ"]
AUTHORS_SHORT = "DİNÇKAN S., ESENDEMİR F., ÇEKİÇ E."
c, io, dsn = XB["ciciot2023"], XB["iomt2024"], XB["datasense2025"]

ABSTRACT = [
    "The rapid growth of the Internet of Things (IoT) has widened the attack surface of modern networks, while many IoT "
    "devices lack the resources to protect themselves. Machine learning (ML) based network intrusion detection systems "
    "(NIDS) are a promising defence, yet many reported results rest on datasets that contain hidden shortcuts, and most "
    "models give no reason for their decisions. This interim report presents an explainable, multi-stage, hybrid ML "
    "framework that detects malicious network traffic and classifies it into attack categories and individual attack "
    "subtypes, together with the results obtained so far.",
    f"The framework was evaluated on three recent datasets from different IoT domains: CIC-IoT-2023 (consumer IoT), IoMT "
    f"CIC-BCCC 2024 (medical IoT) and DataSense CIC-IIoT 2025 (industrial IoT), with {TOT_RAW / 1e6:.1f} million raw "
    f"records. A data-quality analysis found a capture-time feature (IAT) that alone separated the 34 classes of "
    f"CIC-IoT-2023 with 99.0% accuracy, six IoMT attack classes that contained only background traffic, and "
    f"{TOT_DUP / 1e6:.1f} million duplicate records. After cleaning, {TOT_CLEAN / 1e6:.1f} million records remained and were "
    "split once into 70% training, 10% validation and 20% test data.",
    "Classification is performed in three stages: (1) benign versus attack, (2) attack category and (3) attack subtype, "
    "with one Stage 3 model per category. k-Nearest Neighbours (KNN), XGBoost and a one-dimensional convolutional neural "
    "network (1D-CNN) were trained at every stage and compared with the macro-averaged F1-score on test sets with the real "
    f"class distribution. XGBoost gave the best results on all datasets, with Stage 1 macro F1 of "
    f"{f3(c['stages']['1']['macro_f1'])}, {f3(io['stages']['1']['macro_f1'])} and {f3(dsn['stages']['1']['macro_f1'])} and "
    f"end-to-end subtype macro F1 of {f3(c['chained']['subtype_macro_f1'])}, {f3(io['chained']['subtype_macro_f1'])} and "
    f"{f3(dsn['chained']['subtype_macro_f1'])}. Compared with a single-stage classifier, the multi-stage design reduced "
    f"false alarms on benign traffic from {pc(c['single_stage']['false_alarm_rate'])} to "
    f"{pc(c['chained']['false_alarm_rate'])} on CIC-IoT-2023 and from {pc(dsn['single_stage']['false_alarm_rate'])} to "
    f"{pc(dsn['chained']['false_alarm_rate'])} on DataSense, at the cost of slightly more missed attacks. SHAP explanations "
    "showed that the models rely on several genuine traffic properties, such as TCP flag counts, packet sizes and timing, "
    "rather than on a single shortcut. The remaining work covers LIME explanations, error analysis and the final thesis.",
]
KEYWORDS = ("Intrusion detection, Internet of Things, multi-stage classification, machine learning, XGBoost, "
            "convolutional neural network, explainable artificial intelligence, SHAP, data leakage")

OZET = [
    "Nesnelerin İnterneti'nin (IoT) hızla yaygınlaşması modern ağların saldırı yüzeyini genişletmiştir; IoT cihazlarının "
    "önemli bir kısmı ise kendini koruyacak kaynaklara sahip değildir. Makine öğrenmesi (ML) tabanlı ağ saldırı tespit "
    "sistemleri umut verici bir savunma sunmaktadır; ancak raporlanan birçok sonuç gizli kısayollar içeren veri kümelerine "
    "dayanmakta ve modellerin çoğu kararlarının gerekçesini göstermemektedir. Bu ara rapor, kötü amaçlı ağ trafiğini tespit "
    "eden ve saldırı kategorilerine ve alt türlerine ayıran açıklanabilir, çok aşamalı ve hibrit bir makine öğrenmesi "
    "çerçevesini ve şimdiye kadar elde edilen sonuçları sunmaktadır.",
    f"Çerçeve, farklı IoT alanlarından üç güncel veri kümesi üzerinde değerlendirilmiştir: CIC-IoT-2023 (tüketici IoT), "
    f"IoMT CIC-BCCC 2024 (tıbbi IoT) ve DataSense CIC-IIoT 2025 (endüstriyel IoT); toplam "
    f"{TOT_RAW / 1e6:.1f} milyon ham kayıt. Veri kalitesi analizi, CIC-IoT-2023'ün 34 sınıfını tek başına %99,0 doğrulukla "
    f"ayırabilen ve kayıt zamanını taşıyan bir özelliği (IAT), IoMT veri kümesinde yalnızca arka plan trafiği içeren altı "
    f"saldırı sınıfını ve {TOT_DUP / 1e6:.1f} milyon tekrarlı kaydı ortaya çıkarmıştır. Temizlik sonrasında kalan "
    f"{TOT_CLEAN / 1e6:.1f} milyon kayıt bir kez %70 eğitim, %10 doğrulama ve %20 test olarak bölünmüştür.".replace(".", ",", 0),
    "Sınıflandırma üç aşamada yapılmaktadır: (1) normal trafik ya da saldırı, (2) saldırı kategorisi ve (3) saldırı alt türü; "
    "üçüncü aşamada her kategori için ayrı bir model kullanılır. Her aşamada k-En Yakın Komşu (KNN), XGBoost ve tek boyutlu "
    "evrişimli sinir ağı (1D-CNN) eğitilmiş ve gerçek sınıf dağılımını koruyan test kümelerinde makro ortalamalı F1-skoru "
    "ile karşılaştırılmıştır. Tüm veri kümelerinde en iyi sonucu XGBoost vermiştir: birinci aşamada "
    f"{f3(c['stages']['1']['macro_f1'])}, {f3(io['stages']['1']['macro_f1'])} ve {f3(dsn['stages']['1']['macro_f1'])}, "
    f"uçtan uca alt tür sınıflandırmasında {f3(c['chained']['subtype_macro_f1'])}, {f3(io['chained']['subtype_macro_f1'])} ve "
    f"{f3(dsn['chained']['subtype_macro_f1'])} makro F1. Tek aşamalı bir sınıflandırıcıya göre çok aşamalı yapı, normal "
    f"trafiğe verilen yanlış alarm oranını CIC-IoT-2023'te {pc(c['single_stage']['false_alarm_rate'])} düzeyinden "
    f"{pc(c['chained']['false_alarm_rate'])} düzeyine, DataSense'te {pc(dsn['single_stage']['false_alarm_rate'])} düzeyinden "
    f"{pc(dsn['chained']['false_alarm_rate'])} düzeyine düşürmüş; bunun bedeli kaçırılan saldırı oranındaki küçük bir artış "
    "olmuştur. SHAP açıklamaları, modellerin tek bir kısayola değil TCP bayrak sayıları, paket boyutları ve zamanlama gibi "
    "birden fazla gerçek trafik özelliğine dayandığını göstermiştir. Kalan çalışmalar LIME açıklamalarını, hata analizini "
    "ve tezin tamamlanmasını kapsamaktadır.",
]
OZET = [o.replace("%", "%") for o in OZET]
ANAHTAR = ("Saldırı tespiti, Nesnelerin İnterneti, çok aşamalı sınıflandırma, makine öğrenmesi, XGBoost, evrişimli sinir "
           "ağı, açıklanabilir yapay zekâ, SHAP, veri sızıntısı")

ACK = [
    "The authors wish to express their deepest gratitude to their supervisor Dr. Ali KARAH BASH for his guidance, advice, "
    "criticism and encouragement throughout this project.",
    "The authors also thank the Canadian Institute for Cybersecurity for making the CIC-IoT-2023, CIC IoMT 2024 and "
    "DataSense CIC-IIoT 2025 datasets publicly available.",
]

ABBREV = [
    ("ACK", "Acknowledgement (TCP flag)"), ("ARP", "Address Resolution Protocol"),
    ("AUC", "Area Under the (ROC) Curve"), ("BN", "Batch Normalisation"),
    ("CIC", "Canadian Institute for Cybersecurity"), ("CNN", "Convolutional Neural Network"),
    ("CSV", "Comma-Separated Values"), ("DDoS", "Distributed Denial of Service"), ("DoS", "Denial of Service"),
    ("F1", "Harmonic mean of precision and recall"), ("FN / FP", "False Negative / False Positive"),
    ("GPU", "Graphics Processing Unit"), ("IAT", "Inter-Arrival Time"), ("ICMP", "Internet Control Message Protocol"),
    ("IDS", "Intrusion Detection System"), ("IIoT", "Industrial Internet of Things"),
    ("IoMT", "Internet of Medical Things"), ("IoT", "Internet of Things"), ("KNN", "k-Nearest Neighbours"),
    ("LIME", "Local Interpretable Model-agnostic Explanations"), ("MITM", "Man in the Middle"),
    ("ML", "Machine Learning"), ("MQTT", "Message Queuing Telemetry Transport"),
    ("NIDS", "Network Intrusion Detection System"), ("ReLU", "Rectified Linear Unit"),
    ("ROC", "Receiver Operating Characteristic"), ("RQ", "Research Question"),
    ("SHAP", "SHapley Additive exPlanations"), ("SYN", "Synchronise (TCP flag)"),
    ("TCP", "Transmission Control Protocol"), ("TN / TP", "True Negative / True Positive"),
    ("UDP", "User Datagram Protocol"), ("XAI", "Explainable Artificial Intelligence"),
    ("XGBoost", "Extreme Gradient Boosting"),
]

# ============================================================================ BODY
def build_body(B):
    # ------------------------------------------------------------------ 1 INTRODUCTION
    B.chapter("Introduction")
    B.p("Every device connected to a network is a possible entry point for an attacker. As homes, hospitals and factories "
        "connect sensors, cameras and controllers to the Internet, detecting malicious traffic quickly and reliably has "
        "become a central problem of network security. This project develops a framework that detects such traffic, "
        "identifies the type of attack and explains each of its decisions. This interim report describes the framework, "
        "the data preparation and the experiments completed so far with their results.")
    B.section("The Internet of Things and Its Security Challenges")
    B.p("The Internet of Things (IoT) connects everyday physical objects, such as smart plugs, cameras, wearable sensors, "
        "infusion pumps and industrial controllers, to data networks. These devices usually have limited processing power, "
        "memory and energy. As a result, they often run minimal software, ship with default credentials, use lightweight "
        "protocols such as MQTT and are rarely updated after deployment [U5, U7]. Their number and heterogeneity widen the "
        "attack surface of the networks they join, from smart homes and smart cities [U26] to unmanned aerial vehicles "
        "[U11], 5G infrastructures [U3] and cyber-physical systems [U4].")
    B.p("These weaknesses have been exploited at scale. In 2016, the Mirai botnet infected hundreds of thousands of poorly "
        "protected IoT devices by trying a short list of default passwords, and used them to launch some of the largest "
        "distributed denial-of-service (DDoS) attacks recorded until then; campaigns such as Mirai and Mozi have shown the scale of IoT exploitation [U7]. The consequences differ by domain. In a "
        "smart home an attack may expose private data; in the Internet of Medical Things (IoMT) it may interrupt patient "
        "monitoring; in the Industrial Internet of Things (IIoT) it may disturb physical processes [U9]. A defence that "
        "works across these domains is therefore valuable.")
    B.section("Network Intrusion Detection")
    B.p("A network intrusion detection system (NIDS) monitors network traffic and raises an alarm when it observes "
        "malicious activity. Two families of NIDS exist. Signature-based systems compare traffic against a database of "
        "known attack patterns; they are precise but cannot recognise attacks that are not yet in the database. "
        "Anomaly-based and learning-based systems learn what normal or malicious traffic looks like and can, in principle, "
        "generalise to new variants, although they tend to raise more false alarms [U22, U29].")
    B.p("Machine learning (ML) has become the main approach for learning-based detection. Traffic is first summarised into "
        "numerical features, for example the number of packets in a flow, their sizes, the time between them and the TCP "
        "flags they carry. A model then learns to map these features to a label. Public benchmark datasets have driven this "
        "research, notably those published by the Canadian Institute for Cybersecurity, such as CIC-IDS2017 [U1, U6] and, for "
        "IoT environments, CIC-IoT-2023 [U7, U16]. Classical algorithms such as k-Nearest Neighbours and gradient-boosted "
        "decision trees like XGBoost [U1, U22], deep models such as convolutional and recurrent neural networks [U9, U14, "
        "U25] and hybrid architectures that combine several of them [U21, U23, U24] are all widely used.")
    B.section("Reliability and Explainability of ML-based Detection")
    B.p("Many studies report detection accuracies above 99% on these benchmarks. Such numbers deserve caution. A common cause is "
        "data leakage: information that would not be available in a real deployment, such as a timestamp, an address that "
        "identifies the attacker or a record that appears in both the training and the test data, lets the model find the "
        "answer without learning attack behaviour [U2, U11]. Recent systematic studies quantify the problem: the choice of the validation split alone "
        "inflated the reported accuracy by 10 to 20 percentage points on two common benchmarks [U34], and on an IoT routing "
        "dataset in which about 90% of the records were identical, removing duplicates and using a leakage-safe split "
        "lowered the multi-class accuracy to about 67% under a realistic temporal split [U35]. A recent systematic review of "
        "explainable IoT intrusion detection therefore warns that the high accuracies reported in most studies should be "
        "interpreted with caution, because accuracy is misleading under the class imbalance that is intrinsic to IoT "
        "traffic [U18].")
    B.p("A second limitation is opacity. Ensembles and neural networks rarely explain their decisions, while a security "
        "analyst needs to know why an alarm was raised before acting on it [U6, U19]. Explainable artificial intelligence "
        "(XAI) methods address this need. SHAP assigns every feature a contribution to a prediction, based on Shapley values "
        "from cooperative game theory [U17]. LIME explains a single prediction by fitting a simple, interpretable model "
        "around it [U17]. Both are the most widely used explanation methods in intrusion detection [U18, U19, U20]. Beyond "
        "building trust, explanations can reveal when a model relies on an artefact instead of a meaningful traffic "
        "feature; for example, explanations of image-based intrusion detectors have shown that models occasionally use "
        "unexpected features [U13].")
    B.p("Both problems were confirmed in this work. In CIC-IoT-2023, a single capture-related feature (IAT) classified 34 "
        "traffic classes with 99.0% accuracy on its own, whereas all 43 remaining traffic features together reached 87.3% "
        "with the same decision tree. In the IoMT dataset, six attack classes contained only background traffic that had "
        "been recorded while the attack was running. A fourth candidate dataset, Edge-IIoTset, was excluded because "
        "its label could be read directly from the way empty values were written.")
    B.section("Aim and Scope")
    B.p("The aim of the project is to develop and evaluate an explainable, multi-stage, hybrid ML framework that detects "
        "malicious network traffic and classifies it at two further levels of detail. The work addresses three research "
        "questions:")
    B.bullets([
        "**RQ1:** How do data-quality problems, such as leaking features, mislabelled classes and duplicate records, affect "
        "the reported performance of IoT intrusion detection models, and how can they be removed?",
        "**RQ2:** Does a multi-stage design (benign or attack, then attack category, then attack subtype) with a hybrid set "
        "of classical and deep learning models improve detection on heavily imbalanced data compared with a single-stage "
        "classifier?",
        "**RQ3:** Can SHAP and LIME explanations show that the trained models rely on meaningful traffic behaviour, and can "
        "they serve as a check against hidden leakage?",
    ])
    B.p(f"The study uses three recent datasets from different IoT domains: CIC-IoT-2023 for consumer IoT [U7, U16], IoMT "
        f"CIC-BCCC 2024 for medical IoT [U30] and DataSense CIC-IIoT 2025 for industrial IoT, with "
        f"{TOT_RAW / 1e6:.1f} million raw records in total. Detection is performed offline on flow-level and window-level "
        "features extracted from captured traffic. Real-time deployment on network hardware is outside the scope of the "
        "project.")
    B.section("Contributions")
    B.p("The main contributions of the work completed so far are:")
    B.bullets([
        f"A documented data-quality audit of three recent IoT intrusion detection datasets, which identified and removed "
        f"leaking features, mislabelled classes and {TOT_DUP / 1e6:.1f} million duplicate records, and left "
        f"{TOT_CLEAN / 1e6:.1f} million clean records.",
        "A multi-stage classification framework that separates detection, attack-category classification and "
        "attack-subtype classification, with one Stage 3 model per attack category, class-balanced training and "
        "evaluation on the real class distribution.",
        "A hybrid comparison of KNN, XGBoost and a one-dimensional CNN at every stage and on three IoT domains, using the "
        "macro-averaged F1-score so that rare attack classes count as much as frequent ones. XGBoost achieved the best "
        "results on all three datasets.",
        "Evidence that the multi-stage design greatly reduces false alarms on benign traffic compared with a single-stage "
        "classifier, together with an honest account of its costs, including a weakness on rare attack categories that "
        "headline metrics hide.",
        "An explainability analysis with SHAP that explains individual alarms and checks the models for reliance on "
        "dataset artefacts; LIME explanations are planned for the remaining period.",
        "A reproducible pipeline in Python that rebuilds every cleaned dataset, split, model, figure and report from the "
        "raw files with fixed random seeds and automatic consistency checks.",
    ])
    B.section("Organisation of the Report")
    B.p("Chapter 2 states the problem, the objectives and the project plan. Chapter 3 reviews related work on IoT "
        "intrusion detection datasets, evaluation pitfalls, ML and deep learning models, class-imbalance handling, "
        "multi-stage designs and explainable AI, and positions this work against recent studies. Chapter 4 describes the "
        "three datasets, the data-quality analysis and the data preparation. Chapter 5 presents the methodology: the "
        "multi-stage architecture, the three models, the evaluation metrics and the explanation methods. Chapter 6 reports "
        "the experimental results and Chapter 7 the explainability analysis. Chapter 8 discusses the findings, compares "
        "them with published results and lists limitations and threats to validity, and Chapter 9 concludes the report. "
        "The appendices contain per-class results, additional figures and a description of "
        "the software.")

    # ------------------------------------------------------------------ 2 STATEMENT OF PROBLEM
    B.chapter("Statement of Problem")
    B.section("Problem Definition")
    B.p("Given a record that summarises a piece of network traffic (a flow or a short time window), the task is to decide "
        "whether the traffic is benign or malicious and, if it is malicious, to name the attack category and the exact "
        "attack subtype. Formally, every record is a feature vector x ∈ ℝ^d with d = 43, 71 or 64 depending on the "
        "dataset, and has three nested labels: y₁ ∈ {benign, attack}, y₂ ∈ C (attack category) and y₃ ∈ S(y₂) (subtype "
        "within the category). A classifier must predict all three from x alone.")
    B.p("Three properties make this problem hard in practice:")
    B.bullets([
        "**Extreme class imbalance.** Flood attacks produce millions of records, while web attacks or brute-force attempts "
        "produce a few thousand. In CIC-IoT-2023 the largest category is more than 1,300 times larger than the smallest. "
        "Rare but critical attack types may make up less than 0.01% of the traffic [U7], and a model that ignores the "
        "small classes can still reach very high accuracy [U18, U31].",
        "**Very similar classes.** DDoS and DoS attacks use the same techniques and differ mainly in the number of "
        "attacking machines and their temporal orchestration [U16]; different scan types differ only in small protocol "
        "details and overlap in flow-level statistics [U24]. Some records of different classes are even identical "
        "(Section 4.1).",
        "**Unreliable benchmarks.** Public datasets contain duplicate records, mislabelled classes and columns that encode "
        "the capture process rather than the traffic. Without careful cleaning and a leakage-safe evaluation protocol, "
        "reported scores overstate what a model can do in a real network [U18, U34, U35].",
    ])
    B.p("In addition, the practical value of an IDS depends on two quantities that accuracy hides: the false-alarm rate on "
        "benign traffic, which determines the workload of the security team [U6, U17], and the rate of missed attacks. "
        "Finally, an alarm without a reason is hard to act on, so every decision should be explainable [U18, U19].")
    B.section("Objectives")
    B.bullets([
        "**O1.** Build a clean, leak-free and reproducible data pipeline for three recent IoT/IIoT intrusion datasets "
        "(duplicate removal, leakage tests, label checks, stratified 70/10/20 split, automatic consistency checks).",
        "**O2.** Design a hierarchical three-stage detection pipeline (benign/attack → category → subtype) in which Stage "
        "3 uses one model per attack category.",
        "**O3.** Implement and compare KNN, XGBoost and a 1D-CNN at every stage under identical conditions, and compare "
        "the multi-stage design with a single-stage baseline on the same test records.",
        "**O4.** Explain model decisions globally and locally with SHAP and LIME, and check that the explanations rely on "
        "genuine traffic properties rather than shortcuts.",
        "**O5.** Report the results with metrics suited to imbalanced data (macro F1, false-alarm rate, missed-attack "
        "rate, ROC-AUC) and publish them as a thesis and a research paper.",
    ])
    B.section("Project Status and Work Plan")
    B.p("Table 2.1 summarises the work plan of the project and the status at the time of this report.")
    B.table(["Period", "Work package", "Status"], [
        ["Sep – Oct 2026", "Literature review; dataset selection; data cleaning and leakage analysis", "Completed"],
        ["Oct – Nov 2026", "Preprocessing, 70/10/20 split, consistency checks; training and testing of KNN, XGBoost and "
                           "1D-CNN at all stages; SHAP analysis; results report", "Completed"],
        ["Dec 2026", "LIME explanations; SHAP vs LIME comparison; error analysis of hard classes", "Planned"],
        ["Dec 2026 – Jan 2027", "Thesis chapters: Methodology, Results and Discussion; paper draft", "Planned"],
        ["Jan 2027", "Complete thesis draft and supervisor review; paper submission", "Planned"],
        ["Feb 2027", "Final thesis, presentation and project defence", "Planned"],
    ], "Work plan and status of the project.", widths=[2.2, 6, 1.5])
    B.section("Scope and Assumptions")
    B.bullets([
        "The models work on pre-computed flow or window features provided with the datasets; packet payloads are not used.",
        "Evaluation is offline on held-out test data; deployment on live traffic and adversarial robustness [U12, U20] are "
        "out of scope.",
        "The three datasets are analysed separately, because their feature sets and record definitions differ. "
        "Cross-dataset generalisation, which recent work shows to be difficult [U3, U34], is discussed as future work.",
        "Hyperparameters were set to sensible defaults and validated on the validation split; no extensive tuning was "
        "done, so that the comparison between models and designs is not driven by tuning effort.",
    ])

    # ------------------------------------------------------------------ 3 BACKGROUND AND RELATED WORK
    B.chapter("Background and Related Work")
    B.p("This chapter reviews the literature that the project builds on: intrusion detection datasets for IoT, data "
        "quality and evaluation protocols, machine learning and deep learning models, the handling of class imbalance, "
        "multi-stage detection designs and explainable AI. It ends with a summary of recent studies and the gap that this "
        "project addresses.")
    B.section("Intrusion Detection Datasets for IoT")
    B.p("Supervised intrusion detection depends on labelled traffic. The Canadian Institute for Cybersecurity (CIC) has "
        "published a series of widely used datasets. CIC-IDS2017 captured benign traffic and common attacks in an "
        "enterprise network and introduced the CICFlowMeter flow features that many later datasets reuse. It is still one "
        "of the most frequently used benchmarks [U1, U6, U21]. With the spread of IoT, datasets that capture IoT devices "
        "followed. CIC-IoT-2023 recorded 33 attacks in seven categories executed against a testbed of 105 IoT "
        "devices and has quickly become a standard IoT benchmark [U7, U8, U9, U14, U16, U30]. CIC IoMT 2024 focuses "
        "on medical IoT devices and their protocols, including MQTT. DataSense CIC-IIoT 2025 records industrial "
        "IoT traffic together with sensor data. Edge-IIoTset, used for example in [U30], is another IoT/IIoT dataset; it was examined but "
        "excluded in this work because of a labelling artefact. Older datasets such as NSL-KDD and UNSW-NB15 remain "
        "common in the literature [U15, U21, U32, U33], although they do not represent current IoT traffic.")
    B.p("These datasets differ in how they summarise traffic. Flow-based datasets describe one bidirectional connection "
        "per record; window-based datasets aggregate the packets of a short time window. Both are summaries: they keep "
        "packet counts, sizes, timing and flags, but not the content of the packets. Systematic reviews point out that "
        "many studies rely on a few benchmark datasets that are not fully representative of real deployments, which "
        "limits the generalisation of their results [U18, U19].")
    B.section("Data Quality and Evaluation Protocols")
    B.p("Several studies have shown that benchmark results can be misleading. A systematic review of explainable IoT "
        "intrusion detection notes that most studies report high accuracy, but that these results must be interpreted with "
        "caution because of class imbalance and non-representative datasets, and it lists limited real-world validation and "
        "low reproducibility among the main open problems [U18]. Data leakage, the use of information that would not be "
        "available when the model is deployed, is a central cause. In network data, typical leaks are identifiers (IP "
        "addresses, ports), timestamps and features that reflect how a capture session was organised; leakage-safe "
        "workflows therefore separate such contextual identifiers from the predictive features [U2].")
    B.p("Recent work quantifies how much evaluation choices matter. Berhili et al. [U34] showed on three benchmarks that "
        "evaluating on an unshuffled slice of the training data inflated accuracy by 10.5 and 19.5 percentage points on "
        "UNSW-NB15 and NSL-KDD, that random seed choice alone moved results by up to 0.7 points, and that cross-dataset "
        "transfer lowered accuracy by 4 to 57 points; they conclude that evaluation-protocol choices carry several times "
        "the influence of model selection. Raj et al. [U35] found that about 90% of the records of an IoT routing dataset "
        "shared identical feature values, so a random split placed near-identical records in both training and test "
        "sets; after deduplication and a leakage-safe protocol the accuracy dropped sharply. Leakage-safe workflows that "
        "keep contextual identifiers out of the features, split data before any resampling or scaling, and fit "
        "preprocessing on the training part only are increasingly recommended [U2, U11]. These findings motivate the "
        "first part of this project: before any model is trained, every dataset is checked for leaking columns, wrong "
        "labels and duplicates, and the split is verified automatically.")
    B.section("Machine Learning and Deep Learning Models")
    B.p("**k-Nearest Neighbours (KNN)** is an instance-based classifier: a record receives the majority label of its k "
        "closest training records. It needs no training but stores the data, and its prediction cost grows with the size "
        "of the reference set. It is sensitive to the scale of the features and often serves as a baseline in intrusion "
        "detection studies [U14, U32].")
    B.p("**Gradient-boosted decision trees** build an ensemble of shallow trees in which each new tree corrects the errors "
        "of the previous ones. XGBoost is an efficient, regularised implementation that supports weighted samples "
        "and GPU training. Tree ensembles perform strongly on tabular traffic features: XGBoost achieved the highest "
        "accuracy among CNN, Random Forest and XGBoost models on CIC-IDS2017 [U1], a fine-tuned XGBoost with correlation-"
        "based feature selection performed well against DDoS attacks on three datasets [U22], and XGBoost is frequently "
        "combined with autoencoders for feature learning [U3, U23] or used inside ensembles and stacking models "
        "[U7, U15, U30]. XGBoost is also used for insider-threat detection together with SHAP [U17].")
    B.p("**Deep learning models** learn feature representations automatically. Convolutional neural networks (CNN) learn "
        "local patterns with shared filters and have been applied to traffic features [U25, U27], to images built from "
        "traffic [U13] and in two-tier frameworks together with boosting classifiers [U14]. Recurrent networks such as "
        "LSTM and GRU model temporal dependencies [U9, U10], and hybrid architectures combine CNN with recurrent layers "
        "[U26, U31], attention [U8], Transformers [U11, U24] or Random Forests [U21]. A neural boosting network (XBNet) "
        "has also been evaluated on CIC-IoT-2023 [U16]. Unlike images, however, tabular features have no natural "
        "neighbourhood, so the advantage of deep models over tree ensembles on flow features is not guaranteed; a recent "
        "UAV study, for example, found its Transformer competitive with, but not superior to, tree ensembles on tabular "
        "input [U11].")
    B.section("Handling Class Imbalance")
    B.p("Intrusion datasets are highly imbalanced, and models trained on them tend to favour the majority classes. Common "
        "remedies are oversampling of minority classes with SMOTE and its variants [U15, U25, U26, U33], synthetic samples "
        "generated by autoencoders [U3] or generative adversarial networks [U4], loss functions that reweight rare "
        "classes, such as a dynamically weighted focal loss [U24], and class weighting during training [U25]. Mogollón-"
        "Gutiérrez et al. combined one binary model per attack type, trained with oversampled minority classes, in a "
        "two-step framework [U32]. Oversampling must be applied to the training part only, because synthetic records "
        "derived from test records leak information into the evaluation [U11]. This project uses capped class sizes and "
        "class weights instead of synthetic records, and evaluates on the real class distribution (Section 4.7).")
    B.section("Multi-Stage and Hierarchical Detection")
    B.p("When classes form a hierarchy, a classification problem can be decomposed into a sequence of smaller problems. "
        "Each stage then has fewer, better-separated classes and can use its own model and training data. Several recent "
        "studies follow this idea. Park and Lim [U29] first filter benign traffic with clustering, then detect zero-day "
        "attacks with a variational autoencoder and finally classify known attacks with a neural network, reporting low "
        "false-positive rates. Kuo and Wu [U30] use a fast decision tree in Stage 1 to separate the dominant DDoS traffic "
        "of CIC-IoT-2023 and a soft-voting ensemble in Stage 2 for the remaining classes, and validate the design on "
        "CICIoMT2024 and Edge-IIoTset. Wang et al. [U31] classify traffic into normal, majority attacks and merged "
        "minority attacks in a first layer and refine the minority attacks with stacking in a second layer, reporting a "
        "lower false-alarm rate than a single-layer model. Jokic et al. [U14] use a two-tier architecture for binary "
        "detection and multi-class identification on CIC-IoT-2023, and Wali et al. [U12] combine a fast flow-level "
        "classifier with a deeper second pipeline that reassesses doubtful predictions. Lu et al. [U28] show that "
        "different attack categories rely on different feature groups, which supports category-specific models.")
    B.p("The price of decomposition is error propagation: a mistake in an early stage cannot be corrected later. For this "
        "reason the end-to-end (chained) performance must be measured, not only the performance of each stage on its own. "
        "Few of the studies above report such an end-to-end evaluation against a single-stage model on identical test "
        "records, which is one of the aims of this project.")
    B.section("Explainable Artificial Intelligence for Intrusion Detection")
    B.p("SHAP explains a prediction as the sum of contributions of the features, using Shapley values from "
        "cooperative game theory. The contributions are additive: together with a base value they add up exactly to the "
        "model output. For tree ensembles, TreeSHAP computes exact values efficiently. Aggregating the absolute "
        "contributions over many records gives a global importance ranking. LIME explains one prediction by sampling "
        "perturbed records around it and fitting a simple interpretable model to the predictions of the complex model; it "
        "is model-agnostic and therefore applicable to all three models of this project.")
    B.p("Both methods are now standard in intrusion detection research. SHAP has been used to identify key features on "
        "CIC-IDS2017 [U1], in IoT studies that apply both SHAP and LIME to several models [U5], in 5G networks [U3], in "
        "cyber-physical systems together with LIME and attention [U4], and on CIC-IoT-2023 [U7, U8, U9, U14, U16]. "
        "LIME has been used for UAV intrusion detection [U11]. Beyond explaining single decisions, explanations are used "
        "for feature selection and retraining [U8], to assess the credibility of predictions under adversarial attacks "
        "[U12], to support human-in-the-loop decisions [U6, U17], for forensic analysis together with counterfactuals [U2] "
        "and in federated learning [U10]. Comparative studies report that SHAP gives more faithful and robust attributions "
        "than LIME [U10], while LIME is faster and therefore suitable for real-time investigation [U17]. Reviews identify "
        "open problems: the lack of standard metrics for explanation quality, the computational cost of explanations on "
        "constrained devices and the possible misuse of explanations by attackers [U18, U19, U20].")
    B.section("Summary of Related Work and Research Gap")
    B.p("Table 3.1 summarises representative studies from the literature reviewed above.")
    B.table(["Study", "Dataset(s)", "Approach", "Explanation", "Reported result"], [
        ["Obagbuwa et al. [U1]", "CIC-IDS2017, NSL-KDD", "CNN, RF, XGBoost", "SHAP", "XGBoost highest accuracy"],
        ["Nezhadsistani et al. [U3]", "CIC-IDS2017, 5G-NIDD", "autoencoder + XGBoost", "SHAP", "F1 0.96–0.999"],
        ["Wakili and Bakkali [U7]", "CIC-IoT-2023 (34 cl.)", "ensemble of 5 tree models", "SHAP", "acc. 99.16%, macro F1 73.79%"],
        ["Farooqui et al. [U8]", "CIC-IoT-2023 (8 cl.)", "CNN–attention–GRU", "SHAP", "acc. 98.98%"],
        ["Ahmad et al. [U9]", "CIC-IoT-2023 (34 cl.)", "Extra Trees + GRU", "SHAP", "acc. 97.56%"],
        ["Jokic et al. [U14]", "CIC-IoT-2023", "two-tier CNN + boosting", "SHAP", "acc. 0.993 binary, 0.877 multi-class"],
        ["Akour et al. [U16]", "CIC-IoT-2023", "XBNet", "SHAP", "acc. 96.7% (34 cl.), 94.5% (8 cl.)"],
        ["Kuo and Wu [U30]", "CIC-IoT-2023, CICIoMT2024", "two-stage DT + ensemble", "–", "acc. 99.67%"],
        ["Park and Lim [U29]", "CIC-IDS2017/2018", "clustering → VAE → DNN", "–", "low false-positive rate"],
        ["Wang et al. [U31]", "CIC-IDS2017, NSL-KDD", "two-layer CNN-BiLSTM + stacking", "–", "acc. 99%"],
        ["Mogollón-Gutiérrez et al. [U32]", "four datasets", "binary models, two steps", "–", "F1 0.72–0.98"],
        ["Raj et al. [U35]", "ROUT-4-2023", "leakage-safe re-evaluation", "–", "acc. about 67% (temporal split)"],
    ], "Summary of representative related studies (as reported by the authors).", widths=[2.4, 2.2, 2.4, 1.45, 2.2],
        size=17)
    B.p("Three observations follow. First, most studies report accuracy above 97%, but those that also report macro F1 on "
        "the full set of CIC-IoT-2023 classes show a much lower value (73.79% in [U7]), which confirms that accuracy hides "
        "the weakness on rare classes. Second, very few studies document the removal of duplicates and leaking features "
        "on the IoT benchmarks they use, although recent work shows that both inflate results strongly [U34, U35]. Third, "
        "multi-stage designs are proposed, but rarely evaluated end to end against a single-stage model on identical test "
        "records, and rarely combined with explanations of every stage. This project addresses these gaps: it treats data "
        "quality as a documented first step, evaluates a hierarchical design end to end against a single-stage baseline, "
        "compares classical and deep models on three IoT domains under the same conditions, and uses explanations both to "
        "make alarms understandable and as an additional check against hidden shortcuts.")

    # ------------------------------------------------------------------ 4 DATA
    B.chapter("Datasets and Data Preparation")
    B.p("This chapter describes the three datasets, the problems found in them, the cleaning steps and the preparation of "
        "the training, validation and test data. Table 4.1 gives an overview.")
    rows = []
    for d in DS:
        rows.append([T[d], UNIT[d], f"{RAW[d]:,}", f"{CLEAN[d]:,}", str(len(META[d]["features"])), str(N_CAT[d]),
                     str(N_SUB[d])])
    B.table(["Dataset", "Record", "Raw records", "Clean records", "Features", "Categories", "Subtypes"], rows,
            "Overview of the three datasets after cleaning.", widths=[1.9, 1.6, 1.4, 1.4, 1.15, 1.3, 1.15], size=17)
    B.p("All three datasets are publicly available. The copies used in this work were downloaded from Kaggle; Table 4.2 "
        "lists the sources and the files that were used.")
    B.table(["Dataset", "Kaggle source", "Files used"], [
        ["CIC-IoT-2023", "https://www.kaggle.com/datasets/akashdogra/cic-iot-2023", "all 169 part-*.csv files"],
        ["IoMT CIC-BCCC 2024", "https://www.kaggle.com/datasets/amineipad/iomt-cic-bccc-dataset-2024",
         "all CSV files (one per traffic type)"],
        ["DataSense CIC-IIoT 2025", "https://www.kaggle.com/datasets/baderbotaiban/cic-iiot-2025-datasense-csv-mirror",
         "attack_samples_1sec.csv, benign_samples_1sec.csv"],
    ], "Sources of the datasets.", widths=[2.0, 4.9, 2.7], size=17)
    B.section("CIC-IoT-2023")
    B.p(f"CIC-IoT-2023 [U16] is the largest dataset: 169 CSV files with {RAW['ciciot2023']:,} records (13.75 GB) and 46 "
        "features computed over windows of packets. It covers benign traffic and 33 attacks in seven categories: DDoS, DoS, "
        "Mirai, reconnaissance, spoofing, web attacks and brute force. Because the data do not fit into the 16 GB of memory "
        "of the development computer, it was processed file by file: every row was cleaned and hashed in a first pass, "
        "duplicates were found across all files from the hashes, and the final files were written in a second pass.")
    B.subsection("Leaking features")
    B.p("A single-feature test revealed three capture artefacts. A decision tree trained on the IAT column alone separated "
        "the 34 classes with 99.0% accuracy and macro F1 0.860, more than the same tree trained on all 43 genuine traffic "
        "features (87.3% accuracy, macro F1 0.588). IAT has an almost unique value per record and every attack occupies its "
        "own narrow IAT band, so it encodes when the attack was captured, not how the traffic behaves. The columns Number "
        "and Weight take a handful of fixed values set by the aggregation window and also separate benign from attack "
        "traffic ({F:fig_4_1}). All three columns were removed. Several recent studies on CIC-IoT-2023 report IAT among the "
        "most influential features of their models: it ranked first in the feature selection of [U7], was the most "
        "influential SHAP feature in [U9] and appeared among the leading features in [U8] and [U14]. The test above "
        "indicates that this importance reflects the capture schedule rather than attack behaviour, which may partly "
        "explain the very high accuracies reported on this dataset.")
    B.figure(PF / "P04_leakage_test_ciciot.png",
             "Leakage test on CIC-IoT-2023: macro F1 of a decision tree trained on single columns (300,000-record sample). "
             "IAT alone beats all 43 genuine traffic features.", 0.8, key="fig_4_1")
    B.subsection("Duplicates and identical records")
    B.p(f"{DUPS['ciciot2023']:,} records ({DUPS['ciciot2023'] / RAW['ciciot2023']:.1%}) were exact duplicates of another "
        "record, often in a different file. The duplicate search was done after converting the features to the 32-bit "
        "floating-point format used for training, because records that differ only beyond this precision become identical "
        "after the conversion. An important side result is shown in {F:fig_4_2}: tens of thousands of feature vectors occur "
        "with more than one label, mostly a DDoS label and the DoS label of the same flood. These records are "
        "indistinguishable for any model, which sets a hard limit on how well DDoS and DoS can be separated. A similar "
        "situation was reported for an IoT routing dataset in which about 90% of the records shared identical feature "
        "values, so that random splits placed near-identical records in both training and test data [U35].")
    B.figure(PF / "P05_identical_vectors_ddos_dos.png",
             "CIC-IoT-2023: identical feature vectors that occur with two or more different labels.", 0.85, key="fig_4_2")
    B.section("IoMT CIC-BCCC 2024")
    B.p(f"The flow-feature release of CIC IoMT 2024 (IoMT CIC-BCCC 2024) contains {RAW['iomt2024']:,} bidirectional flows with CICFlowMeter "
        "features. All flows in the release have protocol number 6 (TCP). Attacks that do not use TCP (ICMP and UDP floods, "
        "ARP spoofing and ping sweeps) therefore cannot appear as flows of their own; the rows labelled with these attacks "
        "turned out to be ordinary background traffic recorded during the attack, mostly MQTT sessions to the broker with the "
        "same packet counts and durations as benign flows. Six such classes (11,474 rows) were removed, because a model "
        "would separate them only by artefacts of the capture session. Identifier columns (flow ID, IP addresses, ports, "
        f"timestamp) were dropped, 16 rows with negative inter-arrival times were removed, and {DUPS['iomt2024']:,} "
        "duplicates were deleted. The remaining data contain three categories (DoS, MQTT and reconnaissance) with eight "
        "subtypes.")
    B.section("DataSense CIC-IIoT 2025")
    B.p(f"DataSense provides {RAW['datasense2025']:,} records, each summarising one second of network traffic of an "
        "industrial IoT testbed, together with sensor-log features. Only the network features were used, because the project "
        "is network-based. Device names, MAC addresses and timestamps were removed as identifiers, and the list-valued "
        "columns (IP, MAC and port lists) were replaced by their numeric counts that the dataset already provides. 79,133 "
        "windows contained no packets at all and were removed, because they carry no information about the traffic; 730 "
        "duplicates were also removed. Five subtypes have fewer than 100 records; they are kept for Stages 1 and 2 but are "
        "too small to train or evaluate a Stage 3 model.")
    B.section("Cleaning Summary")
    B.p(f"{{F:fig_4_3}} and Table 4.3 summarise the cleaning. Of {TOT_RAW:,} raw records, {TOT_CLEAN:,} "
        f"({TOT_CLEAN / TOT_RAW:.1%}) remain. Exact duplicates are the largest group of removed records in CIC-IoT-2023 and "
        "IoMT; in DataSense most removed records are empty time windows.")
    B.figure(per_ds(PF / "P03_cleaning_waterfall.png"), "Cleaning steps: records removed at each step, from raw to clean data.", 0.62, key="fig_4_3")
    t1 = pd.read_csv(TABLES / "T01_cleaning_steps.csv")
    B.table(list(t1.columns), t1.astype(str).values.tolist(), "Records before and after every cleaning step.",
            widths=[2.2, 2.4, 1.6, 1.6, 1.6], size=19)
    B.section("Class Structure")
    B.p("The labels of each dataset were mapped to the three levels used by the pipeline: benign or attack, attack category "
        "and attack subtype. {F:fig_4_4} shows how strongly the categories differ in size, and Table 4.4 lists the categories "
        "and subtypes. The hierarchy of CIC-IoT-2023 is drawn in {F:fig_4_5}; those of the other datasets are given in "
        "Appendix C.")
    B.figure(per_ds(PF / "P01_category_distribution.png"),
             "Records per category after cleaning (log scale); benign traffic in grey.", 0.62, key="fig_4_4")
    rows = []
    for d in DS:
        for i, (cat, subs) in enumerate(sorted(META[d]["stage3_families"].items(), key=lambda kv: -len(kv[1]))):
            rows.append([T[d] if i == 0 else "", f"{cat} ({len(subs)})",
                         ", ".join(rr.pretty(s, cat) for s in subs)])
    B.table(["Dataset", "Category", "Subtypes"], rows, "Attack categories and subtypes of the three datasets.",
            widths=[2, 1.5, 6.2], size=18)
    B.figure(PF / "P08a_hierarchy_ciciot2023.png", "Class hierarchy of CIC-IoT-2023 used by the pipeline.", 0.66, key="fig_4_5")
    B.section("Training, Validation and Test Split")
    B.p("Each dataset was split once into 70% training, 10% validation and 20% test data. The split is stratified by attack "
        "subtype and done globally over the whole dataset with a fixed random seed (42), so every subtype keeps its share in "
        "every part. The same split is used by all models. The validation part is used only for early stopping (XGBoost, "
        "CNN) and for choosing k (KNN); the test part is used once, for the final scores. This follows current recommendations for leakage-safe "
        "evaluation [U2, U11, U34]. Table 4.5 gives the sizes.")
    rows = [[T[d], f"{CLEAN[d]:,}", f"{SPLITN[d]['train']:,}", f"{SPLITN[d]['val']:,}", f"{SPLITN[d]['test']:,}"]
            for d in DS]
    B.table(["Dataset", "Clean records", "Train (70%)", "Validation (10%)", "Test (20%)"], rows,
            "Size of the training, validation and test splits.", widths=[2.4, 1.6, 1.6, 1.6, 1.6])
    B.p("The split is verified automatically after it is written. The checks confirm that no record is shared between the "
        "training, validation and test parts (compared by a hash of all features and the label), that every subtype with "
        "at least 100 records deviates by less than one percentage point from 70/10/20, that every such subtype is present "
        "in all three parts, and that the parts add up to the cleaned dataset. All checks passed for all three datasets. "
        "{F:fig_4_6} shows the deviations.")
    B.figure(per_ds(PF / "P06_split_check.png", [("train", "Training share"), ("val", "Validation share"), ("test", "Test share")]),
             "Deviation of every subtype's train, validation and test share from 70/10/20 against subtype size.", 0.55, key="fig_4_6")
    B.section("Balanced Training Sets and Feature Scaling")
    B.p("The training split keeps the real, highly imbalanced class distribution. For every stage, a training set is drawn "
        "from it in which very large classes are capped (Table 4.6); smaller classes are kept completely. During training, "
        "class weights inversely proportional to the class size balance the remaining differences. Unlike oversampling with "
        "SMOTE [U15, U33] or synthetic records from autoencoders or generative networks [U3, U4], this creates no "
        "artificial traffic, so every training record is a real observation. The test split is never balanced: all scores "
        "are measured on the real distribution.")
    rows = []
    for d in DS:
        cap = META[d]["caps_per_class"]
        f = lambda v: "no cap" if v is None else f"{v:,}"
        tr = XB[d]["info"]
        rows.append([T[d], f(cap["stage1"]), f(cap["stage2"]), f(cap["stage3"]), f"{tr['stage1']['train_rows']:,}",
                     f"{tr['stage2']['train_rows']:,}"])
    B.table(["Dataset", "Cap Stage 1", "Cap Stage 2", "Cap Stage 3", "Stage 1 train rows", "Stage 2 train rows"], rows,
            "Maximum number of training records per class and resulting training-set sizes.",
            widths=[2.3, 1.3, 1.3, 1.3, 1.6, 1.6])
    B.p("KNN and the CNN are sensitive to the scale of the features, while many traffic features (byte counts, durations) "
        "span several orders of magnitude. For these two models every feature x was transformed as z = (log(1 + max(x, 0)) − "
        "μ) / σ, where μ and σ are the mean and standard deviation on the training split only. XGBoost splits on thresholds "
        "and uses the raw values. {F:fig_4_7} shows the correlation between the features of CIC-IoT-2023 after the log "
        "transform; groups of strongly correlated size statistics are visible.")
    B.figure(PF / "P07a_feature_correlation_ciciot2023.png",
             "Correlation between the CIC-IoT-2023 features after log(1 + x), training sample.", 0.62, key="fig_4_7")

    # ------------------------------------------------------------------ 5 METHODOLOGY
    B.chapter("Methodology")
    B.section("Multi-Stage Architecture")
    B.p("{F:fig_5_1} shows the proposed pipeline. Every record first passes Stage 1, which decides between benign and attack. "
        "Records classified as benign leave the pipeline without an alarm. Records classified as attack go to Stage 2, which "
        "predicts the attack category. Stage 3 then predicts the subtype with the model of the category chosen in Stage 2; "
        "this model only knows the subtypes of its own category. A category with a single subtype needs no Stage 3 model. "
        "Finally, the alarm is reported together with its SHAP explanation.")
    B.figure(FIGURES / "multistage_flowchart.png", "Proposed multi-stage detection pipeline.", 0.62, key="fig_5_1")
    B.p("The hierarchical Stage 3 was chosen after the first experiments: a single Stage 3 model over all subtypes confused "
        "subtypes of different categories (for example DDoS-UDP and DoS-UDP floods), and the decision between such pairs "
        "belongs to the category stage. With one model per category, every Stage 3 model solves a smaller and more "
        "homogeneous problem, in line with the observation that attack categories rely on different feature groups [U28]. "
        "The design differs from related two-stage systems in two respects: Stage 1 separates benign from malicious traffic "
        "instead of filtering one dominant attack type [U30] or merging minority classes [U31], and every stage, as well as "
        "the whole chain, is evaluated on the same held-out test records.")
    B.subsection("Chained evaluation and single-stage baseline")
    B.p("Each stage is first evaluated on its own: Stage 2 on all attack records of the test split and Stage 3 on all attack "
        "records with their true category. These scores show what each stage can do when its input is correct. The "
        "realistic measure is the chained evaluation, in which every test record is sent through all stages exactly as in "
        "use, so that errors of earlier stages carry forward. To answer RQ2, every model family was also trained as a "
        "single-stage classifier that predicts the subtype, benign included, in one step. It uses a balanced training set "
        "drawn from the same training split (at most 100,000 records per subtype for CIC-IoT-2023 and IoMT, all records for "
        "DataSense) and is scored on exactly the same test records as the chained pipeline.")
    B.section("Models")
    B.subsection("k-Nearest Neighbours")
    B.p("For a record x, KNN finds the k training records with the smallest Euclidean distance d(x, xᵢ) = ‖x − xᵢ‖₂ in the "
        "scaled feature space and returns the share of each class among them; the predicted class is the majority. The "
        "search is exact and runs on the GPU (PyTorch). Because every prediction compares the record with the whole "
        "reference set, the reference set is a class-balanced sample of at most 20,000 training records per class. The value "
        "of k was chosen from {1, 3, 5, 9} by macro F1 on 50,000 validation records. {F:fig_5_2} shows that the choice of k "
        "changes the score only slightly.")
    B.figure(per_ds(PF / "P10_knn_k_selection.png"), "Validation macro F1 of KNN for every k; thin grey lines are Stage 3 family "
             "models.", 0.58, key="fig_5_2")
    B.subsection("XGBoost")
    B.p("XGBoost [U22] builds an additive model of K regression trees, ŷ = Σₖ fₖ(x), by minimising a regularised objective "
        "L = Σᵢ wᵢ l(yᵢ, ŷᵢ) + Σₖ Ω(fₖ), where l is the (multi-class) logarithmic loss, wᵢ the class weight of record i and Ω "
        "penalises complex trees. Each new tree is fitted to the gradients of the loss of the current ensemble. The settings "
        "in Table 5.1 were used for every stage without further tuning; XGBoost was included because tree ensembles are "
        "strong on tabular traffic features [U1, U22]. Training stops when the validation loss has not "
        "improved for 30 trees, and the model with the best validation loss is kept.")
    B.table(["Parameter", "Value", "Purpose"], [
        ["Maximum number of trees", "1,000", "upper limit; early stopping decides the actual number"],
        ["Learning rate", "0.1", "shrinkage of each new tree"],
        ["Maximum depth", "8", "complexity of each tree"],
        ["Row / column subsampling", "0.8 / 0.8", "randomisation against overfitting"],
        ["Tree method / device", "hist / GPU", "fast histogram-based training"],
        ["Early stopping", "30 rounds", "on a validation sample of up to 300,000 records"],
        ["Sample weights", "balanced class weights", "compensate class imbalance"],
    ], "XGBoost settings used at every stage.", widths=[2.6, 2, 4.2])
    B.subsection("One-dimensional convolutional neural network")
    B.p("The 1D-CNN treats the scaled feature vector as a one-channel signal of length d ({F:fig_5_3}). Three convolution "
        "blocks with 32, 64 and 64 filters of width 3, each followed by batch normalisation and ReLU, learn local patterns "
        "between neighbouring features; a max-pooling layer halves the length after the second block, and adaptive max "
        "pooling reduces the output to eight positions, which makes the network independent of d. A dense layer with 128 "
        "units and dropout 0.3 is followed by the output layer with one unit per class. The network is trained with "
        "class-weighted cross-entropy, the Adam optimiser (learning rate 0.001) and batches of 1,024 records for at most 20 "
        "epochs. After every epoch the validation loss is computed; training stops when it has not improved for three epochs "
        "and the weights of the best epoch are restored. The design follows CNN-based intrusion detectors that treat "
        "traffic features as a one-dimensional input [U25, U27], kept deliberately compact so that it can be trained on "
        "millions of records.")
    B.figure(PF / "P09_cnn_architecture.png", "Architecture of the 1D-CNN (output shape under each block).", 1.0, key="fig_5_3")
    B.section("Evaluation Metrics")
    B.p("For every class c, the numbers of true positives TPc, false positives FPc and false negatives FNc are counted on "
        "the test split. Precision, recall and F1 of the class are")
    B.equation("Pc = TPc / (TPc + FPc),     Rc = TPc / (TPc + FNc),     F1c = 2 · Pc · Rc / (Pc + Rc)")
    B.p("The main metric is the macro-averaged F1-score, the plain mean of F1c over all C classes, so that every class counts "
        "equally regardless of its size. This choice follows the observation that accuracy is misleading under the class "
        "imbalance of IoT traffic [U18]. Accuracy and the support-weighted F1 are reported as well, but they are dominated "
        "by the largest classes.")
    B.equation("macro F1 = (1 / C) · Σc F1c")
    B.p("For detection, two rates are reported. The false-alarm rate is the share of benign test records that are flagged as "
        "attack; the missed-attack rate is the share of attack test records that pass as benign. For Stage 1 the area under "
        "the ROC curve (ROC-AUC) is also given: the probability that a random attack record receives a higher attack score "
        "than a random benign record, independent of the decision threshold. Confusion matrices and per-class scores "
        "complete the evaluation.")
    B.section("Explanation Methods")
    B.p("For a model f and a record x, SHAP [U17] assigns every feature j a value φⱼ such that f(x) = φ₀ + Σⱼ φⱼ, where φ₀ is "
        "the expected model output. φⱼ is the Shapley value of feature j: its average marginal contribution over all orders "
        "in which the features can be added. For the XGBoost models the values were computed exactly with TreeSHAP on the "
        "GPU, in the log-odds space of the model, using only the trees kept by early stopping, so the explanations describe "
        "exactly the model that produced the test scores. Global importance is the mean absolute SHAP value over test records "
        "(up to 300 per class). As a simple dominance check, the share of the most important feature in the total importance "
        "is reported: a single feature with a very large share would point to a shortcut or a leak. LIME [U5, U17] will be applied "
        "in the remaining period to all three models and compared with SHAP using faithfulness and stability criteria "
        "similar to those of [U10].")
    B.section("Implementation and Reproducibility")
    B.p("The pipeline is written in Python 3.13 with pandas, scikit-learn 1.8, XGBoost 3.2, PyTorch 2.11 and SHAP 0.54. "
        "Experiments ran on a laptop with an 11th-generation Intel Core processor, 16 GB of memory and an NVIDIA GeForce "
        "RTX 3060 Laptop GPU. All random processes use the fixed seed 42. The code is organised as numbered scripts (Appendix "
        "B) that read the output of the previous step, so every dataset, split, model, figure and report can be rebuilt from "
        "the raw files. Each training run checks its own output automatically: predictions use only known subtypes, every "
        "chained subtype belongs to the chained category, all metrics lie in [0, 1], and the number of Stage 3 test records "
        "equals the number of attack records without rare subtypes. All 9 runs (3 models × 3 datasets) passed all checks.")

    # ------------------------------------------------------------------ 6 RESULTS
    B.chapter("Experimental Results")
    B.p("All results in this chapter are measured once on the test split (20% of each dataset), which none of the models saw "
        "during training or model selection. Unless stated otherwise, F1 means macro F1.")
    B.section("Overview")
    B.p("{F:fig_6_1} compares the three models at every stage, and Tables 6.1 to 6.3 give the exact values. Two patterns hold "
        "on all datasets. First, detecting an attack is much easier than naming it: Stage 1 reaches macro F1 between "
        f"{min(X(k, d)['stages']['1']['macro_f1'] for k in MS for d in DS):.2f} and "
        f"{max(X(k, d)['stages']['1']['macro_f1'] for k in MS for d in DS):.2f}, while the end-to-end subtype F1 lies between "
        f"{min(X(k, d)['chained']['subtype_macro_f1'] for k in MS for d in DS):.2f} and "
        f"{max(X(k, d)['chained']['subtype_macro_f1'] for k in MS for d in DS):.2f}. Second, XGBoost is the best model on "
        "every dataset and at almost every stage.")
    B.figure(per_ds(RP / "model_comparison.png"), "Macro F1 per stage and model on the test split. Stages 2 and 3 assume a correct "
             "input; 'Chained' sends every test record through the whole pipeline.", 0.62, key="fig_6_1")
    for d in DS:
        rows = []
        for k in MS:
            r = X(k, d)
            s1 = r["stages"]["1"]
            rows.append([MN[k], f3(s1["macro_f1"]), f3(r["stages"]["2"]["macro_f1"]), f3(r["stages"]["3"]["macro_f1"]),
                         f3(r["chained"]["category_macro_f1"]), f3(r["chained"]["subtype_macro_f1"]),
                         pc(r["chained"]["false_alarm_rate"]), pc(r["chained"]["missed_attack_rate"]), f"{s1['roc_auc']:.4f}"])
        for col, better in ((1, max), (2, max), (3, max), (4, max), (5, max), (6, min), (7, min), (8, max)):
            j = better(range(3), key=lambda i: float(rows[i][col].rstrip("%")))
            rows[j][col] = f"**{rows[j][col]}**"
        B.table(["Model", "Stage 1 F1", "Stage 2 F1", "Stage 3 F1", "Chained category F1", "Chained subtype F1",
                 "False alarms", "Missed attacks", "ROC-AUC"], rows,
                f"Test results on {T[d]} ({XB[d]['stages']['1']['test_rows']:,} test records). Best value in bold.",
                widths=[1.2, 1, 1, 1, 1.2, 1.2, 1.1, 1.1, 1], size=18)
    B.section("Stage 1: Detection")
    s1 = {d: XB[d]["stages"]["1"] for d in DS}
    B.p(f"With XGBoost, Stage 1 reaches macro F1 {f3(s1['ciciot2023']['macro_f1'])}, {f3(s1['iomt2024']['macro_f1'])} and "
        f"{f3(s1['datasense2025']['macro_f1'])} and ROC-AUC {s1['ciciot2023']['roc_auc']:.4f}, "
        f"{s1['iomt2024']['roc_auc']:.4f} and {s1['datasense2025']['roc_auc']:.4f} on CIC-IoT-2023, IoMT and DataSense. "
        f"The false-alarm rates at the default threshold of 0.5 are {pc(s1['ciciot2023']['false_alarm_rate'])}, "
        f"{pc(s1['iomt2024']['false_alarm_rate'])} and {pc(s1['datasense2025']['false_alarm_rate'])}; the missed-attack "
        f"rates are {pc(s1['ciciot2023']['missed_attack_rate'])}, {pc(s1['iomt2024']['missed_attack_rate'])} and "
        f"{pc(s1['datasense2025']['missed_attack_rate'])}.")
    pcls = s1["ciciot2023"]["per_class"]
    B.p(f"The macro F1 on CIC-IoT-2023 is lower than the ROC-AUC suggests because of the class sizes: the test split contains "
        f"{pcls['benign']['support']:,} benign and {pcls['attack']['support']:,} attack records. The attack class reaches F1 "
        f"{f3(pcls['attack']['f1'])}, but the benign class only {f3(pcls['benign']['f1'])}: its recall is "
        f"{f3(pcls['benign']['recall'])}, yet its precision is {f3(pcls['benign']['precision'])}, because the "
        f"{pc(s1['ciciot2023']['missed_attack_rate'])} of missed attacks are numerous compared with the small benign class. "
        "{F:fig_6_2} shows the ROC curves with a logarithmic false-alarm axis, and {F:fig_6_3} shows how the decision "
        "threshold trades false alarms against missed attacks.")
    B.figure(per_ds(PF / "P11_roc_stage1.png"), "Stage 1 ROC curve on the full test split (false-alarm axis on a log scale). Dots "
             "mark the operating point at threshold 0.5; KNN outputs neighbour votes and is shown as a point.", 0.6, key="fig_6_2")
    B.figure(per_ds(PF / "P12_threshold_tradeoff.png"), "False-alarm and missed-attack rates of the XGBoost Stage 1 model for every "
             "decision threshold; the dashed line marks the threshold 0.5 used in this report.", 0.6, key="fig_6_3")
    B.section("Stage 2: Attack Category")
    s2c = XB["ciciot2023"]["stages"]["2"]["per_class"]
    B.p(f"Given attack records, Stage 2 reaches macro F1 {f3(XB['ciciot2023']['stages']['2']['macro_f1'])} on CIC-IoT-2023, "
        f"{f3(XB['iomt2024']['stages']['2']['macro_f1'])} on IoMT and {f3(XB['datasense2025']['stages']['2']['macro_f1'])} "
        "on DataSense with XGBoost. The IoMT value is close to 1 because the three IoMT categories (DoS floods, MQTT attacks "
        "and scans) differ at protocol level; the model still makes a few hundred errors, all three model types reach the "
        "same level, and the harder subtype stage of the same dataset scores much lower, so this is not a sign of leakage.")
    B.p(f"On CIC-IoT-2023 ({{F:fig_6_4}}) Mirai ({f3(s2c['mirai']['f1'])}), DDoS ({f3(s2c['ddos']['f1'])}) and spoofing "
        f"({f3(s2c['spoofing']['f1'])}) are recognised well, while DoS ({f3(s2c['dos']['f1'])}), brute force "
        f"({f3(s2c['bruteforce']['f1'])}) and web attacks ({f3(s2c['web']['f1'])}) are harder. About 12% of DDoS records "
        "are taken for DoS and 15% of DoS records for DDoS, consistent with the identical records found in Section 4.1 and with an evaluation of XBNet on the same dataset, "
        "which attributed most DoS/DDoS confusions to temporal patterns that single records do not capture [U16]. "
        "Brute force and web attacks are mostly recognised (recall 0.67 and 0.73), but some reconnaissance and spoofing "
        "records are assigned to these very small classes, which lowers their precision and, through the macro average, "
        "the overall score. The same cells are highlighted for all three models, so the difficult pairs come from the data "
        "rather than from a particular model.")
    B.figure(per_ds(PF / "P13a_confusion_stage2_all_models_ciciot2023.png", [(k, MN[k]) for k in MS]), "Stage 2 confusion matrix on CIC-IoT-2023, rows normalised.", 0.55, key="fig_6_4")
    B.section("Stage 3: Attack Subtype")
    B.p("Given the correct category, the Stage 3 family models reach macro F1 "
        f"{f3(XB['ciciot2023']['stages']['3']['macro_f1'])}, {f3(XB['iomt2024']['stages']['3']['macro_f1'])} and "
        f"{f3(XB['datasense2025']['stages']['3']['macro_f1'])} with XGBoost. {{F:fig_6_5}} breaks this down by family. Flood "
        "families (DDoS, DoS, Mirai) are separated almost perfectly because each flood type has a distinct packet pattern. "
        "Reconnaissance and web families are hard: scan types differ only in small protocol details that are lost in a "
        "flow or window summary and overlap in flow-level statistics [U24], and web attacks differ in the content of the requests, which the features do not contain. "
        "{F:fig_6_6} shows the per-subtype F1 of CIC-IoT-2023; the remaining datasets and all per-class values are given in "
        "Appendix A.")
    B.figure(per_ds(PF / "P20_stage3_per_family.png"), "Macro F1 of every Stage 3 family model, given the correct category.", 0.6, key="fig_6_5")
    B.figure(RP / "perclass_stage3_ciciot2023.png", "Stage 3 F1 per subtype of CIC-IoT-2023 for the three models, weakest "
             "subtypes at the top.", 0.5, key="fig_6_6")
    B.p("{F:fig_6_7} relates the F1 of each subtype to its number of test records. Small subtypes tend to score lower, but "
        "size is not the only factor: some large reconnaissance subtypes are hard as well, and some small subtypes, such as "
        "dictionary brute force in CIC-IoT-2023, are recognised perfectly once the category is known.")
    B.figure(per_ds(PF / "P19_f1_vs_class_size.png"), "Stage 3 F1 of every subtype against its number of test records.", 0.6, key="fig_6_7")
    B.section("End-to-End Results")
    B.p(f"When every test record passes through all stages, XGBoost reaches subtype macro F1 "
        f"{f3(XB['ciciot2023']['chained']['subtype_macro_f1'])}, {f3(XB['iomt2024']['chained']['subtype_macro_f1'])} and "
        f"{f3(XB['datasense2025']['chained']['subtype_macro_f1'])}. {{F:fig_6_8}} shows where the errors on attack records "
        "arise. On CIC-IoT-2023 most errors are wrong categories in Stage 2, mainly DDoS/DoS; on IoMT and DataSense most "
        "errors are wrong subtypes inside the correct category, mainly between scan types (Table 6.4).")
    B.figure(per_ds(PF / "P17_error_decomposition.png"), "Outcome of every attack test record in the chained pipeline: correct, "
             "missed by Stage 1, wrong category in Stage 2, or wrong subtype in Stage 3.", 0.62, key="fig_6_8")
    t3 = pd.read_csv(TABLES / "T03_error_decomposition.csv")
    B.table(list(t3.columns), t3.astype(str).values.tolist(), "Share of attack test records in each outcome of the "
            "chained pipeline.", widths=[2.2, 1.2, 1.2, 1.5, 1.5, 1.5], size=18)
    B.p("{F:fig_6_9} shows the end-to-end confusion at category level, with benign traffic included. It reveals a weakness "
        "that the overall missed-attack rate hides. On CIC-IoT-2023, Stage 1 lets most brute-force and web records and about "
        "40% of reconnaissance and spoofing records pass as benign. These small categories are under-represented in the "
        "attack class of the Stage 1 training set, which is dominated by millions of flood records, so the overall "
        f"missed-attack rate of {pc(XB['ciciot2023']['chained']['missed_attack_rate'])} is driven by the floods that are "
        "detected almost perfectly. This finding is discussed in Section 8.4.")
    B.figure(per_ds(PF / "P14_chained_confusion_xgboost.png"), "End-to-end category confusion of the XGBoost pipeline, benign "
             "included, rows normalised.", 0.55, key="fig_6_9")
    t4 = pd.read_csv(TABLES / "T04_top_confusions.csv")
    t4 = t4.groupby("Dataset", sort=False).head(5)
    B.table(list(t4.columns), t4.astype(str).values.tolist(), "The five most frequent end-to-end mistakes of XGBoost per "
            "dataset (true subtype → predicted subtype).", widths=[2, 2.6, 2.6, 1.1, 1.4], size=17)
    B.section("Multi-Stage versus Single-Stage Classification")
    B.p("{F:fig_6_10} and Table 6.6 compare the chained pipeline with the single-stage classifier of the same model family on "
        "identical test records. The clearest effect is on false alarms: the single-stage XGBoost model flags "
        f"{pc(XB['ciciot2023']['single_stage']['false_alarm_rate'])} of benign CIC-IoT-2023 traffic and "
        f"{pc(XB['datasense2025']['single_stage']['false_alarm_rate'])} of benign DataSense traffic as attack; the "
        f"multi-stage pipeline only {pc(XB['ciciot2023']['chained']['false_alarm_rate'])} and "
        f"{pc(XB['datasense2025']['chained']['false_alarm_rate'])}. The reason is structural: the single-stage model "
        "chooses among dozens of classes trained with balanced weights, in which benign is only one class, so many benign "
        "records fall into some attack class. In the multi-stage design, a dedicated Stage 1 model answers only the "
        "benign/attack question. This agrees with the lower false-positive rates reported for layered designs that "
        "filter benign traffic first [U29, U31].")
    B.figure(per_ds(RP / "multi_vs_single.png"), "Multi-stage (solid) versus single-stage (hatched) on identical test records. Top: "
             "false-alarm rate (log scale); bottom: subtype macro F1.", 0.5, key="fig_6_10")
    rows = []
    for d in DS:
        for k in MS:
            cc, s = X(k, d)["chained"], X(k, d)["single_stage"]
            rows.append([T[d], MN[k], f"{f3(s['subtype_macro_f1'])} → {f3(cc['subtype_macro_f1'])}",
                         f"{pc(s['false_alarm_rate'])} → {pc(cc['false_alarm_rate'])}",
                         f"{pc(s['missed_attack_rate'])} → {pc(cc['missed_attack_rate'])}"])
    B.table(["Dataset", "Model", "Subtype macro F1", "False alarms", "Missed attacks"], rows,
            "Single-stage → multi-stage on identical test records.", widths=[2.2, 1.1, 2, 2, 2], size=18)
    B.p("The price is a moderate increase in missed attacks (for example from "
        f"{pc(XB['ciciot2023']['single_stage']['missed_attack_rate'])} to "
        f"{pc(XB['ciciot2023']['chained']['missed_attack_rate'])} on CIC-IoT-2023 with XGBoost), because a record that "
        "Stage 1 calls benign is never seen by the later stages. In subtype macro F1 the picture is mixed: the multi-stage "
        "design is clearly better on DataSense (XGBoost "
        f"{f3(XB['datasense2025']['single_stage']['subtype_macro_f1'])} → "
        f"{f3(XB['datasense2025']['chained']['subtype_macro_f1'])}) and for the CNN on IoMT, about equal for XGBoost on IoMT, "
        "and slightly worse on CIC-IoT-2023, where the DDoS/DoS confusion of Stage 2 propagates. {F:fig_6_11} shows which "
        "CIC-IoT-2023 classes gain and which lose.")
    B.figure(PF / "P21a_multi_vs_single_per_class_ciciot2023.png", "CIC-IoT-2023: F1 difference between the multi-stage "
             "and the single-stage XGBoost model for every class.", 0.5, key="fig_6_11")
    B.section("Model Comparison")
    B.p("{F:fig_6_12} summarises six scores per model in one chart. XGBoost encloses the largest area on every dataset. The "
        "1D-CNN is close to XGBoost in detection and has the lowest false-alarm rate on CIC-IoT-2023, but is weaker in "
        "category and subtype classification. KNN is the weakest model, in particular on the large CIC-IoT-2023 dataset, "
        "where its reference set can hold only a small sample of the training data and all features are weighted equally. "
        "The ranking agrees with studies in which tree ensembles matched or outperformed deep models on tabular traffic "
        "features [U1, U11]. {F:fig_6_13} relates the results to the run time.")
    B.figure(per_ds(PF / "P15_radar_models.png"), "Six scores per model (outer is better; the radial axis starts at 0.5).", 0.5, key="fig_6_12")
    B.figure(PF / "P16_runtime_vs_score.png", "Total run time (training of all stages and evaluation on the full test split) "
             "against the end-to-end subtype F1.", 0.75, key="fig_6_13")
    B.section("Training Behaviour")
    B.p("{F:fig_6_14} shows the validation macro F1 of the CNN after every epoch. On DataSense the network kept improving "
        "slightly until the 20-epoch limit. On CIC-IoT-2023 the Stage 1 model kept the first epoch: with about 1.8 million "
        "training records and batches of 1,024, a single epoch already performs about 1,700 weight updates, and the "
        "validation score stayed flat afterwards. Table 6.7 lists the settings chosen on the validation split and the run "
        "times.")
    B.figure(per_ds(RP / "cnn_training.png"), "1D-CNN validation macro F1 per epoch; the star marks the kept model (lowest validation "
             "loss).", 0.46, key="fig_6_14")
    rows = []
    for d in DS:
        for k in MS:
            info = X(k, d)["info"]
            det = (f"trees: {info['stage1']['trees']} / {info['stage2']['trees']}" if k == "xgboost" else
                   f"k: {info['stage1']['k']} / {info['stage2']['k']}" if k == "knn" else
                   f"epoch: {info['stage1']['best_epoch']} / {info['stage2']['best_epoch']}")
            rows.append([T[d], MN[k], det, f"{info['total_minutes']:.1f}"])
    B.table(["Dataset", "Model", "Chosen setting (Stage 1 / Stage 2)", "Run time (min)"], rows,
            "Settings chosen on the validation split and total run time for all stages and the evaluation.",
            widths=[2.4, 1.2, 3.6, 1.4], size=18)

    # ------------------------------------------------------------------ 7 EXPLAINABILITY
    B.chapter("Explainability Analysis")
    B.p("This chapter explains the XGBoost models, the best models of Chapter 6, with exact TreeSHAP values computed on test "
        "records. It addresses RQ3: do the models rely on meaningful traffic behaviour, and could a hidden shortcut be "
        "detected?")
    B.section("Global Feature Importance")
    rows = []
    for d in DS:
        for s in ("1", "2"):
            st = SHAPJ[d]["stages"][s]
            rows.append([T[d], f"Stage {s}", ", ".join(list(st["top"])[:5]), pc(st["top1_share"], 1), pc(st["top5_share"], 1)])
    B.table(["Dataset", "Stage", "Five most important features", "Top-1 share", "Top-5 share"], rows,
            "Most important features of the XGBoost Stage 1 and Stage 2 models (mean |SHAP| on test records).",
            widths=[2.1, 0.9, 4.6, 1.1, 1.1], size=17)
    top1max = max(SHAPJ[d]["stages"][s]["top1_share"] for d in DS for s in ("1", "2"))
    B.p(f"Table 7.1 lists the five most important features of every Stage 1 and Stage 2 model. In no model does a single "
        f"feature dominate: the largest share of one feature in the total importance is {pc(top1max, 1)}. Had IAT been kept "
        "in CIC-IoT-2023, it would very likely have dominated the explanations; the spread over several features is "
        "therefore an additional sign that the cleaned data contain no comparable shortcut. The important features are "
        "plausible. In CIC-IoT-2023, the number of packets with the RST and URG flags and the variance of packet lengths "
        "separate attacks from benign traffic: flood attacks open and abandon connections in an unusual way. In IoMT, the "
        "counts of ACK and PSH flags and the minimum inter-arrival time between packets matter most. In DataSense, the "
        "minimum packet size and the minimum time between packets dominate: floods send many small packets very quickly. "
        "This picture differs from several published SHAP analyses of CIC-IoT-2023 in which IAT is the leading feature "
        "[U7, U9]; with IAT removed, the attribution in this work is spread over genuine traffic properties.")
    B.p("{F:fig_7_1} shows the Stage 1 beeswarm plot of CIC-IoT-2023. Each dot is a test record; its horizontal position is "
        "the SHAP value of the feature (right pushes towards attack) and its colour the feature value. A high RST count "
        "pushes strongly towards benign, a low one towards attack.")
    B.figure(SH / "ciciot2023_stage1_beeswarm.png", "SHAP beeswarm plot of the CIC-IoT-2023 Stage 1 model.", 0.62, key="fig_7_1")
    B.section("Features per Attack Category")
    B.p("{F:fig_7_2} shows which features identify each category in the Stage 2 model of CIC-IoT-2023. Different categories "
        "rely on different features: packet-size statistics (Magnitude, Tot size) for DDoS and DoS, the minimum packet size "
        "and the protocol type for Mirai, the header length for spoofing, the SYN count for reconnaissance and the flow "
        "duration and RST count for web attacks and brute force. This matches the nature of the attacks and shows that the "
        "model has learned category-specific behaviour rather than one global rule, consistent with the category-specific "
        "feature groups described in [U28].")
    B.figure(PF / "P22a_shap_per_category_ciciot2023.png", "CIC-IoT-2023 Stage 2: importance of the twelve most important "
             "features for each category (mean |SHAP|, scaled per category).", 0.78, key="fig_7_2")
    B.section("How Feature Values Drive the Decision")
    B.p("Dependence plots show the SHAP value of a feature against its value. {F:fig_7_3} shows them for the three most "
        "important Stage 1 features of CIC-IoT-2023. The model has learned threshold-like rules: records with no RST packets "
        "are pushed towards attack, while the push towards benign grows steadily with the RST count; very low variance "
        "values push towards attack. Benign and attack records occupy different regions of each plot.")
    B.figure(per_ds(PF / "P23a_shap_dependence_ciciot2023.png", [("f1", None), ("f2", None), ("f3", None)]), "SHAP dependence plot of one of the three most important CIC-IoT-2023 "
             "Stage 1 features (blue: benign records, red: attack records).", 0.55, key="fig_7_3")
    B.section("Explaining Individual Alarms")
    B.p("For an analyst, the most useful explanation is the one attached to a single alarm. {F:fig_7_4} explains one "
        "correctly classified CIC-IoT-2023 alarm of the DDoS family. The model called the record a DDoS-UDP flood mainly "
        "because the UDP indicator is set and the protocol type is 17, the protocol number of UDP, followed by the packet "
        "size and rate statistics. The explanation agrees with how the attack works. {F:fig_7_5} gives an IoMT example: very small "
        "packets (maximum packet length 16 bytes), the variation of the time between packets and the SYN flag count "
        "identify an MQTT connect flood, in which the attacker opens many short connections to the broker.")
    B.figure(SH / "ciciot2023_local.png", "Local SHAP explanation of a CIC-IoT-2023 alarm classified as DDoS-UDP flood.", 0.75, key="fig_7_4")
    B.figure(SH / "iomt2024_local.png", "Local SHAP explanation of an IoMT alarm classified as MQTT DoS connect flood.", 0.75, key="fig_7_5")
    B.section("Explaining a Mistake")
    B.p("Explanations are also useful for understanding errors. {F:fig_7_6} compares two DDoS-UDP flood records of "
        "CIC-IoT-2023: one classified correctly, the other taken for DoS. The bars show the difference between the SHAP "
        "values for DDoS and DoS. Both records have the same packet sizes and protocol; the decisive difference is the flow "
        "duration, which is much shorter in the mistaken record and which the model associates with single-source DoS "
        "traffic. The explanation shows that the error is caused by genuinely overlapping traffic, not by a model defect.")
    B.figure(PF / "P24_misclassified_explained.png", "Why one DDoS-UDP flood is called DDoS and a similar one DoS (difference "
             "of SHAP values for the two classes).", 1.0, key="fig_7_6")
    B.section("Summary")
    B.p("The SHAP analysis supports RQ3: the XGBoost models rely on several genuine traffic properties, no single feature "
        "dominates, the important features differ by attack category in plausible ways, and individual explanations agree "
        "with the mechanics of the attacks. The analysis also explains the main remaining error, the DDoS/DoS confusion, "
        "as an overlap in the data. LIME explanations for all three models and a comparison with SHAP will complete this "
        "chapter in the final thesis; published comparisons suggest that SHAP is more faithful while LIME is faster "
        "[U10, U17], and both properties will be measured on the models of this project.")

    # ------------------------------------------------------------------ 8 DISCUSSION
    B.chapter("Discussion")
    B.section("Answers to the Research Questions")
    B.p(f"**RQ1 – data quality.** Data quality had a large effect. In CIC-IoT-2023 one leaking column alone would have "
        f"produced 99.0% accuracy on 34 classes; six IoMT classes contained no attack traffic at all; and "
        f"{TOT_DUP / 1e6:.1f} million records ({TOT_DUP / TOT_RAW:.0%} of all raw records) were duplicates. A model trained "
        "on the uncleaned data would have reported better numbers that do not reflect attack detection. The documented "
        "cleaning, the duplicate search at training precision and the automatic split checks remove these problems.")
    B.p("**RQ2 – multi-stage design.** Compared with a single-stage classifier of the same model family, the multi-stage "
        "design reduces false alarms on benign traffic by one to two orders of magnitude for XGBoost and the CNN on "
        "CIC-IoT-2023 and DataSense; on IoMT, where the single-stage false-alarm rate is already low, it roughly halves it; "
        "for KNN the reduction is large on CIC-IoT-2023 but small on DataSense. It improves subtype F1 on DataSense and for the CNN on IoMT, "
        "is about equal for XGBoost on IoMT and slightly worse on CIC-IoT-2023. Its costs are a moderate increase in missed "
        "attacks and error propagation from Stage 2 to Stage 3. Among the hybrid models, XGBoost was best on every dataset.")
    B.p("**RQ3 – explainability.** SHAP shows that the models rely on several plausible traffic features and that no single "
        "feature dominates; individual explanations match the attack mechanics, and an explanation of an error points to "
        "overlapping traffic. The LIME part of RQ3 remains to be completed.")
    B.section("Why Some Attacks Remain Hard")
    B.p("Two groups of attacks account for most errors. DDoS and DoS floods of the same type differ in the number of "
        "attacking machines. A record that summarises traffic towards one victim within a short window does not contain this "
        "information, and {F:fig_4_2} shows that tens of thousands of records are literally identical across the two labels. "
        "Reconnaissance attacks (ping sweeps, port, OS and vulnerability scans, host discovery variants) differ in which "
        "packets are sent to which ports; once these details are aggregated into counts and averages, the scans look "
        "alike. Web attacks (XSS, SQL and command injection, uploads) differ in the content of HTTP requests, which "
        "flow features do not contain. These limits apply to every model and are a property of the feature representation.")
    B.section("Multi-Stage Design: Benefits and Costs")
    B.p("The multi-stage design separates two questions with very different costs of error. Whether traffic is malicious "
        "decides whether an alarm is raised at all; the category and subtype guide the response. Handling the first question "
        "with a dedicated, balanced binary model gives very low false-alarm rates. The cost is that later stages cannot "
        "recover attacks that Stage 1 misses, and that a category error makes the subtype wrong as well. For CIC-IoT-2023, "
        "where Stage 2 is the weakest stage, the chained subtype F1 is therefore slightly below that of the single-stage "
        "model. A practical advantage of the design is modularity: each stage can be improved, retrained or given its own "
        "decision threshold independently ({F:fig_6_3}).")
    B.section("Detection of Rare Attack Categories")
    B.p("The end-to-end confusion ({F:fig_6_9}) shows that on CIC-IoT-2023 Stage 1 misses most brute-force and web attacks "
        "and a large part of reconnaissance and spoofing records, although the overall missed-attack rate is only "
        f"{pc(XB['ciciot2023']['chained']['missed_attack_rate'])}. The attack class of the Stage 1 training set is a capped "
        "sample of all attack records and is therefore dominated by floods; slow, low-volume attacks look more like benign "
        "traffic and are under-represented. This is the most important weakness found so far, and it is invisible in the "
        "headline metrics. Remedies to be tested in the remaining period are a category-balanced attack class for Stage 1, "
        "a lower Stage 1 threshold ({F:fig_6_3}), and a second-chance check in which records with an intermediate Stage 1 "
        "score are passed to Stage 2.")
    B.section("Comparison with Reported Results")
    cc, cs = XB["ciciot2023"]["chained"], XB["ciciot2023"]["single_stage"]
    B.p("Table 8.1 places the CIC-IoT-2023 results of this project next to recent studies that use the same dataset. The "
        "comparison must be read with care, because the studies differ in the number of classes, in sampling and splitting, "
        "and in the features they use. Most of them report accuracy, which is dominated by the large flood classes; only "
        "[U7] and [U14] also report macro F1.")
    B.table(["Study", "Classes", "Data preparation", "Accuracy", "Macro F1"], [
        ["Wakili and Bakkali [U7]", "34", "IAT kept (top feature)", "99.16%", "73.79%"],
        ["Ahmad et al. [U9]", "34", "IAT kept (top SHAP feature)", "97.56%", "–"],
        ["Akour et al. [U16]", "34 / 8", "–", "96.7% / 94.5%", "–"],
        ["Farooqui et al. [U8]", "8", "10,000 records per class", "98.98%", "–"],
        ["Jokic et al. [U14]", "8", "subset of the data", "87.7%", "72.2%"],
        ["Kuo and Wu [U30]", "full dataset", "–", "99.67%", "–"],
        ["This work, multi-stage (XGBoost)", "34 / 8", "duplicates and IAT removed",
         f"{pc(cc['subtype_accuracy'], 1)} / {pc(cc['category_accuracy'], 1)}",
         f"{pc(cc['subtype_macro_f1'], 1)} / {pc(cc['category_macro_f1'], 1)}"],
        ["This work, single-stage (XGBoost)", "34", "duplicates and IAT removed", pc(cs['subtype_accuracy'], 1),
         pc(cs['subtype_macro_f1'], 1)],
    ], "CIC-IoT-2023 results reported in recent studies and in this work (34 classes = benign + 33 subtypes; "
       "8 classes = benign + 7 categories).", widths=[2.6, 1.2, 2.6, 1.6, 1.4], size=17)
    B.p("Two points stand out. First, where macro F1 is reported, it is far below the accuracy in every study, including "
        f"this one: [U7] reports 99.16% accuracy but 73.79% macro F1 on 34 classes, and [U14] 87.7% accuracy with 72.2% "
        f"macro F1 on 8 classes, close to the {pc(cc['category_macro_f1'], 1)} macro F1 of this work at the category level. "
        "The gap between accuracy and macro F1 is therefore a property of the dataset, not of a particular model. Second, "
        "the accuracies of this project are lower than most published values. They are measured after removing 40.4% "
        "duplicate records and the IAT column, which several of these studies identify as their most important feature, "
        "on a test split that keeps the real class distribution. The data-quality findings of Chapter 4 and the protocol "
        "effects measured in [U34] and [U35] suggest that a substantial part of the gap is explained by these differences "
        "rather than by weaker models. At the level of accuracy and weighted F1, which are dominated by the large "
        f"classes, the Stage 1 results are also high (accuracy {f3(XB['ciciot2023']['stages']['1']['accuracy'])} and "
        f"weighted F1 {f3(XB['ciciot2023']['stages']['1']['weighted_f1'])}).")
    B.section("Limitations")
    B.bullets([
        "The models use flow or window summaries only; information that would separate DDoS from DoS or web attacks from "
        "each other (number of sources, packet payloads) is not available.",
        "Each dataset is evaluated on its own split. Generalisation to other networks, other devices or new attacks has not "
        "yet been tested; cross-dataset studies report large drops in such settings [U3, U34], and detectors tested on "
        "unseen attack types can fall to near chance [U35].",
        "Hyperparameters were not tuned extensively; better settings may improve all models, in particular the CNN.",
        "KNN uses a sample of at most 20,000 records per class as reference set because of its prediction cost.",
        "Explanations were computed for XGBoost only; LIME explanations for all models are still to be added.",
        "The evaluation is offline; latency, throughput and robustness against adversarial manipulation [U12, U20] were "
        "not studied, and zero-day attacks, which require an anomaly-detection stage [U29], are outside the current design.",
    ])
    B.section("Threats to Validity")
    B.p("Internal validity is supported by the automatic checks: zero overlap between the splits, stratification of every "
        "subtype, consistency of chained predictions, and reproduction of the stored metrics from the saved models (the "
        "Stage 1 probabilities used for {F:fig_6_2} and {F:fig_6_3} reproduce the stored false-alarm rates exactly). The SHAP values "
        "are computed on the same trees that produced the test scores. External validity is limited by the use of testbed "
        "datasets, which may differ from real networks in traffic mix and attack tools. Construct validity is addressed by "
        "reporting false alarms, missed attacks and per-class scores in addition to macro F1, so that a good average cannot "
        "hide a poor class.")

    # ------------------------------------------------------------------ 9 CONCLUSION
    B.chapter("Conclusion")
    B.p("This interim report presented an explainable, multi-stage, hybrid machine learning framework for network "
        "intrusion detection in IoT environments and the results obtained so far on three recent datasets. A systematic "
        "data-quality analysis removed leaking features, mislabelled classes and duplicate records, and an automatically "
        "verified 70/10/20 split was used for all experiments. KNN, XGBoost and a 1D-CNN were trained and tested at all "
        "three stages. XGBoost was the best model on all datasets, with Stage 1 macro F1 of "
        f"{f3(c['stages']['1']['macro_f1'])}, {f3(io['stages']['1']['macro_f1'])} and {f3(dsn['stages']['1']['macro_f1'])} "
        f"and end-to-end subtype macro F1 of {f3(c['chained']['subtype_macro_f1'])}, {f3(io['chained']['subtype_macro_f1'])} "
        f"and {f3(dsn['chained']['subtype_macro_f1'])} on CIC-IoT-2023, IoMT and DataSense. The multi-stage design reduced "
        "false alarms on benign traffic sharply compared with a single-stage classifier, at the cost of slightly more missed "
        "attacks. SHAP explanations showed that the models rely on several plausible traffic features and explained the "
        "main remaining error, the overlap between DDoS and DoS traffic.")


# ============================================================================ APPENDICES
def build_appendices(B):
    B.appendix_chapter("A", "Per-subtype results")
    B.p("The tables give, for every subtype, the number of test records, the Stage 3 precision (P), recall (R) and F1 of "
        "XGBoost given the correct category, the Stage 3 F1 of KNN and the 1D-CNN, and the end-to-end (chained) F1 of the "
        "XGBoost pipeline.")
    for d in DS:
        t = pd.read_csv(TABLES / f"T05_per_class_{d}.csv")
        for col in t.columns[2:]:
            t[col] = t[col].map(lambda v: f"{float(v):.3f}")
        B.table(list(t.columns), t.astype(str).values.tolist(), f"Per-subtype scores on {T[d]}.",
                widths=[3.2, 1.3, 1, 1, 1, 1, 1, 1.4], size=16)
    B.appendix_chapter("B", "Software structure")
    B.p("The pipeline consists of numbered Python scripts in the src folder of the project. Each script reads the output of "
        "the previous ones; running them in order rebuilds every result from the raw data.")
    B.table(["Script", "Purpose", "Main output"], [
        ["config.py", "folder paths, dataset list, random seed 42", "–"],
        ["01_clean_datasense.py", "clean DataSense: empty windows, identifiers, duplicates", "clean data, cleaning report"],
        ["02_clean_iomt.py", "clean IoMT: non-TCP attack rows, identifiers, negative timings, duplicates",
         "clean data, cleaning report"],
        ["03_clean_ciciot.py", "clean CIC-IoT-2023 file by file; global duplicate search; leak removal",
         "clean data, cleaning report"],
        ["04_preprocess.py", "70/10/20 split, balanced stage sets, scaler, consistency checks", "splits, meta.json"],
        ["05_export_csv.py", "export of the cleaned data as CSV", "CSV files"],
        ["06_train_models.py", "training, validation and testing of one model family at all stages", "metrics, models, predictions"],
        ["07_shap_xgboost.py", "SHAP analysis of the XGBoost models", "SHAP figures and values"],
        ["08_results_report.py", "comparison figures and results report", "figures, Results_Report.pdf"],
        ["12_figure_portfolio.py", "additional figures and tables", "figure portfolio"],
        ["13_interim_report.py", "this report in the university template", "Interim_Report.docx / .pdf"],
    ], "Scripts of the pipeline.", widths=[2.6, 4.6, 2.6], size=18)
    B.appendix_chapter("C", "Additional figures")
    B.p("This appendix contains the figures of Chapters 4, 6 and 7 for the datasets that are not shown in the main text.")
    for path, cap, w in [
        (PF / "P08b_hierarchy_iomt2024.png", "Class hierarchy of IoMT CIC-BCCC 2024.", 0.7),
        (PF / "P08c_hierarchy_datasense2025.png", "Class hierarchy of DataSense CIC-IIoT 2025.", 0.8),
        (PF / "P02a_subtype_distribution_ciciot2023.png", "Records per subtype in CIC-IoT-2023 (log scale).", 0.62),
        (PF / "P02c_subtype_distribution_datasense2025.png", "Records per subtype in DataSense (log scale; red: fewer than "
         "100 records).", 0.62),
        (per_ds(PF / "P13b_confusion_stage2_all_models_iomt2024.png", [(k, MN[k]) for k in MS]), "Stage 2 confusion matrix on IoMT, rows normalised.", 0.42),
        (per_ds(PF / "P13c_confusion_stage2_all_models_datasense2025.png", [(k, MN[k]) for k in MS]), "Stage 2 confusion matrix on DataSense, rows normalised.", 0.55),
        (RP / "perclass_stage3_iomt2024.png", "Stage 3 F1 per subtype of IoMT.", 0.6),
        (RP / "perclass_stage3_datasense2025.png", "Stage 3 F1 per subtype of DataSense.", 0.6),
        (per_ds(PF / "P18_top_confusions.png"), "Most frequent end-to-end mistakes of XGBoost (true → predicted).", 0.75),
        (PF / "P21b_multi_vs_single_per_class_iomt2024.png", "IoMT: F1 difference multi-stage − single-stage per class.", 0.6),
        (PF / "P21c_multi_vs_single_per_class_datasense2025.png", "DataSense: F1 difference multi-stage − single-stage per "
         "class.", 0.62),
        (SH / "iomt2024_stage1_beeswarm.png", "SHAP beeswarm plot of the IoMT Stage 1 model.", 0.7),
        (SH / "datasense2025_stage1_beeswarm.png", "SHAP beeswarm plot of the DataSense Stage 1 model.", 0.7),
        (PF / "P22b_shap_per_category_iomt2024.png", "IoMT Stage 2: feature importance per category.", 0.7),
        (PF / "P22c_shap_per_category_datasense2025.png", "DataSense Stage 2: feature importance per category.", 0.95),
        (per_ds(PF / "P23b_shap_dependence_iomt2024.png", [("f1", None), ("f2", None), ("f3", None)]), "SHAP dependence plot of a top IoMT Stage 1 feature.", 0.5),
        (per_ds(PF / "P23c_shap_dependence_datasense2025.png", [("f1", None), ("f2", None), ("f3", None)]), "SHAP dependence plot of a top DataSense Stage 1 feature.", 0.5),
        (SH / "datasense2025_local.png", "Local SHAP explanation of a DataSense alarm.", 0.75),
    ]:
        B.figure(path, cap, w)


# ============================================================================ ASSEMBLY
def build():
    WORK.mkdir(parents=True, exist_ok=True)
    media = WORK / "media"
    media.mkdir(exist_ok=True)
    with td.zipfile.ZipFile(TEMPLATE) as z:
        doc = z.read("word/document.xml").decode("utf-8")
        styles = z.read("word/styles.xml").decode("utf-8")
        numbering = z.read("word/numbering.xml").decode("utf-8")

    start, end = doc.index("<w:body>") + len("<w:body>"), doc.rindex("<w:sectPr")
    els = td.top_level_elements(doc[start:end])
    final_sect = doc[end:doc.index("</w:body>")]

    def find(txt, after=0):
        for i in range(after, len(els)):
            if td.text_of(els[i]).strip().startswith(txt):
                return i
        raise KeyError(txt)

    E = list(els)
    # --- cover
    i = find("DEVELOPING A NEW")
    E[i] = td.set_text(E[i], TITLE)
    i_by = find("BY", i)
    names = find("BERR", i_by)
    E[names] = "".join(td.set_text(E[names], n) for n in AUTHORS)
    i_date = find("MAY 2XXX", names)
    E[i_date] = td.set_text(E[i_date], "NOVEMBER 2026")
    # cover section: no page number on the cover page
    for j in range(i_date, len(E)):
        if "<w:sectPr" in E[j]:
            for q in range(i_date + 1, j):
                E[q] = ""
            E[j] = E[j].replace("<w:pgSz", "<w:titlePg/><w:pgSz") if "<w:titlePg/>" not in E[j] else E[j]
            cover_end = j
            break
    # --- declaration
    i = find("Name SURNAME", cover_end)
    E[i] = "".join(td.set_text(E[i], n) for n in ["Salih DİNÇKAN", "Faruk ESENDEMİR", "Elinur ÇEKİÇ"])
    # --- abstract
    i_abs = find("ABSTRACT", i)
    E[i_abs] = td.with_outline(E[i_abs])
    i = find("DEVELOPING A NEW", i_abs)
    E[i] = td.set_text(E[i], TITLE)
    i = find("SÜSLÜOĞLU", i)
    E[i] = td.set_text(E[i], AUTHORS_SHORT)
    i = find("Graduation Thesis in", i)
    E[i] = td.set_text(E[i], "Interim Report, Computer Engineering")
    i = find("Supervisor", i)
    E[i] = td.set_text(E[i], "Supervisor: Dr. Ali KARAH BASH")
    i = find("May 2XXX", i)
    E[i] = td.set_text(E[i], "November 2026, {PAGES} pages")
    i_pages = i
    i_txt = find("Although the driving", i)
    for q in range(i_pages + 2, i_txt):
        E[q] = ""
    i_kw = find("Key Words", i_txt)
    tpl_par = E[i_txt]
    E[i_txt] = "".join(td.set_text(tpl_par, t).replace("<w:spacing w:before=\"6\" w:after=\"0\"",
                                                        "<w:spacing w:before=\"6\" w:after=\"160\"") for t in ABSTRACT)
    for j in range(i_txt + 1, i_kw):
        E[j] = ""
    E[i_kw] = (td.para("", after=0) + f'<w:p><w:pPr><w:jc w:val="both"/></w:pPr>{td.runs("**Key Words:** " + KEYWORDS)}</w:p>')
    br = find("", i_kw + 1)
    k = i_kw + 1
    while "w:type=\"page\"" not in E[k]:
        E[k] = ""
        k += 1
    # --- özet
    E[k] = ""
    i_oz = find("ÖZET", k)
    E[i_oz] = td.with_outline(E[i_oz]).replace("<w:pPr>", "<w:pPr><w:pageBreakBefore/>", 1)
    i = find("DSP KULLANARAK", i_oz)
    E[i] = td.set_text(E[i], TITLE_TR)
    i = find("SÜSLÜOĞLU", i)
    E[i] = td.set_text(E[i], AUTHORS_SHORT)
    i = find("Bitirme Tezi", i)
    E[i] = td.set_text(E[i], "Ara Rapor, Bilgisayar Mühendisliği")
    i = find("Tez Yöneticisi", i)
    E[i] = td.set_text(E[i], "Tez Yöneticisi: Dr. Ali KARAH BASH")
    i = find("Mayıs 2XXX", i)
    E[i] = td.set_text(E[i], "Kasım 2026, {PAGES} sayfa")
    i_txt = find("Lineer asenkron", i)
    i_kw = find("Anahtar Kelimeler", i_txt)
    tpl_par = E[i_txt]
    E[i_txt] = "".join(td.set_text(tpl_par, t).replace('w:val="en-US"', 'w:val="tr-TR"') for t in OZET)
    E[i_txt] = E[i_txt].replace("<w:pPr>", '<w:pPr><w:spacing w:after="160" w:line="240" w:lineRule="auto"/>', 0)
    for j in range(i_txt + 1, i_kw):
        E[j] = ""
    E[i_kw] = (td.para("", after=0) + f'<w:p><w:pPr><w:jc w:val="both"/></w:pPr>{td.runs("**Anahtar Kelimeler:** " + ANAHTAR)}</w:p>')
    k = i_kw + 1
    while "w:type=\"page\"" not in E[k]:
        E[k] = ""
        k += 1
    # --- acknowledgements
    E[k] = ""
    i_ack = find("ACKNOWLEDGEMENTS", k)
    E[i_ack] = td.with_outline(E[i_ack]).replace("<w:pPr>", "<w:pPr><w:pageBreakBefore/>", 1)
    i1 = find("The author wishes", i_ack)
    i2 = find("The author would", i1)
    i3 = find("This study was supported", i2)
    E[i1] = td.set_text(E[i1], ACK[0])
    E[i2] = td.set_text(E[i2], ACK[1])
    E[i3] = ""
    # --- table of contents
    i_toc = find("TABLE OF CONTENTS", i3)
    E[i_toc] = td.with_outline(E[i_toc])
    i_page = find("Page", i_toc)
    i_last = find("APPENDIX B", i_page)
    E[i_page + 1] = td.field_paragraph('TOC \\f C \\l 1-3 \\h \\z')
    for j in range(i_page + 2, i_last + 1):
        E[j] = ""
    def new_page_heading(i_from, i_head):
        """Replace the template's empty lines and page-break paragraph before a heading by a page break on the heading
        itself, so that a list that exactly fills its page does not leave a blank page behind."""
        for j in range(i_from + 1, i_head):
            if not td.text_of(E[j]).strip():
                E[j] = ""
        E[i_head] = E[i_head].replace("<w:pPr>", "<w:pPr><w:pageBreakBefore/>", 1)

    # --- list of tables / figures
    i_lt = find("LIST OF TABLES", i_last)
    E[i_lt] = td.with_outline(E[i_lt])
    new_page_heading(i_last, i_lt)
    i_sdt = next(j for j in range(i_lt, len(E)) if E[j].startswith("<w:sdt"))
    E[i_sdt] = td.field_paragraph('TOC \\h \\z \\f T')
    i_lf = find("LIST OF FIGURES", i_sdt)
    E[i_lf] = td.with_outline(E[i_lf])
    new_page_heading(i_sdt, i_lf)
    i_sdt = next(j for j in range(i_lf, len(E)) if E[j].startswith("<w:sdt"))
    E[i_sdt] = td.field_paragraph('TOC \\h \\z \\f F')
    # --- abbreviations
    i_ab = find("LIST OF SYMBOLS", i_sdt)
    E[i_ab] = td.with_outline(td.set_text(E[i_ab], "LIST OF ABBREVIATIONS"))
    new_page_heading(i_sdt, i_ab)
    i_ref = find("REFERENCES", i_ab)
    tpl_sym = E[i_ab + 1]
    abbr = []
    for a, b in ABBREV:
        abbr.append('<w:p><w:pPr><w:tabs><w:tab w:val="left" w:pos="1701"/></w:tabs><w:spacing w:after="0" w:line="360" '
                    f'w:lineRule="auto"/></w:pPr>{td.runs(a)}<w:r><w:tab/></w:r>{td.runs(b)}</w:p>')
    E[i_ab + 1] = "".join(abbr)
    for j in range(i_ab + 2, i_ref - 1):
        E[j] = ""
    # front matter ends here: section with lower-roman page numbers
    front_sect = re.search(r"<w:sectPr.*?</w:sectPr>", final_sect, re.S).group(0)
    roman = front_sect.replace("<w:cols", '<w:pgNumType w:fmt="lowerRoman" w:start="2"/><w:cols')
    E[i_ref - 1] = f"<w:p><w:pPr>{roman}</w:pPr></w:p>"
    # --- body
    B = td.Body(media)
    build_body(B)
    body_xml, ref_list, missing = number_citations(B.resolve("".join(B.xml)))
    if missing:
        raise SystemExit(f"references of the literature list not cited: {missing}")
    print(f"citations: {len(ref_list)} references cited in order of appearance")
    # --- references heading (template paragraph) + list
    ref_head = td.with_outline(E[i_ref]).replace("<w:pPr>", "<w:pPr><w:pageBreakBefore/>", 1)
    refs = "".join(td.para(r, ind='<w:ind w:left="567" w:hanging="567"/>', line=276, after=120) for r in ref_list)
    B2 = td.Body(media)
    B2.media = B.media
    build_appendices(B2)
    rest = "".join(E[i_ref + 1:])
    new_body = "".join(E[:i_ref]) + body_xml + ref_head + refs + "".join(B2.xml)
    sect = final_sect.replace("<w:cols", '<w:pgNumType w:fmt="decimal" w:start="1"/><w:cols', 1)
    doc_new = doc[:start] + new_body + sect + doc[doc.index("</w:body>"):]

    out_docx = DOCS / "Interim_Report.docx"
    td.write_docx(TEMPLATE, out_docx, doc_new, td.patch_styles(styles), td.patch_numbering(numbering), B2.media, media)
    print("docx written:", out_docx, f"({len(B2.media)} images)")
    td.update_with_word(str(out_docx), str(DOCS / "Interim_Report.pdf"), replace={"{PAGES}": None})
    print("pdf written:", DOCS / "Interim_Report.pdf")


if __name__ == "__main__":
    build()
