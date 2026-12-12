import Foundation

/// Version and build number of this app (the build number is the GitHub Actions run number),
/// shown in the app and sent to the server so its log says which build each device runs.
enum AppInfo {
    static var version: String { Bundle.main.object(forInfoDictionaryKey: "CFBundleShortVersionString") as? String ?? "?" }
    static var build: String { Bundle.main.object(forInfoDictionaryKey: "CFBundleVersion") as? String ?? "?" }
    static var display: String { "\(version) (\(build))" }

    static var clientHeader: String {
        let os = ProcessInfo.processInfo.operatingSystemVersion
        return "ios \(display) iOS \(os.majorVersion).\(os.minorVersion).\(os.patchVersion)"
    }
}
