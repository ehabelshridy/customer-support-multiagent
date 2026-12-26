const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || "http://localhost:8000";
const SESSION_KEY = "support-desk-session";

export function loadSession() {
  try {
    return JSON.parse(sessionStorage.getItem(SESSION_KEY));
  } catch {
    return null;
  }
}

export function saveSession(session) {
  try {
    if (session) sessionStorage.setItem(SESSION_KEY, JSON.stringify(session));
    else sessionStorage.removeItem(SESSION_KEY);
  } catch {
    // storage unavailable: the user just has to log in again after a reload
  }
}

let token = loadSession()?.token ?? null;
let onUnauthorized = () => {};

export const setToken = (value) => (token = value);
export const setUnauthorizedHandler = (handler) => (onUnauthorized = handler);

async function request(path, options = {}) {
  const res = await fetch(`${API_BASE_URL}${path}`, {
    headers: {
      "Content-Type": "application/json",
      ...(token && { Authorization: `Bearer ${token}` }),
    },
    ...options,
  });
  if (!res.ok) {
    const body = await res.json().catch(() => ({}));
    if (res.status === 401 && path !== "/login") onUnauthorized();
    throw new Error(body.detail || `Request failed: ${res.status}`);
  }
  return res.json();
}

export const api = {
  login: (username, password) =>
    request("/login", { method: "POST", body: JSON.stringify({ username, password }) }),

  createTicket: (message) =>
    request("/tickets", { method: "POST", body: JSON.stringify({ message }) }),

  listTickets: () => request("/tickets"),

  getTicket: (threadId) => request(`/tickets/${threadId}`),

  approveTicket: (threadId, decision, notes) =>
    request(`/tickets/${threadId}/approve`, {
      method: "POST",
      body: JSON.stringify({ decision, notes }),
    }),
};
