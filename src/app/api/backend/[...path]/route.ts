/**
 * Same-origin proxy to the FastAPI backend (BACKEND_URL, server-only).
 *
 * Keeping the backend behind this origin makes its session cookie first-party
 * (HttpOnly, SameSite=Lax) and means the browser never talks to the backend
 * directly. Only an explicit allowlist of headers is forwarded each way.
 * GitHub tokens never pass through here: they live encrypted in the backend.
 */
import type { NextRequest } from "next/server";

const BACKEND_URL = (process.env.BACKEND_URL ?? "http://127.0.0.1:8000").replace(/\/$/, "");

const FORWARD_REQUEST_HEADERS = [
  "accept",
  "content-type",
  "cookie",
  "origin",
  "x-sos-csrf",
  // Client address as set by the hosting platform (per-visitor rate limits, e.g. the project assistant)
  "x-forwarded-for",
  // GitHub webhooks (signature is verified by the backend against the raw body)
  "x-github-event",
  "x-github-delivery",
  "x-hub-signature-256",
];
const FORWARD_RESPONSE_HEADERS = ["content-type", "location", "cache-control", "retry-after"];
const MAX_BODY_BYTES = 5 * 1024 * 1024;

async function proxy(request: NextRequest, ctx: { params: Promise<{ path: string[] }> }): Promise<Response> {
  const { path } = await ctx.params;
  if (!path.length || path.some((seg) => seg === ".." || seg === "." || seg.includes("\\"))) {
    return Response.json({ detail: "Invalid path." }, { status: 400 });
  }
  const target = `${BACKEND_URL}/${path.map(encodeURIComponent).join("/")}${request.nextUrl.search}`;

  const headers = new Headers();
  for (const name of FORWARD_REQUEST_HEADERS) {
    const value = request.headers.get(name);
    if (value) headers.set(name, value);
  }

  let body: ArrayBuffer | undefined;
  if (request.method !== "GET" && request.method !== "HEAD") {
    const declared = Number(request.headers.get("content-length") ?? 0);
    if (declared > MAX_BODY_BYTES) return Response.json({ detail: "Payload too large." }, { status: 413 });
    body = await request.arrayBuffer();
    if (body.byteLength > MAX_BODY_BYTES) return Response.json({ detail: "Payload too large." }, { status: 413 });
  }

  let upstream: Response;
  try {
    upstream = await fetch(target, {
      method: request.method,
      headers,
      body,
      redirect: "manual",
      cache: "no-store",
    });
  } catch {
    return Response.json({ detail: "Backend unavailable." }, { status: 502 });
  }

  const out = new Headers({ "cache-control": "no-store" });
  for (const name of FORWARD_RESPONSE_HEADERS) {
    const value = upstream.headers.get(name);
    if (value) out.set(name, value);
  }
  for (const cookie of upstream.headers.getSetCookie()) out.append("set-cookie", cookie);

  const payload = upstream.status === 204 || request.method === "HEAD" ? null : await upstream.arrayBuffer();
  return new Response(payload, { status: upstream.status, headers: out });
}

export const GET = proxy;
export const POST = proxy;
export const PATCH = proxy;
export const DELETE = proxy;
