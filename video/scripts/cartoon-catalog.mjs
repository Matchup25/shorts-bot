// Writes src/cartoon/catalog.json: the names the bot may use. Run after adding something: node scripts/cartoon-catalog.mjs
import { execFileSync } from "node:child_process";
import { mkdtempSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join, dirname } from "node:path";
import { fileURLToPath } from "node:url";
const root = join(dirname(fileURLToPath(import.meta.url)), "..");
const out = join(mkdtempSync(join(tmpdir(), "cat-")), "a.mjs");
execFileSync(join(root, "node_modules/.bin/esbuild"), ["--bundle", "--format=esm", `--outfile=${out}`, "--log-level=error"], { cwd: join(root, "src/cartoon"), input: 'export * from "./people"; export * from "./places"; export * from "./own";' });
const m = await import(out);
const k = (o) => Object.keys(o);
writeFileSync(join(root, "src/cartoon/catalog.json"), JSON.stringify({ skins: k(m.SKIN), haircolors: k(m.HAIRC), hairs: k(m.HAIR), beards: k(m.BEARD), hats: k(m.HAT), costumes: k(m.COSTUME), poses: k(m.POSE), faces: m.FACES, places: k(m.PLACE), own: m.OWN_NAMES }, null, 1) + "\n");
