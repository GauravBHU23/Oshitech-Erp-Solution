import { act, useEffect, useRef } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { api } from "@/lib/api";
import RegistrationForm from "./RegistrationForm";

vi.mock("@/lib/api", () => ({ api: vi.fn() }));
vi.mock("next/link", () => ({
  default: ({ href, children, ...props }: React.AnchorHTMLAttributes<HTMLAnchorElement>) => (
    <a href={href} {...props}>{children}</a>
  ),
}));
// The real widget loads Cloudflare's script, which jsdom can't fetch — stub it so
// the form always has a token, as if the person had completed the check. Runs the
// callback once on mount only — the caller passes a fresh onChange every render,
// so depending on it here would re-fire on every state update it causes.
vi.mock("@/components/TurnstileWidget", () => ({
  default: ({ onChange }: { onChange: (token: string) => void }) => {
    const ran = useRef(false);
    useEffect(() => {
      if (ran.current) return;
      ran.current = true;
      onChange("test-turnstile-token");
      // eslint-disable-next-line react-hooks/exhaustive-deps
    }, []);
    return null;
  },
}));
// The real component fetches a fresh SVG captcha from the server — stub it so the
// form always carries a valid-looking answer, as if the person had typed it in.
vi.mock("@/components/StreCaptcha", () => ({
  default: ({ onChange }: { onChange: (v: { captcha_id: string; captcha: string }) => void }) => {
    const ran = useRef(false);
    useEffect(() => {
      if (ran.current) return;
      ran.current = true;
      onChange({ captcha_id: "test-captcha-id", captcha: "ABCDE" });
      // eslint-disable-next-line react-hooks/exhaustive-deps
    }, []);
    return null;
  },
}));

const apiMock = vi.mocked(api);

type FormControl = HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement;

function setValue(container: HTMLElement, selector: string, value: string) {
  const control = container.querySelector<FormControl>(selector);
  if (!control) throw new Error(`Could not find registration control: ${selector}`);
  const prototype = control instanceof HTMLSelectElement
    ? HTMLSelectElement.prototype
    : control instanceof HTMLTextAreaElement
      ? HTMLTextAreaElement.prototype
      : HTMLInputElement.prototype;
  const setter = Object.getOwnPropertyDescriptor(prototype, "value")?.set;
  if (!setter) throw new Error(`Could not set registration control: ${selector}`);
  setter.call(control, value);
  control.dispatchEvent(new Event(control instanceof HTMLSelectElement ? "change" : "input", { bubbles: true }));
}

async function pickSchool(container: HTMLElement, name: string) {
  // Schools are listed only after typing; a single match is selected automatically.
  await act(async () => { setValue(container, 'input[type="search"]', name); await new Promise((resolve) => setTimeout(resolve, 400)); });
  const option = Array.from(container.querySelectorAll<HTMLButtonElement>('[role="option"]')).find((button) => button.textContent?.includes(name));
  if (option) await act(async () => { option.click(); await Promise.resolve(); });
  await act(async () => { await new Promise((resolve) => setTimeout(resolve, 0)); });
  if (!container.textContent?.includes(name)) throw new Error(`School not selected: ${name}`);
}

async function verifyEmail(container: HTMLElement, email: string) {
  await act(async () => setValue(container, 'input[name="email"]', email));
  const sendButton = Array.from(container.querySelectorAll("button")).find(
    (button) => button.textContent?.trim() === "Verify email"
  );
  expect(sendButton).toBeDefined();
  await act(async () => {
    sendButton?.click();
    await Promise.resolve();
  });
  await act(async () => setValue(container, 'input[aria-label="OTP"]', "123456"));
  const verifyButton = Array.from(container.querySelectorAll("button")).find(
    (button) => button.textContent?.trim() === "Verify OTP"
  );
  expect(verifyButton).toBeDefined();
  await act(async () => {
    verifyButton?.click();
    await Promise.resolve();
  });
}

describe("RegistrationForm", () => {
  let container: HTMLDivElement;
  let root: Root;

  beforeEach(() => {
    vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
    vi.stubGlobal("scrollTo", vi.fn());
    vi.stubGlobal("matchMedia", vi.fn(() => ({ matches: false })));
    apiMock.mockReset();
    apiMock.mockImplementation(async <T,>(path: string): Promise<T> => ((path.startsWith("/auth/registration-options/?role=teacher&q=") || path.startsWith("/auth/registration-options/?role=student&q=") ? {schools: [{id: "school-1", name: "Example School"}]} : {
      school: { id: "school-1", name: "Example School", code: "EXAMPLE" },
      courses: [],
      academic_years: [],
    }) as T));
    container = document.createElement("div");
    document.body.appendChild(container);
    root = createRoot(container);
  });

  afterEach(async () => {
    await act(async () => root.unmount());
    container.remove();
    vi.restoreAllMocks();
    vi.unstubAllGlobals();
  });

  it("explains that teacher registration needs an active course", async () => {
    await act(async () => root.render(<RegistrationForm portal="teacher" />));

    await act(async () => { await new Promise((resolve) => setTimeout(resolve, 20)); });
    expect(container.querySelector('input[placeholder="Ask your school office"]')).toBeNull();
    await pickSchool(container, "Example School");
    expect(container.textContent).toContain("no active courses");
    const submitButton = container.querySelector<HTMLButtonElement>("form button[data-skip-validation-guard]");
    expect(submitButton?.disabled).toBe(true);
    expect(submitButton?.textContent).toContain("No active courses available");
  });

  it.each([false, true])("shows a printable teacher approval slip with custom school %s", async (customSchool) => {
    apiMock.mockImplementation(async <T,>(path: string): Promise<T> => {
      if (path.startsWith("/auth/registration-options/?role=teacher&q=") || path.startsWith("/auth/registration-options/?role=student&q=")) return {schools: path.includes("Example") ? [{id: "school-1", name: "Example School"}] : []} as T;
      if (path.startsWith("/auth/registration-options/")) {
        return {
          school: { id: "school-1", name: "Example School", code: "" },
          courses: [{ id: "course-1", name: "Mathematics", code: "MATH" }],
          academic_years: [],
        } as T;
      }
      if (path === "/auth/registration-otp/send/") {
        return { detail: "OTP sent.", resend_after: 60 } as T;
      }
      if (path === "/auth/registration-otp/verify/") {
        return { email_token: "verified-email-token", detail: "Email verified." } as T;
      }
      return {
        id: "01234567-89ab-cdef-0123-456789abcdef",
        detail: "Registration submitted.",
      } as T;
    });
    vi.stubGlobal("print", vi.fn());
    await act(async () => root.render(<RegistrationForm portal="teacher" />));

    await act(async () => { await new Promise((resolve) => setTimeout(resolve, 20)); });
    if (customSchool) {
      // A school that is not on Oshitech: the typed name is simply sent with the application.
      await act(async () => setValue(container, 'input[type="search"]', "New Academy"));
      await act(async () => { await new Promise((resolve) => setTimeout(resolve, 350)); });
    } else {
      await pickSchool(container, "Example School");
    }

    await verifyEmail(container, "asha@example.com");
    await act(async () => {
      setValue(container, 'input[name="first_name"]', "Asha");
      setValue(container, 'input[name="last_name"]', "Sharma");
      setValue(container, 'input[name="password"]', "SecurePass!234");
      setValue(container, 'input[name="phone"]', "9876543210");
      setValue(container, "#reg-date_of_birth", "15/04/1995");
      setValue(container, 'input[name="teaching_subjects"]', "Physics, Chemistry");
      setValue(container, 'input[name="teaching_medium"]', "Hindi, English");
      setValue(container, 'textarea[name="permanent_address"]', "Test Street, Varanasi");
      setValue(container, 'input[name="previous_school"]', "Example Academy");
      const upload = container.querySelector<HTMLInputElement>("#reg-qualification_certificate")!;
      Object.defineProperty(upload, "files", { value: [new File(["%PDF-1.4"], "degree.pdf", { type: "application/pdf" })] });
      upload.dispatchEvent(new Event("change", { bubbles: true }));
      setValue(container, 'input[name="qualification"]', "M.Ed");
      setValue(container, 'select[name="experience"]', "0");
      setValue(container, 'select[name="gender"]', "F");
      setValue(container, 'select[name="caste_category"]', "general");
      setValue(container, 'select[name="state_code"]', "9");
      container.querySelector<HTMLInputElement>('input[type="checkbox"]')?.click();
    });

    await act(async () => {
      container.querySelector("form")?.dispatchEvent(new Event("submit", { bubbles: true, cancelable: true }));
      await Promise.resolve();
    });

    expect(container.textContent).toContain("Teacher Application & Approval Slip");
    expect(container.textContent).toContain("Physics, Chemistry");
    expect(container.textContent).toContain("Hindi, English");
    expect(container.textContent).toContain("Test Street, Varanasi");
    expect(container.textContent).toContain("Example Academy");
    expect(container.textContent).toContain("Uploaded");
    const body = apiMock.mock.calls.find(([path]) => path === "/auth/register/")?.[1]?.body as FormData;
    expect((body.get("qualification_certificate") as File).name).toBe("degree.pdf");
    expect(body.get("school_id")).toBe(customSchool ? null : "school-1");
    if (customSchool) expect(body.get("school_name")).toBe("New Academy");
    expect(body.has("school_code")).toBe(false);
    expect(container.textContent).toContain("15 Apr 1995");
    expect(container.textContent).toContain("01234567");
    expect(container.textContent).toContain("Asha Sharma");
    expect(container.textContent).toContain("asha@example.com");
    expect(container.textContent).toContain(customSchool ? "New Academy" : "Mathematics");
    expect(container.textContent).not.toContain("SecurePass!234");

    const printButton = Array.from(container.querySelectorAll("button")).find((button) =>
      button.textContent?.includes("Download / Print A4 PDF")
    );
    await act(async () => printButton?.click());
    expect(window.print).toHaveBeenCalledOnce();
  });

  it("shows a student approval slip with father, mother and student details", async () => {
    apiMock.mockImplementation(async <T,>(path: string): Promise<T> => {
      if (path.startsWith("/auth/registration-options/?role=student&q=")) return {schools: [{id: "school-1", name: "Example School"}]} as T;
      if (path.startsWith("/auth/registration-options/")) {
        return {
          school: { id: "school-1", name: "Example School", code: "" },
          courses: [{ id: "course-1", name: "Science", code: "SCI" }],
          academic_years: [{ id: "year-1", name: "2026-27" }],
        } as T;
      }
      if (path === "/auth/registration-otp/send/") {
        return { detail: "OTP sent.", resend_after: 60 } as T;
      }
      if (path === "/auth/registration-otp/verify/") {
        return { email_token: "verified-email-token", detail: "Email verified." } as T;
      }
      return {
        id: "89abcdef-0123-4567-89ab-cdef01234567",
        detail: "Registration submitted.",
      } as T;
    });
    vi.stubGlobal("print", vi.fn());
    await act(async () => root.render(<RegistrationForm portal="student" />));

    await act(async () => { await new Promise((resolve) => setTimeout(resolve, 20)); });
    await pickSchool(container, "Example School");

    await verifyEmail(container, "riya@example.com");
    await act(async () => {
      setValue(container, 'input[name="first_name"]', "Riya");
      setValue(container, 'input[name="last_name"]', "Verma");
      setValue(container, 'input[name="password"]', "SecurePass!234");
      setValue(container, 'select[name="class_level"]', "8");
      setValue(container, "#reg-date_of_birth", "15/04/2012");
      setValue(container, 'select[name="gender"]', "F");
      setValue(container, 'select[name="caste_category"]', "general");
      setValue(container, 'select[name="state_code"]', "9");
      setValue(container, 'input[name="father_name"]', "Rakesh Verma");
      setValue(container, 'input[name="mother_name"]', "Anita Verma");
      setValue(container, 'input[name="guardian_phone"]', "9876543210");
      setValue(container, 'input[name="phone"]', "9876501234");
      setValue(container, 'input[name="aadhaar_number"]', "123456789012");
      setValue(container, 'textarea[name="address"]', "12 Main Road, Jaipur");
      setValue(container, 'select[name="course_id"]', "course-1");
      setValue(container, 'select[name="academic_year_id"]', "year-1");
    });
    await act(async () => {
      container.querySelector("form")?.dispatchEvent(new Event("submit", { bubbles: true, cancelable: true }));
      await Promise.resolve();
    });

    expect(container.textContent).toContain("Student Application & Approval Slip");
    expect(container.textContent).toContain("89ABCDEF");
    expect(container.textContent).not.toContain("89abcdef-0123-4567-89ab-cdef01234567");
    expect(container.textContent).toContain("Class 8");
    expect(container.textContent).toContain("Rakesh Verma");
    expect(container.textContent).toContain("Anita Verma");
    expect(container.textContent).toContain("9876543210");
    expect(container.textContent).toContain("Science");
    expect(container.textContent).toContain("2026-27");
    expect(container.textContent).toContain("12 Main Road, Jaipur");
    expect(container.textContent).toContain("XXXX XXXX 9012");
    expect(container.textContent).not.toContain("123456789012");
    expect(container.textContent).not.toContain("SecurePass!234");

    const printButton = Array.from(container.querySelectorAll("button")).find((button) =>
      button.textContent?.includes("Download / Print A4 PDF")
    );
    await act(async () => printButton?.click());
    expect(window.print).toHaveBeenCalledOnce();
  });
});
