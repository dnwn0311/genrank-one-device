// Draws each card in WebKit and saves it as a PNG of 48 colours. Started by render.py.
import WebKit
import ImageIO

let page = URL(fileURLWithPath: CommandLine.arguments[1])
let jobs = try! JSONSerialization.jsonObject(with: Data(contentsOf: URL(fileURLWithPath: CommandLine.arguments[2]))) as! [[String]]
let width = 1200, height = 630, colours = 48

func stop(_ text: String) -> Never {
  FileHandle.standardError.write((text + "\n").data(using: .utf8)!)
  exit(1)
}

func save(_ image: NSImage, to path: String) {
  var pixels = [UInt8](repeating: 0, count: width * height * 4)
  let rgb = CGColorSpace(name: CGColorSpace.sRGB)!
  let context = CGContext(data: &pixels, width: width, height: height, bitsPerComponent: 8, bytesPerRow: width * 4, space: rgb,
                          bitmapInfo: CGImageAlphaInfo.noneSkipLast.rawValue)!
  context.draw(image.cgImage(forProposedRect: nil, context: nil, hints: nil)!, in: CGRect(x: 0, y: 0, width: width, height: height))
  // A card has five flat colours and the soft edges between them, so the most common colours are enough.
  var counts = [Int: Int]()
  let keys = stride(from: 0, to: pixels.count, by: 4).map { Int(pixels[$0]) << 16 | Int(pixels[$0 + 1]) << 8 | Int(pixels[$0 + 2]) }
  for key in keys { counts[key, default: 0] += 1 }
  let palette = counts.sorted { ($0.value, $0.key) > ($1.value, $1.key) }.prefix(colours).map(\.key)
  func distance(_ a: Int, _ b: Int) -> Int {
    [16, 8, 0].reduce(0) { let d = (a >> $1 & 255) - (b >> $1 & 255); return $0 + d * d }
  }
  let nearest = counts.keys.reduce(into: [Int: UInt8]()) { table, key in
    table[key] = UInt8(palette.indices.min { distance(palette[$0], key) < distance(palette[$1], key) }!)
  }
  let table = palette.flatMap { [UInt8($0 >> 16 & 255), UInt8($0 >> 8 & 255), UInt8($0 & 255)] }
  let space = CGColorSpace(indexedBaseSpace: rgb, last: palette.count - 1, colorTable: table)!
  let indexed = CGImage(width: width, height: height, bitsPerComponent: 8, bitsPerPixel: 8, bytesPerRow: width, space: space,
                        bitmapInfo: CGBitmapInfo(rawValue: 0), provider: CGDataProvider(data: Data(keys.map { nearest[$0]! }) as CFData)!,
                        decode: nil, shouldInterpolate: false, intent: .defaultIntent)!
  let file = CGImageDestinationCreateWithURL(URL(fileURLWithPath: path) as CFURL, "public.png" as CFString, 1, nil)!
  CGImageDestinationAddImage(file, indexed, nil)
  guard CGImageDestinationFinalize(file) else { stop("저장하지 못했습니다: " + path) }
}

class Painter: NSObject, WKNavigationDelegate {
  let view = WKWebView(frame: NSRect(x: 0, y: 0, width: width, height: height))
  var left = jobs[...]
  var watchdog: Timer?

  func webView(_ view: WKWebView, didFinish navigation: WKNavigation!) { next() }
  func webView(_ view: WKWebView, didFailProvisionalNavigation navigation: WKNavigation!, withError error: Error) { stop(error.localizedDescription) }

  func next() {
    watchdog?.invalidate()
    watchdog = Timer.scheduledTimer(withTimeInterval: 20, repeats: false) { _ in stop("20초 동안 그림 한 장을 만들지 못했습니다.") }
    guard let job = left.popFirst() else { exit(0) }
    // An off-screen view gets no animation frames, so this waits with a timer.
    let script = "document.body.innerHTML = html; await document.fonts.ready; "
      + "await new Promise(done => setTimeout(done, 60)); return document.fonts.check('700 30px Card')"
    view.callAsyncJavaScript(script, arguments: ["html": job[0]], in: nil, in: .page) { result in
      guard case .success(let ready) = result, ready as? Bool == true else { stop("글꼴을 읽지 못했습니다.") }
      let setup = WKSnapshotConfiguration()
      setup.snapshotWidth = NSNumber(value: width)
      self.view.takeSnapshot(with: setup) { image, error in
        guard let image else { stop(error?.localizedDescription ?? "그림을 만들지 못했습니다.") }
        save(image, to: job[1])
        self.next()
      }
    }
  }
}

let app = NSApplication.shared
app.setActivationPolicy(.prohibited)
let painter = Painter()
painter.view.navigationDelegate = painter
painter.view.loadFileURL(page, allowingReadAccessTo: page.deletingLastPathComponent())
app.run()
