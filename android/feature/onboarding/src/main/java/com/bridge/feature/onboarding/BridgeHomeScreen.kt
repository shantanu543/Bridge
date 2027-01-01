package com.bridge.feature.onboarding

import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ColumnScope
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.horizontalScroll
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.KeyboardActions
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.AssistChip
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.Button
import androidx.compose.material3.Card
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.CardDefaults
import androidx.compose.material3.FilterChip
import androidx.compose.material3.FilterChipDefaults
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.OutlinedTextFieldDefaults
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.NavigationBar
import androidx.compose.material3.NavigationBarItem
import androidx.compose.material3.NavigationBarItemDefaults
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.material3.Icon
import androidx.compose.material3.Badge
import androidx.compose.material3.BadgedBox
import androidx.compose.material3.DropdownMenu
import androidx.compose.material3.DropdownMenuItem
import androidx.activity.compose.BackHandler
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.runtime.SideEffect
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.text.input.ImeAction
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.platform.LocalView
import android.app.Activity
import android.view.View
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.outlined.Search
import androidx.compose.material.icons.outlined.Groups
import androidx.compose.material.icons.outlined.Layers
import androidx.compose.material.icons.outlined.Forum
import androidx.compose.material.icons.outlined.PersonOutline
import androidx.compose.material.icons.outlined.PeopleAlt
import androidx.compose.material.icons.outlined.NotificationsNone
import androidx.compose.material.icons.outlined.MoreVert
import androidx.compose.material.icons.outlined.WorkOutline
import androidx.compose.material.icons.outlined.ArrowForward
import androidx.compose.material.icons.outlined.Add
import androidx.compose.material.icons.outlined.Check
import com.bridge.core.designsystem.BridgePalette
import com.bridge.core.designsystem.BridgeLogoMark

private val destinations = listOf("Discover", "Cohorts", "Pods", "Chat", "Profile")

@Composable
fun BridgeHomeScreen(
    viewModel: CommunityViewModel,
    isLocalDemo: Boolean = false,
    onPassport: () -> Unit,
    onSignOut: () -> Unit,
) {
    val lifecycleOwner = androidx.lifecycle.compose.LocalLifecycleOwner.current
    androidx.compose.runtime.DisposableEffect(lifecycleOwner) {
        val observer = androidx.lifecycle.LifecycleEventObserver { _, event ->
            if (event == androidx.lifecycle.Lifecycle.Event.ON_START) viewModel.startChatLive()
            if (event == androidx.lifecycle.Lifecycle.Event.ON_STOP) viewModel.stopChatLive()
        }
        lifecycleOwner.lifecycle.addObserver(observer)
        if (lifecycleOwner.lifecycle.currentState.isAtLeast(androidx.lifecycle.Lifecycle.State.STARTED)) viewModel.startChatLive()
        onDispose { lifecycleOwner.lifecycle.removeObserver(observer); viewModel.stopChatLive() }
    }
    val systemView = LocalView.current
    SideEffect {
        (systemView.context as? Activity)?.window?.let { window ->
            window.statusBarColor = android.graphics.Color.rgb(246, 247, 252)
            window.navigationBarColor = android.graphics.Color.rgb(255, 255, 255)
            window.decorView.systemUiVisibility = View.SYSTEM_UI_FLAG_LIGHT_STATUS_BAR or View.SYSTEM_UI_FLAG_LIGHT_NAVIGATION_BAR
        }
    }
    val state by viewModel.state.collectAsState()
    ContentReportDialog(state, viewModel)
    ReviewEvidenceDialog(state, viewModel)
    val openNotifications = (androidx.compose.ui.platform.LocalContext.current as? Activity)?.intent?.getBooleanExtra("open_notifications", false) == true
    var selected by remember { mutableIntStateOf(if (openNotifications) 6 else 0) }
    LaunchedEffect(openNotifications) { if (openNotifications) viewModel.loadNotifications() }
    val overlayOpen = state.selectedConversation != null || state.selectedPod != null || state.selectedCohort != null || selected >= 5
    BackHandler(enabled = overlayOpen) {
        when {
            state.selectedConversation != null -> viewModel.closeConversation()
            state.selectedPod != null -> viewModel.closePod()
            state.selectedCohort != null -> viewModel.closeCohort()
            selected >= 5 -> selected = 0
        }
    }
    LaunchedEffect(Unit) { viewModel.load() }

    Scaffold(
        containerColor = BridgePalette.paper,
        bottomBar = {
            Column {
            HorizontalDivider(color = BridgePalette.line, thickness = 1.dp)
            NavigationBar(containerColor = BridgePalette.white, tonalElevation = 0.dp) {
                destinations.forEachIndexed { index, label ->
                    NavigationBarItem(
                        selected = selected == index,
                        onClick = { selected = index; if (index == 4) viewModel.refreshConnections() },
                        icon = { Icon(listOf(Icons.Outlined.Search, Icons.Outlined.Groups, Icons.Outlined.Layers, Icons.Outlined.Forum, Icons.Outlined.PersonOutline)[index], contentDescription = null) },
                        label = { Text(label, style = MaterialTheme.typography.labelSmall, maxLines = 1, fontWeight = if (selected == index) FontWeight.SemiBold else FontWeight.Medium) },
                        colors = NavigationBarItemDefaults.colors(
                            selectedIconColor = BridgePalette.violet,
                            selectedTextColor = BridgePalette.violet,
                            indicatorColor = BridgePalette.lavender,
                            unselectedIconColor = BridgePalette.muted,
                            unselectedTextColor = BridgePalette.muted,
                        ),
                    )
                }
            }
            }
        },
    ) { padding ->
        Column(Modifier.fillMaxSize().padding(padding).padding(horizontal = 20.dp, vertical = 10.dp)) {
            Row(Modifier.fillMaxWidth().height(46.dp), verticalAlignment = androidx.compose.ui.Alignment.CenterVertically) {
                BridgeLogoMark(Modifier.size(width = 36.dp, height = 30.dp))
                Spacer(Modifier.width(8.dp))
                Column(Modifier.weight(1f)) {
                    Text("Bridge", style = MaterialTheme.typography.titleLarge, fontWeight = FontWeight.Bold, color = BridgePalette.navy)
                }
                if (state.reviewer) TextButton(onClick = { selected = 7; viewModel.loadReviewReports() }) { Text("Review") }
                IconButton(onClick = { selected = 5; viewModel.refreshConnections() }) {
                    Icon(Icons.Outlined.PeopleAlt, contentDescription = "Connections", tint = MaterialTheme.colorScheme.primary)
                }
                IconButton(onClick = { selected = 6; viewModel.loadNotifications() }) {
                    BadgedBox(badge = { if (state.notifications.any { it.readAt == null }) Badge(containerColor = BridgePalette.violetBright) }) {
                        Icon(Icons.Outlined.NotificationsNone, contentDescription = "Notifications", tint = MaterialTheme.colorScheme.primary)
                    }
                }
            }
            if (isLocalDemo) {
                Surface(shape = MaterialTheme.shapes.small, color = BridgePalette.lavender, modifier = Modifier.padding(top = 4.dp)) {
                    Text("LOCAL DEMO  ·  Synthetic data", modifier = Modifier.padding(horizontal = 10.dp, vertical = 4.dp), color = BridgePalette.violet, style = MaterialTheme.typography.labelSmall)
                }
            }
            Spacer(Modifier.height(12.dp))
            state.error?.let { Text(it, color = MaterialTheme.colorScheme.error) }
            state.notice?.let { Text(it, color = MaterialTheme.colorScheme.primary) }
            when {
                state.loading -> CircularProgressIndicator()
                selected == 0 -> DiscoverContent(state, viewModel)
                selected == 1 -> CohortsContent(state, viewModel)
                selected == 2 -> PodsContent(state, viewModel)
                selected == 3 -> ChatContent(state, viewModel)
                selected == 4 -> ProfileContent(state, viewModel, onPassport, onSignOut)
                selected == 5 -> ConnectionsContent(state, viewModel)
                selected == 6 -> NotificationsContent(state, viewModel)
                selected == 7 -> ReviewerContent(state, viewModel)
                else -> DiscoverContent(state, viewModel)
            }
        }
    }
}

@Composable
private fun ColumnScope.DiscoverContent(state: CommunityState, viewModel: CommunityViewModel) {
    var skill by rememberSaveable { mutableStateOf("") }
    var location by rememberSaveable { mutableStateOf("") }
    var filtersOpen by rememberSaveable { mutableStateOf(false) }
    var safetyTarget by remember { mutableStateOf<com.bridge.core.network.MemberCardDto?>(null) }
    var safetyAction by remember { mutableStateOf("") }
    var reportReason by rememberSaveable { mutableStateOf("OTHER") }
    var reportDetails by rememberSaveable { mutableStateOf("") }
    safetyTarget?.let { target ->
        AlertDialog(onDismissRequest = { safetyTarget = null },
            title = { Text(if (safetyAction == "block") "Block this member?" else "Report this profile") },
            text = {
                Column {
                    if (safetyAction == "block") Text("This will prevent direct contact and hide your profiles from each other.")
                    else {
                        Row(Modifier.horizontalScroll(rememberScrollState())) {
                            listOf("SPAM", "HARASSMENT", "IMPERSONATION", "INAPPROPRIATE", "OTHER").forEach { reason ->
                                FilterChip(selected = reportReason == reason, onClick = { reportReason = reason }, label = { Text(reason.lowercase().replaceFirstChar { it.uppercase() }) })
                            }
                        }
                        OutlinedTextField(reportDetails, { if (it.length <= 2000) reportDetails = it }, label = { Text("Details (optional)") })
                    }
                }
            },
            confirmButton = { TextButton(enabled = !state.saving, onClick = {
                if (safetyAction == "block") viewModel.block(target)
                else viewModel.report(target, reportReason, reportDetails.ifBlank { null })
                safetyTarget = null
            }) { Text(if (safetyAction == "block") "Block" else "Submit report") } },
            dismissButton = { TextButton(onClick = { safetyTarget = null }) { Text("Cancel") } })
    }
    state.profileTarget?.let { target ->
        AlertDialog(onDismissRequest = viewModel::closeMemberProfile,
            title = { Text(state.memberProfile?.fullName ?: target.fullName) },
            text = {
                Column(Modifier.heightIn(max = 480.dp).verticalScroll(rememberScrollState()), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                    val profile = state.memberProfile
                    if (profile == null && state.error == null) CircularProgressIndicator()
                    state.error?.let { Text(it, color = MaterialTheme.colorScheme.error) }
                    if (profile != null) {
                        profile.headline?.let { Text(it, style = MaterialTheme.typography.titleMedium) }
                        profile.summary?.let { Text(it) }
                        listOfNotNull(profile.currentRole, profile.currentCompany, profile.location).forEach { Text(it) }
                        if (profile.skills.isNotEmpty()) Text("Skills: " + profile.skills.joinToString(", "))
                        if (profile.intents.isNotEmpty()) Text("Intents: " + profile.intents.joinToString(", "))
                        profile.workHistory.forEach { Text(it.role + " · " + it.company); it.description?.let { text -> Text(text) } }
                        profile.education.forEach { Text(listOfNotNull(it.institution, it.qualification).joinToString(" · ")) }
                        profile.projects.forEach { Text(it.values.joinToString(" · ")) }
                        profile.achievements.forEach { Text(it.values.joinToString(" · ")) }
                        profile.portfolioLinks.forEach { Text(it.label + " · " + it.url) }
                        Text("Only fields this member has shared with you are shown.", style = MaterialTheme.typography.bodySmall)
                    }
                }
            },
            confirmButton = { TextButton(onClick = viewModel::closeMemberProfile) { Text("Close") } },
            dismissButton = { if (state.error != null) TextButton(onClick = { viewModel.viewMember(target) }) { Text("Retry") } })
    }
    var query by rememberSaveable { mutableStateOf("") }
    var topic by rememberSaveable { mutableStateOf("For you") }
    val topics = listOf("For you", "System design", "Job switch")
    FeatureHeader("Discover", "Find the right people for what matters now.")
    Text("What brings you to Bridge?", style = MaterialTheme.typography.titleMedium, color = BridgePalette.navy)
    Text("Select up to 3 intents to find the right people.", style = MaterialTheme.typography.bodySmall, color = BridgePalette.muted)
    Spacer(Modifier.height(8.dp))
    Row(Modifier.horizontalScroll(rememberScrollState()), horizontalArrangement = Arrangement.spacedBy(8.dp)) {
        state.intents.sortedByDescending { it.selected }.forEach { intent ->
            val label = if (intent.label.startsWith("#")) intent.label else "#${intent.label.replace(" ", "")}"
            BridgeChoiceChip(label, intent.selected) { viewModel.toggleIntent(intent) }
        }
    }
    Text(
        "Selected ${state.intents.count { it.selected }}/3",
        style = MaterialTheme.typography.labelMedium,
        color = BridgePalette.violet,
        modifier = Modifier.padding(top = 8.dp, bottom = 10.dp),
    )
    Row(Modifier.horizontalScroll(rememberScrollState()), horizontalArrangement = Arrangement.spacedBy(8.dp)) {
        topics.forEach { item ->
            BridgeChoiceChip(item, topic == item) { topic = item }
        }
    }
    Spacer(Modifier.height(12.dp))
    OutlinedTextField(
        query,
        { query = it },
        placeholder = { Text("People, skills or interests") },
        leadingIcon = { Icon(Icons.Outlined.Search, contentDescription = null, tint = BridgePalette.muted) },
        singleLine = true,
        shape = RoundedCornerShape(18.dp),
        keyboardOptions = KeyboardOptions(imeAction = ImeAction.Search),
        keyboardActions = KeyboardActions(onSearch = { viewModel.searchDiscover(query, skill, location) }),
        colors = fieldColors(),
        modifier = Modifier.fillMaxWidth(),
    )
    Row {
        TextButton(enabled = !state.saving, onClick = { viewModel.searchDiscover(query, skill, location) }) { Text("Search") }
        TextButton(onClick = { filtersOpen = !filtersOpen }) { Text("Filters") }
        TextButton(enabled = !state.saving, onClick = { query = ""; skill = ""; location = ""; topic = "For you"; viewModel.searchDiscover("") }) { Text("Reset") }
    }
    if (filtersOpen) {
        OutlinedTextField(skill, { skill = it.take(80) }, label = { Text("Skill") }, modifier = Modifier.fillMaxWidth())
        OutlinedTextField(location, { location = it.take(80) }, label = { Text("Location") }, modifier = Modifier.fillMaxWidth())
    }
    if (state.saving) androidx.compose.material3.LinearProgressIndicator(Modifier.fillMaxWidth())
    state.lastDismissed?.let { TextButton(enabled = !state.saving, onClick = viewModel::undoDismissal) { Text("Undo last dismissal") } }
    Text("Recommended for you", style = MaterialTheme.typography.titleLarge, color = BridgePalette.navy, modifier = Modifier.padding(top = 16.dp, bottom = 8.dp))
    if (state.members.isEmpty()) {
        Card(Modifier.fillMaxWidth(), colors = androidx.compose.material3.CardDefaults.cardColors(containerColor = com.bridge.core.designsystem.BridgePalette.lavender)) {
            Column(Modifier.padding(18.dp)) {
                Text("Your network is taking shape", style = MaterialTheme.typography.titleMedium)
                Spacer(Modifier.height(6.dp))
                Text("We’ll show discoverable member profiles that match your interests here.")
            }
        }
    } else {
        val visibleMembers = state.members.filter { member ->
            if (topic == "For you") true
            else {
                val needle = topic.lowercase()
                member.intents.any { it.contains(needle, ignoreCase = true) } ||
                    member.skills.any { it.contains(needle, ignoreCase = true) } ||
                    (member.headline?.contains(needle, ignoreCase = true) == true)
            }
        }
        LazyColumn(Modifier.weight(1f), verticalArrangement = Arrangement.spacedBy(10.dp)) {
            items(visibleMembers, key = { it.userId }) { member ->
                Card(
                    Modifier.fillMaxWidth(),
                    shape = RoundedCornerShape(22.dp),
                    colors = CardDefaults.cardColors(containerColor = BridgePalette.white),
                    border = BorderStroke(1.dp, BridgePalette.line),
                    elevation = CardDefaults.cardElevation(defaultElevation = 0.dp),
                ) {
                    var menuExpanded by remember(member.userId) { mutableStateOf(false) }
                    Column(Modifier.padding(16.dp)) {
                        Row(verticalAlignment = Alignment.CenterVertically) {
                            InitialsAvatar(member.fullName, 52.dp)
                            Spacer(Modifier.width(12.dp))
                            Column(Modifier.weight(1f)) {
                                Text(displayName(member.fullName), style = MaterialTheme.typography.titleMedium, color = BridgePalette.navy)
                                member.headline?.let { Text(it, style = MaterialTheme.typography.bodySmall, color = BridgePalette.muted) }
                            }
                            Box {
                                IconButton(onClick = { menuExpanded = true }) { Icon(Icons.Outlined.MoreVert, contentDescription = "More profile actions", tint = MaterialTheme.colorScheme.onSurfaceVariant) }
                                DropdownMenu(expanded = menuExpanded, onDismissRequest = { menuExpanded = false }) {
                                    DropdownMenuItem(text = { Text("Report profile") }, onClick = { menuExpanded = false; safetyAction = "report"; reportReason = "OTHER"; reportDetails = ""; safetyTarget = member })
                                    DropdownMenuItem(text = { Text("Block profile") }, onClick = { menuExpanded = false; safetyAction = "block"; safetyTarget = member })
                                    DropdownMenuItem(text = { Text("Not interested") }, onClick = { menuExpanded = false; viewModel.dismissMember(member) })
                                }
                            }
                        }
                        Spacer(Modifier.height(8.dp))
                        Row(verticalAlignment = androidx.compose.ui.Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                            Icon(Icons.Outlined.WorkOutline, contentDescription = null, tint = BridgePalette.muted, modifier = Modifier.size(15.dp))
                            Text(member.location ?: "Bridge member", style = MaterialTheme.typography.labelSmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                            if (member.skills.isNotEmpty()) {
                                Text("·", color = MaterialTheme.colorScheme.onSurfaceVariant)
                                Text(member.skills.take(2).joinToString(" · "), style = MaterialTheme.typography.labelSmall, color = MaterialTheme.colorScheme.onSurfaceVariant, maxLines = 1)
                            }
                        }
                        if (member.intents.isNotEmpty()) Row(Modifier.horizontalScroll(rememberScrollState()), horizontalArrangement = Arrangement.spacedBy(4.dp)) {
                            member.intents.forEach { intent ->
                                Surface(shape = CircleShape, color = BridgePalette.lavender, modifier = Modifier.padding(top = 8.dp, end = 2.dp)) {
                                    Text(intent, modifier = Modifier.padding(horizontal = 10.dp, vertical = 6.dp), style = MaterialTheme.typography.labelSmall, color = BridgePalette.violet)
                                }
                            }
                        }
                        HorizontalDivider(Modifier.padding(top = 14.dp, bottom = 12.dp), color = BridgePalette.line)
                        Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(8.dp), verticalAlignment = Alignment.CenterVertically) {
                            TextButton(onClick = { viewModel.viewMember(member) }) { Text("View profile") }
                            when (member.relationship) {
                                "CONNECTED" -> Surface(shape = MaterialTheme.shapes.small, color = BridgePalette.successSoft) { Text("Connected", modifier = Modifier.padding(horizontal = 12.dp, vertical = 9.dp), style = MaterialTheme.typography.labelLarge, color = BridgePalette.success) }
                                "REQUEST_SENT" -> Surface(shape = MaterialTheme.shapes.small, color = BridgePalette.lavender) { Text("Request sent", modifier = Modifier.padding(horizontal = 12.dp, vertical = 9.dp), style = MaterialTheme.typography.labelLarge, color = BridgePalette.violet) }
                                "REQUEST_RECEIVED" -> Surface(shape = MaterialTheme.shapes.small, color = BridgePalette.peach) { Text("Incoming request", modifier = Modifier.padding(horizontal = 12.dp, vertical = 9.dp), style = MaterialTheme.typography.labelLarge, color = BridgePalette.ink) }
                                else -> Button(enabled = !state.saving, onClick = { viewModel.connect(member) }, shape = MaterialTheme.shapes.small) {
                                    Icon(Icons.Outlined.PeopleAlt, contentDescription = null, modifier = Modifier.size(18.dp)); Spacer(Modifier.width(6.dp)); Text("Connect")
                                }
                            }
                        }
                    }
                }
            }
        }
    }
}

@Composable
private fun FeatureHeader(title: String, description: String) {
    Column(Modifier.fillMaxWidth().padding(top = 2.dp, bottom = 6.dp)) {
        Text(title, style = MaterialTheme.typography.headlineMedium, color = BridgePalette.navy)
        Spacer(Modifier.height(3.dp))
        Text(description, style = MaterialTheme.typography.bodyMedium, color = BridgePalette.muted)
    }
}

@Composable
private fun ColumnScope.ConnectionsContent(state: CommunityState, viewModel: CommunityViewModel) {
    FeatureHeader("Connections", "Build meaningful one-to-one relationships.")
    if (state.connections.isEmpty()) {
        Text("No connections yet. Send a request from Discover to start a meaningful conversation.", color = BridgePalette.muted)
    } else {
        LazyColumn(Modifier.weight(1f), verticalArrangement = Arrangement.spacedBy(10.dp)) {
            items(state.connections, key = { it.id }) { request ->
                Card(
                    Modifier.fillMaxWidth(),
                    shape = RoundedCornerShape(22.dp),
                    colors = CardDefaults.cardColors(containerColor = BridgePalette.white),
                    border = BorderStroke(1.dp, BridgePalette.line),
                ) {
                    Column(Modifier.padding(16.dp)) {
                        Row(verticalAlignment = Alignment.CenterVertically) {
                            InitialsAvatar(request.fullName, 44.dp)
                            Spacer(Modifier.width(12.dp))
                            Column {
                                Text(displayName(request.fullName), style = MaterialTheme.typography.titleMedium, color = BridgePalette.navy)
                                Text(if (request.incoming) "Incoming request" else "Request sent", style = MaterialTheme.typography.bodySmall, color = BridgePalette.muted)
                            }
                        }
                        if (request.incoming && request.status == "PENDING") {
                            Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                                Button(enabled = !state.saving, onClick = { viewModel.decide(request, true) }) { Text("Accept") }
                                OutlinedButton(enabled = !state.saving, onClick = { viewModel.decide(request, false) }) { Text("Decline") }
                            }
                        }
                    }
                }
            }
        }
    }
}

@Composable
private fun ColumnScope.CohortDiscussionContent(state: CommunityState, viewModel: CommunityViewModel, cohort: com.bridge.core.network.CohortDto) {
    var membersOpen by rememberSaveable(cohort.id) { mutableStateOf(false) }
    var adminOpen by rememberSaveable(cohort.id) { mutableStateOf(false) }
    var leaveConfirm by rememberSaveable(cohort.id) { mutableStateOf(false) }
    var memberAction by remember { mutableStateOf<Pair<String, String>?>(null) }
    var reason by remember { mutableStateOf("") }
    var commentAction by remember { mutableStateOf<Pair<String, String>?>(null) }
    commentAction?.let { (id, action) ->
        AlertDialog(onDismissRequest = { commentAction = null }, title = { Text("Moderate comment") },
            text = { OutlinedTextField(reason, { reason = it.take(2000) }, label = { Text("Reason") }) },
            confirmButton = { TextButton(enabled = !state.saving && reason.isNotBlank(), onClick = { viewModel.moderateCohortComment(cohort, id, action, reason); commentAction = null }) { Text("Confirm") } },
            dismissButton = { TextButton(onClick = { commentAction = null }) { Text("Cancel") } })
    }
    var postAction by remember { mutableStateOf<Pair<String, String>?>(null) }
    var draft by rememberSaveable(cohort.id) { mutableStateOf("") }
    memberAction?.let { (user, action) ->
        AlertDialog(onDismissRequest = { memberAction = null }, title = { Text("Confirm " + action + "?") },
            text = { Text(if (action == "transfer") "This member will become the Cohort owner." else "Update this Cohort membership?") },
            confirmButton = { TextButton(enabled = !state.saving, onClick = { viewModel.manageCohortMember(cohort, user, action); memberAction = null }) { Text("Confirm") } },
            dismissButton = { TextButton(onClick = { memberAction = null }) { Text("Cancel") } })
    }
    postAction?.let { (post, action) ->
        AlertDialog(onDismissRequest = { postAction = null }, title = { Text(if (action == "hide") "Hide discussion post?" else "Restore discussion post?") },
            text = { OutlinedTextField(reason, { reason = it.take(2000) }, label = { Text("Moderation reason") }) },
            confirmButton = { TextButton(enabled = !state.saving && reason.isNotBlank(), onClick = { viewModel.moderateCohortPost(cohort, post, action, reason); postAction = null }) { Text("Confirm") } },
            dismissButton = { TextButton(onClick = { postAction = null }) { Text("Cancel") } })
    }
    if (leaveConfirm) AlertDialog(onDismissRequest = { leaveConfirm = false }, title = { Text("Leave this Cohort?") },
        text = { Text("You will lose access to its discussions and member list.") },
        confirmButton = { TextButton(onClick = { leaveConfirm = false; viewModel.leaveCohort(cohort) }) { Text("Leave") } },
        dismissButton = { TextButton(onClick = { leaveConfirm = false }) { Text("Cancel") } })
    Row {
        TextButton(onClick = viewModel::closeCohort) { Text("All Cohorts") }
        TextButton(onClick = { viewModel.selectCohort(cohort) }) { Text("Refresh") }
    }
    LazyColumn(Modifier.weight(1f), verticalArrangement = Arrangement.spacedBy(8.dp)) {
        item {
            Text(cohort.name, style = MaterialTheme.typography.titleLarge)
            Text(cohort.topic + " · " + cohort.members + " members")
            Text(cohort.description)
            Row {
                TextButton(onClick = { membersOpen = !membersOpen }) { Text("Members") }
                if (cohort.role == "MODERATOR") TextButton(onClick = { adminOpen = !adminOpen }) { Text("Moderation") }
                if (!cohort.isOwner) TextButton(onClick = { leaveConfirm = true }) { Text("Leave") }
            }
        }
        if (membersOpen) items(state.cohortMembers, key = { "member-" + it.userId }) { member ->
            Column {
                Text(member.name + " · " + if (member.isOwner) "Owner" else member.role.lowercase())
                if (cohort.role == "MODERATOR" && !member.isOwner && !member.isSelf) Row(Modifier.horizontalScroll(rememberScrollState())) {
                    if (member.role != "MODERATOR" || cohort.isOwner) TextButton(onClick = { memberAction = member.userId to "remove" }) { Text("Remove") }
                    if (cohort.isOwner) {
                        TextButton(onClick = { memberAction = member.userId to if (member.role == "MODERATOR") "demote" else "promote" }) { Text(if (member.role == "MODERATOR") "Demote" else "Make moderator") }
                        TextButton(onClick = { memberAction = member.userId to "transfer" }) { Text("Transfer ownership") }
                    }
                }
            }
        }
        if (adminOpen && cohort.role == "MODERATOR") {
            item { Text("Join requests", style = MaterialTheme.typography.titleMedium) }
            items(state.cohortRequests, key = { "request-" + it.userId }) { request ->
                Text(request.name)
                Row {
                    TextButton(enabled = !state.saving, onClick = { viewModel.manageCohortMember(cohort, request.userId, "approve") }) { Text("Approve") }
                    TextButton(enabled = !state.saving, onClick = { viewModel.manageCohortMember(cohort, request.userId, "decline") }) { Text("Decline") }
                }
            }
            item { Text("Invite a connection", style = MaterialTheme.typography.titleMedium) }
            items(state.connections.filter { it.status == "ACCEPTED" && state.cohortMembers.none { member -> member.userId == it.memberId } }, key = { "invite-" + it.id }) { connection ->
                TextButton(onClick = { memberAction = connection.memberId to "invite" }) { Text("Invite " + connection.fullName) }
            }
            item { Text("Moderation history", style = MaterialTheme.typography.titleMedium) }
            items(state.cohortAudit, key = { "audit-" + it.id }) { audit ->
                Text(audit.action + " · " + audit.reason, style = MaterialTheme.typography.bodySmall)
                if (audit.action == "comment_hide") TextButton(onClick = { reason = ""; commentAction = audit.targetId to "restore" }) { Text("Restore comment") }
                if (audit.action == "hide") TextButton(onClick = { reason = ""; postAction = audit.targetId to "restore" }) { Text("Restore post") }
            }
        }
        items(state.cohortPosts, key = { it.id }) { item ->
            var expanded by rememberSaveable(item.id) { mutableStateOf(false) }
            var comment by rememberSaveable(item.id) { mutableStateOf("") }
            val discussion = state.discussions[item.id]
            Card(Modifier.fillMaxWidth()) {
                Column(Modifier.padding(12.dp)) {
                    Text(item.body)
                    if (!item.isMine) TextButton(onClick = { viewModel.openContentReport("COHORT_POST", item.id) }) { Text("Report post") }
                    Row {
                        TextButton(onClick = { expanded = !expanded; if (expanded) viewModel.loadDiscussion(item.id) }) { Text(if (expanded) "Close discussion" else "Discussion") }
                        if (cohort.role == "MODERATOR") TextButton(onClick = { reason = ""; postAction = item.id to "hide" }) { Text("Hide post") }
                    }
                    if (expanded && discussion != null) {
                        TextButton(enabled = !state.saving, onClick = { viewModel.reactToPost(item.id, !discussion.reacted) }) { Text((if (discussion.reacted) "Unlike" else "Like") + " · " + discussion.reactions) }
                        discussion.comments.forEach { reply ->
                            Text(reply.body, Modifier.padding(vertical = 4.dp))
                            Row {
                                if (!reply.isMine) TextButton(onClick = { viewModel.openContentReport("COHORT_COMMENT", reply.id) }) { Text("Report comment") }
                                if (cohort.role == "MODERATOR") TextButton(onClick = { reason = ""; commentAction = reply.id to "hide" }) { Text("Hide comment") }
                            }
                        }
                        OutlinedTextField(comment, { comment = it }, label = { Text("Comment") })
                        Button(enabled = !state.saving && comment.isNotBlank(), onClick = { viewModel.commentOnPost(item.id, comment) { comment = "" } }) { Text("Reply") }
                    }
                }
            }
        }
    }
    Row {
        OutlinedTextField(draft, { draft = it.take(4000) }, label = { Text("Share with Cohort") }, modifier = Modifier.weight(1f))
        Button(enabled = !state.saving && draft.isNotBlank(), onClick = { viewModel.postToCohort(cohort, draft) { draft = "" } }) { Text("Post") }
    }
}

@Composable
private fun ColumnScope.CohortsContent(state: CommunityState, viewModel: CommunityViewModel) {
    var name by rememberSaveable { mutableStateOf("") }
    var topic by rememberSaveable { mutableStateOf("") }
    var description by rememberSaveable { mutableStateOf("") }
    var createOpen by rememberSaveable { mutableStateOf(false) }
    var visibility by rememberSaveable { mutableStateOf("PUBLIC") }
    var joinPolicy by rememberSaveable { mutableStateOf("OPEN") }
    var mineOnly by rememberSaveable { mutableStateOf(false) }
    state.selectedCohort?.let { cohort ->
        CohortDiscussionContent(state, viewModel, cohort)
        return
    }
    FeatureHeader("Cohorts", "Larger communities built around shared interests.")
    Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.End) {
        TextButton(onClick = { createOpen = true }) {
            Icon(Icons.Outlined.Add, contentDescription = null, modifier = Modifier.size(18.dp))
            Spacer(Modifier.width(4.dp))
            Text("Create cohort")
        }
    }
    Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
        FilterChip(selected = !mineOnly, onClick = { mineOnly = false }, label = { Text("Discover") })
        FilterChip(selected = mineOnly, onClick = { mineOnly = true }, label = { Text("My Cohorts") })
    }
    LazyColumn(Modifier.weight(1f), verticalArrangement = Arrangement.spacedBy(8.dp)) {
        items(state.cohorts.filter { !mineOnly || it.joined || it.membershipStatus in listOf("INVITED", "REQUESTED") }, key = { it.id }) { cohort ->
            Card(
                    Modifier.fillMaxWidth(),
                    shape = RoundedCornerShape(22.dp),
                    colors = CardDefaults.cardColors(containerColor = BridgePalette.white),
                    border = BorderStroke(1.dp, BridgePalette.line),
                    elevation = CardDefaults.cardElevation(0.dp),
                ) {
                Column(Modifier.padding(16.dp)) {
                    Row(verticalAlignment = androidx.compose.ui.Alignment.CenterVertically) {
                        Surface(Modifier.size(42.dp), shape = MaterialTheme.shapes.medium, color = BridgePalette.peach) {
                            Box(contentAlignment = androidx.compose.ui.Alignment.Center) {
                                Icon(Icons.Outlined.Groups, contentDescription = null, tint = BridgePalette.violet)
                            }
                        }
                        Spacer(Modifier.width(10.dp))
                        Column(Modifier.weight(1f)) {
                            Text(cohort.name.removePrefix("Demo · "), style = MaterialTheme.typography.titleMedium, color = BridgePalette.ink)
                            Text("${cohort.topic}  ·  ${cohort.members} members", style = MaterialTheme.typography.labelSmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                        }
                    }
                    Text(cohort.visibility.lowercase() + " · " + cohort.joinPolicy.lowercase(), style = MaterialTheme.typography.labelSmall)
                    Text(cohort.description, style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant, modifier = Modifier.padding(top = 10.dp))
                    if (cohort.membershipStatus in listOf("REQUESTED", "INVITED")) TextButton(enabled = !state.saving, onClick = { viewModel.leaveCohort(cohort) }) { Text(if (cohort.membershipStatus == "INVITED") "Decline invitation" else "Withdraw join request") }
                    Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.End) {
                        if (!cohort.joined) TextButton(enabled = !state.saving && cohort.membershipStatus !in listOf("REQUESTED", "REMOVED") && (cohort.joinPolicy != "INVITE" || cohort.membershipStatus == "INVITED"), onClick = { viewModel.joinCohort(cohort) }) { Text(when (cohort.membershipStatus) { "INVITED" -> "Accept invitation"; "REQUESTED" -> "Request pending"; "REMOVED" -> "Membership removed"; else -> if (cohort.joinPolicy == "APPROVAL") "Request to join" else if (cohort.joinPolicy == "INVITE") "Invitation required" else "Join cohort" }); Spacer(Modifier.width(4.dp)); Icon(Icons.Outlined.ArrowForward, contentDescription = null, modifier = Modifier.size(16.dp)) }
                        else TextButton(onClick = { viewModel.selectCohort(cohort) }) { Text("Open discussions"); Spacer(Modifier.width(4.dp)); Icon(Icons.Outlined.ArrowForward, contentDescription = null, modifier = Modifier.size(16.dp)) }
                    }
                }
            }
        }
    }
    if (createOpen) AlertDialog(
        onDismissRequest = { createOpen = false },
        title = { Text("Create a Cohort") },
        text = {
            Column(Modifier.heightIn(max = 440.dp).verticalScroll(rememberScrollState()), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                OutlinedTextField(name, { name = it }, label = { Text("Name") }, singleLine = true)
                OutlinedTextField(topic, { topic = it }, label = { Text("Topic") }, singleLine = true)
                OutlinedTextField(description, { description = it }, label = { Text("Description") }, minLines = 2)
                Row(verticalAlignment = Alignment.CenterVertically) {
                    Text("Private Cohort", Modifier.weight(1f))
                    androidx.compose.material3.Switch(visibility == "PRIVATE", { value -> visibility = if (value) "PRIVATE" else "PUBLIC"; joinPolicy = if (value) "INVITE" else "OPEN" })
                }
                if (visibility == "PUBLIC") Row(Modifier.horizontalScroll(rememberScrollState())) {
                    listOf("OPEN", "APPROVAL", "INVITE").forEach { policy ->
                        FilterChip(selected = joinPolicy == policy, onClick = { joinPolicy = policy }, label = { Text(policy.lowercase().replaceFirstChar { it.uppercase() }) })
                    }
                } else Text("Only invited members can join this Cohort.")
            }
        },
        confirmButton = {
            TextButton(enabled = !state.saving && name.length >= 3 && topic.length >= 2 && description.length >= 10, onClick = {
                viewModel.createCohort(name, topic, description, visibility, joinPolicy) {
                    name = ""; topic = ""; description = ""; createOpen = false
                }
            }) { Text("Create") }
        },
        dismissButton = { TextButton(onClick = { createOpen = false }) { Text("Cancel") } },
    )
}

@Composable
private fun ColumnScope.PodsContent(state: CommunityState, viewModel: CommunityViewModel) {
    var name by rememberSaveable { mutableStateOf("") }
    var goal by rememberSaveable { mutableStateOf("") }
    var discoverable by rememberSaveable { mutableStateOf(false) }
    var createOpen by rememberSaveable { mutableStateOf(false) }
    var inviteOpen by rememberSaveable { mutableStateOf(false) }
    LaunchedEffect(Unit) { viewModel.loadPodInvitations() }
    val openPod = state.selectedPod
    if (openPod != null) {
        Row(verticalAlignment = androidx.compose.ui.Alignment.CenterVertically) {
            TextButton(onClick = viewModel::closePod) { Text("Back") }
            Column {
                Text(openPod.name.removePrefix("Demo · "), style = MaterialTheme.typography.titleMedium, color = BridgePalette.navy)
                Text("${openPod.members}/10 members", style = MaterialTheme.typography.labelSmall, color = BridgePalette.muted)
            }
        }
        var membersOpen by rememberSaveable(openPod.id) { mutableStateOf(false) }
        TextButton(onClick = {
            membersOpen = !membersOpen
            if (membersOpen) viewModel.loadPodMembers(openPod.id)
        }) { Text("Pod members") }
        if (membersOpen) {
            state.podMembers.forEach { member ->
                Text("${member.name} · ${member.role}")
                if (openPod.role == "ADMIN" && member.role != "ADMIN") {
                    var action by rememberSaveable(member.userId) { mutableStateOf<String?>(null) }
                    Row {
                        TextButton(onClick = { action = "remove" }) { Text("Remove") }
                        TextButton(onClick = { action = "transfer" }) { Text("Transfer admin") }
                    }
                    action?.let { selected ->
                        AlertDialog(onDismissRequest = { action = null },
                            title = { Text("Confirm $selected?") },
                            text = { Text("Update ${member.name}'s Pod membership?") },
                            confirmButton = { TextButton(onClick = {
                                viewModel.managePodMember(openPod.id, member.userId, selected); action = null
                            }) { Text("Confirm") } },
                            dismissButton = { TextButton(onClick = { action = null }) { Text("Cancel") } })
                    }
                }
            }
        }
        var resourcesOpen by rememberSaveable(openPod.id) { mutableStateOf(false) }
        var resourceTitle by rememberSaveable(openPod.id) { mutableStateOf("") }
        var resourceUrl by rememberSaveable(openPod.id) { mutableStateOf("") }
        TextButton(onClick = {
            resourcesOpen = !resourcesOpen
            if (resourcesOpen) viewModel.loadPodResources(openPod.id)
        }) { Text("Pod resources") }
        if (resourcesOpen) {
            val context = androidx.compose.ui.platform.LocalContext.current
            state.podResources.forEach { resource ->
                TextButton(onClick = {
                    runCatching { context.startActivity(android.content.Intent(
                        android.content.Intent.ACTION_VIEW, android.net.Uri.parse(resource.url))) }
                }) { Text(resource.title) }
                if (!resource.isMine) TextButton(onClick = { viewModel.openContentReport("POD_RESOURCE", resource.id) }) { Text("Report resource") }
            }
            OutlinedTextField(resourceTitle, { resourceTitle = it }, label = { Text("Resource title") })
            OutlinedTextField(resourceUrl, { resourceUrl = it }, label = { Text("HTTPS link") })
            Button(enabled = !state.saving && resourceTitle.length >= 2 && resourceUrl.startsWith("https://"),
                onClick = { viewModel.addPodResource(openPod.id, resourceTitle, resourceUrl)
                    resourceTitle = ""; resourceUrl = "" }) { Text("Add resource") }
        }
        if (openPod.role == "ADMIN") {
            var archiveConfirm by rememberSaveable(openPod.id) { mutableStateOf(false) }
            TextButton(onClick = { archiveConfirm = true }) { Text("Archive Pod") }
            if (archiveConfirm) AlertDialog(
                onDismissRequest = { archiveConfirm = false },
                title = { Text("Archive this Pod?") },
                text = { Text("Members can read existing messages and resources. New posts will be disabled.") },
                confirmButton = { TextButton(onClick = { archiveConfirm = false; viewModel.archivePod(openPod.id) }) { Text("Archive") } },
                dismissButton = { TextButton(onClick = { archiveConfirm = false }) { Text("Cancel") } },
            )
            TextButton(onClick = { inviteOpen = !inviteOpen }) { Text("Invite a connection") }
            if (inviteOpen) {
                val accepted = state.connections.filter { it.status == "ACCEPTED" }
                if (accepted.isEmpty()) Text("Connect with a member before inviting them.")
                accepted.forEach { connection ->
                    TextButton(enabled = !state.saving, onClick = {
                        viewModel.inviteToPod(openPod.id, connection.memberId)
                    }) { Text("Invite ${connection.fullName}") }
                }
            }
        }
        LazyColumn(Modifier.weight(1f), verticalArrangement = Arrangement.spacedBy(8.dp)) {
            items(state.messages, key = { it.id }) { message ->
                Surface(
                    shape = androidx.compose.foundation.shape.RoundedCornerShape(18.dp),
                    color = BridgePalette.white,
                    modifier = Modifier.fillMaxWidth(),
                ) {
                    Column {
                        Text(message.body, modifier = Modifier.padding(horizontal = 14.dp, vertical = 10.dp), style = MaterialTheme.typography.bodyMedium, color = BridgePalette.ink)
                        if (!message.isMine) TextButton(onClick = { viewModel.openContentReport("POD_MESSAGE", message.id) }) { Text("Report message") }
                    }
                }
            }
        }
        var message by rememberSaveable(openPod.id) { mutableStateOf("") }
        Row(verticalAlignment = androidx.compose.ui.Alignment.CenterVertically) {
            OutlinedTextField(
                message,
                { message = it },
                placeholder = { Text("Pod message") },
                modifier = Modifier.weight(1f),
                shape = MaterialTheme.shapes.large,
                singleLine = true,
            )
            Spacer(Modifier.width(8.dp))
            Button(
                enabled = message.isNotBlank(),
                onClick = { viewModel.sendPod(openPod, message); message = "" },
                shape = androidx.compose.foundation.shape.CircleShape,
                modifier = Modifier.size(48.dp),
                contentPadding = androidx.compose.foundation.layout.PaddingValues(0.dp),
            ) { Icon(Icons.Outlined.ArrowForward, contentDescription = "Send") }
        }
        return
    }
    FeatureHeader("Pods", "Small, focused groups that move together.")
    Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.End) {
        TextButton(onClick = { createOpen = true }) { Icon(Icons.Outlined.Add, contentDescription = null, modifier = Modifier.size(18.dp)); Spacer(Modifier.width(4.dp)); Text("Create Pod") }
    }
    state.podInvitations.forEach { invitation ->
        Card(Modifier.fillMaxWidth().padding(vertical = 4.dp)) {
            Column(Modifier.padding(12.dp)) {
                Text("Invitation to ${invitation.name}", style = MaterialTheme.typography.titleMedium)
                Text(invitation.goal, style = MaterialTheme.typography.bodySmall)
                Row {
                    Button(enabled = !state.saving, onClick = { viewModel.decidePodInvitation(invitation.id, true) }) { Text("Accept") }
                    Spacer(Modifier.width(8.dp))
                    TextButton(enabled = !state.saving, onClick = { viewModel.decidePodInvitation(invitation.id, false) }) { Text("Decline") }
                }
            }
        }
    }
    AssistChip(onClick = {}, label = { Text("My Pods  ·  4-week cycles") })
    LazyColumn(Modifier.weight(1f), verticalArrangement = Arrangement.spacedBy(8.dp)) {
        items(state.pods, key = { it.id }) { pod ->
            Card(
                    Modifier.fillMaxWidth(),
                    shape = RoundedCornerShape(22.dp),
                    colors = CardDefaults.cardColors(containerColor = BridgePalette.white),
                    border = BorderStroke(1.dp, BridgePalette.line),
                    elevation = CardDefaults.cardElevation(0.dp),
                ) {
                Column(Modifier.padding(16.dp)) {
                    Row(verticalAlignment = androidx.compose.ui.Alignment.CenterVertically) {
                        Surface(Modifier.size(42.dp), shape = MaterialTheme.shapes.medium, color = BridgePalette.lavender) {
                            Box(contentAlignment = androidx.compose.ui.Alignment.Center) { Icon(Icons.Outlined.Layers, contentDescription = null, tint = BridgePalette.violet) }
                        }
                        Spacer(Modifier.width(10.dp))
                        Column(Modifier.weight(1f)) {
                            Text(pod.name.removePrefix("Demo · "), style = MaterialTheme.typography.titleMedium, color = BridgePalette.ink)
                            Text("${pod.members}/10 members  ·  4-week cycle", style = MaterialTheme.typography.labelSmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                        }
                    }
                    Text(pod.goal, style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant, modifier = Modifier.padding(top = 10.dp))
                    Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.End) {
                        if (!pod.isMember && pod.discoverable) TextButton(enabled = !state.saving, onClick = { viewModel.joinPod(pod) }) { Text("Join Pod") }
                        if (pod.isMember) TextButton(onClick = { viewModel.selectPod(pod) }) { Text("Open Pod chat"); Spacer(Modifier.width(4.dp)); Icon(Icons.Outlined.ArrowForward, contentDescription = null, modifier = Modifier.size(16.dp)) }
                    }
                }
            }
        }
    }
    if (createOpen) AlertDialog(
        onDismissRequest = { createOpen = false },
        title = { Text("Create a Pod") },
        text = {
            Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
                OutlinedTextField(name, { name = it }, label = { Text("Pod name") }, singleLine = true)
                OutlinedTextField(goal, { goal = it }, label = { Text("Shared goal") }, minLines = 2)
                FilterChip(selected = discoverable, onClick = { discoverable = !discoverable }, label = { Text(if (discoverable) "Request to join" else "Invite only") })
            }
        },
        confirmButton = {
            TextButton(enabled = !state.saving && name.length >= 3 && goal.length >= 10, onClick = {
                viewModel.createPod(name, goal, discoverable); name = ""; goal = ""; createOpen = false
            }) { Text("Create") }
        },
        dismissButton = { TextButton(onClick = { createOpen = false }) { Text("Cancel") } },
    )
}

@Composable
private fun ColumnScope.ChatContent(state: CommunityState, viewModel: CommunityViewModel) {
    androidx.compose.runtime.DisposableEffect(Unit) {
        viewModel.setChatVisible(true)
        onDispose { viewModel.setChatVisible(false) }
    }
    val conversation = state.selectedConversation
    if (conversation == null) {
        FeatureHeader("Chat", "Start a 1:1 conversation after a connection is accepted.")
        LazyColumn(Modifier.weight(1f), verticalArrangement = Arrangement.spacedBy(8.dp)) {
            items(state.conversations, key = { it.id }) { item ->
                Card(
                    onClick = { viewModel.selectConversation(item) },
                    modifier = Modifier.fillMaxWidth(),
                    shape = RoundedCornerShape(22.dp),
                    colors = CardDefaults.cardColors(containerColor = BridgePalette.white),
                    border = BorderStroke(1.dp, BridgePalette.line),
                ) {
                    Row(Modifier.padding(14.dp), verticalAlignment = Alignment.CenterVertically) {
                        InitialsAvatar(item.fullName, 46.dp)
                        Spacer(Modifier.width(12.dp))
                        Column {
                            Text(displayName(item.fullName), style = MaterialTheme.typography.titleMedium, color = BridgePalette.navy)
                            if (item.unreadCount > 0) Text("${item.unreadCount} unread", color = BridgePalette.violet)
                            Text(item.lastMessage ?: "Start a conversation", style = MaterialTheme.typography.bodySmall, color = BridgePalette.muted, maxLines = 2)
                        }
                    }
                }
            }
        }
        if (state.conversations.isEmpty()) Text("Chat opens after a connection request is accepted.", color = BridgePalette.muted, modifier = Modifier.padding(top = 12.dp))
        return
    }
    Row(verticalAlignment = androidx.compose.ui.Alignment.CenterVertically) {
        TextButton(onClick = viewModel::closeConversation) { Text("Back") }
        Column {
            Text(displayName(conversation.fullName), style = MaterialTheme.typography.titleMedium, color = BridgePalette.navy)
            Text(if (state.liveConnected) "Live" else "Reconnecting…", style = MaterialTheme.typography.labelSmall, color = BridgePalette.muted)
        }
    }
    TextButton(onClick = { viewModel.loadOlderMessages(conversation) }) { Text("Load earlier messages") }
    LazyColumn(Modifier.weight(1f, fill = false), verticalArrangement = Arrangement.spacedBy(8.dp)) {
        items(state.messages, key = { it.id }) { message ->
            val mine = message.senderId != conversation.memberId
            Row(Modifier.fillMaxWidth(), horizontalArrangement = if (mine) Arrangement.End else Arrangement.Start) {
                Surface(
                    shape = androidx.compose.foundation.shape.RoundedCornerShape(
                        topStart = 18.dp,
                        topEnd = 18.dp,
                        bottomStart = if (mine) 18.dp else 4.dp,
                        bottomEnd = if (mine) 4.dp else 18.dp,
                    ),
                    color = if (mine) BridgePalette.violet else BridgePalette.white,
                    modifier = Modifier.fillMaxWidth(0.82f),
                ) {
                    Column {
                    Text(
                        message.body,
                        modifier = Modifier.padding(horizontal = 14.dp, vertical = 10.dp),
                        color = if (mine) BridgePalette.white else BridgePalette.ink,
                        style = MaterialTheme.typography.bodyMedium,
                    )
                    val context = androidx.compose.ui.platform.LocalContext.current
                    message.attachment?.let { attachment ->
                        TextButton(onClick = { viewModel.openAttachment(attachment, context) }) { Text(attachment.name, color = if (mine) BridgePalette.white else BridgePalette.violet) }
                    }
                    if (!mine) TextButton(onClick = { viewModel.openContentReport("DIRECT_MESSAGE", message.id) }) { Text("Report message") }
                    if (mine && message.read) Text("Read", Modifier.padding(8.dp), color = BridgePalette.white, style = MaterialTheme.typography.labelSmall)
                    }
                }
            }
        }
    }
    val context = androidx.compose.ui.platform.LocalContext.current
    val picker = androidx.activity.compose.rememberLauncherForActivityResult(androidx.activity.result.contract.ActivityResultContracts.OpenDocument()) { uri ->
        if (uri != null) viewModel.sendAttachment(conversation, uri, context)
    }
    TextButton(enabled = !state.chatSending, onClick = { picker.launch(arrayOf("image/png", "image/jpeg", "application/pdf")) }) { Text("Attach file (up to 2 MiB)") }
    var draft by rememberSaveable(conversation.id) { mutableStateOf("") }
    Row(verticalAlignment = androidx.compose.ui.Alignment.CenterVertically) {
        OutlinedTextField(
            draft,
            { draft = it },
            placeholder = { Text("Type a message...") },
            modifier = Modifier.weight(1f),
            shape = MaterialTheme.shapes.large,
            singleLine = true,
        )
        Spacer(Modifier.width(8.dp))
        Button(
            enabled = draft.isNotBlank() && !state.chatSending,
            onClick = { viewModel.sendDirect(conversation, draft) { draft = "" } },
            shape = androidx.compose.foundation.shape.CircleShape,
            modifier = Modifier.size(48.dp),
            contentPadding = androidx.compose.foundation.layout.PaddingValues(0.dp),
        ) { Icon(Icons.Outlined.ArrowForward, contentDescription = "Send") }
    }
}

@Composable
private fun ColumnScope.ProfileContent(state: CommunityState, viewModel: CommunityViewModel, onPassport: () -> Unit, onSignOut: () -> Unit) {
    var fieldPrivacyOpen by rememberSaveable { mutableStateOf(false) }
    if (fieldPrivacyOpen) {
        val fields = state.profilePrivacy
        var edited by remember(fields) { mutableStateOf(fields ?: emptyMap()) }
        AlertDialog(onDismissRequest = { fieldPrivacyOpen = false },
            title = { Text("Profile field visibility") },
            text = {
                Column(Modifier.heightIn(max = 480.dp).verticalScroll(rememberScrollState())) {
                    Text("Your overall profile audience still applies. Hidden fields are excluded from member profiles and discovery.")
                    state.error?.let { Text(it, color = MaterialTheme.colorScheme.error) }
                    if (fields == null) CircularProgressIndicator()
                    edited.forEach { (key, audience) ->
                        Text(key.replace('_', ' ').replaceFirstChar { it.uppercase() }, style = MaterialTheme.typography.titleSmall)
                        Row(Modifier.horizontalScroll(rememberScrollState())) {
                            listOf("private", "connections", "members").forEach { value ->
                                FilterChip(selected = audience == value, onClick = { edited = edited + (key to value) }, label = { Text(value.replaceFirstChar { it.uppercase() }) })
                            }
                        }
                    }
                }
            },
            confirmButton = { TextButton(enabled = fields != null && !state.saving, onClick = { viewModel.saveProfilePrivacy(edited) }) { Text("Save") } },
            dismissButton = { TextButton(onClick = { fieldPrivacyOpen = false }) { Text("Close") } })
    }
    var referralOpen by rememberSaveable { mutableStateOf(false) }
    var deletionOpen by rememberSaveable { mutableStateOf(false) }
    var deletionCode by rememberSaveable { mutableStateOf("") }
    LaunchedEffect(state.deletionConfirmed) { if (state.deletionConfirmed) onSignOut() }
    var privacyOpen by rememberSaveable { mutableStateOf(false) }
    var preferencesOpen by rememberSaveable { mutableStateOf(false) }
    val preferences = state.referralPreferences
    var capText by rememberSaveable(preferences?.monthlyCap) { mutableStateOf(preferences?.monthlyCap?.toString() ?: "") }
    var accepts by rememberSaveable(preferences?.acceptsRequests) { mutableStateOf(preferences?.acceptsRequests ?: true) }
    Column(Modifier.weight(1f).verticalScroll(rememberScrollState())) {
    FeatureHeader("Profile", "Your Bridge profile, score and referral requests.")
    OutlinedButton(onClick = { fieldPrivacyOpen = true; viewModel.loadProfilePrivacy() }, modifier = Modifier.fillMaxWidth()) { Text("Profile field visibility") }
    Spacer(Modifier.height(8.dp))
    Card(
        Modifier.fillMaxWidth(),
        shape = RoundedCornerShape(22.dp),
        colors = CardDefaults.cardColors(containerColor = BridgePalette.white),
        border = BorderStroke(1.dp, BridgePalette.line),
    ) {
        Column(Modifier.padding(16.dp)) {
            Row(verticalAlignment = Alignment.CenterVertically) {
                Surface(Modifier.size(56.dp), shape = CircleShape, color = BridgePalette.lavender) {
                    Box(contentAlignment = Alignment.Center) {
                        BridgeLogoMark(Modifier.size(28.dp), contentDescription = "Bridge")
                    }
                }
                Column(Modifier.padding(start = 12.dp)) {
                    Text("Your Bridge Passport", style = MaterialTheme.typography.titleMedium, color = BridgePalette.navy)
                    Text("Private profile · score and professional evidence", style = MaterialTheme.typography.bodySmall, color = BridgePalette.muted)
                }
            }
            Spacer(Modifier.height(14.dp))
            Button(onClick = onPassport, modifier = Modifier.fillMaxWidth(), shape = RoundedCornerShape(16.dp)) { Text("View Passport") }
        }
    }
    Spacer(Modifier.height(10.dp))
    Card(
        Modifier.fillMaxWidth(),
        shape = RoundedCornerShape(22.dp),
        colors = CardDefaults.cardColors(containerColor = BridgePalette.lavender),
    ) {
        Column(Modifier.padding(16.dp)) {
            Text("Ask for a referral", style = MaterialTheme.typography.titleMedium, color = BridgePalette.navy)
            Text("A thoughtful ask can open the right door.", style = MaterialTheme.typography.bodySmall, color = BridgePalette.muted)
            Spacer(Modifier.height(8.dp))
            Text("${state.referralQuota?.remaining ?: 10} of 10 lifetime requests remaining", style = MaterialTheme.typography.labelLarge, color = BridgePalette.violet)
            Spacer(Modifier.height(10.dp))
            OutlinedButton(onClick = { referralOpen = !referralOpen }, modifier = Modifier.fillMaxWidth(), shape = RoundedCornerShape(16.dp)) {
                Text(if (referralOpen) "Hide referral form" else "Request a referral")
            }
        }
    }
    if (state.referralQuota?.remaining == 0) Text("You have reached the 10-request lifetime limit.")
    if (referralOpen) state.connections.filter { it.status == "ACCEPTED" }.forEach { connection ->
        var company by rememberSaveable(connection.id) { mutableStateOf("") }
        var role by rememberSaveable(connection.id) { mutableStateOf("") }
        var message by rememberSaveable(connection.id) { mutableStateOf("") }
        Card(Modifier.fillMaxWidth().padding(vertical = 5.dp)) {
            Column(Modifier.padding(12.dp)) {
                Text("Ask ${connection.fullName} for a referral", style = MaterialTheme.typography.titleSmall)
                OutlinedTextField(company, { company = it }, label = { Text("Company") }, modifier = Modifier.fillMaxWidth())
                OutlinedTextField(role, { role = it }, label = { Text("Role") }, modifier = Modifier.fillMaxWidth())
                OutlinedTextField(message, { message = it }, label = { Text("Personal message") }, modifier = Modifier.fillMaxWidth())
                Button(enabled = !state.saving && (state.referralQuota?.remaining ?: 10) > 0 && company.length >= 2 && role.length >= 2 && message.length >= 20, onClick = { viewModel.createReferral(connection, company, role, message); company = ""; role = ""; message = "" }) { Text("Send request") }
            }
        }
    }
    OutlinedButton(onClick = {
        preferencesOpen = !preferencesOpen
        if (preferencesOpen) viewModel.loadReferralPreferences()
    }, modifier = Modifier.fillMaxWidth()) { Text("Referral preferences") }
    if (preferencesOpen && preferences != null) {
        Row(verticalAlignment = Alignment.CenterVertically) {
            Text("Accept referral requests", Modifier.weight(1f))
            androidx.compose.material3.Switch(checked = accepts, onCheckedChange = { accepts = it })
        }
        OutlinedTextField(
            capText, { if (it.length <= 3 && it.all(Char::isDigit)) capText = it },
            label = { Text("Monthly limit (optional, 1–100)") }, modifier = Modifier.fillMaxWidth(),
        )
        Button(enabled = !state.saving && (capText.isEmpty() || (capText.toIntOrNull() ?: 0) in 1..100),
            onClick = { viewModel.saveReferralPreferences(accepts, capText.toIntOrNull()) }) { Text("Save preferences") }
    }
    Text("Referral activity", style = MaterialTheme.typography.titleMedium, color = BridgePalette.navy, modifier = Modifier.padding(top = 16.dp, bottom = 6.dp))
    if (state.referrals.isEmpty()) {
        Text("Sent, accepted and declined requests will show up here.", style = MaterialTheme.typography.bodySmall, color = BridgePalette.muted)
    }
    state.referrals.forEach { referral ->
        if (referral.incoming) TextButton(onClick = { viewModel.openContentReport("REFERRAL", referral.id) }) { Text("Report referral request") }
        Text("${referral.company} · ${referral.role} · ${referral.status}", style = MaterialTheme.typography.bodyMedium, color = BridgePalette.ink, modifier = Modifier.padding(vertical = 4.dp))
        if (referral.status == "SENT" && !referral.incoming) {
            var confirmWithdraw by rememberSaveable(referral.id) { mutableStateOf(false) }
            TextButton(enabled = !state.saving, onClick = { confirmWithdraw = true }) { Text("Withdraw request") }
            if (confirmWithdraw) AlertDialog(
                onDismissRequest = { confirmWithdraw = false },
                title = { Text("Withdraw referral request?") },
                text = { Text("This request will close. It still counts toward your 10 lifetime requests.") },
                confirmButton = { TextButton(onClick = { confirmWithdraw = false; viewModel.withdrawReferral(referral.id) }) { Text("Withdraw") } },
                dismissButton = { TextButton(onClick = { confirmWithdraw = false }) { Text("Cancel") } },
            )
        }
        if (referral.status == "SENT" && referral.incoming) {
            Text(referral.message, style = MaterialTheme.typography.bodySmall)
            Row {
                Button(enabled = !state.saving, onClick = { viewModel.decideReferral(referral.id, true) }) { Text("Accept") }
                Spacer(Modifier.width(8.dp))
                OutlinedButton(enabled = !state.saving, onClick = { viewModel.decideReferral(referral.id, false) }) { Text("Decline") }
            }
        }
    }
    OutlinedButton(onClick = {
        privacyOpen = !privacyOpen
        if (privacyOpen) viewModel.loadExports()
    }, modifier = Modifier.fillMaxWidth()) { Text("Privacy and data") }
    if (privacyOpen) {
        Text("Exports include your account email, profile and field sources. Other members’ messages and credentials are excluded.", style = MaterialTheme.typography.bodySmall)
        Button(enabled = !state.saving, onClick = viewModel::requestExport) { Text("Request data export") }
        OutlinedButton(enabled = !state.saving, onClick = viewModel::loadExports) { Text("Refresh exports") }
        state.exports.forEach { job ->
            Row(verticalAlignment = Alignment.CenterVertically) {
                Text(job.status, Modifier.weight(1f))
                if (job.status == "READY") Button(enabled = !state.saving, onClick = { viewModel.downloadExport(job.id) }) { Text("Open") }
            }
        }
        state.exportContent?.let { content ->
            val context = androidx.compose.ui.platform.LocalContext.current
            androidx.compose.material3.AlertDialog(
                onDismissRequest = viewModel::clearExportContent,
                title = { Text("Personal data export") },
                text = { Text("Your export is ready. Choose Share to save it using an app of your choice.") },
                confirmButton = {
                    Button(onClick = {
                        val intent = android.content.Intent(android.content.Intent.ACTION_SEND).apply {
                            type = "application/json"
                            putExtra(android.content.Intent.EXTRA_TEXT, content)
                        }
                        context.startActivity(android.content.Intent.createChooser(intent, "Share personal data"))
                        viewModel.clearExportContent()
                    }) { Text("Share") }
                },
                dismissButton = { androidx.compose.material3.TextButton(onClick = viewModel::clearExportContent) { Text("Close") } },
            )
        }
    }
    if (privacyOpen) {
        OutlinedButton(onClick = { deletionOpen = !deletionOpen }) { Text("Delete account") }
        if (deletionOpen) {
            Text("Deleting revokes account access and removes your profile. Shared content and backups may remain.", style = MaterialTheme.typography.bodySmall)
            Button(enabled = !state.saving, onClick = viewModel::requestDeletionCode) { Text("Email confirmation code") }
            if (state.deletionCodeSent) {
                OutlinedTextField(deletionCode, { if (it.length <= 6 && it.all(Char::isDigit)) deletionCode = it },
                    label = { Text("Six digit code") })
                Button(enabled = !state.saving && deletionCode.length == 6,
                    onClick = { viewModel.confirmDeletion(deletionCode) }) { Text("Confirm account deletion") }
            }
        }
    }
    Spacer(Modifier.height(12.dp))
    OutlinedButton(onClick = onSignOut, modifier = Modifier.fillMaxWidth(), shape = RoundedCornerShape(16.dp)) { Text("Sign out") }
    Spacer(Modifier.height(12.dp))
    }
}

@Composable
private fun BridgeChoiceChip(label: String, selected: Boolean, onClick: () -> Unit) {
    FilterChip(
        selected = selected,
        onClick = onClick,
        label = { Text(label) },
        leadingIcon = if (selected) {
            { Icon(Icons.Outlined.Check, contentDescription = null, modifier = Modifier.size(16.dp)) }
        } else null,
        shape = RoundedCornerShape(50),
        border = FilterChipDefaults.filterChipBorder(
            enabled = true,
            selected = selected,
            borderColor = BridgePalette.line,
            selectedBorderColor = BridgePalette.violet,
        ),
        colors = FilterChipDefaults.filterChipColors(
            containerColor = BridgePalette.white,
            labelColor = BridgePalette.ink,
            selectedContainerColor = BridgePalette.violet,
            selectedLabelColor = BridgePalette.white,
            selectedLeadingIconColor = BridgePalette.white,
        ),
    )
}

@Composable
private fun InitialsAvatar(name: String, size: androidx.compose.ui.unit.Dp) {
    Surface(Modifier.size(size), shape = CircleShape, color = BridgePalette.lavender) {
        Box(contentAlignment = Alignment.Center) {
            Text(initials(name), style = MaterialTheme.typography.titleMedium, color = BridgePalette.violet, fontWeight = FontWeight.Bold)
        }
    }
}

@Composable
private fun fieldColors() = OutlinedTextFieldDefaults.colors(
    unfocusedContainerColor = BridgePalette.white,
    focusedContainerColor = BridgePalette.white,
    unfocusedBorderColor = BridgePalette.line,
    focusedBorderColor = BridgePalette.violet,
    cursorColor = BridgePalette.violet,
)

private fun displayName(name: String) = name.removePrefix("Demo ").removePrefix("Demo · ")

private fun initials(name: String): String =
    displayName(name).split(' ', '·').map { it.trim() }.filter { it.isNotEmpty() }.map { it.first().uppercase() }.take(2).joinToString("")

@Composable
private fun ColumnScope.NotificationsContent(state: CommunityState, viewModel: CommunityViewModel) {
    LaunchedEffect(Unit) { viewModel.loadNotificationPreferences() }
    var settingsOpen by rememberSaveable { mutableStateOf(false) }
    val permission = androidx.activity.compose.rememberLauncherForActivityResult(androidx.activity.result.contract.ActivityResultContracts.RequestPermission()) { granted ->
        if (granted) viewModel.enablePushNotifications()
    }
    TextButton(onClick = {
        if (android.os.Build.VERSION.SDK_INT >= 33) permission.launch(android.Manifest.permission.POST_NOTIFICATIONS)
        else viewModel.enablePushNotifications()
    }) { Text("Enable notifications on this device") }
    TextButton(onClick = { settingsOpen = !settingsOpen }) { Text("Notification preferences") }
    state.notificationPreferences?.let { preferences ->
        var edited by remember(preferences) { mutableStateOf(preferences) }
        var start by remember(preferences) { mutableStateOf(preferences.quietStart?.toString() ?: "") }
        var end by remember(preferences) { mutableStateOf(preferences.quietEnd?.toString() ?: "") }
        var zone by remember(preferences) { mutableStateOf(preferences.timezone) }
        if (settingsOpen) {
            Column(Modifier.heightIn(max = 420.dp).verticalScroll(rememberScrollState())) {
                listOf("Push notifications" to edited.pushEnabled, "Messages" to edited.messages,
                    "Connections" to edited.connections, "Cohorts and Pods" to edited.groups, "Referrals" to edited.referrals).forEachIndexed { index, (label, enabled) ->
                    Row(verticalAlignment = Alignment.CenterVertically) {
                        Text(label, Modifier.weight(1f))
                        androidx.compose.material3.Switch(enabled, { value -> edited = when(index) {
                            0 -> edited.copy(pushEnabled = value)
                            1 -> edited.copy(messages = value)
                            2 -> edited.copy(connections = value)
                            3 -> edited.copy(groups = value)
                            else -> edited.copy(referrals = value)
                        } })
                    }
                }
                Text("Quiet hours pause push alerts. Your inbox remains available.")
                OutlinedTextField(start, { start = it }, label = { Text("Start hour (0–23, optional)") })
                OutlinedTextField(end, { end = it }, label = { Text("End hour (0–23, optional)") })
                OutlinedTextField(zone, { zone = it }, label = { Text("Timezone, e.g. Asia/Kolkata") })
                val valid = (start.isEmpty() && end.isEmpty()) || ((start.toIntOrNull() ?: -1) in 0..23 && (end.toIntOrNull() ?: -1) in 0..23 && start.toIntOrNull() != end.toIntOrNull())
                Button(enabled = !state.saving && valid, onClick = { viewModel.saveNotificationPreferences(edited.copy(quietStart = start.toIntOrNull(), quietEnd = end.toIntOrNull(), timezone = zone)) }) { Text("Save preferences") }
            }
        }
    }
    Text("Notifications", style = MaterialTheme.typography.headlineMedium)
    if (state.notifications.isEmpty()) {
        Text("You’re all caught up.", modifier = Modifier.padding(top = 12.dp))
        return
    }
    LazyColumn(Modifier.weight(1f), verticalArrangement = Arrangement.spacedBy(8.dp)) {
        items(state.notifications, key = { it.id }) { notification ->
            Card(Modifier.fillMaxWidth()) {
                Column(Modifier.padding(14.dp)) {
                    Text(notification.title, style = MaterialTheme.typography.titleMedium)
                    Text(notification.body)
                    if (notification.readAt == null) OutlinedButton(onClick = { viewModel.markNotificationRead(notification.id) }) { Text("Mark as read") }
                }
            }
        }
    }
}


@Composable
private fun ContentReportDialog(state: CommunityState, viewModel: CommunityViewModel) {
    val target = state.reportTarget ?: return
    var reason by rememberSaveable(target) { mutableStateOf("SPAM") }
    var details by rememberSaveable(target) { mutableStateOf("") }
    AlertDialog(
        onDismissRequest = viewModel::closeContentReport,
        title = { Text("Report content") },
        text = { Column(Modifier.verticalScroll(rememberScrollState())) {
            listOf("SPAM", "HARASSMENT", "IMPERSONATION", "INAPPROPRIATE", "OTHER").forEach { choice ->
                FilterChip(selected = choice == reason, enabled = !state.saving,
                    onClick = { reason = choice }, label = { Text(choice.lowercase().replaceFirstChar { it.uppercase() }) })
            }
            OutlinedTextField(details, { details = it.take(2000) }, enabled = !state.saving, label = { Text("Details (optional)") })
            state.error?.let { Text(it, color = MaterialTheme.colorScheme.error) }
        } },
        confirmButton = { TextButton(enabled = !state.saving, onClick = {
            viewModel.reportContent(target.first, target.second, reason, details.ifBlank { null })
        }) { Text(if (state.saving) "Sending…" else "Send report") } },
        dismissButton = { TextButton(enabled = !state.saving, onClick = viewModel::closeContentReport) { Text("Cancel") } },
    )
}

@Composable
private fun ColumnScope.ReviewerContent(state: CommunityState, viewModel: CommunityViewModel) {
    if (!state.reviewer) { Text("Reviewer access required."); return }
    FeatureHeader("Review reports", "Private evidence for authorized reviewers.")
    Row(Modifier.horizontalScroll(rememberScrollState())) {
        listOf("OPEN", "ESCALATED", "HISTORY").forEach { view ->
            FilterChip(selected = state.reviewView == view, enabled = !state.reviewLoading && !state.saving, onClick = { viewModel.loadReviewReports(view) }, label = { Text(view.lowercase().replaceFirstChar { it.uppercase() }) })
        }
    }
    TextButton(enabled = !state.saving && !state.reviewLoading, onClick = { viewModel.loadReviewReports() }) { Text("Refresh reports") }
    if (state.reviewLoading || state.evidenceLoading) CircularProgressIndicator()
    var selected by remember { mutableStateOf<com.bridge.core.network.ReviewReportDto?>(null) }
    var outcome by rememberSaveable { mutableStateOf("DISMISSED") }
    var note by rememberSaveable { mutableStateOf("") }
    selected?.let { report ->
        AlertDialog(onDismissRequest = { if (!state.saving) selected = null }, title = { Text("Confirm review decision") },
            text = { Column(Modifier.verticalScroll(rememberScrollState())) {
                Text("Report: " + report.reason + " · " + report.sourceType)
                listOf("DISMISSED", "ESCALATED", "SUSPENDED").filter { it != "ESCALATED" || report.status != "ESCALATED" }.forEach { value ->
                    FilterChip(selected = outcome == value, enabled = !state.saving, onClick = { outcome = value }, label = { Text(value.lowercase().replaceFirstChar { it.uppercase() }) })
                }
                if (outcome == "SUSPENDED") Text("This suspends the reported member's account.")
                OutlinedTextField(note, { note = it.take(2000) }, enabled = !state.saving, label = { Text("Decision note (at least 5 characters)") })
                state.error?.let { Text(it, color = MaterialTheme.colorScheme.error) }
            } },
            confirmButton = { TextButton(enabled = !state.saving && note.trim().length >= 5, onClick = { viewModel.reviewDecision(report.id, outcome, note) { selected = null } }) { Text("Record decision") } },
            dismissButton = { TextButton(enabled = !state.saving, onClick = { selected = null }) { Text("Cancel") } })
    }
    LazyColumn(Modifier.weight(1f), verticalArrangement = Arrangement.spacedBy(8.dp)) {
        if (state.reviewReports.isEmpty()) item { Text("No reports loaded. Refresh to check the queue.") }
        items(state.reviewReports, key = { it.id }) { report ->
            Card(Modifier.fillMaxWidth()) { Column(Modifier.padding(12.dp)) {
                Text(report.sourceType + " · " + report.reason + " · " + report.status, style = MaterialTheme.typography.titleSmall)
                report.details?.let { Text(it) }
                report.evidence?.forEach { (field, value) -> Text(field.replace('_', ' ') + ": " + value) }
                report.decisions.forEach { audit -> Text(audit.outcome + " · " + audit.createdAt + "\n" + audit.note) }
                report.attachment?.let { attachment ->
                    TextButton(enabled = !state.evidenceLoading, onClick = { viewModel.openReviewEvidence(report) }) { Text("Review attachment: " + attachment.name) }
                }
                if (report.canReview) TextButton(enabled = !state.saving && !state.reviewLoading, onClick = { selected = report; note = ""; outcome = "DISMISSED" }) { Text("Review decision") }
                else if (report.status == "OPEN" || report.status == "ESCALATED") Text("A different reviewer must decide this report.")
            } }
        }
        if (state.reviewCursor != null) item {
            TextButton(enabled = !state.reviewLoading && !state.saving, onClick = { viewModel.loadReviewReports(more = true) }) { Text("Load more reports") }
        }
    }
}
