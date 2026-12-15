import { describe, expect, it } from "vitest";
import { stateName, value } from "./api";

describe("dashboard rendering", () => {
  it("distinguishes a measured zero from an unavailable metric", () => {
    expect(value(0, " mCPU")).toBe("0 mCPU");
    expect(value(null, " mCPU")).toBe("—");
  });
  it("labels the recovery goal and actual failing services", () => {
    expect(stateName([])).toBe("All services restored");
    expect(stateName(["payment", "redis"])).toBe("payment · redis");
  });
  it("uses WCAG AA contrast on the primary action", () => {
    const luminance = (rgb: number[]) =>
      rgb
        .map((channel) => channel / 255)
        .map((channel) =>
          channel <= 0.04045
            ? channel / 12.92
            : ((channel + 0.055) / 1.055) ** 2.4,
        )
        .reduce(
          (sum, channel, index) =>
            sum + channel * [0.2126, 0.7152, 0.0722][index],
          0,
        );
    const orange = luminance([255, 106, 0]);
    const text = luminance([13, 13, 13]);
    expect((orange + 0.05) / (text + 0.05)).toBeGreaterThanOrEqual(4.5);
  });
});
