// sites_build.py prepends the audited assets and response headers to this module.

const maxInput = 36 * 1024 * 1024;
const maxOutput = 50 * 1024 * 1024;
const conversionPath = /^\/(?:convert|(?:v11|pdf-local|document-studio)\/[a-z0-9-]{1,80})$/;
const contentTypes = {
  html: "text/html; charset=utf-8",
  js: "text/javascript; charset=utf-8",
  css: "text/css; charset=utf-8",
  svg: "image/svg+xml",
  txt: "text/plain; charset=utf-8",
};

function error(status, message) {
  return new Response(message, {
    status,
    headers: { ...siteHeaders, "content-type": "text/plain; charset=utf-8", "cache-control": "no-store" },
  });
}

function conversionOrigin(value) {
  try {
    const url = new URL(value);
    if (url.protocol === "https:" && url.href === url.origin + "/") return url.origin;
  } catch {
    // A missing or malformed binding keeps conversions disabled.
  }
}

async function convert(request, url, env) {
  if (request.headers.get("origin") !== url.origin) return error(403, "Same-origin request required.");
  if (url.search.length > 2049 || (url.pathname !== "/convert" && url.search)) {
    return error(400, "Invalid conversion URL.");
  }
  const declaredLength = request.headers.get("content-length") || "";
  if (!/^[0-9]{1,8}$/.test(declaredLength)) return error(411, "File length required.");
  const length = Number(declaredLength);
  if (length < 1 || length > maxInput) return error(413, "File exceeds the conversion limit.");
  const options = request.headers.get("x-nova-options") || "";
  if (!/^[A-Za-z0-9+/=]{0,4096}$/.test(options)) return error(400, "Invalid conversion options.");

  const origin = conversionOrigin(env.NOVA_CONVERSION_ORIGIN);
  if (!origin || !/^[A-Za-z0-9_-]{43,128}$/.test(env.NOVA_CONVERSION_TOKEN || "")) {
    return error(503, "Conversion service is not connected.");
  }
  try {
    const body = await request.arrayBuffer();
    if (body.byteLength !== length) return error(400, "File length does not match.");
    const result = await fetch(origin + url.pathname + url.search, {
      method: "POST",
      redirect: "error",
      signal: AbortSignal.timeout(128_000),
      headers: {
        authorization: `Bearer ${env.NOVA_CONVERSION_TOKEN}`,
        "content-type": "application/octet-stream",
        "x-nova-options": options,
      },
      body,
    });
    if (result.status !== 200) {
      await result.body?.cancel();
      const status = [400, 404, 408, 413, 422, 429, 504].includes(result.status) ? result.status : 502;
      return error(status, "Conversion service could not complete the request.");
    }
    const contentType = result.headers.get("content-type");
    const disposition = result.headers.get("content-disposition");
    const outputLength = result.headers.get("content-length") || "";
    if (!contentType || !disposition || !/^[0-9]{1,8}$/.test(outputLength) || Number(outputLength) > maxOutput) {
      await result.body?.cancel();
      return error(502, "Invalid conversion response.");
    }
    return new Response(result.body, {
      headers: {
        ...siteHeaders,
        "content-type": contentType,
        "content-disposition": disposition,
        "content-length": outputLength,
        "cache-control": "no-store",
      },
    });
  } catch {
    return error(502, "Conversion service is unavailable.");
  }
}

export default {
  async fetch(request, env) {
    const url = new URL(request.url);
    if (request.method === "POST") {
      if (!conversionPath.test(url.pathname)) return error(404, "Route not found.");
      return convert(request, url, env);
    }
    if (request.method !== "GET" && request.method !== "HEAD") return error(405, "Method not allowed.");
    const name = url.pathname.slice(1) || "index.html";
    if (!Object.hasOwn(assets, name)) return error(404, "Page not found.");
    const suffix = name.split(".").at(-1);
    return new Response(request.method === "HEAD" ? null : assets[name], {
      headers: { ...siteHeaders, "content-type": contentTypes[suffix] },
    });
  },
};
