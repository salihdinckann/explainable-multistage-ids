"""
References of the interim report and IEEE-style citation numbering.

Text cites with keys in square brackets, e.g. "[U7]" or "[U7, U9, B5]". U1-U35 are the team's literature list
(docs/references_src/Referanslar_IEEE.pdf, in the same order); B1-B12 are the dataset, method and data-quality
sources used since the start of the project. number_citations() replaces the keys by numbers in order of first
appearance and returns the reference list in that order (IEEE style).
"""
import re

USER = {
    "U1": 'I. C. Obagbuwa, M. N. Ngafeeson, O. F. Obagbuwa, and A. Tsetse, "Machine learning and explainable artificial intelligence for network intrusion detection," *Int. J. Inf. Secur. Privacy*, vol. 20, no. 1, 2026, doi: 10.4018/IJISP.402900.',
    "U2": 'S. Guizani, S. Xavier, A. Ajayan, A. I. Alalwan, and H. Hamam, "A method for forensic-ready intrusion detection using explainable learning, prediction-aware graph modeling, and counterfactual analysis," *MethodsX*, vol. 16, Art. no. 103992, 2026, doi: 10.1016/j.mex.2026.103992.',
    "U3": 'N. Nezhadsistani, M. Tajgardan, M. Rabbani, and W. Niu, "Design and evaluation of a robust and explainable intrusion detection framework for 5G/B5G networks," *Comput. Netw.*, vol. 278, Art. no. 112100, Apr. 2026, doi: 10.1016/j.comnet.2026.112100.',
    "U4": 'M. M. Kamal et al., "A unified generative and explainable artificial intelligence framework for trustworthy intrusion detection in cyber-physical networks," *Comput., Mater. Continua*, vol. 89, no. 1, 2026, doi: 10.32604/cmc.2026.085412.',
    "U5": 'Y. Wang, M. A. Azad, M. Zafar, and A. Gul, "Enhancing AI transparency in IoT intrusion detection using explainable AI techniques," *Internet Things*, vol. 33, Art. no. 101714, 2025, doi: 10.1016/j.iot.2025.101714.',
    "U6": 'K. Barik, S. Misra, K. Konar, and I. López-Baldominos, "DeepGuardXAI: Human-centric and explainable AI for enhancement in cybersecurity decision-making," *Results Eng.*, vol. 31, Art. no. 111282, 2026, doi: 10.1016/j.rineng.2026.111282.',
    "U7": 'A. Wakili and S. Bakkali, "A resilient IoT intrusion detection system using hybrid feature selection and explainable ensemble learning," *Results Eng.*, vol. 28, Art. no. 107392, 2025, doi: 10.1016/j.rineng.2025.107392.',
    "U8": 'M. S. Farooqui et al., "AutoSHARC: Feedback driven explainable intrusion detection with SHAP-guided post-hoc retraining for QoS sensitive IoT networks," *Comput. Model. Eng. Sci.*, vol. 145, no. 3, pp. 4395–4439, 2025, doi: 10.32604/cmes.2025.072023.',
    "U9": 'J. Ahmad et al., "An interpretable deep learning framework for intrusion detection in industrial Internet of Things," *Internet Things*, vol. 33, Art. no. 101681, 2025, doi: 10.1016/j.iot.2025.101681.',
    "U10": 'R. Kalakoti, S. Nõmm, and H. Bahsi, "Federated learning of explainable AI (FedXAI) for deep learning-based intrusion detection in IoT networks," *Comput. Netw.*, vol. 270, Art. no. 111479, 2025, doi: 10.1016/j.comnet.2025.111479.',
    "U11": 'Junaid, F. Algarni, M. I. Khan, S. Tariq Shah, A. S. Alluhaidan, and I. Ullah, "An AI-driven framework for intrusion detection and predictive threat modeling in UAV ecosystem," *Internet Things*, vol. 40, Art. no. 102095, 2026, doi: 10.1016/j.iot.2026.102095.',
    "U12": 'S. Wali, Y. A. Farrukh, and I. Khan, "Explainable AI and random forest based reliable intrusion detection system," *Comput. Secur.*, vol. 157, Art. no. 104542, 2025, doi: 10.1016/j.cose.2025.104542.',
    "U13": 'A. Abdel-Ghani, J. Zakraoui, A. Al-Ali, A. Belhi, S. Rahme, and A. Bouras, "Towards understanding the behavior of image-based network intrusion detection systems," *J. Netw. Comput. Appl.*, vol. 242, Art. no. 104254, 2025, doi: 10.1016/j.jnca.2025.104254.',
    "U14": 'A. Jokic et al., "A convolutional neural network-enhanced attack detection framework with explainable artificial intelligence for Internet of Things-based metaverse security," *Eng. Appl. Artif. Intell.*, vol. 158, Art. no. 111358, 2025, doi: 10.1016/j.engappai.2025.111358.',
    "U15": 'A. Rehman, T. Saba, M. M. Jamjoom, S. Al-Otaibi, and M. I. Khan, "Advances in machine learning for explainable intrusion detection using imbalance datasets in cybersecurity with Harris Hawks optimization," *Comput., Mater. Continua*, vol. 86, no. 1, pp. 1–15, 2025, doi: 10.32604/cmc.2025.068958.',
    "U16": 'I. Akour, M. Alauthman, A. Almomani, R. Raman, and V. Arya, "Comprehensive evaluation of XBNet for multi-class IoT attack detection," *Int. J. Cloud Appl. Comput.*, vol. 15, no. 1, 2025, doi: 10.4018/IJCAC.386134.',
    "U17": 'R. Faqihi, P. Nanda, M. Mohanty, S. Alqahtani, and B. Alrashed, "Towards trustworthy cybersecurity: Reclassifying insider threat detection using SHAP," *Future Gener. Comput. Syst.*, vol. 183, Art. no. 108543, 2026, doi: 10.1016/j.future.2026.108543.',
    "U18": 'A. M. Souto, A. Sobrinho, L. Chaves e Silva, L. Dias da Silva, A. Ceccarelli, and A. Perkusich, "Explainable intrusion detection for the Internet of Things: A systematic literature review," *Internet Things*, vol. 40, Art. no. 102107, 2026, doi: 10.1016/j.iot.2026.102107.',
    "U19": 'D. Manivannan, "A comprehensive analysis of explainable AI-driven machine learning techniques for network intrusion detection systems," *High-Confidence Comput.*, vol. 6, Art. no. 100423, 2026, doi: 10.1016/j.hcc.2026.100423.',
    "U20": 'K. S. Alshudukhi, S. Ali, M. Humayun, and O. Alruwaili, "Next-generation lightweight explainable AI for cybersecurity: A review on transparency and real-time threat mitigation," *Comput. Model. Eng. Sci.*, vol. 145, no. 3, pp. 3029–3085, 2025, doi: 10.32604/cmes.2025.073705.',
    "U21": 'O. S. Younes, "Hybrid deep learning framework with ensemble feature selection and engineering for network intrusion detection," *Appl. Soft Comput.*, vol. 197, Art. no. 115175, 2026, doi: 10.1016/j.asoc.2026.115175.',
    "U22": 'M. Nassef, "Boosting intrusion detection against DDoS attacks using a feature engineering-based fine-tuned XGBoost model," *Int. J. Semantic Web Inf. Syst.*, vol. 21, no. 1, 2025, doi: 10.4018/IJSWIS.383062.',
    "U23": 'M. V. Hari Vinayak and T. Jarin, "A hybrid model for detecting intrusions using stacked autoencoders and extreme gradient boosting," *Comput. Secur.*, vol. 150, Art. no. 104212, 2025, doi: 10.1016/j.cose.2024.104212.',
    "U24": 'L. Wang, J. Wu, and L. Wang, "ATC-FusionNet: A hybrid deep learning ensemble for network intrusion detection systems," *Comput., Mater. Continua*, vol. 88, no. 1, 2026, doi: 10.32604/cmc.2026.078591.',
    "U25": 'O. Achbarou, T. Datsi, O. Bourkoukou, and A. M. El Kiram, "Enhanced intrusion detection system using feature selection and hybrid learning models for high performance and efficiency in an IoT environment," *J. Eng. Res.*, vol. 14, pp. 953–965, 2026, doi: 10.1016/j.jer.2025.10.016.',
    "U26": 'M. U. Ghani et al., "Optimized hybrid deep learning frameworks for IoT cybersecurity against IoT attacks in smart cities," *Comput., Mater. Continua*, vol. 89, no. 2, 2026, doi: 10.32604/cmc.2026.083690.',
    "U27": 'M. Ammar, N. Javaid, A. K. J. Saudagar, and I. Ahmed, "An optimized deep and active learning oriented framework for intrusion detection in Internet of Sensor Things," *Ain Shams Eng. J.*, vol. 16, Art. no. 103607, 2025, doi: 10.1016/j.asej.2025.103607.',
    "U28": 'Y. Lu, W. Tian, D. Zhang, and K. Zhao, "Attack category mapping modeling method based on system-level features for intrusion detection systems," *Inf. Sci.*, vol. 755, Art. no. 123791, 2026, doi: 10.1016/j.ins.2026.123791.',
    "U29": 'Y.-S. Park and Y.-S. Lim, "Hybrid multi-stage framework for identifying zero-day attacks and known threats in network traffic," *Comput. Netw.*, vol. 275, Art. no. 111875, Feb. 2026, doi: 10.1016/j.comnet.2025.111875.',
    "U30": 'C.-W. Kuo and C.-X. Wu, "A lightweight two-stage intrusion detection framework optimized for edge-based IoT environments," *Comput., Mater. Continua*, vol. 87, no. 3, 2026, doi: 10.32604/cmc.2026.076767.',
    "U31": 'J. Wang et al., "A two-layer network intrusion detection method incorporating LSTM and stacking ensemble learning," *Comput., Mater. Continua*, vol. 83, no. 3, pp. 5129–5153, 2025, doi: 10.32604/cmc.2025.062094.',
    "U32": 'Ó. Mogollón-Gutiérrez, J. C. Sancho Núñez, M. Ávila, M. Homaei, and A. Caro, "An innovative binary model framework for cyberattack detection and classification in imbalanced domains," *Comput., Mater. Continua*, vol. 88, no. 1, 2026, doi: 10.32604/cmc.2026.079694.',
    "U33": 'T. B. Shana, N. Kumari, M. Agarwal, S. Mondal, and U. Rathnayake, "Anomaly-based intrusion detection system based on SMOTE-IPF, whale optimization algorithm, and ensemble learning," *Intell. Syst. Appl.*, vol. 27, Art. no. 200543, 2025, doi: 10.1016/j.iswa.2025.200543.',
    "U34": 'M. Berhili, O. Chaieb, and M. Benabdellah, "How evaluation protocol choices inflate intrusion detection accuracy: A three-dataset systematic study," *Comput. Secur.*, vol. 173, Art. no. 105218, 2027, doi: 10.1016/j.cose.2026.105218.',
    "U35": 'M. Raj, H. Tyagi, and A. Kaur, "A leakage-safe re-evaluation of machine-learning intrusion detection for RPL-based IoT networks," *J. Eng. Res.*, in press, 2026, doi: 10.1016/j.jer.2026.09.059.',
}

BASE = {
    "B1": 'M. Antonakakis et al., "Understanding the Mirai botnet," in *Proc. 26th USENIX Security Symposium*, Vancouver, BC, Canada, 2017, pp. 1093–1110.',
    "B2": 'I. Sharafaldin, A. H. Lashkari, and A. A. Ghorbani, "Toward generating a new intrusion detection dataset and intrusion traffic characterization," in *Proc. 4th Int. Conf. Information Systems Security and Privacy (ICISSP)*, 2018, pp. 108–116.',
    "B3": 'E. C. P. Neto, S. Dadkhah, R. Ferreira, A. Zohourian, R. Lu, and A. A. Ghorbani, "CICIoT2023: A real-time dataset and benchmark for large-scale attacks in IoT environment," *Sensors*, vol. 23, no. 13, p. 5941, 2023.',
    "B4": 'T. Chen and C. Guestrin, "XGBoost: A scalable tree boosting system," in *Proc. 22nd ACM SIGKDD Int. Conf. Knowledge Discovery and Data Mining*, 2016, pp. 785–794.',
    "B5": 'G. Engelen, V. Rimmer, and W. Joosen, "Troubleshooting an intrusion detection dataset: the CICIDS2017 case study," in *Proc. IEEE Security and Privacy Workshops (SPW)*, 2021, pp. 7–12.',
    "B6": 'D. Arp et al., "Dos and don\'ts of machine learning in computer security," in *Proc. 31st USENIX Security Symposium*, 2022, pp. 3971–3988.',
    "B7": 'S. Kaufman, S. Rosset, C. Perlich, and O. Stitelman, "Leakage in data mining: Formulation, detection, and avoidance," *ACM Trans. Knowledge Discovery from Data*, vol. 6, no. 4, pp. 1–21, 2012.',
    "B8": 'S. M. Lundberg and S.-I. Lee, "A unified approach to interpreting model predictions," in *Advances in Neural Information Processing Systems 30 (NeurIPS)*, 2017, pp. 4765–4774.',
    "B9": 'M. T. Ribeiro, S. Singh, and C. Guestrin, "\'Why should I trust you?\': Explaining the predictions of any classifier," in *Proc. 22nd ACM SIGKDD Int. Conf. Knowledge Discovery and Data Mining*, 2016, pp. 1135–1144.',
    "B10": 'M. A. Ferrag, O. Friha, D. Hamouda, L. Maglaras, and H. Janicke, "Edge-IIoTset: A new comprehensive realistic cyber security dataset of IoT and IIoT applications for centralized and federated learning," *IEEE Access*, vol. 10, pp. 40281–40306, 2022.',
    "B11": 'S. Dadkhah, E. C. P. Neto, R. Ferreira, R. C. Molokwu, S. Sadeghi, and A. A. Ghorbani, "CICIoMT2024: A benchmark dataset for multi-protocol security assessment in IoMT," *Internet Things*, vol. 28, Art. no. 101351, 2024. Flow-feature release used in this work: "IoMT CIC BCCC Dataset 2024," Kaggle. [Online]. Available: https://www.kaggle.com/datasets/amineipad/iomt-cic-bccc-dataset-2024',
    "B12": 'A. Firouzi, S. Dadkhah, S. A. Maret, and A. A. Ghorbani, "DataSense: A real-time sensor-based benchmark dataset for attack analysis in IIoT with multi-objective feature selection," *Electronics*, vol. 14, Art. no. 4095, 2025.',
}

ALL = {**BASE, **USER}
CITE = re.compile(r"\[((?:[UB]\d+)(?:,\s*[UB]\d+)*)\]")


def _fmt(nums):
    """IEEE grouping: consecutive numbers as a range, e.g. [3]–[5], [8]."""
    nums = sorted(set(nums))
    out, i = [], 0
    while i < len(nums):
        j = i
        while j + 1 < len(nums) and nums[j + 1] == nums[j] + 1:
            j += 1
        out.append(f"[{nums[i]}]" if j - i < 2 else f"[{nums[i]}]–[{nums[j]}]")
        if j - i == 1:
            out[-1] = f"[{nums[i]}], [{nums[j]}]"
        i = j + 1
    return ", ".join(out)


def number_citations(xml):
    """Replace citation keys by IEEE numbers in order of first appearance; return (xml, ordered reference texts)."""
    order = {}
    for m in CITE.finditer(xml):
        for k in re.split(r",\s*", m.group(1)):
            if k not in ALL:
                raise KeyError(f"unknown citation key {k}")
            order.setdefault(k, len(order) + 1)
    xml = CITE.sub(lambda m: _fmt([order[k] for k in re.split(r",\s*", m.group(1))]), xml)
    refs = [f"[{n}] {ALL[k]}" for k, n in sorted(order.items(), key=lambda kv: kv[1])]
    missing = [k for k in USER if k not in order]
    return xml, refs, missing
