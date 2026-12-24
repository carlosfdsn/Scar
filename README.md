# Scar

**Documentation:** English | [Português (Brasil)](README.pt-BR.md)

Scar is a deterministic, local command companion with a web interface. It uses FastAPI, a rule parser, and local tools, without an LLM or paid API. It runs on your own machine and listens on `127.0.0.1`.

## Install on Windows

Download `Scar.exe` and `SHA256SUMS.txt` from the [latest release](https://github.com/carlosfdsn/scar/releases/latest). Verify the executable's SHA-256 checksum, then run it. Scar opens `http://127.0.0.1:8765` in your default browser and stays in the Windows notification area. Its menu has **Open**, **Pause alerts**, and **Exit**. Opening Scar again brings up the existing interface instead of starting another instance. If another program uses port 8765, close that program before starting Scar.

The executable does not require Python. In **Settings**, you can turn on **Start with Windows**; it is off by default and can be turned off at any time. This user-level option starts Scar in the tray without opening the browser. If you move `Scar.exe`, turn the option off and on again to update its path. Pausing alerts hides in-page notices and holds due browser push reminders until you resume; indexing continues. The `/browser` command uses an installed Chrome browser. To use Playwright's own browser instead, install Chromium as described below. Data and settings are stored in `~/.scar/`.

### Quick bar

Press **Ctrl+Alt+S** to show the quick bar, or choose **Quick bar** from Scar's tray menu. Type part of a file name to search the existing index of configured folders. Select a result and press Enter to open its containing folder; the file itself is never run by search. Start with `>` to run an existing Scar command, for example `> status` or `> find report`. Commands that require approval show a separate **Confirm** button. Use Up and Down to move through results and Ctrl+Shift+C to copy the selected path. Escape hides the bar.

Change the shortcut in **Settings → Quick bar shortcut** using two or three of Ctrl, Alt, and Shift plus Space, a letter, a digit, or F1-F12. If Windows reports that another app uses the combination, Scar keeps the previous shortcut. The global shortcut uses Windows hotkey registration and does not monitor other keystrokes. The quick bar is available when Scar starts through `Scar.exe` or `launcher.py` on Windows; running Uvicorn directly provides only the web interface.

## Run from source

Requires Python 3.11 or newer and [uv](https://docs.astral.sh/uv/).

```powershell
uv sync
uv run python launcher.py
```

Scar opens [http://127.0.0.1:8765](http://127.0.0.1:8765). Enter `help` to see common commands. On Windows, close Scar through the tray menu. You can still use `uv run uvicorn main:app --host 127.0.0.1 --port 8765` to run only the local API without the tray. If Chrome is unavailable and you want to use `/browser`, run `uv run playwright install chromium`.

After updating the source, exit the previous Scar instance from the tray before starting it again. If one is already running, `launcher.py` only opens that instance's interface.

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

## File indexing and configuration

Settings, command history, and the SQLite file index live in `~/.scar/`. Configure indexed folders, aliases, and the editor in `~/.scar/settings.json`. The default folders are Downloads, Documents, Desktop, Projects, and Backups. Scar indexes them in the background at startup, watches for changes, and reconciles the index every five minutes. Use `watch <folder>` to add a folder while Scar is running. `remind` timers last only while Scar is running.

## Web research and browser reading

`/web <question>` searches public results, opens source pages, and selects relevant passages without an LLM. Answers include clickable sources. Scar asks for clarification when a location is ambiguous and reports when sources do not confirm all details. Searches can take a few seconds. The search combines related queries, tries an alternative search engine when needed, and prioritizes official documentation for known topics.

The interface language also controls `/web`. In Portuguese, English passages are translated with a free translation service; if translation fails, Scar reports the failure and retains the source links. An identical `/web` question in the same language reuses a recent local answer for 15 minutes for news or current conditions, or 6 hours for other questions. Scar searches again after that period.

For read-only browser automation, use `/browser title <url>`, `/browser text <url>`, `/browser links <url>`, or `/browser screenshot <url>`. To select part of a page, use `/browser text <url> | <CSS selector>`.

## Tasks, notifications, and conversations

The **Tasks** button opens a task manager where you can create, edit, delete, and complete tasks, and assign multiple times to each task. `/todo`, `/todo edit`, `/todo done`, `/todo undo`, and `/todo rem` are also available. Tasks are stored in `~/.scar/todos.sqlite3`.

The notifications button registers the browser for Web Push. Alerts may appear with the page closed if Scar remains running and the browser allows background activity.

Use **New conversation** to start a separate chat. The **Conversations** list restores previous chats after a restart. You can delete an individual conversation after confirmation. Chats are stored in `~/.scar/conversations.sqlite3`. Sidebar settings include language, system/light/dark theme, command steps, cursor glow, and animations; these preferences are stored in the browser.

## Local memory and explanatory graphs

Use `remember <term>` (`memoria <termo>`) to search saved notes and sourced `/web` answers. Memory is stored in `~/.scar/memory.sqlite3`; older notes from `state.json` are imported at startup. This memory organizes explicit information and does not train a model or infer new facts.

`/create-graph javascript` researches three aspects of a topic and creates an Obsidian vault ZIP with an entry note, concept and source notes, tags, and internal links. `/create-graph C:\path\to\folder` analyzes a configured folder and creates notes for up to 2,000 files or directories, including inferred roles and relationships. An interactive D3 preview appears in the conversation. Download the ZIP, extract it, and open the extracted folder as an Obsidian vault. Generated ZIPs are stored in `~/.scar/graphs/`.

## Projects, Git, and backups

Click **Projects** in the sidebar to register a project with a **Name** and **Path**. The directory must already exist and contain `.git`; for example, `C:\path\to\repo`. Scar requires unique names and shows whether each path remains a valid Git repository. You can edit or remove a registration in the same panel. Click **Select** to make a project active. Registrations and the active selection are stored in `~/.scar/projects.json` (or under `SCAR_DATA_DIR` if set).

The active project appears at the top of the interface. Click **Leave** beside its name or on its card in **Projects** to clear the active selection without deleting the registration. Click **Select** to use it again. Git commands report an error when there is no valid active project.

Once selected, type Git commands in the main command box, such as `git status`, `git diff`, `git log --oneline -5`, and `git push`. They run with the active project directory as their working directory; do not append a project name or path. `status` alone reports computer status, while `git status` reports repository status. `git pull` without arguments requests confirmation and uses `--ff-only`.

`git commit` inspects changed files and new Python symbols, proposes a Conventional Commits message, and previews the files to include. Use `git commit --message "feat: improve search"` to supply a message. Confirm the preview to create a local commit; push separately. Scar excludes common secret filenames, refuses conflicts and already staged changes, and requires a fresh preview if files change before confirmation.

`backup <project>` still creates a timestamped ZIP in the configured Backups folder. It looks up a folder by name in configured folders and does not use the active project selection.

## Extend Scar

Slash commands live in `skills/`. Add a Python file defining a function that takes `(query, engine)` and is decorated with `@skill("name")`. Files in that directory load at startup.

## Security and releases

Pull requests run tests, dependency review, and CodeQL. Dependabot proposes weekly dependency and GitHub Actions updates. Publishing a `v*` tag builds a Windows release after tests and an executable startup check. Each release contains `Scar.exe` and `SHA256SUMS.txt`. To publish a version, update `version` in `pyproject.toml`, commit it, and create the matching tag, for example `v0.1.1`.

## License

Scar is licensed under the [MIT License](LICENSE). Keep the copyright and license notice when redistributing the software.

