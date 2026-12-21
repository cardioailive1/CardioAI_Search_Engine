from sqlalchemy import select
from .models import Product, Content, AgentSetting

# NOTE: `stage` is shown to buyers. These are placeholders drawn from the product READMEs; confirm each one before launch.
PRODUCTS = [
 dict(slug="pro-engine", name="CardioAI Pro Engine", tagline="One orchestrator for hospital ECG, payer claims and wearable data.",
      description="Central orchestrator that ingests hospital EHR and ECG feeds, payer claims and consumer wearable streams, checks data quality, and routes records to FHIR R4/HL7 and DICOM endpoints and model inference points, with a live event log and role-based access.",
      audience="Health systems, payers, digital health teams", tags=["platform", "ehr", "ecg", "claims", "wearable", "fhir", "hl7", "dicom", "integration"], stage="Operating software; model scores are placeholders until a model is approved"),
 dict(slug="ecg-mace", name="ECG MACE Risk", tagline="12-lead ECG model for 12-month major adverse cardiovascular event risk.",
      description="A convolutional network on 12-lead ECG waveforms with a gradient-boosted stacker, trained and tested on de-identified Mayo Clinic Platform records. Locked-set testing is complete; patient-facing probabilities are held until recalibration is verified on newer data.",
      audience="Cardiology departments, health systems", tags=["ecg", "mace", "ekg", "risk", "deep learning", "mayo clinic platform", "12-lead"], stage="In validation; not cleared for patient-facing use"),
 dict(slug="claims-risk", name="Claims Risk", tagline="12-month cardiovascular risk from claims data alone.",
      description="Scores a member's 12-month risk of first MI, ischemic stroke or death from 19 claims-style inputs, so it can run on payer claims with the same fields. Passed three pre-written hypotheses on locked 2024 rows; validation on payer claims comes next.",
      audience="Payers, value-based care teams, actuaries", tags=["claims", "payer", "risk", "stratification", "actuarial", "population health", "icd-10"], stage="Release candidate; payer-claims validation pending"),
 dict(slug="agent-validation", name="Agent Validation Cohorts", tagline="Echo, ECG, CAD, risk and longitudinal cohorts built on Mayo Clinic Platform.",
      description="Toolkit that builds and evaluates five agent-validation cohorts (Echo, ECG, CAD, risk stratification, longitudinal monitoring) on OMOP data inside a Mayo Clinic Platform Discover workspace. Study CA-AGENTS-VAL-PHASE2.",
      audience="Research and validation teams", tags=["validation", "omop", "echo", "ecg", "cad", "cohort", "mayo clinic platform", "bigquery"], stage="Study in progress"),
 dict(slug="womens-cvd", name="Women's CVD Platform", tagline="Decision support for cardiovascular conditions that present differently in women.",
      description="FHIR R4 and HL7 v2 decision-support app for preeclampsia and postpartum cardiomyopathy, SCAD, Takotsubo, coronary microvascular disease and FMD, with controls that support HIPAA, SOC 2 and ISO programs.",
      audience="Women's heart programs, OB-GYN and cardiology", tags=["women", "womens", "preeclampsia", "ppcm", "scad", "takotsubo", "fhir", "hl7", "decision support"], stage="Decision-support software; see compliance notes"),
 dict(slug="cvd-calculators", name="AI CVD Risk Calculators", tagline="AMI, stroke, heart failure, sudden cardiac death and AF risk at 30 days, 1 year and 5 years.",
      description="Five calculators trained on de-identified Mayo Clinic Platform records, shown beside published equations: Pooled Cohort Equations, CHARGE-AF, CHA2DS2-VASc and the ACC/AHA/HRS ICD criteria. Adults aged 18 to 89 only.",
      audience="Clinicians, health systems", tags=["calculator", "ami", "stroke", "heart failure", "scd", "afib", "risk", "pooled cohort"], stage="Research use"),
 dict(slug="iomt", name="IoMT CardioAI", tagline="Real-time cardiac monitoring from wearables and implanted devices.",
      description="Backend with a seven-agent clinical pipeline, signed device ingestion, role-based access, BLE wearable paths for remote monitoring and a vendor gateway for pacemakers and ICDs, with optional FHIR R4 write-back and HL7 ADT.",
      audience="RPM programs, device clinics, health systems", tags=["iomt", "wearable", "rpm", "remote monitoring", "pacemaker", "icd", "ble", "fhir"], stage="Beta program"),
]
CONTENT = [
 ("use-case", "Payer: score a member panel from claims without PHI", "Run Claims Risk on the same 19 claims fields you already hold. Tiers flag moderate and high risk members for outreach. The stated probability is development-only until validated on your claims, so start with a measured pilot.", ["payer", "claims", "pilot", "risk"], "/use-cases/payer-claims"),
 ("use-case", "Health system: triage 12-lead ECGs by event risk", "Surface ECGs whose waveform pattern carries higher 12-month event risk for earlier cardiology review. Validation on your own ECGs is part of the pilot.", ["ecg", "triage", "hospital", "mace"], "/use-cases/ecg-triage"),
 ("use-case", "Remote monitoring programs: one pipeline for wearables and implanted devices", "Ingest BLE wearable and implanted-device data through signed endpoints, run the seven-agent pipeline and write results back to the EHR over FHIR.", ["rpm", "wearable", "iomt", "pacemaker"], "/use-cases/rpm"),
 ("resource", "How we lock a test set and score it once", "Hypotheses, cutoffs and the validation fold are written and dated before the locked rows are scored. The locked set is never used for tuning or model selection. This is how every CardioAI model is reported.", ["validation", "methods", "locked set"], "/resources/locked-set"),
 ("resource", "Pilot guide: from data agreement to first scored cohort", "What a 90-day pilot needs: a data use agreement, a de-identified extract, a clinical lead and an actuarial reviewer, and a pre-agreed success metric.", ["pilot", "onboarding", "agreement"], "/resources/pilot-guide"),
 ("resource", "Security and compliance overview", "Role-based access, audit logging, encryption, and controls that support HIPAA, SOC 2 and ISO programs. No patient-level data leaves the customer environment during validation.", ["security", "hipaa", "compliance", "soc 2"], "/resources/security"),
 ("resource", "Women's cardiovascular conditions the standard calculators miss", "Preeclampsia, postpartum cardiomyopathy, SCAD, Takotsubo, microvascular disease and FMD present differently and are under-served by general risk scores.", ["women", "scad", "ppcm", "education"], "/resources/womens-cvd"),
 ("resource", "Pricing and pilot terms", "Pilots are scoped per use case. Contact us for a quote; invoices are net 30 and payable online.", ["pricing", "pilot", "invoice"], "/resources/pricing"),
]


def seed(db):
    if db.scalar(select(Product.id).limit(1)) is None:
        db.add_all([Product(**p, url=f"/products/{p['slug']}") for p in PRODUCTS])
        db.add_all([Content(kind=k, title=t, body=b, tags=tg, url=u) for k, t, b, tg, u in CONTENT])
    for name in ("lead", "outreach", "ads", "closer", "billing"):
        if db.get(AgentSetting, name) is None:
            db.add(AgentSetting(name=name, mode="approve"))
    db.commit()
