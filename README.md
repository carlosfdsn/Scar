# Scar

**Website and first steps:** [https://carlosfdsn.github.io/Scar/](https://carlosfdsn.github.io/Scar/)
**Documentation:** English | [Português (Brasil)](README.pt-BR.md)

> A local command companion for repetitive everyday computer and developer tasks — without relying on a language model.

## The problem

Developers routinely lose focus switching between terminals, file explorers, browsers and separate utilities to find files, open projects, inspect Git, extract archives, remember tasks or check system status. Language-model assistants can introduce API costs, latency and external dependencies even for operations that could be handled by simple, predictable rules.

## The solution

Scar combines these operations in a local command interface with a global Windows quick bar. It uses deterministic command parsing, SQLite, native tools and explicit automations instead of an LLM. Data stays on your computer, and sensitive operations require confirmation.

| Problem | How Scar helps |
| --- | --- |
| Finding scattered files | Local filename index and optional FTS5 content search. |
| Switching terminals and projects | Project registration, Git commands and developer tools. |
| Repeating manual tasks | Manual, scheduled, interval and file-triggered automations. |
| Forgetting tasks and losing context | Tasks, reminders, history, memory and a local knowledge graph. |
| Relying on AI for predictable commands | Deterministic rules without an LLM or mandatory paid API. |

Scar stays available in the background. The Windows tray and global shortcut remain available while Qt, network search, translation and browser automation libraries load only when needed. Web search, translation, remote Git and browser Push may use external services when invoked. The server listens only on `127.0.0.1`.

**Version 0.2.0:** [see the full feature overview](docs/0.2.0-local.md).

## Contents

- [Install on Windows](#install-on-windows)
- [Install on Linux](#install-on-linux)
- [Run from source](#run-from-source)
- [First steps](#first-steps)
- [Projects and Git](#projects-and-git)
- [Command reference](#command-reference)
- [Slash skills](#slash-skills)
- [Tasks and notifications](#tasks-notifications-and-conversations)
- [Quick bar and settings](#quick-bar)
- [Scar Context](#scar-context)
- [Performance and memory](#performance-and-memory)
- [Local data and architecture](#local-data-and-architecture)
- [Security and releases](#security-and-releases)
- [Troubleshooting](#troubleshooting)

## Install on Windows

The executable does not require Python or `uv`.

1. Download `Scar.exe` and `SHA256SUMS.txt` from the [latest release](https://github.com/carlosfdsn/Scar/releases/latest) into the same folder.
2. Open PowerShell in that folder and compare the calculated hash with the value in the checksum file:

   ```powershell
   Get-FileHash .\Scar.exe -Algorithm SHA256
   Get-Content .\SHA256SUMS.txt
   ```

3. Run `Scar.exe`. It opens [http://127.0.0.1:8765](http://127.0.0.1:8765) in your browser and stays in the Windows notification area.
4. Use **Open** in the tray menu to reopen the page and **Exit** to stop Scar. Closing the browser tab does not stop the server.

If another program uses port 8765, close that program before starting Scar. Opening Scar again brings up the existing interface instead of starting another instance.

The executable does not require Python. In **Settings**, you can turn on **Start with Windows**; it is off by default and can be turned off at any time. This user-level option starts Scar in the tray without opening the browser. If you move `Scar.exe`, turn the option off and on again to update its path. Pausing alerts hides in-page notices and holds due browser push reminders until you resume; indexing continues. The `/browser` command uses an installed Chrome browser. To use Playwright's own browser instead, install Chromium as described below. Data and settings are stored in `~/.scar/`.

### Quick bar

Press **Ctrl+Alt+S** to show the quick bar, or choose **Quick bar** from Scar's tray menu. Type part of a file name to search the existing index of configured folders. Select a result and press Enter to open its containing folder; the file itself is never run by search. Start with `>` to run an existing Scar command, for example `> status` or `> find report`. Commands that require approval show a separate **Confirm** button. Use Up and Down to move through results and Ctrl+Shift+C to copy the selected path. Escape hides the bar.

Change the shortcut in **Settings → Quick bar shortcut** using two or three of Ctrl, Alt, and Shift plus Space, a letter, a digit, or F1-F12. If Windows reports that another app uses the combination, Scar keeps the previous shortcut. The global shortcut uses Windows hotkey registration and does not monitor other keystrokes. The quick bar is available when Scar starts through `Scar.exe` or `launcher.py` on Windows; running Uvicorn directly provides only the web interface.

## Install on Linux

Download `Scar-linux-x86_64.tar.gz` and `SHA256SUMS.txt` from the [latest release](https://github.com/carlosfdsn/Scar/releases/latest). Extract the archive, then start the local server:

```bash
tar -xzf Scar-linux-x86_64.tar.gz
./Scar
```

Open [http://127.0.0.1:8765](http://127.0.0.1:8765). Linux uses the browser interface; the Windows tray and global quick bar are not available there. Scar keeps each installation's data in `~/.scar/`. The Linux download targets x86_64 and is built on Ubuntu 22.04.

## Run from source

Install [Python 3.11 or newer](https://www.python.org/downloads/), [uv](https://docs.astral.sh/uv/), and [Git](https://git-scm.com/downloads). In PowerShell:

```powershell
git clone https://github.com/carlosfdsn/Scar.git
cd Scar
uv sync
uv run python launcher.py
```

Scar opens [http://127.0.0.1:8765](http://127.0.0.1:8765). Enter `help` to see common commands. On Windows, close Scar through the tray menu. You can still use `uv run uvicorn main:app --host 127.0.0.1 --port 8765` to run only the local API without the tray. If Chrome is unavailable and you want to use `/browser`, run `uv run playwright install chromium`.

After updating the source, exit the previous Scar instance from the tray before starting it again. If one is already running, `launcher.py` only opens that instance's interface.

To update a clone, exit Scar, run `git pull --ff-only origin main` and `uv sync` inside the repository, and start it again. A release tag identifies the source used to build that executable; newer changes on `main` require a source installation until the next release.

## First steps

1. Open Scar. The sidebar contains only **New conversation** and saved conversations. On narrow screens, use the top-left conversation button to show it. Open the searchable **Menu** control center in the top-right for Tasks, Projects, Context, Knowledge, Plans, Skills, Automations, tools and Settings, plus the author and repository links.
2. Type `help` in the main command box. Select `?` beside a command to see its purpose and examples. The **Skills** panel documents slash commands.
3. Try `status` for a computer summary or `note buy milk` to save a note.
4. To use Git, register and select a repository in **Projects**, then type `git status` in the main command box.

You can chain commands with `&&`, for example `note review code && notes`. A failure or required confirmation stops the chain at that step.

## Interface and commands

The main panel shows commands and replies as a conversation. Choose **Português** or **English** in the top bar; the browser saves your preference. Common Portuguese command names are supported, including `ajuda`, `estado`, `nota`, `lembrar`, `abrir`, `descompactar`, `compactar`, and `buscar`.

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

### Command reference

Type `help` or `menu` for the application's current list. In the examples below, `<value>` is required and `[value]` is optional; omit the angle and square brackets when typing a command.

| Area | Examples | Purpose |
| --- | --- | --- |
| System | `status`, `sys`, `ports`, `ip`, `ping example.com`, `kill 8765` | Show system and network information or request confirmation to stop a process. |
| Files | `find report`, `open folder`, `open code`, `open terminal`, `largest Downloads`, `hash file.txt` | Find, open, or inspect files in configured locations. |
| Archives | `unzip recent`, `unzip file.zip`, `zip folder`, `backup folder` | Extract ZIP/TAR archives or create ZIP files. |
| Organization | `organize downloads`, `batch rename folder`, `watch C:\Projects`, `clean temp`, `clean cache`, `empty trash` | Organize or clean files and add an indexed folder. |
| Projects | `new python sample`, `git status`, `git diff`, `git log`, `git pull`, `git commit`, `git push` | Create a Python project folder or use Git in the active project. |
| Notes | `note text`, `notes`, `remember term`, `remind 10m text` | Save notes, search memory, or set a temporary reminder. |
| Clipboard | `clip`, `clip json`, `clip oneline`, `clip base64 encode`, `clip base64 decode` | Show recent clipboard history or transform its current contents. |
| Tools | `calc 2 + 3 * 4`, `password 24`, `qr text`, `convert data.csv to json` | Calculate, copy a password, generate a QR code, or convert a file. |
| Search | `search topic`, `google topic`, `yt topic`, `gh topic`, `docs python` | Open search results or library documentation. |
| Customization | `alias name = command`, `aliases` | Save and list command shortcuts. |

### Slash skills

Commands beginning with `/` are also shown in **Skills**:

| Skill | Example | Purpose |
| --- | --- | --- |
| `/todo` | `/todo buy milk`, `/todo done 3` | Create, list, edit, finish, or remove tasks. |
| `/web` | `/web what is FastAPI?` | Research public pages and show an answer with sources. |
| `/browser` | `/browser text https://example.com \| main` | Read a page's title, text, or links, or capture a screenshot. |
| `/inspect` | `/inspect main.py` | Inspect a permitted local file without running it. |
| `/compare` | `/compare SQLite \| PostgreSQL` | Show sourced research on two topics side by side. |
| `/create-graph` | `/create-graph javascript` | Create a visual preview and an Obsidian vault ZIP from a topic or configured folder. |

`/browser` requires a complete HTTP or HTTPS URL and uses installed Chrome or Playwright Chromium. `/web` and `/compare` require internet access. `/create-graph` analyzes at most 2,000 items in a folder and saves generated files under `~/.scar/graphs/`.

## File indexing and configuration

Settings, command history, and the SQLite file index live in `~/.scar/`. Configure indexed folders, aliases, and the editor in `~/.scar/settings.json`. The default folders are Downloads, Documents, Desktop, Projects, and Backups. Scar indexes them in the background at startup, watches for changes, and reconciles the index every five minutes. Use `watch <folder>` to add a folder while Scar is running. `remind` timers persist and are delivered when Scar is running.

Edit `settings.json` while Scar is stopped. Its main keys are `directories` (`downloads`, `documents`, `desktop`, `projects`, `backups`), `watched`, `aliases`, and `editor`. The file is created when a setting is saved. Set `SCAR_DATA_DIR` before starting Scar to move its local data directory, or `SCAR_PORT` to change the default local port, `8765`. Registering a Git project does not add it to the file index; use `watch <path>` for that.

## Web research and browser reading

`/web <question>` searches public results, opens source pages, and selects relevant passages without an LLM. Answers include clickable sources. Scar asks for clarification when a location is ambiguous and reports when sources do not confirm all details. Searches can take a few seconds. The search combines related queries, tries an alternative search engine when needed, and prioritizes official documentation for known topics.

The interface language also controls `/web`. In Portuguese, English passages are translated with a free translation service; if translation fails, Scar reports the failure and retains the source links. An identical `/web` question in the same language reuses a recent local answer for 15 minutes for news or current conditions, or 6 hours for other questions. Scar searches again after that period.

For read-only browser automation, use `/browser title <url>`, `/browser text <url>`, `/browser links <url>`, or `/browser screenshot <url>`. To select part of a page, use `/browser text <url> | <CSS selector>`.

## Tasks, notifications, and conversations

The **Tasks** button opens a task manager where you can create, edit, delete, and complete tasks, and assign multiple times to each task. `/todo`, `/todo edit`, `/todo done`, `/todo undo`, and `/todo rem` are also available. Tasks are stored in `~/.scar/todos.sqlite3`.

The notifications button registers the browser for Web Push. Alerts may appear with the page closed if Scar remains running and the browser allows background activity.

In **Tasks**, select **Enable browser notifications** and allow the browser permission prompt. Each task can have multiple reminder times. Tasks and times persist across restarts in `todos.sqlite3`; `remind 10m text` uses a persistent local automation timer. Pausing alerts suspends reminder delivery until resumed.

See [Scar 0.2.0: automations, context, developer tools, planning and local skills](docs/0.2.0-local.md).

Use **New conversation** to start a separate chat. The **Conversations** list restores previous chats after a restart. You can delete an individual conversation after confirmation. Chats are stored in `~/.scar/conversations.sqlite3`. Sidebar settings include language, system/light/dark theme, command steps, cursor glow, and animations; these preferences are stored in the browser.

## Local memory and explanatory graphs

Use `remember <term>` (`memoria <termo>`) to search saved notes and sourced `/web` answers. Memory is stored in `~/.scar/memory.sqlite3`; older notes from `state.json` are imported at startup. This memory organizes explicit information and does not train a model or infer new facts.

`/create-graph javascript` researches three aspects of a topic and creates an Obsidian vault ZIP with an entry note, concept and source notes, tags, and internal links. `/create-graph C:\path\to\folder` analyzes a configured folder and creates notes for up to 2,000 files or directories, including inferred roles and relationships. An interactive D3 preview appears in the conversation. Download the ZIP, extract it, and open the extracted folder as an Obsidian vault. Generated ZIPs are stored in `~/.scar/graphs/`.

## Projects and Git

1. Prepare an existing Git repository directory. It must contain a `.git` entry at its root. For a new folder, run `git init` inside it before registering it.
2. Select **Menu → Projects**.
3. Enter only a **Name** and the absolute **Path**, such as `C:\path\to\repo`, then select **Save project**. Names must be unique, ignoring case.
4. Check the **Valid Git** indicator and select **Select**. The active project's name appears in the top bar.

Registrations and the active selection are stored in `~/.scar/projects.json` (or under `SCAR_DATA_DIR` if set).

The active project appears at the top of the interface. Click **Leave** beside its name or on its card in **Projects** to clear the active selection without deleting the registration. Click **Select** to use it again. Git commands report an error when there is no valid active project.

**Edit** changes the name or path. **Remove** deletes only Scar's registration after confirmation; it does not delete the project directory. If a registered path or its `.git` entry disappears, the registration remains visible as invalid and cannot be selected until corrected.

Once selected, type Git commands in the main command box, such as `git status`, `git diff`, `git log --oneline -5`, and `git push`. They run with the active project directory as their working directory; do not append a project name or path. `status` alone reports computer status, while `git status` reports repository status. `git pull` without arguments requests confirmation and uses `--ff-only`.

`git commit` inspects changed files and new Python symbols, proposes a Conventional Commits message, and previews the files to include. Use `git commit --message "feat: improve search"` to supply a message. Confirm the preview to create a local commit; push separately. Scar excludes common secret filenames, refuses conflicts and already staged changes, and requires a fresh preview if files change before confirmation.

Only bare `git pull` and bare `git commit` or `git commit -m/--message` use these special flows. Other Git mutations and variants require confirmation. Scar rejects `-C`, `--git-dir`, and `--work-tree` so commands stay in the selected directory. Review commands such as `git push` before sending them; Scar asks for confirmation before mutations and publishing.

`new python <name>` creates a Python project folder in the configured Projects location. Registering and selecting it in Scar are separate steps.

`backup <project>` still creates a timestamped ZIP in the configured Backups folder. It looks up a folder by name in configured folders and does not use the active project selection.

## Extend Scar

Slash commands live in `skills/`. Add a Python file defining a function that takes `(query, engine)` and is decorated with `@skill("name")`. Files in that directory load at startup.

## Scar Context

Scar Context uses the existing SQLite activity timeline, stable project IDs and local inference rules. It uses no LLM, captures no keystrokes, windows or other applications' content, and adds no monitoring service. It uses command categories (without their arguments), project selections and filesystem events from watched folders.

- **Recent projects:** identifies registered projects with observed activity over the past 30 days, including renamed projects.
- **Relationships:** combines permitted recent files, explicitly project-linked tasks and notes, and unfinished plans. Graph edges also connect tasks/notes to files when an exact filename is mentioned.
- **Habits:** detects successful commands used at least three times on two different days in 30 days. It suggests shortcuts and review actions without executing them.
- **Resume:** restores the last recorded action, tasks, notes, files and plans to review. Resuming selects the Git project; it does not reopen files, replay commands or execute plans. Review `plan show ID` before approving an existing plan.
- **Privacy:** pause new context records or clear the history used by Context. The independent audit timeline, tasks, notes and plans are preserved. Hidden, generated and commonly sensitive filenames are excluded; file changes are observations, not proof of human activity.

Open **Menu → Context** or use:

| Command | Action |
| --- | --- |
| `/context` | Show context, relationships and graph. |
| `/recent` | Show recent activities. |
| `/habits` | Show evidence-based habits. |
| `/suggest` | Show rule-based suggestions. |
| `/resume` | Select the recent project and recover its context. |
| `/resume Project name` | Resume a specific registered project. |

Select a project and use `/todo project Review main.py` or `note project main.py needs tests` to create explicit relationships. The task form also supports **Link to active project**. Register a directory with `watch <folder>` to observe permitted file changes. Graphs are generated on demand with bounded results, rather than kept in memory. **Menu → Knowledge** opens the interactive Canvas graph: search and filter nodes, zoom, pan, drag, pause physics, fit and inspect real relationships. Project files are grouped by directory; the simulation stops when the graph closes. Suggestions appear in the context panel and menu shortcut.

## Performance and memory

- Qt is initialized only when the quick bar is first opened; the tray and shortcut are ready before that.
- Network search, translation, language detection, Playwright and Push cryptographic keys load on demand.
- The file index writes batches of at most 500 entries, including in very wide directories; the knowledge graph limits task retrieval before loading it.
- Native sprites are cached at screen size, and hidden quick-bar event polling slows down.

Startup component measurements in Linux, Python 3.12, offscreen Qt, a fresh process and temporary data (RSS; excludes browser and running background services):

| Scenario | Before | After |
| --- | ---: | ---: |
| API imported | 71.1 MiB | 44.3 MiB |
| API + tray at initial idle | 149.1 MiB (Qt created) | 47.5 MiB (Qt deferred) |
| API + tray + quick bar constructed | 149.1 MiB | 118.0 MiB |

These are component-level measurements, not full Windows process measurements. Qt stays loaded after first use until Scar exits. Browser automation, document parsing, research and dataset size can raise usage. Repeat the measurement on your PC:

```powershell
uv run python scripts/measure_memory.py --quickbar
```

For a web-only session without the native UI or tray, use the Uvicorn command above. For real-world usage, compare working sets in Windows Task Manager before and after opening the quick bar with the same indexed folders, excluding the browser.

## Local data and architecture

By default, local files live in `~/.scar/` (`C:\Users\<user>\.scar` on Windows). Set `SCAR_DATA_DIR` before starting Scar to use a different location.

| File | Contents |
| --- | --- |
| `settings.json` | Configured folders, aliases, editor, and system settings. |
| `projects.json` | Registered projects and active project ID. |
| `state.json` | Recent command history, notes, and clipboard history. |
| `files.sqlite3` | Local file index. |
| `todos.sqlite3` | Tasks, reminder times, and Push subscriptions. |
| `conversations.sqlite3` | Conversations and messages. |
| `memory.sqlite3` | Notes and sourced research answers. |
| `graphs/` | Generated graph previews and Obsidian vault ZIPs. |
| `web-push-private.pem` | Private key for browser Push notifications. |

`main.py` exposes the local FastAPI service and serves the interface in `static/`. `app/engine.py` parses commands, `app/actions.py` runs actions, `app/projects.py` stores projects, and `skills/` registers slash commands. `launcher.py` starts the server, Windows tray, and quick bar. Tests are in `tests/`.

Version 0.2.0 also stores automation, plan, extension, knowledge graph, content index, timeline and move-journal SQLite databases; see [feature details](docs/0.2.0-local.md).

## Security and releases

Pull requests run tests, dependency review, and CodeQL. Dependabot proposes weekly dependency and GitHub Actions updates. Publishing a `v*` tag builds a Windows release after tests and an executable startup check. Each release contains `Scar.exe` and `SHA256SUMS.txt`.

The server accepts local requests and checks their origin; do not expose it on a network. File operations stay within configured locations. Sensitive operations show a confirmation where the specific command provides one. Git mutations, including `git push` and advanced `git commit` variants, require confirmation. Web search and translation may send queries or content to external services; browser Push depends on the browser's infrastructure.

To run the test suite from source in PowerShell:

```powershell
uv sync --group dev
New-Item .tmp -ItemType Directory -Force | Out-Null
uv run python -m pytest -q
```

Before tagging a new release, update the version in `pyproject.toml` and `uv.lock`, run the tests, and tag the intended commit.

## Troubleshooting

| Situation | Check |
| --- | --- |
| A new button does not appear after updating | Exit the old Scar instance through its tray menu, restart, and reload the page with **Ctrl+F5**. A second `launcher.py` run may just reopen the old instance. |
| The local page does not open | Check that Scar is running and that another program is not using port `8765`. |
| A registered project is invalid | Check that the directory exists and has `.git` at its root; edit the registration if its location changed. |
| `git status` says there is no active project | Open **Projects** and select a valid repository. |
| A file command cannot find a folder | Check `settings.json` or add the folder with `watch <path>`. Project registration does not index the folder. |
| `open code` fails | Add the VS Code `code` command to `PATH` or change `editor` in `settings.json`. |
| `/browser` fails to start | Install Chrome or, when running from source, run `uv run playwright install chromium`. |
| A reminder does not appear | Keep Scar running, resume alerts, and allow browser notifications. |

## License

Scar is licensed under the [MIT License](LICENSE). Keep the copyright and license notice when redistributing the software.

