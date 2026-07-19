# ============================================================
# INSPIRE Data Loading Script
# Cardica GPT — AnesthesiaGPT Project
# Loads 20 stratified cardiac surgery patients into Supabase
# Uses existing SQLAlchemy DATABASE_URL from .env
# ============================================================
 
import pandas as pd
import numpy as np
import os
from dotenv import load_dotenv
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker
 
# ============================================================
# STEP 0 — CONFIGURATION
# Only change INSPIRE_FOLDER — everything else loads from .env
# ============================================================
 
load_dotenv()
 
INSPIRE_FOLDER = r"C:\Users\dhama\Downloads\inspire-a-publicly-available-research-dataset-for-perioperative-medicine-1.3\inspire-a-publicly-available-research-dataset-for-perioperative-medicine-1.3"  # ← change this to your folder path
# ── Database connection (same as your existing setup) ───────
DATABASE_URL = os.getenv("DATABASE_URL")
 
if not DATABASE_URL:
    raise ValueError("❌ DATABASE_URL not set in .env file!")
 
print("🔗 Connecting to Supabase database...")
 
engine = create_engine(
    DATABASE_URL,
    pool_pre_ping=True,
    pool_size=5,
    max_overflow=10
)
 
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
 
# Test connection
with engine.connect() as conn:
    conn.execute(text("SELECT 1"))
print("✅ Connected to Supabase database")
 
# ============================================================
# HELPER — Upload dataframe to Supabase table
# Uses pandas to_sql which works directly with SQLAlchemy engine
# ============================================================
 
def get_uploaded_count(table_name):
    """Check how many rows already exist in the table — for resuming"""
    try:
        with engine.connect() as conn:
            result = conn.execute(text(f"SELECT COUNT(*) FROM {table_name}"))
            return result.scalar()
    except:
        return 0
 
def upload_table(df, table_name, batch_size=100, max_retries=5):
    import time
    total = len(df)
    if total == 0:
        print(f"   ⚠️ No rows to upload to {table_name}")
        return
 
    # Check if table is already fully uploaded — skip entirely
    already_uploaded = get_uploaded_count(table_name)
    if already_uploaded >= total:
        print(f"   ⏭️  Already complete — {already_uploaded:,} rows exist, skipping")
        return
 
    # Resume from where it left off
    start_from = (already_uploaded // batch_size) * batch_size
    if start_from > 0:
        print(f"   ⏭️  Resuming from row {start_from:,} (already uploaded: {already_uploaded:,})")
 
    cols = list(df.columns)
    col_str = ", ".join([f'"{c}"' for c in cols])
    placeholders = ", ".join([f":{c}" for c in cols])
    insert_sql = text(f'INSERT INTO {table_name} ({col_str}) VALUES ({placeholders})')
 
    for i in range(start_from, total, batch_size):
        batch = df.iloc[i:i+batch_size]
        records = []
        for row in batch.to_dict(orient="records"):
            clean = {k: (None if (isinstance(v, float) and np.isnan(v)) else v)
                     for k, v in row.items()}
            records.append(clean)
 
        # Retry logic with increasing wait time
        for attempt in range(max_retries):
            try:
                with engine.begin() as conn:
                    conn.execute(insert_sql, records)
                break  # success
            except Exception as e:
                wait = (attempt + 1) * 5  # 5s, 10s, 15s, 20s, 25s
                if attempt < max_retries - 1:
                    print(f"\n   ⚠️ Error on batch {i} — waiting {wait}s then retrying ({attempt+1}/{max_retries})...")
                    time.sleep(wait)
                else:
                    print(f"\n   ❌ Failed after {max_retries} attempts at row {i}")
                    print(f"   💡 Re-run the script — it will resume from row {i}")
                    raise e
 
        # Small pause every batch to avoid overwhelming Supabase free tier
        time.sleep(0.1)
 
        print(f"   Uploaded {min(i+batch_size, total):,} / {total:,} rows", end="\r")
 
    print(f"   ✅ Done — {total:,} rows uploaded to {table_name}     ")
 
# ============================================================
# STEP 1 — LOAD OPERATIONS & SELECT 20 PATIENTS
# ============================================================
 
print("\n📋 Loading operations.csv...")
ops = pd.read_csv(os.path.join(INSPIRE_FOLDER, "operations.csv"))
print(f"   Total rows: {len(ops):,}")
 
# Filter CTS department only
ops = ops[ops["department"] == "CTS"]
print(f"   After CTS filter: {len(ops):,}")
 
# Filter valid ASA 1–5 only (exclude ASA 6 and blanks)
ops = ops[ops["asa"].isin([1, 2, 3, 4, 5])]
print(f"   After ASA 1-5 filter: {len(ops):,}")
 
# ── Stratified sampling — 20 patients ──────────────────────
 
# Group 1 — Death cases first — 3 patients
death_cases = ops[ops["inhosp_death_time"].notna()]
death_sample = death_cases.sample(n=min(3, len(death_cases)), random_state=42)
print(f"   Death cases sampled: {len(death_sample)}")
 
# Remaining pool — exclude already selected
remaining = ops[~ops["subject_id"].isin(death_sample["subject_id"])]
 
# Groups 2–10 — stratified by ASA + emergency status (scaled for 20 patients)
groups = [
    ("ASA1 elective",  ((remaining["asa"] == 1) & (remaining["emop"] == 0)), 1),
    ("ASA2 elective",  ((remaining["asa"] == 2) & (remaining["emop"] == 0)), 3),
    ("ASA2 emergency", ((remaining["asa"] == 2) & (remaining["emop"] == 1)), 1),
    ("ASA3 elective",  ((remaining["asa"] == 3) & (remaining["emop"] == 0)), 4),
    ("ASA3 emergency", ((remaining["asa"] == 3) & (remaining["emop"] == 1)), 3),
    ("ASA4 elective",  ((remaining["asa"] == 4) & (remaining["emop"] == 0)), 2),
    ("ASA4 emergency", ((remaining["asa"] == 4) & (remaining["emop"] == 1)), 1),
    ("ASA5 elective",  ((remaining["asa"] == 5) & (remaining["emop"] == 0)), 0),
    ("ASA5 emergency", ((remaining["asa"] == 5) & (remaining["emop"] == 1)), 2),
]
 
samples = [death_sample]
for label, mask, n in groups:
    if n == 0:
        continue
    pool = remaining[mask]
    s = pool.sample(n=min(n, len(pool)), random_state=42)
    samples.append(s)
    print(f"   {label}: {len(s)} patients")
 
# Combine and deduplicate
selected = pd.concat(samples).drop_duplicates(subset=["subject_id"])
 
# Top up to 20 if any group was smaller than target
if len(selected) < 20:
    shortfall = 20 - len(selected)
    topup_pool = remaining[~remaining["subject_id"].isin(selected["subject_id"])]
    topup = topup_pool.sample(n=min(shortfall, len(topup_pool)), random_state=42)
    selected = pd.concat([selected, topup]).drop_duplicates(subset=["subject_id"])
 
selected = selected.head(20)
 
# Master ID lists used by all subsequent tables
master_subject_ids = selected["subject_id"].tolist()
master_op_ids      = selected["op_id"].tolist()
 
print(f"\n✅ Final selected patients: {len(selected)}")
print(f"   ASA breakdown:   {selected['asa'].value_counts().sort_index().to_dict()}")
print(f"   Emergency cases: {int(selected['emop'].sum())}")
print(f"   Death cases:     {int(selected['inhosp_death_time'].notna().sum())}")
 
# ── Upload operations ────────────────────────────────────────
print("\n📤 Uploading operations...")
upload_table(selected.replace({np.nan: None}), "inspire_operations")
 
# ============================================================
# STEP 2 — DIAGNOSIS
# ============================================================
 
print("\n🔬 Loading diagnosis.csv...")
diag = pd.read_csv(os.path.join(INSPIRE_FOLDER, "diagnosis.csv"))
print(f"   Total rows: {len(diag):,}")
 
diag_filtered = diag[diag["subject_id"].isin(master_subject_ids)]
print(f"   After patient filter: {len(diag_filtered):,}")
 
print("📤 Uploading diagnosis...")
upload_table(diag_filtered.replace({np.nan: None}), "inspire_diagnosis")
 
# ============================================================
# STEP 3 — LABS
# No time filter — all lab rows for selected patients
# ============================================================
 
print("\n🧪 Loading labs.csv...")
labs = pd.read_csv(os.path.join(INSPIRE_FOLDER, "labs.csv"))
print(f"   Total rows: {len(labs):,}")
 
labs_filtered = labs[labs["subject_id"].isin(master_subject_ids)]
print(f"   After patient filter: {len(labs_filtered):,}")
 
print("📤 Uploading labs...")
upload_table(labs_filtered.replace({np.nan: None}), "inspire_labs")
 
# ============================================================
# STEP 4 — VITALS
# Large file — read in chunks, filter by op_id
# ============================================================
 
print("\n📈 Loading vitals.csv (2.3 GB — scanning in chunks, takes ~10 min)...")
 
chunk_size = 100_000
vitals_chunks = []
rows_scanned = 0
 
for chunk in pd.read_csv(os.path.join(INSPIRE_FOLDER, "vitals.csv"), chunksize=chunk_size):
    filtered = chunk[chunk["op_id"].isin(master_op_ids)]
    if len(filtered) > 0:
        vitals_chunks.append(filtered)
    rows_scanned += len(chunk)
    print(f"   Scanned {rows_scanned:,} rows...", end="\r")
 
print(f"\n   Scan complete — {rows_scanned:,} total rows scanned")
 
if vitals_chunks:
    vitals_filtered = pd.concat(vitals_chunks, ignore_index=True)
    print(f"   After patient filter: {len(vitals_filtered):,}")
    print("📤 Uploading vitals...")
    upload_table(vitals_filtered.replace({np.nan: None}), "inspire_vitals", batch_size=1000)
else:
    print("   ⚠️ No vitals rows found for selected patients")
 
# ============================================================
# STEP 5 — MEDICATIONS
# ============================================================
 
print("\n💊 Loading medications.csv...")
meds = pd.read_csv(os.path.join(INSPIRE_FOLDER, "medications.csv"), low_memory=False)
print(f"   Total rows: {len(meds):,}")
 
meds_filtered = meds[meds["subject_id"].isin(master_subject_ids)]
print(f"   After patient filter: {len(meds_filtered):,}")
 
print("📤 Uploading medications...")
upload_table(meds_filtered.replace({np.nan: None}), "inspire_medications")
 
# ============================================================
# STEP 6 — WARD VITALS
# Large file — read in chunks, filter by subject_id
# ============================================================
 
print("\n🏥 Loading ward_vitals.csv (1.2 GB — scanning in chunks, takes ~5 min)...")
 
ward_chunks = []
rows_scanned = 0
 
for chunk in pd.read_csv(os.path.join(INSPIRE_FOLDER, "ward_vitals.csv"), chunksize=chunk_size):
    filtered = chunk[chunk["subject_id"].isin(master_subject_ids)]
    if len(filtered) > 0:
        ward_chunks.append(filtered)
    rows_scanned += len(chunk)
    print(f"   Scanned {rows_scanned:,} rows...", end="\r")
 
print(f"\n   Scan complete — {rows_scanned:,} total rows scanned")
 
if ward_chunks:
    ward_filtered = pd.concat(ward_chunks, ignore_index=True)
    print(f"   After patient filter: {len(ward_filtered):,}")
    print("📤 Uploading ward vitals...")
    upload_table(ward_filtered.replace({np.nan: None}), "inspire_ward_vitals", batch_size=1000)
else:
    print("   ⚠️ No ward vitals rows found for selected patients")
 
# ============================================================
# DONE — Final Summary
# ============================================================
 
print("\n" + "="*55)
print("✅ ALL DONE — INSPIRE data loaded into Supabase")
print("="*55)
print(f"   Patients loaded:     {len(selected)}")
print(f"   Operations:          {len(selected):,} rows")
print(f"   Diagnosis:           {len(diag_filtered):,} rows")
print(f"   Labs:                {len(labs_filtered):,} rows")
print(f"   Vitals:              {len(vitals_filtered) if vitals_chunks else 0:,} rows")
print(f"   Medications:         {len(meds_filtered):,} rows")
print(f"   Ward vitals:         {len(ward_filtered) if ward_chunks else 0:,} rows")
print("="*55)