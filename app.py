"""
ClinicalNarrator Pro — AI Medical Documentation Assistant
Converts raw physician notes into structured SOAP notes with ICD-10 codes,
drug interaction checks, and missing-field flags.

No API key required — all processing is rule-based and runs locally.
"""

import streamlit as st
import json
import re
from datetime import datetime
from rapidfuzz import fuzz, process as rfprocess

# ─────────────────────────────────────────────────────────
# Page config
# ─────────────────────────────────────────────────────────
st.set_page_config(
    page_title="ClinicalNarrator Pro",
    page_icon="🩺",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ─────────────────────────────────────────────────────────
# Custom CSS
# ─────────────────────────────────────────────────────────
st.markdown("""
<style>
    .main-header { font-size: 2.4rem; font-weight: 800; color: #0d47a1; margin-bottom: 0; }
    .sub-header   { font-size: 1.1rem; color: #546e7a; margin-top: 0; }
    .soap-section { background: #f5f7fa; border-left: 5px solid #1976d2;
                    padding: 1rem 1.2rem; border-radius: 8px; margin-bottom: 1rem; }
    .flag-box     { background: #fff3e0; border-left: 5px solid #ff9800;
                    padding: 0.8rem 1rem; border-radius: 8px; margin-bottom: 0.6rem; }
    .icd-card     { background: #e8f5e9; border-left: 5px solid #43a047;
                    padding: 0.8rem 1rem; border-radius: 8px; margin-bottom: 0.6rem; }
    .drug-card    { background: #fce4ec; border-left: 5px solid #e53935;
                    padding: 0.8rem 1rem; border-radius: 8px; margin-bottom: 0.6rem; }
    .json-block   { background: #263238; color: #aed581; padding: 1rem;
                    border-radius: 8px; font-family: monospace; overflow-x: auto; }
</style>
""", unsafe_allow_html=True)

# ─────────────────────────────────────────────────────────
# ICD-10 Knowledge Base (common codes — expandable)
# ─────────────────────────────────────────────────────────
ICD10_DATABASE = {
    # Cardiovascular
    "hypertension":       ("I10",   "Essential (primary) hypertension"),
    "htn":                ("I10",   "Essential (primary) hypertension"),
    "high blood pressure":("I10",   "Essential (primary) hypertension"),
    "chest pain":         ("R07.9", "Chest pain, unspecified"),
    "angina":             ("I20.9", "Angina pectoris, unspecified"),
    "heart failure":      ("I50.9", "Heart failure, unspecified"),
    "chf":                ("I50.9", "Heart failure, unspecified"),
    "atrial fibrillation":("I48.91","Unspecified atrial fibrillation"),
    "afib":               ("I48.91","Unspecified atrial fibrillation"),
    "myocardial infarction":("I21.9","Acute myocardial infarction, unspecified"),
    "mi":                 ("I21.9", "Acute myocardial infarction, unspecified"),
    "coronary artery disease":("I25.10","Atherosclerotic heart disease of native coronary artery"),
    "cad":                ("I25.10","Atherosclerotic heart disease of native coronary artery"),

    # Endocrine / Metabolic
    "diabetes":           ("E11.9", "Type 2 diabetes mellitus without complications"),
    "dm":                 ("E11.9", "Type 2 diabetes mellitus without complications"),
    "type 2 diabetes":    ("E11.9", "Type 2 diabetes mellitus without complications"),
    "type 1 diabetes":    ("E10.9", "Type 1 diabetes mellitus without complications"),
    "hypothyroidism":     ("E03.9", "Hypothyroidism, unspecified"),
    "hyperthyroidism":    ("E05.90","Thyrotoxicosis, unspecified"),
    "hyperlipidemia":     ("E78.5", "Hyperlipidemia, unspecified"),
    "high cholesterol":   ("E78.5", "Hyperlipidemia, unspecified"),
    "obesity":            ("E66.9", "Obesity, unspecified"),
    "gout":               ("M10.9", "Gout, unspecified"),

    # Respiratory
    "asthma":             ("J45.909","Unspecified asthma, uncomplicated"),
    "copd":               ("J44.9", "Chronic obstructive pulmonary disease, unspecified"),
    "pneumonia":          ("J18.9", "Pneumonia, unspecified organism"),
    "bronchitis":         ("J20.9", "Acute bronchitis, unspecified"),
    "upper respiratory infection":("J06.9","Acute upper respiratory infection, unspecified"),
    "uri":                ("J06.9", "Acute upper respiratory infection, unspecified"),
    "cough":              ("R05.9", "Cough, unspecified"),
    "shortness of breath":("R06.02","Shortness of breath"),
    "sob":                ("R06.02","Shortness of breath"),
    "dyspnea":            ("R06.00","Dyspnea, unspecified"),

    # Gastrointestinal
    "gerd":               ("K21.9", "Gastro-esophageal reflux disease without esophagitis"),
    "acid reflux":        ("K21.9", "Gastro-esophageal reflux disease without esophagitis"),
    "nausea":             ("R11.0", "Nausea"),
    "vomiting":           ("R11.10","Vomiting, unspecified"),
    "diarrhea":           ("R19.7", "Diarrhea, unspecified"),
    "constipation":       ("K59.00","Constipation, unspecified"),
    "abdominal pain":     ("R10.9", "Unspecified abdominal pain"),
    "hepatitis":          ("B19.9", "Unspecified viral hepatitis"),
    "gastritis":          ("K29.70","Gastritis, unspecified"),
    "peptic ulcer":       ("K27.9", "Peptic ulcer, unspecified"),

    # Musculoskeletal
    "back pain":          ("M54.9", "Dorsalgia, unspecified"),
    "low back pain":      ("M54.50","Low back pain, unspecified"),
    "lbp":                ("M54.50","Low back pain, unspecified"),
    "knee pain":          ("M25.569","Pain in unspecified knee"),
    "shoulder pain":      ("M25.519","Pain in unspecified shoulder"),
    "osteoarthritis":     ("M19.90","Unspecified osteoarthritis, unspecified site"),
    "oa":                 ("M19.90","Unspecified osteoarthritis, unspecified site"),
    "rheumatoid arthritis":("M06.9","Rheumatoid arthritis, unspecified"),
    "ra":                 ("M06.9", "Rheumatoid arthritis, unspecified"),
    "neck pain":          ("M54.2", "Cervicalgia"),
    "joint pain":         ("M25.50","Pain in unspecified joint"),
    "fracture":           ("S92.90","Unspecified fracture of unspecified foot"),
    "sprain":             ("S93.401","Sprain of unspecified ligament of unspecified ankle"),

    # Neurological / Psychiatric
    "headache":           ("R51.9", "Headache, unspecified"),
    "migraine":           ("G43.909","Migraine, unspecified, not intractable"),
    "depression":         ("F32.9", "Major depressive disorder, single episode, unspecified"),
    "anxiety":            ("F41.9", "Anxiety disorder, unspecified"),
    "insomnia":           ("G47.00","Insomnia, unspecified"),
    "dizziness":          ("R42",   "Dizziness and giddiness"),
    "seizure":            ("R56.9", "Unspecified convulsions"),
    "epilepsy":           ("G40.909","Epilepsy, unspecified"),
    "stroke":             ("I63.9", "Cerebral infarction, unspecified"),
    "dementia":           ("F03.90","Unspecified dementia"),
    "adhd":               ("F90.9", "Attention-deficit hyperactivity disorder, unspecified"),

    # Genitourinary
    "uti":                ("N39.0", "Urinary tract infection, site not specified"),
    "urinary tract infection":("N39.0","Urinary tract infection, site not specified"),
    "kidney stones":      ("N20.0", "Calculus of kidney"),
    "chronic kidney disease":("N18.9","Chronic kidney disease, unspecified"),
    "ckd":                ("N18.9", "Chronic kidney disease, unspecified"),
    "prostate":           ("N40.0", "Benign prostatic hyperplasia without lower urinary tract symptoms"),
    "bph":                ("N40.0", "Benign prostatic hyperplasia without lower urinary tract symptoms"),

    # Dermatology
    "rash":               ("R21.9", "Rash, unspecified"),
    "eczema":             ("L30.9", "Dermatitis, unspecified"),
    "dermatitis":         ("L30.9", "Dermatitis, unspecified"),
    "psoriasis":          ("L40.9", "Psoriasis, unspecified"),
    "acne":               ("L70.0", "Acne vulgaris"),
    "cellulitis":         ("L03.90","Cellulitis, unspecified"),

    # General / Symptoms
    "fever":              ("R50.9", "Fever, unspecified"),
    "fatigue":            ("R53.83","Other fatigue"),
    "weakness":           ("R53.1", "Weakness"),
    "weight loss":        ("R63.4", "Abnormal weight loss"),
    "weight gain":        ("R63.5", "Abnormal weight gain"),
    "allergy":            ("T78.40","Allergy, unspecified"),
    "allergic reaction":  ("T78.40","Allergy, unspecified"),
    "pain":               ("R52",   "Pain, unspecified"),
    "edema":              ("R60.9", "Edema, unspecified"),
    "swelling":           ("R60.9", "Edema, unspecified"),
    "bleeding":           ("R58",   "Hemorrhage, not elsewhere classified"),
    "anemia":             ("D64.9", "Anemia, unspecified"),
    "infection":          ("B99.9", "Infectious disease, unspecified"),

    # Preventive / Admin
    "wellness visit":     ("Z00.00","Encounter for general adult medical examination"),
    "annual physical":    ("Z00.00","Encounter for general adult medical examination"),
    "follow-up":          ("Z09",   "Encounter for follow-up examination"),
    "immunization":       ("Z23",   "Encounter for immunization"),
    "vaccination":        ("Z23",   "Encounter for immunization"),
    "pregnancy":          ("Z33.1", "Pregnant state, incidental"),
}

# ─────────────────────────────────────────────────────────
# Drug Interaction Database (common pairs)
# ─────────────────────────────────────────────────────────
DRUG_INTERACTIONS = {
    frozenset({"warfarin", "aspirin"}):        ("HIGH", "Increased bleeding risk. Consider GI protection and monitor INR closely."),
    frozenset({"warfarin", "ibuprofen"}):      ("HIGH", "NSAIDs increase anticoagulant effect and bleeding risk."),
    frozenset({"warfarin", "naproxen"}):       ("HIGH", "NSAIDs increase anticoagulant effect and bleeding risk."),
    frozenset({"metformin", "contrast dye"}):  ("MODERATE", "Risk of lactic acidosis. Hold metformin 48h before/after contrast."),
    frozenset({"lisinopril", "potassium"}):    ("MODERATE", "Risk of hyperkalemia. Monitor serum potassium levels."),
    frozenset({"lisinopril", "spironolactone"}):("MODERATE","Risk of hyperkalemia. Monitor serum potassium closely."),
    frozenset({"simvastatin", "amiodarone"}):  ("HIGH", "Increased risk of rhabdomyolysis. Max simvastatin dose 20mg."),
    frozenset({"simvastatin", "clarithromycin"}):("HIGH","Contraindicated — risk of rhabdomyolysis."),
    frozenset({"metoprolol", "verapamil"}):    ("HIGH", "Risk of severe bradycardia and heart block."),
    frozenset({"metoprolol", "diltiazem"}):    ("HIGH", "Risk of severe bradycardia and heart block."),
    frozenset({"digoxin", "amiodarone"}):      ("HIGH", "Amiodarone increases digoxin levels — reduce digoxin dose 50%."),
    frozenset({"ssri", "tramadol"}):           ("HIGH", "Risk of serotonin syndrome."),
    frozenset({"sertraline", "tramadol"}):     ("HIGH", "Risk of serotonin syndrome."),
    frozenset({"fluoxetine", "tramadol"}):     ("HIGH", "Risk of serotonin syndrome."),
    frozenset({"ssri", "maoi"}):               ("HIGH", "Contraindicated — risk of serotonin syndrome."),
    frozenset({"lithium", "ibuprofen"}):       ("MODERATE", "NSAIDs increase lithium levels — risk of toxicity."),
    frozenset({"lithium", "naproxen"}):        ("MODERATE", "NSAIDs increase lithium levels — risk of toxicity."),
    frozenset({"methotrexate", "ibuprofen"}):  ("HIGH", "NSAIDs reduce methotrexate clearance — risk of toxicity."),
    frozenset({"clopidogrel", "omeprazole"}):  ("MODERATE", "Omeprazole may reduce clopidogrel antiplatelet effect."),
    frozenset({"metformin", "alcohol"}):       ("MODERATE", "Increased risk of lactic acidosis and hypoglycemia."),
    frozenset({"insulin", "alcohol"}):         ("MODERATE", "Alcohol may cause hypoglycemia or hyperglycemia."),
    frozenset({"ciprofloxacin", "theophylline"}):("HIGH","Ciprofloxacin inhibits theophylline metabolism — toxicity risk."),
    frozenset({"amlodipine", "simvastatin"}):  ("MODERATE", "Increased statin exposure — max simvastatin 20mg."),
    frozenset({"prednisone", "ibuprofen"}):    ("MODERATE", "Increased risk of GI bleeding and ulceration."),
    frozenset({"prednisone", "nsaids"}):       ("MODERATE", "Increased risk of GI bleeding and ulceration."),
    frozenset({"acetaminophen", "alcohol"}):   ("MODERATE", "Increased risk of hepatotoxicity."),
    frozenset({"levothyroxine", "calcium"}):   ("LOW", "Calcium reduces levothyroxine absorption — separate by 4 hours."),
    frozenset({"levothyroxine", "iron"}):      ("LOW", "Iron reduces levothyroxine absorption — separate by 4 hours."),
    frozenset({"gabapentin", "opioids"}):      ("MODERATE", "Increased risk of sedation and respiratory depression."),
    frozenset({"trazodone", "ssri"}):          ("MODERATE", "Risk of serotonin syndrome and excessive sedation."),
}

# Common medication name aliases for normalization
MED_ALIASES = {
    "asa": "aspirin", "baby aspirin": "aspirin", "ecotrin": "aspirin",
    "coumadin": "warfarin", "jantoven": "warfarin",
    "glucophage": "metformin", "fortamet": "metformin",
    "zestril": "lisinopril", "prinivil": "lisinopril",
    "zocor": "simvastatin",
    "lopressor": "metoprolol", "toprol": "metoprolol", "toprol xl": "metoprolol",
    "lanoxin": "digoxin",
    "cordarone": "amiodarone", "pacerone": "amiodarone",
    "norvasc": "amlodipine",
    "plavix": "clopidogrel",
    "prilosec": "omeprazole",
    "zoloft": "sertraline",
    "prozac": "fluoxetine",
    "lexapro": "escitalopram",
    "celexa": "citalopram",
    "paxil": "paroxetine",
    "advil": "ibuprofen", "motrin": "ibuprofen",
    "aleve": "naproxen",
    "tylenol": "acetaminophen",
    "neurontin": "gabapentin",
    "lyrica": "pregabalin",
    "synthroid": "levothyroxine", "levoxyl": "levothyroxine",
    "xanax": "alprazolam",
    "ativan": "lorazepam",
    "valium": "diazepam",
    "ambien": "zolpidem",
    "lasix": "furosemide",
    "hydrodiuril": "hydrochlorothiazide", "hctz": "hydrochlorothiazide",
    "aldactone": "spironolactone",
    "cardizem": "diltiazem",
    "calan": "verapamil",
    "ultram": "tramadol",
    "cipro": "ciprofloxacin",
    "biaxin": "clarithromycin",
    "trexall": "methotrexate",
    "rayos": "prednisone", "deltasone": "prednisone",
    "desyrel": "trazodone",
    "lithobid": "lithium", "eskalith": "lithium",
}

# ─────────────────────────────────────────────────────────
# Vitals keywords
# ─────────────────────────────────────────────────────────
VITAL_PATTERNS = {
    "blood_pressure": [r"\bbp\b", r"blood pressure", r"\b\d{2,3}/\d{2,3}\b"],
    "heart_rate":     [r"\bhr\b", r"heart rate", r"pulse", r"\bpulse\b"],
    "temperature":    [r"\btemp\b", r"temperature", r"\bfever\b", r"\b\d{2,3}\.\d\s*f\b", r"\b\d{2,3}\.\d\s*c\b"],
    "respiratory_rate":[r"\brr\b", r"respiratory rate", r"resp rate", r"breaths/min"],
    "spo2":           [r"\bspo2\b", r"oxygen sat", r"o2 sat", r"\bsat\b"],
    "weight":         [r"\bweight\b", r"\bwt\b", r"\blbs?\b", r"\bkg\b"],
    "height":         [r"\bheight\b", r"\bht\b"],
    "bmi":            [r"\bbmi\b", r"body mass index"],
}

ALLERGY_PATTERNS = [
    r"\ballerg(?:y|ies)\b", r"\bnkda\b", r"no known drug allerg",
    r"\ballergic to\b", r"\bintoleran(?:t|ce)\b",
]

CONSENT_PATTERNS = [
    r"\bconsent\b", r"\bagreed\b", r"\binformed\b", r"\bdiscussed risks\b",
    r"\bpatient understands\b", r"\bverbal consent\b", r"\bwritten consent\b",
]

# ─────────────────────────────────────────────────────────
# Subjective / Objective keyword sets
# ─────────────────────────────────────────────────────────
SUBJECTIVE_KEYWORDS = [
    "reports", "complains", "states", "says", "denies", "describes",
    "chief complaint", "cc", "hpi", "history of present", "symptoms",
    "feels", "noticed", "experiencing", "pain scale", "pain level",
    "onset", "duration", "frequency", "severity", "aggravating",
    "relieving", "associated", "review of systems", "ros",
    "came in for", "presents with", "brought in", "called about",
]

OBJECTIVE_KEYWORDS = [
    "exam", "examination", "pe:", "physical exam", "vitals", "vital signs",
    "bp", "hr", "heart rate", "pulse", "temperature", "rr", "resp",
    "spo2", "o2 sat", "weight", "height", "bmi", "labs", "lab results",
    "cbc", "bmp", "cmp", "chemistry", "urinalysis", "ua", "ekg", "ecg",
    "x-ray", "xray", "ct", "mri", "ultrasound", "imaging", "radiograph",
    "auscultation", "palpation", "inspection", "observation",
    "appears", "alert", "oriented", "pupils", "lungs", "heart",
    "abdomen", "extremities", "skin", "neurological", "heent",
    "cardiac", "respiratory", "murmur", "wheez", "rales", "crackles",
    "tenderness", "edema", "swelling", "erythema", "bruising",
    "range of motion", "rom", "strength", "reflexes", "gait",
]

ASSESSMENT_KEYWORDS = [
    "assessment", "diagnosis", "dx", "impression", "likely",
    "consistent with", "suggestive of", "differential",
    "appears to be", "most likely", "rule out", "r/o",
    "working diagnosis", "clinical impression",
]

PLAN_KEYWORDS = [
    "plan", "recommend", "prescribe", "prescribed", "order", "ordered",
    "refer", "referral", "follow up", "follow-up", "f/u", "schedule",
    "continue", "discontinue", "start", "stop", "increase", "decrease",
    "monitor", "check", "counsel", "counseled", "educate", "educated",
    "return", "rt", "work", "excuse", "note", "medication",
    "rx", "dispense", "lab", "imaging", "procedure",
]

# ─────────────────────────────────────────────────────────
# SOAP Parser
# ─────────────────────────────────────────────────────────
def classify_sentence(sentence: str) -> str:
    """Classify a sentence into S/O/A/P based on keyword scoring."""
    text = sentence.lower().strip()
    if not text:
        return "unknown"

    scores = {"S": 0, "O": 0, "A": 0, "P": 0}
    for kw in SUBJECTIVE_KEYWORDS:
        if kw in text:
            scores["S"] += 1
    for kw in OBJECTIVE_KEYWORDS:
        if kw in text:
            scores["O"] += 1
    for kw in ASSESSMENT_KEYWORDS:
        if kw in text:
            scores["A"] += 1
    for kw in PLAN_KEYWORDS:
        if kw in text:
            scores["P"] += 1

    max_score = max(scores.values())
    if max_score == 0:
        return "S"  # Default to Subjective for unclassifiable sentences
    # Return the category with highest score; tie-break order S > O > A > P
    for cat in ["S", "O", "A", "P"]:
        if scores[cat] == max_score:
            return cat
    return "S"


def split_into_sentences(text: str) -> list[str]:
    """Split raw text into sentences."""
    # Split on newlines first, then on sentence-ending punctuation
    lines = re.split(r'\n+', text.strip())
    sentences = []
    for line in lines:
        line = line.strip().lstrip('-•·*')
        if not line:
            continue
        # Check if line already starts with a SOAP header — skip
        if re.match(r'^(subjective|objective|assessment|plan)\s*[:\-]', line, re.IGNORECASE):
            continue
        sentences.append(line)
    return sentences


def parse_soap(raw_text: str) -> dict:
    """Parse raw clinical notes into SOAP structure."""
    sections = {"subjective": [], "objective": [], "assessment": [], "plan": []}

    # First check if the note already has SOAP headers
    soap_pattern = re.compile(
        r'(?:^|\n)\s*(subjective|objective|assessment|plan)\s*[:\-]?\s*\n?(.*?)(?=\n\s*(?:subjective|objective|assessment|plan)\s*[:\-]|$)',
        re.IGNORECASE | re.DOTALL
    )
    matches = soap_pattern.findall(raw_text)

    if matches:
        for section_name, content in matches:
            key = section_name.strip().lower()
            if key in sections:
                lines = [l.strip() for l in content.strip().split('\n') if l.strip()]
                sections[key].extend(lines)
    else:
        # Classify each sentence
        sentences = split_into_sentences(raw_text)
        for sent in sentences:
            cat = classify_sentence(sent)
            mapping = {"S": "subjective", "O": "objective", "A": "assessment", "P": "plan"}
            sections[mapping.get(cat, "subjective")].append(sent)

    return sections


# ─────────────────────────────────────────────────────────
# ICD-10 Code Suggester
# ─────────────────────────────────────────────────────────
def suggest_icd10(raw_text: str, max_codes: int = 5) -> list[dict]:
    """Suggest ICD-10 codes based on keyword matching in the note text."""
    text_lower = raw_text.lower()
    found = []
    seen_codes = set()

    # Exact phrase matches first (longer phrases first for specificity)
    sorted_terms = sorted(ICD10_DATABASE.keys(), key=len, reverse=True)
    for term in sorted_terms:
        if term in text_lower:
            code, desc = ICD10_DATABASE[term]
            if code not in seen_codes:
                found.append({"code": code, "description": desc, "matched_term": term})
                seen_codes.add(code)
            if len(found) >= max_codes:
                break

    # Fuzzy matching for remaining slots
    if len(found) < max_codes:
        words = re.findall(r'[a-z]+(?:\s+[a-z]+)?', text_lower)
        for word in words:
            if len(word) < 3:
                continue
            result = rfprocess.extractOne(word, ICD10_DATABASE.keys(), scorer=fuzz.ratio)
            if result and result[1] >= 85:
                code, desc = ICD10_DATABASE[result[0]]
                if code not in seen_codes:
                    found.append({"code": code, "description": desc, "matched_term": result[0]})
                    seen_codes.add(code)
            if len(found) >= max_codes:
                break

    return found


# ─────────────────────────────────────────────────────────
# Drug Interaction Checker
# ─────────────────────────────────────────────────────────
def normalize_med_name(name: str) -> str:
    """Normalize medication name using alias database."""
    name_lower = name.lower().strip()
    return MED_ALIASES.get(name_lower, name_lower)


def extract_medications(raw_text: str) -> list[str]:
    """Extract medication names from text using known drug/alias names."""
    text_lower = raw_text.lower()
    found_meds = set()

    all_names = list(MED_ALIASES.keys()) + list(set(MED_ALIASES.values()))
    # Also add drug names from interaction DB
    for drug_pair in DRUG_INTERACTIONS:
        for drug in drug_pair:
            all_names.append(drug)
    all_names = sorted(set(all_names), key=len, reverse=True)

    for name in all_names:
        if name in text_lower:
            normalized = normalize_med_name(name)
            found_meds.add(normalized)

    return sorted(found_meds)


def check_interactions(medications: list[str]) -> list[dict]:
    """Check for drug interactions among extracted medications."""
    interactions = []
    med_set = set(m.lower() for m in medications)

    for drug_pair, (severity, description) in DRUG_INTERACTIONS.items():
        pair_list = list(drug_pair)
        # Check if both drugs in the pair are present (direct or via alias)
        found_pair = []
        for drug in pair_list:
            if drug in med_set:
                found_pair.append(drug)
            else:
                # Check aliases
                for alias, normalized in MED_ALIASES.items():
                    if normalized == drug and alias in med_set:
                        found_pair.append(alias)
                        break
        if len(found_pair) >= 2:
            interactions.append({
                "drug_1": found_pair[0],
                "drug_2": found_pair[1],
                "severity": severity,
                "description": description,
            })

    return interactions


# ─────────────────────────────────────────────────────────
# Missing Field Flags
# ─────────────────────────────────────────────────────────
def check_missing_fields(raw_text: str) -> list[dict]:
    """Flag required documentation fields that are missing."""
    text_lower = raw_text.lower()
    flags = []

    # Check vitals
    missing_vitals = []
    for vital, patterns in VITAL_PATTERNS.items():
        found = any(re.search(p, text_lower) for p in patterns)
        if not found:
            readable = vital.replace("_", " ").title()
            missing_vitals.append(readable)

    if missing_vitals:
        flags.append({
            "field": "Vital Signs",
            "status": "INCOMPLETE",
            "missing": missing_vitals,
            "message": f"Missing vital signs: {', '.join(missing_vitals)}",
        })

    # Check allergies
    has_allergy_info = any(re.search(p, text_lower) for p in ALLERGY_PATTERNS)
    if not has_allergy_info:
        flags.append({
            "field": "Allergies",
            "status": "MISSING",
            "missing": ["Allergy documentation"],
            "message": "No allergy information documented (NKDA, drug allergies, etc.)",
        })

    # Check consent (for procedures)
    procedure_words = ["procedure", "surgery", "biopsy", "injection", "incision",
                       "suture", "removal", "excision", "scope", "catheterization"]
    has_procedure = any(pw in text_lower for pw in procedure_words)
    has_consent = any(re.search(p, text_lower) for p in CONSENT_PATTERNS)
    if has_procedure and not has_consent:
        flags.append({
            "field": "Consent",
            "status": "MISSING",
            "missing": ["Informed consent documentation"],
            "message": "Procedure mentioned but no consent documentation found.",
        })

    # Check for date/time
    date_pattern = r'\b\d{1,2}[/-]\d{1,2}[/-]\d{2,4}\b|\b(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)\w*\s+\d{1,2}\b'
    if not re.search(date_pattern, text_lower):
        flags.append({
            "field": "Date/Time",
            "status": "MISSING",
            "missing": ["Encounter date"],
            "message": "No encounter date found in documentation.",
        })

    # Check for patient identifiers
    id_patterns = [r'\bdob\b', r'\bdate of birth\b', r'\bmrn\b', r'\bpatient id\b',
                   r'\bage\s*\d+', r'\b\d+\s*yo\b', r'\b\d+\s*year.old\b']
    if not any(re.search(p, text_lower) for p in id_patterns):
        flags.append({
            "field": "Patient ID",
            "status": "MISSING",
            "missing": ["Patient demographics/identifier"],
            "message": "No patient identifier (DOB, MRN, age) found.",
        })

    return flags


# ─────────────────────────────────────────────────────────
# Build final output
# ─────────────────────────────────────────────────────────
def build_output(raw_text: str) -> dict:
    """Process raw notes and build the complete structured output."""
    soap = parse_soap(raw_text)
    icd10 = suggest_icd10(raw_text)
    meds = extract_medications(raw_text)
    interactions = check_interactions(meds)
    flags = check_missing_fields(raw_text)

    result = {
        "timestamp": datetime.now().isoformat(),
        "soap_note": {
            "subjective": soap["subjective"],
            "objective": soap["objective"],
            "assessment": soap["assessment"],
            "plan": soap["plan"],
        },
        "icd10_codes": icd10,
        "medications_detected": meds,
        "drug_interactions": interactions,
        "missing_fields": flags,
        "clarification_needed": None,
    }

    # Check for ambiguity
    if not soap["subjective"] and not soap["objective"]:
        result["clarification_needed"] = (
            "The input could not be clearly classified into SOAP sections. "
            "Could you clarify which observations are patient-reported (Subjective) "
            "vs. clinician-observed (Objective)?"
        )

    return result


# ─────────────────────────────────────────────────────────
# Human-readable formatter
# ─────────────────────────────────────────────────────────
def format_human_readable(data: dict) -> str:
    """Convert structured JSON output to a clean, readable format."""
    lines = []
    lines.append("=" * 60)
    lines.append("  CLINICAL NARRATOR PRO — STRUCTURED NOTE")
    lines.append(f"  Generated: {data['timestamp'][:19]}")
    lines.append("=" * 60)

    # SOAP
    soap = data["soap_note"]
    for section_name, label in [("subjective", "SUBJECTIVE"), ("objective", "OBJECTIVE"),
                                 ("assessment", "ASSESSMENT"), ("plan", "PLAN")]:
        lines.append(f"\n{'─' * 40}")
        lines.append(f"  {label}")
        lines.append(f"{'─' * 40}")
        items = soap[section_name]
        if items:
            for item in items:
                lines.append(f"  • {item}")
        else:
            lines.append("  (none documented)")

    # ICD-10
    lines.append(f"\n{'─' * 40}")
    lines.append("  SUGGESTED ICD-10 CODES")
    lines.append(f"{'─' * 40}")
    if data["icd10_codes"]:
        for i, entry in enumerate(data["icd10_codes"], 1):
            lines.append(f"  {i}. {entry['code']} — {entry['description']}")
            lines.append(f"     (matched: \"{entry['matched_term']}\")")
    else:
        lines.append("  No ICD-10 codes could be suggested from this note.")

    # Medications
    lines.append(f"\n{'─' * 40}")
    lines.append("  MEDICATIONS DETECTED")
    lines.append(f"{'─' * 40}")
    if data["medications_detected"]:
        lines.append("  " + ", ".join(m.title() for m in data["medications_detected"]))
    else:
        lines.append("  No medications detected.")

    # Drug Interactions
    lines.append(f"\n{'─' * 40}")
    lines.append("  DRUG INTERACTIONS")
    lines.append(f"{'─' * 40}")
    if data["drug_interactions"]:
        for inter in data["drug_interactions"]:
            sev_icon = {"HIGH": "🔴", "MODERATE": "🟡", "LOW": "🟢"}.get(inter["severity"], "⚪")
            lines.append(f"  {sev_icon} [{inter['severity']}] {inter['drug_1'].title()} + {inter['drug_2'].title()}")
            lines.append(f"     {inter['description']}")
    else:
        lines.append("  No drug interactions detected.")

    # Missing Fields
    lines.append(f"\n{'─' * 40}")
    lines.append("  MISSING / INCOMPLETE FIELDS")
    lines.append(f"{'─' * 40}")
    if data["missing_fields"]:
        for flag in data["missing_fields"]:
            status_icon = "⚠️" if flag["status"] == "MISSING" else "📋"
            lines.append(f"  {status_icon} [{flag['status']}] {flag['field']}")
            lines.append(f"     {flag['message']}")
    else:
        lines.append("  ✅ All required fields are documented.")

    # Clarification
    if data.get("clarification_needed"):
        lines.append(f"\n{'─' * 40}")
        lines.append("  ❓ CLARIFICATION NEEDED")
        lines.append(f"{'─' * 40}")
        lines.append(f"  {data['clarification_needed']}")

    lines.append("\n" + "=" * 60)
    return "\n".join(lines)


# ─────────────────────────────────────────────────────────
# Sidebar
# ─────────────────────────────────────────────────────────
with st.sidebar:
    st.markdown("## 🩺 ClinicalNarrator Pro")
    st.markdown("---")
    st.markdown("**AI Medical Documentation Assistant**")
    st.markdown("Convert raw physician notes into structured SOAP notes instantly.")
    st.markdown("---")
    st.markdown("### Features")
    st.markdown("""
    - 📝 SOAP Note Generation
    - 🏷️ ICD-10 Code Suggestions
    - 💊 Drug Interaction Checks
    - 🚩 Missing Field Detection
    - 📋 JSON + Readable Output
    """)
    st.markdown("---")
    st.markdown("### Quick Stats")
    st.markdown(f"- **{len(ICD10_DATABASE)}** ICD-10 terms")
    st.markdown(f"- **{len(DRUG_INTERACTIONS)}** drug interaction pairs")
    st.markdown(f"- **{len(MED_ALIASES)}** medication aliases")
    st.markdown("---")
    st.markdown("*No API key required. All processing runs locally.*")

# ─────────────────────────────────────────────────────────
# Main UI
# ─────────────────────────────────────────────────────────
st.markdown('<p class="main-header">🩺 ClinicalNarrator Pro</p>', unsafe_allow_html=True)
st.markdown('<p class="sub-header">AI-Powered Medical Documentation — Raw Notes to Structured SOAP Notes</p>', unsafe_allow_html=True)
st.markdown("---")

# Input section
st.subheader("📥 Paste Your Clinical Notes")
st.caption("Paste raw physician notes, voice transcripts, or bullet observations below.")

col_input, col_example = st.columns([3, 1])

with col_input:
    raw_input = st.text_area(
        "Clinical Notes",
        height=280,
        placeholder="Paste your raw clinical notes here...\n\nExample:\n55yo male presents with chest pain and shortness of breath for 2 days. "
                    "Reports history of hypertension and type 2 diabetes. Currently on lisinopril, metformin, and aspirin. "
                    "BP 145/92, HR 88, Temp 98.6F, RR 18, SpO2 96%. "
                    "Lungs clear to auscultation. Heart: regular rate and rhythm, no murmurs. "
                    "EKG shows ST depression in leads V4-V6. Troponin elevated at 0.08. "
                    "Assessment: unstable angina, uncontrolled hypertension. "
                    "Plan: start metoprolol 25mg BID, continue aspirin, order stress test, "
                    "cardiology referral, follow up in 1 week.",
        label_visibility="collapsed",
    )

with col_example:
    st.markdown("#### 💡 Try a sample")
    sample_note = """55yo male presents with chest pain and shortness of breath x 2 days. Reports pain is substernal, pressure-like, 7/10 severity, radiates to left arm. Denies nausea or diaphoresis.

PMH: hypertension, type 2 diabetes, hyperlipidemia.
Current meds: lisinopril 20mg daily, metformin 1000mg BID, simvastatin 40mg, aspirin 81mg daily.
Allergies: NKDA

Vitals: BP 158/94, HR 92, Temp 98.4F, RR 20, SpO2 95% on RA, Weight 215 lbs, BMI 31.2

PE: Alert and oriented x3. HEENT: PERRLA, oropharynx clear. Neck: no JVD. Lungs: clear bilaterally, no wheezes or crackles. CV: regular rate, S1S2, no murmurs, 2+ radial pulses. Abdomen: soft, NT/ND. Extremities: no edema.

EKG: sinus tachycardia, ST depression V4-V6.
Labs: Troponin 0.06 (elevated), BMP normal, CBC WBC 8.2.

Assessment: 1) Unstable angina 2) Uncontrolled HTN 3) T2DM 4) Hyperlipidemia

Plan: Start metoprolol succinate 25mg daily. Continue aspirin 81mg. Increase lisinopril to 40mg. Order cardiology stress test. Refer to cardiology. Follow up in 3 days. Patient educated on warning signs. Verbal consent obtained."""

    if st.button("Load Sample Note"):
        raw_input = sample_note
        st.rerun()

# Process button
st.markdown("---")
col1, col2, col3 = st.columns([1, 2, 1])
with col2:
    process_btn = st.button("🔄 Process Clinical Notes", type="primary", use_container_width=True)

# ─────────────────────────────────────────────────────────
# Output
# ─────────────────────────────────────────────────────────
if process_btn:
    if not raw_input.strip():
        st.warning("Please paste clinical notes before processing.")
    else:
        with st.spinner("Analyzing clinical notes..."):
            result = build_output(raw_input.strip())
            human_readable = format_human_readable(result)

        st.markdown("---")

        # Tabs for output views
        tab_human, tab_json, tab_summary = st.tabs([
            "📄 Human-Readable Note", "🔧 Structured JSON", "📊 Summary Dashboard"
        ])

        # ── Human-Readable Tab ──
        with tab_human:
            st.markdown(human_readable)
            st.download_button(
                "⬇️ Download Text Report",
                data=human_readable,
                file_name=f"soap_note_{datetime.now().strftime('%Y%m%d_%H%M%S')}.txt",
                mime="text/plain",
            )

        # ── JSON Tab ──
        with tab_json:
            json_str = json.dumps(result, indent=2, ensure_ascii=False)
            st.code(json_str, language="json")
            st.download_button(
                "⬇️ Download JSON",
                data=json_str,
                file_name=f"soap_note_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json",
                mime="application/json",
            )

        # ── Summary Dashboard Tab ──
        with tab_summary:
            st.markdown("### 📊 Processing Summary")

            col_a, col_b, col_c, col_d = st.columns(4)
            with col_a:
                total_lines = sum(len(v) for v in result["soap_note"].values())
                st.metric("Total Items Parsed", total_lines)
            with col_b:
                st.metric("ICD-10 Codes", len(result["icd10_codes"]))
            with col_c:
                st.metric("Medications Found", len(result["medications_detected"]))
            with col_d:
                st.metric("Interactions", len(result["drug_interactions"]))

            st.markdown("---")

            # SOAP breakdown
            st.markdown("### SOAP Section Breakdown")
            soap = result["soap_note"]
            for section, color in [("subjective", "#1976d2"), ("objective", "#388e3c"),
                                    ("assessment", "#f57c00"), ("plan", "#7b1fa2")]:
                count = len(soap[section])
                st.markdown(f"**{section.title()}** — {count} item{'s' if count != 1 else ''}")
                if soap[section]:
                    for item in soap[section]:
                        st.markdown(f"&nbsp;&nbsp;&nbsp;&nbsp;• {item}")
                else:
                    st.markdown("&nbsp;&nbsp;&nbsp;&nbsp;*(empty)*")

            # Flags
            if result["missing_fields"]:
                st.markdown("---")
                st.markdown("### 🚩 Flags & Warnings")
                for flag in result["missing_fields"]:
                    icon = "⚠️" if flag["status"] == "MISSING" else "📋"
                    st.warning(f"{icon} **{flag['field']}** ({flag['status']}): {flag['message']}")

            # Interactions
            if result["drug_interactions"]:
                st.markdown("---")
                st.markdown("### 💊 Drug Interactions Detected")
                for inter in result["drug_interactions"]:
                    sev_color = {"HIGH": "red", "MODERATE": "orange", "LOW": "green"}.get(inter["severity"], "gray")
                    st.markdown(
                        f"<div style='padding:8px;border-left:4px solid {sev_color};margin:4px 0'>"
                        f"<b>[{inter['severity']}]</b> {inter['drug_1'].title()} + {inter['drug_2'].title()}"
                        f"<br>{inter['description']}</div>",
                        unsafe_allow_html=True,
                    )

            # Clarification
            if result.get("clarification_needed"):
                st.info(f"❓ **Clarification Needed:** {result['clarification_needed']}")

elif not process_btn:
    # Landing content
    st.markdown("---")
    st.markdown("### How It Works")
    col_1, col_2, col_3, col_4 = st.columns(4)
    with col_1:
        st.markdown("#### 1️⃣ Paste Notes")
        st.markdown("Paste raw physician notes, voice transcripts, or bullet-point observations.")
    with col_2:
        st.markdown("#### 2️⃣ SOAP Parsing")
        st.markdown("The engine classifies each statement into Subjective, Objective, Assessment, or Plan.")
    with col_3:
        st.markdown("#### 3️⃣ ICD-10 & Drugs")
        st.markdown("Automatically suggests ICD-10 codes and checks for drug interactions.")
    with col_4:
        st.markdown("#### 4️⃣ Export")
        st.markdown("Get structured JSON and a clean human-readable report — ready for your EHR.")

    st.markdown("---")
    st.markdown(
        "> **Privacy Note:** All processing runs locally in your browser. "
        "No data is sent to any external server. No API key required."
    )
