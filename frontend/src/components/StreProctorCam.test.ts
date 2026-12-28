import { describe, expect, it } from "vitest";
import { FACE_COOLDOWN_MS, FaceWatch, MULTIPLE_FACES_MS, NO_FACE_MS } from "./StreProctorCam";

describe("FaceWatch", () => {
  it("ignores a short look away", () => {
    const watch = new FaceWatch();
    expect(watch.observe(0, 0)).toBeNull();
    expect(watch.observe(0, NO_FACE_MS - 1)).toBeNull();
    expect(watch.observe(1, NO_FACE_MS)).toBeNull();
    expect(watch.observe(0, NO_FACE_MS + 1000)).toBeNull();
  });

  it("warns once for a sustained missing face, then waits for the cooldown", () => {
    const watch = new FaceWatch();
    watch.observe(0, 0);
    expect(watch.observe(0, NO_FACE_MS)).toBe("no_face");
    expect(watch.observe(0, NO_FACE_MS * 2)).toBeNull();
    expect(watch.observe(0, NO_FACE_MS + FACE_COOLDOWN_MS)).toBe("no_face");
  });

  it("warns for more than one face", () => {
    const watch = new FaceWatch();
    watch.observe(2, 0);
    expect(watch.observe(3, MULTIPLE_FACES_MS)).toBe("multiple_faces");
  });
});
