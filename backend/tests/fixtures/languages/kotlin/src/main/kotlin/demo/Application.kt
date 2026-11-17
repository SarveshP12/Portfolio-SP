package demo

import demo.repo.TaskRepository
import io.ktor.server.application.*
import io.ktor.server.response.*
import io.ktor.server.routing.*

/** Ktor routes for tasks. */
class TaskRoutes(private val repo: TaskRepository) {
    fun register(routing: Routing) {
        routing.get("/tasks") {
            call.respond(repo.all())
        }
    }
}

fun main() {
    val token = System.getenv("TASKS_TOKEN")
    val repo = TaskRepository()
    TaskRoutes(repo).register(Routing())
    println(token)
}
