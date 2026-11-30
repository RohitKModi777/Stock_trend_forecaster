async function request(path) {
  let response;
  try {
    response = await fetch(path, { cache: "no-store", credentials: "include" });
  } catch {
    throw new Error("The forecast engine is not reachable on port 8000.");
  }

  const text = await response.text();
  let data = null;
  if (text) {
    try {
      data = JSON.parse(text);
    } catch {
      data = null;
    }
  }

  if (!response.ok) {
    const message = data?.error
      || (response.status >= 500
        ? "The forecast engine is not reachable on port 8000."
        : `Request failed (${response.status}).`);
    throw new Error(message);
  }

  return data ?? {};
}

export function apiGet(path, ticker, params = {}) {
  const q = new URLSearchParams();
  if (ticker) q.set("ticker", ticker);
  for (const [k, v] of Object.entries(params)) {
    if (v !== undefined && v !== null && v !== "") {
      q.set(k, String(v));
    }
  }
  const query = q.toString() ? `?${q.toString()}` : "";
  return request(`/backend${path}${query}`);
}
