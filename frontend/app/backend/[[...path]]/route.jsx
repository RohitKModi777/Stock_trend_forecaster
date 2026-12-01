export const dynamic = "force-dynamic";
export const maxDuration = 60;

const DEFAULT_PROD_API = "https://alert-generosity-production-251305f5.up.railway.app";

const HOP = new Set([
  "connection",
  "keep-alive",
  "proxy-authenticate",
  "proxy-authorization",
  "te",
  "trailers",
  "transfer-encoding",
  "upgrade",
  "content-encoding",
  "content-length",
]);

async function proxy(request, context) {
  const params = await context.params;
  const parts = (params.path || []).filter(Boolean);
  const incoming = new URL(request.url);
  const fallbackBase =
    process.env.VERCEL || process.env.NODE_ENV === "production"
      ? DEFAULT_PROD_API
      : "http://127.0.0.1:8000";
  const base = (process.env.API_URL || fallbackBase).replace(/\/$/, "");
  const target = `${base}/${parts.join("/")}${incoming.search}`;
  const headers = new Headers();
  for (const name of ["cookie", "content-type", "x-csrf-token", "accept", "x-forwarded-for"]) {
    const value = request.headers.get(name);
    if (value) headers.set(name, value);
  }
  const init = {
    method: request.method,
    headers,
    cache: "no-store",
    redirect: "manual",
    signal: AbortSignal.timeout(55000),
  };
  if (!["GET", "HEAD"].includes(request.method)) {
    const textBody = await request.text();
    if (textBody) {
      init.body = textBody;
    }
  }
  let upstream;
  try {
    upstream = await fetch(target, init);
  } catch (err) {
    const isTimeout = err?.name === "TimeoutError" || err?.name === "AbortError";
    return Response.json(
      {
        error: isTimeout
          ? "The forecast engine is waking up (cold start). Please wait a few seconds and try again."
          : `The forecast engine is not reachable at ${base}.`,
      },
      { status: isTimeout ? 504 : 502 },
    );
  }
  const responseHeaders = new Headers();
  upstream.headers.forEach((value, key) => {
    if (!HOP.has(key.toLowerCase()) && key.toLowerCase() !== "set-cookie") {
      responseHeaders.set(key, value);
    }
  });
  const cookies = typeof upstream.headers.getSetCookie === "function" ? upstream.headers.getSetCookie() : [];
  for (const cookie of cookies) responseHeaders.append("set-cookie", cookie);
  return new Response(await upstream.arrayBuffer(), {
    status: upstream.status,
    headers: responseHeaders,
  });
}

export const GET = proxy;
export const POST = proxy;
export const PUT = proxy;
export const PATCH = proxy;
export const DELETE = proxy;
