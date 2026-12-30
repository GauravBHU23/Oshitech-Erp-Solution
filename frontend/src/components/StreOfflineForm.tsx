"use client";

import { streExamDateText, streCasteCategoryLabel, streClassLabel, streGenderLabel, streIdProofLabel, streSchoolFieldLabel, streStateLabel, type StrePublicReg } from "@/lib/stre";

type Exam = { title: string; code: string; exam_date: string; exam_date_note?: string; exam_time: string; last_date: string; fee: string; venue: string; instructions: string };

const PAYMENT_METHODS: Record<string, string> = { phonepe: "Online · PhonePe", cashfree: "Online · Cashfree", razorpay: "Online · Razorpay", manual: "UPI / bank transfer", upi: "UPI", cash: "Cash", bank: "Bank transfer", cheque: "Cheque / DD", other: "Other", free: "No payment required" };

function Field({ label, value, wide = false }: { label: string; value?: string; wide?: boolean }) {
  return (
    <div className={wide ? "stre-form-field stre-form-field-wide" : "stre-form-field"}>
      <span>{label}</span>
      <b>{value?.trim() || " "}</b>
    </div>
  );
}

export default function StreOfflineForm({
  values,
  interests,
  exam,
  result,
  signature,
}: {
  values?: Record<string, string>;
  interests?: string[];
  exam: Exam;
  result?: StrePublicReg;
  signature?: string;
}) {
  const v = values ?? {};
  const confirmation = !!result;

  return (
    <article className="stre-offline-form">
      <header>
        <p>STUDENT TALENT RECOGNITION EXAM</p>
        <h1>{confirmation ? "STRE Registration Acknowledgement" : "STRE Offline Registration Form"}</h1>
        <span>{exam.title} ({exam.code})</span>
      </header>

      {confirmation ? (
        <div className="stre-form-confirmation">
          <div><span>Registration number</span><b>{result.registration_no}</b></div>
          <div><span>Status</span><b>{result.status_label}</b></div>
          <div><span>Roll number</span><b>{result.roll_no || "To be issued"}</b></div>
        </div>
      ) : (
        <p className="stre-form-note">Please fill in block letters. This sheet can be printed and kept for your records. Submit the online form to complete registration.</p>
      )}

      <section>
        <h2>Student Details</h2>
        <div className="stre-form-grid">
          <Field label="First Name" value={confirmation ? result.full_name : v.first_name} wide={!confirmation} />
          {!confirmation && <Field label="Last Name" value={v.last_name} />}
          <Field label="Father's Name" value={confirmation ? undefined : v.father_name} />
          <Field label="Gender" value={streGenderLabel(v.gender)} />
          <Field label="Caste category" value={streCasteCategoryLabel(v.caste_category)} />
          <Field label="State" value={streStateLabel(v.state_code)} />
          <Field label="Qualification" value={confirmation ? undefined : streClassLabel(v.class_level)} />
          <Field label={streSchoolFieldLabel(v.class_level)} value={confirmation ? undefined : v.school_name} wide />
          <Field label="Mobile Number" value={confirmation ? result.mobile : v.mobile} />
          <Field label="Email" value={confirmation ? result.email : v.email} />
          <Field label={`${streIdProofLabel(v.id_proof_type || "aadhaar")} number`} value={confirmation ? undefined : v.id_proof_number} />
          <Field label="Subject" value={confirmation ? result.subject : v.subject} />
          <Field label="Address" value={confirmation ? undefined : v.address} wide />
        </div>
      </section>

      {!confirmation && (
        <section>
          <h2>Interests & Goals</h2>
          <div className="stre-form-grid">
            <Field label="Hobbies & Interests" value={interests?.join(", ")} wide />
            <Field label="Subject Interest" value={v.subject_interest} wide />
            <Field label="Aim Of Life" value={v.aim_of_life} wide />
          </div>
        </section>
      )}

      <section>
        <h2>Exam Details</h2>
        <div className="stre-form-grid">
          <Field label="Exam date" value={streExamDateText(exam.exam_date, exam.exam_date_note)} />
          <Field label="Reporting / exam time" value={exam.exam_time || "To be announced"} />
          <Field label="Registration closes" value={exam.last_date} />
          <Field label="Registration fee" value={Number(exam.fee) > 0 ? `Rs. ${Number(exam.fee).toLocaleString("en-IN")}` : "Free"} />
          <Field label={result?.exam_mode === "online" ? "Exam mode / venue" : "Exam centre (school / college)"} value={result?.exam_mode === "online" ? "Online exam through the STRE website" : values?.school_name?.trim() || exam.venue || "To be announced"} wide />
        </div>
      </section>

      {confirmation && <section>
        <h2>Payment Details</h2>
        <div className="stre-form-grid">
          <Field label="Payment status" value={result.status_label} />
          <Field label="Amount" value={`Rs. ${Number(result.amount || 0).toLocaleString("en-IN")}`} />
          <Field label="Payment method" value={PAYMENT_METHODS[result.payment_method] || result.payment_method || "Not paid"} />
          <Field label="Transaction / receipt number" value={result.payment_reference || "—"} />
          <Field label="Payment date & time" value={result.paid_at ? `${new Date(result.paid_at).toLocaleString("en-IN", { timeZone: "Asia/Kolkata", dateStyle: "medium", timeStyle: "short" })} IST` : "Not paid"} wide />
        </div>
      </section>}

      <footer>
        <div className="stre-form-signature-block">
          <div className="stre-form-signature">{signature && <img src={signature} alt="Student signature" />}</div>
          <span>Student signature</span>
        </div>
      </footer>
    </article>
  );
}
