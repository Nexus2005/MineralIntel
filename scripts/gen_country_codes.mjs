/**
 * Regenerates frontend/src/lib/country-codes.ts.
 *
 * The world-atlas TopoJSON identifies countries by ISO 3166-1 NUMERIC id,
 * while the ingested OpenAlex payloads carry ISO 3166-1 ALPHA-2 codes. The map
 * therefore needs a mapping, and it should be generated from an authoritative
 * source rather than typed by hand.
 *
 * Run: node scripts/gen_country_codes.mjs   (from the repo root; needs network)
 */
import { writeFileSync } from "node:fs";
import { createRequire } from "node:module";
import { pathToFileURL } from "node:url";

// Resolve world-atlas from the frontend workspace, which owns the dependency.
const require = createRequire(pathToFileURL("frontend/package.json"));
const SOURCE =
  "https://raw.githubusercontent.com/lukes/ISO-3166-Countries-with-Regional-Codes/master/all/all.json";

const response = await fetch(SOURCE);
if (!response.ok) {
  throw new Error(`ISO source returned HTTP ${response.status}`);
}
const rows = await response.json();

const pairs = rows
  .filter((row) => row["alpha-2"] && row["country-code"])
  .map((row) => [row["alpha-2"], row["country-code"]])
  .sort((a, b) => a[0].localeCompare(b[0]));

// Verify against the atlas we actually render: every alpha-2 we can supply must
// resolve to a feature id, otherwise a bubble would silently vanish.
const topology = require("world-atlas/countries-110m.json");
const atlasIds = new Set(
  Object.values(topology.objects.countries.geometries).map((g) => String(g.id)),
);
const missing = pairs.filter(([, numeric]) => !atlasIds.has(numeric));
const coverage = ((pairs.length - missing.length) / pairs.length) * 100;

const body = pairs.map(([alpha2, numeric]) => `  ${alpha2}: "${numeric}",`).join("\n");
const file = `/**
 * ISO 3166-1 alpha-2 -> ISO 3166-1 numeric, generated from
 * https://github.com/lukes/ISO-3166-Countries-with-Regional-Codes (all.json).
 *
 * Needed because world-atlas identifies countries numerically while the
 * ingested payloads carry alpha-2 codes. Regenerate with
 * \`node scripts/gen_country_codes.mjs\`; do not hand-edit.
 *
 * ${pairs.length} codes; ${missing.length} have no 110m atlas feature
 * (tiny territories the 1:110m atlas omits).
 */
export const ISO2_TO_NUMERIC: Record<string, string> = {
${body}
};

/** ISO numeric -> alpha-2, for reading a clicked atlas feature back. */
export const NUMERIC_TO_ISO2: Record<string, string> = Object.fromEntries(
  Object.entries(ISO2_TO_NUMERIC).map(([alpha2, numeric]) => [numeric, alpha2]),
);
`;

writeFileSync("frontend/src/lib/country-codes.ts", file, "utf8");
console.log(`wrote ${pairs.length} codes (${coverage.toFixed(1)}% present in the 110m atlas)`);
if (missing.length) {
  console.log("no atlas feature for:", missing.map(([a2]) => a2).join(", "));
}
