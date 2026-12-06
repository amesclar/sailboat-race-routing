/**
 * Reinstall `apps/web`'s dependencies when the installed tree is older than the lockfile (SCRUM-711).
 *
 * A `node_modules` that predates a dependency change looks installed and is not. Vite then answers
 * the first CSS import with "Failed to load PostCSS config ... Cannot find module
 * '@tailwindcss/postcss'", which names the plugin rather than the stale tree — what a checkout
 * installed before SCRUM-710's pins hit after pulling it.
 *
 * The stamp is a hash of the two manifests. It is written inside `node_modules`, so it disappears
 * with the tree it describes: a `web-modules` volume left from an older lockfile is reinstalled
 * instead of reused, and a tree installed before this guard existed carries no stamp at all and is
 * cured on the first run.
 *
 * Called by `./dev web` and by the `web-dev` service in `compose.dev.yaml`, so the host and the
 * container cannot drift apart.
 */
import { execFileSync } from "node:child_process";
import { createHash } from "node:crypto";
import { readFileSync, writeFileSync } from "node:fs";
import { join } from "node:path";
import { fileURLToPath, pathToFileURL } from "node:url";

/** The manifests whose contents decide whether the installed tree is current. */
export const MANIFESTS = ["package.json", "package-lock.json"];

/** Where the stamp sits, relative to `apps/web`. */
export const STAMP = join("node_modules", ".install-stamp");

/** The hash of the manifests as they are on disk now. */
export function dependencyStamp(directory) {
  const hash = createHash("sha256");
  for (const manifest of MANIFESTS) {
    hash.update(readFileSync(join(directory, manifest)));
  }
  return hash.digest("hex");
}

/** The stamp of the tree that is installed, or null when there is no tree or no stamp in it. */
export function installedStamp(directory) {
  try {
    return readFileSync(join(directory, STAMP), "utf8").trim() || null;
  } catch {
    return null;
  }
}

/** Whether the installed tree has to be replaced. A missing stamp counts as stale. */
export function needsInstall(current, installed) {
  return current !== installed;
}

function main() {
  const directory = fileURLToPath(new URL("..", import.meta.url));
  const current = dependencyStamp(directory);
  if (!needsInstall(current, installedStamp(directory))) {
    return;
  }
  console.error(
    "web: node_modules is missing or older than package-lock.json; installing it (npm ci)",
  );
  execFileSync("npm", ["ci", "--no-audit", "--no-fund"], { cwd: directory, stdio: "inherit" });
  writeFileSync(join(directory, STAMP), `${current}\n`);
}

// Only when run, not when a test imports the helpers above.
if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) {
  main();
}
