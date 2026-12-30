import SwiftUI
import UIKit

@main
struct FriendsOnlyApp: App {
    var body: some Scene {
        WindowGroup {
            Tabs()
                .ignoresSafeArea()
                .onOpenURL { TabsController.open($0) }
                .task { Filter.update() }
        }
    }
}

private struct Tabs: UIViewControllerRepresentable {
    func makeUIViewController(context: Context) -> TabsController { TabsController() }
    func updateUIViewController(_ controller: TabsController, context: Context) {}
}
