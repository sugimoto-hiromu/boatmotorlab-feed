// Synchronized with the App Store build 3 models and DataRepository.validate.
import Foundation

struct SampleDB: Codable {
    /// resultsPartial: 一部の結果(直近分)だけ明細を持つ実データ。使用履歴の集計は結果より多くてよい。
    struct Meta: Codable { var isSample: Bool; var notice: String; var generatedFor: String; var resultsPartial: Bool? = nil; var windowStart: String? = nil }
    var meta: Meta
    var venues: [Venue]
    var motors: [Motor]
    var racers: [Racer]
    /// 収録最終日の出走表(実データ版のみ)。無ければ nil
    var races: [RaceLine]? = nil
    var usages: [Usage]
    var raceResults: [RaceResult]
    var maintenance: [Maintenance]
    var evaluations: [Evaluation]
}

struct RaceLine: Codable, Hashable { var date: String; var venueId: String; var raceNumber: Int; var boat: Int; var racerId: String; var motorNumber: Int }

struct Venue: Codable, Identifiable, Hashable { var venueId: String; var venueName: String; var id: String { venueId } }

struct Motor: Codable, Identifiable, Hashable {
    var motorId: String
    var venueId: String
    var motorNumber: Int
    var introductionDate: String
    var retirementDate: String?
    var activeStatus: String
    var id: String { motorId }
    var isActive: Bool { activeStatus == "active" }
    /// 実データ版: 取り込み期間の頭から使われていた個体は、入替日が不明(導入日は『観測開始日』)。
    var introIsObserved: Bool { motorId.hasSuffix("-e0") }
}

struct Racer: Codable, Identifiable, Hashable {
    var racerId: String
    var registrationNumber: Int
    var racerName: String
    var racerClass: String
    var id: String { racerId }
}

struct Usage: Codable, Identifiable, Hashable {
    var usageId: String
    var motorId: String
    var racerId: String
    var eventId: String
    var startDate: String
    var endDate: String
    var raceCount: Int
    var firstPlaceCount: Int
    var secondPlaceCount: Int
    var thirdPlaceCount: Int
    var id: String { usageId }
    var twoRate: Double? { raceCount > 0 ? Double(firstPlaceCount + secondPlaceCount) / Double(raceCount) : nil }
}

struct RaceResult: Codable, Identifiable, Hashable {
    var raceId: String
    var date: String
    var venueId: String
    var raceNumber: Int
    var racerId: String
    var motorId: String
    var usageId: String
    var course: Int
    var finishPosition: Int
    var exhibitionTime: Double
    var startTiming: Double
    var id: String { raceId }
}

struct Maintenance: Codable, Identifiable, Hashable {
    var maintenanceId: String
    var motorId: String
    var date: String
    var maintenanceType: String
    var description: String
    var id: String { maintenanceId }
}

struct PerformanceScores: Codable, Hashable { var nobiashi: Int; var deashi: Int; var mawariashi: Int; var stability: Int }

struct Evaluation: Codable, Hashable {
    var motorId: String
    var evaluationDate: String
    var modelVersion: String
    var sampleSize: Int
    var totalScore: Int?
    var performanceScores: PerformanceScores?
    var confidence: String   // high / medium / insufficient
}

struct MotorRoute: Hashable { var motorId: String }

struct AppValidation {
    static func validate(_ db: SampleDB) -> [String] {
        var err: [String] = []
        func dup<T: Hashable>(_ xs: [T], _ name: String) { if Set(xs).count != xs.count { err.append("\(name)が重複") } }
        dup(db.venues.map(\.venueId), "venueId"); dup(db.motors.map(\.motorId), "motorId"); dup(db.racers.map(\.racerId), "racerId")
        dup(db.usages.map(\.usageId), "usageId"); dup(db.raceResults.map(\.raceId), "raceId"); dup(db.maintenance.map(\.maintenanceId), "maintenanceId")
        let vids = Set(db.venues.map(\.venueId)), mids = Set(db.motors.map(\.motorId)), rids = Set(db.racers.map(\.racerId))
        let motorsById = Dictionary(uniqueKeysWithValues: db.motors.map { ($0.motorId, $0) })
        var active: [String: Int] = [:]
        for m in db.motors {
            if !vids.contains(m.venueId) { err.append("モーター\(m.motorId)の競艇場が不明") }
            if m.isActive { active["\(m.venueId)#\(m.motorNumber)", default: 0] += 1 }
        }
        if active.values.contains(where: { $0 > 1 }) { err.append("同じ場・同じ番号の稼働個体が複数") }
        if let races = db.races {
            let activeByNumber = Set(db.motors.filter(\.isActive).map { "\($0.venueId)#\($0.motorNumber)" })
            dup(races.map { "\($0.date)#\($0.venueId)#\($0.raceNumber)#\($0.boat)" }, "出走表のレース・艇番")
            let groups = Dictionary(grouping: races, by: { "\($0.date)#\($0.venueId)#\($0.raceNumber)" })
            let raceDates = Set(races.map(\.date))
            let day = DateFormatter(); day.locale = Locale(identifier: "en_US_POSIX"); day.timeZone = TimeZone(identifier: "Asia/Tokyo"); day.dateFormat = "yyyy-MM-dd"
            if raceDates.count != 1 || raceDates.first.flatMap(day.date(from:)) == nil {
                err.append("出走表の日付が不正または混在")
            } else if let sourceDay = day.date(from: db.meta.generatedFor), let raceDay = raceDates.first.flatMap(day.date(from:)) {
                let distance = Calendar(identifier: .gregorian).dateComponents([.day], from: sourceDay, to: raceDay).day ?? -1
                if !(0...1).contains(distance) { err.append("出走表の日付が収録日から離れている") }
            }
            for line in races {
                if !vids.contains(line.venueId) || !(1...12).contains(line.raceNumber) || !(1...6).contains(line.boat) {
                    err.append("出走表\(line.venueId)#\(line.raceNumber)#\(line.boat)の値が範囲外")
                }
                if !rids.contains(line.racerId) || !activeByNumber.contains("\(line.venueId)#\(line.motorNumber)") {
                    err.append("出走表\(line.venueId)#\(line.raceNumber)#\(line.boat)の参照切れ")
                }
            }
            if groups.values.contains(where: { $0.count != 6 || Set($0.map(\.boat)) != Set(1...6) }) {
                err.append("出走表に6艇そろっていないレースがある")
            }
        }
        var runs: [String: (Int, Int, Int, Int)] = [:]
        for r in db.raceResults {
            if !(1...6).contains(r.finishPosition) || r.exhibitionTime <= 0 { err.append("結果\(r.raceId)の値が範囲外") }
            guard mids.contains(r.motorId), rids.contains(r.racerId), vids.contains(r.venueId) else { err.append("結果\(r.raceId)の参照切れ"); continue }
            var x = runs[r.usageId] ?? (0, 0, 0, 0); x.0 += 1
            if (1...3).contains(r.finishPosition) { if r.finishPosition == 1 { x.1 += 1 } else if r.finishPosition == 2 { x.2 += 1 } else { x.3 += 1 } }
            runs[r.usageId] = x
        }
        for u in db.usages {
            guard let m = motorsById[u.motorId], rids.contains(u.racerId) else { err.append("使用履歴\(u.usageId)の参照切れ"); continue }
            if u.startDate > u.endDate { err.append("使用履歴\(u.usageId)の日付が逆転") }
            if u.startDate < m.introductionDate || (m.retirementDate.map { u.endDate > $0 } ?? false) { err.append("使用履歴\(u.usageId)が個体の期間外") }
            if u.raceCount < 0 || u.firstPlaceCount < 0 || u.secondPlaceCount < 0 || u.thirdPlaceCount < 0 || u.firstPlaceCount + u.secondPlaceCount + u.thirdPlaceCount > u.raceCount { err.append("使用履歴\(u.usageId)の着順数が不正") }
            let x = runs[u.usageId] ?? (0, 0, 0, 0)
            let partial = db.meta.resultsPartial == true   // 実データ版: 結果は直近分のみ。多すぎるのは不整合、少ないのは許容
            let mismatch = partial ? (x.0 > u.raceCount || x.1 > u.firstPlaceCount || x.2 > u.secondPlaceCount || x.3 > u.thirdPlaceCount)
                                   : (x.0 != u.raceCount || x.1 != u.firstPlaceCount || x.2 != u.secondPlaceCount || x.3 != u.thirdPlaceCount)
            if mismatch { err.append("使用履歴\(u.usageId)の集計が結果と不一致") }
        }
        for e in db.evaluations {
            if !mids.contains(e.motorId) { err.append("評価の参照切れ") }
            if e.totalScore == nil && e.performanceScores != nil { err.append("欠損評価の不整合") }
        }
        return err
    }

}

let data = try Data(contentsOf: URL(fileURLWithPath: CommandLine.arguments[1]))
let feed = try JSONDecoder().decode(SampleDB.self, from: data)
let errors = AppValidation.validate(feed)
guard !feed.meta.isSample && errors.isEmpty else {
    FileHandle.standardError.write(Data(("App validation failed: \(errors.prefix(20))\n").utf8))
    exit(1)
}
print("Build 3 Swift validation passed for \(feed.meta.generatedFor)")
