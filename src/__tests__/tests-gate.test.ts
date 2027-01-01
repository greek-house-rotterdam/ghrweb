import { describe, it, expect } from "vitest";
import { spawnSync } from "child_process";
import { chmodSync, mkdtempSync, readFileSync, writeFileSync } from "fs";
import { tmpdir } from "os";
import { join } from "path";
import { parse } from "yaml";

// `tests-gate` (translate.yml): the tests run on every pull request that
// changes more than content, and the result is always reported.

const ROOT = join(__dirname, "../..");
const read = (path: string) => readFileSync(join(ROOT, path), "utf-8");
const { jobs } = parse(read(".github/workflows/translate.yml"));

describe("tests-gate", () => {
  it("skips the tests only for the folders without an owner in CODEOWNERS", () => {
    const unowned = read("CODEOWNERS")
      .split("\n")
      .map((line) => line.trim())
      .filter((line) => line && !line.startsWith("#") && !/\s/.test(line))
      .map((path) => path.replace(/^\//, ""));
    const script: string = jobs["code-changed"].steps.at(-1).run;
    const skipped = [...script.matchAll(/:\(exclude\)([^']+)'/g)].map((m) => m[1]);
    expect(unowned.length).toBeGreaterThan(0);
    expect(skipped.sort()).toEqual(unowned.sort());
  });

  it("runs the tests after the translation bot, on its commit", () => {
    expect(jobs.tests.needs).toContain("translate");
    expect(jobs.tests.uses).toBe("./.github/workflows/test.yml");
    expect(jobs.tests.with.ref).toContain("needs.translate.outputs.new_sha");
  });

  it("never runs the pull request's code with the token that posts the status", () => {
    const report = jobs["report-tests"];
    expect(report.permissions).toEqual({ statuses: "write" });
    expect(report.steps.every((s: { uses?: string }) => !s.uses)).toBe(true);
    expect(jobs.tests.permissions).toEqual({ contents: "read" });
  });

  // Runs the real script of the reporting step, with a fake `gh`.
  function report(DETECTED: string, CODE: string, TESTS: string) {
    const bin = mkdtempSync(join(tmpdir(), "tests-gate-"));
    writeFileSync(join(bin, "gh"), '#!/bin/sh\necho "gh $*"\n');
    chmodSync(join(bin, "gh"), 0o755);
    const run = spawnSync("bash", ["-e", "-c", jobs["report-tests"].steps[0].run], {
      encoding: "utf-8",
      env: { PATH: `${bin}:${process.env.PATH}`, REPO: "o/r", SHA: "abc", RUN_URL: "u", DETECTED, CODE, TESTS },
    });
    expect(run.status, run.stderr).toBe(0);
    expect(run.stdout).toContain("gh api repos/o/r/statuses/abc");
    expect(run.stdout).toContain("context=tests-gate");
    return run.stdout.match(/state=(\w+)/)?.[1];
  }

  it.each([
    ["only content changed", "success", "false", "skipped", "success"],
    ["the tests passed", "success", "true", "success", "success"],
    ["a test failed", "success", "true", "failure", "failure"],
    ["the translation failed, so the tests didn't run", "success", "true", "skipped", "failure"],
    ["the tests were cancelled", "success", "true", "cancelled", "failure"],
    ["the changes couldn't be read", "failure", "", "skipped", "failure"],
  ])("when %s", (_case, detected, code, tests, state) => {
    expect(report(detected, code, tests)).toBe(state);
  });
});
