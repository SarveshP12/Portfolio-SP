import Foundation

struct Todo {
    let title: String
}

final class TodoService {
    private var todos: [Todo] = []

    func list() -> [String] {
        return todos.map { $0.title }
    }

    func add(title: String) -> String {
        todos.append(Todo(title: title))
        return title
    }
}
