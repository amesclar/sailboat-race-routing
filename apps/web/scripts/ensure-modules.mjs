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
 *
 * The stamp alone is not enough (SCRUM-831): a tree installed and then pruned -- `npm ci --omit=dev`,
 * `NODE_ENV=production` -- keeps a matching stamp and is missing every devDependency, so the same
 * message came back with the guard claiming the tree was current. One package the stylesheet cannot
 * be built without is probed for, and a tree that has lost it is reinstalled under the same rule.
 */
import { execFileSync } from "node:child_process";
import { createHash } from "node:crypto";
import { existsSync, readFileSync, writeFileSync } from "node:fs";
import { join } from "node:path";
import { fileURLToPath, pathToFileURL } from "node:url";

/** The manifests whose contents decide whether the installed tree is current. */
export const MANIFESTS = ["package.json", "package-lock.json"];

/** Where the stamp sits, relative to `apps/web`. */
export const STAMP = join("node_modules", ".install-stamp");

/** A package the tree cannot build without: PostCSS loads it from `postcss.config.js`. */
export const PROBE = "@tailwindcss/postcss";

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

/** Whether the installed tree actually holds that package. */
export function hasProbe(directory) {
  return existsSync(join(directory, "node_modules", PROBE, "package.json"));
}

/**
 * Why the tree has to be replaced, or null when it is current and complete. The two reasons stay
 * separate in the message: a stamp that matches says the lockfile has not moved, so a tree that is
 * still short a package was pruned rather than stale, and naming which one it is is the diagnosis.
 */
export function installReason(directory) {
  if (needsInstall(dependencyStamp(directory), installedStamp(directory))) {
    return "missing or older than package-lock.json";
  }
  if (!hasProbe(directory)) {
    return `stamped current but missing ${PROBE}`;
  }
  return null;
}

function main() {
  const directory = fileURLToPath(new URL("..", import.meta.url));
  const reason = installReason(directory);
  if (!reason) {
    return;
  }
  console.error(`web: node_modules is ${reason}; installing it (npm ci)`);
  execFileSync("npm", ["ci", "--no-audit", "--no-fund"], { cwd: directory, stdio: "inherit" });
  writeFileSync(join(directory, STAMP), `${dependencyStamp(directory)}\n`);
}

// Only when run, not when a test imports the helpers above.
if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) {
  main();
}
