// src/services/api.js
/**
 * API Service Layer
 * Handles all HTTP requests to the backend
 */

const API_BASE_URL = "http://localhost:8000";

const getAuthHeaders = (extra = {}) => {
  const token = localStorage.getItem("token");
  return {
    ...(token ? { Authorization: `Bearer ${token}` } : {}),
    ...extra,
  };
};

const handleResponse = async (res) => {
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    const error = new Error(err.detail || res.statusText);
    error.response = { data: err, status: res.status };
    throw error;
  }
  return { data: await res.json(), status: res.status };
};

// ==================== AUTHENTICATION ====================

export const authAPI = {
  login: async (credentials) => {
    try {
      const res = await fetch(`${API_BASE_URL}/api/auth/login`, {
        method: "POST",
        headers: getAuthHeaders({ "Content-Type": "application/json" }),
        body: JSON.stringify({
          username: credentials.email,
          password: credentials.password,
        }),
      });
      const { data } = await handleResponse(res);
      console.log("✅ Login successful:", data);
      return {
        data: {
          access_token: data.access_token,
          user_info: data.user,
        },
      };
    } catch (error) {
      console.error("❌ Login error:", error.response?.data);
      throw error;
    }
  },

  signup: async (userData) => {
    try {
      const res = await fetch(`${API_BASE_URL}/api/auth/signup`, {
        method: "POST",
        headers: getAuthHeaders({ "Content-Type": "application/json" }),
        body: JSON.stringify(userData),
      });
      const result = await handleResponse(res);
      console.log("✅ Signup successful:", result.data);
      return result;
    } catch (error) {
      console.error("❌ Signup error:", error.response?.data);
      throw error;
    }
  },

  getCurrentUser: async () => {
    try {
      const res = await fetch(`${API_BASE_URL}/api/auth/me`, {
        headers: getAuthHeaders(),
      });
      return handleResponse(res);
    } catch (error) {
      console.error("❌ Get current user error:", error);
      throw error;
    }
  },
};

// ==================== PATIENTS ====================

export const patientAPI = {
  getPatients: async () => {
    try {
      const res = await fetch(`${API_BASE_URL}/api/patients`, {
        headers: getAuthHeaders(),
      });
      return handleResponse(res);
    } catch (error) {
      console.error("❌ Get patients error:", error);
      throw error;
    }
  },

  getPatientById: async (patientId) => {
    try {
      const res = await fetch(`${API_BASE_URL}/api/patients/${patientId}`, {
        headers: getAuthHeaders(),
      });
      return handleResponse(res);
    } catch (error) {
      console.error("❌ Get patient error:", error);
      throw error;
    }
  },

  searchPatientByMRN: async (mrn) => {
    try {
      const res = await fetch(`${API_BASE_URL}/api/patients/search/${mrn}`, {
        headers: getAuthHeaders(),
      });
      return handleResponse(res);
    } catch (error) {
      console.error("❌ Search patient error:", error);
      throw error;
    }
  },

  createPatient: async (patientData) => {
    try {
      const res = await fetch(`${API_BASE_URL}/api/patients`, {
        method: "POST",
        headers: getAuthHeaders({ "Content-Type": "application/json" }),
        body: JSON.stringify(patientData),
      });
      return handleResponse(res);
    } catch (error) {
      console.error("❌ Create patient error:", error);
      throw error;
    }
  },
};

// ==================== VITAL SIGNS ====================

export const vitalSignsAPI = {
  recordVitals: async (vitalsData) => {
    try {
      const res = await fetch(`${API_BASE_URL}/api/vital-signs`, {
        method: "POST",
        headers: getAuthHeaders({ "Content-Type": "application/json" }),
        body: JSON.stringify(vitalsData),
      });
      return handleResponse(res);
    } catch (error) {
      console.error("❌ Record vitals error:", error);
      throw error;
    }
  },
};

// ==================== FILE UPLOAD ====================

export const uploadAPI = {
  uploadFile: async (file, fileType, patientId) => {
    try {
      const formData = new FormData();
      formData.append("file", file);
      formData.append("file_type", fileType);
      if (patientId) formData.append("patient_id", patientId);

      // No Content-Type header — browser sets it automatically with boundary for multipart
      const res = await fetch(`${API_BASE_URL}/api/upload`, {
        method: "POST",
        headers: getAuthHeaders(),
        body: formData,
      });
      return handleResponse(res);
    } catch (error) {
      console.error("❌ File upload error:", error);
      throw error;
    }
  },
};

// ==================== WEBSOCKET CONNECTION ====================

export const createVoiceWebSocket = (userId) => {
  const wsUrl = `ws://localhost:8000/ws/voice-chat/${encodeURIComponent(userId)}`;
  console.log("🔌 Connecting to WebSocket:", wsUrl);

  const ws = new WebSocket(wsUrl);

  ws.onopen = () => console.log("✅ WebSocket connected");
  ws.onerror = (error) => console.error("❌ WebSocket error:", error);
  ws.onclose = () => console.log("🔌 WebSocket disconnected");

  return ws;
};

export const selectPatientForVoiceSession = (ws, patientId) => {
  if (ws.readyState === WebSocket.OPEN) {
    ws.send(JSON.stringify({ type: "select_patient", patient_id: patientId }));
    console.log("📤 Selected patient:", patientId);
  } else {
    console.error("❌ WebSocket not connected");
  }
};

export const sendTextToAI = (ws, text, scenarioStep = null) => {
  if (ws.readyState === WebSocket.OPEN) {
    const payload = { type: "text", text };
    if (scenarioStep !== null) payload.scenario_step = scenarioStep;
    ws.send(JSON.stringify(payload));
    console.log("📤 Sent query to AI:", text, scenarioStep ? `(step ${scenarioStep})` : "");
  } else {
    console.error("❌ WebSocket not connected");
  }
};

// ==================== HEALTH CHECK ====================

export const healthAPI = {
  checkHealth: async () => {
    try {
      const res = await fetch(`${API_BASE_URL}/health`, {
        headers: getAuthHeaders(),
      });
      return handleResponse(res);
    } catch (error) {
      console.error("❌ Health check error:", error);
      throw error;
    }
  },
};
