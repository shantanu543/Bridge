package com.bridge.app

import android.Manifest
import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.PendingIntent
import android.content.Context
import android.content.Intent
import android.content.pm.PackageManager
import androidx.core.app.NotificationCompat
import androidx.core.content.ContextCompat
import androidx.work.CoroutineWorker
import androidx.work.WorkerParameters
import com.bridge.core.datastore.SecureSessionStore
import com.bridge.feature.onboarding.OnboardingRepository
import dagger.hilt.EntryPoint
import dagger.hilt.InstallIn
import dagger.hilt.android.EntryPointAccessors
import dagger.hilt.components.SingletonComponent

@EntryPoint
@InstallIn(SingletonComponent::class)
interface PushWorkerDependencies {
    fun repository(): OnboardingRepository
    fun sessions(): SecureSessionStore
}

class BridgePushWorker(context: Context, params: WorkerParameters) : CoroutineWorker(context, params) {
    override suspend fun doWork(): Result {
        val dependencies = EntryPointAccessors.fromApplication(applicationContext, PushWorkerDependencies::class.java)
        if (dependencies.sessions().read() == null) return Result.success()
        val value = inputData.getString("value") ?: return Result.failure()
        val repository = dependencies.repository()
        return try {
            if (inputData.getString("kind") == "token") {
                repository.registerPushDevice(value)
            } else {
                val notification = repository.loadNotifications().find { it.id == value && it.readAt == null }
                    ?: return Result.success()
                val preference = repository.notificationPreferences()
                if (!preference.pushEnabled) return Result.success()
                val categoryAllowed = when {
                    notification.kind == "DIRECT_MESSAGE" -> preference.messages
                    notification.kind.startsWith("CONNECTION") -> preference.connections
                    notification.kind.startsWith("REFERRAL") -> preference.referrals
                    else -> preference.groups
                }
                if (!categoryAllowed) return Result.success()
                val start = preference.quietStart
                val end = preference.quietEnd
                if (start != null && end != null) {
                    val hour = java.time.ZonedDateTime.now(java.time.ZoneId.of(preference.timezone)).hour
                    if ((start < end && hour >= start && hour < end) || (start > end && (hour >= start || hour < end))) return Result.success()
                }
                if (android.os.Build.VERSION.SDK_INT >= 33 && ContextCompat.checkSelfPermission(applicationContext, Manifest.permission.POST_NOTIFICATIONS) != PackageManager.PERMISSION_GRANTED) return Result.success()
                val manager = applicationContext.getSystemService(NotificationManager::class.java)
                manager.createNotificationChannel(NotificationChannel("bridge_activity", "Bridge activity", NotificationManager.IMPORTANCE_DEFAULT))
                val intent = PendingIntent.getActivity(applicationContext, 0,
                    Intent(applicationContext, BridgeActivity::class.java).putExtra("open_notifications", true), PendingIntent.FLAG_UPDATE_CURRENT or PendingIntent.FLAG_IMMUTABLE)
                manager.notify(value.hashCode(), NotificationCompat.Builder(applicationContext, "bridge_activity")
                    .setSmallIcon(android.R.drawable.ic_dialog_email).setContentTitle("Bridge")
                    .setContentText("You have a new update in Bridge.")
                    .setContentIntent(intent).setAutoCancel(true).build())
            }
            Result.success()
        } catch (cancel: kotlinx.coroutines.CancellationException) { throw cancel }
        catch (_: Exception) { if (runAttemptCount < 5) Result.retry() else Result.failure() }
    }
}
