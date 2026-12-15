import { cp, mkdir, readFile, readdir, writeFile } from "node:fs/promises";
import { extname } from "node:path";

const mime = {
  ".html": "text/html; charset=utf-8",
  ".css": "text/css; charset=utf-8",
  ".js": "text/javascript; charset=utf-8",
  ".svg": "image/svg+xml",
  ".webp": "image/webp"
};
const files = (await readdir("site", { recursive: true, withFileTypes: true }))
  .filter((entry) => entry.isFile()).map((entry) => entry.parentPath + "/" + entry.name).sort();
const assets = {};
for (const file of files) {
  const ext = extname(file);
  if (!Object.hasOwn(mime, ext)) throw new Error("Unsupported website asset: " + file);
  const binary = ext === ".webp";
  assets[file.slice(4)] = [mime[ext], await readFile(file, binary ? "base64" : "utf8"), binary];
}
const worker = await readFile("worker/index.js", "utf8");
await mkdir("dist/server", { recursive: true });
await mkdir("dist/.openai", { recursive: true });
await writeFile("dist/server/index.js", "const siteAssets = " + JSON.stringify(assets) + ";\n" + worker);
await cp(".openai/hosting.json", "dist/.openai/hosting.json");
