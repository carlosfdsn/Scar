"""Small native search and command window, backed by Scar's local API."""

from __future__ import annotations

import json
import locale
import os
import queue
import threading
import tkinter as tk
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import ProxyHandler, Request, build_opener


BG, PANEL, TEXT, MUTED, ACCENT = "#111014", "#211e23", "#f4f0ed", "#aea4a8", "#f42635"


def request_api(base_url: str, path: str, payload: dict | None = None) -> dict:
    body = json.dumps(payload).encode("utf-8") if payload is not None else None
    request = Request(base_url + path, data=body,
                      headers={"Content-Type": "application/json"} if body is not None else {})
    try:
        with build_opener(ProxyHandler({})).open(request, timeout=45 if body else 5) as response:
            return json.load(response)
    except HTTPError as error:
        try:
            detail = json.load(error).get("detail", str(error))
        except (ValueError, OSError):
            detail = str(error)
        raise RuntimeError(detail) from error


def display_item(item) -> str:
    if isinstance(item, dict):
        return str(item.get("title") or item.get("path") or item.get("name") or item)
    return str(item)


class QuickBar:
    def __init__(self, settings, open_browser, base_url: str):
        self.settings = settings
        self.open_browser = open_browser
        self.base_url = base_url
        system_language = locale.getlocale()[0] or ""
        self.language = "pt" if system_language.lower().startswith("pt") else "en"
        self.pt = self.language == "pt"
        self.events: queue.Queue = queue.Queue()
        self.rows: list[dict] = []
        self.mode = "files"
        self.search_id = 0
        self.command_id = 0
        self.search_timer = None
        self.confirm_token: str | None = None
        self.conversation_id: str | None = None

        self.root = tk.Tk()
        self.root.withdraw()
        self.window = tk.Toplevel(self.root)
        self.window.withdraw()
        self.window.title("Scar · Barra rápida" if self.pt else "Scar · Quick bar")
        self.window.configure(bg=BG)
        self.window.resizable(False, False)
        self.window.attributes("-topmost", True)
        self.window.protocol("WM_DELETE_WINDOW", self.hide)
        self.window.bind("<Escape>", lambda _: self.hide())

        body = tk.Frame(self.window, bg=BG, padx=18, pady=16)
        body.pack(fill="both", expand=True)
        tk.Label(body, text="SCAR", bg=BG, fg=ACCENT, font=("Segoe UI", 12, "bold")).pack(anchor="w")
        hint = "Nome do arquivo ou > comando" if self.pt else "File name or > command"
        tk.Label(body, text=hint, bg=BG, fg=MUTED, font=("Segoe UI", 10)).pack(anchor="w", pady=(2, 12))
        self.input = tk.Entry(body, bg=PANEL, fg=TEXT, insertbackground=TEXT,
                              relief="flat", font=("Segoe UI", 16), borderwidth=10)
        self.input.pack(fill="x")
        self.input.bind("<KeyRelease>", self._on_type)
        self.input.bind("<Return>", lambda _: self._submit())
        self.input.bind("<Down>", self._focus_results)

        self.status = tk.StringVar(value=hint)
        tk.Label(body, textvariable=self.status, bg=BG, fg=MUTED,
                 anchor="w", justify="left", wraplength=660,
                 font=("Segoe UI", 10)).pack(fill="x", pady=(11, 8))
        self.list = tk.Listbox(body, bg=PANEL, fg=TEXT, selectbackground=ACCENT,
                               selectforeground="white", activestyle="none", relief="flat",
                               font=("Segoe UI", 10), height=8)
        self.list.pack(fill="both", expand=True)
        self.list.bind("<Double-Button-1>", lambda _: self._open_folder())
        self.list.bind("<Return>", lambda _: self._open_folder())

        actions = tk.Frame(body, bg=BG)
        actions.pack(fill="x", pady=(12, 0))
        self.primary = self._button(actions, "Abrir pasta" if self.pt else "Open folder", self._submit)
        self.primary.pack(side="left")
        self._button(actions, "Copiar caminho" if self.pt else "Copy path", self._copy_path).pack(side="left", padx=8)
        self.confirm_button = self._button(actions, "Confirmar" if self.pt else "Confirm", self._confirm)
        self.cancel_button = self._button(actions, "Cancelar" if self.pt else "Cancel", self._cancel_confirm)
        self._button(actions, "Abrir Scar" if self.pt else "Open Scar", open_browser).pack(side="right")
        self.root.after(60, self._poll)

    def _button(self, parent, label, action):
        return tk.Button(parent, text=label, command=action, bg=PANEL, fg=TEXT,
                         activebackground=ACCENT, activeforeground="white",
                         relief="flat", padx=12, pady=6, font=("Segoe UI", 9))

    def request_show(self) -> None:
        self.events.put(("show", None))

    def request_stop(self) -> None:
        self.events.put(("stop", None))

    def run(self) -> None:
        self.root.mainloop()

    def hide(self) -> None:
        self.window.withdraw()

    def _show(self) -> None:
        width, height = 720, 380
        x = (self.window.winfo_screenwidth() - width) // 2
        y = max(50, self.window.winfo_screenheight() // 5)
        self.window.geometry(f"{width}x{height}+{x}+{y}")
        self.window.deiconify()
        self.window.lift()
        self.window.after(20, self.input.focus_force)
        self.input.select_range(0, "end")

    def _poll(self) -> None:
        try:
            while True:
                kind, payload = self.events.get_nowait()
                if kind == "stop":
                    self.root.quit()
                    return
                if kind == "show":
                    self._show()
                elif kind == "search" and payload[0] == self.search_id:
                    self._show_search(payload[1])
                elif kind == "command" and payload[0] == self.command_id:
                    self._show_command(payload[1])
        except queue.Empty:
            pass
        self.root.after(60, self._poll)

    def _on_type(self, event) -> None:
        if event.keysym in {"Return", "Escape", "Up", "Down"}:
            return
        if self.search_timer is not None:
            self.root.after_cancel(self.search_timer)
        self.search_id += 1
        self.confirm_token = None
        self._set_confirm_buttons(False)
        value = self.input.get().strip()
        self.mode = "command" if value.startswith(">") else "files"
        self.primary.configure(text=("Executar" if self.pt else "Run") if self.mode == "command"
                               else ("Abrir pasta" if self.pt else "Open folder"))
        self.list.delete(0, "end")
        self.rows = []
        if self.mode == "command":
            self.status.set("Enter executa o comando existente." if self.pt else "Enter runs an existing command.")
        elif value:
            self.status.set("Buscando…" if self.pt else "Searching…")
            token = self.search_id
            self.search_timer = self.root.after(180, lambda: self._search(value, token))
        else:
            self.status.set("Digite um nome de arquivo." if self.pt else "Type a file name.")

    def _search(self, value: str, token: int) -> None:
        def work():
            try:
                result = request_api(self.base_url, "/api/quick-search?" + urlencode({"q": value}))
                self.events.put(("search", (token, result)))
            except (OSError, RuntimeError, ValueError) as error:
                self.events.put(("search", (token, {"error": str(error)})))
        threading.Thread(target=work, name="scar-quick-search", daemon=True).start()

    def _show_search(self, result: dict) -> None:
        if "error" in result:
            self.status.set(result["error"])
            return
        self.rows = result.get("results", [])[:30]
        for row in self.rows:
            self.list.insert("end", f"{row['name']}  ·  {row['folder']}")
        if self.rows:
            self.list.selection_set(0)
        count = len(self.rows)
        self.status.set(f"{count} resultado(s). Enter abre a pasta, sem executar o arquivo." if self.pt
                        else f"{count} result(s). Enter opens the folder without running the file.")

    def _focus_results(self, _event):
        if self.rows:
            self.list.focus_set()
            self.list.selection_set(0)
            return "break"
        return None

    def _selected_row(self) -> dict | None:
        selected = self.list.curselection()
        if not selected or not self.rows:
            return None
        return self.rows[selected[0]]

    def _open_folder(self) -> None:
        if self.mode != "files":
            return
        row = self._selected_row()
        if row is None:
            return
        try:
            folder = Path(row["path"] if row["kind"] == "folder" else row["folder"])
            allowed = self.settings.allowed(folder)
            if not allowed.is_dir():
                raise ValueError("Folder is no longer available.")
            os.startfile(str(allowed))
            self.hide()
        except (OSError, ValueError) as error:
            self.status.set(str(error))

    def _copy_path(self) -> None:
        row = self._selected_row()
        if not row:
            return
        path = row.get("path") or display_item(row)
        self.root.clipboard_clear()
        self.root.clipboard_append(path)
        self.status.set("Caminho copiado." if self.pt else "Path copied.")

    def _submit(self) -> None:
        if self.mode == "files":
            self._open_folder()
            return
        command = self.input.get().strip()[1:].strip()
        if not command:
            return
        self.command_id += 1
        token = self.command_id
        self.status.set("Executando…" if self.pt else "Running…")
        self.list.delete(0, "end")
        self.rows = []
        self._set_confirm_buttons(False)
        def work():
            try:
                result = request_api(self.base_url, "/api/command", {"command": command, "language": self.language})
            except (OSError, RuntimeError, ValueError) as error:
                result = {"ok": False, "message": str(error)}
            self.events.put(("command", (token, result)))
        threading.Thread(target=work, name="scar-quick-command", daemon=True).start()

    def _show_command(self, result: dict) -> None:
        self.status.set(str(result.get("message", ""))[:500])
        self.conversation_id = result.get("conversation_id", self.conversation_id)
        self.confirm_token = result.get("confirm")
        self._set_confirm_buttons(self.confirm_token is not None)
        self.list.delete(0, "end")
        items = result.get("items") or result.get("options") or []
        if isinstance(items, dict):
            items = [f"{key}: {value}" for key, value in items.items()]
        self.rows = [{"path": display_item(item)} for item in items[:30]]
        for row in self.rows:
            self.list.insert("end", row["path"][:500])

    def _set_confirm_buttons(self, visible: bool) -> None:
        if visible:
            self.confirm_button.pack(side="left", padx=8)
            self.cancel_button.pack(side="left")
        else:
            self.confirm_button.pack_forget()
            self.cancel_button.pack_forget()

    def _confirm(self) -> None:
        if not self.confirm_token:
            return
        token, conversation_id = self.confirm_token, self.conversation_id
        self.confirm_token = None
        self._set_confirm_buttons(False)
        self.command_id += 1
        request_id = self.command_id
        self.status.set("Confirmando…" if self.pt else "Confirming…")
        def work():
            try:
                result = request_api(self.base_url, "/api/confirm", {"token": token, "conversation_id": conversation_id})
            except (OSError, RuntimeError, ValueError) as error:
                result = {"ok": False, "message": str(error)}
            self.events.put(("command", (request_id, result)))
        threading.Thread(target=work, name="scar-quick-confirm", daemon=True).start()

    def _cancel_confirm(self) -> None:
        self.confirm_token = None
        self._set_confirm_buttons(False)
        self.status.set("Ação cancelada." if self.pt else "Action canceled.")
