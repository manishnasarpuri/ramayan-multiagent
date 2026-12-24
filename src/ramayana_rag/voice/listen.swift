import AVFoundation
import Foundation
import Speech

// Turns a recording into text on this Mac. Nothing is sent anywhere and nothing is downloaded.
// Usage: listen <recording> <language>
@main struct Listen {
    static func main() async {
        let arguments = CommandLine.arguments
        guard arguments.count == 3 else { fail("usage: listen <recording> <language>") }
        do {
            let wanted = Locale(identifier: arguments[2])
            guard let locale = await SpeechTranscriber.supportedLocale(equivalentTo: wanted),
                  await SpeechTranscriber.installedLocales.contains(where: { $0.identifier(.bcp47) == locale.identifier(.bcp47) }) else { fail("language not installed") }
            let transcriber = SpeechTranscriber(locale: locale, preset: .transcription)
            let analyzer = SpeechAnalyzer(modules: [transcriber])
            async let text = transcriber.results.reduce(into: "") { $0 += String($1.text.characters) }
            let file = try AVAudioFile(forReading: URL(fileURLWithPath: arguments[1]))
            if let end = try await analyzer.analyzeSequence(from: file) { try await analyzer.finalizeAndFinish(through: end) } else { await analyzer.cancelAndFinishNow() }
            print(try await text.trimmingCharacters(in: .whitespacesAndNewlines))
        } catch { fail("\(error)") }
    }

    static func fail(_ reason: String) -> Never {
        FileHandle.standardError.write(Data((reason + "\n").utf8))
        exit(1)
    }
}
