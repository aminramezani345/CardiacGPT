import React, { useState, useEffect } from 'react';
import { useNavigate } from 'react-router-dom';
import { Heart, Mic, LogOut, Stethoscope, Syringe, Settings, Upload, ClipboardList, Users } from 'lucide-react';
import FileUpload from '../DataEntry/FileUpload';
import ManualEntry from '../DataEntry/ManualEntry';
import './Dashboard.css';

const Dashboard = ({ userInfo, token, onLogout }) => {
  const [activeTab, setActiveTab] = useState('upload');
  const [patientCount, setPatientCount] = useState(null);
  const navigate = useNavigate();

  useEffect(() => {
    // Fetch patient count for sidebar indicator
    const fetchCount = async () => {
      try {
        const API_BASE = import.meta.env.VITE_API_URL || 'http://localhost:8000';
        const res = await fetch(`${API_BASE}/patients`, {
          headers: { Authorization: `Bearer ${token}` },
        });
        if (res.ok) {
          const data = await res.json();
          setPatientCount(Array.isArray(data) ? data.length : null);
        }
      } catch {
        // Non-critical -- sidebar just won't show the count
      }
    };
    if (token) fetchCount();
  }, [token]);

  const handleLogout = () => {
    onLogout();
    navigate('/');
  };

  const goToVoiceAssistant = () => {
    navigate('/voice-assistant');
  };

  const getRoleFeatures = () => {
    const userRole = userInfo?.role?.toLowerCase() || '';
    switch (userRole) {
      case 'surgeon':
        return ['Surgery Planning', 'Procedure Documentation', 'Post-operative Notes', 'Surgical Risk Assessment'];
      case 'anesthesiologist':
        return ['Anesthesia Planning', 'Patient Assessment', 'Drug Administration', 'Vital Signs Monitoring'];
      case 'perfusionist':
        return ['CPB Management', 'Blood Flow Monitoring', 'Anticoagulation Protocol', 'Equipment Checklist'];
      case 'admin':
        return ['User Management', 'System Configuration', 'Reports & Analytics', 'Database Management'];
      default:
        return ['Dashboard Access', 'Profile Settings'];
    }
  };

  const getRoleIcon = () => {
    const userRole = userInfo?.role?.toLowerCase() || '';
    switch (userRole) {
      case 'surgeon': return <Stethoscope size={14} />;
      case 'anesthesiologist': return <Syringe size={14} />;
      case 'perfusionist': return <Heart size={14} />;
      default: return <Settings size={14} />;
    }
  };

  const getDisplayName = () => {
    if (!userInfo) return 'Doctor';
    if (userInfo.full_name) return userInfo.full_name.replace(/^Dr\.\s*/i, '');
    return userInfo.email?.split('@')[0] || 'Doctor';
  };

  const getDisplayRole = () => {
    if (!userInfo?.role) return 'User';
    return userInfo.role.charAt(0).toUpperCase() + userInfo.role.slice(1);
  };

  const getInitial = () => {
    const name = getDisplayName();
    return name.charAt(0).toUpperCase();
  };

  const features = getRoleFeatures();

  return (
    <div className="dashboard-container">
      <div className="dashboard-sidebar">
        <div className="sidebar-header">
          <Heart size={16} />
          <span>Cardiac GPT</span>
        </div>

        <div className="user-profile">
          <div className="user-avatar">{getInitial()}</div>
          <div className="user-details">
            <p className="user-name">Dr. {getDisplayName()}</p>
            <p className="user-role">
              {getRoleIcon()}
              {getDisplayRole()}
            </p>
          </div>
        </div>

        {patientCount !== null && (
          <div className="sidebar-stat">
            <Users size={13} />
            <span>{patientCount} patient{patientCount !== 1 ? 's' : ''}</span>
          </div>
        )}

        <nav className="sidebar-nav">
          <p className="nav-label">Quick Access</p>
          <ul>
            {features.map((feature, index) => (
              <li key={index}>{feature}</li>
            ))}
          </ul>
        </nav>

        <div className="sidebar-actions">
          <button className="voice-assistant-btn" onClick={goToVoiceAssistant}>
            <Mic size={15} />
            Voice Assistant
          </button>
          <button className="logout-btn" onClick={handleLogout}>
            <LogOut size={14} />
            Log out
          </button>
        </div>
      </div>

      <div className="dashboard-main">
        <div className="dashboard-header">
          <h1>Pre-Surgery Data Entry</h1>
          <p>Prepare patient information before the procedure</p>
        </div>

        <div className="dashboard-section-label">Data Entry</div>
        <div className="dashboard-tabs">
          <button
            className={`tab-btn ${activeTab === 'upload' ? 'active' : ''}`}
            onClick={() => setActiveTab('upload')}
          >
            <Upload size={14} />
            Upload Files
          </button>
          <button
            className={`tab-btn ${activeTab === 'manual' ? 'active' : ''}`}
            onClick={() => setActiveTab('manual')}
          >
            <ClipboardList size={14} />
            Manual Entry
          </button>
        </div>

        <div className="tab-content">
          {activeTab === 'upload' && (
            <FileUpload token={token} userType={userInfo?.role} userInfo={userInfo} />
          )}
          {activeTab === 'manual' && (
            <ManualEntry token={token} userType={userInfo?.role} userInfo={userInfo} />
          )}
        </div>
      </div>
    </div>
  );
};

export default Dashboard;
