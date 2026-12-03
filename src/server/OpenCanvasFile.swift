import AppKit
import ApplicationServices

let args = CommandLine.arguments
guard args.count == 3, let id = Int(args[1]) else { exit(1) }
guard let url = URL(string: "https://babson.instructure.com" + args[2]) else { exit(2) }
func attr(_ element: AXUIElement, _ name: String) -> CFTypeRef? {
    var value: CFTypeRef?
    AXUIElementCopyAttributeValue(element, name as CFString, &value)
    return value
}
func pressDownload(_ element: AXUIElement, _ depth: Int = 0) -> Bool {
    guard depth < 45 else { return false }
    if attr(element, "AXRole") as? String == "AXLink",
       (attr(element, "AXTitle") as? String ?? "").hasPrefix("Download "),
       let raw = attr(element, "AXURL") as? URL,
       raw.host == url.host, raw.scheme == "https",
       raw.path == url.path + "/download" || raw.path == "/files/" + url.lastPathComponent + "/download" {
        guard AXUIElementSetAttributeValue(element, kAXFocusedAttribute as CFString, kCFBooleanTrue) == .success,
              attr(element,kAXFocusedAttribute as String) as? Bool == true else { return false }
        var pid: pid_t = 0
        AXUIElementGetPid(element,&pid)
        for down in [true,false] {
            CGEvent(keyboardEventSource:nil,virtualKey:36,keyDown:down)?.postToPid(pid)
        }
        return true
    }
    return (attr(element, "AXChildren") as? [AXUIElement] ?? []).contains { pressDownload($0, depth + 1) }
}
RunLoop.current.run(until: Date().addingTimeInterval(1.5))
for _ in 0..<8 {
    if let app = NSRunningApplication.runningApplications(withBundleIdentifier:"com.google.Chrome").first(where: { $0.isActive }) {
        let root = AXUIElementCreateApplication(app.processIdentifier)
        AXUIElementSetAttributeValue(root, "AXEnhancedUserInterface" as CFString, kCFBooleanTrue)
        if pressDownload(root) { exit(0) }
    }
    RunLoop.current.run(until: Date().addingTimeInterval(0.4))
}
exit(3)
