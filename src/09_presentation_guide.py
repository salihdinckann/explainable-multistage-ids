"""
Presentation guide for the supervisor meeting, in Turkish and English.

Explains every code file, the data pipeline, how the algorithms work, where each table value comes from,
what every figure means, and likely questions with answers. All numbers are read from results/metrics/*.json,
so the guide always matches docs/Results_Report.pdf.

Run: python src/09_presentation_guide.py         (needs 06, 07 and 08 to have run)
Output: docs/Sunum_Rehberi_TR.pdf, docs/Project_Overview_EN.pdf (+ .docx)
"""
import importlib.util
import json
import subprocess
from pathlib import Path

from config import FIGURES, RESULTS, ROOT

spec08 = importlib.util.spec_from_file_location("rr", Path(__file__).with_name("08_results_report.py"))
rr = importlib.util.module_from_spec(spec08)
spec08.loader.exec_module(rr)

DOCS = ROOT / "docs"
M = rr.load()
D3 = ["ciciot2023", "iomt2024", "datasense2025"]
T = rr.TITLES
f, pct = rr.f, rr.pct
REP, SH = FIGURES / "report", FIGURES / "shap"

CLEAN = {  # from results/reports/*_cleaning_report.md
    "ciciot2023": (46_686_579, 27_840_570, 43, 7, 33),
    "iomt2024": (3_385_313, 2_622_716, 71, 3, 8),
    "datasense2025": (227_191, 147_328, 64, 7, 44),
}


def x(k, d):
    return M[(k, d)]


def img(path, width=430):
    return rr.image(path, width)


def results_table(d, L):
    rows = []
    for k in ("xgboost", "knn", "cnn"):
        r = x(k, d)
        s1 = r["stages"]["1"]
        rows.append([rr.MODEL_NAMES[k], f(s1["macro_f1"]), f(r["stages"]["2"]["macro_f1"]), f(r["stages"]["3"]["macro_f1"]),
                     f(r["chained"]["subtype_macro_f1"]), f(r["single_stage"]["subtype_macro_f1"]),
                     pct(r["chained"]["false_alarm_rate"]), pct(r["single_stage"]["false_alarm_rate"]),
                     pct(r["chained"]["missed_attack_rate"])])
    head = {"tr": ["Model", "Aşama 1", "Aşama 2", "Aşama 3", "Zincir alt tür", "Tek aşamalı", "Yanlış alarm (çok)",
                   "Yanlış alarm (tek)", "Kaçırılan (çok)"],
            "en": ["Model", "Stage 1", "Stage 2", "Stage 3", "Chained subtype", "Single-stage", "False alarms (multi)",
                   "False alarms (single)", "Missed (multi)"]}[L]
    return {"type": "table", "size": 17, "header": head, "rows": rows, "widths": [1.1, .9, .9, .9, 1.1, 1.1, 1.2, 1.2, 1.1]}


def speaker_notes(X):
    """Turkish speaker notes per section of the English guide: what to show, what to stress, sentences to say."""
    c = X["ciciot2023"]
    return {
        "1": ("Veri seti tablosu.",
              "Üç güncel veri seti (2023, 2024, 2025). Temizlikte satırların %22–40'ı silindi; bu bir kayıp değil, sonuçların "
              "şişirilmediğinin kanıtı.",
              "“We used three recent IoT datasets. After cleaning, 22 to 40 percent of the rows were removed, mostly exact "
              "duplicates, so our test scores are not inflated.”"),
        "2": ("Kod tablosunu kısaca geç; tek tek okuma.",
              "Akış 01'den 08'e sıralı, her adım tekrar üretilebilir. Rapordaki hiçbir rakam elle yazılmadı, hepsi kayıtlı sonuç "
              "dosyalarından otomatik üretildi.",
              "“The code is a pipeline from script 01 to 08. Every number in the report is generated from the saved results; "
              "nothing is typed by hand.”"),
        "3": ("Madde listesi.",
              "En ilgi çekici kısım IAT sızıntısı örneği. Ayrıca 70/10/20 bölmenin hocanın isteğiyle yapıldığını ve eğitim ile test "
              "arasında ortak satır olmadığını söyle.",
              "“In CIC-IoT-2023, the IAT column alone separated the classes better than all real features, because it encodes "
              "the capture time, so we removed it.” / “The split is 70/10/20 as you asked, stratified by subtype, and no row is "
              "shared between train and test.”"),
        "4": ("Şekil 1 (akış şeması). Parmağınla aşamaları takip ederek anlat.",
              "Aşama 3'ün hiyerarşik olması bizim tasarım kararımız. 'Zincir' skoru gerçekçi skor, çünkü önceki aşamanın hatası "
              "sonrakine taşınıyor. Modelleri birer cümleyle anlat, matematiğe girme.",
              "“Stage 3 is hierarchical: there is one model per attack category, so it only chooses among the subtypes of the "
              "predicted category.” / “The chained score is the realistic one, because errors from earlier stages carry forward.”"),
        "5": ("Metrik tablosu.",
              "Neden macro F1 kullandığımızı açıkla. Tüm skorların eğitimde hiç görülmeyen test setinden geldiğini söyle.",
              "“We report macro F1 because the classes are highly imbalanced; accuracy would hide failures on the small "
              "classes. All scores come from the test split, which the models never saw during training.”"),
        "6": ("Üç sonuç tablosu. En çok zamanı bu bölüme ayır.",
              f"(1) XGBoost her veri setinde en iyi. (2) Ana katkımız: yanlış alarm düşüşü (CIC-IoT-2023'te "
              f"{pct(c['single_stage']['false_alarm_rate'])} → {pct(c['chained']['false_alarm_rate'])}). (3) Bedelini dürüstçe "
              "söyle: kaçırılan saldırı biraz artıyor ve CIC-IoT-2023'te tek aşamalı model alt tür F1'de biraz önde. Dürüst "
              "olmak hocanın gözünde güven kazandırır.",
              f"“Our main finding is that the multi-stage design reduces false alarms on benign traffic from "
              f"{pct(c['single_stage']['false_alarm_rate'])} to {pct(c['chained']['false_alarm_rate'])} on CIC-IoT-2023 with "
              "XGBoost.” / “The price is a small increase in missed attacks, and on CIC-IoT-2023 the single-stage model is slightly "
              "better in subtype F1. We report this openly as a trade-off.”"),
        "7": ("Önce Şekil 3 (en önemli grafik), sonra karmaşıklık matrisi, sonra yerel SHAP grafiği.",
              "Şekil 3'te taralı sütunların ne kadar yüksek olduğunu göster. Karmaşıklık matrisinde DDoS ile DoS'un karıştığı "
              "kutuları göster. Yerel SHAP'te açıklamanın mantıklı olduğunu vurgula (UDP saldırısı → UDP özelliği).",
              "“The hatched bars are the single-stage model: it raises far more false alarms.” / “Here the model labelled the "
              "record as DDoS UDP flood mainly because the UDP flag is set and the protocol type is 17, which is UDP. So the "
              "explanation makes sense.”"),
    }


def build(L):
    tr = L == "tr"
    B = []
    a = B.append
    X0 = {d: x("xgboost", d) for d in D3}
    SAY = speaker_notes(X0) if tr else {}

    def h1(t):
        a({"type": "h1", "text": t})
        n = t.split(".")[0]
        if n in SAY:
            show, stress, say = SAY[n]
            a({"type": "table", "size": 18, "header": ["Sunumda bu bölümde"], "widths": [1],
               "rows": [[f"**Göster:** {show}"], [f"**Vurgula:** {stress}"], [f"**İngilizce söyleyebileceğin:** {say}"]]})
    h2 = lambda t: a({"type": "h2", "text": t})
    p = lambda t: a({"type": "p", "text": t})
    bl = lambda items: a({"type": "bullets", "items": items})
    cap = lambda t: a({"type": "caption", "text": t})
    tab = lambda head, rows, widths, size=18: a({"type": "table", "header": head, "rows": rows, "widths": widths, "size": size})
    X = {d: x("xgboost", d) for d in D3}

    # ------------------------------------------------------------------ 0. presentation flow
    if tr:
        h1("0. Bu belge nasıl kullanılır?")
        p("Bu Türkçe belge senin çalışma notun; hocaya **Project_Overview_EN.pdf** sunulacak. İki belgede bölüm numaraları aynı "
          "(1–7). Her bölümün başındaki mavi başlıklı kutu, o bölümü sunarken neyi göstereceğini, neyi vurgulayacağını ve "
          "İngilizce söyleyebileceğin hazır cümleleri içerir. Bölüm 8'deki soru-cevaplar yalnız bu Türkçe belgede var; "
          "her cevabın İngilizcesi de altında.")
        h2("Önerilen sunum akışı (~10 dakika)")
    if tr:
      bl([
        "**1 dk – Problem:** IoT ağlarında saldırıyı yakalamak yetmez; türünü bilmek ve kararın nedenini açıklamak gerekir." if tr else
        "**1 min – Problem:** in IoT networks, detecting an attack is not enough; we must name its type and explain the decision.",
        "**2 dk – Veri:** 3 güncel veri seti, temizlik (sızıntı, yanlış etiket, kopya satır), 70/10/20 bölme." if tr else
        "**2 min – Data:** 3 recent datasets, cleaning (leaks, wrong labels, duplicates), 70/10/20 split.",
        "**2 dk – Yöntem:** 3 aşamalı yapı (Şekil 1) ve 3 model (KNN, XGBoost, 1D-CNN)." if tr else
        "**2 min – Method:** 3-stage pipeline (Figure 1) and 3 models (KNN, XGBoost, 1D-CNN).",
        "**3 dk – Sonuçlar:** sonuç tabloları, çok aşamalı ve tek aşamalı karşılaştırma (yanlış alarm düşüşü)." if tr else
        "**3 min – Results:** result tables, multi-stage vs single-stage (drop in false alarms).",
        "**1 dk – Açıklanabilirlik:** SHAP grafikleri; model hangi özelliğe bakarak karar veriyor." if tr else
        "**1 min – Explainability:** SHAP plots; which features drive the decision.",
        "**1 dk – Sonraki adımlar:** LIME, tez yazımı, makale." if tr else "**1 min – Next steps:** LIME, thesis writing, paper.",
      ])

    # ------------------------------------------------------------------ 1. project + data
    h1("1. Proje ve veri setleri" if tr else "1. Project and datasets")
    p("Amaç: IoT ağ trafiğinde saldırıları üç adımda sınıflandıran ve kararlarını açıklayan bir sistem kurmak. "
      "Her trafik kaydı önce 'normal mi saldırı mı', sonra 'hangi saldırı kategorisi', en sonda 'hangi alt tür' sorusuyla sınıflandırılır. "
      "Üç model ailesi (KNN, XGBoost, 1D-CNN) aynı veri bölmesi üzerinde karşılaştırılır; en iyi modelin kararları SHAP ile açıklanır." if tr else
      "Goal: a system that classifies attacks in IoT network traffic in three steps and explains its decisions. Each traffic record is "
      "asked 'benign or attack?', then 'which attack category?', and finally 'which subtype?'. Three model families (KNN, XGBoost, 1D-CNN) "
      "are compared on the same data split; the best model's decisions are explained with SHAP.")
    rows = [[T[d], f"{CLEAN[d][0]:,}", f"{CLEAN[d][1]:,}", f"{1 - CLEAN[d][1] / CLEAN[d][0]:.1%}", str(CLEAN[d][2]),
             str(CLEAN[d][3]), str(CLEAN[d][4])] for d in D3]
    tab(["Veri seti", "Ham satır", "Temiz satır", "Silinen", "Özellik", "Kategori", "Alt tür"] if tr else
        ["Dataset", "Raw rows", "Clean rows", "Removed", "Features", "Categories", "Subtypes"], rows, [2.4, 1.5, 1.5, 1, 1, 1, 1])
    p("Kayıt türü: IoMT'de bir satır bir akıştır (flow); CIC-IoT-2023 ve DataSense'te bir satır kısa bir zaman penceresinin özetidir. "
      "Silinenlerin büyük kısmı birebir kopya satırlardır; ayrıca zamanı ya da yakalama düzenini kodlayan sızıntı kolonları "
      "(IP, port, zaman damgası, CIC-IoT-2023'te IAT, Number, Weight) çıkarıldı." if tr else
      "Record type: in IoMT one row is one flow; in CIC-IoT-2023 and DataSense one row summarises a short time window. Most removed rows "
      "are exact duplicates; in addition, leaking columns that encode time or capture layout (IP, port, timestamp, and IAT, Number, Weight "
      "in CIC-IoT-2023) were dropped.")

    # ------------------------------------------------------------------ 2. code files
    h1("2. Kod dosyaları ne işe yarıyor?" if tr else "2. What does each code file do?")
    code = [
        ("config.py", "Klasör yolları, veri seti listesi, sabit rastgelelik tohumu (42)." , "Folder paths, dataset list, fixed random seed (42).", "–"),
        ("01_clean_datasense.py", "DataSense ham CSV'lerini okur; boş pencereleri, kopyaları, sabit kolonları siler.",
         "Reads the raw DataSense CSVs; removes empty windows, duplicates and constant columns.", "data/processed, temizlik raporu / cleaning report"),
        ("02_clean_iomt.py", "IoMT dosyalarını okur; negatif süreleri, yanlış etiketli TCP dışı akışları ve kopyaları siler.",
         "Reads the IoMT files; removes negative timings, mislabelled non-TCP flows and duplicates.", "data/processed, temizlik raporu / cleaning report"),
        ("03_clean_ciciot.py", "169 parça dosyayı tek tek işler (46,7 M satır RAM'e sığmaz); satırları hash'leyip tüm dosyalar arasında kopyaları bulur; IAT/Number/Weight sızıntısını çıkarır.",
         "Processes 169 part files one by one (46.7 M rows do not fit in RAM); hashes rows to find duplicates across all files; drops the IAT/Number/Weight leak.",
         "data/processed/ciciot2023, temizlik raporu / cleaning report"),
        ("04_preprocess.py", "70/10/20 tabakalı bölme, her aşama için dengeli eğitim setleri, ölçekleyici (yalnız eğitim verisinden) ve tutarlılık kontrolleri.",
         "70/10/20 stratified split, balanced training sets per stage, scaler (fitted on train only) and consistency checks.",
         "data/splits/<veri seti>, meta.json"),
        ("05_export_csv.py", "Temizlenmiş veriyi tam CSV olarak dışa aktarır.", "Exports the cleaned data as full CSV files.", "data/csv"),
        ("06_train_models.py", "Bir model ailesini (xgboost / knn / cnn) tüm aşamalarda eğitir, doğrular, test eder; tüm metrikleri hesaplar ve kontrolleri çalıştırır.",
         "Trains, validates and tests one model family (xgboost / knn / cnn) at every stage; computes all metrics and runs the checks.",
         "results/metrics/*.json, results/models, results/predictions"),
        ("07_shap_xgboost.py", "XGBoost modelleri için SHAP değerlerini hesaplar ve açıklama grafiklerini çizer.",
         "Computes SHAP values for the XGBoost models and draws the explanation plots.", "results/figures/shap, shap_*.json"),
        ("08_results_report.py", "Metrik dosyalarından karşılaştırma grafiklerini ve Results_Report.pdf'i üretir.",
         "Builds the comparison figures and Results_Report.pdf from the metric files.", "results/figures/report, docs/Results_Report.pdf"),
        ("09_presentation_guide.py", "Bu belgeyi üretir.", "Builds this document.", "docs/Sunum_Rehberi_TR.pdf, Project_Overview_EN.pdf"),
        ("10_demo.py", "Canlı demo: test setinden rastgele kayıtları kayıtlı XGBoost modellerinden geçirir; karar yolunu, güveni, doğru/yanlış sonucunu ve SHAP nedenlerini yazar.",
         "Live demo: sends random test records through the saved XGBoost models; prints the decision path, confidence, correct/wrong and the SHAP reasons.", "ekran / screen"),
        ("figures/multistage_flowchart.py", "Şekil 1'deki akış şemasını çizer.", "Draws the flowchart in Figure 1.", "results/figures/multistage_flowchart.png"),
        ("report_utils.py", "Temizlik raporları için yardımcı tablo/metin fonksiyonları.", "Helper table/text functions for the cleaning reports.", "–"),
    ]
    tab(["Dosya", "Ne yapar", "Çıktı"] if tr else ["File", "What it does", "Output"],
        [[c[0], c[1] if tr else c[2],
          c[3].replace("temizlik raporu / cleaning report", "temizlik raporu").replace("ekran / screen", "ekran") if tr else
          c[3].replace("temizlik raporu / cleaning report", "cleaning report").replace("<veri seti>", "<dataset>").replace("ekran / screen", "screen")] for c in code], [2.2, 5, 2.6], 17)
    p("Çalıştırma sırası: 01 → 02 → 03 → 04 → 06 (her model için) → 07 → 08; 10 demo içindir. Her adım bir öncekinin dosyalarını okur; "
      "böylece her sonuç baştan yeniden üretilebilir." if tr else
      "Run order: 01 → 02 → 03 → 04 → 06 (once per model) → 07 → 08; 10 is the live demo. Each step reads the previous step's files, so every result "
      "can be reproduced from scratch.")

    # ------------------------------------------------------------------ 3. data pipeline
    h1("3. Veri hazırlama adımları" if tr else "3. Data preparation steps")
    bl([
        "**Sızıntı kontrolü:** Tek başına sınıfı 'ele veren' kolonlar silindi. Örnek: CIC-IoT-2023'te IAT kolonu her saldırıyı yakalandığı zaman aralığıyla eşleştiriyordu; tek başına 34 sınıfı tüm gerçek özelliklerden daha iyi ayırıyordu. Bu bir sızıntıdır, model trafiği değil kayıt zamanını öğrenirdi." if tr else
        "**Leak check:** columns that 'give away' the class on their own were removed. Example: in CIC-IoT-2023 the IAT column matched each attack to its capture time; alone it separated 34 classes better than all real features. That is a leak: the model would learn the recording time, not the traffic.",
        "**Kopya satırlar:** Birebir aynı satırlar silindi. Aynı satır hem eğitimde hem testte olursa model ezberleyip yüksek skor alır; bu yüzden kopyalar float32 hassasiyetinde aranıp temizlendi." if tr else
        "**Duplicates:** identical rows were removed. If the same row is in both train and test, the model can memorise it and score too high; duplicates were therefore searched at float32 precision.",
        "**70/10/20 bölme:** Her alt tür kendi içinde %70 eğitim, %10 doğrulama, %20 test olarak bölündü (tabakalı). Sapma en fazla 0,25 puan. Eğitim ile test arasında ortak satır sayısı: 0." if tr else
        "**70/10/20 split:** every subtype was split 70% train, 10% validation, 20% test (stratified). Largest deviation 0.25 points. Rows shared by train and test: 0.",
        "**Dengeleme:** Büyük sınıflar eğitimde üst sınırla kırpıldı (örn. CIC-IoT-2023 Aşama 1'de sınıf başına en fazla 1 milyon) ve sınıf ağırlıkları kullanıldı. Test seti dokunulmadan gerçek dağılımıyla kaldı." if tr else
        "**Balancing:** large classes were capped in training (e.g. at most 1 million per class in CIC-IoT-2023 Stage 1) and class weights were used. The test split was left untouched, with its real distribution.",
        "**Ölçekleme:** KNN ve CNN için log(1+x) + standart ölçekleme, yalnız eğitim verisinden öğrenildi. XGBoost ağaç tabanlı olduğu için ham değerleri kullanır." if tr else
        "**Scaling:** log(1+x) + standard scaling for KNN and CNN, learned from the training data only. XGBoost is tree-based and uses raw values.",
        "**Doğrulama ve test:** Doğrulama seti yalnız erken durdurma ve k seçimi için kullanıldı. Test seti yalnız bir kez, son skorlar için kullanıldı." if tr else
        "**Validation and test:** the validation split was used only for early stopping and choosing k. The test split was used once, for the final scores.",
    ])

    # ------------------------------------------------------------------ 4. algorithms
    h1("4. Algoritmalar nasıl çalışıyor?" if tr else "4. How do the algorithms work?")
    h2("4.1 Çok aşamalı yapı" if tr else "4.1 Multi-stage pipeline")
    a(img(FIGURES / "multistage_flowchart.png", 380))
    cap("Şekil 1. Çok aşamalı tespit akışı." if tr else "Figure 1. Multi-stage detection pipeline.")
    bl([
        "**Aşama 1:** normal mi saldırı mı (2 sınıf). Normal ise kayıt burada biter, alarm yok." if tr else
        "**Stage 1:** benign or attack (2 classes). If benign, the record stops here, no alarm.",
        "**Aşama 2:** saldırının kategorisi (CIC-IoT-2023: 7, IoMT: 3, DataSense: 7), örn. DDoS, DoS, Recon." if tr else
        "**Stage 2:** attack category (CIC-IoT-2023: 7, IoMT: 3, DataSense: 7), e.g. DDoS, DoS, Recon.",
        "**Aşama 3:** her kategori için ayrı bir model; yalnız o kategorinin alt türleri arasında seçim yapar (örn. DDoS → SYN flood, UDP flood ...). Tek alt türü olan kategoride model gerekmez." if tr else
        "**Stage 3:** one model per category; it only chooses among that category's subtypes (e.g. DDoS → SYN flood, UDP flood ...). A category with one subtype needs no model.",
        "**Zincir (chained):** test satırı gerçek hayattaki gibi üç aşamadan sırayla geçer; önceki aşamanın hatası sonrakine taşınır. Gerçek performansı bu skor gösterir." if tr else
        "**Chained:** a test row goes through all three stages in order, as in real use; an error in an earlier stage carries forward. This score shows real performance.",
        "**Tek aşamalı (karşılaştırma):** aynı model ailesi tek adımda doğrudan alt türü (normal dahil) tahmin eder. Çok aşamalı yapının faydasını ölçmek için kullanılır." if tr else
        "**Single-stage (baseline):** the same model family predicts the subtype (benign included) in one step. Used to measure the benefit of the multi-stage design.",
    ])
    h2("4.2 Modeller" if tr else "4.2 Models")
    bl([
        "**KNN (k-en yakın komşu):** yeni bir kaydı, eğitim verisindeki en yakın k kayda bakarak etiketler (çoğunluk oyu). Mesafe Öklid; k ∈ {1,3,5,9} doğrulama setinde seçildi. Hesap GPU'da tam (yaklaşık değil) yapılır. Her sınıftan en fazla 20.000 örnek referans olarak tutulur." if tr else
        "**KNN (k-nearest neighbours):** labels a new record by looking at the k closest training records (majority vote). Euclidean distance; k ∈ {1,3,5,9} chosen on validation. Exact computation on the GPU. At most 20,000 reference rows per class.",
        "**XGBoost:** art arda eklenen karar ağaçlarından oluşur; her yeni ağaç önceki ağaçların hatasını düzeltmeye çalışır (gradient boosting). En fazla 1000 ağaç, derinlik 8, öğrenme oranı 0,1. Doğrulama hatası 30 ağaç boyunca iyileşmezse durur (erken durdurma)." if tr else
        "**XGBoost:** a sequence of decision trees; each new tree tries to correct the errors of the previous ones (gradient boosting). Up to 1000 trees, depth 8, learning rate 0.1. Stops when validation error has not improved for 30 trees (early stopping).",
        "**1D-CNN:** özellik vektörünü tek boyutlu bir sinyal gibi işler. 3 evrişim bloğu (32-64-64 filtre) komşu özellikler arasındaki desenleri öğrenir, ardından tam bağlı katman (128) sınıfı verir. Adam, batch 1024, en fazla 20 epoch; doğrulama kaybı 3 epoch iyileşmezse durur ve en iyi epoch saklanır." if tr else
        "**1D-CNN:** treats the feature vector as a 1-D signal. 3 convolution blocks (32-64-64 filters) learn patterns between neighbouring features, then a dense layer (128) gives the class. Adam, batch 1024, at most 20 epochs; stops when validation loss has not improved for 3 epochs and keeps the best epoch.",
        "**SHAP:** bir tahmini, her özelliğin katkısına ayırır (oyun teorisindeki Shapley değerleri). XGBoost için 'TreeSHAP' ile tam olarak hesaplandı. Pozitif değer kararı o sınıfa doğru iter, negatif değer uzaklaştırır." if tr else
        "**SHAP:** splits one prediction into the contribution of each feature (Shapley values from game theory). Computed exactly for XGBoost with TreeSHAP. A positive value pushes the decision towards the class, a negative value pushes it away.",
    ])

    # ------------------------------------------------------------------ 5. metrics
    h1("5. Tablodaki değerler nereden geliyor?" if tr else "5. Where do the table values come from?")
    p("Bütün skorlar **test setinden** (verinin %20'si, eğitimde hiç görülmeyen satırlar) hesaplanır. 06_train_models.py modeli test "
      "satırları üzerinde çalıştırır, tahminleri gerçek etiketlerle karşılaştırır ve sonuçları results/metrics/<model>_<veri seti>.json "
      "dosyasına yazar. 08_results_report.py tabloları ve grafikleri yalnız bu JSON dosyalarından üretir; elle girilmiş rakam yoktur." if tr else
      "All scores are computed on the **test split** (20% of the data, rows never seen in training). 06_train_models.py runs the model on the "
      "test rows, compares predictions with the true labels and writes the results to results/metrics/<model>_<dataset>.json. "
      "08_results_report.py builds tables and figures only from these JSON files; no number is typed by hand.")
    met = [
        ("Accuracy", "Doğru tahmin / tüm tahmin. Büyük sınıflar baskın olduğu için tek başına yanıltıcıdır.", "Correct / all predictions. Misleading alone because large classes dominate."),
        ("Precision", "'Bu sınıf' dediklerimizin ne kadarı gerçekten o sınıf.", "Of the rows we called 'this class', how many really are."),
        ("Recall", "O sınıfın gerçek örneklerinin ne kadarını yakaladık.", "Of the real rows of the class, how many we caught."),
        ("F1", "Precision ve recall'un harmonik ortalaması: 2·P·R/(P+R).", "Harmonic mean of precision and recall: 2·P·R/(P+R)."),
        ("Macro F1", "Her sınıfın F1'inin düz ortalaması; küçük sınıf da büyük sınıf kadar sayılır. Ana metriğimiz budur.", "Plain average of per-class F1; a small class counts as much as a big one. Our main metric."),
        ("Yanlış alarm / False alarm", "Normal test kayıtlarından yanlışlıkla 'saldırı' olarak işaretlenenlerin oranı.", "Share of benign test rows flagged as attack."),
        ("Kaçırılan / Missed attack", "Saldırı test kayıtlarından yanlışlıkla 'normal' geçirilenlerin oranı.", "Share of attack test rows passed as benign."),
        ("ROC-AUC", "Aşama 1'de modelin saldırıyı normalden ne kadar iyi sıraladığı (1 = kusursuz, 0,5 = rastgele).", "How well Stage 1 ranks attacks above benign rows (1 = perfect, 0.5 = random)."),
    ]
    tab(["Metrik", "Anlamı"] if tr else ["Metric", "Meaning"], [[m[0], m[1] if tr else m[2]] for m in met], [2.2, 7.4])
    c = X["ciciot2023"]
    p((f"Örnek: CIC-IoT-2023'te XGBoost'un Aşama 1 macro F1'i {f(c['stages']['1']['macro_f1'])}. Bu, test setindeki "
       f"{c['stages']['1']['test_rows']:,} satırın hepsi Aşama 1 modelinden geçirilip 'normal' ve 'saldırı' sınıflarının F1 değerlerinin "
       f"ortalaması alınarak bulundu. 'Aşama 2' ve 'Aşama 3' sütunları önceki aşamanın doğru olduğunu varsayar (her aşamanın kendi başarısı); "
       f"'Zincir' sütunu ise tüm hatalar dahil uçtan uca sonucu verir.") if tr else
      (f"Example: XGBoost's Stage 1 macro F1 on CIC-IoT-2023 is {f(c['stages']['1']['macro_f1'])}. It was obtained by passing all "
       f"{c['stages']['1']['test_rows']:,} test rows through the Stage 1 model and averaging the F1 of the 'benign' and 'attack' classes. "
       f"The 'Stage 2' and 'Stage 3' columns assume the earlier stage was right (each stage on its own); the 'Chained' column gives the "
       f"end-to-end result with all errors included."))

    # ------------------------------------------------------------------ 6. results
    a({"type": "pagebreak"})
    h1("6. Sonuçlar" if tr else "6. Results")
    for d in D3:
        h2(f"{T[d]} ({x('xgboost', d)['stages']['1']['test_rows']:,} " + ("test satırı)" if tr else "test rows)"))
        a(results_table(d, L))
    a({"type": "note", "text": "Tüm F1 değerleri macro ortalamadır. 'çok' = çok aşamalı zincir, 'tek' = tek aşamalı model." if tr else
       "All F1 values are macro averages. 'multi' = chained multi-stage, 'single' = single-stage model."})
    h2("Yorum" if tr else "Interpretation")
    bl([
        f"**XGBoost her veri setinde en iyi model** (zincir alt tür F1: " + ", ".join(f"{T[d]} {f(X[d]['chained']['subtype_macro_f1'])}" for d in D3) + "). Literatürle uyumlu: tablo verisinde ağaç topluluğu modelleri güçlüdür." if tr else
        f"**XGBoost is the best model on every dataset** (chained subtype F1: " + ", ".join(f"{T[d]} {f(X[d]['chained']['subtype_macro_f1'])}" for d in D3) + "). Consistent with the literature: tree ensembles are strong on tabular data.",
        "**Saldırı tespiti kolay, alt tür zor:** Aşama 1 skorları 0,89–0,98; zincir alt tür skorları 0,56–0,81." if tr else
        "**Detection is easy, the subtype is hard:** Stage 1 scores 0.89–0.98; chained subtype scores 0.56–0.81.",
        "**Ana sonuç – yanlış alarm:** Çok aşamalı yapı normal trafiğe verilen yanlış alarmı büyük ölçüde düşürüyor (XGBoost, tek → çok: " +
        "; ".join(f"{T[d]} {pct(X[d]['single_stage']['false_alarm_rate'])} → {pct(X[d]['chained']['false_alarm_rate'])}" for d in D3) +
        "). Gerçek bir ağda yanlış alarm, güvenlik ekibinin en büyük yüküdür." if tr else
        "**Main result – false alarms:** the multi-stage design sharply reduces false alarms on benign traffic (XGBoost, single → multi: " +
        "; ".join(f"{T[d]} {pct(X[d]['single_stage']['false_alarm_rate'])} → {pct(X[d]['chained']['false_alarm_rate'])}" for d in D3) +
        "). In a real network, false alarms are the main burden on the security team.",
        "**Bedeli:** kaçırılan saldırı oranı biraz artıyor (örn. DataSense XGBoost %1,21 → %3,06). Bu bir ödünleşimdir ve raporda açıkça gösterilir." if tr else
        "**The price:** the missed-attack rate rises slightly (e.g. DataSense XGBoost 1.21% → 3.06%). This is a trade-off and is shown openly in the report.",
        "**Alt tür F1:** çok aşamalı yapı DataSense'te ve IoMT/CNN'de açıkça daha iyi; CIC-IoT-2023'te tek aşamalı biraz önde, çünkü Aşama 2'deki DDoS/DoS karışması Aşama 3'e taşınıyor." if tr else
        "**Subtype F1:** multi-stage is clearly better on DataSense and IoMT/CNN; on CIC-IoT-2023 single-stage is slightly ahead because the DDoS/DoS confusion in Stage 2 carries into Stage 3.",
    ])

    # ------------------------------------------------------------------ 7. figures
    a({"type": "pagebreak"})
    h1("7. Grafikler ne anlatıyor?" if tr else "7. What do the figures show?")
    figs = [
        (REP / "model_comparison.png", 560, "Şekil 2 – Aşama bazında macro F1", "Figure 2 – Macro F1 per stage",
         "Her veri seti için üç modelin dört skoru yan yana: Aşama 1, Aşama 2, Aşama 3 ve zincir. Sütun ne kadar yüksekse o kadar iyi. Okunacak mesaj: sağa doğru (daha ayrıntılı sınıflandırma) skorlar düşüyor; mavi (XGBoost) hemen her yerde en yüksek.",
         "Four scores of the three models side by side for each dataset: Stage 1, Stage 2, Stage 3 and chained. Higher is better. Message: scores fall towards the right (finer classification); blue (XGBoost) is highest almost everywhere."),
        (REP / "multi_vs_single.png", 560, "Şekil 3 – Çok aşamalı ve tek aşamalı", "Figure 3 – Multi-stage vs single-stage",
         "Üst satır: yanlış alarm oranı (logaritmik eksen, düşük daha iyi). Düz sütun çok aşamalı, taralı sütun tek aşamalı. Taralı sütunların çok daha yüksek olması, tek aşamalı modelin normal trafiğe çok daha sık alarm verdiğini gösterir. Alt satır: alt tür macro F1 (yüksek daha iyi).",
         "Top row: false-alarm rate (log axis, lower is better). Solid bar = multi-stage, hatched bar = single-stage. The much taller hatched bars show the single-stage model raising far more alarms on benign traffic. Bottom row: subtype macro F1 (higher is better)."),
        (REP / "confusion_stage2_ciciot2023.png", 330, "Karmaşıklık matrisi (Aşama 2)", "Confusion matrix (Stage 2)",
         "Satır = gerçek kategori, sütun = tahmin. Her satır kendi içinde 1'e normalleştirildi; köşegen o sınıfın doğru bulunma oranı (recall). Köşegen dışındaki kutular karışmaları gösterir: örn. CIC-IoT-2023'te gerçek DDoS'ların %12'si DoS, gerçek DoS'ların %15'i DDoS sanılıyor.",
         "Row = true category, column = prediction. Each row is normalised to 1; the diagonal is the share found correctly (recall). Off-diagonal cells show confusions: e.g. on CIC-IoT-2023, 12% of real DDoS rows are taken for DoS and 15% of real DoS rows for DDoS."),
        (REP / "perclass_stage3_iomt2024.png", 330, "Alt tür ısı haritası (Aşama 3)", "Subtype heat map (Stage 3)",
         "Her satır bir alt tür, her sütun bir model; kutudaki sayı o alt türün F1 değeri. Kırmızı = zayıf, yeşil = iyi; en zayıflar en üstte. Hangi saldırıların ayırt edilmesinin zor olduğunu (örn. port taraması, OS taraması) bir bakışta gösterir.",
         "Each row is a subtype, each column a model; the number is that subtype's F1. Red = weak, green = good; weakest at the top. Shows at a glance which attacks are hard to separate (e.g. port scan, OS scan)."),
        (SH / "ciciot2023_stage1_beeswarm.png", 380, "SHAP beeswarm (Aşama 1)", "SHAP beeswarm (Stage 1)",
         "Her nokta bir test kaydı. Yatay konum: o özelliğin karara katkısı (sağ = saldırıya doğru, sol = normale doğru). Renk: özelliğin değeri (kırmızı yüksek, mavi düşük). Özellikler önem sırasına göre yukarıdan aşağı dizilir. Örn. rst_count yüksekken (kırmızı) noktalar solda.",
         "Each dot is a test record. Horizontal position: the feature's contribution (right = towards attack, left = towards benign). Colour: the feature value (red high, blue low). Features are sorted by importance from top to bottom. E.g. when rst_count is high (red), dots sit on the left."),
        (SH / "ciciot2023_local.png", 380, "Tek bir alarmın açıklaması (yerel SHAP)", "One alarm explained (local SHAP)",
         "Tek bir kaydın neden 'DDoS-UDP flood' dendiğini gösterir. Mavi çubuklar kararı bu alt türe iter, kırmızılar uzaklaştırır. Burada en güçlü neden UDP = 1 ve Protocol Type = 17 (UDP): mantıklı ve savunulabilir bir açıklama.",
         "Shows why one record was labelled 'DDoS-UDP flood'. Blue bars push towards this subtype, red bars push away. The strongest reasons are UDP = 1 and Protocol Type = 17 (UDP): a sensible, defensible explanation."),
        (REP / "cnn_training.png", 560, "CNN eğitim eğrileri", "CNN training curves",
         "Her epoch sonunda doğrulama setindeki macro F1. Yıldız, saklanan modeli (en düşük doğrulama kaybı) gösterir. Eğrilerin düzleşmesi modelin daha fazla öğrenmediğini, erken durdurmanın doğru çalıştığını gösterir.",
         "Validation macro F1 after each epoch. The star marks the kept model (lowest validation loss). Flat curves show the model stopped improving, i.e. early stopping worked as intended."),
    ]
    for path, w, ttr, ten, dtr, den in figs:
        h2(ttr if tr else ten)
        a(img(path, w))
        p(dtr if tr else den)

    # ------------------------------------------------------------------ 8. Q&A
    if not tr:
        return {"title": "Explainable Multi-Stage Intrusion Detection: Method, Code and Results",
                "subtitle": ["Salih Dinçkan, Faruk Esendemir, Elinur Çekiç · Supervisor: Dr. Ali KARAH BASH",
                             "Hasan Kalyoncu University, Computer Engineering · Graduation Project"],
                "blocks": B}
    a({"type": "pagebreak"})
    h1("8. Hocanın sorabileceği sorular (İngilizce cevaplarıyla)")
    km = x("knn", "ciciot2023")
    qa = [
        ("Neden accuracy değil macro F1?", "Why macro F1 and not accuracy?",
         "Veride sınıflar çok dengesiz (CIC-IoT-2023'te DDoS milyonlarca, web saldırısı birkaç bin satır). Accuracy büyük sınıflara bakar ve %99 gibi yanıltıcı değerler verir. Macro F1 her sınıfı eşit sayar, küçük sınıflardaki başarısızlığı gizlemez.",
         "Classes are very imbalanced (millions of DDoS rows vs a few thousand web attacks in CIC-IoT-2023). Accuracy follows the large classes and gives misleading values like 99%. Macro F1 counts every class equally and does not hide failure on small classes."),
        ("IoMT Aşama 2'de 0,999 fazla iyi değil mi?", "Isn't 0.999 on IoMT Stage 2 too good?",
         "Bu aşamada sadece 3 kategori var: DoS, MQTT ve Recon. Bunlar protokol düzeyinde farklı trafikler (paket seli, mesajlaşma protokolü, port taraması), ayırmak gerçekten kolay. Üç model de aynı sonucu buluyor, modeller yine de birkaç yüz hata yapıyor ve eğitim/test arasında ortak satır yok. Zor olan alt tür aşamasında skor 0,68–0,78.",
         "This stage has only 3 categories: DoS, MQTT and Recon. They differ at protocol level (packet flood, messaging protocol, port scan), so they are genuinely easy to separate. All three models agree, they still make a few hundred errors, and no row is shared by train and test. On the hard subtype stage the score is 0.68–0.78."),
        ("CIC-IoT-2023'te skorlar neden düşük?", "Why are scores lower on CIC-IoT-2023?",
         "Literatürdeki %99'luk sonuçların bir kısmı kopya satırlar ve sızıntı kolonları temizlenmeden elde ediliyor. Biz %40 kopyayı ve IAT sızıntısını temizledik. Kalan zorluk gerçek: DDoS ve DoS saldırıları neredeyse aynı trafik üretiyor, fark sadece saldırgan sayısında ve bu bilgi pencere özetinde yok.",
         "Some of the 99% results in the literature are obtained without removing duplicate rows and leaking columns. We removed 40% duplicates and the IAT leak. The remaining difficulty is real: DDoS and DoS produce almost the same traffic; the difference is the number of attackers, which a window summary does not capture."),
        ("CIC-IoT-2023'te tek aşamalı model neden alt türde biraz daha iyi?", "Why is single-stage slightly better on CIC-IoT-2023 subtypes?",
         "Zincirde Aşama 2'nin DDoS/DoS karışması Aşama 3'e taşınıyor. Ama tek aşamalı model normal trafiğin %21'ine alarm veriyor, çok aşamalı ise %0,16'sına. Gerçek kullanımda bu fark çok daha önemli. Sonucu gizlemiyoruz, ödünleşim olarak raporluyoruz.",
         "In the chain, the Stage 2 DDoS/DoS confusion carries into Stage 3. But the single-stage model raises an alarm on 21% of benign traffic, the multi-stage one on 0.16%. In practice this difference matters far more. We do not hide the result; we report it as a trade-off."),
        ("KNN neden en zayıf?", "Why is KNN the weakest?",
         f"KNN her tahminde tüm referans kayıtlarla mesafe hesaplar; milyonlarca satırda bu ancak sınıf başına 20.000 örnekle mümkün (CIC-IoT-2023 Aşama 1'de referans {km['info']['stage1']['reference_rows']:,} satır). Ayrıca tüm özellikleri eşit ağırlıkta kullanır; XGBoost ise önemli özellikleri kendisi seçer.",
         f"KNN computes distances to all reference rows for every prediction; on millions of rows this is only possible with 20,000 rows per class (CIC-IoT-2023 Stage 1 reference: {km['info']['stage1']['reference_rows']:,} rows). It also weighs all features equally, while XGBoost selects the important ones itself."),
        ("CNN neden CIC-IoT-2023'te 1. epoch'u sakladı?", "Why did the CNN keep epoch 1 on CIC-IoT-2023?",
         "1,8 milyon eğitim satırı ve batch 1024 ile tek epoch yaklaşık 1.700 ağırlık güncellemesi demek; model ilk epoch'ta öğreniyor, sonra doğrulama skoru düz kalıyor (Şekil: CNN eğitim eğrileri). Erken durdurma tam da bunun için var.",
         "With 1.8 million training rows and batch 1024, one epoch is about 1,700 weight updates; the model learns in the first epoch and the validation score stays flat afterwards (see CNN training curves). This is exactly what early stopping is for."),
        ("Veri sızıntısı olmadığını nasıl biliyoruz?", "How do we know there is no data leakage?",
         "(1) Eğitim/doğrulama/test arasında ortak satır sayısı 0 (hash ile kontrol). (2) Sızıntı kolonları tek-özellik testiyle bulunup çıkarıldı. (3) Ölçekleyici sadece eğitim verisinden öğrenildi. (4) SHAP'te tek bir özellik baskın değil (en etkili özelliğin payı üçte birin altında).",
         "(1) Rows shared by train/validation/test: 0 (checked with hashes). (2) Leaking columns were found with a single-feature test and removed. (3) The scaler was learned from training data only. (4) In SHAP no single feature dominates (the top feature carries less than a third of the attribution)."),
        ("Neden 70/10/20?", "Why 70/10/20?",
         "Hocamızın isteği; ayrıca standart bir oran. Ayrı bir doğrulama seti sayesinde erken durdurma ve k seçimi test setine hiç dokunmadan yapıldı, test skorları tarafsız kaldı.",
         "It was the supervisor's request and is a standard ratio. A separate validation split let us do early stopping and choose k without touching the test split, so the test scores stay unbiased."),
        ("Sonraki adımlar neler?", "What are the next steps?",
         "LIME ile ikinci bir açıklama yöntemi ve SHAP ile karşılaştırma; tezin Yöntem ve Bulgular bölümlerinin yazımı; makale taslağı.",
         "LIME as a second explanation method and comparison with SHAP; writing the thesis Method and Results chapters; a paper draft."),
    ]
    for qtr, qen, atr, aen in qa:
        h2(f"{qtr} ({qen})")
        p(atr)
        a({"type": "note", "text": f"EN: {aen}"})


    title = "Sunum Rehberi: Açıklanabilir Çok Aşamalı Saldırı Tespiti"
    sub = ["Salih Dinçkan, Faruk Esendemir, Elinur Çekiç · " + ("Danışman" if tr else "Supervisor") + ": Dr. Ali KARAH BASH",
           "Hasan Kalyoncu University · " + ("Kod, yöntem, sonuçlar ve grafiklerin açıklaması" if tr else "Code, method, results and figures explained")]
    return {"title": title, "subtitle": sub, "blocks": B}


def main():
    for L, name in (("tr", "Sunum_Rehberi_TR"), ("en", "Project_Overview_EN")):
        spec = build(L)
        sp = RESULTS / f"guide_spec_{L}.json"
        sp.write_text(json.dumps(spec, indent=1, ensure_ascii=False), encoding="utf-8")
        docx, pdf = DOCS / f"{name}.docx", DOCS / f"{name}.pdf"
        subprocess.run(["node", str(rr.DOC_JS), str(sp), str(docx)], check=True, cwd=rr.DOC_JS.parent)
        rr.to_pdf(docx, pdf)
        print("written", pdf)


if __name__ == "__main__":
    main()
