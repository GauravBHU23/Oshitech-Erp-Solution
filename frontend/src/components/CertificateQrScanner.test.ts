import { describe, expect, it } from "vitest";
import { certificateCodeFromQr } from "./CertificateQrScanner";

describe("certificateCodeFromQr", () => {
  it("reads the code from our verify link or a bare code", () => {
    expect(certificateCodeFromQr("https://oshitech.in/stre/verify-certificate/7ab845affb")).toBe("7AB845AFFB");
    expect(certificateCodeFromQr(" 7AB845AFFB ")).toBe("7AB845AFFB");
  });
  it("rejects other QR codes", () => {
    expect(certificateCodeFromQr("https://example.com/whatever")).toBeNull();
    expect(certificateCodeFromQr("https://oshitech.in/stre/verify/STRE26-0001")).toBeNull();
  });
});
