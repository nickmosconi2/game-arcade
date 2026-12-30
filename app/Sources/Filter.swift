import Foundation

/// The filter script. The app carries a copy, and fetches a newer one from your own GitHub
/// repository when there is one, so a fix reaches the phone without installing the app again.
enum Filter {
    private static let saved = FileManager.default.urls(for: .cachesDirectory, in: .userDomainMask)[0]
        .appendingPathComponent("friends-only.user.js")

    static func current() -> String {
        let built = Bundle.main.url(forResource: "friends-only.user", withExtension: "js").flatMap { try? String(contentsOf: $0, encoding: .utf8) } ?? ""
        guard let newer = try? String(contentsOf: saved, encoding: .utf8), isNewer(newer, than: built) else { return built }
        return newer
    }

    /// Saves a newer script, if any. It is used the next time the app starts.
    static func update() {
        guard let address = Bundle.main.object(forInfoDictionaryKey: "FilterURL") as? String,
              address.hasPrefix("https://raw.githubusercontent.com/"), let url = URL(string: address) else { return }
        URLSession.shared.dataTask(with: URLRequest(url: url, cachePolicy: .reloadIgnoringLocalCacheData)) { data, response, _ in
            guard (response as? HTTPURLResponse)?.statusCode == 200, let data, let text = String(data: data, encoding: .utf8),
                  isNewer(text, than: current()) else { return }
            try? text.write(to: saved, atomically: true, encoding: .utf8)
        }.resume()
    }

    private static func isNewer(_ a: String, than b: String) -> Bool {
        guard let versionA = version(of: a) else { return false } // not our script
        guard let versionB = version(of: b) else { return true }
        return versionA.compare(versionB, options: .numeric) == .orderedDescending
    }

    private static func version(of script: String) -> String? {
        guard script.contains("// @name         Friends Only"),
              let line = script.split(separator: "\n").first(where: { $0.hasPrefix("// @version") }) else { return nil }
        return line.split(separator: " ").last.map(String.init)
    }
}
