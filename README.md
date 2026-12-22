# Cater

**Documentation:** English | [Português (Brasil)](README.pt-BR.md)

Cater is a deterministic, local command companion with a web interface. It uses FastAPI, a rule parser, and local tools, without an LLM or paid API. It runs on your own machine and listens on `127.0.0.1`.

## Install on Windows

Download `Cater.exe` and `SHA256SUMS.txt` from the [latest release](https://github.com/carlosfdsn/cater/releases/latest). Verify the executable's SHA-256 checksum, then run it. Cater opens `http://127.0.0.1:8765` in your default browser. Keep the program window open while using Cater; press Ctrl+C in that window to stop it. If port 8765 is already in use, close the other Cater instance first.

The executable does not require Python. The `/browser` command uses an installed Chrome browser. To use Playwright's own browser instead, install Chromium as described below. Data and settings are stored in `~/.cater/`.

## Run from source

Requires Python 3.11 or newer and [uv](https://docs.astral.sh/uv/).

```powershell
uv sync
uv run python scripts/build_sprites.py
uv run uvicorn main:app --host 127.0.0.1 --port 8765
```

Open [http://127.0.0.1:8765](http://127.0.0.1:8765). Enter `help` to see common commands. If Chrome is unavailable and you want to use `/browser`, run `uv run playwright install chromium`.

## Interface and commands

The main panel shows commands and replies as a conversation. Choose **Português** or **English** in the top bar; the browser saves your preference. Common Portuguese command names are supported, including `ajuda`, `estado`, `nota`, `lembrar`, `abrir`, `descompactar`, `compactar`, and `buscar`. Cater's eyes follow the pointer while awake.

`help`, `ajuda`, and `menu` show common commands. The **Skills** button opens a separate panel with descriptions and examples. Slash commands also work in `&&` chains. Use `sys` (`sistema` or `pc`) for CPU, memory, disk, and the five processes using the most memory.

Some examples:

| Command | Purpose |
| --- | --- |
| `notes` / `notas` | List notes |
| `find <name>` / `encontrar <nome>` | Find a file |
| `calc <expression>` / `calcular <expressão>` | Calculate an expression |
| `hash <file>` / `hash <arquivo>` | Calculate a file hash |
| `/inspect <file>` | Show the structure of a local file without running it |
| `/compare <topic A> \| <topic B>` | Research two topics side by side with sources |

Commands that delete, replace, bulk rename, move downloads, stop processes, or pull Git changes request confirmation. `empty trash` (`esvaziar lixeira` or `limpar lixeira`) requests confirmation before emptying the Windows Recycle Bin. Archive extraction supports ZIP and TAR variants. RAR files require an external extractor.

## File indexing and configuration

Settings, command history, and the SQLite file index live in `~/.cater/`. Configure indexed folders, aliases, and the editor in `~/.cater/settings.json`. The default folders are Downloads, Documents, Desktop, Projects, and Backups. Cater indexes them in the background at startup, watches for changes, and reconciles the index every five minutes. Use `watch <folder>` to add a folder while Cater is running. `remind` timers last only while Cater is running.

## Web research and browser reading

`/web <question>` searches public results, opens source pages, and selects relevant passages without an LLM. Answers include clickable sources. Cater asks for clarification when a location is ambiguous and reports when sources do not confirm all details. Searches can take a few seconds. The search combines related queries, tries an alternative search engine when needed, and prioritizes official documentation for known topics.

The interface language also controls `/web`. In Portuguese, English passages are translated with a free translation service; if translation fails, Cater reports the failure and retains the source links. An identical `/web` question in the same language reuses a recent local answer for 15 minutes for news or current conditions, or 6 hours for other questions. Cater searches again after that period.

For read-only browser automation, use `/browser title <url>`, `/browser text <url>`, `/browser links <url>`, or `/browser screenshot <url>`. To select part of a page, use `/browser text <url> | <CSS selector>`.

## Tasks, notifications, and conversations

The **Tasks** button opens a task manager where you can create, edit, delete, and complete tasks, and assign multiple times to each task. `/todo`, `/todo edit`, `/todo done`, `/todo undo`, and `/todo rem` are also available. Tasks are stored in `~/.cater/todos.sqlite3`.

The notifications button registers the browser for Web Push. Alerts may appear with the page closed if Cater remains running and the browser allows background activity.

Use **New conversation** to start a separate chat. The **Conversations** list restores previous chats after a restart. You can delete an individual conversation after confirmation. Chats are stored in `~/.cater/conversations.sqlite3`. Sidebar settings include language, system/light/dark theme, command steps, cursor glow, and animations; these preferences are stored in the browser.

## Local memory and explanatory graphs

The **Memory graph** shows notes and sourced `/web` answers. Nodes connect through shared title topics; select a node to read its content and open sources. Search in the panel or use `remember <term>` (`memoria <termo>`). Memory is stored in `~/.cater/memory.sqlite3`; older notes from `state.json` are imported at startup. This memory organizes explicit information and does not train a model or infer new facts.

`/create-graph javascript` researches three aspects of a topic and creates an Obsidian vault ZIP with an entry note, concept and source notes, tags, and internal links. `/create-graph C:\path\to\folder` analyzes a configured folder and creates notes for up to 2,000 files or directories, including inferred roles and relationships. An interactive D3 preview appears in the conversation. Download the ZIP, extract it, and open the extracted folder as an Obsidian vault. Generated ZIPs are stored in `~/.cater/graphs/`.

## Project backups and Git commits

`backup <project>` creates a timestamped ZIP in the configured Backups folder. Run `git init <project>` once, then `git commit <project>` to version a project. Cater inspects changed files and new Python symbols, proposes a Conventional Commits message, and previews the files to include. Confirm to create a local commit. It does not push. Cater excludes common secret filenames, refuses conflicts and already staged changes, and requires a fresh preview if files change before confirmation.

Use `git commit <project> --message "feat: improve search"` to supply a message and `git status <project>` to review changes. Projects must be under a configured folder or one added with `watch <folder>`.

## Extend Cater

Slash commands live in `skills/`. Add a Python file defining a function that takes `(query, engine)` and is decorated with `@skill("name")`. Files in that directory load at startup.

## Security and releases

Pull requests run tests, dependency review, and CodeQL. Dependabot proposes weekly dependency and GitHub Actions updates. Publishing a `v*` tag builds a Windows release after tests and an executable startup check. Each release contains `Cater.exe` and `SHA256SUMS.txt`. To publish a version, update `version` in `pyproject.toml`, commit it, and create the matching tag, for example `v0.1.1`.

## License

Cater is licensed under the [MIT License](LICENSE). Keep the copyright and license notice when redistributing the software.

