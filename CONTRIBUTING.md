# Contributing

SARVESH PATIL is a personal project; this describes the workflow every change follows, whether made by hand or by Claude Code.

1. **Context:** read [CLAUDE.md](CLAUDE.md), [docs/README.md](docs/README.md), the relevant feature doc, [PROJECT_STATUS](docs/PROJECT_STATUS.md) and [TASK_TRACKER](docs/TASK_TRACKER.md).
2. **Inspect:** the code and tests you will touch. Note what exists and what is missing.
3. **Plan:** for anything non-trivial, add or update a task in the tracker (id, priority, dependencies, verification).
4. **Implement:** follow [ENGINEERING_STANDARDS](docs/ENGINEERING_STANDARDS.md). No placeholders, no unrelated redesigns.
5. **Verify:**
   ```bash
   npm run typecheck && npm run lint && npm run build
   npm run test:e2e
   cd backend && pytest && ruff check app tests && ruff format --check app tests && mypy app
   ```
6. **Document:** feature doc, architecture/API/database docs if affected, status, tracker, and a [CHANGELOG](CHANGELOG.md) entry.
7. **Report:** what changed, files, checks run and their results, limitations, follow-ups.

Local setup: [README.md](README.md) and [backend/README.md](backend/README.md).
