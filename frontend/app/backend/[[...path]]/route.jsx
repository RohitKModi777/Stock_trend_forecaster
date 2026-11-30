export const dynamic = "force-dynamic";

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
  const base = (process.env.API_URL || "http://127.0.0.1:8000").replace(/\/$/, "");
  const target = `${base}/${parts.join("/")}${incoming.search}`;
  const headers = new Headers();
  for (const name of ["cookie", "content-type", "x-csrf-token", "accept"]) {
    const value = request.headers.get(name);
    if (value) headers.set(name, value);
  }
  const init = { method: request.method, headers, cache: "no-store", redirect: "manual" };
  if (!["GET", "HEAD"].includes(request.method)) {
    const textBody = await request.text();
    if (textBody) {
      init.body = textBody;
    }
  }
  let upstream;
  try {
    upstream = await fetch(target, init);
  } catch {
    return Response.json(
      { error: "The forecast engine is not reachable on port 8000." },
      { status: 502 },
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
