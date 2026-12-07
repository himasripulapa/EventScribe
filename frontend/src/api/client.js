import axios from "axios";

export const TOKEN_STORAGE_KEY = "eventscribe_token";
export const USER_STORAGE_KEY = "eventscribe_user";

export const API_BASE_URL =
  import.meta.env.VITE_API_URL?.trim() || "http://127.0.0.1:8000";

let unauthorizedHandler = null;

export function setUnauthorizedHandler(handler) {
  unauthorizedHandler = handler;
}

export function extractApiError(error, fallbackMessage = "Something went wrong.") {
  if (!error) return fallbackMessage;
  if (!error.response) {
    return "Cannot reach the EventScribe server. Check that the backend is running.";
  }

  const { data, status } = error.response;
  const detail = data?.detail;

  if (typeof detail === "string" && detail.trim()) {
    return detail;
  }
  if (Array.isArray(detail) && detail.length > 0) {
    return detail
      .map((item) => {
        const loc = Array.isArray(item.loc)
          ? item.loc.filter((part) => part !== "body").join(".")
          : "";
        return loc ? `${loc}: ${item.msg}` : item.msg;
      })
      .join(" | ");
  }
  if (detail && typeof detail === "object" && typeof detail.message === "string") {
    return detail.message;
  }
  if (status === 429) {
    return "Too many requests. Please wait a moment and try again.";
  }
  return fallbackMessage;
}

export async function extractBlobApiError(error, fallbackMessage = "Download failed.") {
  const data = error?.response?.data;
  if (typeof Blob !== "undefined" && data instanceof Blob) {
    try {
      const text = await data.text();
      const parsed = JSON.parse(text);
      if (parsed && typeof parsed.detail === "string" && parsed.detail.trim()) {
        return parsed.detail;
      }
    } catch {
      // Fallback to standard extractor if blob body is not JSON
    }
  }
  return extractApiError(error, fallbackMessage);
}

const apiClient = axios.create({
  baseURL: API_BASE_URL,
  timeout: 30000,
});

apiClient.interceptors.request.use((config) => {
  const token = localStorage.getItem(TOKEN_STORAGE_KEY);
  if (token) {
    config.headers = config.headers || {};
    config.headers.Authorization = `Bearer ${token}`;
  }
  return config;
});

apiClient.interceptors.response.use(
  (response) => response,
  (error) => {
    const status = error?.response?.status;
    const requestUrl = error?.config?.url || "";
    const isAuthAttempt =
      requestUrl.includes("/auth/login") || requestUrl.includes("/auth/register");

    if (status === 401 && !isAuthAttempt) {
      localStorage.removeItem(TOKEN_STORAGE_KEY);
      localStorage.removeItem(USER_STORAGE_KEY);
      if (typeof unauthorizedHandler === "function") {
        unauthorizedHandler();
      }
    }
    return Promise.reject(error);
  }
);

export default apiClient;
