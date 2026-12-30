package com.nick.friendsonly

import android.content.Context
import java.io.File
import java.net.HttpURLConnection
import java.net.URL
import kotlin.concurrent.thread

/**
 * The filter script. The app carries a copy, and fetches a newer one from your own GitHub
 * repository when there is one, so a fix reaches the phone without installing the app again.
 */
object Filter {
    private const val NAME = "friends-only.user.js"
    private fun saved(context: Context) = File(context.filesDir, NAME)

    fun current(context: Context): String {
        val built = context.assets.open(NAME).bufferedReader().use { it.readText() }
        val newer = runCatching { saved(context).readText() }.getOrNull() ?: return built
        return if (isNewer(newer, built)) newer else built
    }

    /** Saves a newer script, if any. It is used the next time the app starts. */
    fun update(context: Context) {
        val address = BuildConfig.FILTER_URL
        if (!address.startsWith("https://raw.githubusercontent.com/")) return
        val app = context.applicationContext
        thread {
            runCatching {
                val link = URL(address).openConnection() as HttpURLConnection
                link.useCaches = false
                link.connectTimeout = 15_000
                link.readTimeout = 15_000
                if (link.responseCode != 200) return@runCatching
                val text = link.inputStream.bufferedReader().use { it.readText() }
                if (!isNewer(text, current(app))) return@runCatching
                // Write beside it, then swap: a half-written filter can never be used.
                val part = File(app.filesDir, "$NAME.part")
                part.writeText(text)
                part.renameTo(saved(app))
            } // offline: keep what we have
        }
    }

    internal fun isNewer(a: String, b: String): Boolean {
        val x = version(a) ?: return false // not our script
        val y = version(b) ?: return true
        for (i in 0 until maxOf(x.size, y.size)) {
            val difference = x.getOrElse(i) { 0 } - y.getOrElse(i) { 0 }
            if (difference != 0) return difference > 0
        }
        return false
    }

    private fun version(script: String): List<Int>? {
        if ("// @name         Friends Only" !in script) return null
        return Regex("""^// @version\s+([\d.]+)\s*$""", RegexOption.MULTILINE).find(script)?.groupValues?.get(1)
            ?.split(".")?.map { it.toIntOrNull() ?: 0 }
    }
}
