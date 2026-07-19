# backend/knowledge/anesthesia_knowledge.py
"""
Anesthesia Knowledge Base for Cardiac Surgery
Complete drug database, protocols, and clinical guidelines
"""

# ==================== ANESTHESIA DRUGS ====================

ANESTHESIA_DRUGS = {
    "induction_agents": {
        "propofol": {
            "name": "Propofol",
            "class": "Induction Agent",
            "mechanism": "GABA-A receptor agonist",
            "induction_dose": "1-2.5 mg/kg IV",
            "maintenance_dose": "25-75 mcg/kg/min infusion",
            "onset": "30-45 seconds",
            "duration": "5-10 minutes",
            "advantages": [
                "Smooth induction",
                "Antiemetic properties",
                "Rapid recovery"
            ],
            "disadvantages": [
                "Myocardial depression",
                "Vasodilation (hypotension)",
                "Pain on injection"
            ],
            "contraindications": [
                "Egg or soy allergy",
                "Severe hemodynamic instability",
                "Hypovolemia"
            ],
            "cardiac_considerations": {
                "reduced_ef": "Reduce dose by 30-50% if EF <40%",
                "elderly": "Start at lower end of dose range",
                "hypovolemia": "Consider alternative agent (etomidate)"
            },
            "monitoring": "Watch for hypotension, have vasopressor ready"
        },
        
        "etomidate": {
            "name": "Etomidate",
            "class": "Induction Agent",
            "mechanism": "GABA-A receptor agonist",
            "dose": "0.2-0.4 mg/kg IV",
            "onset": "30-60 seconds",
            "duration": "3-5 minutes",
            "advantages": [
                "Minimal cardiovascular depression",
                "Maintains BP and CO",
                "Ideal for unstable patients"
            ],
            "disadvantages": [
                "Adrenal suppression (single dose usually OK)",
                "Myoclonus",
                "Nausea/vomiting"
            ],
            "contraindications": [
                "Sepsis (avoid due to adrenal suppression)",
                "Known adrenal insufficiency"
            ],
            "cardiac_considerations": {
                "reduced_ef": "Drug of choice for EF <35%",
                "shock": "Preferred in cardiogenic shock",
                "valvular_disease": "Excellent choice for severe AS/MS"
            }
        },
        
        "ketamine": {
            "name": "Ketamine",
            "class": "Induction Agent / Analgesic",
            "mechanism": "NMDA receptor antagonist",
            "dose": "1-2 mg/kg IV (induction), 0.5-1 mg/kg (analgesia)",
            "onset": "30-60 seconds",
            "duration": "10-20 minutes",
            "advantages": [
                "Maintains blood pressure",
                "Bronchodilation",
                "Analgesic properties",
                "Preserves airway reflexes"
            ],
            "disadvantages": [
                "Increased myocardial O2 consumption",
                "Hallucinations/emergence delirium",
                "Increased ICP"
            ],
            "contraindications": [
                "Severe coronary disease with active ischemia",
                "Uncontrolled hypertension",
                "Increased intracranial pressure"
            ],
            "cardiac_considerations": {
                "caution": "Use with caution in severe CAD",
                "benefit": "Useful in right heart failure, pulmonary hypertension"
            }
        }
    },
    
    "opioids": {
        "fentanyl": {
            "name": "Fentanyl",
            "class": "Synthetic Opioid",
            "mechanism": "Mu opioid receptor agonist",
            "dose_ranges": {
                "analgesia": "1-2 mcg/kg IV",
                "balanced_anesthesia": "2-20 mcg/kg IV",
                "cardiac_anesthesia": "50-100 mcg/kg IV (high dose)"
            },
            "onset": "1-2 minutes",
            "duration": "30-60 minutes",
            "advantages": [
                "Hemodynamically stable",
                "No histamine release",
                "Blunts stress response"
            ],
            "disadvantages": [
                "Respiratory depression",
                "Chest wall rigidity (high doses)",
                "Bradycardia"
            ],
            "cardiac_dosing": {
                "cabg": "Total dose 50-100 mcg/kg divided: 50% at induction, 50% during case",
                "reduced_ef": "Safe even with low EF",
                "example": "For 80kg patient: Total 4000-8000 mcg (4-8 mg)"
            }
        },
        
        "sufentanil": {
            "name": "Sufentanil",
            "class": "Synthetic Opioid",
            "dose": "5-30 mcg/kg IV",
            "onset": "1-3 minutes",
            "potency": "5-10x more potent than fentanyl",
            "cardiac_use": "Preferred for cardiac surgery in some centers"
        },
        
        "remifentanil": {
            "name": "Remifentanil",
            "class": "Synthetic Opioid",
            "dose": "0.5-1 mcg/kg bolus, 0.05-2 mcg/kg/min infusion",
            "onset": "1 minute",
            "duration": "3-10 minutes (ultra-short)",
            "advantage": "Predictable offset regardless of infusion duration",
            "cardiac_use": "Useful for fast-track cardiac anesthesia"
        }
    },
    
    "muscle_relaxants": {
        "rocuronium": {
            "name": "Rocuronium",
            "class": "Non-depolarizing NMBD",
            "dose": "0.6-1.2 mg/kg IV",
            "onset": "60-90 seconds (dose-dependent)",
            "duration": "30-45 minutes",
            "reversal": "Sugammadex 2-4 mg/kg",
            "advantages": [
                "Fast onset",
                "Reliable",
                "Reversible with sugammadex"
            ],
            "cardiac_use": "First-line for cardiac surgery"
        },
        
        "vecuronium": {
            "name": "Vecuronium",
            "dose": "0.08-0.1 mg/kg IV",
            "onset": "2-3 minutes",
            "duration": "25-40 minutes",
            "advantages": [
                "No histamine release",
                "Hemodynamically neutral",
                "Excellent for cardiac cases"
            ]
        },
        
        "cisatracurium": {
            "name": "Cisatracurium",
            "dose": "0.15-0.2 mg/kg IV",
            "onset": "3-5 minutes",
            "duration": "40-60 minutes",
            "advantages": [
                "Hoffman elimination (organ-independent)",
                "Good for renal/hepatic dysfunction"
            ]
        }
    },
    
    "vasopressors": {
        "phenylephrine": {
            "name": "Phenylephrine",
            "class": "Pure alpha-1 agonist",
            "bolus_dose": "50-200 mcg IV",
            "infusion": "0.5-3 mcg/kg/min",
            "onset": "1-2 minutes",
            "duration": "15-20 minutes",
            "effect": "Increases SVR, minimal effect on HR (may reflex bradycardia)",
            "use_cases": [
                "Hypotension with adequate cardiac output",
                "During induction",
                "First-line for anesthetic-induced hypotension"
            ],
            "cardiac_dosing": {
                "typical": "100 mcg boluses PRN",
                "infusion_start": "30-50 mcg/min, titrate to MAP >65"
            }
        },
        
        "ephedrine": {
            "name": "Ephedrine",
            "class": "Mixed alpha and beta agonist",
            "dose": "5-25 mg IV",
            "onset": "1-2 minutes",
            "duration": "10-60 minutes",
            "effect": "Increases BP and HR",
            "use": "Hypotension with bradycardia",
            "caution": "Tachyphylaxis with repeated doses"
        },
        
        "norepinephrine": {
            "name": "Norepinephrine",
            "class": "Alpha and beta-1 agonist",
            "infusion": "0.05-2 mcg/kg/min",
            "effect": "Increases SVR and inotropy",
            "use_cases": [
                "Vasopressor of choice in distributive shock",
                "Post-CPB vasodilation",
                "Severe hypotension"
            ],
            "cardiac_dosing": {
                "start": "0.05 mcg/kg/min (4 mcg/min for 80kg)",
                "titrate": "To MAP >65 mmHg",
                "max": "Usually <0.5 mcg/kg/min"
            }
        },
        
        "epinephrine": {
            "name": "Epinephrine",
            "class": "Alpha and beta agonist",
            "cardiac_arrest": "1 mg IV every 3-5 minutes",
            "infusion": "0.01-0.5 mcg/kg/min",
            "effects": {
                "low_dose": "Beta effects (inotropy, chronotropy)",
                "high_dose": "Alpha effects (vasoconstriction)"
            },
            "use_cases": [
                "Cardiac arrest",
                "Anaphylaxis",
                "Severe cardiogenic shock",
                "Post-CPB low cardiac output"
            ]
        },
        
        "vasopressin": {
            "name": "Vasopressin",
            "class": "V1 receptor agonist",
            "cardiac_arrest": "40 units IV (single dose)",
            "infusion": "0.01-0.04 units/min",
            "use": "Refractory hypotension, catecholamine-resistant shock",
            "advantage": "No tachycardia, coronary vasodilation"
        }
    },
    
    "inotropes": {
        "dobutamine": {
            "name": "Dobutamine",
            "class": "Beta-1 agonist",
            "infusion": "2.5-20 mcg/kg/min",
            "effect": "Increases cardiac contractility and CO",
            "use": "Low cardiac output post-CPB",
            "caution": "May cause tachycardia, arrhythmias"
        },
        
        "milrinone": {
            "name": "Milrinone",
            "class": "Phosphodiesterase-3 inhibitor",
            "loading": "50 mcg/kg over 10 minutes (optional)",
            "infusion": "0.375-0.75 mcg/kg/min",
            "effects": [
                "Positive inotropy",
                "Vasodilation (afterload reduction)",
                "Lusitropic (improves diastolic function)"
            ],
            "use_cases": [
                "Low cardiac output with high SVR",
                "Right ventricular failure",
                "Pulmonary hypertension"
            ],
            "advantage": "No tachycardia, works in beta-blocked patients"
        }
    },
    
    "cardiac_drugs": {
        "nitroglycerin": {
            "name": "Nitroglycerin",
            "class": "Nitrate vasodilator",
            "infusion": "0.5-10 mcg/kg/min",
            "effects": "Venodilation > arterial dilation, coronary vasodilation",
            "use_cases": [
                "Myocardial ischemia",
                "Hypertension",
                "Preload reduction in CHF"
            ],
            "titration": "Start 0.5 mcg/kg/min, increase q3-5min to effect"
        },
        
        "esmolol": {
            "name": "Esmolol",
            "class": "Ultra-short acting beta blocker",
            "loading": "500 mcg/kg over 1 minute",
            "infusion": "50-300 mcg/kg/min",
            "onset": "1-2 minutes",
            "duration": "10-20 minutes after stopping",
            "use_cases": [
                "Control tachycardia and hypertension",
                "Prevent myocardial ischemia",
                "Atrial fibrillation rate control"
            ]
        }
    }
}

# ==================== ANESTHESIA PROTOCOLS ====================

CABG_ANESTHESIA_PROTOCOL = {
    "preoperative_assessment": {
        "cardiac_evaluation": [
            "LVEF (normal >55%, reduced <40%)",
            "Valvular pathology",
            "Pulmonary artery pressure",
            "Recent MI (<6 months = high risk)"
        ],
        "risk_stratification": {
            "low_risk": "ASA II-III, EF >50%, elective",
            "moderate_risk": "ASA III-IV, EF 35-50%, urgent",
            "high_risk": "ASA IV-V, EF <35%, emergent, cardiogenic shock"
        },
        "lab_requirements": [
            "CBC (Hgb >10 g/dL preferred)",
            "Coagulation (PT, aPTT, platelet count >100k)",
            "Chemistry (K+ 3.5-5.0, Cr <2.0)",
            "Cardiac enzymes if recent ACS"
        ]
    },
    
    "premedication": {
        "standard": "Midazolam 1-2 mg IV in holding area",
        "anxious_patient": "Midazolam 2-5 mg IV",
        "avoid": "Heavy premedication in severe AS or unstable angina"
    },
    
    "monitoring": {
        "standard": [
            "ECG (5-lead with ST segment analysis)",
            "Pulse oximetry",
            "Capnography",
            "Non-invasive BP"
        ],
        "invasive": [
            "Arterial line (radial, femoral if needed) - BEFORE induction",
            "Central venous line (internal jugular or subclavian)",
            "PA catheter (if EF <30% or pulmonary hypertension)",
            "TEE (transesophageal echocardiography) - essential"
        ],
        "temperature": "Core temperature (esophageal or bladder)",
        "urine_output": "Foley catheter"
    },
    
    "induction_sequence": {
        "step_1": {
            "action": "Preoxygenation",
            "details": "100% O2 for 3-5 minutes, target EtO2 >90%"
        },
        "step_2": {
            "action": "Opioid loading",
            "options": [
                "Fentanyl 10-20 mcg/kg IV (high dose cardiac)",
                "Sufentanil 5-10 mcg/kg IV",
                "Remifentanil 1 mcg/kg bolus + 0.5-1 mcg/kg/min infusion"
            ]
        },
        "step_3": {
            "action": "Induction agent",
            "choice_based_on_ef": {
                "ef_>_50%": "Propofol 1-2 mg/kg",
                "ef_35-50%": "Propofol 0.5-1 mg/kg OR Etomidate 0.2-0.3 mg/kg",
                "ef_<_35%": "Etomidate 0.2-0.3 mg/kg (preferred)"
            }
        },
        "step_4": {
            "action": "Muscle relaxant",
            "options": [
                "Rocuronium 1 mg/kg (fast onset)",
                "Vecuronium 0.1 mg/kg (slower, very stable)"
            ]
        },
        "step_5": {
            "action": "Intubation",
            "timing": "After muscle relaxant onset (rocuronium: 60s, vecuronium: 2-3min)"
        }
    },
    
    "maintenance": {
        "volatile_agent": {
            "options": [
                "Sevoflurane 0.5-2% (most common)",
                "Isoflurane 0.5-1.5%",
                "Desflurane 2-6%"
            ],
            "reduced_ef": "Use lower concentrations (0.5-1 MAC) if EF <40%",
            "avoid_high_dose": "High MAC suppresses myocardium"
        },
        "opioid_infusion": [
            "Fentanyl 1-5 mcg/kg/hr",
            "Remifentanil 0.05-2 mcg/kg/min (if using TIVA)"
        ],
        "additional_analgesia": "Consider ketamine 0.25-0.5 mg/kg/hr for opioid sparing"
    },
    
    "hemodynamic_goals": {
        "map": "60-80 mmHg (adjust based on baseline)",
        "heart_rate": "60-80 bpm (avoid tachycardia - increases MVO2)",
        "cvp": "8-12 mmHg (guide fluid therapy)",
        "cardiac_index": ">2.2 L/min/m²",
        "svo2": ">65% (adequate oxygen delivery)"
    },
    
    "cpb_management": {
        "pre_cpb": {
            "heparin": "300-400 units/kg IV",
            "act_target": ">480 seconds (>500s if on antiplatelet drugs)",
            "verification": "Check ACT 3-5 minutes after heparin"
        },
        "on_cpb": {
            "anesthesia": "Volatile agent via CPB circuit OR propofol infusion",
            "additional_doses": "Fentanyl boluses PRN, muscle relaxant PRN",
            "monitoring": "EEG/BIS for depth if TIVA"
        },
        "separation": {
            "readiness_criteria": [
                "Temperature >36°C",
                "K+ 3.5-5.0 mEq/L",
                "Hct >25%",
                "Adequate cardiac contractility on TEE",
                "Stable rhythm (NSR or paced)"
            ],
            "inotrope_selection": {
                "low_co_high_svr": "Milrinone",
                "low_co_low_svr": "Epinephrine or Norepinephrine",
                "right_ventricular_failure": "Milrinone + inhaled NO"
            }
        },
        "reversal": {
            "protamine": "1:1 ratio to total heparin (e.g., 300 units heparin = 3 mg protamine per kg)",
            "rate": "Slow infusion over 10-15 minutes",
            "watch_for": "Hypotension, pulmonary hypertension, anaphylaxis"
        }
    }
}

# ==================== ASA CLASSIFICATION ====================

ASA_CLASSIFICATION = {
    "ASA_I": {
        "definition": "Normal healthy patient",
        "examples": "No organic, physiologic, or psychiatric disturbance",
        "cardiac_examples": "Rare in cardiac surgery"
    },
    "ASA_II": {
        "definition": "Mild systemic disease",
        "examples": "Well-controlled HTN, mild obesity, smoker",
        "cardiac_examples": "Stable angina, prior MI >6 months"
    },
    "ASA_III": {
        "definition": "Severe systemic disease",
        "examples": "Poorly controlled HTN/DM, morbid obesity, COPD",
        "cardiac_examples": "Stable angina on meds, EF 35-50%, moderate valve disease"
    },
    "ASA_IV": {
        "definition": "Severe systemic disease that is constant threat to life",
        "examples": "Recent MI, unstable angina, severe valve disease",
        "cardiac_examples": "Unstable angina, EF <35%, severe AS, cardiogenic shock"
    },
    "ASA_V": {
        "definition": "Moribund patient not expected to survive without operation",
        "examples": "Ruptured AAA, massive PE, multi-organ failure",
        "cardiac_examples": "Acute STEMI with cardiogenic shock requiring emergent CABG"
    }
}

# ==================== EMERGENCY PROTOCOLS ====================

EMERGENCY_PROTOCOLS = {
    "hypotension": {
        "definition": "MAP <60 mmHg or SBP <90 mmHg",
        "immediate_actions": [
            "1. Reduce volatile anesthetic",
            "2. IV fluid bolus (250-500 mL)",
            "3. Phenylephrine 100 mcg IV bolus",
            "4. Assess: Check cardiac contractility on TEE"
        ],
        "differential": {
            "vasodilation": "Anesthetic overdose → Phenylephrine",
            "hypovolemia": "Bleeding, third-spacing → Fluids, blood products",
            "cardiac_dysfunction": "Low EF, ischemia → Inotropes (dobutamine, epinephrine)",
            "tamponade": "Post-CPB → Surgical re-exploration"
        }
    },
    
    "hypertension": {
        "definition": "MAP >90 mmHg or >20% above baseline",
        "actions": [
            "1. Deepen anesthesia (increase volatile or propofol)",
            "2. Fentanyl 50-100 mcg IV bolus",
            "3. If persistent: Nitroglycerin 0.5-1 mcg/kg/min",
            "4. Beta blocker (esmolol) if tachycardic"
        ],
        "avoid": "Sudden BP drops (risk of coronary hypoperfusion)"
    },
    
    "tachycardia": {
        "definition": "HR >100 bpm",
        "causes": [
            "Light anesthesia",
            "Hypovolemia",
            "Hypoxia/hypercarbia",
            "Pain/stress response"
        ],
        "treatment": [
            "1. Deepen anesthesia",
            "2. Esmolol 10-20 mg IV boluses",
            "3. Check for reversible causes"
        ],
        "critical": "Tachycardia increases myocardial O2 demand - treat aggressively in CAD"
    },
    
    "bradycardia": {
        "definition": "HR <50 bpm with hypotension",
        "treatment": [
            "1. Atropine 0.5 mg IV (max 3 mg)",
            "2. Ephedrine 5-10 mg IV",
            "3. If severe (<40): Epinephrine 10-20 mcg IV boluses",
            "4. Consider transcutaneous pacing"
        ]
    }
}

# ==================== HELPER FUNCTIONS ====================

def calculate_drug_dose(drug_name: str, weight_kg: float, dose_type: str = "standard") -> dict:
    """
    Calculate drug dose based on patient weight
    
    Args:
        drug_name: Name of drug (e.g., 'propofol', 'fentanyl')
        weight_kg: Patient weight in kg
        dose_type: 'induction', 'maintenance', 'cardiac', etc.
    
    Returns:
        dict with calculated dose and recommendations
    """
    
    drug_name = drug_name.lower()
    
    # Find drug in database
    drug_info = None
    drug_category = None
    
    for category, drugs in ANESTHESIA_DRUGS.items():
        if drug_name in drugs:
            drug_info = drugs[drug_name]
            drug_category = category
            break
    
    if not drug_info:
        return {"error": f"Drug '{drug_name}' not found in knowledge base"}
    
    # Calculate based on drug type
    if drug_name == "propofol":
        standard_dose = weight_kg * 2.0  # 2 mg/kg
        low_dose = weight_kg * 1.0
        high_dose = weight_kg * 2.5
        
        return {
            "drug": "Propofol",
            "weight": weight_kg,
            "standard_dose": f"{standard_dose} mg",
            "dose_range": f"{low_dose}-{high_dose} mg",
            "recommendation": "Start at lower end if elderly or reduced EF",
            "administration": "Slow IV push over 30-60 seconds"
        }
    
    elif drug_name == "fentanyl":
        if dose_type == "cardiac":
            low_dose = weight_kg * 50  # mcg
            high_dose = weight_kg * 100
            total_dose = weight_kg * 75  # typical
            
            return {
                "drug": "Fentanyl",
                "weight": weight_kg,
                "total_dose": f"{total_dose} mcg ({total_dose/1000:.1f} mg)",
                "dose_range": f"{low_dose}-{high_dose} mcg",
                "administration": "50% at induction, 50% throughout case",
                "induction_bolus": f"{total_dose * 0.5} mcg",
                "maintenance": f"{total_dose * 0.5} mcg divided in boluses"
            }
        else:
            standard = weight_kg * 2  # mcg
            return {
                "drug": "Fentanyl",
                "weight": weight_kg,
                "analgesia_dose": f"{standard} mcg",
                "recommendation": "For analgesia/supplementation"
            }
    
    elif drug_name == "rocuronium":
        standard = weight_kg * 0.6
        rsi_dose = weight_kg * 1.2
        
        return {
            "drug": "Rocuronium",
            "weight": weight_kg,
            "standard_dose": f"{standard} mg",
            "rsi_dose": f"{rsi_dose} mg (for rapid sequence)",
            "onset": "60-90 seconds",
            "reversal": f"Sugammadex {weight_kg * 2}-{weight_kg * 4} mg"
        }
    
    elif drug_name == "phenylephrine":
        return {
            "drug": "Phenylephrine",
            "bolus": "50-200 mcg IV",
            "infusion_start": f"{weight_kg * 0.5} mcg/min",
            "infusion_range": f"{weight_kg * 0.5}-{weight_kg * 3} mcg/min",
            "recommendation": "Start with 100 mcg boluses, then infusion if needed"
        }
    
    return {
        "drug": drug_name,
        "info": drug_info,
        "note": "Refer to drug info for dosing guidelines"
    }

def get_anesthetic_plan(patient_data: dict) -> dict:
    """
    Generate anesthetic plan based on patient characteristics
    
    Args:
        patient_data: De-identified patient data with age, EF, comorbidities
    
    Returns:
        Recommended anesthetic plan
    """
    
    ef = patient_data.get('ejection_fraction', 50)
    age = patient_data.get('age', 65)
    weight = patient_data.get('weight_kg', 80)
    
    # Determine risk level
    if ef < 35:
        risk = "high"
    elif ef < 50:
        risk = "moderate"
    else:
        risk = "low"
    
    # Build plan
    plan = {
        "risk_level": risk,
        "premedication": "Midazolam 1-2 mg IV",
        "induction": {},
        "maintenance": {},
        "monitoring": []
    }
    
    # Induction based on EF
    if ef < 35:
        plan["induction"] = {
            "agent": "Etomidate 0.2-0.3 mg/kg",
            "rationale": "Minimal cardiovascular depression for reduced EF",
            "opioid": f"Fentanyl {weight * 20} mcg (high dose)",
            "relaxant": f"Rocuronium {weight * 0.6} mg"
        }
    elif ef < 50:
        plan["induction"] = {
            "agent": "Propofol 1 mg/kg (reduced dose) OR Etomidate 0.3 mg/kg",
            "rationale": "Moderate dose due to moderately reduced EF",
            "opioid": f"Fentanyl {weight * 15} mcg",
            "relaxant": f"Rocuronium {weight * 0.6} mg"
        }
    else:
        plan["induction"] = {
            "agent": "Propofol 1.5-2 mg/kg",
            "opioid": f"Fentanyl {weight * 10} mcg",
            "relaxant": f"Rocuronium {weight * 0.6} mg"
        }
    
    # Maintenance
    plan["maintenance"] = {
        "volatile": "Sevoflurane 0.5-1.5% (lower if reduced EF)",
        "opioid": "Fentanyl boluses PRN or remifentanil infusion",
        "goals": "MAP 60-80 mmHg, HR 60-80 bpm"
    }
    
    # Monitoring
    plan["monitoring"] = [
        "Arterial line (pre-induction)",
        "Central line",
        "TEE (essential)"
    ]
    
    if ef < 40:
        plan["monitoring"].append("PA catheter (consider)")
    
    return plan

def check_drug_allergy_compatibility(drug_name: str, allergies: list) -> dict:
    """
    Check if drug is safe given patient allergies
    
    Returns:
        dict with safety assessment
    """
    
    drug_name = drug_name.lower()
    allergies_lower = [a.lower() for a in allergies]
    
    # Check specific contraindications
    if drug_name == "propofol":
        if any(a in allergies_lower for a in ['egg', 'soy', 'soybean']):
            return {
                "safe": False,
                "reason": "Propofol contains egg lecithin and soybean oil",
                "alternative": "Use etomidate or ketamine instead"
            }
    
    if drug_name == "rocuronium" and "rocuronium" in allergies_lower:
        return {
            "safe": False,
            "reason": "Patient has documented rocuronium allergy",
            "alternative": "Use vecuronium or cisatracurium"
        }
    
    # Check for antibiotic allergies (not directly relevant but good practice)
    if drug_name in ["cefazolin", "vancomycin"]:
        if "penicillin" in allergies_lower and drug_name == "cefazolin":
            return {
                "safe": False,
                "reason": "Cross-reactivity risk with penicillin allergy",
                "alternative": "Use vancomycin for surgical prophylaxis"
            }
    
    return {
        "safe": True,
        "reason": "No known contraindications based on documented allergies"
    }

# ==================== PHASE-SPECIFIC GUIDANCE ====================

PHASE_SPECIFIC_GUIDANCE = {
    "preoperative": {
        "focus": [
            "Risk assessment and ASA classification",
            "Anesthetic plan formulation",
            "Monitoring plan",
            "Drug selection based on cardiac function",
            "Antiplatelet/anticoagulation management"
        ],
        "common_questions": [
            "What ASA class is this patient?",
            "What induction agent should I use?",
            "Do I need a PA catheter?",
            "Should we hold antiplatelet drugs?"
        ]
    },
    
    "intraoperative": {
        "focus": [
            "Real-time hemodynamic management",
            "Drug dosing and administration",
            "Hypotension/hypertension management",
            "Fluid therapy",
            "Blood gas interpretation",
            "TEE findings interpretation",
            "CPB management coordination"
        ],
        "common_questions": [
            "Patient is hypotensive, what should I give?",
            "What's the phenylephrine dose?",
            "How do I interpret these ABG results?",
            "When can we separate from CPB?",
            "What inotrope should I start?"
        ]
    },
    
    "postoperative": {
        "focus": [
            "Extubation readiness assessment",
            "Pain management",
            "Hemodynamic stability",
            "Complication detection (bleeding, tamponade, AKI)",
            "ICU transition"
        ],
        "common_questions": [
            "Is the patient ready to extubate?",
            "How should I manage postop pain?",
            "What are signs of tamponade?",
            "When can we transfer out of ICU?"
        ]
    }
}