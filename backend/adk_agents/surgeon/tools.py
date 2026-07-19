# backend/adk_agents/surgeon/tools.py
"""Surgeon tools for the ADK agent (Step 4 of the ADK migration).

Ported byte-for-byte from the 12 nested @tool functions in
agents/surgeon_agent.py (CardiacSurgeonAgent._setup_tools). The @tool
decorator is dropped: ADK derives each tool schema from the function
signature + docstring. Signatures, docstrings, and DB query bodies are
unchanged EXCEPT that closed-over agent state now comes from ADK session
state via an injected ToolContext (placed first, excluded from the Gemini
schema):
    self.current_patient_id     -> tool_context.state.get("patient_id")
    self.current_patient_weight -> tool_context.state.get("weight_kg")
"""

from datetime import datetime, date, timedelta
from typing import Optional

from google.adk.tools import ToolContext

from ..shared_tools import resolve_patient_weight

from database import (
    SessionLocal, Patient, PatientMedicalHistory,
    PatientMedication, PatientImaging, PatientLabResult
)


def get_patient_assessment(tool_context: ToolContext) -> str:
    """Comprehensive pre-operative patient assessment. Returns demographics, cardiac function (EF), comorbidities, CKD stage, allergies, and risk factors from the database."""
    db = SessionLocal()
    try:
        patient_id = tool_context.state.get("patient_id")
        patient = db.query(Patient).filter(Patient.id == patient_id).first()
        if not patient:
            return "Patient not found in database."

        # Demographics
        age = "Unknown"
        if patient.date_of_birth:
            today = date.today()
            age = today.year - patient.date_of_birth.year - (
                (today.month, today.day) < (patient.date_of_birth.month, patient.date_of_birth.day)
            )

        result = "PATIENT ASSESSMENT\n"
        result += f"Demographics: {age}y, {patient.gender or 'Unknown'}, "
        result += f"Ht {patient.height_cm}cm, Wt {patient.weight_kg}kg"
        if patient.bsa:
            result += f", BSA {patient.bsa} m2"
        result += f", Blood Type {patient.blood_type or 'Unknown'}\n"

        # Cardiac function from most recent echo
        echo = db.query(PatientImaging)\
            .filter(PatientImaging.patient_id == patient_id)\
            .filter(PatientImaging.study_type.in_(['echocardiogram', 'echo', 'TTE', 'TEE']))\
            .order_by(PatientImaging.study_date.desc())\
            .first()

        if echo:
            result += f"Cardiac Function: EF {echo.ejection_fraction}%"
            if echo.aortic_valve_area:
                result += f", AVA {echo.aortic_valve_area} cm2"
            if echo.mitral_valve_area:
                result += f", MVA {echo.mitral_valve_area} cm2"
            if echo.pulmonary_artery_pressure:
                result += f", PA pressure {echo.pulmonary_artery_pressure} mmHg"
            if echo.impression:
                result += f"\n  Impression: {echo.impression}"
            result += "\n"
        else:
            result += "Cardiac Function: No echo data available\n"

        # Comorbidities
        history = db.query(PatientMedicalHistory)\
            .filter(PatientMedicalHistory.patient_id == patient_id)\
            .filter(PatientMedicalHistory.status == 'active')\
            .all()

        if history:
            conditions = []
            ckd_info = ""
            for h in history:
                if h.condition_type == 'allergy':
                    continue
                cond = h.condition_name
                if h.severity:
                    cond += f" ({h.severity})"
                conditions.append(cond)
                if 'ckd' in h.condition_name.lower() or 'kidney' in h.condition_name.lower():
                    ckd_info = h.condition_name
            if conditions:
                result += f"Comorbidities: {', '.join(conditions)}\n"
            if ckd_info:
                result += f"CKD Status: {ckd_info} - Renal-adjusted dosing required. Target MAP >65.\n"
        else:
            result += "Comorbidities: None documented\n"

        # Allergies
        allergies = db.query(PatientMedicalHistory)\
            .filter(PatientMedicalHistory.patient_id == patient_id)\
            .filter(PatientMedicalHistory.condition_type == 'allergy')\
            .all()
        if allergies:
            allergy_strs = []
            for a in allergies:
                s = a.condition_name
                if a.severity:
                    s += f" ({a.severity})"
                allergy_strs.append(s)
            result += f"Allergies: {', '.join(allergy_strs)}\n"
        else:
            result += "Allergies: NKDA\n"

        return result
    finally:
        db.close()


def review_preop_labs(tool_context: ToolContext, category: str = "all") -> str:
    """Review pre-operative labs from the last 7 days organized by clinical category (hematology, chemistry, coagulation, abg). Use category='all' for full panel."""
    db = SessionLocal()
    try:
        patient_id = tool_context.state.get("patient_id")
        cutoff = datetime.now() - timedelta(days=7)
        query = db.query(PatientLabResult)\
            .filter(PatientLabResult.patient_id == patient_id)\
            .filter(PatientLabResult.test_date >= cutoff)\
            .order_by(PatientLabResult.test_date.desc())

        if category != "all":
            query = query.filter(PatientLabResult.test_category == category)

        labs = query.all()
        if not labs:
            return f"No lab results found in last 7 days (category: {category})."

        categories = {}
        abnormal_count = 0
        for lab in labs:
            cat = lab.test_category or "uncategorized"
            if cat not in categories:
                categories[cat] = []
            flag = " *** ABNORMAL" if lab.is_abnormal else ""
            ref = f" (ref: {lab.reference_range})" if lab.reference_range else ""
            categories[cat].append(
                f"{lab.test_name}: {lab.result_value} {lab.result_unit or ''}{ref}{flag}"
            )
            if lab.is_abnormal:
                abnormal_count += 1

        result = f"PRE-OP LABS (last 7 days) - {len(labs)} tests, {abnormal_count} abnormal\n"
        for cat, tests in categories.items():
            result += f"\n{cat.upper()}:\n"
            for t in tests:
                result += f"  {t}\n"

        patient = db.query(Patient).filter(Patient.id == patient_id).first()
        if patient and patient.blood_type:
            result += f"\nBlood Type: {patient.blood_type}"

        return result
    finally:
        db.close()


def review_surgical_planning(tool_context: ToolContext) -> str:
    """Review all imaging studies for surgical planning: echocardiogram, coronary angiogram, carotid duplex, CT chest. Returns findings, EF, valve data, and impressions."""
    db = SessionLocal()
    try:
        patient_id = tool_context.state.get("patient_id")
        studies = db.query(PatientImaging)\
            .filter(PatientImaging.patient_id == patient_id)\
            .order_by(PatientImaging.study_date.desc())\
            .all()

        if not studies:
            return "No imaging studies available for this patient."

        result = f"SURGICAL PLANNING - IMAGING ({len(studies)} studies)\n"
        for study in studies:
            date_str = study.study_date.strftime('%Y-%m-%d') if study.study_date else 'Unknown'
            result += f"\n{study.study_type.upper()} ({date_str})"
            if study.study_name:
                result += f" - {study.study_name}"
            result += "\n"

            if study.ejection_fraction:
                result += f"  EF: {study.ejection_fraction}%\n"
            if study.aortic_valve_area:
                result += f"  Aortic Valve Area: {study.aortic_valve_area} cm2\n"
            if study.mitral_valve_area:
                result += f"  Mitral Valve Area: {study.mitral_valve_area} cm2\n"
            if study.lv_end_diastolic_diameter:
                result += f"  LVEDD: {study.lv_end_diastolic_diameter} mm\n"
            if study.lv_end_systolic_diameter:
                result += f"  LVESD: {study.lv_end_systolic_diameter} mm\n"
            if study.pulmonary_artery_pressure:
                result += f"  PA Pressure: {study.pulmonary_artery_pressure} mmHg\n"
            if study.findings:
                result += f"  Findings: {study.findings}\n"
            if study.impression:
                result += f"  Impression: {study.impression}\n"

        return result
    finally:
        db.close()


def review_medications(tool_context: ToolContext) -> str:
    """Review active medications with focus on antiplatelet and anticoagulant status for bleeding risk. Also returns drug allergies."""
    db = SessionLocal()
    try:
        patient_id = tool_context.state.get("patient_id")
        meds = db.query(PatientMedication)\
            .filter(PatientMedication.patient_id == patient_id)\
            .filter(PatientMedication.status == 'active')\
            .all()

        allergies = db.query(PatientMedicalHistory)\
            .filter(PatientMedicalHistory.patient_id == patient_id)\
            .filter(PatientMedicalHistory.condition_type == 'allergy')\
            .all()

        antiplatelet_names = [
            'aspirin', 'clopidogrel', 'plavix', 'ticagrelor', 'brilinta',
            'prasugrel', 'effient', 'ticlopidine',
        ]
        anticoagulant_names = [
            'warfarin', 'coumadin', 'heparin', 'enoxaparin', 'lovenox',
            'rivaroxaban', 'xarelto', 'apixaban', 'eliquis',
            'dabigatran', 'pradaxa', 'edoxaban', 'fondaparinux',
        ]

        high_risk = []
        other_meds = []

        for med in meds:
            med_lower = (med.medication_name or '').lower()
            generic_lower = (med.generic_name or '').lower()
            is_ap = any(ap in med_lower or ap in generic_lower for ap in antiplatelet_names)
            is_ac = any(ac in med_lower or ac in generic_lower for ac in anticoagulant_names)

            med_str = med.medication_name or 'Unknown'
            if med.dose:
                med_str += f" {med.dose}"
            if med.route:
                med_str += f" {med.route}"
            if med.frequency:
                med_str += f" {med.frequency}"
            if med.is_preoperative_hold:
                med_str += f" [HOLD {med.hold_days_before_surgery or '?'}d pre-op]"

            if is_ap or is_ac:
                tag = "ANTIPLATELET" if is_ap else "ANTICOAGULANT"
                high_risk.append(f"WARNING {tag}: {med_str}")
            else:
                other_meds.append(med_str)

        result = "MEDICATION REVIEW\n"

        if high_risk:
            result += "\nBLEEDING RISK MEDICATIONS:\n"
            for hr in high_risk:
                result += f"  {hr}\n"

        if other_meds:
            result += "\nOTHER ACTIVE MEDICATIONS:\n"
            for om in other_meds:
                result += f"  {om}\n"

        if not meds:
            result += "  No active medications documented\n"

        if allergies:
            result += "\nDRUG ALLERGIES:\n"
            for a in allergies:
                s = f"  ALLERGY: {a.condition_name}"
                if a.severity:
                    s += f" ({a.severity})"
                if a.notes:
                    s += f" - {a.notes}"
                result += s + "\n"
        else:
            result += "\nDRUG ALLERGIES: NKDA (No Known Drug Allergies)\n"

        return result
    finally:
        db.close()


def assess_graft_quality(graft_name: str, flow_ml_min: float, pi: float, target_vessel: str = "", age_years: int = None) -> str:
    """Assess coronary graft quality using flow rate and pulsatility index (PI) against evidence-based thresholds. Supports LIMA, RIMA, SVG, and Radial grafts. For graft_name, use LIMA, RIMA, SVG, or RADIAL. If voice transcription gave an unclear name like 'lemagraph', interpret it as LIMA."""
    graft_upper = graft_name.upper().strip()

    # Handle voice transcription errors in graft name
    lima_aliases = ['LEMAGRAPH', 'LEMA', 'LIMA GRAPH', 'LIMMA']
    rima_aliases = ['REMA', 'RIMA GRAPH', 'RIMMA', 'REMA GRAPH']
    if any(alias in graft_upper for alias in lima_aliases):
        graft_upper = 'LIMA'
    elif any(alias in graft_upper for alias in rima_aliases):
        graft_upper = 'RIMA'

    if 'LIMA' in graft_upper or 'RIMA' in graft_upper:
        min_flow = 15 if age_years and age_years > 70 else 20
        good_flow = 25
        max_pi = 5.0
        graft_type = "LIMA" if 'LIMA' in graft_upper else "RIMA"
    elif 'RA' in graft_upper or 'RADIAL' in graft_upper:
        min_flow = 30
        good_flow = 50
        max_pi = 4.0
        graft_type = "Radial Artery"
    else:
        min_flow = 35 if target_vessel and 'RCA' in target_vessel.upper() else 40
        good_flow = 60
        max_pi = 5.0
        graft_type = "SVG"

    flow_excellent = flow_ml_min >= good_flow
    flow_acceptable = flow_ml_min >= min_flow
    pi_ok = pi <= max_pi

    result = f"GRAFT ASSESSMENT: {graft_type} to {target_vessel.upper() if target_vessel else 'Target'}\n"
    result += f"Flow: {flow_ml_min} mL/min (threshold {min_flow}, optimal {good_flow}) | PI: {pi} (max {max_pi})\n"

    if flow_excellent and pi_ok:
        result += "EXCELLENT - Patent with good perfusion. Proceed with confidence."
    elif flow_acceptable and pi_ok:
        result += "ACCEPTABLE - Within limits. Monitor for changes."
    elif not flow_acceptable and pi_ok:
        result += f"LOW FLOW - Check for kink, twist, or competitive flow. If <{min_flow}, consider revision."
        if graft_type in ('LIMA', 'RIMA') and flow_ml_min < 15:
            result += " Low IMA flow may indicate competitive flow from native vessel with <70% stenosis."
    elif flow_acceptable and not pi_ok:
        result += f"HIGH PI ({pi} > {max_pi}) - Suggests distal resistance. Check target vessel disease or spasm."
    else:
        result += f"CRITICAL - Flow {flow_ml_min} (below {min_flow}), PI {pi} (above {max_pi}). REVISE IMMEDIATELY."

    return result


def calculate_drug_dosing(tool_context: ToolContext, drug: str, parameter: str = None, weight_kg: Optional[float] = None) -> str:
    """Calculate weight-based drug dosing for CABG surgery. Covers 19 critical drugs with exact doses and safety notes. ALWAYS use this tool instead of guessing doses. Weight defaults to the charted weight in session state; pass weight_kg only to override."""
    # Weight sourcing reconciled with the anesthesia dosing tool: explicit arg
    # overrides, else the charted weight from ADK session state (weight_kg).
    weight_kg = resolve_patient_weight(weight_kg, tool_context)
    if weight_kg is None:
        return "No patient weight available. Provide the weight, or select a patient first so the chart weight loads."
    drug_lower = drug.lower().strip()

    dosing = {
        "heparin": f"Initial: {int(300 * weight_kg)}-{int(400 * weight_kg)} U IV. Check ACT at 3 min. Target >480 sec for CPB.",
        "protamine": "1 mg per 100 U residual heparin. Give SLOWLY over 10-15 min IV. Watch for hypotension/anaphylaxis.",
        "epinephrine": f"Start 0.03-0.05 mcg/kg/min ({weight_kg * 0.03:.1f}-{weight_kg * 0.05:.1f} mcg/min). Titrate to MAP >65. Max 0.5 mcg/kg/min.",
        "norepinephrine": f"Start 0.05-0.1 mcg/kg/min ({weight_kg * 0.05:.1f}-{weight_kg * 0.1:.1f} mcg/min). Titrate to MAP >65. Max 0.5 mcg/kg/min.",
        "vasopressin": "0.01-0.04 U/min IV (NOT weight-based). No bolus. Adjunct to catecholamines for vasoplegia.",
        "dopamine": f"Inotropic: 5-10 mcg/kg/min ({int(weight_kg * 5)}-{int(weight_kg * 10)} mcg/min). Vasopressor: 10-20 mcg/kg/min. Max 20 mcg/kg/min.",
        "milrinone": f"Load 50 mcg/kg over 10 min ({int(weight_kg * 50)} mcg). Infuse 0.25-0.75 mcg/kg/min ({weight_kg * 0.25:.0f}-{weight_kg * 0.75:.0f} mcg/min). Reduce in renal failure.",
        "amiodarone": "Load 150 mg IV over 10 min. Then 1 mg/min x 6 hrs. Then 0.5 mg/min maintenance. Max 2.2 g/24 hrs.",
        "fentanyl": f"Bolus 1-2 mcg/kg ({int(weight_kg)}-{int(weight_kg * 2)} mcg). Infusion 0.5-2 mcg/kg/hr ({weight_kg * 0.5:.0f}-{weight_kg * 2:.0f} mcg/hr).",
        "succinylcholine": f"1-1.5 mg/kg IV ({int(weight_kg)}-{int(weight_kg * 1.5)} mg). Rapid sequence intubation only.",
        "nitroglycerin": f"Start 0.5 mcg/kg/min ({weight_kg * 0.5:.1f} mcg/min). Titrate q3-5min. Max 5 mcg/kg/min ({weight_kg * 5:.0f} mcg/min).",
        "esmolol": f"Load 500 mcg/kg over 1 min ({weight_kg * 0.5:.1f} mg). Infuse 50-200 mcg/kg/min ({int(weight_kg * 50)}-{int(weight_kg * 200)} mcg/min).",
        "nicardipine": "Start 5 mg/hr IV. Titrate by 2.5 mg/hr q5-15min. Max 15 mg/hr. Not weight-based.",
        "calcium chloride": "0.5-1 g IV slow push (6.8 mEq Ca++ per gram). Central line preferred. For hyperkalemia or low CO.",
        "calcium gluconate": "1-3 g IV over 10-20 min (4.65 mEq Ca++ per gram). Safe via peripheral IV.",
        "magnesium": f"1-2 g IV over 15-30 min. AFib prophylaxis post-CPB. Target Mg >2.0 mEq/L.",
        "lidocaine": f"Load 1-1.5 mg/kg ({int(weight_kg)}-{int(weight_kg * 1.5)} mg). Infuse 1-4 mg/min. For VT/VF. Reduce in liver failure.",
        "labetalol": "10-20 mg IV q10min. Max 300 mg total. For hypertensive emergencies. Avoid if EF <30% or bradycardia.",
        "atropine": "0.5 mg IV. Repeat q3-5min. Max 3 mg total. For symptomatic bradycardia.",
        "tranexamic acid": f"1 g IV over 10 min (or 10 mg/kg = {int(weight_kg * 10)} mg). Antifibrinolytic. Give before CPB. Reduce in CKD.",
    }

    for key, value in dosing.items():
        if key in drug_lower:
            return f"DRUG DOSING - {drug.upper()} (patient {weight_kg} kg):\n{value}"

    available = ', '.join(sorted(dosing.keys()))
    return f"Drug '{drug}' not in calculator. Available: {available}"


def interpret_hemodynamics(sbp: float, dbp: float, hr: int, ci: float = None, cvp: float = None, pao2: float = None, cardiac_output: float = None) -> str:
    """Interpret hemodynamic values with clinical assessment and action items. Takes user-provided values (NOT database). Calculates MAP, SVR, and rate-pressure product."""
    map_val = (sbp + 2 * dbp) / 3

    issues = []
    actions = []

    # Blood pressure
    if sbp < 80:
        issues.append("CRITICAL HYPOTENSION (SBP <80)")
        actions.append("URGENT: Increase vasopressor. Rule out bleeding, tamponade, graft kink.")
    elif sbp < 90:
        issues.append("LOW BP (SBP 80-90)")
        actions.append("Titrate vasopressor. Check CVP for volume status.")
    elif sbp > 160:
        issues.append("SEVERE HYPERTENSION (SBP >160)")
        actions.append("Nicardipine 5-15 mg/hr or labetalol 10-20 mg IV. Risk of anastomotic bleeding.")
    elif sbp > 140:
        issues.append("HYPERTENSION (SBP >140)")
        actions.append("Reduce vasopressor. Consider nicardipine or labetalol.")

    # Heart rate
    if hr < 50:
        issues.append("BRADYCARDIA (HR <50)")
        actions.append("Atropine 0.5 mg IV. Consider temporary pacing.")
    elif hr > 150:
        issues.append("SEVERE TACHYCARDIA (HR >150)")
        actions.append("URGENT: Rule out AFib, VT. Amiodarone 150 mg IV. Check electrolytes.")
    elif hr > 120:
        issues.append("TACHYCARDIA (HR >120)")
        actions.append("Deepen sedation. Rule out pain, hypovolemia, anemia.")

    # Cardiac index
    if ci is not None:
        if ci < 1.8:
            issues.append(f"CRITICAL LOW CI ({ci} L/min/m2)")
            actions.append("IABP consideration. Escalate inotropes. Rule out graft failure.")
        elif ci < 2.2:
            issues.append(f"LOW CI ({ci} L/min/m2)")
            actions.append("Increase inotrope. Consider milrinone if not started.")

    # CVP
    if cvp is not None:
        if cvp < 5:
            issues.append(f"LOW CVP ({cvp})")
            actions.append("Volume bolus 250-500 mL crystalloid.")
        elif cvp > 18:
            issues.append(f"HIGH CVP ({cvp})")
            actions.append("URGENT: Rule out tamponade, RV failure, tension pneumothorax.")
        elif cvp > 15:
            issues.append(f"ELEVATED CVP ({cvp})")
            actions.append("Rule out RV failure, volume overload.")

    # Oxygenation
    if pao2 is not None and pao2 < 60:
        issues.append(f"HYPOXEMIA (PaO2 {pao2})")
        actions.append("FiO2 100%. Check ventilation. Rule out pneumothorax.")

    # SVR calculation
    svr_text = ""
    if cardiac_output is not None and cardiac_output > 0 and cvp is not None:
        svr = ((map_val - cvp) / cardiac_output) * 80
        svr_text = f" | SVR: {svr:.0f} dyn-s/cm5"
        if svr < 800:
            issues.append(f"LOW SVR ({svr:.0f}) - Vasoplegia")
            actions.append("Vasopressin 0.01-0.04 U/min. Norepinephrine if needed.")
        elif svr > 1400:
            issues.append(f"HIGH SVR ({svr:.0f})")
            actions.append("Afterload reduction: NTG or nicardipine. May improve CO.")

    # Rate-pressure product
    rpp = hr * sbp
    rpp_warning = ""
    if rpp > 12000:
        rpp_warning = f" | RPP {rpp} (HIGH - elevated myocardial O2 demand)"
        actions.append("Reduce HR or SBP to lower myocardial oxygen consumption.")

    severity = "STABLE" if len(issues) == 0 else "CONCERNING" if len(issues) <= 2 else "CRITICAL"
    summary = f"HEMODYNAMIC ASSESSMENT: {severity}\n"
    summary += f"MAP {map_val:.0f} mmHg | HR {hr}/min | BP {sbp}/{dbp}{svr_text}{rpp_warning}\n"

    if issues:
        summary += "\nFINDINGS:\n"
        for issue in issues:
            summary += f"  {issue}\n"
        summary += "\nACTIONS:\n"
        for action in actions:
            summary += f"  {action}\n"
    else:
        summary += "\nAll parameters within target range."

    return summary


def ask_user_for_value(parameter_name: str, reason: str) -> str:
    """Request a specific clinical value from the user that is not in the database. Use for ALL real-time intra-operative data: current vitals, ACT, temperature, bypass parameters, chest tube output."""
    return f"NEED INPUT: Please provide {parameter_name}. Reason: {reason}"


def emergency_reference(clinical_scenario: str) -> str:
    """Rapid evidence-based protocol lookup for OR emergencies and critical CABG scenarios. Covers 13 scenarios including protamine reaction, tamponade, and air embolism."""
    scenarios = {
        "st change": "ST elevation: Check graft patency immediately. 12-lead ECG. NTG 50-100 mcg IV. Reposition heart. Prepare for revision if new changes persist >10 min.",
        "low ci": "Low CI post-CPB: 1) Ensure rewarming >36C. 2) Milrinone 0.375-0.75 mcg/kg/min. 3) Epi 0.03-0.05 mcg/kg/min. 4) IABP if CI <1.8 despite inotropes.",
        "hypertension": "Post-CPB HTN: Nicardipine 5-15 mg/hr OR labetalol 10-20 mg IV. Target SBP 100-130. Risk: anastomotic bleeding.",
        "hvr": "Hyperdynamic ventricular response: Deepen anesthesia. Rule out hypoxia/hypercarbia. Esmolol 500 mcg/kg load then 50-200 mcg/kg/min.",
        "fibrillation": "AFib post-CPB: 1) Correct K+ >4.0, Mg2+ >2.0. 2) Amiodarone 150 mg IV over 10 min. 3) If unstable (MAP <50), synchronized cardioversion 120-200J.",
        "afib": "AFib post-CPB: 1) Correct K+ >4.0, Mg2+ >2.0. 2) Amiodarone 150 mg IV over 10 min. 3) If unstable (MAP <50), synchronized cardioversion 120-200J.",
        "graft thrombosis": "Acute graft failure: Check flow immediately. Rule out kink/clamp/twist. If thrombosed: urokinase or TPA instillation. Prepare for urgent revision.",
        "septal bleeding": "Septal bleeding post-CPB: Direct pressure. Electrocautery. Check ACT <130. Protamine if needed.",
        "protamine reaction": "STOP protamine immediately. Epi 10-20 mcg IV (up to 100 mcg). Fluids wide open. Hydrocortisone 100 mg IV. Diphenhydramine 50 mg. May need to return to CPB.",
        "tamponade": "Immediate re-sternotomy. Volume resuscitate aggressively. Epi 10-50 mcg IV. Avoid positive pressure ventilation. Signs: equalized filling pressures, hypotension, JVD.",
        "air embolism": "1) Trendelenburg. 2) Flood field with saline. 3) Aspirate via needle vent in aorta. 4) FiO2 100%. 5) If massive: return to CPB.",
        "massive hemorrhage": "1) Activate MTP. 2) TXA 1g IV. 3) Target fibrinogen >200. 4) Surgical hemostasis. 5) pRBC:FFP:PLT ratio 1:1:1. 6) rFVIIa as last resort.",
        "pacing": "1) Check wire connections and polarity. 2) Increase output to max. 3) Check threshold (<5 mA). 4) Reposition wires. 5) External pads as backup. 6) Atropine 0.5 mg bridge.",
        "malignant hyperthermia": "1) STOP triggers (volatiles, succinylcholine). 2) Dantrolene 2.5 mg/kg IV (repeat q5min, max 10 mg/kg). 3) Ice packs. 4) Hyperventilate. 5) Treat hyperkalemia.",
    }

    scenario_lower = clinical_scenario.lower().strip()
    for key, value in scenarios.items():
        if key in scenario_lower:
            return f"EMERGENCY PROTOCOL - {clinical_scenario.upper()}:\n{value}"

    available = ', '.join(sorted(scenarios.keys()))
    return f"Scenario '{clinical_scenario}' not found. Available: {available}"


def assess_cpb_separation(tool_context: ToolContext, current_temperature: float = None, current_hr: int = None, current_map: int = None, current_rhythm: str = None, current_spo2: int = None) -> str:
    """Assess CPB separation readiness using hybrid approach: database labs for baseline + user-provided real-time vitals. Pass current vitals as parameters; use ask_user_for_value first if not available."""
    db = SessionLocal()
    try:
        patient_id = tool_context.state.get("patient_id")
        checklist = []
        all_met = True

        # Real-time vitals (user-provided)
        if current_temperature is not None:
            ok = current_temperature >= 36.0
            checklist.append(f"Temperature: {current_temperature}C (target >=36.0) - {'MET' if ok else 'NOT MET'}")
            if not ok:
                all_met = False
        else:
            checklist.append("Temperature: NOT PROVIDED - use ask_user_for_value")
            all_met = False

        if current_hr is not None:
            ok = 50 <= current_hr <= 120
            checklist.append(f"Heart Rate: {current_hr} bpm (target 50-120) - {'MET' if ok else 'NOT MET'}")
            if not ok:
                all_met = False
        else:
            checklist.append("Heart Rate: NOT PROVIDED")
            all_met = False

        if current_map is not None:
            ok = current_map >= 65
            checklist.append(f"MAP: {current_map} mmHg (target >=65) - {'MET' if ok else 'NOT MET'}")
            if not ok:
                all_met = False
        else:
            checklist.append("MAP: NOT PROVIDED")
            all_met = False

        if current_spo2 is not None:
            ok = current_spo2 >= 95
            checklist.append(f"SpO2: {current_spo2}% (target >=95) - {'MET' if ok else 'NOT MET'}")
            if not ok:
                all_met = False

        if current_rhythm is not None:
            ok = current_rhythm.lower() in ['nsr', 'sinus', 'normal sinus', 'normal sinus rhythm', 'paced', 'av paced']
            checklist.append(f"Rhythm: {current_rhythm} - {'MET' if ok else 'EVALUATE'}")
            if not ok:
                all_met = False

        # Database labs (baseline)
        recent_labs = db.query(PatientLabResult)\
            .filter(PatientLabResult.patient_id == patient_id)\
            .order_by(PatientLabResult.test_date.desc())\
            .limit(30)\
            .all()

        k_checked = False
        lac_checked = False
        for lab in recent_labs:
            test_lower = lab.test_name.lower()
            try:
                val = float(lab.result_value)
            except (ValueError, TypeError):
                continue
            if 'potassium' in test_lower and not k_checked:
                ok = 3.5 <= val <= 5.0
                checklist.append(f"K+: {val} mmol/L (target 3.5-5.0) - {'MET' if ok else 'NOT MET'}")
                if not ok:
                    all_met = False
                k_checked = True
            if 'lactate' in test_lower and not lac_checked:
                ok = val < 2.0
                checklist.append(f"Lactate: {val} mmol/L (target <2.0) - {'MET' if ok else 'NOT MET'}")
                if not ok:
                    all_met = False
                lac_checked = True

        result = f"CPB SEPARATION READINESS\nStatus: {'READY' if all_met else 'NOT READY'}\n\n"
        for item in checklist:
            marker = "+" if "MET" in item and "NOT MET" not in item else "-"
            result += f"  [{marker}] {item}\n"

        if all_met:
            result += "\nProceed with separation trial under close monitoring."
        else:
            result += "\nAddress unmet criteria before separation attempt."

        return result
    finally:
        db.close()


def assess_bleeding(chest_tube_output_ml: float, hours: float, platelet_count: float = None, inr: float = None, fibrinogen: float = None, hematocrit: float = None) -> str:
    """Assess post-CPB bleeding with severity classification, coagulation analysis, transfusion recommendations, and re-exploration criteria."""
    rate = chest_tube_output_ml / hours if hours > 0 else 0

    result = f"BLEEDING ASSESSMENT\n"
    result += f"Chest tube: {chest_tube_output_ml:.0f} mL / {hours:.1f} hrs = {rate:.0f} mL/hr\n\n"

    if rate > 400:
        result += "SEVERITY: CRITICAL (>400 mL/hr)\nACTION: Immediate surgical re-exploration.\n"
    elif rate > 200:
        result += "SEVERITY: SEVERE (200-400 mL/hr)\nACTION: Prepare for re-exploration. Optimize coagulation.\n"
    elif rate > 100:
        result += "SEVERITY: MODERATE (100-200 mL/hr)\nACTION: Optimize coag factors. Recheck in 1 hour.\n"
    else:
        result += "SEVERITY: ACCEPTABLE (<100 mL/hr)\nACTION: Continue monitoring.\n"

    coag_issues = []
    transfusions = []

    if platelet_count is not None:
        if platelet_count < 50:
            coag_issues.append(f"Critical thrombocytopenia (PLT {platelet_count}k)")
            transfusions.append("Platelets: 1 unit apheresis STAT")
        elif platelet_count < 100 and rate > 100:
            coag_issues.append(f"Low platelets with bleeding (PLT {platelet_count}k)")
            transfusions.append("Platelets: 1 unit apheresis")

    if inr is not None:
        if inr > 2.0:
            coag_issues.append(f"Critical coagulopathy (INR {inr})")
            transfusions.append("FFP: 2-4 units STAT")
        elif inr > 1.5 and rate > 100:
            coag_issues.append(f"Elevated INR with bleeding (INR {inr})")
            transfusions.append("FFP: 2 units")

    if fibrinogen is not None:
        if fibrinogen < 150:
            coag_issues.append(f"Low fibrinogen ({fibrinogen} mg/dL)")
            transfusions.append("Cryoprecipitate: 10 units")
        elif fibrinogen < 200 and rate > 100:
            coag_issues.append(f"Borderline fibrinogen ({fibrinogen} mg/dL)")
            transfusions.append("Cryoprecipitate: 5-10 units")

    if hematocrit is not None:
        if hematocrit < 21:
            transfusions.append(f"pRBC: 2 units STAT (Hct {hematocrit}%)")
        elif hematocrit < 24:
            transfusions.append(f"pRBC: 1-2 units (Hct {hematocrit}%)")

    if coag_issues:
        result += "\nCOAGULATION ISSUES:\n"
        for ci in coag_issues:
            result += f"  {ci}\n"

    if transfusions:
        result += "\nTRANSFUSION RECOMMENDATIONS:\n"
        for t in transfusions:
            result += f"  {t}\n"

    if rate > 400 or (rate > 200 and not coag_issues):
        result += "\nRE-EXPLORATION CRITERIA MET: High output without coagulopathy suggests surgical bleeding source."

    return result


def screen_complications(tool_context: ToolContext, current_rhythm: str = None, current_temperature: float = None, chest_tube_output_ml_hr: float = None) -> str:
    """Post-operative complication screening for AFib, AKI, bleeding, and infection. Uses database lab trends + user-provided current observations."""
    db = SessionLocal()
    try:
        patient_id = tool_context.state.get("patient_id")
        complications = []

        recent_labs = db.query(PatientLabResult)\
            .filter(PatientLabResult.patient_id == patient_id)\
            .order_by(PatientLabResult.test_date.desc())\
            .limit(40)\
            .all()

        # Organize labs by name for trending
        lab_values = {}
        for lab in recent_labs:
            name = lab.test_name.lower()
            try:
                val = float(lab.result_value)
            except (ValueError, TypeError):
                continue
            if name not in lab_values:
                lab_values[name] = []
            lab_values[name].append({"value": val, "date": lab.test_date})

        # 1. AFib
        if current_rhythm and 'afib' in current_rhythm.lower():
            k_vals = lab_values.get('potassium', [])
            mg_vals = lab_values.get('magnesium', [])
            k_text = f"K+ {k_vals[0]['value']}" if k_vals else "K+ unknown"
            mg_text = f"Mg {mg_vals[0]['value']}" if mg_vals else "Mg unknown"
            complications.append(
                f"ATRIAL FIBRILLATION - {k_text}, {mg_text}. "
                "Correct electrolytes first. Amiodarone 150 mg IV if rate >110."
            )

        # 2. AKI (creatinine trend)
        cr_vals = lab_values.get('creatinine', [])
        if len(cr_vals) >= 2:
            latest = cr_vals[0]['value']
            baseline = cr_vals[-1]['value']
            rise = latest - baseline
            pct = (rise / baseline * 100) if baseline > 0 else 0
            if rise >= 0.3 or pct >= 50:
                stage = "Stage 1" if rise < 0.5 else "Stage 2" if rise < 1.0 else "Stage 3"
                complications.append(
                    f"ACUTE KIDNEY INJURY ({stage}) - Cr {baseline:.1f} -> {latest:.1f} "
                    f"(+{rise:.1f}, {pct:.0f}%). Maintain MAP >65. Avoid nephrotoxins. Monitor UOP."
                )

        # 3. Bleeding (Hgb trend + chest tube)
        hgb_vals = lab_values.get('hemoglobin', [])
        if len(hgb_vals) >= 2:
            latest_hgb = hgb_vals[0]['value']
            prev_hgb = hgb_vals[-1]['value']
            drop = prev_hgb - latest_hgb
            if drop >= 2.0:
                complications.append(
                    f"BLEEDING - Hgb {prev_hgb:.1f} -> {latest_hgb:.1f} (drop {drop:.1f} g/dL). "
                    "Check chest tubes. Transfuse if Hgb <7."
                )

        if chest_tube_output_ml_hr is not None and chest_tube_output_ml_hr > 200:
            complications.append(
                f"EXCESSIVE DRAINAGE - {chest_tube_output_ml_hr:.0f} mL/hr. "
                "Evaluate surgical bleeding vs coagulopathy."
            )

        # 4. Infection
        if current_temperature is not None and current_temperature > 38.3:
            wbc_vals = lab_values.get('wbc', lab_values.get('white blood cell', []))
            wbc_text = f"WBC {wbc_vals[0]['value']}" if wbc_vals else "WBC unknown"
            complications.append(
                f"FEVER ({current_temperature}C) - {wbc_text}. "
                "Blood cultures. Check wound. Broad-spectrum antibiotics if sepsis suspected."
            )

        result = "POST-OP COMPLICATION SCREENING\n"
        if complications:
            result += f"{len(complications)} potential complication(s) detected:\n\n"
            for i, comp in enumerate(complications, 1):
                result += f"  {i}. {comp}\n"
        else:
            result += "No complications detected. Continue standard monitoring."

        return result
    finally:
        db.close()
