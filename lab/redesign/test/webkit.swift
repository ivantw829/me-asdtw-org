// 用系統內建的 WebKit（和 Safari 同一套引擎）在背景開頁面、執行檢查並拍照。由 webkit.cjs 編譯與呼叫，只能在 macOS 上跑。
import AppKit
import WebKit

struct Job: Codable { var url: String; var w: Double; var h: Double; var dark: Bool?; var initJS: String?; var js: String?; var out: String?; var scroll: Double? }

@MainActor final class Tab: NSObject, WKNavigationDelegate {
  let view: WKWebView, win: NSWindow
  var cont: CheckedContinuation<Void, Error>?
  override init() {
    let c = WKWebViewConfiguration(); c.websiteDataStore = .nonPersistent()
    view = WKWebView(frame: NSRect(x: 0, y: 0, width: 1366, height: 800), configuration: c)
    win = NSWindow(contentRect: view.frame, styleMask: [.borderless], backing: .buffered, defer: false)
    win.contentView = view
    super.init(); view.navigationDelegate = self
  }
  func webView(_ w: WKWebView, didFinish n: WKNavigation!) { cont?.resume(); cont = nil }
  func webView(_ w: WKWebView, didFail n: WKNavigation!, withError e: Error) { cont?.resume(throwing: e); cont = nil }
  func webView(_ w: WKWebView, didFailProvisionalNavigation n: WKNavigation!, withError e: Error) { cont?.resume(throwing: e); cont = nil }
  func run(_ j: Job) async throws -> String {
    win.setContentSize(NSSize(width: j.w, height: j.h)); view.setFrameSize(NSSize(width: j.w, height: j.h))
    view.appearance = NSAppearance(named: j.dark == true ? .darkAqua : .aqua)
    let uc = view.configuration.userContentController; uc.removeAllUserScripts()
    if let s = j.initJS { uc.addUserScript(WKUserScript(source: s, injectionTime: .atDocumentStart, forMainFrameOnly: true)) }
    try await withCheckedThrowingContinuation { (c: CheckedContinuation<Void, Error>) in cont = c; view.load(URLRequest(url: URL(string: j.url)!, cachePolicy: .useProtocolCachePolicy)) }
    _ = try await view.callAsyncJavaScript("await document.fonts.ready; if (y) scrollTo(0, y); await new Promise(r => setTimeout(r, 60)); return 1", arguments: ["y": j.scroll ?? 0], in: nil, contentWorld: .page)
    var res = ""
    if let s = j.js, let r = try await view.callAsyncJavaScript(s, arguments: [:], in: nil, contentWorld: .page) as? String { res = r }
    if let o = j.out {
      let img = try await view.takeSnapshot(configuration: WKSnapshotConfiguration())
      let rep = NSBitmapImageRep(data: img.tiffRepresentation!)!
      try rep.representation(using: .png, properties: [:])!.write(to: URL(fileURLWithPath: o))
    }
    return res
  }
}

let app = NSApplication.shared; app.setActivationPolicy(.prohibited)
let jobs = try! JSONDecoder().decode([Job].self, from: Data(contentsOf: URL(fileURLWithPath: CommandLine.arguments[1])))
let N = CommandLine.arguments.count > 2 ? Int(CommandLine.arguments[2])! : 4
Task { @MainActor in
  var next = 0
  await withTaskGroup(of: Void.self) { g in
    for _ in 0..<min(N, jobs.count) { g.addTask { @MainActor in
      let t = Tab()
      while next < jobs.count { let i = next; next += 1; let j = jobs[i]
        do { let r = try await t.run(j); if !r.isEmpty { print("\(j.url.components(separatedBy: "/lab/redesign/").last!) @\(Int(j.w))\(j.dark == true ? " 夜間" : "")｜\(r)") } } catch { print("失敗 \(j.url)：\(error.localizedDescription)") }
      }
    } }
  }
  exit(0)
}
app.run()
