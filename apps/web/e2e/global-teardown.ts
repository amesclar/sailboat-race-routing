import { rmSync } from "node:fs";

/**
 * Remove the throwaway database after the run (SCRUM-1061). The suite's API writes to a file in
 * the system temp folder named after this run, not to `apps/api/data/app.db`, so a seed can never
 * touch the crew's data and nothing is left when the run ends. The file is named per run and
 * removed here: a global *setup* delete would land after the server had already created the file.
 */
export default function globalTeardown() {
  const database = process.env.E2E_DATABASE;
  if (!database) {
    return;
  }
  for (const suffix of ["", "-wal", "-shm"]) {
    rmSync(`${database}${suffix}`, { force: true });
  }
}
