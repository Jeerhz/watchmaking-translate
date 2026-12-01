// Runs before `next build`: makes sure the bundles exist in data/.
//   bundle.json.gz         watchmaking  (`uv run trad-gmt export-web --app --push`)
//   bundle-nautic.json.gz  nautism      (`uv run trad-gmt nautic export --push`)
// The bundles hold client texts (GMT, Skippers, brands), so they are gitignored and kept in the
// private Hugging Face dataset. CLI deploys upload the local copies; Git-triggered builds
// download them with HF_TOKEN. Without one the build fails, so Vercel keeps the previous
// production deployment.
import { createWriteStream, existsSync, readFileSync, renameSync, rmSync } from "node:fs";
import { mkdir } from "node:fs/promises";
import { dirname, join } from "node:path";
import { Readable } from "node:stream";
import { pipeline } from "node:stream/promises";
import { fileURLToPath } from "node:url";

const dataDir = join(dirname(fileURLToPath(import.meta.url)), "..", "data");
const repo = process.env.BUNDLE_REPO ?? "AdleBenSalem/watchmaking-fr-en-de";
const BUNDLES = [
  { file: "bundle.json.gz", path: process.env.BUNDLE_PATH ?? "webapp/bundle.json.gz" },
  { file: "bundle-nautic.json.gz", path: "webapp/bundle-nautic.json.gz" },
];

const isGzip = (file) => {
  const head = readFileSync(file).subarray(0, 2);
  return head[0] === 0x1f && head[1] === 0x8b;
};

for (const { file, path } of BUNDLES) {
  const out = join(dataDir, file);
  if (existsSync(out) && isGzip(out)) {
    console.log(`bundle: using local ${out}`);
    continue;
  }
  const token = process.env.HF_TOKEN;
  if (!token) {
    console.error(`bundle: ${out} is missing and HF_TOKEN is not set (read access to ${repo} needed).`);
    process.exit(1);
  }
  const url = `https://huggingface.co/datasets/${repo}/resolve/main/${path}`;
  const res = await fetch(url, { headers: { authorization: `Bearer ${token}` } });
  if (!res.ok || !res.body) {
    console.error(`bundle: download failed (${res.status} ${res.statusText}) from ${url}`);
    process.exit(1);
  }
  await mkdir(dataDir, { recursive: true });
  const tmp = `${out}.part`;
  await pipeline(Readable.fromWeb(res.body), createWriteStream(tmp));
  if (!isGzip(tmp)) {
    rmSync(tmp);
    console.error(`bundle: ${url} is not a gzip file`);
    process.exit(1);
  }
  renameSync(tmp, out);
  console.log(`bundle: downloaded ${repo}/${path}`);
}
