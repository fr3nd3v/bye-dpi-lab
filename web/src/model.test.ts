import { expect, test } from "vitest";
import { csv, num, parse, type Row } from "./model";
test("JSON and CSV preserve arguments and exclude controls", () => {
  const rows = [
    { args: "--split 1", dns: "System" },
    { args: "", dns: "System" },
  ] as Row[];
  for (const data of [csv(rows), JSON.stringify(rows)])
    expect(parse(data)).toEqual(["--split 1"]);
});
test("zero and missing are distinct", () => {
  expect(num(0)).toEqual("0");
  expect(num(null)).toEqual("—");
});
