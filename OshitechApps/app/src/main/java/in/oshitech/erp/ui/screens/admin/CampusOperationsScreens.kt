package `in`.oshitech.erp.ui.screens.admin

import androidx.compose.foundation.layout.*
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.*
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import `in`.oshitech.erp.core.network.*
import `in`.oshitech.erp.core.util.FormatUtils
import `in`.oshitech.erp.ui.components.*
import kotlinx.coroutines.async
import kotlinx.coroutines.coroutineScope
import kotlinx.coroutines.launch
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.buildJsonObject
import kotlinx.serialization.json.put
import kotlinx.serialization.json.putJsonArray

/** Full interactive Promote Students wizard + batch history & undo. */
@Composable
fun PromoteStudentsFullScreen(api: ApiClient, darkTheme: Boolean, onBack: () -> Unit) {
    val scope = rememberCoroutineScope()
    val state = rememberAsyncData {
        coroutineScope {
            val batches = async { runCatching { api.getArray("/api/v1/students/promotions/").mapNotNull { it as? JsonObject } }.getOrDefault(emptyList()) }
            val years = async { api.getAllPages("/api/v1/academics/academic-years/?page_size=200") }
            val rooms = async { api.getAllPages("/api/v1/academics/classrooms/?page_size=200") }
            val students = async { api.getAllPages("/api/v1/students/?page_size=200") }
            listOf(batches.await(), years.await(), rooms.await(), students.await())
        }
    }

    var tab by remember { mutableStateOf("promote") }
    var fromLevel by remember { mutableStateOf("1") }
    var targetYearId by remember { mutableStateOf("") }
    var toRoomId by remember { mutableStateOf("") }
    var resetRoll by remember { mutableStateOf(true) }
    var renewCards by remember { mutableStateOf(true) }
    var decisions by remember { mutableStateOf<Map<String, String>>(emptyMap()) }
    var busy by remember { mutableStateOf(false) }
    var msg by remember { mutableStateOf<String?>(null) }
    var err by remember { mutableStateOf<String?>(null) }

    DataScreenScaffold("Promote Students", "Session promotion wizard & undo", onBack, darkTheme, state.loading, state.refreshing, state.error, state.reload) {
        val batches = state.data?.getOrNull(0).orEmpty()
        val years = state.data?.getOrNull(1).orEmpty()
        val rooms = state.data?.getOrNull(2).orEmpty()
        val allStudents = state.data?.getOrNull(3).orEmpty()
        val classStudents = allStudents.filter { it.bool("is_active", true) && it.str("class_level") == fromLevel }
        val targetRooms = rooms.filter { targetYearId.isBlank() || it.str("academic_year") == targetYearId }

        FilterChipRow(listOf("promote" to "New Promotion", "history" to "Batches (${batches.size})"), tab, { tab = it })
        msg?.let { SuccessBanner(it) }
        err?.let { ErrorBanner(it) }

        if (tab == "promote") {
            OshitechCard {
                Text("1. Current Class (1–12)", style = MaterialTheme.typography.labelMedium)
                Spacer(Modifier.height(4.dp))
                FilterChipRow((1..12).map { it.toString() to "Class $it" }, fromLevel, {
                    fromLevel = it; decisions = emptyMap()
                })
                Spacer(Modifier.height(8.dp))
                Text("2. Target Academic Year", style = MaterialTheme.typography.labelMedium)
                FilterChipRow(years.map { it.str("id") to it.str("name") }, targetYearId, { targetYearId = it; toRoomId = "" })
                Spacer(Modifier.height(8.dp))
                Text("3. Destination Classroom (Optional)", style = MaterialTheme.typography.labelMedium)
                FilterChipRow(listOf("" to "None") + targetRooms.map { it.str("id") to it.str("label").ifBlank { it.str("section") } }, toRoomId, { toRoomId = it })
                Spacer(Modifier.height(8.dp))
                Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween, verticalAlignment = Alignment.CenterVertically) {
                    Text("Reset roll numbers", style = MaterialTheme.typography.bodySmall)
                    Switch(checked = resetRoll, onCheckedChange = { resetRoll = it })
                }
                Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween, verticalAlignment = Alignment.CenterVertically) {
                    Text("Extend ID card validity", style = MaterialTheme.typography.bodySmall)
                    Switch(checked = renewCards, onCheckedChange = { renewCards = it })
                }
            }

            SectionLabel("Students in Class $fromLevel (${classStudents.size})")
            if (classStudents.isEmpty()) {
                EmptyState("No active students found in Class $fromLevel.")
            } else {
                Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    OutlinedButton(onClick = {
                        val defaultAction = if (fromLevel == "12") "pass_out" else "promote"
                        decisions = classStudents.associate { it.str("id") to defaultAction }
                    }) { Text(if (fromLevel == "12") "Mark All Passed Out" else "Promote All") }
                    TextButton(onClick = { decisions = emptyMap() }) { Text("Clear") }
                }

                classStudents.forEach { st ->
                    val sid = st.str("id")
                    val u = st.obj("user")
                    val currentAct = decisions[sid] ?: if (fromLevel == "12") "pass_out" else "promote"
                    OshitechCard {
                        Text("${u?.str("first_name")} ${u?.str("last_name")}".trim(), style = MaterialTheme.typography.titleSmall)
                        Text("Adm ${st.str("admission_no")} · Roll ${st.str("roll_no", "—")}", style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                        Spacer(Modifier.height(6.dp))
                        val opts = if (fromLevel == "12") listOf("detain" to "Detain", "pass_out" to "Pass Out")
                        else listOf("promote" to "Promote", "detain" to "Detain", "pass_out" to "Pass Out")
                        FilterChipRow(opts, currentAct, { decisions = decisions + (sid to it) })
                    }
                }

                PrimaryButton("Execute Promotion (${classStudents.size} students)", loading = busy, onClick = {
                    if (targetYearId.isBlank()) {
                        err = "Select the target academic year first."
                        return@PrimaryButton
                    }
                    busy = true; msg = null; err = null
                    scope.launch {
                        try {
                            val defaultAct = if (fromLevel == "12") "pass_out" else "promote"
                            val res = api.postObject("/api/v1/students/promote/", buildJsonObject {
                                put("from_class_level", fromLevel)
                                put("target_year", targetYearId)
                                if (toRoomId.isNotBlank()) put("to_classroom", toRoomId)
                                put("reset_roll_no", resetRoll)
                                put("renew_id_cards", renewCards)
                                putJsonArray("decisions") {
                                    classStudents.forEach { st ->
                                        val sid = st.str("id")
                                        add(buildJsonObject {
                                            put("student", sid)
                                            put("action", decisions[sid] ?: defaultAct)
                                        })
                                    }
                                }
                            })
                            msg = res.str("detail").ifBlank { "Promoted ${res.int("promoted")}, detained ${res.int("detained")}, passed out ${res.int("passed_out")}." }
                            decisions = emptyMap()
                            state.reload()
                        } catch (e: Exception) {
                            err = e.message
                        } finally {
                            busy = false
                        }
                    }
                })
            }
        } else {
            if (batches.isEmpty()) EmptyState("No promotion batches yet.")
            batches.forEach { b ->
                val undone = b.bool("undone")
                OshitechCard {
                    Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
                        Text("Class ${b.str("from_class_level")} → ${b.str("year")}", style = MaterialTheme.typography.titleSmall)
                        StatusPill(if (undone) "Undone" else "Completed", if (undone) StatusTone.WARNING else StatusTone.SUCCESS)
                    }
                    InfoRow("Promoted / Detained / Out", "${b.int("promoted")} / ${b.int("detained")} / ${b.int("passed_out")}")
                    InfoRow("By / At", "${b.str("by")} · ${FormatUtils.shortDate(b.str("at"))}")
                    if (!undone) {
                        TextButton(onClick = {
                            scope.launch {
                                runCatching { api.postObject("/api/v1/students/undo-promotion/", buildJsonObject { put("batch", b.str("batch")) }) }
                                    .onSuccess { msg = "Batch undone (${it.int("restored")} restored)."; state.reload() }
                                    .onFailure { err = it.message }
                            }
                        }) { Text("Undo Promotion", color = MaterialTheme.colorScheme.error) }
                    }
                }
            }
        }
    }
}

/** Full Transport Management: Vehicles, Routes, Stops & Student Assignments. */
@Composable
fun TransportManagementScreen(api: ApiClient, darkTheme: Boolean, onBack: () -> Unit) {
    val scope = rememberCoroutineScope()
    val state = rememberAsyncData {
        coroutineScope {
            val vehicles = async { api.getAllPages("/api/v1/transport-vehicles/?page_size=100") }
            val routes = async { api.getAllPages("/api/v1/transport-routes/?page_size=100") }
            val stops = async { api.getAllPages("/api/v1/transport-stops/?page_size=100") }
            val assigns = async { api.getAllPages("/api/v1/transport-assignments/?page_size=100") }
            listOf(vehicles.await(), routes.await(), stops.await(), assigns.await())
        }
    }
    var tab by remember { mutableStateOf("routes") }
    var msg by remember { mutableStateOf<String?>(null) }
    var err by remember { mutableStateOf<String?>(null) }

    DataScreenScaffold("Transport", "Vehicles, routes, stops & assignments", onBack, darkTheme, state.loading, state.refreshing, state.error, state.reload) {
        val vehicles = state.data?.getOrNull(0).orEmpty()
        val routes = state.data?.getOrNull(1).orEmpty()
        val stops = state.data?.getOrNull(2).orEmpty()
        val assigns = state.data?.getOrNull(3).orEmpty()

        FilterChipRow(
            listOf("routes" to "Routes (${routes.size})", "vehicles" to "Vehicles (${vehicles.size})", "stops" to "Stops (${stops.size})", "assigns" to "Assigned (${assigns.size})"),
            tab, { tab = it }
        )
        msg?.let { SuccessBanner(it) }
        err?.let { ErrorBanner(it) }

        when (tab) {
            "vehicles" -> {
                var regNo by remember { mutableStateOf("") }
                var driver by remember { mutableStateOf("") }
                var phone by remember { mutableStateOf("") }
                var capacity by remember { mutableStateOf("40") }
                OshitechCard {
                    Text("Add Vehicle", style = MaterialTheme.typography.titleMedium)
                    Spacer(Modifier.height(6.dp))
                    LabeledTextField("Registration Number *", regNo, { regNo = it.uppercase() })
                    Spacer(Modifier.height(6.dp))
                    LabeledTextField("Driver Name", driver, { driver = it })
                    Spacer(Modifier.height(6.dp))
                    LabeledTextField("Driver Phone", phone, { phone = it })
                    Spacer(Modifier.height(6.dp))
                    LabeledTextField("Capacity", capacity, { capacity = it })
                    Spacer(Modifier.height(8.dp))
                    PrimaryButton("Save Vehicle", onClick = {
                        scope.launch {
                            runCatching {
                                api.postObject("/api/v1/transport-vehicles/", buildJsonObject {
                                    put("registration_number", regNo.trim())
                                    put("driver_name", driver.trim())
                                    put("driver_phone", phone.trim())
                                    put("capacity", capacity.toIntOrNull() ?: 40)
                                })
                            }.onSuccess { regNo = ""; driver = ""; phone = ""; msg = "Vehicle added."; state.reload() }
                                .onFailure { err = it.message }
                        }
                    })
                }
                vehicles.forEach { v ->
                    OshitechCard {
                        Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
                            Text(v.str("registration_number"), style = MaterialTheme.typography.titleSmall)
                            StatusPill("${v.int("capacity")} seats")
                        }
                        InfoRow("Driver", "${v.str("driver_name")} (${v.str("driver_phone")})")
                    }
                }
            }
            "routes" -> {
                var name by remember { mutableStateOf("") }
                var vehId by remember { mutableStateOf("") }
                var morning by remember { mutableStateOf("07:30") }
                var evening by remember { mutableStateOf("14:30") }
                OshitechCard {
                    Text("Add Route", style = MaterialTheme.typography.titleMedium)
                    Spacer(Modifier.height(6.dp))
                    LabeledTextField("Route Name *", name, { name = it })
                    if (vehicles.isNotEmpty()) {
                        Spacer(Modifier.height(6.dp))
                        FilterChipRow(listOf("" to "No Vehicle") + vehicles.map { it.str("id") to it.str("registration_number") }, vehId, { vehId = it })
                    }
                    Spacer(Modifier.height(6.dp))
                    Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                        Box(Modifier.weight(1f)) { LabeledTextField("Morning", morning, { morning = it }) }
                        Box(Modifier.weight(1f)) { LabeledTextField("Evening", evening, { evening = it }) }
                    }
                    Spacer(Modifier.height(8.dp))
                    PrimaryButton("Save Route", onClick = {
                        scope.launch {
                            runCatching {
                                api.postObject("/api/v1/transport-routes/", buildJsonObject {
                                    put("name", name.trim())
                                    if (vehId.isNotBlank()) put("vehicle", vehId)
                                    if (morning.isNotBlank()) put("morning_departure", morning.trim())
                                    if (evening.isNotBlank()) put("evening_departure", evening.trim())
                                })
                            }.onSuccess { name = ""; msg = "Route added."; state.reload() }
                                .onFailure { err = it.message }
                        }
                    })
                }
                routes.forEach { r ->
                    OshitechCard {
                        Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
                            Text(r.str("name"), style = MaterialTheme.typography.titleSmall)
                            StatusPill(if (r.bool("is_active", true)) "Active" else "Inactive", if (r.bool("is_active", true)) StatusTone.SUCCESS else StatusTone.WARNING)
                        }
                        InfoRow("Morning / Evening", "${r.str("morning_departure").take(5)} / ${r.str("evening_departure").take(5)}")
                    }
                }
            }
            "stops" -> {
                var routeId by remember { mutableStateOf("") }
                var stopName by remember { mutableStateOf("") }
                var seq by remember { mutableStateOf("1") }
                var pickup by remember { mutableStateOf("07:45") }
                OshitechCard {
                    Text("Add Stop", style = MaterialTheme.typography.titleMedium)
                    Spacer(Modifier.height(6.dp))
                    FilterChipRow(routes.map { it.str("id") to it.str("name") }, routeId, { routeId = it })
                    Spacer(Modifier.height(6.dp))
                    LabeledTextField("Stop Name *", stopName, { stopName = it })
                    Spacer(Modifier.height(6.dp))
                    Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                        Box(Modifier.weight(1f)) { LabeledTextField("Sequence", seq, { seq = it }) }
                        Box(Modifier.weight(1f)) { LabeledTextField("Pickup (HH:MM)", pickup, { pickup = it }) }
                    }
                    Spacer(Modifier.height(8.dp))
                    PrimaryButton("Save Stop", onClick = {
                        scope.launch {
                            runCatching {
                                api.postObject("/api/v1/transport-stops/", buildJsonObject {
                                    put("route", routeId)
                                    put("name", stopName.trim())
                                    put("sequence", seq.toIntOrNull() ?: 1)
                                    if (pickup.isNotBlank()) put("pickup_time", pickup.trim())
                                })
                            }.onSuccess { stopName = ""; msg = "Stop added."; state.reload() }
                                .onFailure { err = it.message }
                        }
                    })
                }
                stops.forEach { s ->
                    OshitechCard {
                        Text("#${s.int("sequence")} · ${s.str("name")}", style = MaterialTheme.typography.titleSmall)
                        InfoRow("Pickup", s.str("pickup_time").take(5))
                    }
                }
            }
            "assigns" -> {
                var studentId by remember { mutableStateOf("") }
                var routeId by remember { mutableStateOf("") }
                var stopId by remember { mutableStateOf("") }
                var studentsList by remember { mutableStateOf<List<JsonObject>>(emptyList()) }
                LaunchedEffect(Unit) {
                    studentsList = runCatching { api.getAllPages("/api/v1/students/?page_size=200") }.getOrDefault(emptyList())
                }
                val routeStops = stops.filter { routeId.isBlank() || it.str("route") == routeId }
                OshitechCard {
                    Text("Assign Student to Route", style = MaterialTheme.typography.titleMedium)
                    Spacer(Modifier.height(6.dp))
                    FilterChipRow(studentsList.take(30).map { it.str("id") to "${it.obj("user")?.str("first_name")} (${it.str("admission_no")})" }, studentId, { studentId = it })
                    Spacer(Modifier.height(6.dp))
                    FilterChipRow(routes.map { it.str("id") to it.str("name") }, routeId, { routeId = it; stopId = "" })
                    Spacer(Modifier.height(6.dp))
                    FilterChipRow(routeStops.map { it.str("id") to it.str("name") }, stopId, { stopId = it })
                    Spacer(Modifier.height(8.dp))
                    PrimaryButton("Assign Transport", onClick = {
                        if (studentId.isBlank() || routeId.isBlank() || stopId.isBlank()) {
                            err = "Select student, route, and stop."
                            return@PrimaryButton
                        }
                        scope.launch {
                            runCatching {
                                api.postObject("/api/v1/transport-assignments/", buildJsonObject {
                                    put("student", studentId); put("route", routeId); put("stop", stopId)
                                    put("active_from", FormatUtils.todayIso())
                                })
                            }.onSuccess { msg = "Student assigned to transport."; state.reload() }
                                .onFailure { err = it.message }
                        }
                    })
                }
                if (assigns.isEmpty()) EmptyState("No student transport assignments yet.")
                assigns.forEach { a ->
                    OshitechCard {
                        InfoRow("Active From", FormatUtils.shortDate(a.str("active_from")))
                        InfoRow("Status", if (a.bool("is_active", true)) "Active" else "Inactive")
                        InfoRow("Student ID", a.str("student").take(8))
                    }
                }
            }
        }
    }
}

/** Full Inventory Management: Items (with low-stock alerts) & Stock Transactions. */
@Composable
fun InventoryManagementScreen(api: ApiClient, darkTheme: Boolean, onBack: () -> Unit) {
    val scope = rememberCoroutineScope()
    val state = rememberAsyncData {
        coroutineScope {
            val items = async { api.getAllPages("/api/v1/inventory-items/?page_size=200") }
            val txns = async { api.getAllPages("/api/v1/inventory-transactions/?page_size=100") }
            items.await() to txns.await()
        }
    }
    var tab by remember { mutableStateOf("items") }
    var msg by remember { mutableStateOf<String?>(null) }
    var err by remember { mutableStateOf<String?>(null) }

    DataScreenScaffold("Inventory", "Stock items, alerts & transactions", onBack, darkTheme, state.loading, state.refreshing, state.error, state.reload) {
        val items = state.data?.first.orEmpty()
        val txns = state.data?.second.orEmpty()
        FilterChipRow(listOf("items" to "Items (${items.size})", "txns" to "Transactions (${txns.size})"), tab, { tab = it })
        msg?.let { SuccessBanner(it) }
        err?.let { ErrorBanner(it) }

        if (tab == "items") {
            var name by remember { mutableStateOf("") }
            var category by remember { mutableStateOf("") }
            var qty by remember { mutableStateOf("0") }
            var minQty by remember { mutableStateOf("5") }
            var unit by remember { mutableStateOf("unit") }
            OshitechCard {
                Text("Add Stock Item", style = MaterialTheme.typography.titleMedium)
                Spacer(Modifier.height(6.dp))
                LabeledTextField("Item Name *", name, { name = it })
                Spacer(Modifier.height(6.dp))
                LabeledTextField("Category", category, { category = it })
                Spacer(Modifier.height(6.dp))
                Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    Box(Modifier.weight(1f)) { LabeledTextField("Qty", qty, { qty = it }) }
                    Box(Modifier.weight(1f)) { LabeledTextField("Min Qty", minQty, { minQty = it }) }
                    Box(Modifier.weight(1f)) { LabeledTextField("Unit", unit, { unit = it }) }
                }
                Spacer(Modifier.height(8.dp))
                PrimaryButton("Add Item", onClick = {
                    scope.launch {
                        runCatching {
                            api.postObject("/api/v1/inventory-items/", buildJsonObject {
                                put("name", name.trim())
                                put("category", category.trim())
                                put("quantity", qty.toIntOrNull() ?: 0)
                                put("minimum_quantity", minQty.toIntOrNull() ?: 0)
                                put("unit", unit.trim().ifBlank { "unit" })
                            })
                        }.onSuccess { name = ""; msg = "Item added."; state.reload() }
                            .onFailure { err = it.message }
                    }
                })
            }
            items.forEach { itObj ->
                val low = itObj.bool("low_stock") || itObj.int("quantity") <= itObj.int("minimum_quantity")
                OshitechCard {
                    Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
                        Text(itObj.str("name"), style = MaterialTheme.typography.titleSmall, modifier = Modifier.weight(1f))
                        StatusPill("${itObj.int("quantity")} ${itObj.str("unit")}", if (low) StatusTone.DANGER else StatusTone.SUCCESS)
                    }
                    Text("${itObj.str("category")} · Min: ${itObj.int("minimum_quantity")}", style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                }
            }
        } else {
            var itemId by remember { mutableStateOf("") }
            var kind by remember { mutableStateOf("in") }
            var qty by remember { mutableStateOf("1") }
            var note by remember { mutableStateOf("") }
            OshitechCard {
                Text("Record Stock Movement", style = MaterialTheme.typography.titleMedium)
                Spacer(Modifier.height(6.dp))
                FilterChipRow(items.map { it.str("id") to it.str("name") }, itemId, { itemId = it })
                Spacer(Modifier.height(6.dp))
                FilterChipRow(listOf("in" to "Stock In", "out" to "Stock Out"), kind, { kind = it })
                Spacer(Modifier.height(6.dp))
                LabeledTextField("Quantity", qty, { qty = it })
                Spacer(Modifier.height(6.dp))
                LabeledTextField("Note", note, { note = it })
                Spacer(Modifier.height(8.dp))
                PrimaryButton("Record Transaction", onClick = {
                    scope.launch {
                        runCatching {
                            api.postObject("/api/v1/inventory-transactions/", buildJsonObject {
                                put("item", itemId); put("kind", kind)
                                put("quantity", qty.toIntOrNull() ?: 1)
                                put("note", note.trim())
                            })
                        }.onSuccess { note = ""; msg = "Transaction recorded."; state.reload() }
                            .onFailure { err = it.message }
                    }
                })
            }
            txns.forEach { tx ->
                OshitechCard {
                    Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
                        Text(tx.str("note").ifBlank { "Stock movement" }, style = MaterialTheme.typography.titleSmall)
                        StatusPill("${tx.str("kind").uppercase()} ${tx.int("quantity")}", if (tx.str("kind") == "in") StatusTone.SUCCESS else StatusTone.WARNING)
                    }
                    Text(FormatUtils.shortDate(tx.str("recorded_at")), style = MaterialTheme.typography.bodySmall)
                }
            }
        }
    }
}

/** Full Payroll Management: Runs (create + process), Salary Structures & Payslips. */
@Composable
fun PayrollManagementScreen(api: ApiClient, darkTheme: Boolean, onBack: () -> Unit) {
    val scope = rememberCoroutineScope()
    val state = rememberAsyncData {
        coroutineScope {
            val runs = async { api.getAllPages("/api/v1/payroll-runs/?page_size=50") }
            val structures = async { api.getAllPages("/api/v1/salary-structures/?page_size=100") }
            val slips = async { api.getAllPages("/api/v1/payslips/?page_size=100") }
            Triple(runs.await(), structures.await(), slips.await())
        }
    }
    var tab by remember { mutableStateOf("runs") }
    var month by remember { mutableStateOf("${FormatUtils.todayIso().take(7)}-01") }
    var msg by remember { mutableStateOf<String?>(null) }
    var err by remember { mutableStateOf<String?>(null) }

    DataScreenScaffold("Payroll", "Runs, salary structures & payslips", onBack, darkTheme, state.loading, state.refreshing, state.error, state.reload) {
        val runs = state.data?.first.orEmpty()
        val structures = state.data?.second.orEmpty()
        val slips = state.data?.third.orEmpty()

        FilterChipRow(
            listOf("runs" to "Runs (${runs.size})", "structures" to "Structures (${structures.size})", "slips" to "Payslips (${slips.size})"),
            tab, { tab = it }
        )
        msg?.let { SuccessBanner(it) }
        err?.let { ErrorBanner(it) }

        when (tab) {
            "runs" -> {
                OshitechCard {
                    LabeledTextField("Payroll Month (YYYY-MM-01)", month, { month = it })
                    Spacer(Modifier.height(8.dp))
                    PrimaryButton("Create Payroll Run", onClick = {
                        scope.launch {
                            runCatching { api.postObject("/api/v1/payroll-runs/", buildJsonObject { put("month", month.trim()) }) }
                                .onSuccess { msg = "Payroll run created."; state.reload() }
                                .onFailure { err = it.message }
                        }
                    })
                }
                runs.forEach { r ->
                    val processed = r.str("status") == "processed"
                    OshitechCard {
                        Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
                            Text(FormatUtils.shortDate(r.str("month")), style = MaterialTheme.typography.titleSmall)
                            StatusPill(r.str("status"), if (processed) StatusTone.SUCCESS else StatusTone.WARNING)
                        }
                        if (!processed) {
                            Spacer(Modifier.height(6.dp))
                            OutlinedButton(onClick = {
                                scope.launch {
                                    runCatching { api.postObject("/api/v1/payroll-runs/${r.str("id")}/process/", buildJsonObject {}) }
                                        .onSuccess { msg = "Payroll processed!"; state.reload() }
                                        .onFailure { err = it.message }
                                }
                            }) { Text("Process Payroll") }
                        }
                    }
                }
            }
            "structures" -> {
                var empId by remember { mutableStateOf("") }
                var basic by remember { mutableStateOf("") }
                var allowances by remember { mutableStateOf("0") }
                var deductions by remember { mutableStateOf("0") }
                var teachersList by remember { mutableStateOf<List<JsonObject>>(emptyList()) }
                LaunchedEffect(Unit) {
                    teachersList = runCatching { api.getAllPages("/api/v1/teachers/?page_size=200") }.getOrDefault(emptyList())
                }
                OshitechCard {
                    Text("Add Salary Structure", style = MaterialTheme.typography.titleMedium)
                    Spacer(Modifier.height(6.dp))
                    FilterChipRow(teachersList.map { it.str("id") to "${it.obj("user")?.str("first_name")} (${it.str("employee_id")})" }, empId, { empId = it })
                    Spacer(Modifier.height(6.dp))
                    LabeledTextField("Monthly Basic (INR) *", basic, { basic = it })
                    Spacer(Modifier.height(6.dp))
                    Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                        Box(Modifier.weight(1f)) { LabeledTextField("Allowances", allowances, { allowances = it }) }
                        Box(Modifier.weight(1f)) { LabeledTextField("Deductions", deductions, { deductions = it }) }
                    }
                    Spacer(Modifier.height(8.dp))
                    PrimaryButton("Save Salary Structure", onClick = {
                        if (empId.isBlank() || basic.isBlank()) {
                            err = "Select employee and enter basic salary."
                            return@PrimaryButton
                        }
                        scope.launch {
                            runCatching {
                                api.postObject("/api/v1/salary-structures/", buildJsonObject {
                                    put("employee", empId)
                                    put("monthly_basic", basic.toDoubleOrNull() ?: 0.0)
                                    put("allowances", allowances.toDoubleOrNull() ?: 0.0)
                                    put("deductions", deductions.toDoubleOrNull() ?: 0.0)
                                    put("effective_from", FormatUtils.todayIso())
                                })
                            }.onSuccess { basic = ""; msg = "Salary structure saved."; state.reload() }
                                .onFailure { err = it.message }
                        }
                    })
                }
                if (structures.isEmpty()) EmptyState("No salary structures configured.")
                structures.forEach { s ->
                    OshitechCard {
                        InfoRow("Basic", FormatUtils.formatInr(s.str("monthly_basic")))
                        InfoRow("Allowances", FormatUtils.formatInr(s.str("allowances")))
                        InfoRow("Deductions", FormatUtils.formatInr(s.str("deductions")))
                        InfoRow("Effective From", FormatUtils.shortDate(s.str("effective_from")))
                    }
                }
            }
            "slips" -> {
                if (slips.isEmpty()) EmptyState("No payslips generated yet.")
                slips.forEach { p ->
                    OshitechCard {
                        InfoRow("Net Pay", FormatUtils.formatInr(p.str("net_pay")))
                        InfoRow("Gross / Deductions", "${FormatUtils.formatInr(p.str("gross_pay"))} / ${FormatUtils.formatInr(p.str("deductions"))}")
                        InfoRow("Status", p.str("status"))
                    }
                }
            }
        }
    }
}
