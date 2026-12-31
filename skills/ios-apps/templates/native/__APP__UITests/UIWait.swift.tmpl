import XCTest
// The home of this file is skill ios-apps in swlshiv/claude-settings: change it there, never in an app's copy.

/// The one bound of every wait in the UI tests. It only ends a hang: a wait returns as soon as what it waits
/// for is there, so a slow machine costs a passing test nothing.
/// It is nine tenths of the 600 s hang stop, so the test names what is missing before the stop ends the run.
enum UIWait {
    static let hang: TimeInterval = 540

    /// For a wait that no XCTest call makes: true as soon as `met` is true, false when it is not within `hang`.
    @MainActor
    static func until(_ met: () -> Bool) -> Bool {
        let end = Date(timeIntervalSinceNow: hang)  // time-pinned-ok: the one hang bound of the UI tests
        while Date() < end {  // time-pinned-ok: the one hang bound of the UI tests
            if met() { return true }
            RunLoop.current.run(until: Date(timeIntervalSinceNow: 0.1))  // time-pinned-ok: one step between looks
        }
        return met()
    }
}
