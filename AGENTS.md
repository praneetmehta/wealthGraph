## context7
Always use Context7 when I need library/API documentation, code generation, setup or configuration steps without me having to explicitly ask.

## graphify
This project has a graphify knowledge graph at graphify-out/.

MANDATORY FIRST STEP FOR CODEBASE QUESTIONS:
- If the user asks about project structure, architecture, "where is X?", "how does X work?", dependencies, flow, or what to do next, your first codebase action must be:
  1. Read `graphify-out/GRAPH_REPORT.md` with the normal file-read tool.
  2. Then decide whether to run a `graphify ...` terminal command.
- Do this before reading `PROJECT_INFO.md`, `PROJECT_PROGRESS.md`, `README.md`, `package.json`, source files, or using grep.
- Exception: if the user names one exact file/function and asks for a tiny local edit, you may inspect that file directly.

Tool distinction:
- `graphify-out/GRAPH_REPORT.md` = a normal markdown file. Read it with a file-read tool.
- `graphify query`, `graphify path`, `graphify explain`, and `graphify update` = terminal commands. Run them with the shell/bash/terminal command tool from the project root.
- `graphify-out/graph.json` = raw graph data. Do not read it, grep it, or manually parse it unless the user explicitly asks for raw graph files.

Use this order:
1. For architecture or codebase questions, ALWAYS first read `graphify-out/GRAPH_REPORT.md`.
   - This is a normal file read, not a terminal command.
   - Use it to identify god nodes, communities, and likely entry points.
2. If `graphify-out/wiki/index.md` exists, read/navigate the wiki files next.
   - Prefer wiki pages over raw source files for broad architectural understanding.
3. For cross-module relationship questions, run graphify terminal commands instead of grep.
   - These commands traverse EXTRACTED and INFERRED graph edges.
   - They answer relationship/path/concept questions better than text search.
4. After modifying code files, run `graphify update .` from the project root.
   - This is a terminal command.
   - It is AST-only and has no API cost.

When to use each graphify command:
- If the question asks "how does X work?", "where is X handled?", or "what depends on X?", run:
  `graphify query "how does X work?"`
- If the question asks "how are X and Y connected?", run:
  `graphify path "X" "Y"`
- If the question asks "explain X", "what is X?", or "why is X important?", run:
  `graphify explain "X"`
- After code changes, run:
  `graphify update .`

Examples:
- User asks: "Where is the frontend project and how do we progress?"
  - First read `graphify-out/GRAPH_REPORT.md`.
  - Then run: `graphify query "Where is the frontend project and how should we progress from there?"`
  - Only after that, read `frontend/package.json`, `frontend/README.md`, or project docs if more detail is needed.
- User asks: "How do assets flow from API to snapshots?"
  - First read `graphify-out/GRAPH_REPORT.md`.
  - Then run: `graphify query "How do assets flow from API to snapshots?"`
- User asks: "How is ModuleRegistry related to BaseAssetModule?"
  - Run: `graphify path "ModuleRegistry" "BaseAssetModule"`
- User asks: "Explain SnapshotService."
  - Run: `graphify explain "SnapshotService"`
- User asks for a simple symbol lookup in one file.
  - Use normal source file reads/search. Graphify is not required.

Do not:
- Do not start codebase exploration by reading `PROJECT_INFO.md`, `PROJECT_PROGRESS.md`, `README.md`, `package.json`, or source files when the question is about architecture/project structure. Read `GRAPH_REPORT.md` first.
- Do not grep `graphify-out/graph.json` for architecture answers.
- Do not manually parse `graphify-out/graph.json` when a graphify command can answer the question.
- Do not use graphify commands for tiny local edits when the target file/function is already known.
- Do not forget `graphify update .` after changing code files.

## WealthGraph
A plugin-based Personal Wealth Management System.

### Core Architecture: Plugin System
- **Asset Modules**: To add a new asset type, create a new Python class inheriting from `BaseAssetModule` in `app/modules/`.
- **Auto-Discovery**: The `ModuleRegistry` (via `app/services/registry.py`) automatically scans `app/modules/` at runtime.
- **Interface**: Every module must implement `asset_type`, `get_input_schema()`, and `async calculate_value(metadata: dict)`.
- **Dynamic UI**: The API (`GET /assets/asset-types`) provides JSON schemas used to dynamically render forms.

### Development & Operations
- **Database**: Uses **SQLModel** (SQLAlchemy/Pydantic) with **Alembic** for migrations.
- **Running Migrations**: Use `alembic upgrade head`.
- **Testing**: Use `pytest`. Ensure all new modules are covered by tests.
- **Background Tasks**: `apscheduler` is used for periodic snapshots of asset values.
- **Environment**: Requires `.env` for database credentials and secrets. See `.env.example`.
- **Command Order**: Ensure database is initialized and migrations are applied before running the server.

### Coding Guidelines
- **Documentation**: Use docstrings for all functions and classes.
