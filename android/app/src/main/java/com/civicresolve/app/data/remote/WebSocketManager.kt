package com.civicresolve.app.data.remote

import android.content.Context
import android.os.Handler
import android.os.Looper
import com.civicresolve.app.BuildConfig
import com.civicresolve.app.data.session.SessionManager
import com.civicresolve.app.util.NotificationHelper
import com.google.gson.Gson
import com.google.gson.JsonObject
import kotlinx.coroutines.flow.MutableSharedFlow
import kotlinx.coroutines.flow.SharedFlow
import okhttp3.OkHttpClient
import okhttp3.Request
import okhttp3.Response
import okhttp3.WebSocket
import okhttp3.WebSocketListener
import java.util.concurrent.TimeUnit

data class RealtimeEvent(
    val event: String,
    val complaintId: String,
    val status: String,
    val message: String
)

object WebSocketManager {

    private val gson = Gson()
    private val mainHandler = Handler(Looper.getMainLooper())
    private val client = OkHttpClient.Builder()
        .pingInterval(25, TimeUnit.SECONDS)
        .connectTimeout(15, TimeUnit.SECONDS)
        .readTimeout(0, TimeUnit.MILLISECONDS)
        .build()

    private val _events = MutableSharedFlow<RealtimeEvent>(extraBufferCapacity = 32)
    val events: SharedFlow<RealtimeEvent> = _events

    private var socket: WebSocket? = null
    private var appContext: Context? = null
    private var isActive = false
    private var reconnectDelayMs = 2000L
    private val recentKeys = LinkedHashSet<String>()

    fun connect(context: Context) {
        val ctx = context.applicationContext
        appContext = ctx
        val session = SessionManager(ctx)
        val token = session.getAccessToken() ?: return

        if (isActive && socket != null) return
        isActive = true

        val apiBase = session.getBaseUrl(BuildConfig.BASE_URL)
        val root = apiBase.replace("/api/v1/", "").trimEnd('/')
        val wsUrl = when {
            root.startsWith("https://") -> "wss://${root.removePrefix("https://")}/ws/updates/?token=$token"
            root.startsWith("http://") -> "ws://${root.removePrefix("http://")}/ws/updates/?token=$token"
            else -> return
        }

        val request = Request.Builder().url(wsUrl).build()
        socket = client.newWebSocket(request, object : WebSocketListener() {
            override fun onOpen(webSocket: WebSocket, response: Response) {
                reconnectDelayMs = 2000L
                webSocket.send("""{"action":"ping"}""")
            }

            override fun onMessage(webSocket: WebSocket, text: String) {
                try {
                    val obj = gson.fromJson(text, JsonObject::class.java) ?: return
                    val evType = obj.get("event")?.asString ?: return
                    if (evType == "connected" || evType == "pong") return
                    val payload = obj.getAsJsonObject("payload") ?: JsonObject()
                    val cid = payload.get("complaint_id")?.asString.orEmpty()
                    val status = payload.get("status")?.asString.orEmpty()
                    val msg = payload.get("message")?.asString.orEmpty()

                    val dedupKey = "$evType|$cid|$status|$msg"
                    synchronized(recentKeys) {
                        if (recentKeys.contains(dedupKey)) return
                        recentKeys.add(dedupKey)
                        if (recentKeys.size > 50) {
                            recentKeys.iterator().let { it.next(); it.remove() }
                        }
                    }

                    val event = RealtimeEvent(evType, cid, status, msg)
                    _events.tryEmit(event)
                    if (msg.isNotBlank()) {
                        appContext?.let { c ->
                            NotificationHelper.showAlert(c, "CivicConnect Update", msg, cid)
                        }
                    }
                } catch (_: Exception) {}
            }

            override fun onFailure(webSocket: WebSocket, t: Throwable, response: Response?) {
                socket = null
                scheduleReconnect()
            }

            override fun onClosed(webSocket: WebSocket, code: Int, reason: String) {
                socket = null
                if (code != 4001 && isActive) {
                    scheduleReconnect()
                }
            }
        })
    }

    private fun scheduleReconnect() {
        val ctx = appContext ?: return
        if (!isActive || !SessionManager(ctx).isLoggedIn()) return
        val delay = reconnectDelayMs
        reconnectDelayMs = (reconnectDelayMs * 2).coerceAtMost(30000L)
        mainHandler.postDelayed({
            if (isActive) connect(ctx)
        }, delay)
    }

    fun disconnect() {
        isActive = false
        mainHandler.removeCallbacksAndMessages(null)
        socket?.close(1000, "Sign out")
        socket = null
    }
}
