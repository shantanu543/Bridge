package com.bridge.app

import com.google.firebase.messaging.FirebaseMessagingService
import com.google.firebase.messaging.RemoteMessage
import androidx.work.*

class BridgeMessagingService : FirebaseMessagingService() {
    override fun onNewToken(token: String) { enqueue("token", token) }
    override fun onMessageReceived(message: RemoteMessage) {
        message.data["notification_id"]?.let { enqueue("notification", it) }
    }
    private fun enqueue(kind: String, value: String) {
        val request = OneTimeWorkRequestBuilder<BridgePushWorker>()
            .setInputData(workDataOf("kind" to kind, "value" to value))
            .setConstraints(Constraints.Builder().setRequiredNetworkType(NetworkType.CONNECTED).build())
            .build()
        WorkManager.getInstance(this).enqueueUniqueWork("bridge-push-$kind-${value.hashCode()}", ExistingWorkPolicy.KEEP, request)
    }
}
