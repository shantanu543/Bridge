package com.bridge.core.network

import kotlinx.serialization.SerialName
import kotlinx.serialization.Serializable
import retrofit2.http.Body
import retrofit2.http.GET
import retrofit2.http.POST
import retrofit2.http.PUT
import retrofit2.http.Header

@Serializable
data class GithubStartDto(@SerialName("challenge_id") val challengeId: String,
    @SerialName("polling_secret") val pollingSecret: String,
    @SerialName("authorization_url") val authorizationUrl: String)

@Serializable
data class GithubCompleteDto(@SerialName("challenge_id") val challengeId: String,
    @SerialName("polling_secret") val pollingSecret: String)

@Serializable
data class GithubResultDto(val status: String, val session: SessionDto? = null)

@Serializable
data class GoogleChallengeDto(
    @SerialName("challenge_id") val challengeId: String,
    val nonce: String,
)

@Serializable
data class GoogleExchangeRequest(
    @SerialName("challenge_id") val challengeId: String,
    @SerialName("id_token") val idToken: String,
    @SerialName("device_label") val deviceLabel: String,
)

@Serializable
data class SessionDto(
    @SerialName("access_token") val accessToken: String,
    @SerialName("refresh_token") val refreshToken: String,
    @SerialName("expires_in") val expiresIn: Long,
    @SerialName("user_id") val userId: String,
    @SerialName("onboarding_complete") val onboardingComplete: Boolean,
    @SerialName("local_demo") val localDemo: Boolean = false,
)

@Serializable
data class RefreshDto(
    @SerialName("refresh_token") val refreshToken: String,
)

@Serializable
data class EmailRegistrationDto(
    val email: String,
    val password: String,
)

@Serializable
data class EmailLoginDto(
    val email: String,
    val password: String,
    @SerialName("device_label") val deviceLabel: String,
)

@Serializable
data class EmailVerificationDto(
    val email: String,
    val code: String,
    @SerialName("device_label") val deviceLabel: String,
)

@Serializable
data class PasswordResetDto(val email: String)

@Serializable
data class PasswordResetConfirmDto(
    val email: String,
    val code: String,
    @SerialName("new_password") val newPassword: String,
)

@Serializable
data class AuthNoticeDto(
    val message: String,
    @SerialName("verification_required") val verificationRequired: Boolean = false,
)

@Serializable
data class CurrentUserDto(
    val id: String,
    val email: String? = null,
    @SerialName("email_verified") val emailVerified: Boolean,
    @SerialName("account_status") val accountStatus: String,
    @SerialName("created_at") val createdAt: String? = null,
)

@Serializable
data class WorkExperienceDto(
    val role: String,
    val company: String,
    val location: String? = null,
    @SerialName("start_date") val startDate: String? = null,
    @SerialName("end_date") val endDate: String? = null,
    @SerialName("is_current") val isCurrent: Boolean = false,
    val description: String? = null,
)

@Serializable
data class EducationDto(
    val institution: String,
    val qualification: String? = null,
    @SerialName("field_of_study") val fieldOfStudy: String? = null,
    @SerialName("start_year") val startYear: Int? = null,
    @SerialName("end_year") val endYear: Int? = null,
)

@Serializable
data class PortfolioLinkDto(val label: String, val url: String)

@Serializable
data class ProfileUpdateDto(
    @SerialName("full_name") val fullName: String? = null,
    val headline: String? = null,
    @SerialName("current_role") val currentRole: String? = null,
    @SerialName("current_company") val currentCompany: String? = null,
    val summary: String? = null,
    @SerialName("years_experience") val yearsExperience: Int? = null,
    val location: String? = null,
    val timezone: String? = null,
    val visibility: String = "private",
    @SerialName("work_history") val workHistory: List<WorkExperienceDto> = emptyList(),
    val education: List<EducationDto> = emptyList(),
    val skills: List<String> = emptyList(),
    val projects: List<Map<String, String>> = emptyList(),
    val achievements: List<Map<String, String>> = emptyList(),
    val certifications: List<Map<String, String>> = emptyList(),
    @SerialName("portfolio_links") val portfolioLinks: List<PortfolioLinkDto> = emptyList(),
)

@Serializable
data class ProfileFieldSourceDto(
    @SerialName("field_key") val fieldKey: String,
    @SerialName("source_type") val sourceType: String,
    @SerialName("imported_at") val importedAt: String? = null,
    @SerialName("user_confirmed") val userConfirmed: Boolean,
    val visibility: String,
)

@Serializable
data class ProfileDto(
    @SerialName("user_id") val userId: String,
    @SerialName("full_name") val fullName: String? = null,
    val headline: String? = null,
    @SerialName("current_role") val currentRole: String? = null,
    @SerialName("current_company") val currentCompany: String? = null,
    val summary: String? = null,
    @SerialName("years_experience") val yearsExperience: Int? = null,
    val location: String? = null,
    val timezone: String? = null,
    @SerialName("work_history") val workHistory: List<WorkExperienceDto> = emptyList(),
    val education: List<EducationDto> = emptyList(),
    val skills: List<String> = emptyList(),
    val projects: List<Map<String, String>> = emptyList(),
    val achievements: List<Map<String, String>> = emptyList(),
    val certifications: List<Map<String, String>> = emptyList(),
    @SerialName("portfolio_links") val portfolioLinks: List<PortfolioLinkDto> = emptyList(),
    val visibility: String,
    @SerialName("confirmed_at") val confirmedAt: String? = null,
    @SerialName("published_at") val publishedAt: String? = null,
    @SerialName("updated_at") val updatedAt: String,
    val provenance: List<ProfileFieldSourceDto> = emptyList(),
) {
    fun toUpdateRequest() = ProfileUpdateDto(
        fullName = fullName,
        headline = headline,
        currentRole = currentRole,
        currentCompany = currentCompany,
        summary = summary,
        yearsExperience = yearsExperience,
        location = location,
        timezone = timezone,
        visibility = visibility,
        workHistory = workHistory,
        education = education,
        skills = skills,
        projects = projects,
        achievements = achievements,
        certifications = certifications,
        portfolioLinks = portfolioLinks,
    )
}

@Serializable
data class OnboardingStatusDto(
    @SerialName("account_created") val accountCreated: Boolean,
    @SerialName("required_consents_recorded") val requiredConsentsRecorded: Boolean,
    @SerialName("profile_started") val profileStarted: Boolean,
    @SerialName("profile_confirmed") val profileConfirmed: Boolean,
    @SerialName("profile_published") val profilePublished: Boolean,
    @SerialName("connected_sources") val connectedSources: List<String>,
)

@Serializable
data class ConsentPolicyDto(
    @SerialName("policy_type") val policyType: String,
    val version: String,
    val url: String,
)

@Serializable
data class ConsentUpdateDto(
    @SerialName("accept_terms") val acceptTerms: Boolean,
    @SerialName("accept_privacy") val acceptPrivacy: Boolean,
    @SerialName("provider_data") val providerData: List<String> = emptyList(),
    @SerialName("resume_processing") val resumeProcessing: Boolean = false,
)

@Serializable
data class ConsentReceiptDto(
    @SerialName("policy_type") val policyType: String,
    @SerialName("policy_version") val policyVersion: String,
    @SerialName("accepted_at") val acceptedAt: String,
    val provider: String? = null,
)

@Serializable
data class BridgeScoreDto(
    val state: String,
    val score: Int? = null,
    @SerialName("calculated_at") val calculatedAt: String? = null,
    val suggestions: List<String> = emptyList(),
    @SerialName("verification_state") val verificationState: String,
)

@Serializable
data class PassportDto(
    @SerialName("full_name") val fullName: String? = null,
    val headline: String? = null,
    @SerialName("current_role") val currentRole: String? = null,
    @SerialName("current_company") val currentCompany: String? = null,
    val summary: String? = null,
    @SerialName("years_experience") val yearsExperience: Int? = null,
    val skills: List<String> = emptyList(),
    @SerialName("work_history") val workHistory: List<WorkExperienceDto> = emptyList(),
    val education: List<EducationDto> = emptyList(),
    val projects: List<Map<String, String>> = emptyList(),
    val achievements: List<Map<String, String>> = emptyList(),
    @SerialName("portfolio_links") val portfolioLinks: List<PortfolioLinkDto> = emptyList(),
    val score: BridgeScoreDto,
    @SerialName("is_private_preview") val isPrivatePreview: Boolean = true,
)

@Serializable
data class IntentDto(val id: String, val slug: String, val label: String, val selected: Boolean = false)

@Serializable
data class IntentSelectionDto(@SerialName("intent_ids") val intentIds: List<String>)

@Serializable
data class ProfilePrivacyDto(val fields: Map<String, String>)

@Serializable
data class MemberProfileDto(
    @SerialName("user_id") val userId: String,
    @SerialName("full_name") val fullName: String? = null,
    val headline: String? = null, val summary: String? = null,
    val location: String? = null,
    @SerialName("current_role") val currentRole: String? = null,
    @SerialName("current_company") val currentCompany: String? = null,
    val skills: List<String> = emptyList(), val intents: List<String> = emptyList(),
    @SerialName("work_history") val workHistory: List<WorkExperienceDto> = emptyList(),
    val education: List<EducationDto> = emptyList(),
    val projects: List<Map<String, String>> = emptyList(),
    val achievements: List<Map<String, String>> = emptyList(),
    @SerialName("portfolio_links") val portfolioLinks: List<PortfolioLinkDto> = emptyList(),
)

@Serializable
data class MemberCardDto(
    @SerialName("user_id") val userId: String,
    @SerialName("full_name") val fullName: String,
    val headline: String? = null,
    val location: String? = null,
    val skills: List<String> = emptyList(),
    val intents: List<String> = emptyList(),
    val relationship: String? = null,
)

@Serializable
data class ConnectionRequestDto(@SerialName("recipient_id") val recipientId: String, val note: String? = null)

@Serializable
data class ConnectionStatusDto(val id: String, val status: String)

@Serializable
data class ConnectionItemDto(
    val id: String,
    @SerialName("member_id") val memberId: String,
    @SerialName("full_name") val fullName: String,
    val status: String,
    val incoming: Boolean,
)

@Serializable
data class ConnectionDecisionDto(val decision: String)

@Serializable
data class CohortDto(val id: String, val name: String, val topic: String, val description: String, val members: Int, val joined: Boolean,
    val visibility: String = "PUBLIC", @SerialName("join_policy") val joinPolicy: String = "OPEN",
    @SerialName("membership_status") val membershipStatus: String? = null,
    val role: String? = null, @SerialName("is_owner") val isOwner: Boolean = false)

@Serializable
data class CohortCreateDto(val name: String, val topic: String, val description: String,
    val visibility: String = "PUBLIC", @SerialName("join_policy") val joinPolicy: String = "OPEN")

@Serializable
data class CohortMemberDto(@SerialName("user_id") val userId: String, val name: String, val role: String, @SerialName("is_owner") val isOwner: Boolean = false, @SerialName("is_self") val isSelf: Boolean = false)

@Serializable
data class CohortStatusDto(val status: String)

@Serializable
data class CohortActionDto(val action: String, val reason: String = "Membership administration")

@Serializable
data class CohortAuditDto(val id: String, val action: String, @SerialName("target_id") val targetId: String, val reason: String)

@Serializable
data class CohortPostCreateDto(val body: String)

@Serializable
data class CohortPostDto(val id: String, @SerialName("author_id") val authorId: String, val body: String, @SerialName("is_mine") val isMine: Boolean = false)

@Serializable
data class ReviewerAccessDto(val reviewer: Boolean)

@Serializable
data class ReviewReportDto(val id: String, @SerialName("source_type") val sourceType: String,
    val reason: String, val details: String? = null, val evidence: Map<String, String>? = null,
    @SerialName("can_review") val canReview: Boolean = false,
    val status: String = "OPEN", val attachment: ReviewAttachmentDto? = null,
    val decisions: List<ReviewAuditDto> = emptyList())

@Serializable
data class ReviewAttachmentDto(val name: String, @SerialName("content_type") val contentType: String)

@Serializable
data class ReviewAuditDto(val outcome: String, val note: String, @SerialName("created_at") val createdAt: String)

@Serializable
data class ReviewPageDto(val items: List<ReviewReportDto>, @SerialName("next_cursor") val nextCursor: String? = null)

@Serializable
data class ReviewDecisionDto(val outcome: String, val note: String)

@Serializable
data class ContentReportDto(@SerialName("source_type") val sourceType: String, @SerialName("source_id") val sourceId: String, val reason: String, val details: String?)

@Serializable
data class CohortDiscussionDto(val comments: List<CohortPostDto>, val reactions: Int, val reacted: Boolean)

@Serializable
data class ReactionDto(val reacted: Boolean)

@Serializable
data class PodDto(
    val id: String, val name: String, val goal: String, val status: String,
    @SerialName("expires_at") val expiresAt: String, val members: Int,
    @SerialName("is_member") val isMember: Boolean, val discoverable: Boolean, val role: String? = null,
)

@Serializable
data class PodCreateDto(
    val name: String, val goal: String, val guidelines: String? = null,
    val discoverable: Boolean = false, @SerialName("duration_weeks") val durationWeeks: Int = 4,
)

@Serializable
data class ChatAttachmentDto(val id: String, val name: String, @SerialName("content_type") val contentType: String, val size: Int)

@Serializable
data class ChatReadDto(@SerialName("message_id") val messageId: String)

@Serializable
data class MessageCreateDto(val body: String, @SerialName("attachment_id") val attachmentId: String? = null)

@Serializable
data class MessageItemDto(
    val id: String, @SerialName("sender_id") val senderId: String,
    val body: String, @SerialName("created_at") val createdAt: String,
    @SerialName("is_mine") val isMine: Boolean = false,
    val read: Boolean = false, val attachment: ChatAttachmentDto? = null,
)

@Serializable
data class ConversationDto(
    @SerialName("unread_count") val unreadCount: Int = 0,
    val id: String, @SerialName("member_id") val memberId: String,
    @SerialName("full_name") val fullName: String,
    @SerialName("last_message") val lastMessage: String? = null,
)

@Serializable
data class ReferralQuotaDto(val used: Int, val limit: Int, val remaining: Int)

@Serializable
data class ReferralCreateDto(
    @SerialName("recipient_id") val recipientId: String, val company: String,
    val role: String, val message: String,
)

@Serializable
data class ReferralDto(
    val id: String, @SerialName("requester_id") val requesterId: String,
    @SerialName("recipient_id") val recipientId: String,
    val company: String, val role: String, val message: String, val status: String, val incoming: Boolean = false,
)

@Serializable
data class PodMemberDto(@SerialName("user_id") val userId: String, val name: String, val role: String)

@Serializable
data class MemberActionDto(val status: String)

@Serializable
data class PodResourceDto(val id: String, val title: String, val url: String, @SerialName("is_mine") val isMine: Boolean = false)

@Serializable
data class PodResourceCreateDto(val title: String, val url: String)

@Serializable
data class PodStatusDto(val status: String)

@Serializable
data class PodInvitationDto(@SerialName("id") val id: String, @SerialName("pod_id") val podId: String, val name: String, val goal: String)

@Serializable
data class PodInvitationResultDto(val id: String, val status: String)

@Serializable
data class DeletionCodeDto(val code: String)

@Serializable
data class PrivacyNoticeDto(val message: String, val status: String? = null)

@Serializable
data class ExportJobDto(val id: String, val status: String, @SerialName("expires_at") val expiresAt: String? = null)

@Serializable
data class ExportTokenDto(val token: String)

@Serializable
data class ReferralPreferencesDto(
    @SerialName("accepts_requests") val acceptsRequests: Boolean = true,
    @SerialName("monthly_cap") val monthlyCap: Int? = null,
)

@Serializable
data class ReferralDecisionDto(val decision: String)

@Serializable
data class ReferralMutationDto(val id: String, val status: String, val remaining: Int? = null)

@Serializable
data class MemberReportDto(val reason: String, val details: String? = null)

@Serializable
data class NotificationPreferencesDto(
    @SerialName("push_enabled") val pushEnabled: Boolean = true,
    val messages: Boolean = true, val connections: Boolean = true,
    val groups: Boolean = true, val referrals: Boolean = true,
    @SerialName("quiet_start") val quietStart: Int? = null,
    @SerialName("quiet_end") val quietEnd: Int? = null,
    val timezone: String = "UTC",
)

@Serializable
data class PushDeviceDto(val token: String)

@Serializable
data class NotificationDto(
    val id: String, val kind: String, val title: String, val body: String,
    @SerialName("read_at") val readAt: String? = null,
)

interface BridgeAuthApi {
    @POST("api/v1/auth/github/start")
    suspend fun githubStart(): GithubStartDto

    @POST("api/v1/auth/github/complete")
    suspend fun githubComplete(@Body body: GithubCompleteDto): GithubResultDto

    @POST("api/v1/auth/dev/session")
    suspend fun createDevDemoSession(): SessionDto

    @POST("api/v1/auth/google/challenge")
    suspend fun googleChallenge(): GoogleChallengeDto

    @POST("api/v1/auth/google/exchange")
    suspend fun googleExchange(@Body request: GoogleExchangeRequest): SessionDto

    @POST("api/v1/auth/email/register")
    suspend fun registerEmail(@Body request: EmailRegistrationDto): AuthNoticeDto

    @POST("api/v1/auth/email/verify")
    suspend fun verifyEmail(@Body request: EmailVerificationDto): SessionDto

    @POST("api/v1/auth/email/login")
    suspend fun loginEmail(@Body request: EmailLoginDto): SessionDto

    @POST("api/v1/auth/password-reset")
    suspend fun requestPasswordReset(@Body request: PasswordResetDto): AuthNoticeDto

    @POST("api/v1/auth/password-reset/confirm")
    suspend fun confirmPasswordReset(@Body request: PasswordResetConfirmDto): AuthNoticeDto

    @POST("api/v1/auth/refresh")
    suspend fun refresh(@Body request: RefreshDto): SessionDto

    @POST("api/v1/auth/logout")
    suspend fun logout(@Body request: RefreshDto): AuthNoticeDto

    @GET("api/v1/auth/me")
    suspend fun currentUser(@Header("Authorization") authorization: String): CurrentUserDto

    @GET("api/v1/me/onboarding")
    suspend fun onboardingStatus(@Header("Authorization") authorization: String): OnboardingStatusDto

    @GET("api/v1/me/profile")
    suspend fun profile(@Header("Authorization") authorization: String): ProfileDto

    @PUT("api/v1/me/profile")
    suspend fun saveProfile(
        @Header("Authorization") authorization: String,
        @Body request: ProfileUpdateDto,
    ): ProfileDto

    @POST("api/v1/me/profile/confirm")
    suspend fun confirmProfile(@Header("Authorization") authorization: String): ProfileDto

    @GET("api/v1/me/consent-policies")
    suspend fun consentPolicies(@Header("Authorization") authorization: String): List<ConsentPolicyDto>

    @POST("api/v1/me/consents")
    suspend fun recordConsents(
        @Header("Authorization") authorization: String,
        @Body request: ConsentUpdateDto,
    ): List<ConsentReceiptDto>

    @GET("api/v1/me/bridge-score")
    suspend fun bridgeScore(@Header("Authorization") authorization: String): BridgeScoreDto

    @GET("api/v1/me/passport")
    suspend fun passport(@Header("Authorization") authorization: String): PassportDto

    @GET("api/v1/me/intents")
    suspend fun intents(@Header("Authorization") authorization: String): List<IntentDto>

    @PUT("api/v1/me/intents")
    suspend fun saveIntents(@Header("Authorization") authorization: String, @Body request: IntentSelectionDto): List<IntentDto>

    @GET("api/v1/me/profile-privacy")
    suspend fun profilePrivacy(@Header("Authorization") authorization: String): ProfilePrivacyDto

    @PUT("api/v1/me/profile-privacy")
    suspend fun saveProfilePrivacy(@Header("Authorization") authorization: String, @Body body: ProfilePrivacyDto): ProfilePrivacyDto

    @GET("api/v1/members/{id}/profile")
    suspend fun memberProfile(@Header("Authorization") authorization: String, @retrofit2.http.Path("id") id: String): MemberProfileDto

    @PUT("api/v1/members/{id}/dismiss")
    suspend fun dismissMember(@Header("Authorization") authorization: String, @retrofit2.http.Path("id") id: String): Map<String, String>

    @retrofit2.http.DELETE("api/v1/members/{id}/dismiss")
    suspend fun restoreMember(@Header("Authorization") authorization: String, @retrofit2.http.Path("id") id: String): Map<String, String>

    @GET("api/v1/discover")
    suspend fun discover(@Header("Authorization") authorization: String, @retrofit2.http.Query("q") query: String? = null, @retrofit2.http.Query("skill") skill: String? = null, @retrofit2.http.Query("location") location: String? = null): List<MemberCardDto>

    @GET("api/v1/connections")
    suspend fun connections(@Header("Authorization") authorization: String): List<ConnectionItemDto>

    @POST("api/v1/connections")
    suspend fun requestConnection(@Header("Authorization") authorization: String, @Body request: ConnectionRequestDto): ConnectionStatusDto

    @POST("api/v1/connections/{request_id}/decision")
    suspend fun decideConnection(
        @Header("Authorization") authorization: String,
        @retrofit2.http.Path("request_id") requestId: String,
        @Body decision: ConnectionDecisionDto,
    ): ConnectionStatusDto

    @GET("api/v1/cohorts")
    suspend fun cohorts(@Header("Authorization") authorization: String): List<CohortDto>

    @POST("api/v1/cohorts")
    suspend fun createCohort(@Header("Authorization") authorization: String, @Body request: CohortCreateDto): CohortDto

    @POST("api/v1/cohorts/{cohort_id}/join")
    suspend fun joinCohort(@Header("Authorization") authorization: String, @retrofit2.http.Path("cohort_id") cohortId: String): CohortStatusDto

    @POST("api/v1/cohorts/{id}/leave")
    suspend fun leaveCohort(@Header("Authorization") authorization: String, @retrofit2.http.Path("id") id: String): CohortStatusDto

    @GET("api/v1/cohorts/{id}/members")
    suspend fun cohortMembers(@Header("Authorization") authorization: String, @retrofit2.http.Path("id") id: String): List<CohortMemberDto>

    @GET("api/v1/cohorts/{id}/requests")
    suspend fun cohortRequests(@Header("Authorization") authorization: String, @retrofit2.http.Path("id") id: String): List<CohortMemberDto>

    @POST("api/v1/cohorts/{id}/members/{user}")
    suspend fun manageCohortMember(@Header("Authorization") authorization: String, @retrofit2.http.Path("id") id: String, @retrofit2.http.Path("user") user: String, @Body action: CohortActionDto): CohortStatusDto

    @GET("api/v1/moderation/access")
    suspend fun reviewerAccess(@Header("Authorization") authorization: String): ReviewerAccessDto

    @GET("api/v1/moderation/reports/page")
    suspend fun reviewReports(@Header("Authorization") authorization: String, @retrofit2.http.Query("view") view: String, @retrofit2.http.Query("cursor") cursor: String?): ReviewPageDto

    @GET("api/v1/moderation/reports/{id}/attachment")
    suspend fun reviewAttachment(@Header("Authorization") authorization: String, @retrofit2.http.Path("id") id: String): okhttp3.ResponseBody

    @POST("api/v1/moderation/reports/{id}/decision")
    suspend fun reviewDecision(@Header("Authorization") authorization: String, @retrofit2.http.Path("id") id: String, @Body decision: ReviewDecisionDto): CohortStatusDto

    @POST("api/v1/reports")
    suspend fun reportContent(@Header("Authorization") authorization: String, @Body report: ContentReportDto): CohortStatusDto

    @POST("api/v1/cohorts/{id}/comments/{comment}/moderate")
    suspend fun moderateCohortComment(@Header("Authorization") authorization: String, @retrofit2.http.Path("id") id: String, @retrofit2.http.Path("comment") comment: String, @Body action: CohortActionDto): CohortStatusDto

    @POST("api/v1/cohorts/{id}/posts/{post}/moderate")
    suspend fun moderateCohortPost(@Header("Authorization") authorization: String, @retrofit2.http.Path("id") id: String, @retrofit2.http.Path("post") post: String, @Body action: CohortActionDto): CohortStatusDto

    @GET("api/v1/cohorts/{id}/moderation")
    suspend fun cohortAudit(@Header("Authorization") authorization: String, @retrofit2.http.Path("id") id: String): List<CohortAuditDto>

    @GET("api/v1/cohorts/{cohort_id}/posts")
    suspend fun cohortPosts(@Header("Authorization") authorization: String, @retrofit2.http.Path("cohort_id") cohortId: String): List<CohortPostDto>

    @POST("api/v1/cohorts/{cohort_id}/posts")
    suspend fun createCohortPost(@Header("Authorization") authorization: String, @retrofit2.http.Path("cohort_id") cohortId: String, @Body body: CohortPostCreateDto): CohortPostDto

    @GET("api/v1/cohort-posts/{id}/discussion")
    suspend fun cohortDiscussion(@Header("Authorization") authorization: String, @retrofit2.http.Path("id") id: String): CohortDiscussionDto

    @POST("api/v1/cohort-posts/{id}/comments")
    suspend fun commentOnCohort(@Header("Authorization") authorization: String, @retrofit2.http.Path("id") id: String, @Body body: CohortPostCreateDto): CohortPostDto

    @PUT("api/v1/cohort-posts/{id}/reaction")
    suspend fun reactToCohort(@Header("Authorization") authorization: String, @retrofit2.http.Path("id") id: String, @Body body: ReactionDto): ReactionDto

    @GET("api/v1/pods/{id}/members")
    suspend fun podMembers(@Header("Authorization") authorization: String, @retrofit2.http.Path("id") id: String): List<PodMemberDto>

    @POST("api/v1/pods/{id}/members/{user}/{action}")
    suspend fun managePodMember(@Header("Authorization") authorization: String, @retrofit2.http.Path("id") id: String, @retrofit2.http.Path("user") user: String, @retrofit2.http.Path("action") action: String): MemberActionDto

    @GET("api/v1/pods/{id}/resources")
    suspend fun podResources(@Header("Authorization") authorization: String, @retrofit2.http.Path("id") id: String): List<PodResourceDto>

    @POST("api/v1/pods/{id}/resources")
    suspend fun addPodResource(@Header("Authorization") authorization: String, @retrofit2.http.Path("id") id: String, @Body body: PodResourceCreateDto): PodResourceDto

    @POST("api/v1/pods/{id}/archive")
    suspend fun archivePod(@Header("Authorization") authorization: String, @retrofit2.http.Path("id") id: String): PodStatusDto

    @GET("api/v1/pod-invitations")
    suspend fun podInvitations(@Header("Authorization") authorization: String): List<PodInvitationDto>

    @POST("api/v1/pods/{pod_id}/invitations/{invitee_id}")
    suspend fun inviteToPod(@Header("Authorization") authorization: String, @retrofit2.http.Path("pod_id") podId: String, @retrofit2.http.Path("invitee_id") inviteeId: String): PodInvitationResultDto

    @POST("api/v1/pod-invitations/{id}/decision")
    suspend fun decidePodInvitation(@Header("Authorization") authorization: String, @retrofit2.http.Path("id") id: String, @Body body: ReferralDecisionDto): PodInvitationResultDto

    @GET("api/v1/pods")
    suspend fun pods(@Header("Authorization") authorization: String): List<PodDto>

    @POST("api/v1/pods")
    suspend fun createPod(@Header("Authorization") authorization: String, @Body request: PodCreateDto): PodDto

    @POST("api/v1/pods/{pod_id}/join")
    suspend fun joinPod(@Header("Authorization") authorization: String, @retrofit2.http.Path("pod_id") podId: String): Map<String, Boolean>

    @GET("api/v1/pods/{pod_id}/messages")
    suspend fun podMessages(@Header("Authorization") authorization: String, @retrofit2.http.Path("pod_id") podId: String): List<MessageItemDto>

    @POST("api/v1/pods/{pod_id}/messages")
    suspend fun sendPodMessage(@Header("Authorization") authorization: String, @retrofit2.http.Path("pod_id") podId: String, @Body body: MessageCreateDto): MessageItemDto

    @POST("api/v1/conversations/{id}/read")
    suspend fun markChatRead(@Header("Authorization") authorization: String, @retrofit2.http.Path("id") id: String, @Body body: ChatReadDto): Map<String, String>

    @POST("api/v1/conversations/{id}/attachments")
    suspend fun uploadChatAttachment(@Header("Authorization") authorization: String, @retrofit2.http.Path("id") id: String, @retrofit2.http.Query("name") name: String, @Body body: okhttp3.RequestBody): ChatAttachmentDto

    @GET("api/v1/attachments/{id}")
    suspend fun downloadChatAttachment(@Header("Authorization") authorization: String, @retrofit2.http.Path("id") id: String): okhttp3.ResponseBody

    @GET("api/v1/conversations")
    suspend fun conversations(@Header("Authorization") authorization: String): List<ConversationDto>

    @GET("api/v1/conversations/{conversation_id}/messages")
    suspend fun conversationMessages(@Header("Authorization") authorization: String, @retrofit2.http.Path("conversation_id") conversationId: String, @retrofit2.http.Query("before") before: String? = null): List<MessageItemDto>

    @POST("api/v1/members/{member_id}/messages")
    suspend fun sendDirectMessage(@Header("Authorization") authorization: String, @retrofit2.http.Path("member_id") memberId: String, @Body body: MessageCreateDto): MessageItemDto

    @POST("api/v1/me/account/deletion/challenge")
    suspend fun deletionChallenge(@Header("Authorization") authorization: String): PrivacyNoticeDto

    @POST("api/v1/me/account/deletion/confirm")
    suspend fun confirmDeletion(@Header("Authorization") authorization: String, @Body body: DeletionCodeDto): PrivacyNoticeDto

    @POST("api/v1/me/exports")
    suspend fun requestExport(@Header("Authorization") authorization: String): ExportJobDto

    @GET("api/v1/me/exports")
    suspend fun exports(@Header("Authorization") authorization: String): List<ExportJobDto>

    @POST("api/v1/me/exports/{id}/download-token")
    suspend fun exportToken(@Header("Authorization") authorization: String, @retrofit2.http.Path("id") id: String): ExportTokenDto

    @POST("api/v1/me/exports/{id}/download")
    suspend fun downloadExport(@Header("Authorization") authorization: String, @retrofit2.http.Path("id") id: String, @Body body: ExportTokenDto): kotlinx.serialization.json.JsonObject

    @GET("api/v1/referrals/preferences")
    suspend fun referralPreferences(@Header("Authorization") authorization: String): ReferralPreferencesDto

    @PUT("api/v1/referrals/preferences")
    suspend fun saveReferralPreferences(@Header("Authorization") authorization: String, @Body body: ReferralPreferencesDto): ReferralPreferencesDto

    @GET("api/v1/referrals/quota")
    suspend fun referralQuota(@Header("Authorization") authorization: String): ReferralQuotaDto

    @GET("api/v1/referrals")
    suspend fun referrals(@Header("Authorization") authorization: String): List<ReferralDto>

    @POST("api/v1/referrals")
    suspend fun createReferral(@Header("Authorization") authorization: String, @Body request: ReferralCreateDto): ReferralMutationDto

    @POST("api/v1/referrals/{request_id}/withdraw")
    suspend fun withdrawReferral(@Header("Authorization") authorization: String, @retrofit2.http.Path("request_id") requestId: String): ReferralMutationDto

    @POST("api/v1/referrals/{request_id}/decision")
    suspend fun decideReferral(@Header("Authorization") authorization: String, @retrofit2.http.Path("request_id") requestId: String, @Body decision: ReferralDecisionDto): ReferralMutationDto

    @POST("api/v1/members/{user_id}/block")
    suspend fun blockMember(@Header("Authorization") authorization: String, @retrofit2.http.Path("user_id") userId: String)

    @POST("api/v1/members/{user_id}/reports")
    suspend fun reportMember(@Header("Authorization") authorization: String, @retrofit2.http.Path("user_id") userId: String, @Body report: MemberReportDto): Map<String, String>

    @GET("api/v1/me/notification-preferences")
    suspend fun notificationPreferences(@Header("Authorization") authorization: String): NotificationPreferencesDto

    @PUT("api/v1/me/notification-preferences")
    suspend fun saveNotificationPreferences(@Header("Authorization") authorization: String, @Body body: NotificationPreferencesDto): NotificationPreferencesDto

    @PUT("api/v1/me/push-device")
    suspend fun registerPushDevice(@Header("Authorization") authorization: String, @Body body: PushDeviceDto): Map<String, String>

    @GET("api/v1/notifications")
    suspend fun notifications(@Header("Authorization") authorization: String): List<NotificationDto>

    @POST("api/v1/notifications/{notification_id}/read")
    suspend fun markNotificationRead(@Header("Authorization") authorization: String, @retrofit2.http.Path("notification_id") id: String): Map<String, Boolean>
}
