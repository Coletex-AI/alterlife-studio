import { describe, expect, it } from "vitest";
import { formatClock, formatRange, formatSeconds, formatSecondsInput, parseTimeToUs } from "../src/lib/time";

describe("tempo em microssegundos", () => {
  it("formata com vírgula decimal", () => {
    expect(formatSeconds(5_760_000)).toBe("5,76");
    expect(formatSeconds(69_400_000, 1)).toBe("69,4");
    expect(formatRange(16_500_000, 21_500_000)).toBe("16,50–21,50 s");
    expect(formatClock(69_400_000)).toBe("01:09,40");
    expect(formatClock(3_723_450_000)).toBe("1:02:03,45");
  });

  it("lê o que o revisor digita sem erro de ponto flutuante", () => {
    expect(parseTimeToUs("5,76")).toBe(5_760_000);
    expect(parseTimeToUs("5.76")).toBe(5_760_000);
    expect(parseTimeToUs(" 12 s ")).toBe(12_000_000);
    expect(parseTimeToUs("0:05,5")).toBe(5_500_000);
    expect(parseTimeToUs("1:02:03.25")).toBe(3_723_250_000);
    expect(parseTimeToUs("2,000001")).toBe(2_000_001);
  });

  it("recusa textos que não são tempo", () => {
    for (const bad of ["", "abc", "1:75", "5,1234567", "-3", "1::2"]) {
      expect(parseTimeToUs(bad)).toBeNull();
    }
  });

  it("campo de edição preserva a precisão salva", () => {
    expect(formatSecondsInput(5_500_000)).toBe("5,50");
    expect(formatSecondsInput(5_512_345)).toBe("5,512345");
    expect(parseTimeToUs(formatSecondsInput(5_512_345))).toBe(5_512_345);
  });
});
