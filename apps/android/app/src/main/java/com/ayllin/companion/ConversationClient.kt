package com.ayllin.companion

import org.json.JSONArray
import org.json.JSONObject
import java.net.HttpURLConnection
import java.net.URL
import java.net.URI
import java.util.Base64
import java.util.UUID

/** Authenticated API adapter. History stays on the server; only a conversation ID is saved on-device. */
internal class ConversationClient(private val address: String, private val password: String) {
    init {
        val uri = URI(address)
        val local = BuildConfig.DEBUG && uri.scheme == "http" && uri.host in listOf("10.0.2.2", "127.0.0.1", "localhost")
        if (!((uri.scheme == "https" || local) && !uri.host.isNullOrBlank() && uri.userInfo == null && uri.query == null && uri.fragment == null && (uri.path.isNullOrEmpty() || uri.path == "/")) || password.isBlank()) {
            throw ApiFailure("Enter a valid HTTPS API address and your cloud workspace password in Settings.")
        }
    }

    private fun request(path: String, method: String = "GET", body: JSONObject? = null): JSONObject {
        val connection = URL("$address/api$path").openConnection() as HttpURLConnection
        try {
            connection.requestMethod = method
            connection.instanceFollowRedirects = false
            connection.connectTimeout = 10000
            connection.readTimeout = 90000
            connection.setRequestProperty("Authorization", "Basic " + Base64.getEncoder().encodeToString("ayllin:$password".toByteArray(Charsets.UTF_8)))
            if (body != null) {
                connection.doOutput = true
                connection.setRequestProperty("Content-Type", "application/json")
                connection.outputStream.use { it.write(body.toString().toByteArray(Charsets.UTF_8)) }
            }
            ConnectionErrors.check(connection.responseCode)
            val content = connection.inputStream.bufferedReader().use { reader ->
                val output = StringBuilder(); val buffer = CharArray(8192)
                while (true) {
                    val count = reader.read(buffer); if (count < 0) break
                    if (output.length + count > 8 * 1024 * 1024) throw ApiFailure("Conversation history is too large to open on this phone.")
                    output.append(buffer, 0, count)
                }
                output.toString()
            }
            return JSONObject(content)
        } finally { connection.disconnect() }
    }

    fun status(): JSONObject = request("/chat/status")
    fun list(): JSONArray = request("/conversations").getJSONArray("conversations")
    fun create(): String = request("/conversations", "POST", JSONObject()).getString("id")
    fun history(id: String): JSONObject = request("/conversations/${UUID.fromString(id)}")
    fun reply(id: String, query: String): JSONObject = request("/conversations/${UUID.fromString(id)}/messages", "POST", JSONObject().put("content", query))

    companion object {
        fun transcript(messages: JSONArray): String = buildString {
            for (index in maxOf(0, messages.length() - 20) until messages.length()) {
                val message = messages.getJSONObject(index)
                append(if (message.optString("role") == "user") "You: " else "Ayllin: ")
                append(message.optString("content")); append("\n\n")
                val sources = message.optJSONArray("sources")
                if (sources != null && sources.length() > 0) {
                    append("Sources: ")
                    append((0 until minOf(4, sources.length())).joinToString("; ") { sources.getJSONObject(it).optString("title") })
                    append("\n\n")
                }
            }
        }
    }
}
