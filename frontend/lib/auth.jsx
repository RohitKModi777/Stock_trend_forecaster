function readCookie(name) {
  if (typeof document === "undefined") return "";
  const parts = document.cookie.split(";").map((part) => part.trim());
  const found = parts.find((part) => part.startsWith(`${name}=`));
  return found ? decodeURIComponent(found.slice(name.length + 1)) : "";
}

async function parse(response) {
  const text = await response.text();
  let data = {};
  if (text) {
    try {
      data = JSON.parse(text);
    } catch {
      data = {};
    }
  }
  if (!response.ok) {
    const error = new Error(data.error || "The request could not be completed.");
    error.code = data.code;
    error.status = response.status;
    throw error;
  }
  return data;
}

export async function ensureCsrf() {
  if (!readCookie("st_csrf")) {
    await fetch("/backend/api/auth/csrf", { credentials: "include", cache: "no-store" });
  }
  return readCookie("st_csrf");
}

export async function apiSend(method, path, body) {
  const csrf = await ensureCsrf();
  const response = await fetch(`/backend${path}`, {
    method,
    credentials: "include",
    cache: "no-store",
    headers: {
      "Content-Type": "application/json",
      "X-CSRF-Token": csrf,
    },
    body: body === undefined ? undefined : JSON.stringify(body),
  });
  return parse(response);
}

export async function apiSession(path) {
  const response = await fetch(`/backend${path}`, { credentials: "include", cache: "no-store" });
  return parse(response);
}

export function passwordScore(password) {
  let score = 0;
  if (password.length >= 10) score += 1;
  if (/[a-z]/.test(password) && /[A-Z]/.test(password)) score += 1;
  if (/\d/.test(password)) score += 1;
  if (/[^A-Za-z0-9]/.test(password) || password.length >= 14) score += 1;
  return score;
}
