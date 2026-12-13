export const AI_API_BASE = (import.meta.env.VITE_AI_API_URL || "http://localhost:5001").replace(/\/$/, "");
// In production, route auth through Vercel's same-origin rewrite to avoid
// browser CORS and third-party cookie restrictions between Vercel and Render.
const authApiBase = import.meta.env.PROD
  ? ""
  : import.meta.env.VITE_AUTH_API_URL || "http://localhost:3000";

export const AUTH_API_BASE = authApiBase.replace(/\/$/, "");
