import Foundation
@testable import TerpCore

extension MacNextScore.Accounts: ProjectRunning {
    func runProject(_ command: Project.Command, in directory: URL) throws -> String {
        guard command == .status || command == .node,
              directory.lastPathComponent == "MacNextScoreProject" else { throw Trouble("Not a fixture command") }
        return try MacServices(store: temporary()).runProject(command, in: directory)
    }
}
