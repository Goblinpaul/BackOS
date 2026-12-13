// WindowsOS, Fase 1c: the OCR window's translation, by Apple's on-device Translation framework,
// which has no Objective-C face for PyObjC to reach; capture_mac.py runs this as a child process.
//
//   windowsos-traduz <target language, e.g. pt>     text on stdin, one JSON object on stdout:
//   {"status": "ok" | "same" | "unknown-source" | "not-installed" | "unsupported" | "error",
//    "source": "en", "text": "...", "detail": "..."}
//
// The source language is detected with NaturalLanguage. Lines are translated one by one so the
// result keeps the capture's layout; blank lines stay blank. Nothing leaves the Mac: only language
// pairs already downloaded (System Settings > General > Language & Region > Translation Languages)
// are used, and a pair that is not answers "not-installed".

import Foundation
import NaturalLanguage
import Translation

struct Reply: Encodable {
    var status: String
    var source: String? = nil
    var text: String? = nil
    var detail: String? = nil
}

func reply(_ answer: Reply) -> Never {
    let data = (try? JSONEncoder().encode(answer)) ?? Data("{\"status\":\"error\"}".utf8)
    FileHandle.standardOutput.write(data)
    exit(0)
}

let arguments = CommandLine.arguments
if arguments.count != 2 {
    reply(Reply(status: "error", detail: "usage: windowsos-traduz <target language>"))
}
let target = Locale.Language(identifier: arguments[1])
let input = String(decoding: FileHandle.standardInput.readDataToEndOfFile(), as: UTF8.self)

let recognizer = NLLanguageRecognizer()
recognizer.processString(input)
guard let found = recognizer.dominantLanguage, found != .undetermined else {
    reply(Reply(status: "unknown-source"))
}
let source = Locale.Language(identifier: found.rawValue)
if source.languageCode == target.languageCode {
    reply(Reply(status: "same", source: found.rawValue, text: input))
}

switch await LanguageAvailability().status(from: source, to: target) {
case .installed:
    break
case .supported:
    reply(Reply(status: "not-installed", source: found.rawValue))
case .unsupported:
    reply(Reply(status: "unsupported", source: found.rawValue))
@unknown default:
    reply(Reply(status: "unsupported", source: found.rawValue))
}

let lines = input.components(separatedBy: "\n")
let requests = lines.enumerated().compactMap { index, line in
    line.trimmingCharacters(in: .whitespaces).isEmpty
        ? nil : TranslationSession.Request(sourceText: line, clientIdentifier: String(index))
}
do {
    let session = TranslationSession(installedSource: source, target: target)
    var translated = lines
    for response in try await session.translations(from: requests) {
        if let id = response.clientIdentifier, let index = Int(id) {
            translated[index] = response.targetText
        }
    }
    reply(Reply(status: "ok", source: found.rawValue, text: translated.joined(separator: "\n")))
} catch {
    reply(Reply(status: "error", source: found.rawValue, detail: String(describing: error)))
}
