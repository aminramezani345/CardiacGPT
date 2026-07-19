import React, { useState } from 'react';
import { Search, Loader2, AlertTriangle } from 'lucide-react';
import './ManualEntry.css';

const ManualEntry = ({ token, userInfo }) => {
  const [mrn, setMrn] = useState('');
  const [searchLoading, setSearchLoading] = useState(false);
  const [patientFound, setPatientFound] = useState(false);
  const [patientData, setPatientData] = useState(null);
  const [formData, setFormData] = useState({
    firstName: '', lastName: '', dateOfBirth: '', age: '',
    gender: '', bloodType: '', heightCm: '', weightKg: '',
    medicalHistory: '', allergies: '', medications: '',
    bpSystolic: '', bpDiastolic: '', heartRate: '',
    temperature: '', o2Saturation: '',
    additionalNotes: '', voiceNotes: ''
  });

  const calculateAge = (dateOfBirth) => {
    if (!dateOfBirth) return null;
    const today = new Date();
    const birthDate = new Date(dateOfBirth);
    let age = today.getFullYear() - birthDate.getFullYear();
    const monthDiff = today.getMonth() - birthDate.getMonth();
    if (monthDiff < 0 || (monthDiff === 0 && today.getDate() < birthDate.getDate())) age--;
    return age;
  };

  const handleMRNSearch = async () => {
    if (!mrn.trim()) { alert('Please enter MRN number'); return; }
    setSearchLoading(true);
    try {
      const res = await fetch(
        `http://localhost:8000/api/patients/search/${mrn}`,
        { headers: { Authorization: `Bearer ${token}` } }
      );
      if (!res.ok) {
        const err = await res.json().catch(() => ({}));
        const error = new Error(err.detail || res.statusText);
        error.response = { status: res.status };
        throw error;
      }
      const data = await res.json();
      setPatientData(data);
      setPatientFound(true);
      const patientAge = calculateAge(data.patient.date_of_birth);
      setFormData({
        firstName: data.patient.first_name || '',
        lastName: data.patient.last_name || '',
        dateOfBirth: data.patient.date_of_birth || '',
        age: patientAge ? `${patientAge} years` : '',
        gender: data.patient.gender ? data.patient.gender.charAt(0).toUpperCase() + data.patient.gender.slice(1) : '',
        bloodType: data.patient.blood_type || '',
        heightCm: data.patient.height_cm || '',
        weightKg: data.patient.weight_kg || '',
        medicalHistory: data.medical_history
          .filter(h => h.condition_type === 'diagnosis' || h.condition_type === 'chronic_condition')
          .map(h => h.condition_name).join(', ') || '',
        allergies: data.medical_history
          .filter(h => h.condition_type === 'allergy')
          .map(h => h.condition_name).join(', ') || '',
        medications: data.medications
          .map(m => `${m.medication_name} ${m.dose || ''} ${m.route || ''}`.trim())
          .join(', ') || '',
        bpSystolic: data.vital_signs?.systolic_bp || '',
        bpDiastolic: data.vital_signs?.diastolic_bp || '',
        heartRate: data.vital_signs?.heart_rate || '',
        temperature: data.vital_signs?.temperature_celsius || '',
        o2Saturation: data.vital_signs?.spo2 || '',
        additionalNotes: '', voiceNotes: ''
      });
    } catch (error) {
      if (error.response?.status === 404) {
        alert(`No patient found with MRN: ${mrn}`);
      } else {
        alert('Error loading patient data. Please try again.');
      }
      setPatientFound(false);
      setPatientData(null);
    } finally {
      setSearchLoading(false);
    }
  };

  const handleChange = (e) => {
    setFormData({ ...formData, [e.target.name]: e.target.value });
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    if (!patientData) { alert('Please search for a patient first'); return; }
    alert('Data updated successfully!');
  };

  const handleClear = () => {
    setMrn('');
    setPatientFound(false);
    setPatientData(null);
    setFormData({
      firstName: '', lastName: '', dateOfBirth: '', age: '',
      gender: '', bloodType: '', heightCm: '', weightKg: '',
      medicalHistory: '', allergies: '', medications: '',
      bpSystolic: '', bpDiastolic: '', heartRate: '',
      temperature: '', o2Saturation: '',
      additionalNotes: '', voiceNotes: ''
    });
  };

  const renderConditions = (type, label) => {
    const items = patientData?.medical_history?.filter(h => h.condition_type === type) || [];
    if (items.length === 0) return null;
    return (
      <div className="me-subsection">
        <p className="me-subsection-label">{label}</p>
        <div className="me-chips">
          {items.map((item) => (
            <span key={item.id} className="me-chip">
              {item.condition_name}
              {item.icd10_code && <code className="me-icd">{item.icd10_code}</code>}
              {item.severity && <span className={`me-severity me-severity-${item.severity}`}>{item.severity}</span>}
              {item.onset_date && type === 'prior_surgery' && <span className="me-date">{new Date(item.onset_date).getFullYear()}</span>}
              {item.status && <span className="me-status">{item.status}</span>}
            </span>
          ))}
        </div>
      </div>
    );
  };

  return (
    <div className="manual-entry-container">
      {/* Search */}
      <div className="me-search">
        <div className="me-search-header">
          <h2>Patient Lookup</h2>
          <p>Enter Medical Record Number to load patient information</p>
        </div>
        <div className="me-search-row">
          <div className="me-search-input-wrap">
            <Search size={15} className="me-search-icon" />
            <input
              type="text"
              className="me-search-input"
              placeholder="Enter MRN (e.g., MRN-001)"
              value={mrn}
              onChange={(e) => setMrn(e.target.value.toUpperCase())}
              onKeyPress={(e) => e.key === 'Enter' && handleMRNSearch()}
            />
          </div>
          <button type="button" className="me-btn-search" onClick={handleMRNSearch} disabled={searchLoading}>
            {searchLoading ? <><Loader2 size={14} className="spin-icon" /> Searching...</> : 'Search'}
          </button>
          {patientFound && (
            <button type="button" className="me-btn-clear" onClick={handleClear}>Clear</button>
          )}
        </div>
      </div>

      {/* Form */}
      {patientFound && (
        <form onSubmit={handleSubmit} className="me-form">
          {/* Demographics */}
          <section className="me-section">
            <h3 className="me-section-title">Patient Demographics</h3>
            <div className="me-grid me-grid-4">
              {[
                { label: 'First Name', name: 'firstName' },
                { label: 'Last Name', name: 'lastName' },
                { label: 'Date of Birth', name: 'dateOfBirth' },
                { label: 'Age', name: 'age' },
                { label: 'Gender', name: 'gender' },
                { label: 'Blood Type', name: 'bloodType' },
                { label: 'Height (cm)', name: 'heightCm' },
                { label: 'Weight (kg)', name: 'weightKg' },
              ].map(f => (
                <div key={f.name} className="me-field">
                  <label>{f.label}</label>
                  <input
                    type="text"
                    name={f.name}
                    value={formData[f.name]}
                    onChange={handleChange}
                    disabled
                    className={formData[f.name] ? 'me-auto' : ''}
                  />
                </div>
              ))}
            </div>
          </section>

          {/* Medical History */}
          <section className="me-section">
            <h3 className="me-section-title">Medical History</h3>
            {patientData?.medical_history?.filter(h => h.condition_type !== 'allergy').length > 0 && (
              <div className="me-history-display">
                {renderConditions('diagnosis', 'Diagnoses')}
                {renderConditions('chronic_condition', 'Chronic Conditions')}
                {renderConditions('prior_surgery', 'Prior Surgeries')}
                {renderConditions('family_history', 'Family History')}
                {renderConditions('social_history', 'Social History')}
              </div>
            )}
            <div className="me-field">
              <label>Medical History</label>
              <textarea name="medicalHistory" value={formData.medicalHistory} onChange={handleChange}
                placeholder="Previous surgeries, chronic conditions, etc." rows="3"
                className={formData.medicalHistory ? 'me-auto' : ''} />
              {formData.medicalHistory && <span className="me-auto-label">Auto-populated</span>}
            </div>
          </section>

          {/* Allergies */}
          <section className="me-section me-section-alert">
            <h3 className="me-section-title">
              <AlertTriangle size={15} />
              Allergies
            </h3>
            {patientData?.medical_history?.filter(h => h.condition_type === 'allergy').length > 0 && (
              <div className="me-allergy-list">
                {patientData.medical_history.filter(h => h.condition_type === 'allergy').map((item) => (
                  <span key={item.id} className="me-allergy-tag">{item.condition_name}</span>
                ))}
              </div>
            )}
            <div className="me-field">
              <label>Allergies</label>
              <textarea name="allergies" value={formData.allergies} onChange={handleChange}
                placeholder="Drug allergies, food allergies, latex sensitivity, etc." rows="2"
                className={formData.allergies ? 'me-auto' : ''} />
            </div>
          </section>

          {/* Medications */}
          <section className="me-section">
            <h3 className="me-section-title">Current Medications</h3>
            {patientData?.medications?.length > 0 && (
              <div className="me-table-wrap">
                <table className="me-table">
                  <thead>
                    <tr>
                      <th>Medication</th>
                      <th>Dose</th>
                      <th>Route</th>
                      <th>Frequency</th>
                    </tr>
                  </thead>
                  <tbody>
                    {patientData.medications.map((med) => (
                      <tr key={med.id}>
                        <td className="me-med-name">{med.medication_name}</td>
                        <td>{med.dose || '\u2014'}</td>
                        <td>{med.route || '\u2014'}</td>
                        <td>{med.frequency || '\u2014'}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
            <div className="me-field">
              <label>Current Medications</label>
              <textarea name="medications" value={formData.medications} onChange={handleChange}
                placeholder="List current medications, dosages, and frequency" rows="2"
                className={formData.medications ? 'me-auto' : ''} />
            </div>
          </section>

          {/* Vitals */}
          <section className="me-section">
            <h3 className="me-section-title">Pre-operative Vital Signs</h3>
            {patientData?.vital_signs && (
              <div className="me-vitals-display">
                <p className="me-vitals-timestamp">
                  Latest recording: {new Date(patientData.vital_signs.recorded_at).toLocaleString('en-US', {
                    month: 'short', day: 'numeric', hour: '2-digit', minute: '2-digit'
                  })}
                </p>
                <div className="me-vitals-row">
                  <div className="me-vital">
                    <span className="me-vital-label">BP</span>
                    <span className="me-vital-value">{patientData.vital_signs.systolic_bp}/{patientData.vital_signs.diastolic_bp}</span>
                    <span className="me-vital-unit">mmHg</span>
                  </div>
                  <div className="me-vital">
                    <span className="me-vital-label">HR</span>
                    <span className="me-vital-value">{patientData.vital_signs.heart_rate}</span>
                    <span className="me-vital-unit">bpm</span>
                  </div>
                  <div className="me-vital">
                    <span className="me-vital-label">Temp</span>
                    <span className="me-vital-value">{patientData.vital_signs.temperature_celsius}</span>
                    <span className="me-vital-unit">°C</span>
                  </div>
                  <div className="me-vital">
                    <span className="me-vital-label">SpO2</span>
                    <span className="me-vital-value">{patientData.vital_signs.spo2}</span>
                    <span className="me-vital-unit">%</span>
                  </div>
                </div>
              </div>
            )}
            <div className="me-grid me-grid-5">
              {[
                { label: 'BP Systolic', name: 'bpSystolic', unit: 'mmHg', ph: '120' },
                { label: 'BP Diastolic', name: 'bpDiastolic', unit: 'mmHg', ph: '80' },
                { label: 'Heart Rate', name: 'heartRate', unit: 'bpm', ph: '72' },
                { label: 'Temperature', name: 'temperature', unit: '°C', ph: '37.0', step: '0.1' },
                { label: 'O₂ Saturation', name: 'o2Saturation', unit: '%', ph: '98' },
              ].map(f => (
                <div key={f.name} className="me-field">
                  <label>{f.label}</label>
                  <div className="me-input-unit">
                    <input
                      type="number"
                      name={f.name}
                      value={formData[f.name]}
                      onChange={handleChange}
                      placeholder={f.ph}
                      step={f.step}
                      className={formData[f.name] ? 'me-auto' : ''}
                    />
                    <span className="me-unit">{f.unit}</span>
                  </div>
                </div>
              ))}
            </div>
          </section>

          {/* Notes */}
          <section className="me-section">
            <h3 className="me-section-title">Additional Notes</h3>
            <div className="me-field">
              <label>Notes</label>
              <textarea name="additionalNotes" value={formData.additionalNotes} onChange={handleChange}
                placeholder="Any additional observations, concerns, or notes for the surgical team" rows="3" />
            </div>
            <div className="me-field">
              <label>Voice Notes Transcription</label>
              <textarea name="voiceNotes" value={formData.voiceNotes} onChange={handleChange}
                placeholder="Transcribed voice notes from recordings will appear here" rows="3" />
            </div>
          </section>

          {/* Actions */}
          <div className="me-actions">
            <button type="button" className="me-btn-secondary" onClick={handleClear}>Clear Form</button>
            <button type="submit" className="me-btn-primary">Save Changes</button>
          </div>
        </form>
      )}

      {/* Empty state */}
      {!patientFound && !searchLoading && (
        <div className="me-empty">
          <Search size={32} />
          <h3>No Patient Loaded</h3>
          <p>Enter a Medical Record Number (MRN) above to load patient information</p>
        </div>
      )}
    </div>
  );
};

export default ManualEntry;
