//package android
//
//class DeviceAgentActivity {
//}

// kotlin
/*
File: android/app/src/main/java/com/example/autoglm/DeviceAgentActivity.kt
Minimal agent Activity:
- Generates a device id and persists in SharedPreferences
- Registers with backend
- Polls backend for tasks while in foreground (Coroutine)
- Executes supported steps and reports back
*/
package com.example.autoglm

import android.app.Activity
import android.content.*
import android.net.Uri
import android.os.Bundle
import android.os.Environment
import android.widget.Button
import android.widget.EditText
import android.widget.TextView
import android.widget.Toast
import kotlinx.coroutines.*
import org.json.JSONObject
import java.io.File
import java.io.FileOutputStream
import java.util.*
import java.net.HttpURLConnection
import java.net.URL

class DeviceAgentActivity : Activity() {
    private val prefsKey = "autoglm_prefs"
    private lateinit var deviceId: String
    private var pollingJob: Job? = null
    private val backendBase = "http://10.0.2.2:5000" // emulator -> host machine; change to backend host if needed

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        val tv = TextView(this)
        val btnRegister = Button(this)
        val btnPoll = Button(this)
        val et = EditText(this)
        tv.text = "AutoGLM Agent"
        btnRegister.text = "Register"
        btnPoll.text = "Start Polling"
        et.hint = "Backend URL (optional)"
        val layout = android.widget.LinearLayout(this)
        layout.orientation = android.widget.LinearLayout.VERTICAL
        layout.addView(tv)
        layout.addView(et)
        layout.addView(btnRegister)
        layout.addView(btnPoll)
        setContentView(layout)

        val prefs = getSharedPreferences(prefsKey, MODE_PRIVATE)
        deviceId = prefs.getString("device_id", null) ?: UUID.randomUUID().toString().also {
            prefs.edit().putString("device_id", it).apply()
        }
        tv.append("\nDevice ID: $deviceId")

        btnRegister.setOnClickListener {
            val base = if (et.text.isNotEmpty()) et.text.toString() else backendBase
            GlobalScope.launch(Dispatchers.IO) {
                registerDevice(base)
            }
        }
        btnPoll.setOnClickListener {
            if (pollingJob == null) {
                pollingJob = startPolling(et.text.toString().ifEmpty { backendBase })
                btnPoll.text = "Stop Polling"
            } else {
                pollingJob?.cancel()
                pollingJob = null
                btnPoll.text = "Start Polling"
            }
        }
    }

    private suspend fun registerDevice(base: String) {
        val url = URL("$base/api/register_device")
        val info = JSONObject()
        info.put("platform", "android")
        info.put("model", android.os.Build.MODEL)
        val payload = JSONObject()
        payload.put("device_id", deviceId)
        payload.put("info", info)
        try {
            val conn = (url.openConnection() as HttpURLConnection)
            conn.requestMethod = "POST"
            conn.setRequestProperty("Content-Type", "application/json")
            conn.doOutput = true
            conn.outputStream.use { it.write(payload.toString().toByteArray()) }
            val code = conn.responseCode
            runOnUiThread {
                Toast.makeText(this, "Register response: $code", Toast.LENGTH_SHORT).show()
            }
        } catch (e: Exception) {
            runOnUiThread {
                Toast.makeText(this, "Register failed: ${e.message}", Toast.LENGTH_LONG).show()
            }
        }
    }

    private fun startPolling(base: String) = CoroutineScope(Dispatchers.IO).launch {
        while (isActive) {
            try {
                val pollUrl = URL("$base/api/device/$deviceId/poll")
                val conn = (pollUrl.openConnection() as HttpURLConnection)
                conn.requestMethod = "GET"
                val code = conn.responseCode
                if (code == 200) {
                    val text = conn.inputStream.bufferedReader().readText()
                    val obj = org.json.JSONObject(text)
                    val task = obj.optJSONObject("task")
                    if (task != null) {
                        val taskId = task.getString("id")
                        // mark running
                        reportStatus(base, taskId, "running", JSONObject())
                        val interp = task.opt("interpretation")
                        val result = executeTask(task)
                        reportStatus(base, taskId, if (result.optBoolean("success", false)) "completed" else "failed", result)
                    }
                }
            } catch (e: Exception) {
                // ignore for now
            }
            delay(6000)
        }
    }

    private fun reportStatus(base: String, taskId: String, status: String, result: org.json.JSONObject) {
        try {
            val url = URL("$base/api/task/$taskId/report")
            val conn = (url.openConnection() as HttpURLConnection)
            conn.requestMethod = "POST"
            conn.setRequestProperty("Content-Type", "application/json")
            conn.doOutput = true
            val payload = JSONObject()
            payload.put("status", status)
            payload.put("result", result)
            conn.outputStream.use { it.write(payload.toString().toByteArray()) }
            conn.inputStream  // consume
        } catch (e: Exception) {
            // swallow
        }
    }

    private fun executeTask(taskObj: org.json.JSONObject): org.json.JSONObject {
        val result = org.json.JSONObject()
        try {
            val interp = taskObj.opt("interpretation")
            val stepsArr = if (interp is org.json.JSONObject) interp.optJSONArray("steps") else null
            if (stepsArr == null) {
                // try fallback: look in taskObj -> interpretation.raw
                result.put("success", false)
                result.put("error", "no_interpretation")
                return result
            }
            for (i in 0 until stepsArr.length()) {
                val step = stepsArr.getJSONObject(i)
                val t = step.getString("type")
                when (t) {
                    "open_url" -> {
                        val url = step.getString("url")
                        val intent = Intent(Intent.ACTION_VIEW, Uri.parse(url))
                        intent.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
                        startActivity(intent)
                        Thread.sleep(800) // give time
                    }
                    "open_app" -> {
                        val pkg = step.optString("package", null)
                        if (pkg != null) {
                            val pm = packageManager
                            val launch = pm.getLaunchIntentForPackage(pkg)
                            if (launch != null) {
                                launch.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
                                startActivity(launch)
                            } else {
                                // package not found
                            }
                        }
                        Thread.sleep(600)
                    }
                    "play_first_youtube_result" -> {
                        // open youtube search results (best-effort)
                        val iurl = Intent(Intent.ACTION_VIEW, Uri.parse("https://www.youtube.com/results?search_query=pop+song"))
                        iurl.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
                        startActivity(iurl)
                        Thread.sleep(1000)
                    }
                    "input_text" -> {
                        val text = step.optString("text", "")
                        val cb = getSystemService(CLIPBOARD_SERVICE) as android.content.ClipboardManager
                        val clip = android.content.ClipData.newPlainText("autoglm", text)
                        cb.setPrimaryClip(clip)
                        // inform user via toast
                        runOnUiThread {
                            Toast.makeText(this, "Text copied to clipboard: $text", Toast.LENGTH_SHORT).show()
                        }
                        Thread.sleep(400)
                    }
                    "screenshot" -> {
                        // Simulated screenshot saved to app external files dir
                        val fname = "screenshot_${System.currentTimeMillis()}.txt"
                        val f = File(getExternalFilesDir(null), fname)
                        FileOutputStream(f).use { it.write("simulated screenshot".toByteArray()) }
                        result.put("screenshot_path", f.absolutePath)
                    }
                    else -> {
                        // unknown step: ignore
                    }
                }
            }
            result.put("success", true)
        } catch (e: Exception) {
            result.put("success", false)
            result.put("error", e.message)
        }
        return result
    }

    override fun onDestroy() {
        super.onDestroy()
        pollingJob?.cancel()
    }
}