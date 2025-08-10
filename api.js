import axios from "axios";

const api = axios.create({
  baseURL: import.meta.env.VITE_API_BASE || "http://127.0.0.1:8000",
  timeout: 20000,
});

export const chatAsk = (question) =>
  api.post("/chat", { question }).then(r => r.data);

// Normalize the employees API to { count, results }
export const searchEmployees = async (params) => {
  const res = await api.get("/employees", { params });
  const list = Array.isArray(res.data) ? res.data : [];
  return { count: list.length, results: list };
};

export default api;
