package demo.repo

data class Task(val id: Int, val title: String)

class TaskRepository {
    private val tasks = mutableListOf<Task>()

    fun all(): List<Task> = tasks.toList()

    fun add(task: Task) {
        tasks.add(task)
    }
}
