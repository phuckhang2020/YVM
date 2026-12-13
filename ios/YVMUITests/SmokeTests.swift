import XCTest

/// Runs the real app against a throwaway server started by CI (see ios/ci/seed_server.py):
/// server setup, PIN dots, switching profile, watching until the daily limit stops the video.
/// A crash anywhere on the way fails the test (CI then uploads the crash report).
final class SmokeTests: XCTestCase {
    override func setUp() {
        continueAfterFailure = false
    }

    private func shot(_ app: XCUIApplication, _ name: String) {
        let attachment = XCTAttachment(screenshot: app.screenshot())
        attachment.name = name
        attachment.lifetime = .keepAlways
        add(attachment)
    }

    /// Prints what is on screen, so a failure on CI can be read in the job log (CI prints these blocks).
    private func dump(_ app: XCUIApplication, _ label: String) {
        print("YVM-DEBUG-BEGIN \(label)\n\(app.debugDescription)\nYVM-DEBUG-END")
    }

    /// Prints the buttons on screen with their frames (shorter than a full dump).
    private func buttons(_ app: XCUIApplication, _ label: String) {
        let lines = app.buttons.allElementsBoundByIndex.prefix(40).map { b in
            "\(b.identifier) | \(b.label) | \(b.frame) | hittable=\(b.isHittable)"
        }
        print("YVM-DEBUG-BEGIN \(label) window=\(app.windows.firstMatch.frame)\n\(lines.joined(separator: "\n"))\nYVM-DEBUG-END")
    }

    func testSetupPinAndWatchTimeLimit() throws {
        let app = XCUIApplication()
        app.launch()

        // 1. Server setup
        let home = app.textFields["server.home"]
        XCTAssertTrue(home.waitForExistence(timeout: 30), "server setup screen did not appear")
        shot(app, "1-setup")
        home.tap()
        // Return closes the keyboard: on the small iPhone SE screen it can cover the Save button,
        // and a tap there lands on a key instead (seen as "profile picker did not appear").
        home.typeText("http://127.0.0.1:8080\n")
        let save = app.buttons["server.save"]
        XCTAssertTrue(save.waitForExistence(timeout: 10))
        if !save.isHittable { app.swipeUp() }
        save.tap()

        // 2. Profile picker (the app crashed here on older devices)
        let parent = app.buttons["profile.Mẹ Test"]
        // The first connection of a fresh simulator sometimes times out: tap Save once more, as a person would.
        if !parent.waitForExistence(timeout: 20) && save.exists {
            dump(app, "save-failed-once")
            save.tap()
        }
        if !parent.waitForExistence(timeout: 30) { dump(app, "no-profile-picker") }
        XCTAssertTrue(parent.exists, "profile picker did not appear (crash after setup?)")
        sleep(3)
        XCTAssertEqual(app.state, .runningForeground, "app is not running after setup")
        shot(app, "2-profiles")

        // 3. PIN pad shows 6 dots and signs in on the 6th digit (no OK needed)
        parent.tap()
        let dots = app.otherElements["pin.dots"]
        XCTAssertTrue(dots.waitForExistence(timeout: 10))
        XCTAssertEqual(dots.value as? String, "0/6")
        shot(app, "3-pin")
        for d in ["1", "2", "3", "4", "5", "6"] { app.buttons["pin.\(d)"].tap() }
        let homeTab = app.tabBars.buttons.element(boundBy: 0)
        XCTAssertTrue(homeTab.waitForExistence(timeout: 20), "home did not appear after the PIN")
        shot(app, "4-home-parent")

        // 4. Switch to the child profile
        let menu = app.buttons["Hồ sơ Mẹ Test"]
        XCTAssertTrue(menu.waitForExistence(timeout: 10))
        menu.tap()
        app.buttons["Đổi hồ sơ"].tap()
        let child = app.buttons["profile.Bé Test"]
        XCTAssertTrue(child.waitForExistence(timeout: 20))
        child.tap()

        // 5. Watch until the 1-minute daily limit stops the video
        let video = app.buttons["video.Video thử nghiệm"].firstMatch
        XCTAssertTrue(video.waitForExistence(timeout: 20), "video not on the child's home")
        shot(app, "5-home-child")
        video.tap()
        sleep(10)
        shot(app, "6-watching")

        // 5b. Tapping the playing video shows the system play/pause button in its middle
        // (AVKit on iOS 16+). If the tap itself landed on that button and paused, play again.
        app.coordinate(withNormalizedOffset: CGVector(dx: 0.5, dy: 0.28)).tap()
        let playPause = app.buttons["Play/Pause"]
        XCTAssertTrue(playPause.waitForExistence(timeout: 5), "no play/pause button on the video after a tap")
        buttons(app, "player-tapped")
        shot(app, "6b-player-tapped")
        if playPause.label == "Play" { playPause.tap() }

        // 5c. Sideways: two panes, the video on the left, the list on the right; still playing.
        XCUIDevice.shared.orientation = .landscapeLeft
        sleep(2)
        let window = app.windows.firstMatch.frame
        // The list heading moves to the right pane, the title stays on the left.
        let heading = app.staticTexts.matching(NSPredicate(format: "label BEGINSWITH %@", "Cùng danh mục")).firstMatch
        let title = app.staticTexts["Video thử nghiệm"].firstMatch
        XCTAssertTrue(heading.waitForExistence(timeout: 5), "list heading missing sideways")
        print("YVM-DEBUG-BEGIN panes heading=\(heading.frame) title=\(title.frame)\nYVM-DEBUG-END")
        XCTAssertGreaterThan(heading.frame.minX, window.width * 0.5, "list is not in the right pane")
        XCTAssertLessThan(title.frame.minX, window.width * 0.5, "details are not in the left pane")
        buttons(app, "landscape")
        sleep(3)
        let screen = XCTAttachment(screenshot: XCUIScreen.main.screenshot())
        screen.name = "6c-landscape"
        screen.lifetime = .keepAlways
        add(screen)
        XCTAssertEqual(app.state, .runningForeground, "app is not running after turning sideways")
        XCUIDevice.shared.orientation = .portrait
        sleep(2)
        if playPause.exists && playPause.label == "Play" { playPause.tap() }
        let blocked = app.staticTexts["Hết giờ xem rồi"]
        XCTAssertTrue(blocked.waitForExistence(timeout: 150), "the watch-time limit did not stop the video")
        shot(app, "7-time-up")
    }
}
