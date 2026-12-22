// Bundles the panel into the integration, where Home Assistant serves it.
import { build } from "esbuild";
import { cp, mkdir, rm } from "node:fs/promises";

const out = "../custom_components/paperless_documents/frontend";
const pdfjs = "node_modules/pdfjs-dist";

await rm(out, { recursive: true, force: true });
await mkdir(`${out}/wasm`, { recursive: true });
await build({
  entryPoints: ["src/panel.js"],
  outfile: `${out}/panel.js`,
  bundle: true,
  format: "esm",
  minify: true,
  target: "es2022",
  legalComments: "eof",
});

// The legacy build also runs in the older web views of phones.
await cp(`${pdfjs}/legacy/build/pdf.worker.min.mjs`, `${out}/pdf.worker.js`);
await cp(`${pdfjs}/LICENSE`, `${out}/LICENSE.pdfjs`);
await cp(`${pdfjs}/cmaps`, `${out}/cmaps`, { recursive: true });
await cp(`${pdfjs}/standard_fonts`, `${out}/standard_fonts`, { recursive: true });
await cp(`${pdfjs}/iccs`, `${out}/iccs`, { recursive: true });
// Decoders for scans; the scripting engine for PDFs is left out on purpose.
for (const file of [
  "jbig2.wasm",
  "jbig2_nowasm_fallback.js",
  "openjpeg.wasm",
  "openjpeg_nowasm_fallback.js",
  "qcms_bg.wasm",
  "LICENSE_JBIG2",
  "LICENSE_OPENJPEG",
  "LICENSE_PDFJS_JBIG2",
  "LICENSE_PDFJS_OPENJPEG",
  "LICENSE_PDFJS_QCMS",
  "LICENSE_QCMS",
]) {
  await cp(`${pdfjs}/wasm/${file}`, `${out}/wasm/${file}`);
}
