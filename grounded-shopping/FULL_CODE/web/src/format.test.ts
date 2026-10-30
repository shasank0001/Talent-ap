import { describe, expect, it } from "vitest";
import { attributeLabel, attributeValue, compact, rupees } from "./format";

describe("format", () => {
  it("formats rupees in the Indian grouping", () => {
    expect(rupees(129999)).toBe("₹1,29,999");
    expect(rupees(499)).toBe("₹499");
  });

  it("labels catalogue field names with their unit", () => {
    expect(attributeLabel("capacity_l")).toBe("capacity (l)");
    expect(attributeLabel("water_resistant")).toBe("water resistant");
  });

  it("shows booleans and lists readably", () => {
    expect(attributeValue(true)).toBe("yes");
    expect(attributeValue(["S", "M"])).toBe("S, M");
  });

  it("compacts token counts", () => {
    expect(compact(1832)).toBe("1.8k");
    expect(compact(147)).toBe("147");
  });
});
