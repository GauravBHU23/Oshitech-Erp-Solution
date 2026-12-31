package `in`.oshitech.erp.core.util

import android.content.Context
import android.print.PrintAttributes
import android.print.PrintManager
import android.webkit.WebResourceRequest
import android.webkit.WebView
import android.webkit.WebViewClient

/**
 * Zero-bloat native Android Print / Save-as-PDF exporter using PrintManager + HTML.
 * Works completely offline for Report Cards, ID Cards, Admit Cards, and Fee Receipts.
 */
object PrintHelper {
    private var activeWebView: WebView? = null

    fun printHtml(context: Context, jobName: String, html: String) {
        val webView = WebView(context)
        activeWebView = webView
        webView.webViewClient = object : WebViewClient() {
            override fun shouldOverrideUrlLoading(view: WebView?, request: WebResourceRequest?): Boolean = false
            override fun onPageFinished(view: WebView, url: String) {
                val printManager = context.getSystemService(Context.PRINT_SERVICE) as? PrintManager ?: return
                val adapter = view.createPrintDocumentAdapter(jobName)
                printManager.print(
                    jobName,
                    adapter,
                    PrintAttributes.Builder()
                        .setMediaSize(PrintAttributes.MediaSize.ISO_A4)
                        .build()
                )
            }
        }
        webView.loadDataWithBaseURL(null, html, "text/html", "UTF-8", null)
    }

    fun reportCardHtml(
        examName: String,
        rows: List<Triple<String, String, String>>,
        totalGot: String,
        totalMax: String,
        percentage: String,
        grade: String,
        status: String
    ): String {
        val tableRows = rows.joinToString("\n") { (subject, score, pass) ->
            "<tr><td>${escape(subject)}</td><td style='text-align:center'>${escape(score)}</td><td style='text-align:center'>${escape(pass)}</td></tr>"
        }
        return wrapHtml(
            title = "Report Card — $examName",
            body = """
                <div class='header'><h1>Oshitech Education ERP</h1><p>Official Report Card · ${escape(examName)}</p></div>
                <table>
                  <thead><tr><th>Subject</th><th style='text-align:center'>Marks</th><th style='text-align:center'>Result</th></tr></thead>
                  <tbody>$tableRows</tbody>
                </table>
                <div class='summary'>
                  <div><strong>Total:</strong> ${escape(totalGot)} / ${escape(totalMax)}</div>
                  <div><strong>Percentage:</strong> ${escape(percentage)}%</div>
                  <div><strong>Grade:</strong> ${escape(grade)}</div>
                  <div><strong>Status:</strong> ${escape(status)}</div>
                </div>
            """.trimIndent()
        )
    }

    fun idCardHtml(
        schoolName: String,
        holderName: String,
        referenceNo: String,
        issuedOn: String,
        validUntil: String,
        verifyCode: String
    ): String = wrapHtml(
        title = "ID Card — $holderName",
        body = """
            <div class='card'>
              <div class='header'><h2>${escape(schoolName)}</h2><p>Digital Identity Card</p></div>
              <div class='details'>
                <p><strong>Name:</strong> ${escape(holderName)}</p>
                <p><strong>Reference No:</strong> ${escape(referenceNo)}</p>
                <p><strong>Issued On:</strong> ${escape(issuedOn)}</p>
                <p><strong>Valid Until:</strong> ${escape(validUntil)}</p>
                <p><strong>Verification Code:</strong> <code>${escape(verifyCode)}</code></p>
              </div>
            </div>
        """.trimIndent()
    )

    fun admitCardHtml(
        examName: String,
        studentName: String,
        rollNo: String,
        dates: String,
        verifyCode: String
    ): String = wrapHtml(
        title = "Admit Card — $examName",
        body = """
            <div class='card'>
              <div class='header'><h2>Oshitech Education ERP</h2><p>Admit Card · ${escape(examName)}</p></div>
              <div class='details'>
                <p><strong>Candidate:</strong> ${escape(studentName)}</p>
                <p><strong>Roll Number:</strong> ${escape(rollNo)}</p>
                <p><strong>Exam Dates:</strong> ${escape(dates)}</p>
                <p><strong>Verification Code:</strong> <code>${escape(verifyCode)}</code></p>
              </div>
            </div>
        """.trimIndent()
    )

    fun feeReceiptHtml(
        receiptNo: String,
        studentName: String,
        title: String,
        amount: String,
        mode: String,
        paidOn: String
    ): String = wrapHtml(
        title = "Fee Receipt — $receiptNo",
        body = """
            <div class='card'>
              <div class='header'><h2>Oshitech Education ERP</h2><p>Official Fee Receipt</p></div>
              <div class='details'>
                <p><strong>Receipt No:</strong> ${escape(receiptNo)}</p>
                <p><strong>Student:</strong> ${escape(studentName)}</p>
                <p><strong>Fee Head:</strong> ${escape(title)}</p>
                <p><strong>Amount Paid:</strong> ${escape(amount)}</p>
                <p><strong>Mode:</strong> ${escape(mode)}</p>
                <p><strong>Date:</strong> ${escape(paidOn)}</p>
              </div>
            </div>
        """.trimIndent()
    )

    fun streAcknowledgementHtml(
        examTitle: String,
        examCode: String,
        registrationNo: String,
        fullName: String,
        fatherName: String,
        dob: String,
        mobile: String,
        email: String,
        subject: String,
        classLevel: String,
        schoolName: String,
        statusLabel: String,
        rollNo: String,
        amount: String,
        examMode: String,
        slotLabel: String
    ): String = wrapHtml(
        title = "STRE Registration — $registrationNo",
        body = """
            <div class='card'>
              <div class='header'><h2>Student Talent Recognition Exam</h2><p>${escape(examTitle)} · ${escape(examCode)}</p></div>
              <div class='details'>
                <p><strong>Registration No:</strong> <code>${escape(registrationNo)}</code></p>
                <p><strong>Status:</strong> ${escape(statusLabel)}</p>
                <p><strong>Roll Number:</strong> ${escape(rollNo.ifBlank { "To be issued" })}</p>
                <p><strong>Candidate:</strong> ${escape(fullName)}</p>
                <p><strong>Father's Name:</strong> ${escape(fatherName)}</p>
                <p><strong>Date of Birth:</strong> ${escape(dob)}</p>
                <p><strong>Mobile:</strong> ${escape(mobile)}</p>
                <p><strong>Email:</strong> ${escape(email)}</p>
                <p><strong>Qualification:</strong> ${escape(classLevel)}</p>
                <p><strong>School / College:</strong> ${escape(schoolName)}</p>
                <p><strong>Subject:</strong> ${escape(subject)}</p>
                <p><strong>Exam Mode:</strong> ${escape(examMode)}</p>
                ${if (slotLabel.isNotBlank()) "<p><strong>Exam Slot:</strong> ${escape(slotLabel)}</p>" else ""}
                <p><strong>Fee Amount:</strong> ${escape(amount)}</p>
              </div>
            </div>
        """.trimIndent()
    )

    private fun escape(text: String): String =
        text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")

    private fun wrapHtml(title: String, body: String): String = """
        <!DOCTYPE html><html><head><meta charset='UTF-8'><title>${escape(title)}</title>
        <style>
          body { font-family: sans-serif; color: #111432; padding: 24px; }
          .header { background: #4f46e5; color: #fff; padding: 16px 20px; border-radius: 12px; margin-bottom: 20px; }
          .header h1, .header h2 { margin: 0 0 4px 0; }
          .header p { margin: 0; opacity: 0.9; }
          table { width: 100%; border-collapse: collapse; margin-bottom: 16px; }
          th, td { border: 1px solid #d7daee; padding: 10px 12px; text-align: left; }
          th { background: #eef2ff; color: #3730a3; }
          .summary { display: flex; flex-wrap: wrap; gap: 16px; background: #f4f5fb; padding: 14px; border-radius: 10px; }
          .card { border: 2px solid #4f46e5; border-radius: 14px; padding: 16px; max-width: 480px; margin: 0 auto; }
          .details p { margin: 8px 0; font-size: 14px; }
          code { background: #eef2ff; padding: 2px 6px; border-radius: 6px; }
        </style></head><body>$body</body></html>
    """.trimIndent()
}
