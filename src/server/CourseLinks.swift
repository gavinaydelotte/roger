import AppKit
import ApplicationServices

func attr(_ e: AXUIElement, _ k: String) -> CFTypeRef? {
    var v: CFTypeRef?
    AXUIElementCopyAttributeValue(e, k as CFString, &v)
    return v
}
let expected = CommandLine.arguments[1]
var links = [[String:String]](), lines = [String](), seen = Set<String>(), matched = false
func walk(_ e: AXUIElement, _ active: Bool = false, _ depth: Int = 0) {
    guard depth < 50, links.count < 1800, lines.count < 5000 else {return}
    let role = attr(e,"AXRole") as? String ?? ""
    var inside = active
    if role == "AXWebArea" {
        guard let url = attr(e,"AXURL") as? URL, url.host == "babson.instructure.com", url.scheme == "https", url.path == expected else {return}
        inside = true; matched = true
    }
    if inside && role == "AXLink", let url = attr(e,"AXURL") as? URL, url.host == "babson.instructure.com", let name = attr(e,"AXTitle") as? String, !name.isEmpty, seen.insert(url.path+"|"+name).inserted {
        links.append(["path":url.path,"name":name])
    }
    if inside && (role == "AXStaticText" || role == "AXHeading"), let text = (attr(e,"AXValue") as? String ?? attr(e,"AXTitle") as? String), !text.isEmpty {lines.append(String(text.prefix(4000)))}
    for c in attr(e,"AXChildren") as? [AXUIElement] ?? [] {walk(c,inside,depth+1)}
}
let apps = NSRunningApplication.runningApplications(withBundleIdentifier:"com.google.Chrome")
for _ in 0..<12 {
    for app in apps.reversed() {
        let root = AXUIElementCreateApplication(app.processIdentifier)
        AXUIElementSetAttributeValue(root,"AXEnhancedUserInterface" as CFString,kCFBooleanTrue)
        walk(root)
        if matched && !links.isEmpty {break}
    }
    if matched && !links.isEmpty {break}
    if let primary = apps.last { primary.activate(options:[.activateAllWindows]) }
    links=[]; lines=[]; seen=[]; matched=false
    RunLoop.current.run(until:Date().addingTimeInterval(0.4))
}
guard matched else {exit(2)}
let data = try JSONSerialization.data(withJSONObject:["links":links,"lines":lines])
FileHandle.standardOutput.write(data)
