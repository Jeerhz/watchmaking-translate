import type { NextConfig } from "next";

// the termbase + memory bundles (watchmaking, nautism) are read with fs at runtime: ship them
// with every API function that reads the engine
const BUNDLES = ["./data/bundle.json.gz", "./data/bundle-nautic.json.gz"];

const config: NextConfig = {
  outputFileTracingIncludes: Object.fromEntries(
    ["/api/analyze", "/api/translate", "/api/terms", "/api/deepl", "/api/samples", "/api/open-mt", "/results"].map((route) => [route, BUNDLES]),
  ),
};

export default config;
