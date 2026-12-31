package `in`.oshitech.erp

import `in`.oshitech.erp.core.auth.BackendMode
import `in`.oshitech.erp.core.auth.Portals
import `in`.oshitech.erp.core.util.AppUpdateChecker
import `in`.oshitech.erp.core.util.FormatUtils
import `in`.oshitech.erp.core.util.OfflineCache
import `in`.oshitech.erp.core.util.PrintHelper
import java.io.File
import `in`.oshitech.erp.ui.screens.public_hub.parsePublicNoticesBoard
import kotlinx.serialization.json.buildJsonArray
import kotlinx.serialization.json.buildJsonObject
import kotlinx.serialization.json.put
import kotlinx.serialization.json.putJsonObject
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertTrue
import org.junit.Test

class OshitechUnitTest {

    @Test
    fun allEightPortalsRegistered() {
        assertEquals(8, Portals.ALL.size)
        val roles = Portals.ALL.map { it.role }.toSet()
        assertEquals(
            setOf("student", "parent", "teacher", "accountant", "exam_controller", "school_admin", "super_admin", "stre_admin"),
            roles
        )
        assertNotNull(Portals.bySlug("student"))
        assertNotNull(Portals.byRole("stre_admin"))
        assertTrue(Portals.bySlug("school-admin")!!.requiresAuthenticatorCode)
        assertTrue(Portals.bySlug("super-admin")!!.requiresAuthenticatorCode)
        assertFalse(Portals.bySlug("student")!!.requiresAuthenticatorCode)
    }

    @Test
    fun dualBackendModeDefaultsAndParses() {
        assertEquals(BackendMode.AUTO, BackendMode.fromId(null))
        assertEquals(BackendMode.AUTO, BackendMode.fromId("unknown"))
        assertEquals(BackendMode.FASTAPI, BackendMode.fromId("fastapi"))
        assertEquals(BackendMode.DJANGO, BackendMode.fromId("django"))
    }

    @Test
    fun gradeCalculationMatchesBackendScale() {
        assertEquals("A1", FormatUtils.gradeFor(95.0))
        assertEquals("A2", FormatUtils.gradeFor(85.0))
        assertEquals("B1", FormatUtils.gradeFor(75.0))
        assertEquals("B2", FormatUtils.gradeFor(65.0))
        assertEquals("C1", FormatUtils.gradeFor(55.0))
        assertEquals("C2", FormatUtils.gradeFor(45.0))
        assertEquals("D", FormatUtils.gradeFor(35.0))
        assertEquals("E", FormatUtils.gradeFor(20.0))
    }

    @Test
    fun isoDateValidation() {
        assertTrue(FormatUtils.isValidIsoDate("2026-12-30"))
        assertFalse(FormatUtils.isValidIsoDate("30-12-2026"))
        assertFalse(FormatUtils.isValidIsoDate("invalid"))
        assertEquals("2026-12-30", FormatUtils.shortDate("2026-12-30T10:15:00Z"))
        assertEquals("15/08/2012", FormatUtils.formatDobInput("15082012"))
        assertEquals("2012-08-15", FormatUtils.dobDisplayToIso("15/08/2012"))
        assertEquals(null, FormatUtils.dobDisplayToIso("31/02/2012"))
        assertEquals(null, FormatUtils.dobDisplayToIso("2012-08-15"))
        assertEquals("15/08/2012", FormatUtils.isoToDobDisplay("2012-08-15"))
    }

    @Test
    fun printHelperEscapesHtmlInjection() {
        val html = PrintHelper.idCardHtml(
            schoolName = "A&B <School>",
            holderName = "John",
            referenceNo = "R1",
            issuedOn = "2026-01-01",
            validUntil = "2027-01-01",
            verifyCode = "CODE123"
        )
        assertTrue(html.contains("A&amp;B &lt;School&gt;"))
        assertFalse(html.contains("<School>"))
    }

    @Test
    fun appUpdateCheckerDetectsUpdateAndBlocksHttp() {
        val current = buildJsonObject {
            put("latest_version_code", 1)
            put("min_version_code", 1)
            put("apk_url", "https://oshitech.in/app-v1.apk")
        }
        assertEquals(null, AppUpdateChecker.evaluateUpdate(current, 1))

        val optional = buildJsonObject {
            put("latest_version_code", 2)
            put("latest_version_name", "1.0.1")
            put("min_version_code", 1)
            put("force_update", false)
            put("apk_url", "https://oshitech.in/app-v2.apk")
            put("release_notes", "Bug fixes")
        }
        val optResult = AppUpdateChecker.evaluateUpdate(optional, 1)!!
        assertEquals(2, optResult.latestVersionCode)
        assertFalse(optResult.forceUpdate)
        assertEquals("https://oshitech.in/app-v2.apk", optResult.downloadUrl)

        val forcedByMin = buildJsonObject {
            put("latest_version_code", 3)
            put("min_version_code", 2)
            put("apk_url", "http://insecure.example/app.apk")
            put("play_store_url", "https://play.google.com/store/apps/details?id=in.oshitech.erp")
        }
        val forcedResult = AppUpdateChecker.evaluateUpdate(forcedByMin, 1)!!
        assertTrue(forcedResult.forceUpdate)
        assertTrue(forcedResult.downloadUrl.startsWith("https://play.google.com/"))
    }

    @Test
    fun parsePublicNoticesBoardIncludesStreAndSchoolNotices() {
        val payload = buildJsonObject {
            putJsonObject("stre") {
                put("title", "STRE 2026")
                put("code", "STRE26")
                put("exam_date", "2026-11-15")
                put("exam_date_note", "Tentative")
                put("last_date", "2026-11-01")
                put("fee", "100")
            }
            put("stre_result", "STRE 2025")
            put("stre_notices", buildJsonArray {
                add(buildJsonObject {
                    put("id", "sn1")
                    put("title", "Admit card notice")
                    put("body", "Download soon")
                    put("publish_on", "2026-10-01")
                    put("is_pinned", true)
                    put("attachment_url", "/api/v1/stre/notice-files/sn1/")
                })
            })
            put("notices", buildJsonArray {
                add(buildJsonObject {
                    put("id", "n1")
                    put("title", "Diwali Holiday")
                    put("body", "School closed")
                    put("category", "holiday")
                    put("school", "ABC School")
                    put("publish_on", "2026-10-20")
                    put("is_pinned", false)
                })
            })
        }
        val items = parsePublicNoticesBoard(payload)
        assertEquals(5, items.size)
        assertEquals("STRE registration open", items[0].title)
        assertEquals("stre-register", items[0].ctaKind)
        assertTrue(items[1].title.contains("STRE Result Declared"))
        assertEquals("Admit card notice", items[2].title)
        assertEquals("stre", items[2].category)
        assertEquals("/api/v1/stre/notice-files/sn1/", items[2].attachmentUrl)
        assertEquals("Student & teacher applications are open", items[3].title)
        assertEquals("Diwali Holiday", items[4].title)
        assertEquals("holiday", items[4].category)
        assertEquals("ABC School", items[4].school)
    }

    @Test
    fun offlineCacheAndTimerWorkCorrectly() {
        assertEquals("05:09", OfflineCache.formatTimer(309))
        assertEquals("01:02:03", OfflineCache.formatTimer(3723))
        assertEquals("00:00", OfflineCache.formatTimer(-5))

        val tempDir = File(System.getProperty("java.io.tmpdir"), "oshitech_cache_test_${System.nanoTime()}")
        val cache = OfflineCache(tempDir)
        cache.put("pub:/api/v1/public-notices/", "{\"notices\":[]}")
        assertEquals("{\"notices\":[]}", cache.get("pub:/api/v1/public-notices/"))
        cache.clear()
        assertEquals(null, cache.get("pub:/api/v1/public-notices/"))
        tempDir.deleteRecursively()
    }
}
