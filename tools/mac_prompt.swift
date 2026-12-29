// For the isolated, English-language GitHub macOS test display only.
import Cocoa
import Vision
guard ProcessInfo.processInfo.environment["RUNNER_ENVIRONMENT"] == "github-hosted",
      CommandLine.arguments.count == 3 else { exit(2) }
let action = CommandLine.arguments[1]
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
