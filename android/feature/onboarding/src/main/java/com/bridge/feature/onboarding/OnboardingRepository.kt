package com.bridge.feature.onboarding

import com.bridge.core.datastore.SecureSessionStore
import com.bridge.core.datastore.StoredBridgeSession
import com.bridge.core.network.BridgeAuthApi
import com.bridge.core.network.BridgeScoreDto
import com.bridge.core.network.ConsentPolicyDto
import com.bridge.core.network.ConsentUpdateDto
import com.bridge.core.network.OnboardingStatusDto
import com.bridge.core.network.ProfileDto
import com.bridge.core.network.PassportDto
import com.bridge.core.network.RefreshDto
import com.bridge.core.network.IntentDto
import com.bridge.core.network.IntentSelectionDto
import com.bridge.core.network.MemberCardDto
import com.bridge.core.network.ConnectionItemDto
import com.bridge.core.network.ConnectionRequestDto
import com.bridge.core.network.ConnectionDecisionDto
import com.bridge.core.network.CohortDto
import com.bridge.core.network.CohortCreateDto
import com.bridge.core.network.CohortPostDto
import com.bridge.core.network.CohortPostCreateDto
import com.bridge.core.network.PodDto
import com.bridge.core.network.PodCreateDto
import com.bridge.core.network.MessageItemDto
import com.bridge.core.network.MessageCreateDto
import com.bridge.core.network.ConversationDto
import com.bridge.core.network.ReferralQuotaDto
import com.bridge.core.network.DeletionCodeDto
import com.bridge.core.network.PodInvitationDto
import com.bridge.core.network.ExportJobDto
import com.bridge.core.network.ReferralPreferencesDto
import com.bridge.core.network.ReferralDto
import com.bridge.core.network.ReferralCreateDto
import com.bridge.core.network.ReferralDecisionDto
import com.bridge.core.network.MemberReportDto
import com.bridge.core.network.NotificationDto
import kotlinx.coroutines.channels.awaitClose
import okhttp3.RequestBody.Companion.toRequestBody
import okhttp3.MediaType.Companion.toMediaType
import javax.inject.Inject
import javax.inject.Singleton
import retrofit2.HttpException

@Singleton
class OnboardingRepository @Inject constructor(
    private val api: BridgeAuthApi,
    private val sessionStore: SecureSessionStore,
    @javax.inject.Named("bridgeApiBaseUrl") private val apiBaseUrl: String,
) {
    private val liveClient = okhttp3.OkHttpClient.Builder().pingInterval(20, java.util.concurrent.TimeUnit.SECONDS).build()

    suspend fun chatEvents(): kotlinx.coroutines.flow.Flow<Boolean> {
        authorized { api.currentUser(it) }
        val current = sessionStore.read() ?: error("Sign in to continue.")
        val url = apiBaseUrl.replaceFirst("https://", "wss://").replaceFirst("http://", "ws://") + "api/v1/chat/live"
        return kotlinx.coroutines.flow.callbackFlow {
            val socket = liveClient.newWebSocket(okhttp3.Request.Builder().url(url)
                .header("Authorization", "Bearer " + current.accessToken).build(), object : okhttp3.WebSocketListener() {
                override fun onOpen(webSocket: okhttp3.WebSocket, response: okhttp3.Response) { trySend(false) }
                override fun onMessage(webSocket: okhttp3.WebSocket, text: String) {
                    if (text.contains("sync")) trySend(true)
                }
                override fun onFailure(webSocket: okhttp3.WebSocket, t: Throwable, response: okhttp3.Response?) { close(t) }
                override fun onClosed(webSocket: okhttp3.WebSocket, code: Int, reason: String) { close() }
                override fun onClosing(webSocket: okhttp3.WebSocket, code: Int, reason: String) { webSocket.close(code, reason); close() }
            })
            awaitClose { socket.cancel() }
        }
    }
    suspend fun markChatRead(id: String, messageId: String) = authorized {
        api.markChatRead(it, id, com.bridge.core.network.ChatReadDto(messageId))
    }
    suspend fun sendChatAttachment(conversation: ConversationDto, name: String, data: ByteArray) = authorized {
        val uploaded = api.uploadChatAttachment(it, conversation.id, name, data.toRequestBody("application/octet-stream".toMediaType()))
        api.sendDirectMessage(it, conversation.memberId, MessageCreateDto("", uploaded.id))
    }
    suspend fun downloadChatAttachment(id: String): ByteArray = authorized {
        api.downloadChatAttachment(it, id).use { response -> response.bytes() }
    }

    suspend fun loadProfile(): ProfileDto = authorized(api::profile)

    suspend fun loadStatus(): OnboardingStatusDto = authorized(api::onboardingStatus)

    suspend fun loadPolicies(): List<ConsentPolicyDto> = authorized(api::consentPolicies)

    suspend fun saveProfile(profile: ProfileDto): ProfileDto =
        authorized { api.saveProfile(it, profile.toUpdateRequest()) }

    suspend fun confirmProfile(): ProfileDto = authorized(api::confirmProfile)

    suspend fun loadPassport(): PassportDto = authorized(api::passport)

    suspend fun loadBridgeScore(): BridgeScoreDto = authorized(api::bridgeScore)

    suspend fun loadIntents(): List<IntentDto> = authorized(api::intents)

    suspend fun saveIntents(ids: List<String>): List<IntentDto> =
        authorized { api.saveIntents(it, IntentSelectionDto(ids)) }

    suspend fun discover(query: String? = null, skill: String? = null, location: String? = null): List<MemberCardDto> = authorized { api.discover(it, query, skill, location) }

    suspend fun profilePrivacy() = authorized(api::profilePrivacy)
    suspend fun saveProfilePrivacy(fields: Map<String, String>) = authorized { api.saveProfilePrivacy(it, com.bridge.core.network.ProfilePrivacyDto(fields)) }
    suspend fun memberProfile(id: String) = authorized { api.memberProfile(it, id) }
    suspend fun dismissMember(id: String) = authorized { api.dismissMember(it, id) }
    suspend fun restoreMember(id: String) = authorized { api.restoreMember(it, id) }
    suspend fun loadConnections(): List<ConnectionItemDto> = authorized(api::connections)

    suspend fun requestConnection(memberId: String) = authorized {
        api.requestConnection(it, ConnectionRequestDto(memberId))
    }

    suspend fun decideConnection(requestId: String, accepted: Boolean) = authorized {
        api.decideConnection(it, requestId, ConnectionDecisionDto(if (accepted) "ACCEPTED" else "DECLINED"))
    }

    suspend fun loadCohorts(): List<CohortDto> = authorized(api::cohorts)
    suspend fun createCohort(name: String, topic: String, description: String, visibility: String = "PUBLIC", joinPolicy: String = "OPEN") = authorized {
        api.createCohort(it, CohortCreateDto(name, topic, description, visibility, joinPolicy))
    }
    suspend fun joinCohort(id: String) = authorized { api.joinCohort(it, id) }
    suspend fun leaveCohort(id: String) = authorized { api.leaveCohort(it, id) }
    suspend fun cohortMembers(id: String) = authorized { api.cohortMembers(it, id) }
    suspend fun cohortRequests(id: String) = authorized { api.cohortRequests(it, id) }
    suspend fun cohortAudit(id: String) = authorized { api.cohortAudit(it, id) }
    suspend fun manageCohortMember(id: String, user: String, action: String) = authorized { api.manageCohortMember(it, id, user, com.bridge.core.network.CohortActionDto(action)) }
    suspend fun reviewerAccess() = authorized { api.reviewerAccess(it) }
    suspend fun reviewReports(view: String = "OPEN", cursor: String? = null) = authorized { api.reviewReports(it, view, cursor) }
    suspend fun reviewAttachment(id: String): ByteArray = authorized { api.reviewAttachment(it, id).use { response -> response.bytes() } }
    suspend fun reviewDecision(id: String, outcome: String, note: String) = authorized { api.reviewDecision(it, id, com.bridge.core.network.ReviewDecisionDto(outcome, note)) }
    suspend fun reportContent(type: String, id: String, reason: String, details: String?) = authorized { api.reportContent(it, com.bridge.core.network.ContentReportDto(type, id, reason, details)) }
    suspend fun moderateCohortComment(id: String, comment: String, action: String, reason: String) = authorized { api.moderateCohortComment(it, id, comment, com.bridge.core.network.CohortActionDto(action, reason)) }
    suspend fun moderateCohortPost(id: String, post: String, action: String, reason: String) = authorized { api.moderateCohortPost(it, id, post, com.bridge.core.network.CohortActionDto(action, reason)) }
    suspend fun loadCohortPosts(id: String): List<CohortPostDto> = authorized { api.cohortPosts(it, id) }
    suspend fun createCohortPost(id: String, body: String): CohortPostDto = authorized { api.createCohortPost(it, id, CohortPostCreateDto(body)) }
    suspend fun cohortDiscussion(id: String) = authorized { api.cohortDiscussion(it, id) }
    suspend fun commentOnCohort(id: String, body: String) = authorized { api.commentOnCohort(it, id, CohortPostCreateDto(body)) }
    suspend fun reactToCohort(id: String, reacted: Boolean) = authorized {
        api.reactToCohort(it, id, com.bridge.core.network.ReactionDto(reacted))
    }
    suspend fun podMembers(id: String) = authorized { api.podMembers(it, id) }
    suspend fun managePodMember(id: String, user: String, action: String) = authorized {
        api.managePodMember(it, id, user, action)
    }
    suspend fun podResources(id: String) = authorized { api.podResources(it, id) }
    suspend fun addPodResource(id: String, title: String, url: String) = authorized {
        api.addPodResource(it, id, com.bridge.core.network.PodResourceCreateDto(title, url))
    }
    suspend fun archivePod(id: String) = authorized { api.archivePod(it, id) }
    suspend fun loadPodInvitations(): List<PodInvitationDto> = authorized(api::podInvitations)
    suspend fun inviteToPod(podId: String, userId: String) = authorized { api.inviteToPod(it, podId, userId) }
    suspend fun decidePodInvitation(id: String, accept: Boolean) = authorized {
        api.decidePodInvitation(it, id, com.bridge.core.network.ReferralDecisionDto(if (accept) "ACCEPTED" else "DECLINED"))
    }
    suspend fun loadPods(): List<PodDto> = authorized(api::pods)
    suspend fun createPod(name: String, goal: String, discoverable: Boolean) = authorized {
        api.createPod(it, PodCreateDto(name = name, goal = goal, discoverable = discoverable))
    }
    suspend fun joinPod(id: String) = authorized { api.joinPod(it, id) }
    suspend fun loadPodMessages(id: String): List<MessageItemDto> = authorized { api.podMessages(it, id) }
    suspend fun sendPodMessage(id: String, body: String): MessageItemDto = authorized { api.sendPodMessage(it, id, MessageCreateDto(body)) }
    suspend fun loadConversations(): List<ConversationDto> = authorized(api::conversations)
    suspend fun loadConversationMessages(id: String, before: String? = null): List<MessageItemDto> = authorized { api.conversationMessages(it, id, before) }
    suspend fun sendDirectMessage(memberId: String, body: String): MessageItemDto = authorized { api.sendDirectMessage(it, memberId, MessageCreateDto(body)) }
    suspend fun deletionChallenge() = authorized(api::deletionChallenge)
    suspend fun confirmDeletion(code: String) = authorized { api.confirmDeletion(it, DeletionCodeDto(code)) }
    suspend fun requestExport(): ExportJobDto = authorized(api::requestExport)
    suspend fun loadExports(): List<ExportJobDto> = authorized(api::exports)
    suspend fun downloadExport(id: String): String = authorized { authorization ->
        val token = api.exportToken(authorization, id)
        api.downloadExport(authorization, id, token).toString()
    }
    suspend fun loadReferralPreferences(): ReferralPreferencesDto = authorized(api::referralPreferences)
    suspend fun saveReferralPreferences(body: ReferralPreferencesDto): ReferralPreferencesDto =
        authorized { api.saveReferralPreferences(it, body) }
    suspend fun loadReferralQuota(): ReferralQuotaDto = authorized(api::referralQuota)
    suspend fun loadReferrals(): List<ReferralDto> = authorized(api::referrals)
    suspend fun createReferral(recipientId: String, company: String, role: String, message: String) = authorized {
        api.createReferral(it, ReferralCreateDto(recipientId, company, role, message))
    }
    suspend fun withdrawReferral(id: String) = authorized { api.withdrawReferral(it, id) }
    suspend fun decideReferral(id: String, accepted: Boolean) = authorized {
        api.decideReferral(it, id, ReferralDecisionDto(if (accepted) "ACCEPTED" else "DECLINED"))
    }
    suspend fun blockMember(id: String) = authorized { api.blockMember(it, id) }
    suspend fun reportMember(id: String, reason: String, details: String?) = authorized { api.reportMember(it, id, MemberReportDto(reason, details)) }
    suspend fun notificationPreferences() = authorized(api::notificationPreferences)
    suspend fun saveNotificationPreferences(body: com.bridge.core.network.NotificationPreferencesDto) = authorized { api.saveNotificationPreferences(it, body) }
    suspend fun registerPushDevice(token: String) = authorized { api.registerPushDevice(it, com.bridge.core.network.PushDeviceDto(token)) }
    suspend fun loadNotifications(): List<NotificationDto> = authorized(api::notifications)
    suspend fun markNotificationRead(id: String) = authorized { api.markNotificationRead(it, id) }

    suspend fun recordConsents(
        acceptTerms: Boolean,
        acceptPrivacy: Boolean,
        providers: List<String>,
        resumeProcessing: Boolean,
    ) = authorized {
        api.recordConsents(
            it,
            ConsentUpdateDto(
                acceptTerms = acceptTerms,
                acceptPrivacy = acceptPrivacy,
                providerData = providers,
                resumeProcessing = resumeProcessing,
            ),
        )
    }

    private suspend fun <T> authorized(call: suspend (authorization: String) -> T): T {
        val current = sessionStore.read() ?: error("Sign in to continue.")
        return try {
            call("Bearer ${current.accessToken}")
        } catch (error: HttpException) {
            if (error.code() != 401) throw error
            val refreshed = api.refresh(RefreshDto(current.refreshToken))
            val saved = persist(refreshed)
            call("Bearer ${saved.accessToken}")
        }
    }

    private suspend fun persist(session: com.bridge.core.network.SessionDto): StoredBridgeSession {
        sessionStore.save(
            accessToken = session.accessToken,
            refreshToken = session.refreshToken,
            expiresInSeconds = session.expiresIn,
            userId = session.userId,
            onboardingComplete = session.onboardingComplete,
            localDemo = session.localDemo,
        )
        return sessionStore.read() ?: error("Could not persist the Bridge session securely.")
    }
}
