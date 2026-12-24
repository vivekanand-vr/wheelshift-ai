// Renders every .dot file in <srcDir> to <outDir>/<name>.png (2x scale) using Graphviz (wasm) + resvg.
// Usage: node render.mjs <srcDir> <outDir> [name ...]
import { Graphviz } from "@hpcc-js/wasm-graphviz";
import { Resvg } from "@resvg/resvg-js";
import fs from "node:fs";
import path from "node:path";

const [srcDir, outDir, ...only] = process.argv.slice(2);
const graphviz = await Graphviz.load();
fs.mkdirSync(outDir, { recursive: true });

const files = fs.readdirSync(srcDir).filter(f => f.endsWith(".dot"))
  .filter(f => only.length === 0 || only.includes(path.basename(f, ".dot")));

for (const f of files) {
  const dot = fs.readFileSync(path.join(srcDir, f), "utf8");
  const svg = graphviz.dot(dot);
  const png = new Resvg(svg, {
    fitTo: { mode: "zoom", value: 2 },
    background: "white",
    font: { loadSystemFonts: true, defaultFontFamily: "Segoe UI" },
  }).render().asPng();
  const out = path.join(outDir, path.basename(f, ".dot") + ".png");
  fs.writeFileSync(out, png);
  console.log(`${out}  ${(png.length / 1024).toFixed(0)} KB`);
}
