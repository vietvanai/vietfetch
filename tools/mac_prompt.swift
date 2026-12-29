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
    let matches = NSWorkspace.shared.runningApplications.filter {
        $0.executableURL?.resolvingSymlinksInPath().path == binary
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
let image = URL(fileURLWithPath: CommandLine.arguments[2])
let request = VNRecognizeTextRequest()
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
} else if action == "allow" {
    let options = words.indices.filter { ["allow","grant","add"].contains(labels[$0]) }
    print("Prompt labels:", labels.filter { $0.contains("download") || $0.contains("allow") })
    guard options.count == 1, labels.contains(where: { $0.contains("download") }) else { exit(4) }
    let box = words[options[0]].boundingBox
    let point = CGPoint(x:box.midX*screen.width, y:(1-box.midY)*screen.height)
    for event in [CGEventType.mouseMoved, .leftMouseDown, .leftMouseUp] {
        CGEvent(mouseEventSource:nil,mouseType:event,mouseCursorPosition:point,mouseButton:.left)?.post(tap:.cghidEventTap)
        usleep(100000)
    }
}
