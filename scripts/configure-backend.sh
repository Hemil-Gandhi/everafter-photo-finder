#!/usr/bin/env bash
# Point the Vercel UI proxy at a deployed backend.
set -euo pipefail
cd "$(dirname "$0")/.."

if [ $# -lt 1 ]; then
  echo "Usage: $0 https://everafter-api.onrender.com" >&2
  exit 1
fi

URL="${1%/}"
if [[ ! "$URL" =~ ^https?://[^/[:space:]]+ ]]; then
  echo "Pass the backend origin, for example https://everafter-api.onrender.com" >&2
  exit 1
fi

node - "$URL" <<'NODE'
const fs = require("fs");
const url = process.argv[2];
const file = "frontend/vercel.json";
const config = JSON.parse(fs.readFileSync(file, "utf8"));
const rewrite = (config.rewrites || []).find((item) => item.source === "/api/:path*");
if (!rewrite) {
  console.error("Could not find the /api rewrite in frontend/vercel.json");
  process.exit(1);
}
rewrite.destination = `${url}/api/:path*`;
fs.writeFileSync(file, JSON.stringify(config, null, 2) + "\n");
console.log(`Vercel /api now points at ${url}`);
NODE

echo "Next: review frontend/vercel.json, commit it, and redeploy the UI."
