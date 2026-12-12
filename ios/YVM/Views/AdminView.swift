import SwiftUI
import WebKit

/// Admin inside the app: sign in once natively, then the web admin pages run in a web view
/// with the token already in place (no jump to Safari). The token lives in memory only.
struct AdminSheet: View {
    @EnvironmentObject private var session: Session
    @Environment(\.dismiss) private var dismiss
    @State private var password = ""
    @State private var busy = false
    @State private var error: String?

    var body: some View {
        if let token = session.adminToken, let url = adminURL {
            AdminWebView(url: url, token: token) { message in
                if message == "signedOut" { session.adminToken = nil }
                dismiss()
            }
            .ignoresSafeArea(edges: .bottom)
            .background(Theme.background.ignoresSafeArea())
        } else {
            login
        }
    }

    private var adminURL: URL? {
        session.serverURL.flatMap { URL(string: $0.absoluteString + "/admin?embed=1") }
    }

    private var login: some View {
        NavigationView {
            VStack(alignment: .leading, spacing: 16) {
                Label(L("common.admin"), systemImage: "checkmark.shield").font(.title2.bold())
                Text(L("adminLogin.hint")).font(.subheadline).foregroundColor(Theme.muted)
                SecureField(L("adminLogin.password"), text: $password)
                    .textContentType(.password)
                    .accessibilityIdentifier("admin.password")
                    .onChange(of: password) { value in
                        // Known length: show that many dots and sign in on the last character.
                        guard let length = session.adminPasswordLength else { return }
                        if value.count > length { password = String(value.prefix(length)) }
                        if password.count == length && !busy { Task { await signIn() } }
                    }
                    .submitLabel(.go)
                    .onSubmit { Task { await signIn() } }
                    .padding(14)
                    .background(Theme.surface)
                    .cornerRadius(12)
                    .overlay(RoundedRectangle(cornerRadius: 12).stroke(Color(white: 0.25)))
                if let length = session.adminPasswordLength, length > 0 {
                    HStack(spacing: 8) {
                        ForEach(0..<length, id: \.self) { i in
                            Circle()
                                .strokeBorder(Color(white: 0.67), lineWidth: 2)
                                .background(Circle().fill(i < password.count ? Color.white : Color.clear))
                                .frame(width: 12, height: 12)
                        }
                    }
                    .frame(maxWidth: .infinity)
                    .accessibilityElement(children: .ignore)
                    .accessibilityLabel(L("pin.entered", ["n": password.count]))
                }
                if let error {
                    Text(error).font(.footnote.weight(.semibold)).foregroundColor(Theme.accent)
                }
                Button {
                    Task { await signIn() }
                } label: {
                    HStack {
                        Spacer()
                        if busy { ProgressView().tint(.white) } else { Text(L("adminLogin.open")).bold() }
                        Spacer()
                    }
                    .padding(.vertical, 14)
                    .background(Theme.accent)
                    .foregroundColor(.white)
                    .cornerRadius(12)
                }
                .disabled(busy || password.isEmpty)
                Spacer()
            }
            .padding(24)
            .background(Theme.background.ignoresSafeArea())
            .toolbar {
                ToolbarItem(placement: .cancellationAction) {
                    Button(L("common.close")) { dismiss() }
                }
            }
        }
        .navigationViewStyle(.stack)
    }

    private func signIn() async {
        guard !password.isEmpty else { return }
        busy = true
        error = nil
        do {
            try await session.adminSignIn(password: password)
            password = ""
        } catch {
            self.error = (error as? LocalizedError)?.errorDescription ?? error.localizedDescription
            password = ""
        }
        busy = false
    }
}

/// WKWebView showing /admin. The token is put into sessionStorage before the page's own scripts run,
/// and the page talks back through window.webkit.messageHandlers.yvm ("close", "signedOut").
struct AdminWebView: UIViewRepresentable {
    let url: URL
    let token: String
    let onMessage: (String) -> Void

    func makeCoordinator() -> Coordinator { Coordinator(onMessage: onMessage) }

    func makeUIView(context: Context) -> WKWebView {
        let config = WKWebViewConfiguration()
        config.allowsInlineMediaPlayback = true
        let controller = WKUserContentController()
        let tokenJSON = (try? String(data: JSONEncoder().encode(token), encoding: .utf8)) ?? "\"\""
        let langJSON = (try? String(data: JSONEncoder().encode(L10n.lang), encoding: .utf8)) ?? "\"vi\""
        let script = """
        try {
          sessionStorage.setItem('yvm.adminToken', \(tokenJSON));
          sessionStorage.setItem('yvm.embed', '1');
          if (!localStorage.getItem('yvm.lang')) localStorage.setItem('yvm.lang', \(langJSON));
        } catch (e) {}
        """
        controller.addUserScript(WKUserScript(source: script, injectionTime: .atDocumentStart, forMainFrameOnly: true))
        controller.add(WeakScriptHandler(context.coordinator), name: "yvm")
        config.userContentController = controller

        let view = WKWebView(frame: .zero, configuration: config)
        view.isOpaque = false
        view.backgroundColor = UIColor(Theme.background)
        view.scrollView.backgroundColor = UIColor(Theme.background)
        view.allowsBackForwardNavigationGestures = true
        view.load(URLRequest(url: url))
        return view
    }

    func updateUIView(_ view: WKWebView, context: Context) {}

    static func dismantleUIView(_ view: WKWebView, coordinator: Coordinator) {
        view.configuration.userContentController.removeScriptMessageHandler(forName: "yvm")
    }

    final class Coordinator: NSObject, WKScriptMessageHandler {
        let onMessage: (String) -> Void
        init(onMessage: @escaping (String) -> Void) { self.onMessage = onMessage }

        func userContentController(_ controller: WKUserContentController, didReceive message: WKScriptMessage) {
            if let text = message.body as? String { onMessage(text) }
        }
    }
}

/// WKUserContentController keeps its handlers strongly: this breaks the cycle with the coordinator.
final class WeakScriptHandler: NSObject, WKScriptMessageHandler {
    weak var target: WKScriptMessageHandler?
    init(_ target: WKScriptMessageHandler) { self.target = target }

    func userContentController(_ controller: WKUserContentController, didReceive message: WKScriptMessage) {
        target?.userContentController(controller, didReceive: message)
    }
}
