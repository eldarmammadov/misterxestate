const services = {
  villa: "Villa konsyerji",
  apartment: "Mənzil konsyerji",
  watch: "Əmlaka nəzarət",
  rental: "Airbnb idarəçiliyi",
  decoration: "Home Staging və ev dekorasiyası",
  real_estate: "Seçilmiş daşınmaz əmlak",
  guest_concierge: "Qonaq konsyerji",
  sale_preparation: "Evin satışa hazırlanması",
  rent_preparation: "Evin kirayəyə hazırlanması",
  homecoming: "Evə dönüş",
  move_in: "Köçə hazır ev"
};

const callbackCategories = {
  apartment: "villa",
  guest_concierge: "rental",
  sale_preparation: "decoration",
  rent_preparation: "decoration",
  homecoming: "villa",
  move_in: "decoration"
};
const REQUESTS_PATH = "/api/callback-requests";
const INBOX_PATH = "/callback-requests";
const HOSTED_ORIGIN = "https://mister-x-estate.generousbetta2.chatgpt.site";
const PUBLIC_PAGES = [
  "/", "/services.html", "/properties.html", "/portfolio.html", "/about.html", "/contact.html",
  "/services/villa.html", "/services/watch.html", "/services/rental.html",
  "/services/decoration.html", "/services/sale-preparation.html", "/services/rent-preparation.html",
  "/services/homecoming.html", "/services/move-in.html", "/services/apartment.html"
];
const PUBLIC_PATHS = new Set(PUBLIC_PAGES);
const NO_STORE = { "Cache-Control": "no-store", "X-Content-Type-Options": "nosniff" };

function json(value, status) {
  return Response.json(value, { status, headers: NO_STORE });
}

function normalizePhone(value) {
  if (typeof value !== "string" || value.length > 32 || !/^[+0-9().\s-]+$/.test(value)) return null;
  let phone = value.replace(/[().\s-]/g, "");
  if (phone.startsWith("00")) phone = "+" + phone.slice(2);
  if (/^0\d{9}$/.test(phone)) phone = "+994" + phone.slice(1);
  if (/^994\d{9}$/.test(phone)) phone = "+" + phone;
  if (/^[1-9]\d{8}$/.test(phone)) phone = "+994" + phone;
  return /^\+?[0-9]{7,15}$/.test(phone) ? phone : null;
}

function publicOrigin(env) {
  if (typeof env.PUBLIC_BASE_URL !== "string" || !env.PUBLIC_BASE_URL) return HOSTED_ORIGIN;
  try {
    const u = new URL(env.PUBLIC_BASE_URL);
    if (u.protocol === "https:" && !u.username && !u.password && u.pathname === "/" && !u.search && !u.hash) return u.origin;
  } catch {}
  return HOSTED_ORIGIN;
}

function seoResponse(request, env, path) {
  const origin = publicOrigin(env);
  const robots = path === "/robots.txt";
  const payload = robots
    ? "User-agent: *\nAllow: /\nDisallow: /callback-requests\nDisallow: /api/\nDisallow: /account.html\nSitemap: " + origin + "/sitemap.xml\n"
    : '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
      + PUBLIC_PAGES.filter(p => Object.hasOwn(siteAssets, p === "/" ? "/index.html" : p))
        .map(p => "  <url><loc>" + origin + p + "</loc></url>").join("\n") + "\n</urlset>\n";
  return new Response(request.method === "HEAD" ? null : payload, { headers: {
    "Content-Type": robots ? "text/plain; charset=utf-8" : "application/xml; charset=utf-8",
    "Cache-Control": "public, max-age=300", "X-Content-Type-Options": "nosniff"
  } });
}

async function notifyTelegram(env, service, phone, arrivalDate) {
  const token = env.TELEGRAM_BOT_TOKEN?.trim();
  const chatId = env.TELEGRAM_CHAT_ID?.trim();
  if (!token || !chatId) return;
  if (!/^\d{5,}:[A-Za-z0-9_-]{20,}$/.test(token) || !/^(?:-?\d+|@[A-Za-z0-9_]{5,})$/.test(chatId)) {
    console.warn("Telegram callback notifier is misconfigured.");
    return;
  }
  try {
    const res = await fetch("https://api.telegram.org/bot" + token + "/sendMessage", {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ chat_id: chatId, text: "Mister X Estate | Yeni geri zəng müraciəti\nXidmət: " + services[service] + "\nTelefon: " + phone + (arrivalDate ? "\nGəliş tarixi: " + arrivalDate : "") }),
      signal: AbortSignal.timeout(5000)
    });
    const result = await res.json();
    if (!res.ok || result?.ok !== true) console.warn("Telegram callback notification was not accepted.");
  } catch {
    console.warn("Telegram callback notification could not be sent.");
  }
}

async function readSmallJson(request) {
  if (!/^application\/json(?:\s*;|$)/i.test(request.headers.get("Content-Type") || "")) {
    return {error:415};
  }

  try {
    const reader = request.body.getReader();
    const decoder = new TextDecoder();
    let length = 0;
    let value = "";
    while (true) {
      const part = await reader.read();
      if (part.done) break;
      length += part.value.byteLength;
      if (length > 4096) {
        await reader.cancel();
        return {error:413};
      }
      value += decoder.decode(part.value, { stream: true });
    }
    return {data:JSON.parse(value + decoder.decode())};
  } catch {
    return {error:422};
  }
}

async function postgresMember(env, op, id, details = {}) {
  const origin = new URL(env.MEMBER_API_ORIGIN);
  if (origin.protocol !== "https:" || origin.username || origin.password ||
      origin.pathname !== "/" || origin.search || origin.hash || !env.MEMBER_API_TOKEN) {
    throw new Error("Invalid membership backend configuration");
  }
  const result = await fetch(new URL("/v1/member", origin), {
    method:"POST", redirect:"error", signal:AbortSignal.timeout(8000),
    headers:{"Content-Type":"application/json", Authorization:"Bearer " + env.MEMBER_API_TOKEN},
    body:JSON.stringify({op, id, ...details})
  });
  if (!result.ok) throw new Error("Membership database unavailable");
  return (await result.json()).profile;
}

async function memberAccount(request, env, url) {
  if (!["GET", "POST"].includes(request.method)) {
    return new Response(null, {status:405, headers:{Allow:"GET, POST", ...NO_STORE}});
  }
  const id = request.headers.get("oai-authenticated-user-id");
  const email = request.headers.get("oai-authenticated-user-email")?.trim();
  if (!id || !email) return json({signedIn:false}, request.method === "GET" ? 200 : 401);

  if (request.method === "POST") {
    if (request.headers.get("Origin") !== url.origin || request.headers.get("Sec-Fetch-Site") === "cross-site") {
      return json({saved:false}, 403);
    }
    const parsed = await readSmallJson(request);
    if (parsed.error) return json({saved:false}, parsed.error);
    const {name, subscribed} = parsed.data || {};
    if (typeof name !== "string" || !name.trim() || name.trim().length > 100 ||
        /[\u0000-\u001f\u007f]/u.test(name) || typeof subscribed !== "boolean") {
      return json({saved:false}, 422);
    }
    if (env.MEMBER_API_ORIGIN) {
      const stored = await postgresMember(env, "save", id, {email, name:name.trim(), subscribed});
      return json({signedIn:true, registered:true, email, ...stored}, 200);
    }
    const now = Math.floor(Date.now() / 1000);
    await env.DB.prepare(`
      INSERT INTO member_profiles(user_id, email, name, subscribed, created_at, updated_at)
      VALUES (?, ?, ?, ?, ?, ?)
      ON CONFLICT(user_id) DO UPDATE SET email=excluded.email, name=excluded.name,
        subscribed=excluded.subscribed, updated_at=excluded.updated_at
    `).bind(id, email, name.trim(), Number(subscribed), now, now).run();
    return json({signedIn:true, registered:true, name:name.trim(), email, subscribed}, 200);
  }

  let profile;
  if (env.MEMBER_API_ORIGIN) profile = await postgresMember(env, "get", id);
  if (!profile) {
    profile = await env.DB.prepare("SELECT name, subscribed FROM member_profiles WHERE user_id=?").bind(id).first();
    if (profile && env.MEMBER_API_ORIGIN) {
      profile = await postgresMember(env, "import", id, {email, name:profile.name, subscribed:Boolean(profile.subscribed)});
    }
  }
  let name = profile?.name || "";
  if (!profile && request.headers.get("oai-authenticated-user-full-name-encoding") === "percent-encoded-utf-8") {
    try { name = decodeURIComponent(request.headers.get("oai-authenticated-user-full-name") || ""); } catch {}
  }
  return json({signedIn:true, registered:Boolean(profile), name, email, subscribed:Boolean(profile?.subscribed)}, 200);
}

async function saveCallback(request, env, url, ctx) {
  if (request.method !== "POST") return new Response(null, { status: 405, headers: { Allow: "POST", ...NO_STORE } });
  const origin = request.headers.get("Origin");
  if (request.headers.get("Sec-Fetch-Site") === "cross-site" || (origin && origin !== url.origin)) {
    return json({ saved: false }, 403);
  }
  const parsed = await readSmallJson(request);
  if (parsed.error) return json({saved:false}, parsed.error);
  const input = parsed.data;

  const phone = normalizePhone(input?.phone);
  const service = input?.service;
  if (typeof service !== "string" || !Object.hasOwn(services, service) || !phone) {
    return json({ saved: false }, 422);
  }

  const arrivalDate = input.arrivalDate || null;
  if (arrivalDate !== null) {
    const validDate = typeof arrivalDate === "string" && /^\d{4}-\d{2}-\d{2}$/.test(arrivalDate)
      && new Date(arrivalDate + "T00:00:00Z").toJSON()?.slice(0, 10) === arrivalDate;
    if (service !== "homecoming" || !validDate) return json({saved:false}, 422);
  }
  const area = input.area ?? null;
  const work = input.work ?? "";
  if ((area !== null && (!Number.isFinite(area) || area <= 0 || area > 1000000)) ||
      typeof work !== "string" || work.length > 400 ||
      ((area !== null || work) && !["villa","apartment"].includes(service))) return json({saved:false},422);
  const scope = work.trim() || null;
  const category = callbackCategories[service] ?? service;
  const detail = category === service ? null : service;
  const now = Math.floor(Date.now() / 1000);
  const result = await env.DB.prepare(`
    INSERT INTO callback_requests (service, phone, created_at, service_detail, arrival_date, area_m2, work_scope)
    SELECT ?, ?, ?, ?, ?, ?, ?
    WHERE NOT EXISTS (
      SELECT 1 FROM callback_requests
      WHERE service = ? AND phone = ? AND created_at >= ? AND service_detail IS ? AND arrival_date IS ? AND area_m2 IS ? AND work_scope IS ?
    )
  `).bind(category, phone, now, detail, arrivalDate, area, scope, category, phone, now - 600, detail, arrivalDate, area, scope).run();
  if (result.meta?.changes > 0 && env.TELEGRAM_BOT_TOKEN && env.TELEGRAM_CHAT_ID) {
    const pending = notifyTelegram(env, service, phone, arrivalDate);
    if (ctx?.waitUntil) ctx.waitUntil(pending);
    else await pending;
  }
  return json({ saved: true }, 201);
}

function escapeHtml(value) {
  return String(value).replace(/[&<>"']/g, (char) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[char]);
}

const bakuDate = new Intl.DateTimeFormat("az-Latn-AZ", {
  dateStyle: "medium", timeStyle: "short", timeZone: "Asia/Baku"
});

async function showInbox(request, env, url) {
  const email = request.headers.get("oai-authenticated-user-email")?.trim().toLowerCase();
  if (!request.headers.get("oai-authenticated-user-id") || !email || email !== env.CALLBACK_OWNER_EMAIL) {
    return new Response("Giriş yalnız sayt sahibi üçündür.", { status: 403, headers: NO_STORE });
  }
  const before = Number(url.searchParams.get("before"));
  const cursor = Number.isSafeInteger(before) && before > 0 ? before : Number.MAX_SAFE_INTEGER;
  const { results } = await env.DB.prepare(
    "SELECT id, service, service_detail, phone, created_at, arrival_date, area_m2, work_scope FROM callback_requests WHERE id < ? ORDER BY id DESC LIMIT 51"
  ).bind(cursor).all();
  const page = results.slice(0, 50);
  const rows = page.map((row) => `<tr>
    <td>${escapeHtml(services[row.service_detail ?? row.service])}</td>
    <td><a href="tel:${escapeHtml(row.phone)}">${escapeHtml(row.phone)}</a></td>
    <td>${escapeHtml([row.area_m2 && row.area_m2+" m²",row.work_scope].filter(Boolean).join(" · ") || "—")}</td>
    <td>${escapeHtml(row.arrival_date || "—")}</td>
    <td>${escapeHtml(bakuDate.format(new Date(row.created_at * 1000)))}</td>
  </tr>`).join("");
  const older = results.length > 50 ? `<a href="?before=${page.at(-1).id}">Əvvəlki müraciətlər</a>` : "";
  const latest = url.searchParams.has("before") ? '<a href="/callback-requests">Son müraciətlər</a>' : "";
  const table = rows
    ? `<table><thead><tr><th>Xidmət</th><th>Telefon</th><th>Sahə və işlər</th><th>Gəliş tarixi</th><th>Tarix (Bakı)</th></tr></thead><tbody>${rows}</tbody></table>`
    : "<p>Bu səhifədə geri zəng müraciəti yoxdur.</p>";
  return new Response(`<!doctype html><html lang="az"><head><meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1"><meta name="robots" content="noindex">
    <title>Geri zəng müraciətləri | Mister X Estate</title><link rel="stylesheet" href="/style.css">
    </head><body><main class="wrap section callback-inbox">
      <a href="/">Mister X Estate</a><h1>Geri zəng müraciətləri</h1>
      ${table}<div class="inbox-page-links">${latest}${older}</div>
    </main></body></html>`, {
    headers: { ...NO_STORE, "X-Robots-Tag": "noindex, nofollow", "Content-Type": "text/html; charset=utf-8", "Content-Security-Policy": "default-src 'none'; style-src 'self'; frame-ancestors 'none'" }
  });
}

function serveAsset(request, path, env) {
  const key = path === "/" ? "/index.html" : path;
  if (!Object.hasOwn(siteAssets, key)) return new Response("Not found", { status: 404 });
  const [type, part, base64] = siteAssets[key];
  const canonical = PUBLIC_PATHS.has(path) ? { Link: "<" + publicOrigin(env) + path + ">; rel=\"canonical\"" } : {};
  const body = base64 ? Uint8Array.from(atob(part), (char) => char.charCodeAt(0)) : part;
  return new Response(request.method === "HEAD" ? null : body, {
    headers: { "Content-Type": type, "Cache-Control": "public, max-age=0, must-revalidate", "X-Content-Type-Options": "nosniff", ...canonical }
  });
}

export default {
  async fetch(request, env, ctx) {
    const url = new URL(request.url);
    try {
      if (url.pathname === "/api/member") return await memberAccount(request, env, url);
      if (url.pathname === REQUESTS_PATH) return await saveCallback(request, env, url, ctx);
      if (request.method !== "GET" && request.method !== "HEAD") return new Response(null, { status: 405 });
      if (url.pathname === INBOX_PATH) return await showInbox(request, env, url);
      if (url.pathname === "/sitemap.xml" || url.pathname === "/robots.txt") return seoResponse(request, env, url.pathname);
      if (url.pathname === "/services/real-estate.html") return new Response(null, { status: 308, headers: { Location: "/properties.html" } });
      if (url.pathname === "/index.html") return new Response(null, { status: 308, headers: { Location: "/" } });
      return serveAsset(request, url.pathname, env);
    } catch (error) {
      console.error("Callback route failed", { path: url.pathname, type: error.name });
      if (url.pathname === REQUESTS_PATH) return json({ saved: false }, 503);
      return new Response("Xidmət müvəqqəti əlçatan deyil.", { status: 503, headers: NO_STORE });
    }
  }
};
