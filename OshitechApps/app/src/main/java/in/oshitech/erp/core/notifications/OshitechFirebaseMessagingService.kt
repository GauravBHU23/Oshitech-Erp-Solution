package `in`.oshitech.erp.core.notifications

import android.Manifest
import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.PendingIntent
import android.content.Context
import android.content.Intent
import android.content.pm.PackageManager
import android.os.Build
import android.util.Log
import androidx.core.app.NotificationCompat
import androidx.core.app.NotificationManagerCompat
import androidx.core.content.ContextCompat
import com.google.firebase.messaging.FirebaseMessaging
import com.google.firebase.messaging.FirebaseMessagingService
import com.google.firebase.messaging.RemoteMessage
import `in`.oshitech.erp.BuildConfig
import `in`.oshitech.erp.MainActivity
import `in`.oshitech.erp.OshitechApp
import `in`.oshitech.erp.R
import `in`.oshitech.erp.core.auth.TokenStorage
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.SupervisorJob
import kotlinx.coroutines.launch

/**
 * Handles Firebase Cloud Messaging (FCM) push notifications and token persistence.
 *
 * All devices subscribe to [TOPIC_NOTICES] so public school and STRE announcements
 * can be broadcast from Firebase Console or the backend Firebase Admin SDK.
 */
class OshitechFirebaseMessagingService : FirebaseMessagingService() {

    private val serviceScope = CoroutineScope(SupervisorJob() + Dispatchers.IO)

    override fun onNewToken(token: String) {
        super.onNewToken(token)
        val app = applicationContext as? OshitechApp ?: return
        serviceScope.launch {
            app.tokenStorage.setFcmToken(token)
        }
        if (BuildConfig.DEBUG) {
            Log.d(TAG, "FCM token refreshed (length=${token.length})")
        }
    }

    override fun onMessageReceived(message: RemoteMessage) {
        super.onMessageReceived(message)
        val title = message.notification?.title
            ?: message.data["title"]
            ?: getString(R.string.app_name)
        val body = message.notification?.body
            ?: message.data["body"]
            ?: message.data["message"]
            ?: return
        val route = message.data["route"]

        showNotification(
            context = this,
            title = title,
            body = body,
            route = route
        )
    }

    companion object {
        private const val TAG = "OshitechFCM"
        const val CHANNEL_ID = "oshitech_erp_general"
        private const val CHANNEL_NAME = "Oshitech ERP Updates"
        private const val CHANNEL_DESC = "Notices, fee reminders, attendance alerts, and STRE updates"
        const val TOPIC_NOTICES = "oshitech_notices"

        private val initScope = CoroutineScope(SupervisorJob() + Dispatchers.IO)

        /**
         * Ensures the notification channel exists, subscribes to public notices topic,
         * and stores the current FCM device token safely.
         */
        fun init(context: Context, tokenStorage: TokenStorage) {
            ensureChannel(context)
            try {
                val messaging = FirebaseMessaging.getInstance()
                messaging.subscribeToTopic(TOPIC_NOTICES)
                    .addOnFailureListener { err ->
                        if (BuildConfig.DEBUG) Log.w(TAG, "Topic subscribe failed: ${err.message}")
                    }
                messaging.token
                    .addOnSuccessListener { token ->
                        if (!token.isNullOrBlank()) {
                            initScope.launch {
                                tokenStorage.setFcmToken(token)
                            }
                            if (BuildConfig.DEBUG) {
                                Log.d(TAG, "FCM ready (token length=${token.length})")
                            }
                        }
                    }
                    .addOnFailureListener { err ->
                        if (BuildConfig.DEBUG) Log.w(TAG, "FCM token fetch failed: ${err.message}")
                    }
            } catch (e: Exception) {
                if (BuildConfig.DEBUG) Log.w(TAG, "FCM unavailable: ${e.message}")
            }
        }

        fun ensureChannel(context: Context) {
            if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
                val manager = context.getSystemService(Context.NOTIFICATION_SERVICE) as NotificationManager
                val channel = NotificationChannel(
                    CHANNEL_ID,
                    CHANNEL_NAME,
                    NotificationManager.IMPORTANCE_HIGH
                ).apply {
                    description = CHANNEL_DESC
                    enableVibration(true)
                }
                manager.createNotificationChannel(channel)
            }
        }

        fun showNotification(
            context: Context,
            title: String,
            body: String,
            route: String? = null
        ) {
            ensureChannel(context)
            if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.TIRAMISU &&
                ContextCompat.checkSelfPermission(
                    context,
                    Manifest.permission.POST_NOTIFICATIONS
                ) != PackageManager.PERMISSION_GRANTED
            ) {
                return
            }

            val intent = Intent(context, MainActivity::class.java).apply {
                flags = Intent.FLAG_ACTIVITY_NEW_TASK or Intent.FLAG_ACTIVITY_CLEAR_TOP
                if (!route.isNullOrBlank()) {
                    putExtra("fcm_route", route)
                }
            }
            val notificationId = ((System.currentTimeMillis() and 0x7FFFFFFF).toInt())
            val pendingIntent = PendingIntent.getActivity(
                context,
                notificationId,
                intent,
                PendingIntent.FLAG_UPDATE_CURRENT or PendingIntent.FLAG_IMMUTABLE
            )

            val notification = NotificationCompat.Builder(context, CHANNEL_ID)
                .setSmallIcon(R.mipmap.ic_launcher)
                .setColor(ContextCompat.getColor(context, R.color.brand_primary))
                .setContentTitle(title)
                .setContentText(body)
                .setStyle(NotificationCompat.BigTextStyle().bigText(body))
                .setPriority(NotificationCompat.PRIORITY_HIGH)
                .setAutoCancel(true)
                .setContentIntent(pendingIntent)
                .build()

            try {
                NotificationManagerCompat.from(context).notify(notificationId, notification)
            } catch (e: SecurityException) {
                if (BuildConfig.DEBUG) Log.w(TAG, "Notification permission denied: ${e.message}")
            }
        }
    }
}
