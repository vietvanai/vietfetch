// For the isolated, English-language GitHub macOS test display only.
import Cocoa
import Vision
guard ProcessInfo.processInfo.environment["RUNNER_ENVIRONMENT"] == "github-hosted",
      CommandLine.arguments.count == 3 else { exit(2) }
let action = CommandLine.arguments[1]
if action == "quit" || action == "pid" {
    let binary = URL(fileURLWithPath: CommandLine.arguments[2]).resolvingSymlinksInPath().path
    guard binary.hasPrefix("/Applications/"),
          ["Microsoft Edge","Brave Browser","firefox"].contains((binary as NSString).lastPathComponent) else { exit(5) }
    func applications() -> [NSRunningApplication] {
        NSWorkspace.shared.runningApplications.filter {
            $0.executableURL?.resolvingSymlinksInPath().path == binary
        }
    }
    var matches = applications()
    let readyBy = Date().addingTimeInterval(8)
    while action == "pid" && matches.isEmpty && Date() < readyBy {
        RunLoop.current.run(until:Date().addingTimeInterval(0.2))
        matches = applications()
    }
    guard matches.count == 1, let app = matches.first else { exit(6) }
    print(app.processIdentifier)
    if action == "quit" {
        guard app.terminate() else { exit(7) }
        let deadline = Date().addingTimeInterval(30)
        while !app.isTerminated && Date() < deadline {
            RunLoop.current.run(until:Date().addingTimeInterval(0.1))
        }
        guard app.isTerminated else { exit(8) }
    }
    exit(0)
}
let screen = CGDisplayBounds(CGMainDisplayID())
// Only use AXPress on the expected control belonging to the active test browser.
func pressControl(_ point: CGPoint, roles: Set<String>, titles: Set<String> = []) -> Bool {
    guard AXIsProcessTrusted(), let front = NSWorkspace.shared.frontmostApplication else { return false }
    let system = AXUIElementCreateSystemWide()
    var control: AXUIElement?
    guard AXUIElementCopyElementAtPosition(system, Float(point.x),Float(point.y), &control) == .success,
          let node = control else { return false }
    var owner: pid_t = 0
    guard AXUIElementGetPid(node,&owner) == .success, owner == front.processIdentifier else {return false}
    func read(_ attribute: String) -> String {
        var value: CFTypeRef?
        AXUIElementCopyAttributeValue(node,attribute as CFString,&value)
        return value as? String ?? ""
    }
    let role = read(kAXRoleAttribute)
    guard roles.contains(role) else {return false}
    let title = read(kAXTitleAttribute).lowercased()
    if !titles.isEmpty && !titles.contains(title) {return false}
    let ok = AXUIElementPerformAction(node,kAXPressAction as CFString) == .success
    print("Native test control",role,"pressed",ok)
    return ok
}
if action == "install-edge" {
    // Disposable profile only. Use the built-in Extensions UI and macOS folder picker.
    let folder = URL(fileURLWithPath:CommandLine.arguments[2]).standardizedFileURL
    guard folder.lastPathComponent == "extension",
          FileManager.default.fileExists(atPath:folder.appendingPathComponent("manifest.json").path)
    else { exit(9) }
    func key(_ code: CGKeyCode, _ flags: CGEventFlags = []) {
        for down in [true,false] {
            let event = CGEvent(keyboardEventSource:nil,virtualKey:code,keyDown:down)
            event?.flags = flags
            event?.post(tap:.cghidEventTap)
            usleep(80000)
        }
    }
    func click(_ x: CGFloat, _ y: CGFloat) {
        for type in [CGEventType.mouseMoved,.leftMouseDown,.leftMouseUp] {
            let event = CGEvent(mouseEventSource:nil,mouseType:type,mouseCursorPosition:CGPoint(x:x,y:y),mouseButton:.left)
            event?.setIntegerValueField(.mouseEventClickState,value:1)
            event?.post(tap:.cghidEventTap)
            usleep(90000)
        }
    }
    func scan(_ name: String) throws -> [(String,CGRect)] {
        let shot = Process()
        let path = "screens/edge-"+name+".png"
        shot.executableURL = URL(fileURLWithPath:"/usr/sbin/screencapture")
        shot.arguments = ["-x",path]
        try shot.run()
        shot.waitUntilExit()
        let req = VNRecognizeTextRequest()
        req.usesCPUOnly = true
        req.recognitionLanguages = ["en-US"]
        req.minimumTextHeight = 0.006
        req.usesLanguageCorrection = false
        try VNImageRequestHandler(url:URL(fileURLWithPath:path), options:[:]).perform([req])
        return (req.results ?? []).map { obs in
            let box = obs.boundingBox
            return (obs.topCandidates(1).first?.string.lowercased() ?? "",
                    CGRect(x:box.minX*screen.width,y:(1-box.maxY)*screen.height,
                           width:box.width*screen.width,height:box.height*screen.height))
        }
    }
    #if arch(x86_64)
    // A frontmost process on Intel Tahoe may have no on-screen windows yet.
    let deadline = Date().addingTimeInterval(270)
    while Date() < deadline {
        let windows = CGWindowListCopyWindowInfo(.optionOnScreenOnly,kCGNullWindowID) as? [[String:Any]] ?? []
        if windows.contains(where: { entry in
            let owner = entry[kCGWindowOwnerName as String] as? String ?? ""
            let bounds = entry[kCGWindowBounds as String] as? [String:Double] ?? [:]
            return owner.contains("Edge") && (bounds["Width"] ?? 0)>480 && (bounds["Height"] ?? 0)>300
        }) {break}
        RunLoop.current.run(until: Date().addingTimeInterval(1))
    }
    #endif
    var opened = false
    var navigated = false
    var attempts = 0
    for i in 0..<24 {
        RunLoop.current.run(until:Date().addingTimeInterval(1))
        guard let edge = NSRunningApplication.runningApplications(withBundleIdentifier:"com.microsoft.edgemac").first else {continue}
        if !edge.isActive {
            _ = edge.activate(options:[.activateIgnoringOtherApps])
            continue
        }
        if !navigated {
            key(37,.maskCommand)
            NSPasteboard.general.clearContents()
            NSPasteboard.general.setString("edge://extensions/",forType:.string)
            key(9,.maskCommand)
            key(36)
            navigated = true
            continue
        }
        let texts = try scan("extensions")
        if let load = texts.first(where: {$0.0.contains("load unpacked")}) {
            click(load.1.midX,load.1.midY)
            opened = true
            break
        }
        guard texts.contains(where: {$0.0.contains("extensions")}) else {
            if i == 9 { navigated = false }
            continue
        }
        if let dev = texts.first(where: {$0.0.contains("developer mode")}) {
            let box = dev.1
            // Edge 159 places the switch at the right edge of the sidebar.
            let choices = [box.minX+218,box.midX,box.minX-26,box.maxX+30,box.minX+163,box.minX+192,box.minX+142]
            let x = choices[attempts % choices.count]
            attempts += 1
            print("Developer mode", box, "switch candidate", x)
            if x > 20 && x < screen.width-20 {
                if !pressControl(CGPoint(x:x,y:box.midY),roles:["AXCheckBox","AXSwitch"]) {
                    click(x,box.midY)
                }
            }
        } else if i == 7 {
            // Fit the sidebar on small displays.
            key(27,.maskCommand)
            key(27,.maskCommand)
        }
    }
    if !opened {
        _ = try scan("blocked")
        exit(10)
    }
    var pickerReady = false
    for _ in 0..<8 {
        sleep(2)
        let picker = try scan("choose-folder")
        if picker.contains(where: {["open","select","choose","select folder"].contains($0.0)}) {
            pickerReady = true
            break
        }
    }
    guard pickerReady else {exit(11)}
    key(5,[.maskCommand,.maskShift])
    sleep(2)
    NSPasteboard.general.clearContents()
    NSPasteboard.general.setString(folder.path, forType:.string)
    key(9,.maskCommand)
    sleep(2)
    key(36)
    sleep(2)
    key(36)
    sleep(2)
    _ = try scan("installed")
    exit(0)
}
let image = URL(fileURLWithPath: CommandLine.arguments[2])
let request = VNRecognizeTextRequest()
request.usesCPUOnly = true
request.recognitionLevel = .accurate
request.recognitionLanguages = ["en-US"]
try VNImageRequestHandler(url: image, options: [:]).perform([request])
let words = request.results ?? []
let labels = words.map { $0.topCandidates(1).first?.string.lowercased() ?? "" }
print("Front app:", NSWorkspace.shared.frontmostApplication?.localizedName ?? "", "AX:", AXIsProcessTrusted())
guard ["Microsoft Edge","Brave Browser","Firefox","Brave"].contains(NSWorkspace.shared.frontmostApplication?.localizedName ?? ""),
      labels.contains(where: { $0.contains("vietfetch") }) else { exit(3) }
if action == "toggle" {
    // The isolated test page has focused the production checkbox.
    for down in [true,false] {
        CGEvent(keyboardEventSource:nil,virtualKey:49,keyDown:down)?.post(tap:.cghidEventTap)
        usleep(70000)
    }
} else if action.hasPrefix("click-switch-") {
    let coords = action.split(separator:"-")
    guard coords.count == 4, let x = Int(coords[2]), let y = Int(coords[3]),
          !labels.contains("allow"), !labels.contains("grant") else { exit(12) }
    let point = CGPoint(x:CGFloat(x),y:CGFloat(y))
    guard screen.contains(point) else { exit(13) }
    if pressControl(point,roles:["AXCheckBox","AXSwitch"]) {exit(0)}
    for type in [CGEventType.mouseMoved, .leftMouseDown, .leftMouseUp] {
        let event = CGEvent(mouseEventSource:nil, mouseType:type, mouseCursorPosition:point, mouseButton:.left)
        event?.setIntegerValueField(.mouseEventClickState,value:1)
        event?.post(tap:.cghidEventTap)
        usleep(120000)
    }
} else if action == "allow" {
    let options = words.indices.filter { ["allow","grant","add"].contains(labels[$0]) }
    print("Prompt labels:", labels.filter { $0.contains("download") || $0.contains("allow") })
    guard options.count == 1, labels.contains(where: { $0.contains("download") }) else { exit(4) }
    let box = words[options[0]].boundingBox
    let point = CGPoint(x:box.midX*screen.width, y:(1-box.midY)*screen.height)
    if pressControl(point,roles:["AXButton"],titles:["allow","grant","add"]) {exit(0)}
    for event in [CGEventType.mouseMoved, .leftMouseDown, .leftMouseUp] {
        let click = CGEvent(mouseEventSource:nil,mouseType:event,mouseCursorPosition:point,mouseButton:.left)
        click?.setIntegerValueField(.mouseEventClickState,value:1)
        click?.post(tap:.cghidEventTap)
        usleep(100000)
    }
}
