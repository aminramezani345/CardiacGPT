import React, { useState, useEffect, useRef } from 'react';
import { useNavigate } from 'react-router-dom';
import { Heart, ArrowLeft, Mic, MicOff, Square, Trash2, User, Volume2, Loader2, Circle } from 'lucide-react';
import { patientAPI, createVoiceWebSocket, selectPatientForVoiceSession, sendTextToAI } from '../../services/api';
import './VoiceAssistant.css';

const VoiceAssistant = ({ userId, userInfo }) => {
  const navigate = useNavigate();
  const isUnmounting = useRef(false);
  const isProcessingWakeWord = useRef(false);
  const isContinuousMode = useRef(false);
  const isSessionActiveRef = useRef(false);
  const noSpeechRetryCount = useRef(0);
  const MAX_NO_SPEECH_RETRIES = 3;

  const [isConnected, setIsConnected] = useState(false);
  const [isSessionActive, setIsSessionActive] = useState(false);
  const [isListeningForWakeWord, setIsListeningForWakeWord] = useState(false);
  const [isCapturingCommand, setIsCapturingCommand] = useState(false);
  const [isAISpeaking, setIsAISpeaking] = useState(false);
  const [messages, setMessages] = useState([]);
  const [currentTranscript, setCurrentTranscript] = useState('');
  const [debugStatus, setDebugStatus] = useState('Ready');
  const [scenarioStep, setScenarioStep] = useState(1);
  const scenarioStepRef = useRef(1);

  const [patients, setPatients] = useState([]);
  const [selectedPatient, setSelectedPatient] = useState(null);
  const [showPatientSelector, setShowPatientSelector] = useState(false);
  const [loadingPatients, setLoadingPatients] = useState(false);

  const wsRef = useRef(null);
  const wakeWordRecognitionRef = useRef(null);
  const commandRecognitionRef = useRef(null);
  const messagesEndRef = useRef(null);

  const WAKE_WORDS = ['gpt', 'hey gpt', 'cardiac'];
  const EXIT_WORDS = ['thank you', 'thanks', 'thankyou', 'exit', 'stop'];

  const playNotificationBeep = () => {
    try {
      const audioCtx = new (window.AudioContext || window.webkitAudioContext)();
      const osc = audioCtx.createOscillator();
      const gain = audioCtx.createGain();
      osc.connect(gain);
      gain.connect(audioCtx.destination);
      osc.frequency.value = 600;
      gain.gain.value = 0.1;
      osc.start();
      osc.stop(audioCtx.currentTime + 0.1);
    } catch (e) {}
  };

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, currentTranscript]);

  useEffect(() => {
    if (!userId) return;
    loadPatients();
    setupWakeWordRecognition();
    setupCommandRecognition();
    return () => {
      isUnmounting.current = true;
      cleanup();
    };
  }, [userId]);

  const loadPatients = async () => {
    setLoadingPatients(true);
    try {
      const response = await patientAPI.getPatients();
      setPatients(response.data);
    } catch (error) {
      addMessage('system', 'Failed to load patients. Please refresh.');
    } finally {
      setLoadingPatients(false);
    }
  };

  const cleanup = () => {
    if (wakeWordRecognitionRef.current) try { wakeWordRecognitionRef.current.abort(); } catch (e) {}
    if (commandRecognitionRef.current) try { commandRecognitionRef.current.abort(); } catch (e) {}
    if (wsRef.current) try { wsRef.current.close(); } catch (e) {}
    if (window.speechSynthesis) window.speechSynthesis.cancel();
  };

  const connectWebSocket = () => {
    if (isUnmounting.current) return;
    const ws = createVoiceWebSocket(userId);
    ws.onopen = () => {
      setIsConnected(true);
      setDebugStatus('Connected');
      if (selectedPatient) selectPatientForVoiceSession(ws, selectedPatient.id);
    };
    ws.onmessage = (event) => {
      try {
        const data = JSON.parse(event.data);
        if (data.type === 'welcome' || data.type === 'patient_info' || data.type === 'patient_selected') return;
        if (data.type === 'ai_response') {
          const responseText = data.text || 'Response received but no text provided.';
          addMessage('ai', responseText);
          speakResponse(responseText);
        }
        if (data.type === 'error') {
          addMessage('error', data.text);
          setTimeout(() => {
            isContinuousMode.current = false;
            returnToWakeWordListening();
          }, 2000);
        }
      } catch (e) {}
    };
    ws.onerror = () => { setIsConnected(false); setDebugStatus('Connection error'); };
    ws.onclose = () => { setIsConnected(false); setDebugStatus('Disconnected'); };
    wsRef.current = ws;
  };

  const setupWakeWordRecognition = () => {
    if (!('webkitSpeechRecognition' in window || 'SpeechRecognition' in window)) return;
    const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition;
    const recognition = new SpeechRecognition();
    recognition.continuous = true;
    recognition.interimResults = true;
    recognition.lang = 'en-US';
    recognition.onstart = () => {
      setIsListeningForWakeWord(true);
      setDebugStatus('Listening for "Hey GPT"...');
    };
    recognition.onresult = (event) => {
      if (isProcessingWakeWord.current) return;
      const results = Array.from(event.results);
      const transcript = results.map(result => result[0].transcript.toLowerCase().trim()).join(' ');
      const containsWakeWord = WAKE_WORDS.some(word => transcript.includes(word));
      if (containsWakeWord && !isProcessingWakeWord.current) {
        isProcessingWakeWord.current = true;
        playNotificationBeep();
        try { recognition.abort(); } catch (e) {}
        setIsListeningForWakeWord(false);
        isContinuousMode.current = true;
        noSpeechRetryCount.current = 0;
        setTimeout(() => startCommandCapture(), 300);
      }
    };
    recognition.onerror = (event) => { if (event.error === 'aborted') return; };
    recognition.onend = () => {
      if (!isUnmounting.current && isSessionActiveRef.current && !isProcessingWakeWord.current) {
        try { recognition.start(); } catch (e) {}
      }
    };
    wakeWordRecognitionRef.current = recognition;
  };

  const setupCommandRecognition = () => {
    if (!('webkitSpeechRecognition' in window || 'SpeechRecognition' in window)) return;
    const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition;
    const recognition = new SpeechRecognition();
    recognition.continuous = false;
    recognition.interimResults = true;
    recognition.lang = 'en-US';
    recognition.maxAlternatives = 3;  // more guesses for medical terms
    recognition.onstart = () => {
      setIsCapturingCommand(true);
      setDebugStatus(isContinuousMode.current ? 'Listening (hands-free)...' : 'Listening...');
      setCurrentTranscript('');
    };
    recognition.onresult = (event) => {
      const results = Array.from(event.results);
      const interimTranscript = results.filter(r => !r.isFinal).map(r => r[0].transcript).join(' ');
      const finalTranscript = results.filter(r => r.isFinal).map(r => r[0].transcript).join(' ');
      setCurrentTranscript(interimTranscript || finalTranscript);
      if (finalTranscript) {
        noSpeechRetryCount.current = 0;
        const lowerTranscript = finalTranscript.toLowerCase().trim();
        const containsExitWord = EXIT_WORDS.some(word => lowerTranscript.includes(word));
        if (containsExitWord && isContinuousMode.current) {
          isContinuousMode.current = false;
          addMessage('system', 'Exited hands-free mode. Say "Hey GPT" to continue.');
          setCurrentTranscript('');
          setIsCapturingCommand(false);
          returnToWakeWordListening();
          return;
        }
        processCommand(finalTranscript);
      }
    };
    recognition.onerror = (event) => {
      setIsCapturingCommand(false);
      setCurrentTranscript('');
      if (event.error === 'no-speech' && isContinuousMode.current) {
        noSpeechRetryCount.current++;
        if (noSpeechRetryCount.current >= MAX_NO_SPEECH_RETRIES) {
          addMessage('system', 'No speech detected. Returning to wake word mode.');
          isContinuousMode.current = false;
          noSpeechRetryCount.current = 0;
          returnToWakeWordListening();
          return;
        }
        setTimeout(() => startCommandCapture(), 2000);
        return;
      }
      if (isContinuousMode.current && event.error !== 'aborted') {
        setTimeout(() => startCommandCapture(), 1500);
      } else {
        returnToWakeWordListening();
      }
    };
    recognition.onend = () => {};
    commandRecognitionRef.current = recognition;
  };

  const startCommandCapture = () => {
    if (isUnmounting.current) return;
    try { if (wakeWordRecognitionRef.current) wakeWordRecognitionRef.current.abort(); } catch (e) {}
    setIsListeningForWakeWord(false);
    setTimeout(() => {
      try {
        commandRecognitionRef.current.start();
      } catch (e) {
        if (isContinuousMode.current) {
          isContinuousMode.current = false;
          addMessage('system', 'Recognition unavailable. Say "Hey GPT" to try again.');
        }
        returnToWakeWordListening();
      }
    }, 200);
  };

  // Normalize common speech-recognition mishearings of medical terms
  const normalizeMedicalTranscript = (text) => {
    return text
      // Norepinephrine mishearings (observed in live log)
      .replace(/\bno reply inference\b/gi, 'Norepinephrine')
      .replace(/\bneuropath narrow\b/gi, 'Norepinephrine')
      .replace(/\bairplane fare\b/gi, 'Norepinephrine')
      .replace(/\bnor epinephrine\b/gi, 'Norepinephrine')
      .replace(/\bnorepinephrin\b/gi, 'Norepinephrine')
      // Vasopressor / Vasopressin mishearings
      .replace(/\brescue preprocessor\b/gi, 'rescue vasopressor')
      .replace(/\bpreprocessor\b/gi, 'vasopressor')
      .replace(/\bvaso pressin\b/gi, 'Vasopressin')
      // Methylene Blue mishearings
      .replace(/\bmethylene\s+dye\b/gi, 'Methylene Blue')
      .replace(/\bmethylene\s+blue\b/gi, 'Methylene Blue')
      // Abbreviation mishearings
      .replace(/\bEBG\b/g, 'ABG')
      .replace(/\bS V R\b/gi, 'SVR')
      .replace(/\bM A P\b/gi, 'MAP')
      .replace(/\bC V P\b/gi, 'CVP')
      .replace(/\bC O\b/gi, 'CO')
      // Number normalization
      .replace(/\bzero point zero four\b/gi, '0.04')
      .replace(/\bzero point zero six\b/gi, '0.06')
      .replace(/\bzero point one\b/gi, '0.1')
      .replace(/\bzero point two\b/gi, '0.2')
      .replace(/\bone point five\b/gi, '1.5')
      .replace(/\bmcg per kg per min\b/gi, 'mcg/kg/min')
      .replace(/\bunits per minute\b/gi, 'units/min')
      .replace(/\bmg per kg\b/gi, 'mg/kg');
  };

  const processCommand = (transcript) => {
    const cleaned = normalizeMedicalTranscript(transcript);
    addMessage('user', cleaned);
    setCurrentTranscript('');
    setIsCapturingCommand(false);
    setDebugStatus('Processing...');
    if (!wsRef.current || wsRef.current.readyState !== WebSocket.OPEN) {
      addMessage('error', 'Not connected to server');
      isContinuousMode.current = false;
      returnToWakeWordListening();
      return;
    }
    // Increment scenario step and send it with the query
    const nextStep = Math.min(scenarioStepRef.current, 20);
    scenarioStepRef.current = Math.min(nextStep + 1, 20);
    setScenarioStep(scenarioStepRef.current);
    sendTextToAI(wsRef.current, cleaned, nextStep);
  };

  const cleanForSpeech = (text) => {
    return text
      .replace(/⚠️|🚨|✅|❌|💊|🔧|📅/g, '')         // remove emoji
      .replace(/dynes·sec\/cm5/gi, 'dynes')            // unit too complex to speak
      .replace(/mcg\/kg\/min/gi, 'micrograms per kilo per minute')
      .replace(/units\/min/gi, 'units per minute')
      .replace(/mg\/kg/gi, 'milligrams per kilo')
      .replace(/≥/g, 'greater than or equal to ')
      .replace(/≤/g, 'less than or equal to ')
      .replace(/→/g, '. ')
      .replace(/MAP below target\./gi, 'MAP is below target.')
      .replace(/\s{2,}/g, ' ')
      .trim();
  };

  const speakResponse = (text) => {
    // Mute microphone during TTS to prevent echo capture
    if (commandRecognitionRef.current) {
      try { commandRecognitionRef.current.abort(); } catch (e) {}
    }
    setIsCapturingCommand(false);

    const utterance = new SpeechSynthesisUtterance(cleanForSpeech(text));
    const voices = window.speechSynthesis.getVoices();
    const femaleVoice =
      voices.find(v => v.lang === 'en-GB' && (v.name.includes('Female') || v.name.includes('female') || v.name.includes('woman'))) ||
      voices.find(v => v.lang === 'en-US' && (v.name.includes('Female') || v.name.includes('Samantha') || v.name.includes('Victoria'))) ||
      voices.find(v => v.lang.includes('en') && v.name.includes('Female')) ||
      voices.find(v => v.lang === 'en-GB') ||
      voices.find(v => v.lang === 'en-US') ||
      voices[0];
    if (femaleVoice) utterance.voice = femaleVoice;
    utterance.rate = 0.85;
    utterance.pitch = 1.1;
    utterance.volume = 0.9;
    setIsAISpeaking(true);
    setDebugStatus('AI speaking...');
    utterance.onend = () => {
      setIsAISpeaking(false);
      noSpeechRetryCount.current = 0;
      // 1800 ms buffer lets audio hardware flush so mic doesn't pick up TTS tail
      setTimeout(() => {
        if (isContinuousMode.current && isSessionActiveRef.current && !isUnmounting.current) {
          setDebugStatus('Ready for next question...');
          playNotificationBeep();
          startCommandCapture();
        } else {
          returnToWakeWordListening();
        }
      }, 1800);
    };
    utterance.onerror = () => {
      setIsAISpeaking(false);
      if (isContinuousMode.current && isSessionActiveRef.current) {
        setTimeout(() => startCommandCapture(), 1000);
      } else {
        returnToWakeWordListening();
      }
    };
    window.speechSynthesis.speak(utterance);
  };

  const returnToWakeWordListening = () => {
    setIsCapturingCommand(false);
    isProcessingWakeWord.current = false;
    isContinuousMode.current = false;
    noSpeechRetryCount.current = 0;
    setDebugStatus('Waiting for "Hey GPT"');
    if (isSessionActiveRef.current && !isUnmounting.current) {
      try { wakeWordRecognitionRef.current.start(); } catch (e) {}
    }
  };

  const addMessage = (type, text) => {
    setMessages(prev => [...prev, {
      type, text,
      timestamp: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })
    }]);
  };

  const handleSelectPatient = (patient) => {
    setSelectedPatient(patient);
    setShowPatientSelector(false);
    addMessage('system', `Patient ${patient.full_name} (MRN: ${patient.mrn}) selected. Click "Start Session" to begin.`);
    if (wsRef.current?.readyState === WebSocket.OPEN) {
      selectPatientForVoiceSession(wsRef.current, patient.id);
    }
  };

  const activateSession = () => {
    if (!selectedPatient) {
      setShowPatientSelector(true);
      addMessage('system', 'Please select a patient to begin.');
      return;
    }
    setIsSessionActive(true);
    isSessionActiveRef.current = true;
    // Reset scenario step counter for fresh session
    scenarioStepRef.current = 1;
    setScenarioStep(1);
    addMessage('system', `Session started with ${selectedPatient.full_name}. Say "Hey GPT" to begin.`);
    connectWebSocket();
    setTimeout(() => {
      try {
        wakeWordRecognitionRef.current.start();
        setDebugStatus('Waiting for "Hey GPT"');
      } catch (e) {
        addMessage('error', 'Failed to start voice recognition. Check microphone permissions.');
      }
    }, 1000);
  };

  const deactivateSession = () => {
    setIsSessionActive(false);
    isSessionActiveRef.current = false;
    isContinuousMode.current = false;
    noSpeechRetryCount.current = 0;
    if (wsRef.current) wsRef.current.close();
    cleanup();
    addMessage('system', 'Session ended.');
  };

  const clearChat = () => { setMessages([]); setCurrentTranscript(''); };

  const stopSpeaking = () => {
    window.speechSynthesis.cancel();
    setIsAISpeaking(false);
    if (isContinuousMode.current) {
      setTimeout(() => startCommandCapture(), 500);
    } else {
      returnToWakeWordListening();
    }
  };

  const getDisplayName = () => {
    if (!userInfo) return 'Doctor';
    if (userInfo.full_name) return userInfo.full_name.replace(/^Dr\.\s*/i, '');
    return userInfo.email?.split('@')[0] || 'Doctor';
  };

  const getDisplayRole = () => {
    if (!userInfo?.role) return '';
    return userInfo.role.charAt(0).toUpperCase() + userInfo.role.slice(1);
  };

  const getMsgLabel = (type) => {
    switch (type) {
      case 'user': return 'You';
      case 'ai': return 'Cardiac GPT';
      case 'system': return 'System';
      case 'error': return 'Error';
      default: return '';
    }
  };

  return (
    <div className="va">
      {/* Header */}
      <header className="va-header">
        <div className="va-header-left">
          <Heart size={16} />
          <span className="va-logo">Cardiac GPT</span>
        </div>
        <div className="va-header-right">
          <span className="va-user-name">Dr. {getDisplayName()}</span>
          <span className="va-divider">|</span>
          <span className="va-user-role">{getDisplayRole()}</span>
          <span className={`va-conn-dot ${isConnected ? 'connected' : ''}`} />
        </div>
      </header>

      {/* Status Bar */}
      <div className="va-status-bar">
        {selectedPatient && <span className="va-patient-tag">{selectedPatient.full_name}</span>}
        <span className={`va-status-text ${isContinuousMode.current ? 'va-hands-free' : ''}`}>
          {isContinuousMode.current ? `HANDS-FREE: ${debugStatus}` : debugStatus}
        </span>
      </div>

      {/* Chat Area */}
      <div className="va-chat">
        {messages.length === 0 && !showPatientSelector ? (
          <div className="va-empty">
            <Mic size={28} />
            <h3>Voice Assistant</h3>
            <p>
              {!selectedPatient
                ? 'Select a patient and start a session to begin.'
                : 'Start the session and say "Hey GPT" followed by your question.'}
            </p>
            {selectedPatient && (
              <div className="va-instructions">
                <p><strong>How to use:</strong></p>
                <ol>
                  <li>Say <strong>"Hey GPT"</strong> to activate</li>
                  <li>Ask your question</li>
                  <li>After the AI responds, ask your next question (no wake word needed)</li>
                  <li>Say <strong>"thank you"</strong> or <strong>"exit"</strong> when done</li>
                </ol>
              </div>
            )}
          </div>
        ) : showPatientSelector ? (
          <div className="va-patient-selector">
            <h3>Select Patient</h3>
            {loadingPatients ? (
              <p className="va-loading"><Loader2 size={14} className="spin-icon" /> Loading...</p>
            ) : (
              <>
                <div className="va-patient-list">
                  {patients.map(patient => (
                    <button key={patient.id} className="va-patient-item" onClick={() => handleSelectPatient(patient)}>
                      <div className="va-patient-main">
                        <strong>{patient.first_name} {patient.last_name}</strong>
                        <code>{patient.mrn}</code>
                      </div>
                      <div className="va-patient-meta">
                        {patient.date_of_birth ? `Age: ${new Date().getFullYear() - new Date(patient.date_of_birth).getFullYear()}` : ''}
                        {patient.gender ? ` \u00B7 ${patient.gender}` : ''}
                        {patient.blood_type ? ` \u00B7 ${patient.blood_type}` : ''}
                      </div>
                    </button>
                  ))}
                </div>
                <button className="va-btn-secondary va-full" onClick={() => setShowPatientSelector(false)}>Cancel</button>
              </>
            )}
          </div>
        ) : (
          <div className="va-messages">
            {messages.map((msg, idx) => (
              <div key={idx} className={`va-msg va-msg-${msg.type}`}>
                <div className="va-msg-header">
                  <span className="va-msg-sender">{getMsgLabel(msg.type)}</span>
                  <span className="va-msg-time">{msg.timestamp}</span>
                </div>
                <div className="va-msg-body">{msg.text}</div>
              </div>
            ))}

            {isAISpeaking && (
              <div className="va-indicator">
                <Volume2 size={14} />
                <span>AI speaking...</span>
                <button className="va-btn-stop" onClick={stopSpeaking}>Stop</button>
              </div>
            )}

            {isListeningForWakeWord && !isContinuousMode.current && (
              <div className="va-indicator va-indicator-wake">
                <Mic size={14} />
                <span>Say "Hey GPT"</span>
              </div>
            )}

            {isCapturingCommand && (
              <div className="va-indicator va-indicator-listen">
                <Mic size={14} />
                <span>{isContinuousMode.current ? 'Listening (hands-free)...' : 'Listening...'}</span>
                {currentTranscript && (
                  <div className="va-interim">{currentTranscript}</div>
                )}
              </div>
            )}

            <div ref={messagesEndRef} />
          </div>
        )}
      </div>

      {/* Controls */}
      <div className="va-controls">
        <button className="va-btn-secondary" onClick={clearChat} disabled={messages.length === 0}>
          <Trash2 size={14} /> Clear
        </button>

        <button
          className={`va-btn-primary ${isSessionActive ? 'va-btn-danger' : ''}`}
          onClick={isSessionActive ? deactivateSession : activateSession}
          disabled={!selectedPatient && !isSessionActive}
        >
          {isSessionActive ? <><Square size={14} /> End Session</> : <><Mic size={14} /> Start Session</>}
        </button>

        {!selectedPatient && (
          <button className="va-btn-secondary" onClick={() => setShowPatientSelector(true)}>
            <User size={14} /> Select Patient
          </button>
        )}

        {isContinuousMode.current && (
          <button
            className="va-btn-secondary va-btn-warn"
            onClick={() => {
              isContinuousMode.current = false;
              noSpeechRetryCount.current = 0;
              addMessage('system', 'Exited hands-free mode. Say "Hey GPT" to continue.');
              returnToWakeWordListening();
            }}
          >
            <MicOff size={14} /> Exit Hands-Free
          </button>
        )}
      </div>

      {/* Footer */}
      <div className="va-footer">
        <button className="va-btn-back" onClick={() => navigate('/dashboard')}>
          <ArrowLeft size={14} /> Dashboard
        </button>
        <div className="va-footer-status">
          {isSessionActive && (
            <span className="va-session-badge">
              <Circle size={8} fill="currentColor" /> Active
              {isContinuousMode.current && ' \u00B7 Hands-Free'}
            </span>
          )}
        </div>
      </div>
    </div>
  );
};

export default VoiceAssistant;
