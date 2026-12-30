import UIKit
import WebKit

/// Two pages, Friends and Messages, plus a More button for the few other things you need.
final class TabsController: UITabBarController, UITabBarControllerDelegate {
    private let friends = PageController(path: "/?variant=following", pullToRefresh: true)
    private let messages = PageController(path: "/direct/inbox/", pullToRefresh: false)
    private let more = UIViewController()

    private static weak var current: TabsController?
    private static var waiting: URL? // arrived before the tabs existed

    override func viewDidLoad() {
        super.viewDidLoad()
        delegate = self
        friends.tabBarItem = UITabBarItem(title: "Friends", image: UIImage(systemName: "person.2"), selectedImage: UIImage(systemName: "person.2.fill"))
        messages.tabBarItem = UITabBarItem(title: "Messages", image: UIImage(systemName: "bubble.left.and.bubble.right"), selectedImage: UIImage(systemName: "bubble.left.and.bubble.right.fill"))
        more.tabBarItem = UITabBarItem(title: "More", image: UIImage(systemName: "ellipsis"), selectedImage: nil)
        viewControllers = [friends, messages, more]

        // A solid bar: the pages end above it instead of sliding underneath.
        let look = UITabBarAppearance()
        look.configureWithOpaqueBackground()
        tabBar.standardAppearance = look
        tabBar.scrollEdgeAppearance = look
        tabBar.tintColor = UIColor { traits in
            traits.userInterfaceStyle == .dark ? UIColor(red: 0.50, green: 0.82, blue: 0.76, alpha: 1) : UIColor(red: 0.11, green: 0.48, blue: 0.46, alpha: 1)
        }

        Self.current = self
        if let url = Self.waiting { Self.waiting = nil; show(url) }
    }

    func tabBarController(_ tabBarController: UITabBarController, shouldSelect viewController: UIViewController) -> Bool {
        if viewController === more {
            showMore()
            return false
        }
        // Tapping the tab you are already on takes you back to its first page.
        if viewController === selectedViewController { (viewController as? PageController)?.goHome() }
        return true
    }

    /// friendsonly://messages and friendsonly://friends, for the Shortcuts automation.
    static func open(_ url: URL) {
        if let current { current.show(url) } else { waiting = url }
    }

    private func show(_ url: URL) {
        switch url.host {
        case "messages": selectedViewController = messages
        case "friends": selectedViewController = friends
        default: break
        }
    }

    private func showMore() {
        let menu = UIAlertController(title: nil, message: nil, preferredStyle: .actionSheet)
        let page = selectedViewController as? PageController
        menu.addAction(UIAlertAction(title: "Notifications", style: .default) { _ in page?.load("/notifications/") })
        menu.addAction(UIAlertAction(title: "Instagram settings", style: .default) { _ in page?.load("/accounts/edit/") })
        menu.addAction(UIAlertAction(title: "Reload", style: .default) { _ in page?.reload() })
        menu.addAction(UIAlertAction(title: "Sign out on this iPhone", style: .destructive) { [weak self] _ in self?.confirmSignOut() })
        menu.addAction(UIAlertAction(title: "Cancel", style: .cancel))
        present(menu, animated: true)
    }

    private func confirmSignOut() {
        let ask = UIAlertController(title: "Sign out?", message: "This clears the Instagram login saved in this app.", preferredStyle: .alert)
        ask.addAction(UIAlertAction(title: "Cancel", style: .cancel))
        ask.addAction(UIAlertAction(title: "Sign out", style: .destructive) { [weak self] _ in
            WKWebsiteDataStore.default().removeData(ofTypes: WKWebsiteDataStore.allWebsiteDataTypes(), modifiedSince: .distantPast) {
                self?.friends.goHome()
                self?.messages.goHome()
            }
        })
        present(ask, animated: true)
    }
}
