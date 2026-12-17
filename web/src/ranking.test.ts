import { expect, test } from "vitest";
import { board, eligible } from "./ranking";
import type { State, Row } from "./model";

function state(ranking: Partial<Row>[]) {
  return {
    profiles: ["a", "b", "c"],
    session: {
      ranking,
      pending: [{ args: "a", dns: "System" }],
      live: [],
      options: { dns: ["System"] },
    },
  } as unknown as State;
}
test("presets exist before any results", () => {
  expect(board(state([])).map((r) => r.args)).toEqual(["a", "b", "c"]);
});
test("show the strongest resolver only and skip direct controls", () => {
  const data = state([
    { args: "", verified: true },
    { args: "b", dns: "Google", rate: 100, verified: true },
    { args: "b", dns: "System", rate: 0 },
    { args: "c", dns: "System", rate: null, access_rate: 100 },
  ]);
  const rows = board(data);
  expect(rows.map((r) => r.args)).toEqual(["b", "c", "a"]);
  expect(rows[0].dns).toBe("Google");
});
test("failed video, errors and direct probes are never recommended", () => {
  for (const item of [
    { args: "a", rate: 0 },
    { args: "b", rate: null, error: "failed" },
    { args: "", rate: 100 },
  ])
    expect(eligible({ ...item, access_rate: 100 } as Row)).toBe(false);
});
