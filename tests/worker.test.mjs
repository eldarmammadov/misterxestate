import test from "node:test";
import assert from "node:assert/strict";
import worker from "../dist/server/index.js";

const origin = "https://mister-x-estate.generousbetta2.chatgpt.site";
const request = (path, options) => new Request(origin + path, options);
const paths = ["/", "/services.html", "/properties.html", "/portfolio.html", "/about.html", "/contact.html",
  ...["villa", "watch", "rental", "decoration", "sale-preparation", "rent-preparation", "homecoming", "move-in", "apartment"].map(s => "/services/" + s + ".html")];

test("public pages and sitemap use the same canonical URLs; private paths excluded", async () => {
  const sitemap = await worker.fetch(request("/sitemap.xml"), {});
  assert.equal(sitemap.status, 200);
  assert.match(sitemap.headers.get("content-type"), /application\/xml/);
  const xml = await sitemap.text();
  assert.deepEqual([...xml.matchAll(/<loc>([^<]+)<\/loc>/g)].map(x => x[1]), paths.map(p => origin + p));
  for (const path of paths) {
    const response = await worker.fetch(request(path), {});
    assert.equal(response.status, 200, path);
    assert.equal(response.headers.get("link"), `<${origin}${path}>; rel="canonical"`);
    assert.match(await response.text(), /<h1\b/i, path);
  }
  const robots = await worker.fetch(request("/robots.txt"), {});
  assert.match(await robots.text(), /Sitemap:/);
  assert.equal((await worker.fetch(request("/callback-requests"), {})).status, 403);
  assert.equal((await worker.fetch(request("/services/not-real.html"), {})).status, 404);
  const former = await worker.fetch(request("/services/real-estate.html"), {});
  assert.equal(former.status, 308);
  assert.equal(former.headers.get("location"), "/properties.html");
  const index = await worker.fetch(request("/index.html"), {});
  assert.equal(index.status, 308);
  assert.equal(index.headers.get("location"), "/");
  assert.equal(await (await worker.fetch(request("/sitemap.xml", { method: "HEAD" }), {})).text(), "");
});

test("a saved callback notifies once; existing and cross-origin requests do not notify", async () => {
  const saved = new Set();
  const originalFetch = globalThis.fetch;
  const sent = [];
  const fakeToken = ["123456", "A".repeat(30)].join(":");
  globalThis.fetch = async (dst, init) => {
    assert.equal(new URL(dst).hostname, "api.telegram.org");
    sent.push(JSON.parse(init.body));
    return Response.json({ok:true});
  };
  const env = {
    TELEGRAM_BOT_TOKEN: fakeToken,
    TELEGRAM_CHAT_ID: "-100123",
    DB: {prepare() {return {bind(service,phone) {return {async run() {
      const k=service+"/"+phone;
      const changes=saved.has(k)?0:1;
      saved.add(k);
      return {meta:{changes}};
    }}}}}}
  };
  const pending = [];
  const ctx = {waitUntil(promise) {pending.push(promise);}};
  const send = (originValue=origin) => worker.fetch(request("/api/callback-requests", {
    method:"POST",headers:{"Content-Type":"application/json",Origin:originValue},
    body:JSON.stringify({service:"watch",phone:"050 123 45 67"})
  }),env,ctx);
  try {
    assert.equal((await send()).status,201);
    assert.equal((await send()).status,201);
    assert.equal((await send("https://example.org")).status,403);
    await Promise.all(pending);
    assert.equal(saved.size,1);
    assert.equal(sent.length,1);
    assert.equal(sent[0].chat_id,"-100123");
    assert.match(sent[0].text,/\+994501234567/);
  } finally { globalThis.fetch=originalFetch; }
});
