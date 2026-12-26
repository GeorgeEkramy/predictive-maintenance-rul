import { describe, expect, it } from "vitest";
import { calendar, dueDate } from "../lib/schedule";

const TODAY = new Date(2026, 11, 26);

describe("replacement dates", () => {
  it("counts weeks of use from today, over a year end", () => {
    expect(dueDate(900, 1000, 100, TODAY)).toEqual(new Date(2027, 0, 2));
  });

  it("says today for a part already past the age, and nothing for one that never gets there", () => {
    expect(dueDate(1200, 1000, 100, TODAY)).toEqual(TODAY);
    expect(dueDate(0, 1000, 0.0001, TODAY)).toBeNull();
  });

  it("writes all-day entries and cannot be broken out of by a name", () => {
    const file = calendar([{ title: "Replace Pump 1, left; spare\nEND:VCALENDAR", date: TODAY }], new Date("2026-12-26T08:09:10.123Z"));

    expect(file).toContain("DTSTAMP:20261226T080910Z\r\nDTSTART;VALUE=DATE:20261226\r\n");
    expect(file).toContain("SUMMARY:Replace Pump 1\\, left\\; spare\\nEND:VCALENDAR\r\n");
    expect(file.split("\r\n").filter((line) => line === "END:VCALENDAR")).toHaveLength(1);
  });
});
