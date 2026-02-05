const API_BASE_URL = 'http://localhost:8000/api';

// Helper function to get token with validation
const getAuthToken = () => {
  const token = localStorage.getItem('token');
  if (!token) {
    // If no token, redirect to login
    window.location.href = '/login';
    return null;
  }
  return token;
};

// Helper function to handle API responses
const handleResponse = async (response) => {
  const data = await response.json();
  
  // If we get a 401, the token is invalid/expired
  if (response.status === 401) {
    // Clear the token and redirect to login
    localStorage.removeItem('token');
    window.location.href = '/login';
  }
  
  return {
    data,
    ok: response.ok,
    status: response.status
  };
};

// Auth API
export const authAPI = {
  login: async (email, password) => {
    // OAuth2PasswordRequestForm expects form data with 'username' field
    const formData = new FormData();
    formData.append('username', email);  // Backend expects 'username' field for email
    formData.append('password', password);
    
    const response = await fetch(`${API_BASE_URL}/auth/login`, {
      method: 'POST',
      body: formData  // No Content-Type header for FormData
    });
    return handleResponse(response);
  },
  register: async (userData) => {
    const response = await fetch(`${API_BASE_URL}/auth/register`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(userData)
    });
    return handleResponse(response);
  },
  me: async () => {
    const token = getAuthToken();
    if (!token) return { ok: false, status: 401, data: { detail: 'No token' } };
    
    const response = await fetch(`${API_BASE_URL}/auth/me`, {
      headers: { 'Authorization': `Bearer ${token}` }
    });
    return handleResponse(response);
  },
  getCurrentUser: async () => {
    const token = getAuthToken();
    if (!token) return { ok: false, status: 401, data: { detail: 'No token' } };
    
    const response = await fetch(`${API_BASE_URL}/auth/me`, {
      headers: { 'Authorization': `Bearer ${token}` }
    });
    return handleResponse(response);
  }
};

// Assistant API
export const assistantAPI = {
  getAll: async () => {
    const token = getAuthToken();
    if (!token) return { ok: false, status: 401, data: { detail: 'No token' } };
    
    const response = await fetch(`${API_BASE_URL}/assistants/`, {
      headers: { 'Authorization': `Bearer ${token}` }
    });
    return handleResponse(response);
  },
  getById: async (id) => {
    const token = getAuthToken();
    if (!token) return { ok: false, status: 401, data: { detail: 'No token' } };
    
    const response = await fetch(`${API_BASE_URL}/assistants/${id}`, {
      headers: { 'Authorization': `Bearer ${token}` }
    });
    return handleResponse(response);
  },
  create: async (data) => {
    const token = getAuthToken();
    if (!token) return { ok: false, status: 401, data: { detail: 'No token' } };
    
    const response = await fetch(`${API_BASE_URL}/assistants/`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        'Authorization': `Bearer ${token}`
      },
      body: JSON.stringify(data)
    });
    return handleResponse(response);
  },
  update: async (id, data) => {
    const token = getAuthToken();
    if (!token) return { ok: false, status: 401, data: { detail: 'No token' } };
    
    const response = await fetch(`${API_BASE_URL}/assistants/${id}`, {
      method: 'PUT',
      headers: {
        'Content-Type': 'application/json',
        'Authorization': `Bearer ${token}`
      },
      body: JSON.stringify(data)
    });
    return handleResponse(response);
  },
  delete: async (id) => {
    const token = getAuthToken();
    if (!token) return { ok: false, status: 401, data: { detail: 'No token' } };
    
    const response = await fetch(`${API_BASE_URL}/assistants/${id}`, {
      method: 'DELETE',
      headers: { 'Authorization': `Bearer ${token}` }
    });
    return handleResponse(response);
  }
};

// Resume API
export const resumeAPI = {
  getAll: async () => {
    const token = getAuthToken();
    if (!token) return { ok: false, status: 401, data: { detail: 'No token' } };
    
    const response = await fetch(`${API_BASE_URL}/resume/`, {
      headers: { 'Authorization': `Bearer ${token}` }
    });
    return handleResponse(response);
  },
  upload: async (formData) => {
    const token = getAuthToken();
    if (!token) return { ok: false, status: 401, data: { detail: 'No token' } };
    
    const response = await fetch(`${API_BASE_URL}/resume/upload`, {
      method: 'POST',
      headers: { 'Authorization': `Bearer ${token}` },
      body: formData
    });
    return handleResponse(response);
  },
  getById: async (id) => {
    const token = getAuthToken();
    if (!token) return { ok: false, status: 401, data: { detail: 'No token' } };
    
    const response = await fetch(`${API_BASE_URL}/resume/${id}`, {
      headers: { 'Authorization': `Bearer ${token}` }
    });
    return handleResponse(response);
  },
  delete: async (id) => {
    const token = getAuthToken();
    if (!token) return { ok: false, status: 401, data: { detail: 'No token' } };
    
    const response = await fetch(`${API_BASE_URL}/resume/${id}`, {
      method: 'DELETE',
      headers: { 'Authorization': `Bearer ${token}` }
    });
    return handleResponse(response);
  }
};

// Projects API
export const projectsAPI = {
  getAll: async () => {
    const token = getAuthToken();
    if (!token) return { ok: false, status: 401, data: { detail: 'No token' } };
    
    const response = await fetch(`${API_BASE_URL}/projects/`, {
      headers: { 'Authorization': `Bearer ${token}` }
    });
    return handleResponse(response);
  },
  create: async (data) => {
    const token = getAuthToken();
    if (!token) return { ok: false, status: 401, data: { detail: 'No token' } };
    
    const response = await fetch(`${API_BASE_URL}/projects/`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        'Authorization': `Bearer ${token}`
      },
      body: JSON.stringify(data)
    });
    return handleResponse(response);
  },
  update: async (id, data) => {
    const token = getAuthToken();
    if (!token) return { ok: false, status: 401, data: { detail: 'No token' } };
    
    const response = await fetch(`${API_BASE_URL}/projects/${id}`, {
      method: 'PUT',
      headers: {
        'Content-Type': 'application/json',
        'Authorization': `Bearer ${token}`
      },
      body: JSON.stringify(data)
    });
    return handleResponse(response);
  },
  delete: async (id) => {
    const token = getAuthToken();
    if (!token) return { ok: false, status: 401, data: { detail: 'No token' } };
    
    const response = await fetch(`${API_BASE_URL}/projects/${id}`, {
      method: 'DELETE',
      headers: { 'Authorization': `Bearer ${token}` }
    });
    return handleResponse(response);
  }
};

// Chat API
export const chatAPI = {
  getSessions: async () => {
    const token = getAuthToken();
    if (!token) return { ok: false, status: 401, data: { detail: 'No token' } };
    
    const response = await fetch(`${API_BASE_URL}/chat/sessions`, {
      headers: { 'Authorization': `Bearer ${token}` }
    });
    return handleResponse(response);
  },
  createSession: async (sessionName) => {
    const token = getAuthToken();
    if (!token) return { ok: false, status: 401, data: { detail: 'No token' } };
    
    const response = await fetch(`${API_BASE_URL}/chat/sessions`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        'Authorization': `Bearer ${token}`
      },
      body: JSON.stringify({ session_name: sessionName })
    });
    return handleResponse(response);
  },
  getSessionMessages: async (sessionId) => {
    const token = getAuthToken();
    if (!token) return { ok: false, status: 401, data: { detail: 'No token' } };
    
    const response = await fetch(`${API_BASE_URL}/chat/sessions/${sessionId}/messages`, {
      headers: { 'Authorization': `Bearer ${token}` }
    });
    return handleResponse(response);
  },
  sendMessage: async (data) => {
    const token = getAuthToken();
    if (!token) return { ok: false, status: 401, data: { detail: 'No token' } };
    
    const response = await fetch(`${API_BASE_URL}/chat/message`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        'Authorization': `Bearer ${token}`
      },
      body: JSON.stringify(data)
    });
    return handleResponse(response);
  },
  deleteSession: async (sessionId) => {
    const token = getAuthToken();
    if (!token) return { ok: false, status: 401, data: { detail: 'No token' } };
    
    const response = await fetch(`${API_BASE_URL}/chat/sessions/${sessionId}`, {
      method: 'DELETE',
      headers: { 'Authorization': `Bearer ${token}` }
    });
    return handleResponse(response);
  }
};

// Interview API
export const interviewAPI = {
  createSession: async (assistantId, sessionName) => {
    const token = getAuthToken();
    if (!token) return { ok: false, status: 401, data: { detail: 'No token' } };
    
    const response = await fetch(`${API_BASE_URL}/interview/create-session`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        'Authorization': `Bearer ${token}`
      },
      body: JSON.stringify({
        assistant_id: assistantId,
        session_name: sessionName
      })
    });
    return handleResponse(response);
  },
  
  processTranscription: async (sessionId, text, speaker, timestamp) => {
    const token = getAuthToken();
    if (!token) return { ok: false, status: 401, data: { detail: 'No token' } };
    
    const response = await fetch(`${API_BASE_URL}/interview/process-transcription`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        'Authorization': `Bearer ${token}`
      },
      body: JSON.stringify({
        session_id: sessionId,
        text: text,
        speaker: speaker,
        timestamp: timestamp
      })
    });
    return handleResponse(response);
  },
  
  generateAIResponse: async (sessionId, question, context = []) => {
    const token = getAuthToken();
    if (!token) return { ok: false, status: 401, data: { detail: 'No token' } };
    
    const response = await fetch(`${API_BASE_URL}/interview/generate-ai-response`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        'Authorization': `Bearer ${token}`
      },
      body: JSON.stringify({
        session_id: sessionId,
        question: question,
        context: context
      })
    });
    return handleResponse(response);
  },
  
  getSessions: async () => {
    const token = getAuthToken();
    if (!token) return { ok: false, status: 401, data: { detail: 'No token' } };
    
    const response = await fetch(`${API_BASE_URL}/interview/sessions`, {
      headers: { 'Authorization': `Bearer ${token}` }
    });
    return handleResponse(response);
  },
  
  getSessionMessages: async (sessionId) => {
    const token = getAuthToken();
    if (!token) return { ok: false, status: 401, data: { detail: 'No token' } };
    
    const response = await fetch(`${API_BASE_URL}/interview/session/${sessionId}/messages`, {
      headers: { 'Authorization': `Bearer ${token}` }
    });
    return handleResponse(response);
  }
};

// Default export for backward compatibility
const api = {
  auth: authAPI,
  assistants: assistantAPI,
  resume: resumeAPI,
  projects: projectsAPI,
  chat: chatAPI,
  interview: interviewAPI
};

export default api;

