import React, { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { ArrowRight, Heart, Lock, ShieldCheck, Server } from 'lucide-react';
import './LandingPage.css';

const LandingPage = () => {
  const navigate = useNavigate();
  const [activeRole, setActiveRole] = useState('surgeon');

  const handleGetStarted = (role) => {
    navigate('/signup', { state: { selectedRole: role } });
  };

  const roles = {
    surgeon: {
      title: 'Cardiac Surgeons',
      description: 'Intraoperative decision support for CABG and valve procedures. The surgeon agent handles graft flow interpretation, CPB separation readiness, hemodynamic assessment, and lab result queries -- all from voice commands during the case.',
      capabilities: ['Graft flow analysis', 'CPB separation assessment', 'Hemodynamic interpretation', 'Real-time lab queries', 'Post-operative documentation'],
    },
    anesthesiologist: {
      title: 'Anesthesiologists',
      description: 'Drug dosing, ASA classification, and crisis-mode hemodynamic alerts. The anesthesia agent delivers concise, protocol-driven responses -- under 15 words in crisis situations -- covering induction, maintenance, and emergence phases.',
      capabilities: ['Weight-based drug dosing', 'ASA risk classification', 'Crisis intervention mode', 'Vasopressor selection', 'Extubation readiness'],
    },
    perfusionist: {
      title: 'Perfusionists',
      description: 'Cardiopulmonary bypass management, flow rate monitoring, and anticoagulation tracking. Purpose-built for the perfusionist workflow during on-pump cardiac surgery with real-time equipment status.',
      capabilities: ['CPB flow management', 'ACT monitoring', 'Temperature management', 'Hematocrit tracking', 'Equipment checklist'],
    },
  };

  const active = roles[activeRole];

  return (
    <div className="landing-page">
      {/* Nav */}
      <nav className="lp-nav">
        <div className="lp-nav-inner">
          <div className="lp-logo">
            <Heart size={18} />
            <span>Cardiac GPT</span>
          </div>
          <div className="lp-nav-links">
            <a href="#capabilities">Capabilities</a>
            <a href="#roles">Roles</a>
            <a href="#compliance">Compliance</a>
          </div>
          <div className="lp-nav-actions">
            <button className="lp-btn-ghost" onClick={() => navigate('/login')}>Log in</button>
            <button className="lp-btn-fill" onClick={() => navigate('/signup')}>Get Started</button>
          </div>
        </div>
      </nav>

      {/* Hero -- left-aligned, two-column */}
      <section className="lp-hero">
        <div className="lp-hero-inner">
          <div className="lp-hero-text">
            <p className="lp-hero-eyebrow">For cardiac surgery teams</p>
            <h1>Hands-free AI during open-heart surgery</h1>
            <p className="lp-hero-sub">
              Three role-specific AI agents for surgeons, anesthesiologists, and perfusionists.
              Voice-activated. HIPAA-compliant. De-identified before every query.
            </p>
            <button className="lp-btn-fill lp-btn-lg" onClick={() => navigate('/signup')}>
              Create account <ArrowRight size={15} />
            </button>
          </div>
          <div className="lp-hero-visual" aria-hidden="true">
            {/* Stylized ECG / product hint -- pure CSS */}
            <div className="lp-ecg-wrap">
              <svg viewBox="0 0 320 120" className="lp-ecg-svg" preserveAspectRatio="none">
                <polyline
                  points="0,80 40,80 55,80 65,40 75,100 85,20 95,90 105,60 115,80 160,80 200,80 215,80 225,35 235,105 245,15 255,95 265,55 275,80 320,80"
                  fill="none"
                  stroke="currentColor"
                  strokeWidth="2"
                  strokeLinejoin="round"
                  strokeLinecap="round"
                />
              </svg>
              <div className="lp-ecg-label">
                <span className="lp-ecg-val">72</span>
                <span className="lp-ecg-unit">bpm</span>
              </div>
              <div className="lp-mock-prompt">
                <span className="lp-mock-q">"What's the patient's latest potassium?"</span>
                <span className="lp-mock-a">K+ 4.2 mEq/L, drawn 14 min ago. Within normal range.</span>
              </div>
            </div>
          </div>
        </div>
      </section>

      {/* Capabilities -- alternating split sections, no icon grid */}
      <section id="capabilities" className="lp-capabilities">
        <div className="lp-cap-section">
          <div className="lp-cap-content">
            <h2>Voice-first, not screen-first</h2>
            <p>
              Say "Hey GPT" to activate continuous hands-free mode. Ask follow-up questions
              without repeating the wake word. The assistant speaks responses aloud so your
              eyes never leave the field. Say "thank you" when you're done.
            </p>
            <p className="lp-cap-detail">
              Supports wake word detection, continuous conversation, exit phrases, and
              automatic timeout after 3 periods of silence.
            </p>
          </div>
          <div className="lp-cap-aside">
            <div className="lp-cap-example">
              <p className="lp-ex-label">Example exchange</p>
              <p className="lp-ex-user">"Hey GPT, calculate propofol induction dose for 82 kg"</p>
              <p className="lp-ex-ai">Propofol 2 mg/kg: 164 mg IV. Reduce to 1-1.5 mg/kg for elderly or hemodynamically compromised patients.</p>
            </div>
          </div>
        </div>

        <div className="lp-cap-section lp-cap-reverse">
          <div className="lp-cap-content">
            <h2>Role-specific AI agents</h2>
            <p>
              Each role connects to a dedicated AI agent with its own system prompt, tool set,
              and clinical knowledge base. The surgeon agent calls database tools to check
              live patient vitals. The anesthesia agent uses a comprehensive drug database
              covering induction agents, opioids, relaxants, vasopressors, and inotropes.
            </p>
            <p className="lp-cap-detail">
              Built on Anthropic Claude with tool calling. Temperature 0.3 for standard queries,
              0.05 for crisis intervention.
            </p>
          </div>
          <div className="lp-cap-aside">
            <div className="lp-cap-stats">
              <div className="lp-stat">
                <span className="lp-stat-num">3</span>
                <span className="lp-stat-label">Dedicated AI agents</span>
              </div>
              <div className="lp-stat">
                <span className="lp-stat-num">18</span>
                <span className="lp-stat-label">PHI categories removed</span>
              </div>
              <div className="lp-stat">
                <span className="lp-stat-num">&lt;15</span>
                <span className="lp-stat-label">Word crisis responses</span>
              </div>
            </div>
          </div>
        </div>

        <div className="lp-cap-section">
          <div className="lp-cap-content">
            <h2>Structured patient data, not just chat</h2>
            <p>
              Upload medical reports, lab results, and imaging before the case. Search by MRN
              to auto-populate demographics, history, medications, vitals, and imaging into
              structured clinical forms. The AI agents query this data directly during surgery.
            </p>
            <p className="lp-cap-detail">
              PostgreSQL-backed with full schema: vitals history, lab results, medications,
              imaging, medical history with ICD-10 codes, and conversation session storage.
            </p>
          </div>
          <div className="lp-cap-aside">
            <div className="lp-cap-example">
              <p className="lp-ex-label">Data the AI can access mid-case</p>
              <ul className="lp-ex-list">
                <li>BP, HR, SpO2, temperature, CVP, PAP</li>
                <li>CBC, BMP, coagulation panel, ABG</li>
                <li>Echocardiogram findings, EF%</li>
                <li>Active medications with doses and routes</li>
                <li>Surgical and family history</li>
              </ul>
            </div>
          </div>
        </div>
      </section>

      {/* Roles -- tabbed selector */}
      <section id="roles" className="lp-roles">
        <div className="lp-roles-inner">
          <h2>Three roles. Three purpose-built AI agents.</h2>
          <div className="lp-role-tabs">
            {Object.keys(roles).map((key) => (
              <button
                key={key}
                className={`lp-role-tab ${activeRole === key ? 'active' : ''}`}
                onClick={() => setActiveRole(key)}
              >
                {roles[key].title}
              </button>
            ))}
          </div>
          <div className="lp-role-detail">
            <div className="lp-role-body">
              <p className="lp-role-desc">{active.description}</p>
              <ul className="lp-role-caps">
                {active.capabilities.map((cap, i) => (
                  <li key={i}>{cap}</li>
                ))}
              </ul>
              <button className="lp-btn-fill" onClick={() => handleGetStarted(activeRole)}>
                Sign up as {active.title.split(' ').pop()} <ArrowRight size={14} />
              </button>
            </div>
          </div>
        </div>
      </section>

      {/* Trust / Compliance */}
      <section id="compliance" className="lp-trust">
        <div className="lp-trust-inner">
          <div className="lp-trust-item">
            <ShieldCheck size={18} />
            <div>
              <strong>HIPAA De-identification</strong>
              <p>18 PHI categories stripped before any data reaches the AI. Names, MRN, DOB, addresses, phone numbers, and dates are removed or generalized. A validation layer confirms de-identification before each query.</p>
            </div>
          </div>
          <div className="lp-trust-item">
            <Lock size={18} />
            <div>
              <strong>Authentication &amp; Access Control</strong>
              <p>JWT-based sessions with bcrypt password hashing. Role-based routing ensures surgeons, anesthesiologists, and perfusionists only access their designated AI agent and tools.</p>
            </div>
          </div>
          <div className="lp-trust-item">
            <Server size={18} />
            <div>
              <strong>Audit Trail</strong>
              <p>Every AI interaction is logged with session ID, timestamp, role, and de-identified query content. Conversation history is stored per-session for post-operative review.</p>
            </div>
          </div>
        </div>
      </section>

      {/* CTA -- tight, one line */}
      <section className="lp-cta">
        <div className="lp-cta-inner">
          <p>Start a session in under two minutes.</p>
          <button className="lp-btn-fill" onClick={() => navigate('/signup')}>
            Create account <ArrowRight size={14} />
          </button>
        </div>
      </section>

      {/* Footer */}
      <footer className="lp-footer">
        <div className="lp-footer-inner">
          <div className="lp-footer-left">
            <Heart size={14} />
            <span>Cardiac GPT</span>
          </div>
          <span className="lp-footer-copy">&copy; 2026 Cardiac GPT</span>
          <div className="lp-footer-links">
            <a href="#privacy">Privacy</a>
            <a href="#terms">Terms</a>
            <a href="#compliance">HIPAA</a>
          </div>
        </div>
      </footer>
    </div>
  );
};

export default LandingPage;
