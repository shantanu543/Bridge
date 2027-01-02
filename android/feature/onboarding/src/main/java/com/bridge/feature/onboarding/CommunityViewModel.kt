package com.bridge.feature.onboarding

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.bridge.core.network.ConnectionItemDto
import com.bridge.core.network.IntentDto
import com.bridge.core.network.MemberCardDto
import com.bridge.core.network.CohortDto
import com.bridge.core.network.CohortPostDto
import com.bridge.core.network.PodDto
import com.bridge.core.network.ConversationDto
import com.bridge.core.network.MessageItemDto
import com.bridge.core.network.PodMemberDto
import com.bridge.core.network.PodResourceDto
import com.bridge.core.network.CohortDiscussionDto
import com.bridge.core.network.PodInvitationDto
import com.bridge.core.network.ExportJobDto
import com.bridge.core.network.ReferralPreferencesDto
import com.bridge.core.network.ReferralDto
import com.bridge.core.network.ReferralQuotaDto
import com.bridge.core.network.NotificationDto
import dagger.hilt.android.lifecycle.HiltViewModel
import javax.inject.Inject
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.launch
import kotlinx.coroutines.isActive

data class CommunityState(
    val notificationPreferences: com.bridge.core.network.NotificationPreferencesDto? = null,
    val liveConnected: Boolean = false,
    val chatSending: Boolean = false,
    val profileTarget: MemberCardDto? = null,
    val memberProfile: com.bridge.core.network.MemberProfileDto? = null,
    val profilePrivacy: Map<String, String>? = null,
    val lastDismissed: MemberCardDto? = null,
    val loading: Boolean = false,
    val saving: Boolean = false,
    val error: String? = null,
    val intents: List<IntentDto> = emptyList(),
    val members: List<MemberCardDto> = emptyList(),
    val connections: List<ConnectionItemDto> = emptyList(),
    val cohortMembers: List<com.bridge.core.network.CohortMemberDto> = emptyList(),
    val cohortRequests: List<com.bridge.core.network.CohortMemberDto> = emptyList(),
    val cohortAudit: List<com.bridge.core.network.CohortAuditDto> = emptyList(),
    val cohorts: List<CohortDto> = emptyList(),
    val selectedCohort: CohortDto? = null,
    val discussions: Map<String, CohortDiscussionDto> = emptyMap(),
    val cohortPosts: List<CohortPostDto> = emptyList(),
    val podMembers: List<PodMemberDto> = emptyList(),
    val podResources: List<PodResourceDto> = emptyList(),
    val podInvitations: List<PodInvitationDto> = emptyList(),
    val pods: List<PodDto> = emptyList(),
    val conversations: List<ConversationDto> = emptyList(),
    val selectedConversation: ConversationDto? = null,
    val selectedPod: PodDto? = null,
    val messages: List<MessageItemDto> = emptyList(),
    val deletionConfirmed: Boolean = false,
    val deletionCodeSent: Boolean = false,
    val exports: List<ExportJobDto> = emptyList(),
    val exportContent: String? = null,
    val referralPreferences: ReferralPreferencesDto? = null,
    val referrals: List<ReferralDto> = emptyList(),
    val referralQuota: ReferralQuotaDto? = null,
    val notifications: List<NotificationDto> = emptyList(),
    val reportTarget: Pair<String, String>? = null,
    val reviewer: Boolean = false,
    val reviewView: String = "OPEN",
    val reviewCursor: String? = null,
    val reviewLoading: Boolean = false,
    val evidenceLoading: Boolean = false,
    val evidencePreview: Pair<com.bridge.core.network.ReviewAttachmentDto, ByteArray>? = null,
    val reviewReports: List<com.bridge.core.network.ReviewReportDto> = emptyList(),
    val notice: String? = null,
)

@HiltViewModel
class CommunityViewModel @Inject constructor(private val repository: OnboardingRepository) : ViewModel() {
    private val mutableState = MutableStateFlow(CommunityState())
    val state = mutableState.asStateFlow()

    fun load() {
        if (mutableState.value.loading) return
        viewModelScope.launch {
            mutableState.value = mutableState.value.copy(loading = true, error = null)
            runCatching {
                val intents = repository.loadIntents()
                val members = repository.discover()
                val connections = repository.loadConnections()
                val cohorts = repository.loadCohorts()
                val pods = repository.loadPods()
                val conversations = repository.loadConversations()
                val referrals = repository.loadReferrals()
                val reviewer = repository.reviewerAccess().reviewer
                val quota = repository.loadReferralQuota()
                CommunityState(reviewer = reviewer, intents = intents, members = members, connections = connections, cohorts = cohorts, pods = pods, conversations = conversations, referrals = referrals, referralQuota = quota)
            }.onSuccess { loaded ->
                mutableState.value = loaded.copy(liveConnected = mutableState.value.liveConnected)
            }.onFailure { error ->
                mutableState.value = mutableState.value.copy(loading = false, error = error.message ?: "Bridge could not load right now.")
            }
        }
    }

    fun toggleIntent(intent: IntentDto) {
        val selected = mutableState.value.intents.filter { it.selected }.map { it.id }.toMutableSet()
        if (intent.selected) selected.remove(intent.id) else if (selected.size < 3) selected.add(intent.id)
        else {
            mutableState.value = mutableState.value.copy(notice = "Choose up to three intents.")
            return
        }
        viewModelScope.launch {
            mutableState.value = mutableState.value.copy(saving = true, error = null, notice = null)
            runCatching { repository.saveIntents(selected.toList()) }
                .onSuccess { mutableState.value = mutableState.value.copy(saving = false, intents = it, notice = "Your intents are saved.") }
                .onFailure { mutableState.value = mutableState.value.copy(saving = false, error = it.message ?: "Could not save intents.") }
        }
    }

    fun connect(member: MemberCardDto) {
        viewModelScope.launch {
            mutableState.value = mutableState.value.copy(saving = true, error = null, notice = null)
            runCatching { repository.requestConnection(member.userId) }
                .onSuccess {
                    mutableState.value = mutableState.value.copy(saving = false, notice = "Connection request sent.")
                    loadConnections()
                }
                .onFailure { mutableState.value = mutableState.value.copy(saving = false, error = it.message ?: "Could not send request.") }
        }
    }

    private var discoveryQuery = Triple("", "", "")
    fun searchDiscover(query: String, skill: String = "", location: String = "") {
        discoveryQuery = Triple(query, skill, location)
        viewModelScope.launch {
            mutableState.value = mutableState.value.copy(saving = true, error = null)
            runCatching { repository.discover(query, skill.ifBlank { null }, location.ifBlank { null }) }
                .onSuccess { mutableState.value = mutableState.value.copy(saving = false, members = it) }
                .onFailure { mutableState.value = mutableState.value.copy(saving = false, error = it.message ?: "Search unavailable.") }
        }
    }
    fun viewMember(member: MemberCardDto) {
        mutableState.value = mutableState.value.copy(profileTarget = member, memberProfile = null, error = null)
        viewModelScope.launch {
            runCatching { repository.memberProfile(member.userId) }.onSuccess {
                if (mutableState.value.profileTarget?.userId == member.userId) mutableState.value = mutableState.value.copy(memberProfile = it)
            }.onFailure { mutableState.value = mutableState.value.copy(error = it.message ?: "Profile unavailable.") }
        }
    }
    fun closeMemberProfile() { mutableState.value = mutableState.value.copy(profileTarget = null, memberProfile = null, error = null) }
    fun loadProfilePrivacy() {
        viewModelScope.launch {
            runCatching { repository.profilePrivacy() }.onSuccess { mutableState.value = mutableState.value.copy(profilePrivacy = it.fields) }
                .onFailure { mutableState.value = mutableState.value.copy(error = it.message) }
        }
    }
    fun saveProfilePrivacy(fields: Map<String, String>) = mutate("Profile visibility saved.") {
        repository.saveProfilePrivacy(fields) to { s, v -> s.copy(profilePrivacy = v.fields) }
    }
    fun dismissMember(member: MemberCardDto) = mutate("Profile dismissed. You can undo this.") {
        repository.dismissMember(member.userId)
        member to { s, v -> s.copy(members = s.members.filterNot { it.userId == v.userId }, lastDismissed = v) }
    }
    fun undoDismissal() {
        val dismissed = mutableState.value.lastDismissed ?: return
        viewModelScope.launch {
            runCatching { repository.restoreMember(dismissed.userId) }.onSuccess {
                mutableState.value = mutableState.value.copy(lastDismissed = null)
                searchDiscover(discoveryQuery.first, discoveryQuery.second, discoveryQuery.third)
            }.onFailure { mutableState.value = mutableState.value.copy(error = it.message) }
        }
    }

    fun block(member: MemberCardDto) {
        viewModelScope.launch {
            mutableState.value = mutableState.value.copy(saving = true, error = null)
            runCatching { repository.blockMember(member.userId) }
                .onSuccess { mutableState.value = mutableState.value.copy(saving = false, members = mutableState.value.members.filterNot { it.userId == member.userId }, notice = "Member blocked.") }
                .onFailure { mutableState.value = mutableState.value.copy(saving = false, error = it.message ?: "Could not block member.") }
        }
    }

    fun report(member: MemberCardDto, reason: String = "OTHER", details: String? = null) {
        viewModelScope.launch {
            mutableState.value = mutableState.value.copy(saving = true, error = null)
            runCatching { repository.reportMember(member.userId, reason, details) }
                .onSuccess { mutableState.value = mutableState.value.copy(saving = false, notice = "Report submitted for review.") }
                .onFailure { mutableState.value = mutableState.value.copy(saving = false, error = it.message ?: "Could not send report.") }
        }
    }

    fun refreshConnections() = loadConnections()

    fun enablePushNotifications() {
        runCatching {
            val messaging = com.google.firebase.messaging.FirebaseMessaging.getInstance()
            messaging.isAutoInitEnabled = true
            messaging.token.addOnSuccessListener { token ->
                viewModelScope.launch {
                    runCatching { repository.registerPushDevice(token) }
                        .onSuccess { mutableState.value = mutableState.value.copy(notice = "Device registered for notifications.", error = null) }
                        .onFailure { mutableState.value = mutableState.value.copy(error = "Could not register notifications. Try again.") }
                }
            }.addOnFailureListener { mutableState.value = mutableState.value.copy(error = "Firebase registration unavailable. Try again.") }
        }.onFailure { mutableState.value = mutableState.value.copy(error = "Firebase is not configured for this build.") }
    }
    fun loadNotificationPreferences() {
        viewModelScope.launch {
            runCatching { repository.notificationPreferences() }.onSuccess {
                mutableState.value = mutableState.value.copy(notificationPreferences = it)
            }.onFailure { mutableState.value = mutableState.value.copy(error = it.message) }
        }
    }
    fun saveNotificationPreferences(value: com.bridge.core.network.NotificationPreferencesDto) = mutate("Notification preferences saved.") {
        repository.saveNotificationPreferences(value) to { s, v -> s.copy(notificationPreferences = v) }
    }
    fun loadNotifications() {
        viewModelScope.launch { runCatching { repository.loadNotifications() }.onSuccess { mutableState.value = mutableState.value.copy(notifications = it, error = null) }.onFailure { mutableState.value = mutableState.value.copy(error = it.message ?: "Could not load notifications.") } }
    }
    fun markNotificationRead(id: String) {
        viewModelScope.launch { runCatching { repository.markNotificationRead(id); repository.loadNotifications() }.onSuccess { mutableState.value = mutableState.value.copy(notifications = it) }.onFailure { mutableState.value = mutableState.value.copy(error = it.message ?: "Could not update notification.") } }
    }

    private fun loadConnections() {
        viewModelScope.launch {
            runCatching { repository.loadConnections() }
                .onSuccess { mutableState.value = mutableState.value.copy(connections = it) }
                .onFailure { mutableState.value = mutableState.value.copy(error = it.message ?: "Could not load connections.") }
        }
    }

    fun decide(request: ConnectionItemDto, accept: Boolean) {
        viewModelScope.launch {
            mutableState.value = mutableState.value.copy(saving = true, error = null, notice = null)
            runCatching { repository.decideConnection(request.id, accept) }
                .onSuccess {
                    mutableState.value = mutableState.value.copy(saving = false, notice = if (accept) "You are connected." else "Request declined.")
                    loadConnections()
                }
                .onFailure { mutableState.value = mutableState.value.copy(saving = false, error = it.message ?: "Could not update request.") }
        }
    }

    fun createCohort(name: String, topic: String, description: String, visibility: String = "PUBLIC", joinPolicy: String = "OPEN", onCreated: () -> Unit = {}) = mutate("Cohort created.") {
        repository.createCohort(name, topic, description, visibility, joinPolicy) to { s, v ->
            onCreated()
            s.copy(cohorts = (s.cohorts + v).distinctBy { it.id })
        }
    }
    fun joinCohort(cohort: CohortDto) = mutate(if (cohort.joinPolicy == "APPROVAL" && cohort.membershipStatus != "INVITED") "Join request submitted." else "Membership updated.") {
        repository.joinCohort(cohort.id)
        repository.loadCohorts() to { s, v -> s.copy(cohorts = v) }
    }
    private suspend fun refreshCohort(id: String) {
        val cohorts = repository.loadCohorts()
        val current = cohorts.find { it.id == id && it.joined }
        val posts = if (current != null) repository.loadCohortPosts(id) else emptyList()
        val members = if (current != null) repository.cohortMembers(id) else emptyList()
        val requests = if (current?.role == "MODERATOR") repository.cohortRequests(id) else emptyList()
        val audit = if (current?.role == "MODERATOR") repository.cohortAudit(id) else emptyList()
        mutableState.value = mutableState.value.copy(cohorts = cohorts)
        if (mutableState.value.selectedCohort?.id == id) mutableState.value = mutableState.value.copy(
            cohorts = cohorts, selectedCohort = current, cohortPosts = posts, cohortMembers = members,
            cohortRequests = requests, cohortAudit = audit, discussions = emptyMap())
    }
    fun selectCohort(cohort: CohortDto) {
        mutableState.value = mutableState.value.copy(selectedCohort = cohort, cohortPosts = emptyList(), cohortMembers = emptyList(), cohortRequests = emptyList(), cohortAudit = emptyList(), discussions = emptyMap(), error = null)
        viewModelScope.launch {
            runCatching { refreshCohort(cohort.id) }.onFailure { mutableState.value = mutableState.value.copy(error = it.message) }
        }
    }
    fun closeCohort() { mutableState.value = mutableState.value.copy(selectedCohort = null, cohortPosts = emptyList(), cohortMembers = emptyList(), cohortRequests = emptyList(), cohortAudit = emptyList(), discussions = emptyMap()) }
    fun postToCohort(cohort: CohortDto, body: String, onSent: () -> Unit = {}) {
        if (mutableState.value.saving) return
        viewModelScope.launch {
            mutableState.value = mutableState.value.copy(saving = true, error = null)
            runCatching { repository.createCohortPost(cohort.id, body); refreshCohort(cohort.id) }
                .onSuccess { onSent() }.onFailure { mutableState.value = mutableState.value.copy(error = it.message) }
            mutableState.value = mutableState.value.copy(saving = false)
        }
    }
    fun leaveCohort(cohort: CohortDto) = mutate("Cohort membership ended.") {
        repository.leaveCohort(cohort.id)
        refreshCohort(cohort.id)
        true to { s, _ -> s }
    }
    fun manageCohortMember(cohort: CohortDto, user: String, action: String) = mutate("Cohort membership updated.") {
        repository.manageCohortMember(cohort.id, user, action)
        refreshCohort(cohort.id)
        true to { s, _ -> s }
    }
    fun openContentReport(type: String, id: String) { mutableState.value = mutableState.value.copy(reportTarget = type to id, error = null) }
    fun closeContentReport() { if (!mutableState.value.saving) mutableState.value = mutableState.value.copy(reportTarget = null) }
    fun reportContent(type: String, id: String, reason: String, details: String?) = mutate("Report sent for review.") {
        repository.reportContent(type, id, reason, details)
        true to { s, _ -> s.copy(reportTarget = null) }
    }
    fun loadReviewReports(view: String = mutableState.value.reviewView, more: Boolean = false) {
        if (mutableState.value.reviewLoading || mutableState.value.saving) return
        val cursor = if (more) mutableState.value.reviewCursor ?: return else null
        mutableState.value = mutableState.value.copy(reviewLoading = true, reviewView = view, error = null,
            reviewReports = if (more) mutableState.value.reviewReports else emptyList(), reviewCursor = if (more) cursor else null)
        viewModelScope.launch {
            runCatching { repository.reviewReports(view, cursor) }
                .onSuccess { page -> mutableState.value = mutableState.value.copy(reviewLoading = false,
                    reviewReports = ((if (more) mutableState.value.reviewReports else emptyList()) + page.items).distinctBy { it.id }, reviewCursor = page.nextCursor) }
                .onFailure { mutableState.value = mutableState.value.copy(reviewLoading = false, error = it.message) }
        }
    }
    fun reviewDecision(id: String, outcome: String, note: String, onSaved: () -> Unit) = mutate("Review decision recorded.") {
        repository.reviewDecision(id, outcome, note)
        onSaved()
        val page = repository.reviewReports(mutableState.value.reviewView)
        page to { s, v -> s.copy(reviewReports = v.items, reviewCursor = v.nextCursor) }
    }
    fun openReviewEvidence(report: com.bridge.core.network.ReviewReportDto) {
        val attachment = report.attachment ?: return
        if (mutableState.value.evidenceLoading) return
        mutableState.value = mutableState.value.copy(evidenceLoading = true, error = null)
        viewModelScope.launch {
            runCatching { repository.reviewAttachment(report.id) }
                .onSuccess { bytes -> mutableState.value = mutableState.value.copy(evidenceLoading = false, evidencePreview = attachment to bytes) }
                .onFailure { mutableState.value = mutableState.value.copy(evidenceLoading = false, evidencePreview = null, error = it.message) }
        }
    }
    fun closeReviewEvidence() { mutableState.value = mutableState.value.copy(evidencePreview = null) }
    fun moderateCohortComment(cohort: CohortDto, comment: String, action: String, reason: String) = mutate("Comment moderation saved.") {
        repository.moderateCohortComment(cohort.id, comment, action, reason)
        refreshCohort(cohort.id)
        true to { s, _ -> s }
    }
    fun moderateCohortPost(cohort: CohortDto, post: String, action: String, reason: String) = mutate("Moderation action saved.") {
        repository.moderateCohortPost(cohort.id, post, action, reason)
        refreshCohort(cohort.id)
        true to { s, _ -> s }
    }
    fun loadDiscussion(id: String) {
        viewModelScope.launch {
            runCatching { repository.cohortDiscussion(id) }.onSuccess {
                mutableState.value = mutableState.value.copy(discussions = mutableState.value.discussions + (id to it))
            }.onFailure { mutableState.value = mutableState.value.copy(error = it.message) }
        }
    }
    fun commentOnPost(id: String, body: String, onSent: () -> Unit = {}) = mutate("Comment added.") {
        repository.commentOnCohort(id, body)
        val discussion = repository.cohortDiscussion(id)
        onSent()
        discussion to { s, v -> s.copy(discussions = s.discussions + (id to v)) }
    }
    fun reactToPost(id: String, reacted: Boolean) = mutate("Reaction updated.") {
        repository.reactToCohort(id, reacted)
        val discussion = repository.cohortDiscussion(id)
        discussion to { s, v -> s.copy(discussions = s.discussions + (id to v)) }
    }
    fun loadPodMembers(id: String) {
        viewModelScope.launch {
            runCatching { repository.podMembers(id) }
                .onSuccess { mutableState.value = mutableState.value.copy(podMembers = it) }
                .onFailure { mutableState.value = mutableState.value.copy(error = it.message) }
        }
    }
    fun managePodMember(id: String, user: String, action: String) = mutate("Pod membership updated.") {
        repository.managePodMember(id, user, action)
        val members = repository.podMembers(id)
        val pods = repository.loadPods()
        (members to pods) to { s, v ->
            s.copy(podMembers = v.first, pods = v.second, selectedPod = v.second.find { it.id == id })
        }
    }
    fun loadPodResources(id: String) {
        viewModelScope.launch {
            runCatching { repository.podResources(id) }
                .onSuccess { mutableState.value = mutableState.value.copy(podResources = it) }
                .onFailure { mutableState.value = mutableState.value.copy(error = it.message) }
        }
    }
    fun addPodResource(id: String, title: String, url: String) = mutate("Resource added.") {
        repository.addPodResource(id, title, url)
        repository.podResources(id) to { s, v -> s.copy(podResources = v) }
    }
    fun archivePod(id: String) = mutate("Pod archived.") {
        repository.archivePod(id)
        repository.loadPods() to { s, v -> s.copy(pods = v, selectedPod = null, podResources = emptyList()) }
    }
    fun loadPodInvitations() {
        viewModelScope.launch {
            runCatching { repository.loadPodInvitations() }
                .onSuccess { mutableState.value = mutableState.value.copy(podInvitations = it) }
                .onFailure { mutableState.value = mutableState.value.copy(error = it.message) }
        }
    }
    fun inviteToPod(podId: String, userId: String) = mutate("Invitation sent.") {
        repository.inviteToPod(podId, userId)
        true to { s, _ -> s }
    }
    fun decidePodInvitation(id: String, accept: Boolean) = mutate("Invitation updated.") {
        repository.decidePodInvitation(id, accept)
        val invitations = repository.loadPodInvitations()
        val pods = repository.loadPods()
        (invitations to pods) to { s, v -> s.copy(podInvitations = v.first, pods = v.second) }
    }
    fun createPod(name: String, goal: String, discoverable: Boolean) = mutate("Your Pod is ready.") { repository.createPod(name, goal, discoverable); repository.loadPods() to { s, v -> s.copy(pods = v) } }
    fun joinPod(pod: PodDto) = mutate("You joined ${pod.name}.") { repository.joinPod(pod.id); repository.loadPods() to { s, v -> s.copy(pods = v) } }
    private var chatVisible = false
    fun setChatVisible(visible: Boolean) { chatVisible = visible }
    private var liveJob: kotlinx.coroutines.Job? = null
    fun startChatLive() {
        if (liveJob?.isActive == true) return
        liveJob = viewModelScope.launch {
            var backoff = 1000L
            while (kotlinx.coroutines.currentCoroutineContext().isActive) {
                try {
                    repository.chatEvents().collect { sync ->
                        mutableState.value = mutableState.value.copy(liveConnected = true)
                        backoff = 1000L
                        if (sync) {
                            val conversations = repository.loadConversations()
                            mutableState.value = mutableState.value.copy(conversations = conversations)
                            mutableState.value.selectedConversation?.let { refreshChat(it) }
                        }
                    }
                } catch (cancel: kotlinx.coroutines.CancellationException) { throw cancel }
                catch (_: Exception) { }
                mutableState.value = mutableState.value.copy(liveConnected = false)
                kotlinx.coroutines.delay(backoff)
                backoff = (backoff * 2).coerceAtMost(30000L)
            }
        }
    }
    fun stopChatLive() { liveJob?.cancel(); liveJob = null; mutableState.value = mutableState.value.copy(liveConnected = false) }
    private suspend fun refreshChat(conversation: ConversationDto) {
        val messages = repository.loadConversationMessages(conversation.id)
        if (mutableState.value.selectedConversation?.id != conversation.id) return
        val merged = (mutableState.value.messages + messages).associateBy { it.id }.values.sortedBy { it.createdAt }
        mutableState.value = mutableState.value.copy(messages = merged)
        if (chatVisible) messages.lastOrNull()?.let { repository.markChatRead(conversation.id, it.id) }
        val conversations = repository.loadConversations()
        mutableState.value = mutableState.value.copy(conversations = conversations)
    }
    fun loadOlderMessages(conversation: ConversationDto) {
        val before = mutableState.value.messages.firstOrNull()?.createdAt ?: return
        viewModelScope.launch {
            runCatching { repository.loadConversationMessages(conversation.id, before) }.onSuccess { older ->
                if (mutableState.value.selectedConversation?.id == conversation.id) {
                    mutableState.value = mutableState.value.copy(messages = (older + mutableState.value.messages).distinctBy { it.id },
                        notice = if (older.isEmpty()) "No earlier messages." else null)
                }
            }.onFailure { mutableState.value = mutableState.value.copy(error = it.message) }
        }
    }
    fun closeConversation() {
        mutableState.value = mutableState.value.copy(selectedConversation = null, messages = emptyList())
    }
    fun selectConversation(conversation: ConversationDto) {
        mutableState.value = mutableState.value.copy(selectedConversation = conversation, messages = emptyList(), error = null)
        viewModelScope.launch {
            runCatching { refreshChat(conversation) }.onFailure { mutableState.value = mutableState.value.copy(error = it.message) }
        }
    }
    fun sendDirect(conversation: ConversationDto, body: String, onSent: () -> Unit = {}) {
        if (mutableState.value.chatSending) return
        viewModelScope.launch {
            mutableState.value = mutableState.value.copy(chatSending = true, error = null)
            runCatching { repository.sendDirectMessage(conversation.memberId, body); refreshChat(conversation) }
                .onSuccess { onSent() }
                .onFailure { mutableState.value = mutableState.value.copy(error = it.message ?: "Message could not be sent. Retry shortly.") }
            mutableState.value = mutableState.value.copy(chatSending = false)
        }
    }
    fun sendAttachment(conversation: ConversationDto, uri: android.net.Uri, context: android.content.Context) {
        if (mutableState.value.chatSending) return
        viewModelScope.launch {
            mutableState.value = mutableState.value.copy(chatSending = true, error = null)
            runCatching {
                val data = kotlinx.coroutines.withContext(kotlinx.coroutines.Dispatchers.IO) {
                    context.contentResolver.openInputStream(uri)?.use { input ->
                        val output = java.io.ByteArrayOutputStream()
                        val buffer = ByteArray(8192)
                        while (true) {
                            val count = input.read(buffer)
                            if (count < 0) break
                            require(output.size() + count <= 2 * 1024 * 1024) { "Maximum attachment size is 2 MiB" }
                            output.write(buffer, 0, count)
                        }
                        output.toByteArray()
                    } ?: error("File unavailable")
                }
                require(data.size <= 2 * 1024 * 1024) { "Maximum attachment size is 2 MiB" }
                val name = context.contentResolver.query(uri, arrayOf(android.provider.OpenableColumns.DISPLAY_NAME), null, null, null)?.use {
                    if (it.moveToFirst()) it.getString(0) else null
                } ?: "attachment"
                repository.sendChatAttachment(conversation, name, data)
                refreshChat(conversation)
            }.onFailure { mutableState.value = mutableState.value.copy(error = it.message ?: "Attachment could not be sent.") }
            mutableState.value = mutableState.value.copy(chatSending = false)
        }
    }
    fun openAttachment(attachment: com.bridge.core.network.ChatAttachmentDto, context: android.content.Context) {
        viewModelScope.launch {
            runCatching {
                val data = repository.downloadChatAttachment(attachment.id)
                val directory = java.io.File(context.cacheDir, "chat").apply { mkdirs() }
                directory.listFiles()?.forEach { it.delete() }
                val file = java.io.File(directory, attachment.id + when (attachment.contentType) { "image/png" -> ".png"; "image/jpeg" -> ".jpg"; else -> ".pdf" })
                kotlinx.coroutines.withContext(kotlinx.coroutines.Dispatchers.IO) { file.writeBytes(data) }
                val uri = androidx.core.content.FileProvider.getUriForFile(context, context.packageName + ".files", file)
                context.startActivity(android.content.Intent.createChooser(android.content.Intent(android.content.Intent.ACTION_VIEW).apply {
                    setDataAndType(uri, attachment.contentType)
                    addFlags(android.content.Intent.FLAG_GRANT_READ_URI_PERMISSION)
                }, "Open attachment"))
            }.onFailure { mutableState.value = mutableState.value.copy(error = it.message ?: "No viewer is available.") }
        }
    }
    fun closePod() {
        mutableState.value = mutableState.value.copy(selectedPod = null, messages = emptyList())
    }
    fun selectPod(pod: PodDto) {
        mutableState.value = mutableState.value.copy(selectedPod = pod, messages = emptyList(), error = null)
        viewModelScope.launch { runCatching { repository.loadPodMessages(pod.id) }.onSuccess { mutableState.value = mutableState.value.copy(messages = it) }.onFailure { mutableState.value = mutableState.value.copy(error = it.message) } }
    }
    fun sendPod(pod: PodDto, body: String) {
        viewModelScope.launch { runCatching { repository.sendPodMessage(pod.id, body) }.onSuccess { selectPod(pod) }.onFailure { mutableState.value = mutableState.value.copy(error = it.message) } }
    }
    fun requestDeletionCode() = mutate("Confirmation code sent.") {
        repository.deletionChallenge()
        true to { s, v -> s.copy(deletionCodeSent = v) }
    }
    fun confirmDeletion(code: String) = mutate("Account access revoked.") {
        repository.confirmDeletion(code)
        true to { s, v -> s.copy(deletionConfirmed = v) }
    }
    fun loadExports() = mutate("Exports refreshed.") {
        repository.loadExports() to { s, v -> s.copy(exports = v) }
    }
    fun requestExport() = mutate("Export requested.") {
        repository.requestExport()
        repository.loadExports() to { s, v -> s.copy(exports = v) }
    }
    fun downloadExport(id: String) = mutate("Export ready to share.") {
        repository.downloadExport(id) to { s, v -> s.copy(exportContent = v) }
    }
    fun clearExportContent() { mutableState.value = mutableState.value.copy(exportContent = null) }

    fun loadReferralPreferences() {
        viewModelScope.launch {
            runCatching { repository.loadReferralPreferences() }
                .onSuccess { mutableState.value = mutableState.value.copy(referralPreferences = it, error = null) }
                .onFailure { mutableState.value = mutableState.value.copy(error = it.message ?: "Could not load preferences.") }
        }
    }
    fun saveReferralPreferences(accepts: Boolean, cap: Int?) = mutate("Referral preferences saved.") {
        repository.saveReferralPreferences(ReferralPreferencesDto(accepts, cap)) to { s, v -> s.copy(referralPreferences = v) }
    }
    fun withdrawReferral(id: String) = mutate("Referral request withdrawn. Lifetime quota is unchanged.") {
        repository.withdrawReferral(id)
        repository.loadReferrals() to { s, v -> s.copy(referrals = v) }
    }
    fun decideReferral(id: String, accepted: Boolean) = mutate("Referral response saved.") {
        repository.decideReferral(id, accepted)
        repository.loadReferrals() to { s, v -> s.copy(referrals = v) }
    }

    fun createReferral(recipient: ConnectionItemDto, company: String, role: String, message: String) = mutate("Referral request sent.") { repository.createReferral(recipient.memberId, company, role, message); val referrals = repository.loadReferrals(); val quota = repository.loadReferralQuota(); (referrals to quota) to { s, v -> s.copy(referrals = v.first, referralQuota = v.second) } }

    private fun loadConversations() { viewModelScope.launch { runCatching { repository.loadConversations() }.onSuccess { mutableState.value = mutableState.value.copy(conversations = it) } } }

    private fun <T> mutate(notice: String, work: suspend () -> Pair<T, (CommunityState, T) -> CommunityState>) {
        viewModelScope.launch {
            mutableState.value = mutableState.value.copy(saving = true, error = null, notice = null)
            runCatching { work() }.onSuccess { (value, update) -> mutableState.value = update(mutableState.value, value).copy(saving = false, notice = notice) }
                .onFailure { mutableState.value = mutableState.value.copy(saving = false, error = it.message ?: "Bridge could not save this change.") }
        }
    }
}
