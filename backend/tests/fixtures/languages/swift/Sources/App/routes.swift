import Foundation
import Vapor

/// Registers HTTP routes.
func routes(_ app: Application) throws {
    let service = TodoService()
    app.get("todos") { req in
        return service.list()
    }
    app.post("todos") { req -> String in
        let key = ProcessInfo.processInfo.environment["TODO_KEY"]
        return service.add(title: key ?? "")
    }
}
