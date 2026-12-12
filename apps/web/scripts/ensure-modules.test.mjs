// @vitest-environment node
import { mkdirSync, mkdtempSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";

import { afterAll, afterEach, beforeAll, beforeEach, describe, expect, it } from "vitest";

import {
  MANIFESTS,
  PROBE,
  STAMP,
  dependencyStamp,
  hasProbe,
  installReason,
  installedStamp,
  needsInstall,
} from "./ensure-modules.mjs";

let directory;

function install(key) {
  mkdirSync(join(directory, "node_modules"), { recursive: true });
  writeFileSync(join(directory, STAMP), `${key}\n`);
}

beforeAll(() => {
  directory = mkdtempSync(join(tmpdir(), "ensure-modules-"));
  writeFileSync(join(directory, MANIFESTS[0]), '{"dependencies":{}}\n');
  writeFileSync(join(directory, MANIFESTS[1]), '{"lockfileVersion":3}\n');
});

afterAll(() => {
  rmSync(directory, { recursive: true, force: true });
});

describe("ensure-modules", () => {
  it("names both manifests as the inputs", () => {
    expect(MANIFESTS).toEqual(["package.json", "package-lock.json"]);
  });

  it("changes the stamp when a manifest changes", () => {
    const before = dependencyStamp(directory);
    writeFileSync(join(directory, MANIFESTS[1]), '{"lockfileVersion":3,"packages":{}}\n');
    const after = dependencyStamp(directory);
    writeFileSync(join(directory, MANIFESTS[1]), '{"lockfileVersion":3}\n');
    expect(after).not.toBe(before);
  });

  it("treats a checkout with no node_modules as stale", () => {
    expect(installedStamp(directory)).toBeNull();
    expect(needsInstall(dependencyStamp(directory), installedStamp(directory))).toBe(true);
  });

  it("treats a tree installed before this guard as stale, which is the reported failure", () => {
    // node_modules/vite existed, so the old `if [ ! -d node_modules/vite ]` check called it current.
    mkdirSync(join(directory, "node_modules", "vite"), { recursive: true });
    expect(needsInstall(dependencyStamp(directory), installedStamp(directory))).toBe(true);
  });

  it("leaves a tree alone once its stamp matches the manifests", () => {
    install(dependencyStamp(directory));
    expect(needsInstall(dependencyStamp(directory), installedStamp(directory))).toBe(false);
  });

  it("reinstalls when the lockfile moves past the installed stamp", () => {
    install(dependencyStamp(directory));
    writeFileSync(join(directory, MANIFESTS[1]), '{"lockfileVersion":3,"packages":{"a":{}}}\n');
    expect(needsInstall(dependencyStamp(directory), installedStamp(directory))).toBe(true);
    writeFileSync(join(directory, MANIFESTS[1]), '{"lockfileVersion":3}\n');
  });
});

describe("installReason", () => {
  // A tree of its own: the suite above moves `directory` between cases, and the probe is a folder
  // that must be created and taken away per case (SCRUM-831).
  let tree;

  function stamp(key) {
    mkdirSync(join(tree, "node_modules"), { recursive: true });
    writeFileSync(join(tree, STAMP), `${key}\n`);
  }

  function installProbe() {
    const folder = join(tree, "node_modules", ...PROBE.split("/"));
    mkdirSync(folder, { recursive: true });
    writeFileSync(join(folder, "package.json"), "{}\n");
  }

  beforeEach(() => {
    tree = mkdtempSync(join(tmpdir(), "ensure-modules-reason-"));
    writeFileSync(join(tree, MANIFESTS[0]), '{"dependencies":{}}\n');
    writeFileSync(join(tree, MANIFESTS[1]), '{"lockfileVersion":3}\n');
  });

  afterEach(() => {
    rmSync(tree, { recursive: true, force: true });
  });

  it("names the lockfile when there is no tree at all", () => {
    expect(installReason(tree)).toBe("missing or older than package-lock.json");
  });

  it("leaves a current tree that holds the plugin alone", () => {
    stamp(dependencyStamp(tree));
    installProbe();
    expect(installReason(tree)).toBeNull();
  });

  it("reinstalls a stamped tree that has lost the plugin, which the stamp alone allowed", () => {
    // The reported failure: `npm ci --omit=dev` or a pruned tree keeps the stamp written by a full
    // install, and Vite then reports the missing plugin instead of the pruned tree.
    stamp(dependencyStamp(tree));
    expect(hasProbe(tree)).toBe(false);
    expect(installReason(tree)).toBe(`stamped current but missing ${PROBE}`);
  });

  it("calls the lockfile the reason when both the stamp and the tree are old", () => {
    stamp("an-earlier-lockfile");
    expect(installReason(tree)).toBe("missing or older than package-lock.json");
  });
});
