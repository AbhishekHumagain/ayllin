package com.ayllin.companion

import android.Manifest
import android.app.Activity
import android.app.KeyguardManager
import android.content.Intent
import android.content.pm.PackageManager
import android.media.MediaPlayer
import android.media.AudioAttributes
import java.io.File
import java.io.ByteArrayOutputStream
import android.graphics.Color
import android.graphics.Typeface
import android.graphics.drawable.GradientDrawable
import android.content.res.ColorStateList
import android.view.Gravity
import android.view.inputmethod.InputMethodManager
import android.os.Bundle
import android.speech.RecognitionListener
import android.speech.RecognizerIntent
import android.speech.SpeechRecognizer
import android.speech.tts.TextToSpeech
import android.text.InputType
import android.util.Base64
import android.view.View
import android.view.WindowManager
import android.view.WindowInsets
import android.widget.*
import org.json.JSONObject
import java.net.HttpURLConnection
import java.net.URI
import java.net.URL
import java.util.Locale
import java.util.concurrent.Executors

/** Foreground, read-only voice companion. Wake-word/background recording is not enabled. */
class MainActivity : Activity(), RecognitionListener {
    private lateinit var baseUrl: EditText
    private lateinit var password: EditText
    private lateinit var question: EditText
    private lateinit var demo: CheckBox
    private lateinit var cloudSpeech: CheckBox
    private lateinit var speak: CheckBox
    private lateinit var serverVoice: CheckBox
    private var audioPlayer: MediaPlayer? = null
    private var audioFile: File? = null
    private lateinit var networkVoice: CheckBox
    private lateinit var voiceDescription: TextView
    private lateinit var status: TextView
    private lateinit var answer: TextView
    private lateinit var ask: Button
    private lateinit var mic: Button
    private lateinit var homePage: LinearLayout
    private lateinit var voicePage: LinearLayout
    private lateinit var settingsPage: LinearLayout
    private lateinit var connectionLabel: TextView
    private lateinit var modeLabel: TextView
    private lateinit var emailCount: TextView
    private lateinit var alertState: TextView
    private lateinit var focusTitle: TextView
    private lateinit var focusDetail: TextView
    private lateinit var connectButton: Button
    private lateinit var connectionDetail: TextView
    private val navButtons = mutableListOf<Button>()
    private val ink = Color.rgb(239, 240, 234)
    private val muted = Color.rgb(153, 157, 151)
    private val surface = Color.rgb(29, 32, 30)
    private val accent = Color.rgb(242, 117, 93)
    private var recognizer: SpeechRecognizer? = null
    private var tts: TextToSpeech? = null
    private var ttsReady = false
    private var active = false
    private var listening = false
    private var working = false
    private var generation = 0
    private var conversationId: String? = null
    private var conversationTranscript = ""
    private val executor = Executors.newSingleThreadExecutor()

    override fun onCreate(state: Bundle?) {
        super.onCreate(state)
        window.addFlags(WindowManager.LayoutParams.FLAG_SECURE)
        window.decorView.setOnApplyWindowInsetsListener { view, insets ->
            val bars = insets.getInsets(WindowInsets.Type.systemBars())
            view.setPadding(bars.left, bars.top, bars.right, bars.bottom)
            insets
        }
        buildInterface()
        tts = TextToSpeech(this) { result ->
            if (result == TextToSpeech.SUCCESS) {
                configureVoice()
            }
        }
    }

    private fun dp(value: Int): Int = (value * resources.displayMetrics.density).toInt()
    private fun shape(color: Int, radius: Int = 20, stroke: Int? = null): GradientDrawable = GradientDrawable().apply {
        setColor(color); cornerRadius = dp(radius).toFloat(); if (stroke != null) setStroke(dp(1), stroke)
    }
    private fun column(): LinearLayout = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL }
    private fun label(parent: LinearLayout, value: String, size: Float = 14f, color: Int = ink, bold: Boolean = false): TextView = TextView(this).apply {
        text = value; textSize = size; setTextColor(color); if (bold) typeface = Typeface.create("sans-serif-medium", Typeface.NORMAL)
        setLineSpacing(dp(3).toFloat(), 1f); parent.addView(this)
    }
    private fun gap(parent: LinearLayout, height: Int = 16) { parent.addView(View(this), LinearLayout.LayoutParams(1, dp(height))) }
    private fun card(parent: LinearLayout): LinearLayout = column().apply {
        setPadding(dp(20), dp(20), dp(20), dp(20)); background = shape(surface)
        parent.addView(this, LinearLayout.LayoutParams(-1, -2).apply { bottomMargin = dp(14) })
    }
    private fun action(parent: LinearLayout, title: String, primary: Boolean = false, onClick: () -> Unit): Button = Button(this).apply {
        text = title; isAllCaps = false; textSize = 14f; typeface = Typeface.create("sans-serif-medium", Typeface.NORMAL)
        setTextColor(if (primary) Color.rgb(27, 28, 26) else ink)
        background = shape(if (primary) accent else Color.rgb(42, 46, 42), 15)
        stateListAnimator = null; minimumHeight = dp(52); setPadding(dp(16), dp(10), dp(16), dp(10))
        parent.addView(this, LinearLayout.LayoutParams(-1, -2).apply { topMargin = dp(8) })
        setOnClickListener { onClick() }
    }
    private fun field(parent: LinearLayout, placeholder: String, secret: Boolean = false): EditText = EditText(this).apply {
        hint = placeholder; textSize = 15f; setTextColor(ink); setHintTextColor(muted)
        setPadding(dp(16), dp(14), dp(16), dp(14)); background = shape(Color.rgb(19, 22, 20), 12, Color.rgb(56, 61, 55))
        isSaveEnabled = false; inputType = InputType.TYPE_CLASS_TEXT or if (secret) InputType.TYPE_TEXT_VARIATION_PASSWORD else InputType.TYPE_TEXT_FLAG_CAP_SENTENCES
        importantForAutofill = View.IMPORTANT_FOR_AUTOFILL_NO
        parent.addView(this, LinearLayout.LayoutParams(-1, -2).apply { topMargin = dp(8); bottomMargin = dp(14) })
    }
    private fun toggle(parent: LinearLayout, title: String, checked: Boolean): CheckBox = CheckBox(this).apply {
        text = title; textSize = 13f; setTextColor(ink); setPadding(0, dp(9), 0, dp(9))
        buttonTintList = ColorStateList.valueOf(accent); isChecked = checked; parent.addView(this)
    }
    private fun showPage(index: Int) {
        if (!::homePage.isInitialized) return
        (homePage.parent as View).visibility = if (index == 0) View.VISIBLE else View.GONE
        (voicePage.parent as View).visibility = if (index == 1) View.VISIBLE else View.GONE
        (settingsPage.parent as View).visibility = if (index == 2) View.VISIBLE else View.GONE
        navButtons.forEachIndexed { i, button -> button.setTextColor(if (i == index) accent else muted); button.isSelected = i == index }
    }
    private fun updateMode() {
        modeLabel.text = if (demo.isChecked) "DEMO PREVIEW" else "PERSONAL WORKSPACE"
        connectionLabel.text = if (demo.isChecked) "Demo mode · no real data fetched" else "Connect to your Ayllin server in Settings"
        if (demo.isChecked) { emailCount.text = "—"; alertState.text = "—"; focusTitle.text = "A little clarity for your day."; focusDetail.text = "Connect your workspace to see your next priority here." }
    }
    private fun shortcut(parent: LinearLayout, title: String, detail: String, query: String) {
        val panel = card(parent)
        label(panel, title + "  ↗", 16f, ink, true); gap(panel, 4); label(panel, detail, 12f, muted)
        panel.isClickable = true; panel.isFocusable = true; panel.contentDescription = title
        panel.setOnClickListener { question.setText(query); askAyllin() }
    }
    private fun buildInterface() {
        window.statusBarColor = Color.rgb(17, 20, 18); window.navigationBarColor = Color.rgb(17, 20, 18)
        window.insetsController?.setSystemBarsAppearance(0, android.view.WindowInsetsController.APPEARANCE_LIGHT_STATUS_BARS or android.view.WindowInsetsController.APPEARANCE_LIGHT_NAVIGATION_BARS)
        val root = column().apply { setBackgroundColor(Color.rgb(17, 20, 18)) }
        setContentView(root)
        val top = LinearLayout(this).apply { gravity = Gravity.CENTER_VERTICAL; setPadding(dp(24), dp(16), dp(24), dp(10)) }
        val brand = TextView(this).apply { text = "✳ ayllin"; textSize = 29f; setTextColor(ink); typeface = Typeface.create("sans-serif-medium", Typeface.NORMAL) }
        top.addView(brand, LinearLayout.LayoutParams(0, -2, 1f))
        modeLabel = TextView(this).apply { textSize = 9f; letterSpacing = .12f; setTextColor(accent); background = shape(Color.rgb(49, 35, 29), 20); setPadding(dp(12), dp(8), dp(12), dp(8)) }
        top.addView(modeLabel); root.addView(top)
        val pages = FrameLayout(this); root.addView(pages, LinearLayout.LayoutParams(-1, 0, 1f))
        fun page(): LinearLayout {
            val content = column().apply { setPadding(dp(24), dp(22), dp(24), dp(24)) }
            pages.addView(ScrollView(this).apply { isFillViewport = true; clipToPadding = false; addView(content) })
            return content
        }
        // Page visibility is controlled on the scroll container as well as its content.
        homePage = page(); voicePage = page(); settingsPage = page()
        val bottom = LinearLayout(this).apply { setPadding(dp(16), dp(8), dp(16), dp(8)); background = shape(Color.rgb(24, 27, 24), 0) }
        for ((index, title) in listOf("◈  Home", "◉  Voice", "⚙  Settings").withIndex()) {
            val button = Button(this).apply { text = title; isAllCaps = false; textSize = 12f; background = shape(Color.TRANSPARENT, 12); minimumHeight = dp(52); setOnClickListener { showPage(index) } }
            bottom.addView(button, LinearLayout.LayoutParams(0, -2, 1f)); navButtons.add(button)
        }
        root.addView(bottom)

        label(homePage, "YOUR DAY, IN FOCUS", 10f, accent).letterSpacing = .15f
        gap(homePage, 10); label(homePage, "Less noise.\nMore direction.", 35f, ink, true)
        gap(homePage, 10); connectionLabel = label(homePage, "", 12f, muted); gap(homePage, 24)
        val focus = card(homePage)
        label(focus, "UP NEXT", 10f, accent).letterSpacing = .15f; gap(focus, 12)
        focusTitle = label(focus, "A little clarity for your day.", 21f, ink, true)
        gap(focus, 8); focusDetail = label(focus, "Connect your workspace to see your next priority here.", 13f, muted)
        action(focus, "Ask about my priorities", true) { question.setText("What are my priorities?"); askAyllin() }
        val metrics = LinearLayout(this)
        fun metric(title: String, detail: String): TextView {
            val cell = column().apply { setPadding(dp(16), dp(18), dp(16), dp(18)); background = shape(surface, 18) }
            metrics.addView(cell, LinearLayout.LayoutParams(0, -2, 1f).apply { marginEnd = dp(7) })
            label(cell, title, 10f, muted); val value = label(cell, "—", 28f, ink, true); label(cell, detail, 11f, muted); return value
        }
        emailCount = metric("JOB EMAILS", "Résumé-ranked")
        alertState = metric("DISCORD", "Delivery status")
        homePage.addView(metrics); gap(homePage, 24); label(homePage, "Explore your workspace", 17f, ink, true); gap(homePage, 12)
        shortcut(homePage, "Job matches", "See what fits your skills and experience.", "Any new job emails?")
        shortcut(homePage, "Project pulse", "Get the latest recorded development update.", "What is the project status?")
        shortcut(homePage, "Notifications", "Check your alerts and delivery status.", "Are my Discord notifications working?")

        label(voicePage, "A MOMENT OF CLARITY", 10f, accent).letterSpacing = .15f
        gap(voicePage, 14); label(voicePage, "What’s on\nyour mind?", 35f, ink, true)
        gap(voicePage, 10); label(voicePage, "Talk naturally and ask follow-up questions. Conversations are saved on your Ayllin server.", 14f, muted)
        action(voicePage, "New conversation") {
            if (!working) {
                conversationId = null; conversationTranscript = ""
                getPreferences(MODE_PRIVATE).edit().remove("conversation_id").apply()
                answer.text = "A new conversation will start with your next question."
            }
        }
        action(voicePage, "Saved conversations") { chooseConversation() }
        gap(voicePage, 28)
        val orb = FrameLayout(this).apply { background = shape(Color.rgb(30, 36, 30), 100, Color.rgb(62, 73, 58)) }
        val orbBox = LinearLayout.LayoutParams(dp(176), dp(176)).apply { gravity = Gravity.CENTER_HORIZONTAL }
        voicePage.addView(orb, orbBox)
        mic = Button(this).apply {
            text = "Tap to talk"; textSize = 18f; isAllCaps = false; setTextColor(Color.rgb(27, 28, 26)); background = shape(accent, 100)
            contentDescription = "Start or stop microphone"; setOnClickListener { if (listening) stopListening() else beginListening() }
        }
        orb.addView(mic, FrameLayout.LayoutParams(dp(144), dp(144), Gravity.CENTER))
        gap(voicePage, 14); status = label(voicePage, "Ready. Microphone is off.", 12f, muted).apply { gravity = Gravity.CENTER }
        gap(voicePage, 20); question = field(voicePage, "Ask about your day…").apply { maxLines = 3 }
        ask = action(voicePage, "Send question  ↗", true) { askAyllin() }
        action(voicePage, "Stop listening & speaking") { generation++; stopListening(); stopAudio(); setBusy(false); connectButton.isEnabled = true; status.text = "Stopped. Microphone is off." }
        gap(voicePage, 24); val response = card(voicePage); label(response, "AYLLIN’S RESPONSE", 10f, accent).letterSpacing = .12f
        gap(response, 12); answer = label(response, "A clear answer, right here.", 19f)
        gap(voicePage, 8); label(voicePage, "Tap-to-talk is available. “Hey Ayllin” wake-word activation is still planned.", 12f, muted)

        label(settingsPage, "MAKE IT YOURS", 10f, accent).letterSpacing = .15f
        gap(settingsPage, 12); label(settingsPage, "Your connection.", 30f, ink, true)
        gap(settingsPage, 8); label(settingsPage, "Keep your workspace close and your credentials private.", 13f, muted)
        gap(settingsPage, 24); val server = card(settingsPage)
        label(server, "Ayllin workspace", 18f, ink, true)
        demo = toggle(server, "Preview with demo replies", false)
        label(server, "Server address", 12f, muted)
        baseUrl = field(server, BuildConfig.DEFAULT_API_URL).apply { inputType = InputType.TYPE_CLASS_TEXT or InputType.TYPE_TEXT_VARIATION_URI; isSingleLine = true; setText(BuildConfig.DEFAULT_API_URL) }
        label(server, "Cloud workspace password", 12f, muted)
        password = field(server, "Same password as the deployed website", true).apply { isSingleLine = true }
        label(server, "Username: ayllin · Password clears when you leave the app.", 11f, muted)
        connectButton = action(server, "Connect & refresh workspace", true) { refreshWorkspace() }
        connectionDetail = label(server, "Enter your cloud password above, then connect. No USB tunnel is needed.", 13f, muted)
        val speech = card(settingsPage); label(speech, "Voice & privacy", 18f, ink, true)
        speak = toggle(speech, "Read replies aloud", true)
        serverVoice = toggle(speech, "Natural English male voice · Ayllin server", getPreferences(MODE_PRIVATE).getBoolean("local_male_voice", true))
        networkVoice = toggle(speech, "Allow network TTS voices", getPreferences(MODE_PRIVATE).getBoolean("network_tts", false))
        voiceDescription = label(speech, "Checking installed voices…", 12f, muted)
        action(speech, "Choose & preview voice") { chooseVoice() }
        action(speech, "Preview selected voice") { previewVoice() }
        action(speech, "Phone voice data") { openVoiceData() }
        action(speech, "Refresh installed voices") { configureVoice() }
        label(speech, "The local Ryan male voice speaks English on your Ayllin server. It is not Gemini’s voice. Connect your server to preview it. Phone voices are optional; network phone voices send spoken text to their provider only if enabled.", 12f, muted)
        serverVoice.setOnCheckedChangeListener { _, checked -> generation++; stopListening(); stopAudio(); setBusy(false); connectButton.isEnabled = true; getPreferences(MODE_PRIVATE).edit().putBoolean("local_male_voice",checked).apply(); configureVoice() }
        networkVoice.setOnCheckedChangeListener { _, checked -> getPreferences(MODE_PRIVATE).edit().putBoolean("network_tts",checked).apply(); if (tts != null) configureVoice() }
        cloudSpeech = toggle(speech, "Allow system speech service fallback", false)
        label(speech, "On-device recognition is preferred. Enabling fallback may send speech to your phone’s speech provider. Your selected text-to-speech voice may also use a network.", 12f, muted)
        gap(speech, 10); label(speech, "Microphone capture stops when you leave the app. No audio recordings or password are saved.", 12f, muted)
        val help = card(settingsPage); label(help, "Connecting over USB?", 16f, ink, true)
        label(help, "The deployed HTTPS API is selected by default. For local development with adb reverse, debug builds also allow http://127.0.0.1:8000.", 12f, muted)
        demo.setOnCheckedChangeListener { _, _ -> generation++; stopListening(); stopAudio(); setBusy(false); connectButton.isEnabled = true; connectButton.text = "Connect & refresh workspace"; updateMode() }
        updateMode(); showPage(2)
    }

    private fun refreshWorkspace() {
        if (!active || !unlocked() || working) return
        if (demo.isChecked) { updateMode(); showPage(0); return }
        val address = baseUrl.text.toString().trim().trimEnd('/')
        val secret = password.text.toString()
        try {
            val uri = URI(address)
            val local = BuildConfig.DEBUG && uri.scheme == "http" && uri.host in listOf("10.0.2.2", "127.0.0.1", "localhost")
            require((uri.scheme == "https" || local) && !uri.host.isNullOrBlank() && uri.userInfo == null && uri.query == null && uri.fragment == null && (uri.path.isNullOrEmpty() || uri.path == "/"))
            require(secret.isNotBlank())
        } catch (_: Exception) { connectionDetail.text = "Enter a valid HTTPS API address and your cloud workspace password."; return }
        setBusy(true); connectButton.isEnabled = false; connectButton.text = "Connecting…"; connectionDetail.text = "Checking your workspace…"
        val requestGeneration = generation
        executor.execute {
            var connection: HttpURLConnection? = null
            try {
                val client = URL("$address/api/dashboard").openConnection() as HttpURLConnection
                connection = client; client.instanceFollowRedirects = false; client.connectTimeout = 10000; client.readTimeout = 15000
                client.setRequestProperty("Authorization", "Basic " + Base64.encodeToString("ayllin:$secret".toByteArray(Charsets.UTF_8), Base64.NO_WRAP))
                ConnectionErrors.check(client.responseCode)
                val payload = client.inputStream.bufferedReader().use { reader ->
                    val chars = CharArray(131073); var total = 0
                    while (total < chars.size) { val n = reader.read(chars, total, chars.size - total); if (n < 0) break; total += n }
                    require(total < chars.size); JSONObject(String(chars, 0, total))
                }
                val sourceStates = payload.optJSONArray("sources")
                val accounts = (0 until (sourceStates?.length() ?: 0)).mapNotNull { index ->
                    sourceStates?.optJSONObject(index)?.let { source ->
                        val provider = source.optString("provider")
                        if (provider in listOf("gmail", "linkedin")) "$provider: ${source.optString("state").replace('_', ' ')}" else null
                    }
                }.joinToString(" · ")
                val voiceState = checkServerVoice(address, secret)
                val chat = ConversationClient(address, secret)
                val chatState = try { val state = chat.status(); if (state.optBoolean("ready")) "Ollama conversation is ready." else state.optString("message", "Ollama is not ready.") } catch (_: Exception) { "Deploy the conversation backend to enable Ollama chat." }
                val saved = try { chat.list() } catch (_: Exception) { org.json.JSONArray() }
                val preferred = getPreferences(MODE_PRIVATE).getString("conversation_id", null)
                val resumed = (0 until saved.length()).map { saved.getJSONObject(it).getString("id") }.let { ids -> ids.firstOrNull { it == preferred } ?: ids.firstOrNull() }
                val transcript = if (resumed != null) try { ConversationClient.transcript(chat.history(resumed).getJSONArray("messages")) } catch (_: Exception) { "" } else ""
                runOnUiThread {
                    if (active && requestGeneration == generation) {
                        setBusy(false); connectButton.isEnabled = true; connectButton.text = "Refresh workspace"
                        connectionDetail.text = "Connected. $accounts\n$voiceState\n$chatState"
                        conversationId = resumed; conversationTranscript = transcript
                        if (resumed != null) getPreferences(MODE_PRIVATE).edit().putString("conversation_id", resumed).apply()
                        if (transcript.isNotBlank()) answer.text = transcript
                        voiceDescription.text = voiceState
                        connectionLabel.text = (if (payload.optBoolean("worker_healthy")) "● Connected · Worker online" else "Connected · Worker needs attention") + "\n$accounts\n$voiceState\n$chatState"
                        emailCount.text = payload.optInt("job_count").toString()
                        val alerts = payload.optJSONObject("notifications")
                        alertState.text = if (alerts?.optBoolean("enabled") == true) "On" else "Off"
                        val first = payload.optJSONArray("priorities")?.optJSONObject(0)
                        focusTitle.text = first?.optString("title") ?: "You’re caught up."
                        focusDetail.text = first?.optString("reason") ?: "No priorities in your connected data."
                        showPage(0)
                    }
                }
            } catch (error: Exception) {
                val message = ConnectionErrors.describe(error)
                runOnUiThread { if (active && requestGeneration == generation) { setBusy(false); connectButton.isEnabled = true; connectButton.text = "Try connecting again"; connectionLabel.text = "Not connected · Open Settings"; connectionDetail.text = message; showPage(2) } }
            } finally { connection?.disconnect() }
        }
    }

    private fun checkServerVoice(address: String, secret: String): String {
        var connection: HttpURLConnection? = null
        return try {
            val client = URL("$address/api/voice/status").openConnection() as HttpURLConnection
            connection = client; client.instanceFollowRedirects = false
            client.connectTimeout = 5000; client.readTimeout = 5000
            client.setRequestProperty("Authorization", "Basic " + Base64.encodeToString("ayllin:$secret".toByteArray(Charsets.UTF_8), Base64.NO_WRAP))
            if (client.responseCode != 200) "Text is connected. Server voice status is unavailable."
            else {
                val body = client.inputStream.bufferedReader().use { it.readTextBounded(4096) }
                if (JSONObject(body).optBoolean("ready")) "English male server voice is ready."
                else "Text is connected. Install the server voice on Hostinger to enable speech."
            }
        } catch (_: Exception) { "Text is connected. Voice readiness could not be checked." }
        finally { connection?.disconnect() }
    }

    private fun java.io.Reader.readTextBounded(limit: Int): String {
        val buffer = CharArray(limit + 1); var total = 0
        while (total < buffer.size) { val count = read(buffer, total, buffer.size - total); if (count < 0) break; total += count }
        require(total <= limit)
        return String(buffer, 0, total)
    }

    private fun stopAudio() {
        tts?.stop()
        audioPlayer?.release(); audioPlayer = null
        audioFile?.delete(); audioFile = null
    }
    private fun playServerVoice(text: String) {
        if (!active || !unlocked() || working) return
        val address = baseUrl.text.toString().trim().trimEnd('/')
        val secret = password.text.toString()
        try {
            val uri = URI(address)
            val local = BuildConfig.DEBUG && uri.scheme == "http" && uri.host in listOf("10.0.2.2", "127.0.0.1", "localhost")
            require((uri.scheme == "https" || local) && !uri.host.isNullOrBlank() && uri.userInfo == null && uri.query == null && uri.fragment == null && (uri.path.isNullOrEmpty() || uri.path == "/") && secret.isNotBlank())
        } catch (_: Exception) {
            status.text = "Connect your Ayllin server in Settings to use the local male voice. Text replies are still available."
            Toast.makeText(this,"Enter your server address and password in Settings first.",Toast.LENGTH_LONG).show(); return
        }
        stopAudio(); setBusy(true); status.text = "Preparing the local male voice…"
        val requestGeneration = generation
        executor.execute {
            var client: HttpURLConnection? = null
            try {
                val connection = URL("$address/api/voice/speech").openConnection() as HttpURLConnection
                client = connection; connection.requestMethod = "POST"; connection.instanceFollowRedirects = false
                connection.connectTimeout = 10000; connection.readTimeout = 60000; connection.doOutput = true
                connection.setRequestProperty("Content-Type","application/json")
                connection.setRequestProperty("Authorization","Basic " + Base64.encodeToString("ayllin:$secret".toByteArray(Charsets.UTF_8),Base64.NO_WRAP))
                connection.outputStream.use { it.write(JSONObject().put("text",text.take(1500)).toString().toByteArray(Charsets.UTF_8)) }
                ConnectionErrors.check(connection.responseCode, speech = true)
                check(connection.contentType?.startsWith("audio/wav") == true)
                val output = ByteArrayOutputStream()
                connection.inputStream.use { input ->
                    val buffer = ByteArray(8192)
                    while (true) { val size = input.read(buffer); if (size < 0) break; check(output.size()+size<=8*1024*1024); output.write(buffer,0,size) }
                }
                val audio = output.toByteArray()
                check(audio.size>=44 && String(audio,0,4,Charsets.US_ASCII)=="RIFF")
                runOnUiThread {
                    if (active && unlocked() && requestGeneration == generation) {
                        try {
                            stopAudio()
                            val file = File.createTempFile("ayllin-voice-", ".wav",cacheDir)
                            audioFile = file; file.writeBytes(audio)
                            val player = MediaPlayer(); audioPlayer = player
                            player.setAudioAttributes(AudioAttributes.Builder().setContentType(AudioAttributes.CONTENT_TYPE_SPEECH).setUsage(AudioAttributes.USAGE_ASSISTANT).build())
                            player.setDataSource(file.absolutePath)
                            player.setOnCompletionListener { stopAudio(); status.text = "Ready. Microphone is off." }
                            player.setOnErrorListener { _, _, _ -> stopAudio(); status.text = "Audio playback failed. Text reply is available."; true }
                            player.setOnPreparedListener { if (active && unlocked() && requestGeneration==generation) { it.start(); status.text = "Speaking · Ryan, English male" } else stopAudio() }
                            player.prepareAsync(); setBusy(false)
                        } catch (_: Exception) { stopAudio(); setBusy(false); status.text = "Audio playback failed. Text reply is available." }
                    } else if (active && requestGeneration == generation) setBusy(false)
                }
            } catch (error: Exception) {
                val message = ConnectionErrors.describe(error)
                runOnUiThread { if (active && requestGeneration == generation) { setBusy(false); status.text = "$message Text reply is available." } }
            } finally { client?.disconnect() }
        }
    }

    private fun availableVoices(): List<android.speech.tts.Voice> {
        val language = "en"
        return tts?.voices.orEmpty().filter { voice ->
            voice.locale.language == language && (!voice.isNetworkConnectionRequired || networkVoice.isChecked) &&
                !voice.features.orEmpty().contains(TextToSpeech.Engine.KEY_FEATURE_NOT_INSTALLED)
        }.sortedWith(compareBy<android.speech.tts.Voice> { it.isNetworkConnectionRequired }.thenByDescending { it.quality }.thenBy { it.name })
    }
    private fun configureVoice() {
        if (serverVoice.isChecked) {
            ttsReady = false
            voiceDescription.text = "Ryan · English male neural voice · Generated locally on your Ayllin server. Not an exact Gemini voice. Your server connection is required."
            return
        }
        val engine = tts ?: return
        engine.stop(); ttsReady = false
        val choices = availableVoices()
        val preferred = getPreferences(MODE_PRIVATE).getString("en_voice_name", null)
        val selected = choices.firstOrNull { it.name == preferred } ?: choices.firstOrNull()
        if (selected == null) {
            voiceDescription.text = "No installed English voice matches these settings. Text replies still work."
            return
        }
        ttsReady = engine.setVoice(selected) == TextToSpeech.SUCCESS
        if (ttsReady) {
            engine.setPitch(1.0f); engine.setSpeechRate(0.95f)
            voiceDescription.text = "Selected: ${selected.name} · ${selected.locale.toLanguageTag()} · ${if (selected.isNetworkConnectionRequired) "network voice" else "on-device voice"}. English replies stay in English. Preview this phone voice to check its sound; Android does not provide reliable gender labels."
        } else voiceDescription.text = "The phone could not activate this voice. Try a different installed voice."
    }
    private fun chooseVoice() {
        if (serverVoice.isChecked) { previewVoice(); return }
        val choices = availableVoices()
        if (choices.isEmpty()) { configureVoice(); Toast.makeText(this, "Install a matching voice first, then refresh voices.", Toast.LENGTH_LONG).show(); return }
        val labels = choices.map { "${it.name} · ${if (it.isNetworkConnectionRequired) "network" else "on device"}" }.toTypedArray()
        android.app.AlertDialog.Builder(this).setTitle("Choose a voice to preview")
            .setItems(labels) { _, index ->
                val voice = choices[index]
                getPreferences(MODE_PRIVATE).edit().putString("en_voice_name",voice.name).apply()
                configureVoice(); previewVoice()
            }.setNegativeButton("Close",null).show()
    }
    private fun previewVoice() {
        if (!active || !unlocked()) return
        val sample = "Hello, I am Ayllin. Let’s take a look at your priorities, your job matches, and what needs your attention today."
        if (serverVoice.isChecked) { playServerVoice(sample); return }
        configureVoice()
        if (!ttsReady) return
        tts?.speak(sample,TextToSpeech.QUEUE_FLUSH,null,"ayllin-voice-preview")
    }
    private fun openVoiceData() {
        stopAudio()
        try {
            val intent = Intent(TextToSpeech.Engine.ACTION_INSTALL_TTS_DATA)
            tts?.defaultEngine?.let { intent.setPackage(it) }
            startActivity(intent)
        } catch (_: Exception) { Toast.makeText(this,"Open your phone Settings and search for Text-to-speech, then install English voice data if your engine offers it.",Toast.LENGTH_LONG).show() }
    }

    private fun unlocked(): Boolean = !getSystemService(KeyguardManager::class.java).isDeviceLocked
    private fun setBusy(value: Boolean) { working = value; ask.isEnabled = !value; mic.isEnabled = !value }
    private fun present(value: String) {
        if (!active || !unlocked()) return
        showPage(1)
        answer.text = value
        status.text = "Ready. Microphone is off."
        if (speak.isChecked && serverVoice.isChecked) { playServerVoice(value) }
        else if (speak.isChecked) {
            configureVoice()
            if (ttsReady) tts?.speak(value, TextToSpeech.QUEUE_FLUSH, null, "ayllin-reply")
            else status.text = "Reply is ready as text. Choose or install a matching voice in Settings."
        }
    }

    private fun askAyllin() {
        if (working || !active) return
        showPage(1)
        if (!unlocked()) { status.text = "Unlock your phone before requesting private information."; return }
        val query = question.text.toString().trim().take(2000)
        if (query.isBlank()) { status.text = "Type a question or tap to talk."; return }
        stopListening(); stopAudio()
        if (demo.isChecked) { present("Demo only. In live mode, I can summarize your priorities, job emails, project notes, and notification delivery. No real data was fetched."); return }
        val address = baseUrl.text.toString().trim().trimEnd('/')
        val secret = password.text.toString()
        try {
            val uri = URI(address)
            val debugLoopback = BuildConfig.DEBUG && uri.scheme == "http" && uri.host in listOf("10.0.2.2", "127.0.0.1", "localhost")
            require((uri.scheme == "https" || debugLoopback) && !uri.host.isNullOrBlank() && uri.userInfo == null && uri.query == null && uri.fragment == null && (uri.path.isNullOrEmpty() || uri.path == "/"))
        } catch (_: Exception) { status.text = "Use your private HTTPS server address. Debug builds also allow explicit emulator/USB loopback HTTP."; return }
        if (secret.isBlank()) { connectionDetail.text = "Enter your cloud workspace password, then connect. It clears when you leave the app."; showPage(2); return }
        (getSystemService(INPUT_METHOD_SERVICE) as InputMethodManager).hideSoftInputFromWindow(question.windowToken, 0)
        setBusy(true); status.text = "Asking your Ayllin server…"
        val requestGeneration = generation
        executor.execute {
            try {
                val client = ConversationClient(address, secret)
                val id = conversationId ?: client.create().also { created ->
                    runOnUiThread { if (active && requestGeneration == generation) {
                        conversationId = created; getPreferences(MODE_PRIVATE).edit().putString("conversation_id", created).apply()
                    } }
                }
                val response = client.reply(id, query)
                val messages = response.getJSONArray("messages")
                val reply = messages.getJSONObject(messages.length() - 1).getString("content")
                val addition = ConversationClient.transcript(messages)
                runOnUiThread {
                    if (active && requestGeneration == generation) {
                        conversationId = id; getPreferences(MODE_PRIVATE).edit().putString("conversation_id", id).apply()
                        conversationTranscript = (conversationTranscript + addition).takeLast(30000)
                        setBusy(false); present(reply); answer.text = conversationTranscript; question.text.clear()
                    }
                }
            } catch (error: Exception) {
                val message = ConnectionErrors.describe(error)
                runOnUiThread { if (active && requestGeneration == generation) { setBusy(false); status.text = message } }
            }
        }
    }

    private fun chooseConversation() {
        if (!active || working) return
        if (password.text.isBlank()) { showPage(2); connectionDetail.text = "Enter your cloud password, then connect."; return }
        val address = baseUrl.text.toString().trim().trimEnd('/')
        val secret = password.text.toString()
        val requestGeneration = generation
        setBusy(true)
        executor.execute {
            try {
                val saved = ConversationClient(address, secret).list()
                val titles = (0 until saved.length()).map { saved.getJSONObject(it).getString("title") }.toTypedArray()
                runOnUiThread {
                    if (active && requestGeneration == generation) {
                        setBusy(false)
                        if (titles.isEmpty()) status.text = "No saved conversations yet. Ask a question to start one."
                        else android.app.AlertDialog.Builder(this).setTitle("Saved conversations").setItems(titles) { _, index ->
                            openConversation(saved.getJSONObject(index).getString("id"))
                        }.setNegativeButton("Cancel", null).show()
                    }
                }
            } catch (error: Exception) {
                val message = ConnectionErrors.describe(error)
                runOnUiThread { if (active && requestGeneration == generation) { setBusy(false); status.text = message } }
            }
        }
    }

    private fun openConversation(id: String) {
        if (!active || working || password.text.isBlank()) return
        val client = ConversationClient(baseUrl.text.toString().trim().trimEnd('/'), password.text.toString())
        val requestGeneration = generation; setBusy(true); stopAudio()
        executor.execute {
            try {
                val transcript = ConversationClient.transcript(client.history(id).getJSONArray("messages"))
                runOnUiThread {
                    if (active && requestGeneration == generation) {
                        conversationId = id; conversationTranscript = transcript; answer.text = transcript
                        getPreferences(MODE_PRIVATE).edit().putString("conversation_id", id).apply()
                        setBusy(false); showPage(1); status.text = "Conversation restored. Ask a follow-up question."
                    }
                }
            } catch (error: Exception) {
                val message = ConnectionErrors.describe(error)
                runOnUiThread { if (active && requestGeneration == generation) { setBusy(false); status.text = message } }
            }
        }
    }

    private fun beginListening() {
        if (!active || !unlocked() || working) return
        showPage(1)
        if (checkSelfPermission(Manifest.permission.RECORD_AUDIO) != PackageManager.PERMISSION_GRANTED) {
            requestPermissions(arrayOf(Manifest.permission.RECORD_AUDIO), 10); return
        }
        stopListening(); stopAudio()
        val onDevice = SpeechRecognizer.isOnDeviceRecognitionAvailable(this)
        if (!onDevice && !cloudSpeech.isChecked) { status.text = "On-device speech is unavailable. Type your question, or explicitly allow the phone speech service."; return }
        if (!onDevice && !SpeechRecognizer.isRecognitionAvailable(this)) { status.text = "No speech recognition service is available. Type your question."; return }
        try {
            recognizer = if (onDevice) SpeechRecognizer.createOnDeviceSpeechRecognizer(this) else SpeechRecognizer.createSpeechRecognizer(this)
            recognizer?.setRecognitionListener(this)
            val intent = Intent(RecognizerIntent.ACTION_RECOGNIZE_SPEECH).apply {
                putExtra(RecognizerIntent.EXTRA_LANGUAGE_MODEL, RecognizerIntent.LANGUAGE_MODEL_FREE_FORM)
                putExtra(RecognizerIntent.EXTRA_LANGUAGE, "en-US")
                putExtra(RecognizerIntent.EXTRA_MAX_RESULTS, 1)
                putExtra(RecognizerIntent.EXTRA_PARTIAL_RESULTS, false)
            }
            listening = true; mic.text = "Stop listening"; status.text = "Listening now…"
            recognizer?.startListening(intent)
        } catch (_: Exception) { stopListening(); status.text = "Speech recognition could not start. Type your question instead." }
    }

    private fun stopListening() { recognizer?.cancel(); recognizer?.destroy(); recognizer = null; listening = false; if (::mic.isInitialized) mic.text = "Tap to talk" }
    override fun onRequestPermissionsResult(code: Int, permissions: Array<out String>, results: IntArray) {
        super.onRequestPermissionsResult(code, permissions, results)
        if (code == 10 && results.firstOrNull() == PackageManager.PERMISSION_GRANTED && active) beginListening()
        else if (::status.isInitialized) status.text = "Microphone permission declined. Typed questions still work."
    }
    override fun onResults(results: Bundle?) {
        val transcript = results?.getStringArrayList(SpeechRecognizer.RESULTS_RECOGNITION)?.firstOrNull()
        stopListening()
        if (!transcript.isNullOrBlank() && active) { question.setText(transcript); askAyllin() }
        else status.text = "No speech recognized. Try again or type your question."
    }
    override fun onError(error: Int) { stopListening(); if (active) status.text = "Speech recognition stopped (code $error). Try again or type your question." }
    override fun onReadyForSpeech(params: Bundle?) {}
    override fun onBeginningOfSpeech() {}
    override fun onRmsChanged(rms: Float) {}
    override fun onBufferReceived(buffer: ByteArray?) {}
    override fun onEndOfSpeech() { if (active) status.text = "Processing speech…" }
    override fun onPartialResults(results: Bundle?) {}
    override fun onEvent(type: Int, params: Bundle?) {}
    override fun onStart() {
        super.onStart(); active = true
        if (::ask.isInitialized) {
            setBusy(false); connectButton.isEnabled = true; connectButton.text = "Connect & refresh workspace"
            if (!demo.isChecked && password.text.isBlank()) {
                connectionLabel.text = "Not connected · Sign in in Settings"
                connectionDetail.text = "Enter the cloud workspace password used on the website, then connect. For privacy, it clears when you leave the app."
                showPage(2)
            }
        }
    }
    override fun onStop() {
        active = false; generation++; stopListening(); stopAudio()
        if (::password.isInitialized) password.text.clear()
        super.onStop()
    }
    override fun onDestroy() { stopAudio(); recognizer?.destroy(); tts?.shutdown(); executor.shutdownNow(); super.onDestroy() }
}
