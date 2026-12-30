import SafariServices
import UIKit
import WebKit

/// One full-screen Instagram page with the filter running in it.
final class PageController: UIViewController, WKNavigationDelegate, WKUIDelegate {
    private let home: URL
    private let pullToRefresh: Bool
    private var webView: WKWebView!
    private let errorButton = UIButton(type: .system)
    private var loadedSignedIn: Bool?

    init(path: String, pullToRefresh: Bool) {
        home = URL(string: "https://www.instagram.com" + path)!
        self.pullToRefresh = pullToRefresh
        super.init(nibName: nil, bundle: nil)
    }

    required init?(coder: NSCoder) { fatalError("not used") }

    // MARK: - Setup

    override func viewDidLoad() {
        super.viewDidLoad()
        view.backgroundColor = .systemBackground

        let config = WKWebViewConfiguration()
        config.websiteDataStore = .default() // keeps you signed in, shared by both tabs
        config.allowsInlineMediaPlayback = true
        // Introduce ourselves as Safari on iPhone, so Instagram sends its normal phone site.
        let system = UIDevice.current.systemVersion.split(separator: ".").first.map(String.init) ?? "26"
        config.applicationNameForUserAgent = "Version/\(system).0 Mobile/15E148 Safari/604.1"
        for source in ["window.__friendsOnlyApp = true;", Filter.current()] {
            config.userContentController.addUserScript(
                WKUserScript(source: source, injectionTime: .atDocumentStart, forMainFrameOnly: true, in: .defaultClient)
            )
        }

        webView = WKWebView(frame: .zero, configuration: config)
        webView.navigationDelegate = self
        webView.uiDelegate = self
        webView.allowsBackForwardNavigationGestures = true
        webView.isInspectable = true
        webView.isOpaque = false // no white flash in dark mode
        webView.backgroundColor = .systemBackground
        webView.scrollView.backgroundColor = .systemBackground
        if pullToRefresh {
            let control = UIRefreshControl()
            control.addTarget(self, action: #selector(pulled(_:)), for: .valueChanged)
            webView.scrollView.refreshControl = control
        }

        errorButton.setTitle("Instagram isn't answering. Tap to try again.", for: .normal)
        errorButton.addTarget(self, action: #selector(retry), for: .touchUpInside)
        errorButton.isHidden = true

        for sub in [webView!, errorButton] as [UIView] {
            sub.translatesAutoresizingMaskIntoConstraints = false
            view.addSubview(sub)
        }
        NSLayoutConstraint.activate([
            webView.topAnchor.constraint(equalTo: view.safeAreaLayoutGuide.topAnchor),
            webView.bottomAnchor.constraint(equalTo: view.safeAreaLayoutGuide.bottomAnchor),
            webView.leadingAnchor.constraint(equalTo: view.leadingAnchor),
            webView.trailingAnchor.constraint(equalTo: view.trailingAnchor),
            errorButton.centerXAnchor.constraint(equalTo: view.centerXAnchor),
            errorButton.centerYAnchor.constraint(equalTo: view.centerYAnchor),
        ])
        goHome()
    }

    /// Signing in on one tab signs in the other: reload if that changed since this page loaded.
    override func viewWillAppear(_ animated: Bool) {
        super.viewWillAppear(animated)
        checkSignedIn { [weak self] signedIn in
            guard let self, let before = self.loadedSignedIn, before != signedIn else { return }
            self.goHome()
        }
    }

    private func checkSignedIn(_ done: @escaping (Bool) -> Void) {
        WKWebsiteDataStore.default().httpCookieStore.getAllCookies { cookies in
            done(cookies.contains { $0.name == "sessionid" && $0.domain.hasSuffix("instagram.com") && !$0.value.isEmpty })
        }
    }

    // MARK: - Moving around

    func goHome() { webView?.load(URLRequest(url: home)) }

    func load(_ path: String) {
        guard let url = URL(string: "https://www.instagram.com" + path) else { return }
        webView?.load(URLRequest(url: url))
    }

    func reload() {
        if webView?.url == nil { goHome() } else { webView?.reload() }
    }

    @objc private func retry() { reload() }

    @objc private func pulled(_ control: UIRefreshControl) {
        reload()
        DispatchQueue.main.asyncAfter(deadline: .now() + 0.8) { control.endRefreshing() }
    }

    private func staysInApp(_ url: URL) -> Bool {
        guard let host = url.host?.lowercased(), host != "l.instagram.com" else { return false }
        return ["instagram.com", "facebook.com"].contains { host == $0 || host.hasSuffix("." + $0) } // Facebook: for signing in
    }

    /// Links to other sites open in a Safari sheet. App links (instagram://, App Store) are ignored.
    private func openOutside(_ url: URL) {
        var target = url
        if url.host?.lowercased() == "l.instagram.com", // Instagram's click counter: go straight to the real address
           let real = URLComponents(url: url, resolvingAgainstBaseURL: false)?.queryItems?.first(where: { $0.name == "u" })?.value,
           let realURL = URL(string: real) {
            target = realURL
        }
        switch target.scheme?.lowercased() {
        case "http", "https": present(SFSafariViewController(url: target), animated: true)
        case "mailto", "tel": UIApplication.shared.open(target)
        default: break
        }
    }

    // MARK: - WKNavigationDelegate

    func webView(_ webView: WKWebView, decidePolicyFor action: WKNavigationAction, decisionHandler: @escaping (WKNavigationActionPolicy) -> Void) {
        guard let url = action.request.url, action.targetFrame?.isMainFrame ?? false,
              !["about", "blob", "data"].contains(url.scheme ?? "") else {
            decisionHandler(.allow) // parts of a page; new windows are handled in createWebViewWith
            return
        }
        if staysInApp(url) {
            decisionHandler(.allow)
        } else {
            decisionHandler(.cancel)
            openOutside(url)
        }
    }

    func webView(_ webView: WKWebView, didFinish navigation: WKNavigation!) {
        errorButton.isHidden = true
        webView.isHidden = false
        checkSignedIn { [weak self] in self?.loadedSignedIn = $0 }
    }

    func webView(_ webView: WKWebView, didFailProvisionalNavigation navigation: WKNavigation!, withError error: Error) {
        let code = (error as NSError).code
        if code == NSURLErrorCancelled || code == 102 { return } // replaced by another page, or opened in the Safari sheet
        showError()
    }

    /// "Too many requests" and server errors often come as an empty page: offer a retry instead.
    func webView(_ webView: WKWebView, decidePolicyFor response: WKNavigationResponse, decisionHandler: @escaping (WKNavigationResponsePolicy) -> Void) {
        let status = (response.response as? HTTPURLResponse)?.statusCode ?? 200
        guard response.isForMainFrame, status == 429 || status >= 500 else {
            decisionHandler(.allow)
            return
        }
        decisionHandler(.cancel)
        showError()
    }

    private func showError() {
        webView.isHidden = true
        errorButton.isHidden = false
    }

    func webViewWebContentProcessDidTerminate(_ webView: WKWebView) { reload() }

    // MARK: - WKUIDelegate

    func webView(_ webView: WKWebView, createWebViewWith configuration: WKWebViewConfiguration, for action: WKNavigationAction, windowFeatures: WKWindowFeatures) -> WKWebView? {
        if let url = action.request.url {
            if staysInApp(url) { webView.load(action.request) } else { openOutside(url) }
        }
        return nil
    }

    /// Voice messages and camera: iOS still asks you once for the app itself.
    func webView(_ webView: WKWebView, requestMediaCapturePermissionFor origin: WKSecurityOrigin, initiatedByFrame frame: WKFrameInfo, type: WKMediaCaptureType, decisionHandler: @escaping (WKPermissionDecision) -> Void) {
        decisionHandler(origin.host.hasSuffix("instagram.com") ? .grant : .deny)
    }

    func webView(_ webView: WKWebView, runJavaScriptAlertPanelWithMessage message: String, initiatedByFrame frame: WKFrameInfo, completionHandler: @escaping () -> Void) {
        let box = UIAlertController(title: nil, message: message, preferredStyle: .alert)
        box.addAction(UIAlertAction(title: "OK", style: .default) { _ in completionHandler() })
        present(box, animated: true)
    }

    func webView(_ webView: WKWebView, runJavaScriptConfirmPanelWithMessage message: String, initiatedByFrame frame: WKFrameInfo, completionHandler: @escaping (Bool) -> Void) {
        let box = UIAlertController(title: nil, message: message, preferredStyle: .alert)
        box.addAction(UIAlertAction(title: "Cancel", style: .cancel) { _ in completionHandler(false) })
        box.addAction(UIAlertAction(title: "OK", style: .default) { _ in completionHandler(true) })
        present(box, animated: true)
    }
}
