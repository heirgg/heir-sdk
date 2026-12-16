import {execFileSync, spawnSync} from "node:child_process";
import {fileURLToPath} from "node:url";

const root = fileURLToPath(new URL("../", import.meta.url));
const env = {...process.env};
for (const key of Object.keys(env)) if (key.startsWith("HEIR_")) delete env[key];
for (const name of ["public-read", "eligibility", "submit-match", "tracking", "mixed-fixture"]) {
  const output = execFileSync(process.execPath, [`examples/${name}.mjs`], {cwd: root, env, encoding: "utf8"});
  if (!output.includes("Offline fixture mode")) throw new Error(`${name} did not run offline.`);
  if (name === "mixed-fixture" && !output.includes("24")) throw new Error("Expected the mixed Fixture award.");
  console.log(`${name} example passed offline.`);
}

// Whitespace-only configuration must stop before the client can attempt a network request.
const missing = spawnSync(process.execPath, ["examples/public-read.mjs", "--live"], {
  cwd: root, encoding:"utf8", env:{...env, HEIR_API_KEY:"  ", HEIR_BASE_URL:"https://example.invalid"}
});
if (missing.status === 0 || !missing.stderr.includes("Set HEIR_API_KEY")) throw new Error("Missing key guard failed.");
