package com.nick.friendsonly

import android.Manifest
import android.annotation.SuppressLint
import android.content.ActivityNotFoundException
import android.content.Intent
import android.content.pm.PackageManager
import android.net.Uri
import android.os.Bundle
import android.view.View
import android.view.ViewGroup
import android.webkit.CookieManager
import android.webkit.PermissionRequest
import android.webkit.RenderProcessGoneDetail
import android.webkit.ValueCallback
import android.webkit.WebChromeClient
import android.webkit.WebResourceError
import android.webkit.WebResourceRequest
import android.webkit.WebResourceResponse
import android.webkit.WebStorage
import android.webkit.WebView
import android.webkit.WebViewClient
import android.widget.FrameLayout
import androidx.activity.addCallback
import androidx.activity.result.contract.ActivityResultContracts
import androidx.appcompat.app.AlertDialog
import androidx.appcompat.app.AppCompatActivity
import androidx.core.view.ViewCompat
import androidx.core.view.WindowInsetsCompat
import androidx.webkit.WebViewCompat
import androidx.webkit.WebViewFeature
import com.google.android.material.bottomnavigation.BottomNavigationView

/** Two pages, Friends and Messages, plus a More button for the few other things you need. */
class MainActivity : AppCompatActivity() {

    /** One tab: its web page and whether you were signed in when that page loaded. */
    private class Page(val home: String, val web: WebView) {
        var loadedSignedIn: Boolean? = null
        var failed = false
    }

    private val pages = mutableMapOf<Int, Page>()
    private lateinit var holder: FrameLayout
    private lateinit var tabs: BottomNavigationView
    private lateinit var retry: View
    private var shown = R.id.friends

    private var fileAnswer: ValueCallback<Array<Uri>>? = null
    private val pickFile = registerForActivityResult(ActivityResultContracts.StartActivityForResult()) {
        fileAnswer?.onReceiveValue(WebChromeClient.FileChooserParams.parseResult(it.resultCode, it.data))
        fileAnswer = null
    }
    private var micRequest: PermissionRequest? = null
    private val askMic = registerForActivityResult(ActivityResultContracts.RequestPermission()) { answerMic(it) }

    override fun onCreate(saved: Bundle?) {
        super.onCreate(saved)
        setContentView(R.layout.main)
        holder = findViewById(R.id.pages)
        tabs = findViewById(R.id.tabs)
        retry = findViewById(R.id.retry)

        // Keep clear of the status bar, gesture bar and keyboard. While you type, the tabs step aside.
        ViewCompat.setOnApplyWindowInsetsListener(findViewById(R.id.root)) { root, insets ->
            val edges = insets.getInsets(WindowInsetsCompat.Type.systemBars() or WindowInsetsCompat.Type.displayCutout() or WindowInsetsCompat.Type.ime())
            root.setPadding(edges.left, edges.top, edges.right, edges.bottom)
            tabs.visibility = if (insets.isVisible(WindowInsetsCompat.Type.ime())) View.GONE else View.VISIBLE
            WindowInsetsCompat.CONSUMED
        }
        ViewCompat.setOnApplyWindowInsetsListener(tabs) { _, insets -> insets } // the space is already made above

        tabs.setOnItemSelectedListener { item ->
            if (item.itemId == R.id.more) { showMore(); false } else { show(item.itemId); true }
        }
        // Tapping the tab you are already on takes you back to its first page.
        tabs.setOnItemReselectedListener { go(page()) }
        retry.setOnClickListener { reload() }

        onBackPressedDispatcher.addCallback(this) {
            when {
                page().web.canGoBack() -> page().web.goBack()
                shown != R.id.friends -> tabs.selectedItemId = R.id.friends
                else -> moveTaskToBack(true)
            }
        }

        if (!WebViewFeature.isFeatureSupported(WebViewFeature.DOCUMENT_START_SCRIPT)) {
            // Without this the filter can't run, and an unfiltered page is not what this app is for.
            AlertDialog.Builder(this).setMessage("Update \"Android System WebView\" in the Play Store, then open this app again.")
                .setPositiveButton("OK") { _, _ -> finish() }.setCancelable(false).show()
            return
        }
        Filter.update(this)
        val start = saved?.getInt("shown") ?: R.id.friends
        if (start == R.id.friends) show(start) else tabs.selectedItemId = start
    }

    override fun onSaveInstanceState(out: Bundle) {
        super.onSaveInstanceState(out)
        out.putInt("shown", shown)
    }

    override fun onPause() {
        super.onPause()
        CookieManager.getInstance().flush() // keeps you signed in
    }

    override fun onDestroy() {
        pages.values.forEach { it.web.destroy() }
        super.onDestroy()
    }

    // ---- Tabs ----

    private fun page() = pages.getOrPut(shown) {
        val home = if (shown == R.id.messages) "$SITE/direct/inbox/" else "$SITE/?variant=following"
        Page(home, WebView(this)).also { open(it) }
    }

    private fun show(tab: Int) {
        shown = tab
        val now = page()
        pages.values.forEach { it.web.visibility = if (it === now && !it.failed) View.VISIBLE else View.GONE }
        retry.visibility = if (now.failed) View.VISIBLE else View.GONE
        // Signing in on one tab signs in the other: reload if that changed since this page loaded.
        val before = now.loadedSignedIn
        if (before != null && before != signedIn()) go(now)
    }

    private fun signedIn() = CookieManager.getInstance().getCookie(SITE).orEmpty()
        .split(";").any { it.trim().startsWith("sessionid=") && it.trim() != "sessionid=" }

    private fun go(page: Page, address: String = page.home) {
        if (page.failed) { page.failed = false; if (pages[shown] === page) retry.visibility = View.GONE } // shown again once it has loaded
        page.web.loadUrl(address)
    }

    private fun reload() = page().let { if (it.failed || it.web.url == null) go(it) else it.web.reload() }

    private fun showMore() {
        val choices = arrayOf("Notifications", "Instagram settings", "Reload", "Sign out on this phone")
        AlertDialog.Builder(this).setItems(choices) { _, which ->
            when (which) {
                0 -> go(page(), "$SITE/notifications/")
                1 -> go(page(), "$SITE/accounts/edit/")
                2 -> reload()
                3 -> confirmSignOut()
            }
        }.show()
    }

    private fun confirmSignOut() {
        AlertDialog.Builder(this).setTitle("Sign out?").setMessage("This clears the Instagram login saved in this app.")
            .setNegativeButton("Cancel", null)
            .setPositiveButton("Sign out") { _, _ ->
                WebStorage.getInstance().deleteAllData()
                CookieManager.getInstance().removeAllCookies { pages.values.forEach { go(it) } }
            }.show()
    }

    // ---- One web page with the filter in it ----

    @SuppressLint("SetJavaScriptEnabled") // Instagram's site needs it
    private fun open(page: Page) {
        val web = page.web
        web.settings.apply {
            javaScriptEnabled = true
            domStorageEnabled = true
            mediaPlaybackRequiresUserGesture = false
            // Introduce ourselves as Chrome on Android, so Instagram sends its normal phone site.
            userAgentString = userAgentString.replace("; wv", "").replace("Version/4.0 ", "")
        }
        web.setBackgroundColor(getColor(R.color.page)) // no white flash in dark mode
        WebViewCompat.addDocumentStartJavaScript(web, "window.__friendsOnlyApp = true;\n" + Filter.current(this), setOf(SITE))
        web.webViewClient = Client(page)
        web.webChromeClient = Chrome()
        holder.addView(web, 0, FrameLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT))
        web.loadUrl(page.home)
    }

    private inner class Client(private val page: Page) : WebViewClient() {
        override fun shouldOverrideUrlLoading(view: WebView, request: WebResourceRequest): Boolean {
            if (!request.isForMainFrame || staysInApp(request.url)) return false
            openOutside(request.url)
            return true
        }

        override fun onReceivedError(view: WebView, request: WebResourceRequest, error: WebResourceError) {
            if (request.isForMainFrame) failed(view)
        }

        /** "Too many requests" and server errors often come as an empty page: offer a retry instead. */
        override fun onReceivedHttpError(view: WebView, request: WebResourceRequest, response: WebResourceResponse) {
            if (request.isForMainFrame && (response.statusCode == 429 || response.statusCode >= 500)) failed(view)
        }

        private fun failed(view: WebView) {
            page.failed = true
            view.visibility = View.GONE
            if (pages[shown] === page) retry.visibility = View.VISIBLE
        }

        override fun onPageFinished(view: WebView, url: String) {
            page.loadedSignedIn = signedIn()
            if (pages[shown] !== page) return
            view.visibility = if (page.failed) View.GONE else View.VISIBLE
            retry.visibility = if (page.failed) View.VISIBLE else View.GONE
        }

        /** Android closed the page to free memory: start fresh instead of crashing. */
        override fun onRenderProcessGone(view: WebView, detail: RenderProcessGoneDetail): Boolean {
            pages.values.forEach { holder.removeView(it.web); it.web.destroy() }
            pages.clear()
            recreate()
            return true
        }
    }

    private inner class Chrome : WebChromeClient() {
        override fun onShowFileChooser(view: WebView, answer: ValueCallback<Array<Uri>>, params: FileChooserParams): Boolean {
            fileAnswer?.onReceiveValue(null)
            fileAnswer = answer
            return try {
                pickFile.launch(params.createIntent())
                true
            } catch (e: ActivityNotFoundException) {
                fileAnswer = null
                false
            }
        }

        /** Voice messages: Android asks you once, then this passes the answer on. */
        override fun onPermissionRequest(request: PermissionRequest) {
            val wantsMic = PermissionRequest.RESOURCE_AUDIO_CAPTURE in request.resources
            if (!wantsMic || request.origin.host?.endsWith("instagram.com") != true) return request.deny()
            micRequest?.deny()
            micRequest = request
            if (checkSelfPermission(Manifest.permission.RECORD_AUDIO) == PackageManager.PERMISSION_GRANTED) answerMic(true)
            else askMic.launch(Manifest.permission.RECORD_AUDIO)
        }

        override fun onPermissionRequestCanceled(request: PermissionRequest) { if (micRequest === request) micRequest = null }
    }

    private fun answerMic(allowed: Boolean) {
        val request = micRequest ?: return
        micRequest = null
        if (allowed) request.grant(arrayOf(PermissionRequest.RESOURCE_AUDIO_CAPTURE)) else request.deny()
    }

    // ---- Links ----

    private fun staysInApp(url: Uri): Boolean {
        val host = url.host?.lowercase() ?: return false
        if (url.scheme != "https" || host == "l.instagram.com") return false
        return listOf("instagram.com", "facebook.com").any { host == it || host.endsWith(".$it") } // Facebook: for signing in
    }

    /** Links to other sites open in your browser. App links (instagram://, Play Store) are ignored. */
    private fun openOutside(url: Uri) {
        // Instagram's click counter: go straight to the real address.
        val target = if (url.host.equals("l.instagram.com", true)) url.getQueryParameter("u")?.let(Uri::parse) ?: url else url
        if (target.scheme !in listOf("http", "https", "mailto", "tel")) return
        try { startActivity(Intent(Intent.ACTION_VIEW, target)) } catch (e: ActivityNotFoundException) { /* nothing on the phone opens it */ }
    }

    private companion object { const val SITE = "https://www.instagram.com" }
}
