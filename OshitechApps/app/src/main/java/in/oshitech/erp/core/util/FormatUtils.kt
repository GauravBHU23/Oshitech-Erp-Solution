package `in`.oshitech.erp.core.util

import java.text.NumberFormat
import java.time.LocalDate
import java.time.format.DateTimeFormatter
import java.util.Locale

object FormatUtils {
    private val isoDate = DateTimeFormatter.ISO_LOCAL_DATE
    private val indianLocale = Locale("en", "IN")

    fun todayIso(): String = LocalDate.now().format(isoDate)

    fun isValidIsoDate(value: String): Boolean {
        return try {
            LocalDate.parse(value.trim(), isoDate)
            true
        } catch (_: Exception) {
            false
        }
    }

    fun formatInr(raw: String?): String {
        val amount = raw?.toDoubleOrNull() ?: return "₹0"
        return try {
            val fmt = NumberFormat.getCurrencyInstance(indianLocale)
            fmt.maximumFractionDigits = if (amount % 1.0 == 0.0) 0 else 2
            fmt.format(amount)
        } catch (_: Exception) {
            "₹$raw"
        }
    }

    /** Computes grade matching Oshitech backend A1-E scale. */
    fun gradeFor(percentage: Double): String = when {
        percentage >= 91 -> "A1"
        percentage >= 81 -> "A2"
        percentage >= 71 -> "B1"
        percentage >= 61 -> "B2"
        percentage >= 51 -> "C1"
        percentage >= 41 -> "C2"
        percentage >= 33 -> "D"
        else -> "E"
    }

    fun shortDate(raw: String?): String {
        if (raw.isNullOrBlank()) return "—"
        return raw.take(10)
    }

    /** Formats digits typed by the user into DD/MM/YYYY (max 8 digits). */
    fun formatDobInput(raw: String): String {
        val digits = raw.filter(Char::isDigit).take(8)
        return buildString {
            digits.forEachIndexed { idx, ch ->
                if (idx == 2 || idx == 4) append('/')
                append(ch)
            }
        }
    }

    /** Converts DD/MM/YYYY to strict ISO YYYY-MM-DD, or returns null if invalid/future. */
    fun dobDisplayToIso(display: String, mustBePast: Boolean = true): String? {
        val cleaned = display.trim()
        val match = Regex("^(\\d{2})/(\\d{2})/(\\d{4})$").matchEntire(cleaned) ?: return null
        val (dStr, mStr, yStr) = match.destructured
        val day = dStr.toIntOrNull() ?: return null
        val month = mStr.toIntOrNull() ?: return null
        val year = yStr.toIntOrNull() ?: return null
        if (year < 1920) return null
        return try {
            val date = LocalDate.of(year, month, day)
            if (mustBePast && !date.isBefore(LocalDate.now())) return null
            date.format(isoDate)
        } catch (_: Exception) {
            null
        }
    }

    /** Converts ISO YYYY-MM-DD (or timestamp) to DD/MM/YYYY for clear Indian UI display. */
    fun isoToDobDisplay(iso: String?): String {
        val datePart = iso?.trim()?.take(10) ?: return ""
        return try {
            val d = LocalDate.parse(datePart, isoDate)
            "%02d/%02d/%04d".format(d.dayOfMonth, d.monthValue, d.year)
        } catch (_: Exception) {
            datePart
        }
    }
}
