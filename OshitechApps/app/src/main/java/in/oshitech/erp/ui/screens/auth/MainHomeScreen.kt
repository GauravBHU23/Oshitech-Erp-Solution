package `in`.oshitech.erp.ui.screens.auth

import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.Image
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.Assignment
import androidx.compose.material.icons.automirrored.filled.KeyboardArrowRight
import androidx.compose.material.icons.automirrored.filled.Login
import androidx.compose.material.icons.filled.*
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.luminance
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.res.painterResource
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import `in`.oshitech.erp.BuildConfig
import `in`.oshitech.erp.R
import `in`.oshitech.erp.core.auth.Portals
import `in`.oshitech.erp.ui.components.*
import `in`.oshitech.erp.ui.theme.BrandColors

private fun homePortalIcon(slug: String): ImageVector = when (slug) {
    "student" -> Icons.Filled.School
    "parent" -> Icons.Filled.People
    "teacher" -> Icons.Filled.CastForEducation
    "accountant" -> Icons.Filled.Calculate
    "exam-controller" -> Icons.AutoMirrored.Filled.Assignment
    "school-admin" -> Icons.Filled.Business
    "super-admin" -> Icons.Filled.VerifiedUser
    "stre-admin" -> Icons.Filled.WorkspacePremium
    else -> Icons.Filled.Person
}

private fun homePortalColor(slug: String): Color = when (slug) {
    "student" -> BrandColors.PortalBlue
    "parent" -> BrandColors.PortalEmerald
    "teacher" -> BrandColors.PortalViolet
    "accountant" -> BrandColors.PortalAmber
    "exam-controller" -> BrandColors.PortalRose
    "school-admin" -> BrandColors.PortalIndigo
    "super-admin" -> BrandColors.PortalSlate
    "stre-admin" -> BrandColors.PortalTeal
    else -> BrandColors.Primary
}

/**
 * Systematic 4-Tab Home matching oshitech.in's exact separation — ZERO confusion!
 *   Tab 0: Login    (Exact 8 role-based sign-in portals)
 *   Tab 1: Register (Separate Student & Teacher application forms — never mixed with Login!)
 *   Tab 2: STRE     (Candidate Login, Exam Info, Roll/QR Verify, Notices)
 *   Tab 3: More     (Verify ID Card, Notice Board, Contact & Support, Theme)
 */
@Composable
fun MainTabbedHomeScreen(
    darkTheme: Boolean,
    onToggleTheme: () -> Unit,
    onSelectLoginPortal: (String) -> Unit,
    onOpenRegister: (String) -> Unit,
    onOpenStreRegister: () -> Unit,
    onOpenStreStatus: () -> Unit,
    onOpenStreResult: () -> Unit,
    onOpenStreVerifyCert: () -> Unit,
    onOpenStreHub: () -> Unit,
    onOpenStreCandidate: () -> Unit,
    onOpenVerifyId: () -> Unit,
    onOpenSupport: () -> Unit,
    onOpenPublicHub: () -> Unit,
    onOpenBackendStatus: () -> Unit
) {
    var selectedTab by remember { mutableIntStateOf(0) }
    val isDark = MaterialTheme.colorScheme.background.luminance() < 0.3f

    Scaffold(
        containerColor = MaterialTheme.colorScheme.background,
        bottomBar = {
            NavigationBar(
                containerColor = MaterialTheme.colorScheme.surface,
                tonalElevation = 0.dp,
                modifier = Modifier.border(
                    width = 1.dp,
                    color = MaterialTheme.colorScheme.outline.copy(alpha = 0.65f)
                )
            ) {
                NavigationBarItem(
                    selected = selectedTab == 0,
                    onClick = { selectedTab = 0 },
                    icon = { Icon(Icons.AutoMirrored.Filled.Login, contentDescription = "Login") },
                    label = { Text("Login") }
                )
                NavigationBarItem(
                    selected = selectedTab == 1,
                    onClick = { selectedTab = 1 },
                    icon = { Icon(Icons.Filled.PersonAdd, contentDescription = "Register") },
                    label = { Text("Register") }
                )
                NavigationBarItem(
                    selected = selectedTab == 2,
                    onClick = { selectedTab = 2 },
                    icon = { Icon(Icons.Filled.EmojiEvents, contentDescription = "STRE") },
                    label = { Text("STRE") }
                )
                NavigationBarItem(
                    selected = selectedTab == 3,
                    onClick = { selectedTab = 3 },
                    icon = { Icon(Icons.Filled.GridView, contentDescription = "More") },
                    label = { Text("Services") }
                )
            }
        }
    ) { innerPadding ->
        Column(
            modifier = Modifier
                .fillMaxSize()
                .padding(bottom = innerPadding.calculateBottomPadding())
        ) {
            val (headerTitle, headerSubtitle) = when (selectedTab) {
                0 -> "Portal Login" to "Choose your role to sign in"
                1 -> "School Register" to "Student & Teacher applications"
                2 -> "STRE Exam" to "Student Talent Recognition Exam"
                else -> "Services" to "Verify ID, Notices & Support"
            }

            GradientHeroHeader(
                title = headerTitle,
                subtitle = headerSubtitle,
                darkTheme = darkTheme,
                actions = { ThemeToggleButton(darkTheme = darkTheme, onToggle = onToggleTheme) },
                extraContent = {}
            )

            when (selectedTab) {
                // -------------------- TAB 0: ALL 8 SIGN-IN PORTALS (balanced 2x4 grid!)
                0 -> LazyColumn(
                    modifier = Modifier.fillMaxSize(),
                    contentPadding = PaddingValues(16.dp),
                    verticalArrangement = Arrangement.spacedBy(10.dp)
                ) {
                    item {
                        SectionLabel("Sign-In Portals")
                        TwoColumnGrid(items = Portals.ALL) { portal, mod ->
                            val accent = homePortalColor(portal.slug)
                            val iconBg = if (isDark) accent.copy(alpha = 0.24f) else accent.copy(alpha = 0.11f)
                            val iconFg = if (isDark && accent == BrandColors.PortalSlate) Color(0xFFCBD5E1) else accent
                            OshitechCard(
                                modifier = mod,
                                onClick = { onSelectLoginPortal(portal.slug) },
                                contentPadding = PaddingValues(14.dp)
                            ) {
                                Row(
                                    modifier = Modifier.fillMaxWidth(),
                                    horizontalArrangement = Arrangement.SpaceBetween,
                                    verticalAlignment = Alignment.Top
                                ) {
                                    Box(
                                        modifier = Modifier.size(42.dp).clip(RoundedCornerShape(13.dp)).background(iconBg),
                                        contentAlignment = Alignment.Center
                                    ) {
                                        Icon(homePortalIcon(portal.slug), contentDescription = null, tint = iconFg, modifier = Modifier.size(22.dp))
                                    }
                                    Box(
                                        modifier = Modifier.size(26.dp).clip(CircleShape).background(MaterialTheme.colorScheme.surfaceVariant),
                                        contentAlignment = Alignment.Center
                                    ) {
                                        Icon(Icons.AutoMirrored.Filled.KeyboardArrowRight, contentDescription = null, tint = MaterialTheme.colorScheme.onSurfaceVariant, modifier = Modifier.size(16.dp))
                                    }
                                }
                                Spacer(Modifier.height(10.dp))
                                Text(portal.shortTitle, style = MaterialTheme.typography.titleMedium, maxLines = 1, overflow = TextOverflow.Ellipsis)
                                Spacer(Modifier.height(2.dp))
                                Text(portal.subtitle, style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant, maxLines = 2, overflow = TextOverflow.Ellipsis)
                            }
                        }
                    }
                }

                // -------------------- TAB 1: REGISTER (100% separate from Login!)
                1 -> LazyColumn(
                    modifier = Modifier.fillMaxSize(),
                    contentPadding = PaddingValues(16.dp),
                    verticalArrangement = Arrangement.spacedBy(12.dp)
                ) {
                    item {
                        SectionLabel("Choose Registration Type")
                        OshitechCard(onClick = { onOpenRegister("student") }, contentPadding = PaddingValues(18.dp)) {
                            Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(14.dp)) {
                                Box(
                                    modifier = Modifier.size(52.dp).clip(RoundedCornerShape(16.dp)).background(BrandColors.PortalBlue.copy(alpha = if (isDark) 0.24f else 0.12f)),
                                    contentAlignment = Alignment.Center
                                ) {
                                    Icon(Icons.Filled.School, contentDescription = null, tint = BrandColors.PortalBlue, modifier = Modifier.size(26.dp))
                                }
                                Column(modifier = Modifier.weight(1f)) {
                                    Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                                        Text("Student Registration", style = MaterialTheme.typography.titleMedium)
                                        StatusPill("School", StatusTone.INFO)
                                    }
                                    Spacer(Modifier.height(2.dp))
                                    Text("Join your school portal for classes, fees & results.", style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                                }
                                Icon(Icons.AutoMirrored.Filled.KeyboardArrowRight, contentDescription = null, tint = MaterialTheme.colorScheme.onSurfaceVariant)
                            }
                        }
                    }
                    item {
                        OshitechCard(onClick = { onOpenRegister("teacher") }, contentPadding = PaddingValues(18.dp)) {
                            Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(14.dp)) {
                                Box(
                                    modifier = Modifier.size(52.dp).clip(RoundedCornerShape(16.dp)).background(BrandColors.PortalViolet.copy(alpha = if (isDark) 0.24f else 0.12f)),
                                    contentAlignment = Alignment.Center
                                ) {
                                    Icon(Icons.Filled.CastForEducation, contentDescription = null, tint = BrandColors.PortalViolet, modifier = Modifier.size(26.dp))
                                }
                                Column(modifier = Modifier.weight(1f)) {
                                    Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                                        Text("Teacher Application", style = MaterialTheme.typography.titleMedium)
                                        StatusPill("Staff", StatusTone.INFO)
                                    }
                                    Spacer(Modifier.height(2.dp))
                                    Text("Apply as a teacher with qualification & subjects.", style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                                }
                                Icon(Icons.AutoMirrored.Filled.KeyboardArrowRight, contentDescription = null, tint = MaterialTheme.colorScheme.onSurfaceVariant)
                            }
                        }
                    }
                    item {
                        Surface(
                            modifier = Modifier.fillMaxWidth(),
                            shape = RoundedCornerShape(14.dp),
                            color = MaterialTheme.colorScheme.primaryContainer.copy(alpha = 0.7f),
                            border = BorderStroke(1.dp, MaterialTheme.colorScheme.outline.copy(alpha = 0.6f))
                        ) {
                            Row(modifier = Modifier.padding(12.dp), verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(10.dp)) {
                                Icon(Icons.Filled.Info, contentDescription = null, tint = MaterialTheme.colorScheme.primary, modifier = Modifier.size(18.dp))
                                Text("Your school admin approves every application before sign-in.", style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onPrimaryContainer)
                            }
                        }
                    }
                    item {
                        TextButton(modifier = Modifier.fillMaxWidth(), onClick = { selectedTab = 0 }) {
                            Text("Already registered? Go to Login tab")
                        }
                    }
                }

                // -------------------- TAB 2: STRE EXAM
                2 -> LazyColumn(
                    modifier = Modifier.fillMaxSize(),
                    contentPadding = PaddingValues(16.dp),
                    verticalArrangement = Arrangement.spacedBy(12.dp)
                ) {
                    item {
                        SectionLabel("STRE Candidate Services")
                        OshitechCard(onClick = onOpenStreRegister, contentPadding = PaddingValues(18.dp)) {
                            Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(14.dp)) {
                                Box(
                                    modifier = Modifier.size(48.dp).clip(RoundedCornerShape(14.dp)).background(BrandColors.PortalAmber.copy(alpha = if (isDark) 0.24f else 0.12f)),
                                    contentAlignment = Alignment.Center
                                ) {
                                    Icon(Icons.Filled.AppRegistration, contentDescription = null, tint = BrandColors.PortalAmber, modifier = Modifier.size(24.dp))
                                }
                                Column(modifier = Modifier.weight(1f)) {
                                    Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                                        Text("STRE Registration", style = MaterialTheme.typography.titleMedium)
                                        StatusPill("Apply", StatusTone.WARNING)
                                    }
                                    Spacer(Modifier.height(2.dp))
                                    Text("Register online for the talent exam.", style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                                }
                                Icon(Icons.AutoMirrored.Filled.KeyboardArrowRight, contentDescription = null, tint = MaterialTheme.colorScheme.onSurfaceVariant)
                            }
                        }
                    }
                    item {
                        OshitechCard(onClick = onOpenStreStatus, contentPadding = PaddingValues(18.dp)) {
                            Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(14.dp)) {
                                Box(
                                    modifier = Modifier.size(48.dp).clip(RoundedCornerShape(14.dp)).background(BrandColors.PortalBlue.copy(alpha = if (isDark) 0.24f else 0.12f)),
                                    contentAlignment = Alignment.Center
                                ) {
                                    Icon(Icons.Filled.TrackChanges, contentDescription = null, tint = BrandColors.PortalBlue, modifier = Modifier.size(24.dp))
                                }
                                Column(modifier = Modifier.weight(1f)) {
                                    Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                                        Text("Check Status", style = MaterialTheme.typography.titleMedium)
                                        StatusPill("Track", StatusTone.INFO)
                                    }
                                    Spacer(Modifier.height(2.dp))
                                    Text("Payment, admit card & PDF downloads.", style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                                }
                                Icon(Icons.AutoMirrored.Filled.KeyboardArrowRight, contentDescription = null, tint = MaterialTheme.colorScheme.onSurfaceVariant)
                            }
                        }
                    }
                    item {
                        OshitechCard(onClick = onOpenStreResult, contentPadding = PaddingValues(18.dp)) {
                            Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(14.dp)) {
                                Box(
                                    modifier = Modifier.size(48.dp).clip(RoundedCornerShape(14.dp)).background(BrandColors.PortalEmerald.copy(alpha = if (isDark) 0.24f else 0.12f)),
                                    contentAlignment = Alignment.Center
                                ) {
                                    Icon(Icons.Filled.EmojiEvents, contentDescription = null, tint = BrandColors.PortalEmerald, modifier = Modifier.size(24.dp))
                                }
                                Column(modifier = Modifier.weight(1f)) {
                                    Text("Check Result", style = MaterialTheme.typography.titleMedium)
                                    Spacer(Modifier.height(2.dp))
                                    Text("Scores, rank, percentile & objections.", style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                                }
                                Icon(Icons.AutoMirrored.Filled.KeyboardArrowRight, contentDescription = null, tint = MaterialTheme.colorScheme.onSurfaceVariant)
                            }
                        }
                    }
                    item {
                        OshitechCard(onClick = onOpenStreVerifyCert, contentPadding = PaddingValues(18.dp)) {
                            Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(14.dp)) {
                                Box(
                                    modifier = Modifier.size(48.dp).clip(RoundedCornerShape(14.dp)).background(BrandColors.PortalCyan.copy(alpha = if (isDark) 0.24f else 0.12f)),
                                    contentAlignment = Alignment.Center
                                ) {
                                    Icon(Icons.Filled.Verified, contentDescription = null, tint = BrandColors.PortalCyan, modifier = Modifier.size(24.dp))
                                }
                                Column(modifier = Modifier.weight(1f)) {
                                    Text("Verify Certificate", style = MaterialTheme.typography.titleMedium)
                                    Spacer(Modifier.height(2.dp))
                                    Text("Scan QR or enter certificate code.", style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                                }
                                Icon(Icons.AutoMirrored.Filled.KeyboardArrowRight, contentDescription = null, tint = MaterialTheme.colorScheme.onSurfaceVariant)
                            }
                        }
                    }
                    item {
                        OshitechCard(onClick = onOpenStreCandidate, contentPadding = PaddingValues(18.dp)) {
                            Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(14.dp)) {
                                Box(
                                    modifier = Modifier.size(48.dp).clip(RoundedCornerShape(14.dp)).background(BrandColors.PortalTeal.copy(alpha = if (isDark) 0.24f else 0.12f)),
                                    contentAlignment = Alignment.Center
                                ) {
                                    Icon(Icons.Filled.Badge, contentDescription = null, tint = BrandColors.PortalTeal, modifier = Modifier.size(24.dp))
                                }
                                Column(modifier = Modifier.weight(1f)) {
                                    Text("Candidate Login", style = MaterialTheme.typography.titleMedium)
                                    Spacer(Modifier.height(2.dp))
                                    Text("Sign in for your QR admit card.", style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                                }
                                Icon(Icons.AutoMirrored.Filled.KeyboardArrowRight, contentDescription = null, tint = MaterialTheme.colorScheme.onSurfaceVariant)
                            }
                        }
                    }
                    item {
                        OshitechCard(onClick = onOpenStreHub, contentPadding = PaddingValues(18.dp)) {
                            Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(14.dp)) {
                                Box(
                                    modifier = Modifier.size(48.dp).clip(RoundedCornerShape(14.dp)).background(BrandColors.PortalViolet.copy(alpha = if (isDark) 0.24f else 0.12f)),
                                    contentAlignment = Alignment.Center
                                ) {
                                    Icon(Icons.Filled.QrCodeScanner, contentDescription = null, tint = BrandColors.PortalViolet, modifier = Modifier.size(24.dp))
                                }
                                Column(modifier = Modifier.weight(1f)) {
                                    Text("Exam Info & Notices", style = MaterialTheme.typography.titleMedium)
                                    Spacer(Modifier.height(2.dp))
                                    Text("Dates, fee, roll verify & notices.", style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                                }
                                Icon(Icons.AutoMirrored.Filled.KeyboardArrowRight, contentDescription = null, tint = MaterialTheme.colorScheme.onSurfaceVariant)
                            }
                        }
                    }
                    item {
                        SectionLabel("STRE Admin (Staff Only)")
                        OshitechCard(onClick = { onSelectLoginPortal("stre-admin") }, contentPadding = PaddingValues(18.dp)) {
                            Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(14.dp)) {
                                Box(
                                    modifier = Modifier.size(48.dp).clip(RoundedCornerShape(14.dp)).background(BrandColors.PortalIndigo.copy(alpha = if (isDark) 0.24f else 0.12f)),
                                    contentAlignment = Alignment.Center
                                ) {
                                    Icon(Icons.Filled.WorkspacePremium, contentDescription = null, tint = BrandColors.PortalIndigo, modifier = Modifier.size(24.dp))
                                }
                                Column(modifier = Modifier.weight(1f)) {
                                    Text("STRE Admin Login", style = MaterialTheme.typography.titleMedium)
                                    Spacer(Modifier.height(2.dp))
                                    Text("Manage exams, entries & results.", style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                                }
                                Icon(Icons.AutoMirrored.Filled.KeyboardArrowRight, contentDescription = null, tint = MaterialTheme.colorScheme.onSurfaceVariant)
                            }
                        }
                    }
                }

                // -------------------- TAB 3: MORE
                else -> LazyColumn(
                    modifier = Modifier.fillMaxSize(),
                    contentPadding = PaddingValues(16.dp),
                    verticalArrangement = Arrangement.spacedBy(10.dp)
                ) {
                    item {
                        SectionLabel("Utilities")
                        MoreRow(Icons.Filled.QrCodeScanner, BrandColors.PortalCyan, "Verify School ID Card", "Scan QR code or enter verification code", isDark, onOpenVerifyId)
                        Spacer(Modifier.height(10.dp))
                        MoreRow(Icons.Filled.Campaign, BrandColors.PortalViolet, "Notice Board", "View school & STRE public notices", isDark, onOpenPublicHub)
                        Spacer(Modifier.height(10.dp))
                        MoreRow(Icons.Filled.SupportAgent, BrandColors.PortalEmerald, "Contact & Support", "Submit enquiry or track support ticket", isDark, onOpenSupport)
                        if (BuildConfig.DEBUG) {
                            Spacer(Modifier.height(10.dp))
                            MoreRow(Icons.Filled.Dns, BrandColors.PortalSlate, "Server Status (Debug)", "Check Django & FastAPI health", isDark, onOpenBackendStatus)
                        }
                    }
                    item {
                        Spacer(Modifier.height(8.dp))
                        OshitechCard(contentPadding = PaddingValues(14.dp)) {
                            Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween, verticalAlignment = Alignment.CenterVertically) {
                                Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(10.dp)) {
                                    Icon(if (darkTheme) Icons.Filled.DarkMode else Icons.Filled.LightMode, contentDescription = null)
                                    Text("Dark Mode", style = MaterialTheme.typography.titleSmall.copy(fontWeight = FontWeight.SemiBold))
                                }
                                Switch(checked = darkTheme, onCheckedChange = { onToggleTheme() })
                            }
                        }
                    }
                    item {
                        Spacer(Modifier.height(6.dp))
                        Text(
                            "Oshitech Education ERP · v${BuildConfig.VERSION_NAME}",
                            style = MaterialTheme.typography.bodySmall,
                            color = MaterialTheme.colorScheme.onSurfaceVariant,
                            modifier = Modifier.padding(horizontal = 4.dp)
                        )
                    }
                }
            }
        }
    }
}

@Composable
private fun MoreRow(
    icon: ImageVector,
    tint: Color,
    title: String,
    subtitle: String,
    isDark: Boolean,
    onClick: () -> Unit
) {
    OshitechCard(onClick = onClick, contentPadding = PaddingValues(15.dp)) {
        Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(12.dp)) {
            Box(
                modifier = Modifier.size(42.dp).clip(RoundedCornerShape(12.dp)).background(tint.copy(alpha = if (isDark) 0.24f else 0.12f)),
                contentAlignment = Alignment.Center
            ) {
                Icon(icon, contentDescription = null, tint = tint, modifier = Modifier.size(22.dp))
            }
            Column(modifier = Modifier.weight(1f)) {
                Text(title, style = MaterialTheme.typography.titleSmall.copy(fontWeight = FontWeight.Bold))
                Text(subtitle, style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
            }
            Icon(Icons.AutoMirrored.Filled.KeyboardArrowRight, contentDescription = null, tint = MaterialTheme.colorScheme.onSurfaceVariant)
        }
    }
}
