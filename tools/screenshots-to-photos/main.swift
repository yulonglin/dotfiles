// screenshots-to-photos — copy new screenshots and screen recordings into Apple Photos,
// so iCloud Photos backs them up and they show on the phone.
//
//   screenshots-to-photos                 import every file not yet imported, then exit
//   screenshots-to-photos --dry-run       list what would be imported
//   screenshots-to-photos --limit N       import at most N files this run
//   screenshots-to-photos --status        print Photos access and ledger counts
//   options: --dir PATH (default ~/Screenshots)  --album NAME (default "Mac Screenshots")
//
// Files stay where they are: the monthly cleanup job trashes them after its retention period.
// A ledger (~/.local/state/screenshots-to-photos/imported.tsv) records each imported file by
// name and size, so a rerun never imports a file twice. Files written in the last 20 seconds
// are left for a later pass, so a recording still being saved is not imported half-written.
//
// The binary embeds an Info.plist (bundle id com.user.screenshots-to-photos) so macOS can
// grant Photos access to it directly when launchd runs it. Built and scheduled by
// scripts/cleanup/setup_screenshots_to_photos.sh.
import Foundation
import Photos

let photoExts: Set<String> = ["png", "jpg", "jpeg", "heic", "gif", "tiff", "tif", "webp"]
let videoExts: Set<String> = ["mov", "mp4", "m4v"]
let settleSeconds: TimeInterval = 20
let maxFailures = 3

func err(_ msg: String) { FileHandle.standardError.write((msg + "\n").data(using: .utf8)!) }
func fail(_ msg: String) -> Never { err("screenshots-to-photos: " + msg); exit(1) }
func need(_ v: String?, _ msg: String) -> String { if let v { return v }; fail(msg) }
func log(_ msg: String) {
    let f = ISO8601DateFormatter()
    print("\(f.string(from: Date())) \(msg)")
    fflush(stdout)
}

// MARK: arguments

var dir = NSString(string: "~/Screenshots").expandingTildeInPath
var album = "Mac Screenshots"
var dryRun = false
var statusOnly = false
var limit = Int.max
do {
    var it = CommandLine.arguments.dropFirst().makeIterator()
    while let a = it.next() {
        switch a {
        case "--dir": dir = NSString(string: need(it.next(), "--dir needs a path")).expandingTildeInPath
        case "--album": album = need(it.next(), "--album needs a name")
        case "--limit": guard let n = Int(it.next() ?? "") else { fail("--limit needs a number") }; limit = n
        case "--dry-run": dryRun = true
        case "--status": statusOnly = true
        case "-h", "--help":
            print("""
            usage: screenshots-to-photos [--dry-run] [--limit N] [--status] [--dir PATH] [--album NAME]
            Copies screenshots and screen recordings from --dir (default ~/Screenshots) into the Photos
            album --album (default "Mac Screenshots"). Already-imported files are skipped via the ledger
            ~/.local/state/screenshots-to-photos/imported.tsv. Files stay in place.
            """)
            exit(0)
        default: fail("unknown argument: \(a) (see --help)")
        }
    }
}

// MARK: ledger

let stateDir = NSString(string: "~/.local/state/screenshots-to-photos").expandingTildeInPath
let ledgerPath = stateDir + "/imported.tsv"
let failedPath = stateDir + "/failed.tsv"
try? FileManager.default.createDirectory(atPath: stateDir, withIntermediateDirectories: true)

func key(_ name: String, _ size: Int) -> String { "\(name)\t\(size)" }

func readKeys(_ path: String) -> [String: Int] {
    // Imported ledger: name, size, localIdentifier, date. Failed ledger: name, size, count.
    guard let text = try? String(contentsOfFile: path, encoding: .utf8) else { return [:] }
    var out: [String: Int] = [:]
    for line in text.split(separator: "\n") {
        let cols = line.split(separator: "\t", omittingEmptySubsequences: false).map(String.init)
        guard cols.count >= 2, let size = Int(cols[1]) else { continue }
        out[key(cols[0], size)] = cols.count >= 3 ? (Int(cols[2]) ?? 0) : 0
    }
    return out
}

func append(_ path: String, _ line: String) {
    if !FileManager.default.fileExists(atPath: path) { FileManager.default.createFile(atPath: path, contents: nil) }
    guard let h = FileHandle(forWritingAtPath: path) else { fail("cannot write \(path)") }
    h.seekToEndOfFile()
    h.write((line + "\n").data(using: .utf8)!)
    h.closeFile()
}


// MARK: scan

struct Item { let url: URL; let name: String; let size: Int; let created: Date; let isVideo: Bool }

func scan() -> (ready: [Item], unsettled: Int) {
    let imported = readKeys(ledgerPath)
    let failed = readKeys(failedPath)
    let fm = FileManager.default
    guard let names = try? fm.contentsOfDirectory(atPath: dir) else { fail("cannot list \(dir)") }
    var ready: [Item] = []
    var unsettled = 0
    for name in names.sorted() where !name.hasPrefix(".") {
        let ext = (name as NSString).pathExtension.lowercased()
        let isVideo = videoExts.contains(ext)
        guard isVideo || photoExts.contains(ext) else { continue }
        let path = dir + "/" + name
        guard let attrs = try? fm.attributesOfItem(atPath: path),
              (attrs[.type] as? FileAttributeType) == .typeRegular,
              let size = (attrs[.size] as? NSNumber)?.intValue, size > 0 else { continue }
        let k = key(name, size)
        if imported[k] != nil || (failed[k] ?? 0) >= maxFailures { continue }
        let modified = attrs[.modificationDate] as? Date ?? Date()
        if Date().timeIntervalSince(modified) < settleSeconds { unsettled += 1; continue }
        let created = attrs[.creationDate] as? Date ?? modified
        ready.append(Item(url: URL(fileURLWithPath: path), name: name, size: size, created: created, isVideo: isVideo))
    }
    return (ready, unsettled)
}

if statusOnly {
    let s = PHPhotoLibrary.authorizationStatus(for: .readWrite)
    let names = ["notDetermined", "restricted", "denied", "authorized", "limited"]
    print("Photos access: \(s.rawValue < names.count ? names[s.rawValue] : "\(s.rawValue)")")
    print("imported: \(readKeys(ledgerPath).count)  gave up after \(maxFailures) failures: \(readKeys(failedPath).values.filter { $0 >= maxFailures }.count)")
    let (ready, unsettled) = scan()
    print("waiting to import: \(ready.count)  still being written: \(unsettled)")
    exit(0)
}

// MARK: Photos

func requestAccess() {
    let sem = DispatchSemaphore(value: 0)
    var status = PHAuthorizationStatus.notDetermined
    PHPhotoLibrary.requestAuthorization(for: .readWrite) { s in status = s; sem.signal() }
    // A first run waits for the person to answer the macOS prompt.
    if sem.wait(timeout: .now() + 600) == .timedOut { fail("no answer to the Photos access prompt") }
    guard status == .authorized else {
        fail("no full Photos access (status \(status.rawValue)); grant it in System Settings > Privacy & Security > Photos")
    }
}

func albumCollection() -> PHAssetCollection {
    let opts = PHFetchOptions()
    opts.predicate = NSPredicate(format: "title == %@", album)
    if let found = PHAssetCollection.fetchAssetCollections(with: .album, subtype: .any, options: opts).firstObject {
        return found
    }
    var placeholderID: String?
    do {
        try PHPhotoLibrary.shared().performChangesAndWait {
            placeholderID = PHAssetCollectionChangeRequest
                .creationRequestForAssetCollection(withTitle: album).placeholderForCreatedAssetCollection.localIdentifier
        }
    } catch { fail("cannot create album \"\(album)\": \(error.localizedDescription)") }
    guard let id = placeholderID,
          let made = PHAssetCollection.fetchAssetCollections(withLocalIdentifiers: [id], options: nil).firstObject
    else { fail("created album \"\(album)\" but cannot fetch it") }
    log("created album \"\(album)\"")
    return made
}

/// Imports a batch in one change block; returns each item's new asset identifier.
func importBatch(_ items: [Item], into collection: PHAssetCollection) throws -> [String] {
    var ids: [String] = []
    try PHPhotoLibrary.shared().performChangesAndWait {
        var placeholders: [PHObjectPlaceholder] = []
        for item in items {
            let req = PHAssetCreationRequest.forAsset()
            let opts = PHAssetResourceCreationOptions()
            opts.shouldMoveFile = false
            opts.originalFilename = item.name
            req.addResource(with: item.isVideo ? .video : .photo, fileURL: item.url, options: opts)
            // Keep the capture time, so a backfill sorts into the right day rather than today.
            req.creationDate = item.created
            if let p = req.placeholderForCreatedAsset { placeholders.append(p); ids.append(p.localIdentifier) }
        }
        PHAssetCollectionChangeRequest(for: collection)?.addAssets(placeholders as NSArray)
    }
    return ids
}

// MARK: main loop

var (ready, unsettled) = scan()
if dryRun {
    for item in ready.prefix(limit) { print("\(item.isVideo ? "video" : "photo")\t\(item.name)") }
    print("would import \(min(ready.count, limit)); \(unsettled) still being written")
    exit(0)
}
if ready.isEmpty && unsettled == 0 { exit(0) }

// One run at a time: launchd can fire WatchPaths and StartInterval close together.
let lockFD = open(stateDir + "/lock", O_CREAT | O_RDWR, 0o644)
if lockFD < 0 { fail("cannot open \(stateDir)/lock") }
if flock(lockFD, LOCK_EX | LOCK_NB) != 0 { log("another run holds the lock; exiting"); exit(0) }
(ready, unsettled) = scan()  // rescan under the lock, so a run that just finished is not repeated

requestAccess()
let collection = albumCollection()
let stamp = ISO8601DateFormatter()
var done = 0
var failures = 0
var waits = 0

while true {
    let todo = Array(ready.prefix(limit - done))
    for start in stride(from: 0, to: todo.count, by: 20) {
        let chunk = Array(todo[start..<min(start + 20, todo.count)])
        do {
            let ids = try importBatch(chunk, into: collection)
            // Read the new assets back from the album, so the log proves they landed with the right date.
            let opts = PHFetchOptions()
            opts.predicate = NSPredicate(format: "localIdentifier IN %@", ids)
            let back = PHAsset.fetchAssets(in: collection, options: opts)
            let df = DateFormatter(); df.dateFormat = "yyyy-MM-dd"
            let dates = Set((0..<back.count).compactMap { back.object(at: $0).creationDate.map(df.string) }).sorted()
            log("check: \(back.count)/\(ids.count) in \"\(album)\", dated \(dates.first ?? "?")…\(dates.last ?? "?")")
            for (item, id) in zip(chunk, ids) {
                append(ledgerPath, "\(item.name)\t\(item.size)\t\(id)\t\(stamp.string(from: Date()))")
                log("imported \(item.name)")
            }
            done += chunk.count
        } catch {
            // One unreadable file fails the whole block, so retry the block one file at a time.
            for item in chunk {
                do {
                    let id = try importBatch([item], into: collection).first ?? ""
                    append(ledgerPath, "\(item.name)\t\(item.size)\t\(id)\t\(stamp.string(from: Date()))")
                    log("imported \(item.name)")
                    done += 1
                } catch {
                    let prior = readKeys(failedPath)[key(item.name, item.size)] ?? 0
                    append(failedPath, "\(item.name)\t\(item.size)\t\(prior + 1)\t\(error.localizedDescription)")
                    err("FAILED \(item.name): \(error.localizedDescription) (attempt \(prior + 1) of \(maxFailures))")
                    failures += 1
                }
            }
        }
    }
    // A file still being written fires no further WatchPaths event once it settles, so wait
    // here for it (up to five minutes); the StartInterval fallback covers anything longer.
    if unsettled == 0 || done >= limit || waits >= 15 { break }
    waits += 1
    Thread.sleep(forTimeInterval: settleSeconds)
    (ready, unsettled) = scan()
}

if done > 0 || failures > 0 { log("run finished: \(done) imported, \(failures) failed") }
exit(failures > 0 ? 1 : 0)
