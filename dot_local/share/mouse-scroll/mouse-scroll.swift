// Reverses a wheel mouse's scroll direction and turns its notches into smooth,
// trackpad-like scrolling. Trackpads and Magic Mouse send continuous events,
// which pass through untouched. Needs the Accessibility permission.
//
// Built and run by ~/.local/bin/mouse-scroll. A rebuild loses the permission,
// so anything worth tuning is an argument, not a constant.
import AppKit
import Foundation

struct Options {
  var step = 40.0  // pixels per notch when turning slowly
  var accel = 6.0  // times further per notch at full speed
  var fast = 36.0  // notches per second that count as full speed
  var smooth = 80.0  // ms a slow notch takes to fade
  var glide = 325.0  // ms a fast spin takes to fade, about a trackpad's
  var plain: [String] = []  // apps that keep notches, besides games
}

func fail(_ message: String) -> Never {
  FileHandle.standardError.write(Data("mouse-scroll: \(message)\n".utf8))
  exit(1)
}

/// Whether an app counts events instead of adding up distance. Games do: one
/// smooth notch would skip through a whole hotbar.
func matchesPlain(_ names: [String?], category: String?, plain: [String]) -> Bool {
  if let category, category.contains("games") { return true }
  let names = names.compactMap { $0?.lowercased() }
  return plain.contains { item in names.contains { $0.hasPrefix(item.lowercased()) } }
}

/// The app in front, looked up once per process.
final class FrontApp {
  let plain: [String]
  var pid: pid_t = -1
  var answer = false

  init(plain: [String]) { self.plain = plain }

  func keepsNotches() -> Bool {
    guard let app = NSWorkspace.shared.frontmostApplication else { return false }
    if app.processIdentifier != pid {
      pid = app.processIdentifier
      let info = app.bundleURL.flatMap(Bundle.init(url:))?.infoDictionary
      answer = matchesPlain(
        [app.localizedName, app.bundleIdentifier, app.executableURL?.lastPathComponent],
        category: info?["LSApplicationCategoryType"] as? String, plain: plain)
    }
    return answer
  }
}

/// Notches go into `pending`, which drains into `moving`, which drains into
/// scrolled pixels. The first drain rounds off the start, the second is the
/// glide. Neither can overshoot, and `tau` can change midway without a jump back.
struct Glide {
  static let attack = 0.025
  var pending = 0.0
  var moving = 0.0
  var carry = 0.0  // fraction of a pixel not sent yet

  mutating func add(_ distance: Double) {
    if distance * (pending + moving) < 0 { self = Glide() }
    pending += distance
  }

  /// Whole pixels to scroll after `dt` seconds.
  mutating func advance(_ dt: Double, tau: Double) -> Int32 {
    let started = pending * (1 - exp(-dt / Glide.attack))
    pending -= started
    moving += started
    let moved = moving * (1 - exp(-dt / tau))
    moving -= moved
    carry += moved
    // Below this it only crawls a pixel at a time, so stop.
    if abs(pending) < 0.5 && abs(moving) / tau < 15 {
      let last = carry.rounded()
      self = Glide()
      return Int32(last)
    }
    let whole = carry.rounded(.towardZero)
    carry -= whole
    return Int32(whole)
  }

  var isDone: Bool { pending == 0 && moving == 0 }
}

/// How fast the wheel turns, from the time between notches.
struct Spin {
  var last = -Double.infinity
  var direction = 0.0
  var rate = 0.0  // notches per second, averaged

  mutating func notch(_ sign: Double, at now: Double) {
    let gap = now - last
    if sign != direction || gap > 0.25 {
      rate = 0
    } else {
      rate += (1 / max(gap, 0.008) - rate) * 0.4
    }
    last = now
    direction = sign
  }

  /// 0 for single notches, 1 at full speed.
  func level(_ fast: Double) -> Double {
    let slow = min(6, fast / 2)
    return min(max((rate - slow) / (fast - slow), 0), 1)
  }
}

final class Scroller {
  // Like a finger on a trackpad, then its momentum. Apps bounce at the edges
  // only when they see these phases.
  enum Phase { case idle, gesture, momentum }

  let options: Options
  let plainApp: () -> Bool
  let post: (CGEvent) -> Void
  let source = CGEventSource(stateID: .privateState)
  var vertical = Glide()
  var horizontal = Glide()
  var phase = Phase.idle
  var flags = CGEventFlags()
  var sinceNotch = 0.0
  var spin = Spin()
  var tau: Double

  init(options: Options, plainApp: @escaping () -> Bool, post: @escaping (CGEvent) -> Void) {
    self.options = options
    tau = options.smooth / 1000
    self.plainApp = plainApp
    self.post = post
  }

  var isIdle: Bool { phase == .idle && vertical.isDone && horizontal.isDone }

  /// Returns the event to deliver now, or nil when it will glide instead.
  func handle(_ event: CGEvent, at now: Double) -> CGEvent? {
    guard event.getIntegerValueField(.scrollWheelEventIsContinuous) == 0 else { return event }

    // Zoom shortcuts expect notches and shouldn't keep going after the wheel stops.
    if !event.flags.isDisjoint(with: [.maskCommand, .maskControl, .maskAlternate]) || plainApp() {
      stop()
      reverse(event)
      return event
    }

    var y = direction(event, .scrollWheelEventDeltaAxis1, .scrollWheelEventPointDeltaAxis1)
    var x = direction(event, .scrollWheelEventDeltaAxis2, .scrollWheelEventPointDeltaAxis2)
    guard x != 0 || y != 0 else { return event }
    flags = event.flags
    // Shift scrolls sideways. Drop the flag so apps don't swap the axes again.
    if flags.contains(.maskShift) {
      if x == 0 { swap(&x, &y) }
      flags.subtract([.maskShift, CGEventFlags(rawValue: 0x6)])  // left and right shift
    }
    spin.notch(y != 0 ? y : x * 2, at: now)  // x * 2 keeps the axes apart
    if phase == .momentum {
      // Turning back during a glide only stops it, like touching a trackpad.
      if y * vertical.moving < 0 || x * horizontal.moving < 0 {
        stop()
        return nil
      }
      send(0, 0, momentum: 3)
      phase = .idle
    }
    let level = spin.level(options.fast)
    let distance = options.step * (1 + (options.accel - 1) * level)
    tau = (options.smooth + (max(options.glide, options.smooth) - options.smooth) * level) / 1000
    vertical.add(y * distance)
    horizontal.add(x * distance)
    sinceNotch = 0
    return nil
  }

  func tick(_ dt: Double) {
    guard !isIdle else { return }
    sinceNotch += dt
    let y = vertical.advance(dt, tau: tau)
    let x = horizontal.advance(dt, tau: tau)

    if x != 0 || y != 0 {
      switch phase {
      case .idle:
        send(y, x, scroll: 1)
        phase = .gesture
      case .gesture where sinceNotch > 0.1:
        send(0, 0, scroll: 4)
        send(y, x, momentum: 1)
        phase = .momentum
      case .gesture: send(y, x, scroll: 2)
      case .momentum: send(y, x, momentum: 2)
      }
    }
    if vertical.isDone && horizontal.isDone { stop() }
  }

  func stop() {
    switch phase {
    case .idle: break
    case .gesture: send(0, 0, scroll: 4)
    case .momentum: send(0, 0, momentum: 3)
    }
    phase = .idle
    vertical = Glide()
    horizontal = Glide()
  }

  /// The reversed direction, -1, 0 or 1. Ignores how far macOS would scroll,
  /// as that already has its own acceleration.
  private func direction(_ event: CGEvent, _ line: CGEventField, _ point: CGEventField) -> Double {
    let lines = event.getIntegerValueField(line)
    return -Double((lines != 0 ? lines : event.getIntegerValueField(point)).signum())
  }

  private func reverse(_ event: CGEvent) {
    let axes: [(CGEventField, CGEventField, CGEventField)] = [
      (.scrollWheelEventDeltaAxis1, .scrollWheelEventFixedPtDeltaAxis1, .scrollWheelEventPointDeltaAxis1),
      (.scrollWheelEventDeltaAxis2, .scrollWheelEventFixedPtDeltaAxis2, .scrollWheelEventPointDeltaAxis2),
    ]
    for (line, fixed, point) in axes {
      // Read all three first: setting the line delta recomputes the others.
      let lines = event.getIntegerValueField(line)
      let fixedPoint = event.getDoubleValueField(fixed)
      let points = event.getIntegerValueField(point)
      event.setIntegerValueField(line, value: -lines)
      event.setDoubleValueField(fixed, value: -fixedPoint)
      event.setIntegerValueField(point, value: -points)
    }
  }

  private func send(_ y: Int32, _ x: Int32, scroll: Int64 = 0, momentum: Int64 = 0) {
    guard
      let event = CGEvent(
        scrollWheelEvent2Source: source, units: .pixel, wheelCount: 2, wheel1: y, wheel2: x, wheel3: 0)
    else { return }
    event.flags = flags
    event.setIntegerValueField(.scrollWheelEventIsContinuous, value: 1)
    event.setIntegerValueField(.scrollWheelEventScrollPhase, value: scroll)
    event.setIntegerValueField(.scrollWheelEventMomentumPhase, value: momentum)
    post(event)
  }
}

// Globals, because the C callback can't capture.
var scroller: Scroller!
var tap: CFMachPort?
var timer: DispatchSourceTimer?
var lastTick = 0.0

func startTimer() {
  guard timer == nil else { return }
  lastTick = ProcessInfo.processInfo.systemUptime
  let new = DispatchSource.makeTimerSource(flags: .strict, queue: .main)
  new.schedule(deadline: .now(), repeating: 1.0 / 120, leeway: .nanoseconds(0))
  new.setEventHandler {
    let now = ProcessInfo.processInfo.systemUptime
    scroller.tick(min(now - lastTick, 0.05))
    lastTick = now
    // No timer while the wheel is still, so idling costs nothing.
    if scroller.isIdle {
      timer?.cancel()
      timer = nil
    }
  }
  timer = new
  new.resume()
}

func run(_ options: Options) -> Never {
  if !AXIsProcessTrusted() {
    // Keep one line in the log however often launchd restarts us.
    ftruncate(STDOUT_FILENO, 0)
    print("mouse-scroll: waiting for permission")
    fflush(stdout)
    if #available(macOS 27.3, *) {
      // Apps can't ask any more, and a running process doesn't notice the
      // permission. Exit so launchd starts a new one that does.
      sleep(10)
      exit(0)
    }
    let prompt = kAXTrustedCheckOptionPrompt.takeUnretainedValue() as String
    _ = AXIsProcessTrustedWithOptions([prompt: true] as CFDictionary)
    while !AXIsProcessTrusted() { sleep(2) }
  }

  let front = FrontApp(plain: options.plain)
  scroller = Scroller(options: options, plainApp: front.keepsNotches) { $0.post(tap: .cgSessionEventTap) }
  tap = CGEvent.tapCreate(
    tap: .cgSessionEventTap, place: .headInsertEventTap, options: .defaultTap,
    eventsOfInterest: CGEventMask(1 << CGEventType.scrollWheel.rawValue),
    callback: { _, type, event, _ in
      if type == .tapDisabledByTimeout || type == .tapDisabledByUserInput {
        // launchd restarts us, and we wait for the permission again.
        if !AXIsProcessTrusted() { fail("lost the Accessibility permission") }
        if let tap { CGEvent.tapEnable(tap: tap, enable: true) }
        return Unmanaged.passUnretained(event)
      }
      guard let result = scroller.handle(event, at: ProcessInfo.processInfo.systemUptime) else {
        startTimer()
        return nil
      }
      return Unmanaged.passUnretained(result)
    }, userInfo: nil)
  guard let tap else { fail("could not create the event tap") }
  CFRunLoopAddSource(CFRunLoopGetMain(), CFMachPortCreateRunLoopSource(nil, tap, 0), .commonModes)
  print("mouse-scroll: running")
  fflush(stdout)
  CFRunLoopRun()
  exit(0)
}

/// Drives the scroller with made-up events. Posts nothing and needs no permission.
func selfTest() -> Never {
  var sent: [CGEvent] = []
  var failed = false
  func check(_ what: String, _ ok: Bool) {
    print("\(ok ? "ok  " : "FAIL") mouse-scroll: \(what)")
    if !ok { failed = true }
  }
  func wheel(_ y: Int32, _ x: Int32 = 0, flags: CGEventFlags = []) -> CGEvent {
    let event = CGEvent(
      scrollWheelEvent2Source: nil, units: .line, wheelCount: 2, wheel1: y, wheel2: x, wheel3: 0)!
    event.setIntegerValueField(.scrollWheelEventIsContinuous, value: 0)
    event.flags = flags
    return event
  }
  func ys() -> [Int64] { sent.map { $0.getIntegerValueField(.scrollWheelEventPointDeltaAxis1) } }
  func xs() -> [Int64] { sent.map { $0.getIntegerValueField(.scrollWheelEventPointDeltaAxis2) } }
  func phases(_ field: CGEventField) -> [Int64] {
    sent.map { $0.getIntegerValueField(field) }.filter { $0 != 0 }
  }
  func settle(_ s: Scroller) { for _ in 0..<600 where !s.isIdle { s.tick(1.0 / 120) } }
  func fresh() -> Scroller {
    sent = []
    return Scroller(options: Options(), plainApp: { false }) { sent.append($0) }
  }

  func total() -> Int64 { ys().reduce(0, +) }
  /// Turns the wheel `count` notches, `gap` frames apart.
  func turn(_ s: Scroller, _ count: Int, gap: Int) {
    for i in 0..<count {
      _ = s.handle(wheel(1), at: Double(i * gap) / 120)
      for _ in 0..<gap { s.tick(1.0 / 120) }
    }
  }

  var s = fresh()
  let trackpad = CGEvent(
    scrollWheelEvent2Source: nil, units: .pixel, wheelCount: 1, wheel1: 7, wheel2: 0, wheel3: 0)!
  trackpad.setIntegerValueField(.scrollWheelEventIsContinuous, value: 1)
  let passed = s.handle(trackpad, at: 0)
  check(
    "trackpad events pass through unchanged",
    passed?.getIntegerValueField(.scrollWheelEventPointDeltaAxis1) == 7 && s.isIdle)

  check("a wheel notch is held back", s.handle(wheel(1), at: 0) == nil)
  settle(s)
  check("a notch scrolls its full distance in reverse", abs(total() + 40) <= 2)
  check("the distance is spread over frames", ys().filter { $0 != 0 }.count > 10)
  check("the glide never turns back", ys().allSatisfy { $0 <= 0 })
  check("the glide ends", s.isIdle)
  let scroll = phases(.scrollWheelEventScrollPhase)
  let momentum = phases(.scrollWheelEventMomentumPhase)
  check("gesture phases begin and end once",
    scroll.first == 1 && scroll.last == 4 && scroll.dropFirst().dropLast().allSatisfy { $0 == 2 })
  check("momentum phases begin and end once",
    momentum.first == 1 && momentum.last == 3 && momentum.dropFirst().dropLast().allSatisfy { $0 == 2 })
  check("sent events are continuous, so the tap ignores them",
    sent.allSatisfy { $0.getIntegerValueField(.scrollWheelEventIsContinuous) == 1 })

  let slowFrames = sent.count
  s = fresh()
  turn(s, 5, gap: 36)
  settle(s)
  check("slow notches aren't accelerated", abs(total() + 200) <= 10)

  s = fresh()
  turn(s, 10, gap: 3)
  let spun = total()
  sent = []
  settle(s)
  check("a fast spin goes much further", spun + total() < -1000)
  check("a fast spin glides on", total() < -300 && sent.count > slowFrames * 2)
  let steps = ys().map { abs($0) }.filter { $0 != 0 }
  check("the glide only slows down", zip(steps, steps.dropFirst()).allSatisfy { $1 <= $0 + 1 })

  s = fresh()
  turn(s, 10, gap: 3)
  for _ in 0..<20 { s.tick(1.0 / 120) }
  sent = []
  _ = s.handle(wheel(-1), at: 0.45)
  check("turning back stops a glide", s.isIdle && total() == 0 && sent.count == 1)

  s = fresh()
  _ = s.handle(wheel(1), at: 0)
  for _ in 0..<5 { s.tick(1.0 / 120) }
  sent = []
  _ = s.handle(wheel(-1), at: 0.05)
  settle(s)
  check("turning back changes direction at once", ys().allSatisfy { $0 >= 0 } && abs(total() - 40) <= 2)

  s = fresh()
  _ = s.handle(wheel(1, flags: .maskShift), at: 0)
  settle(s)
  check("shift scrolls sideways",
    abs(xs().reduce(0, +) + 40) <= 2 && ys().allSatisfy { $0 == 0 }
      && sent.allSatisfy { !$0.flags.contains(.maskShift) })

  s = fresh()
  let zoom = wheel(3, flags: .maskCommand)
  let points = zoom.getIntegerValueField(.scrollWheelEventPointDeltaAxis1)
  let zoomed = s.handle(zoom, at: 0)
  check("command keeps notches and only reverses them",
    zoomed?.getIntegerValueField(.scrollWheelEventDeltaAxis1) == -3
      && zoomed?.getIntegerValueField(.scrollWheelEventPointDeltaAxis1) == -points && s.isIdle)

  sent = []
  s = Scroller(options: Options(), plainApp: { true }) { sent.append($0) }
  let hotbar = s.handle(wheel(1), at: 0)
  check("games get one reversed notch",
    hotbar?.getIntegerValueField(.scrollWheelEventDeltaAxis1) == -1
      && hotbar?.getIntegerValueField(.scrollWheelEventIsContinuous) == 0 && s.isIdle && sent.isEmpty)
  let plain = ["java", "minecraft"]
  check("games are found by name or category",
    matchesPlain(["java", nil, "java"], category: nil, plain: plain)
      && matchesPlain(["Minecraft 1.21", nil, nil], category: nil, plain: plain)
      && matchesPlain(["Some Game"], category: "public.app-category.puzzle-games", plain: []))
  check("other apps stay smooth",
    !matchesPlain(["IntelliJ IDEA", "com.jetbrains.intellij", "idea"],
      category: "public.app-category.developer-tools", plain: plain))
  exit(failed ? 1 : 0)
}

var options = Options()
var arguments = CommandLine.arguments.dropFirst()
// Opening the app in Finder passes no arguments. A second copy would reverse
// zoom scrolling twice, so only the LaunchAgent's copy runs.
if arguments.isEmpty { fail("started by launchd; run `mouse-scroll install`") }
while let name = arguments.popFirst() {
  switch name {
  case "--self-test": selfTest()
  case "--step", "--accel", "--fast", "--smooth", "--glide":
    guard let value = arguments.popFirst().flatMap(Double.init), value.isFinite, value > 0 else {
      fail("\(name) needs a number above 0")
    }
    switch name {
    case "--step": options.step = value
    case "--accel": options.accel = value
    case "--fast": options.fast = value
    case "--smooth": options.smooth = value
    default: options.glide = value
    }
  case "--plain":
    guard let value = arguments.popFirst() else { fail("--plain needs app names") }
    options.plain = value.split(separator: ",").map(String.init)
  default: fail("unknown argument \(name)")
  }
}
run(options)
