// @vitest-environment node
import { mkdirSync, mkdtempSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";

import { beforeAll, afterAll, describe, expect, it } from "vitest";

import {
  MANIFESTS,
  STAMP,
  dependencyStamp,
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
