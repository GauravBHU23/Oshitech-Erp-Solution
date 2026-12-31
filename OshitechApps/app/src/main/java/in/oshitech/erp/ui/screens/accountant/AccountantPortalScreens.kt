package `in`.oshitech.erp.ui.screens.accountant

import androidx.compose.foundation.background
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.*
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import `in`.oshitech.erp.core.auth.AuthUser
import `in`.oshitech.erp.core.network.*
import `in`.oshitech.erp.core.util.FormatUtils
import `in`.oshitech.erp.core.util.PrintHelper
import `in`.oshitech.erp.ui.components.*
import kotlinx.coroutines.async
import kotlinx.coroutines.coroutineScope
import kotlinx.coroutines.launch
import kotlinx.serialization.json.buildJsonObject
import kotlinx.serialization.json.put

@Composable
fun AccountantHomeScreen(
    user: AuthUser,
    api: ApiClient,
    darkTheme: Boolean,
    onToggleTheme: () -> Unit,
    onNavigate: (String) -> Unit,
    onLogout: () -> Unit
) {
    val state = rememberAsyncData {
        coroutineScope {
            val invSummary = async { runCatching { api.getObject("/api/v1/fee-invoices/summary/") }.getOrNull() }
            val collection = async { runCatching { api.getObject("/api/v1/fee-payments/collection/") }.getOrNull() }
            invSummary.await() to collection.await()
        }
    }
    val inv = state.data?.first
    val col = state.data?.second

    Column(modifier = Modifier.fillMaxSize().background(MaterialTheme.colorScheme.background)) {
        GradientHeroHeader(
            title = "Hi, ${user.firstName.ifBlank { "Accountant" }}",
            subtitle = "Fees & Accounts Dashboard",
            badgeIcon = Icons.Filled.Calculate,
            darkTheme = darkTheme,
            actions = {
                ThemeToggleButton(darkTheme, onToggleTheme)
                HeaderIconButton(Icons.Filled.Person, "Profile", { onNavigate("profile") })
                HeaderIconButton(Icons.Filled.Logout, "Logout", onLogout)
            }
        )
        LazyColumn(contentPadding = PaddingValues(16.dp), verticalArrangement = Arrangement.spacedBy(12.dp)) {
            item {
                TwoColumnGrid(
                    items = listOf(
                        Triple(Icons.Filled.Today, "Collected Today", FormatUtils.formatInr(col?.str("today"))) to StatusTone.SUCCESS,
                        Triple(Icons.Filled.DateRange, "This Month", FormatUtils.formatInr(col?.str("this_month"))) to StatusTone.INFO,
                        Triple(Icons.Filled.Receipt, "Total Due", FormatUtils.formatInr(inv?.str("due"))) to StatusTone.WARNING,
                        Triple(Icons.Filled.Warning, "Overdue Invoices", inv?.int("overdue")?.toString() ?: "—") to StatusTone.DANGER,
                    )
                ) { (info, tone), mod ->
                    StatTile(info.first, info.second, info.third, accent = tone, modifier = mod)
                }
            }
            item {
                SectionLabel("Accounts Modules")
                val aPalette = listOf(
                    `in`.oshitech.erp.ui.theme.BrandColors.PortalAmber,
                    `in`.oshitech.erp.ui.theme.BrandColors.PortalBlue,
                    `in`.oshitech.erp.ui.theme.BrandColors.PortalEmerald
                )
                TwoColumnGrid(
                    items = listOf(
                        Triple("fees/structures", "Fee Structures", Icons.Filled.Layers),
                        Triple("fees/invoices", "Fee Invoices", Icons.Filled.ReceiptLong),
                        Triple("fees/payments", "Fee Payments", Icons.Filled.Payments),
                    ).mapIndexed { idx, item -> idx to item }
                ) { (idx, entry), mod ->
                    val (route, label, icon) = entry
                    QuickActionTile(icon, label, tintColor = aPalette[idx % aPalette.size], modifier = mod, onClick = { onNavigate(route) })
                }
            }
        }
    }
}

@Composable
fun FeeStructuresScreen(api: ApiClient, darkTheme: Boolean, onBack: () -> Unit) {
    val scope = rememberCoroutineScope()
    val state = rememberAsyncData { api.getAllPages("/api/v1/fee-structures/?page_size=100") }
    var name by remember { mutableStateOf("") }
    var classLevel by remember { mutableStateOf("") }
    var amount by remember { mutableStateOf("") }
    var dueDate by remember { mutableStateOf(FormatUtils.todayIso()) }
    var busy by remember { mutableStateOf(false) }
    var msg by remember { mutableStateOf<String?>(null) }
    var err by remember { mutableStateOf<String?>(null) }

    DataScreenScaffold("Fee Structures", "Create fee plans & generate invoices", onBack, darkTheme, state.loading, state.refreshing, state.error, state.reload) {
        OshitechCard {
            Text("Add Fee Structure", style = MaterialTheme.typography.titleMedium)
            Spacer(Modifier.height(8.dp))
            LabeledTextField("Name *", name, { name = it }, placeholder = "e.g. Q1 Tuition Fee")
            Spacer(Modifier.height(8.dp))
            LabeledTextField("Class Level (optional)", classLevel, { classLevel = it }, placeholder = "e.g. 10")
            Spacer(Modifier.height(8.dp))
            LabeledTextField("Amount (INR) *", amount, { amount = it })
            Spacer(Modifier.height(8.dp))
            LabeledTextField("Due Date (YYYY-MM-DD)", dueDate, { dueDate = it })
            msg?.let { Spacer(Modifier.height(6.dp)); SuccessBanner(it) }
            err?.let { Spacer(Modifier.height(6.dp)); ErrorBanner(it) }
            Spacer(Modifier.height(10.dp))
            PrimaryButton("Create Fee Structure", loading = busy, onClick = {
                val amt = amount.toDoubleOrNull()
                if (name.isBlank() || amt == null || amt <= 0) {
                    err = "Enter name and valid amount."
                    return@PrimaryButton
                }
                busy = true; msg = null; err = null
                scope.launch {
                    try {
                        api.postObject("/api/v1/fee-structures/", buildJsonObject {
                            put("name", name.trim())
                            put("class_level", classLevel.trim())
                            put("amount", amt)
                            put("due_date", dueDate.trim())
                        })
                        name = ""; amount = ""; msg = "Fee structure created."
                        state.reload()
                    } catch (e: Exception) {
                        err = e.message
                    } finally {
                        busy = false
                    }
                }
            })
        }

        SectionLabel("Existing Structures (${state.data?.size ?: 0})")
        state.data.orEmpty().forEach { s ->
            OshitechCard {
                Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
                    Text(s.str("name"), style = MaterialTheme.typography.titleSmall, modifier = Modifier.weight(1f))
                    StatusPill(FormatUtils.formatInr(s.str("amount")), StatusTone.INFO)
                }
                InfoRow("Class", s.str("class_level", "All"))
                InfoRow("Due Date", FormatUtils.shortDate(s.str("due_date")))
                InfoRow("Invoices Generated", s.int("invoice_count").toString())
                Spacer(Modifier.height(6.dp))
                OutlinedButton(
                    modifier = Modifier.fillMaxWidth(),
                    onClick = {
                        scope.launch {
                            runCatching {
                                api.postObject("/api/v1/fee-structures/${s.str("id")}/generate-invoices/", buildJsonObject {})
                            }.onSuccess { res ->
                                msg = "Generated ${res.int("created")} invoice(s)."
                                state.reload()
                            }.onFailure { err = it.message }
                        }
                    }
                ) { Text("Generate Invoices for Students") }
            }
        }
    }
}

@Composable
fun FeeInvoicesScreen(api: ApiClient, darkTheme: Boolean, onBack: () -> Unit) {
    var statusFilter by remember { mutableStateOf("") }
    var search by remember { mutableStateOf("") }
    val state = rememberAsyncData(statusFilter) {
        val qs = if (statusFilter.isNotBlank()) "&status_filter=${java.net.URLEncoder.encode(statusFilter, "UTF-8")}" else ""
        api.getAllPages("/api/v1/fee-invoices/?page_size=200$qs")
    }
    val list = state.data.orEmpty().filter {
        val q = search.trim().lowercase()
        q.isEmpty() || it.str("student_name").lowercase().contains(q) || it.str("invoice_no").lowercase().contains(q)
    }

    DataScreenScaffold("Fee Invoices", "${list.size} invoices", onBack, darkTheme, state.loading, state.refreshing, state.error, state.reload) {
        FilterChipRow(
            listOf("" to "All", "unpaid" to "Unpaid", "partial" to "Partial", "paid" to "Paid", "overdue" to "Overdue"),
            statusFilter,
            { statusFilter = it }
        )
        LabeledTextField("Search invoice", search, { search = it }, placeholder = "Student name or invoice no")
        if (list.isEmpty()) EmptyState("No matching invoices.")
        list.forEach { inv ->
            val st = inv.str("status")
            OshitechCard {
                Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
                    Text(inv.str("student_name"), style = MaterialTheme.typography.titleSmall, modifier = Modifier.weight(1f))
                    StatusPill(st, when (st) { "paid" -> StatusTone.SUCCESS; "overdue" -> StatusTone.DANGER; else -> StatusTone.WARNING })
                }
                Text("${inv.str("title")} · ${inv.str("invoice_no")}", style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                InfoRow("Total / Paid", "${FormatUtils.formatInr(inv.str("total"))} / ${FormatUtils.formatInr(inv.str("paid"))}")
                InfoRow("Balance Due", FormatUtils.formatInr(inv.str("balance")))
            }
        }
    }
}

@Composable
fun FeePaymentsScreen(api: ApiClient, darkTheme: Boolean, onBack: () -> Unit) {
    val context = androidx.compose.ui.platform.LocalContext.current
    val scope = rememberCoroutineScope()
    val state = rememberAsyncData {
        coroutineScope {
            val invoices = async { api.getAllPages("/api/v1/fee-invoices/?page_size=200") }
            val payments = async { api.getAllPages("/api/v1/fee-payments/?page_size=200") }
            invoices.await() to payments.await()
        }
    }
    var invoiceId by remember { mutableStateOf("") }
    var amount by remember { mutableStateOf("") }
    var mode by remember { mutableStateOf("cash") }
    var reference by remember { mutableStateOf("") }
    var busy by remember { mutableStateOf(false) }
    var msg by remember { mutableStateOf<String?>(null) }
    var err by remember { mutableStateOf<String?>(null) }

    DataScreenScaffold("Fee Payments", "Record payments & view receipts", onBack, darkTheme, state.loading, state.refreshing, state.error, state.reload) {
        val openInvoices = state.data?.first.orEmpty().filter { it.dbl("balance") > 0 }
        val payments = state.data?.second.orEmpty()

        OshitechCard {
            Text("Record Payment", style = MaterialTheme.typography.titleMedium)
            Spacer(Modifier.height(8.dp))
            if (openInvoices.isEmpty()) {
                Text("All invoices are fully paid.", style = MaterialTheme.typography.bodySmall)
            } else {
                FilterChipRow(openInvoices.take(25).map { it.str("id") to "${it.str("student_name")} (${FormatUtils.formatInr(it.str("balance"))})" }, invoiceId, { invoiceId = it })
                Spacer(Modifier.height(8.dp))
                FilterChipRow(listOf("cash" to "Cash", "upi" to "UPI", "card" to "Card", "bank" to "Bank", "cheque" to "Cheque"), mode, { mode = it })
                Spacer(Modifier.height(8.dp))
                LabeledTextField("Amount (INR) *", amount, { amount = it })
                Spacer(Modifier.height(8.dp))
                LabeledTextField("Reference / UTR (optional)", reference, { reference = it })
                msg?.let { Spacer(Modifier.height(6.dp)); SuccessBanner(it) }
                err?.let { Spacer(Modifier.height(6.dp)); ErrorBanner(it) }
                Spacer(Modifier.height(10.dp))
                PrimaryButton("Record Payment", loading = busy, onClick = {
                    val amt = amount.toDoubleOrNull()
                    if (invoiceId.isBlank() || amt == null || amt <= 0) {
                        err = "Select an invoice and enter valid amount."
                        return@PrimaryButton
                    }
                    busy = true; msg = null; err = null
                    scope.launch {
                        try {
                            val res = api.postObject("/api/v1/fee-payments/", buildJsonObject {
                                put("invoice", invoiceId)
                                put("amount", amt)
                                put("mode", mode)
                                put("reference", reference.trim())
                            })
                            amount = ""; reference = ""
                            msg = "Payment saved! Receipt: ${res.str("receipt_no")}"
                            state.reload()
                        } catch (e: Exception) {
                            err = e.message
                        } finally {
                            busy = false
                        }
                    }
                })
            }
        }

        SectionLabel("Recent Receipts (${payments.size})")
        payments.forEach { p ->
            OshitechCard {
                Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
                    Text(p.str("student_name"), style = MaterialTheme.typography.titleSmall, modifier = Modifier.weight(1f))
                    StatusPill(FormatUtils.formatInr(p.str("amount")), StatusTone.SUCCESS)
                }
                InfoRow("Receipt No", p.str("receipt_no"))
                InfoRow("Mode", p.str("mode").uppercase())
                InfoRow("Paid On", FormatUtils.shortDate(p.str("paid_on")))
                TextButton(onClick = {
                    val html = PrintHelper.feeReceiptHtml(
                        receiptNo = p.str("receipt_no"),
                        studentName = p.str("student_name"),
                        title = p.str("invoice_title", "School Fee"),
                        amount = FormatUtils.formatInr(p.str("amount")),
                        mode = p.str("mode").uppercase(),
                        paidOn = FormatUtils.shortDate(p.str("paid_on"))
                    )
                    PrintHelper.printHtml(context, "Receipt_${p.str("receipt_no")}", html)
                }) {
                    Icon(Icons.Filled.Print, contentDescription = null, modifier = Modifier.size(16.dp))
                    Spacer(Modifier.width(6.dp))
                    Text("Print / PDF Receipt")
                }
            }
        }
    }
}
