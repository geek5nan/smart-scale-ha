// Bundle src/ into the integration's frontend folder: node build.mjs [--watch]
import * as esbuild from "esbuild";

const options = {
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
