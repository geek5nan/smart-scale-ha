// Bundle src/ into the integration's frontend folder: node build.mjs [--watch]
import * as esbuild from "esbuild";

// Share the config flow's model names with search without bundling every HA translation.
import {readFileSync} from "node:fs";
const scaleNames = Object.fromEntries(["en", "zh-Hans"].map(language => {
  const url = new URL(`../custom_components/smart_scale/translations/${language}.json`, import.meta.url);
  return [language, JSON.parse(readFileSync(url, "utf8")).config.step.user.menu_options];
}));

const options = {
  define: { SMART_SCALE_MODEL_NAMES: JSON.stringify(scaleNames) },
  entryPoints: ["src/smart-scale-panel.ts"],
  outfile: "../custom_components/smart_scale/frontend/smart-scale-panel.js",
  bundle: true,
  format: "esm",
  target: "es2022",
  minify: true,
  sourcemap: true,
  legalComments: "eof",
  logLevel: "info",
};

if (process.argv.includes("--watch")) {
  await (await esbuild.context(options)).watch();
} else {
  await esbuild.build(options);
}
