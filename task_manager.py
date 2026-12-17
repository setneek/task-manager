"""Task Manager - a small desktop app built with python, tkinter and SQLite."""


import sqlite3
import tkinter as tk
from dataclasses import dataclass
from datetime import date, datetime
from pathlib import Path
from tkinter import messagebox, ttk
from typing import List, Optional, Tuple


DB_FILE = Path(__file__).with_name("tasks.db")
PRIORITIES = ("High", "Medium", "Low")
STATUS_FILTERS = ("All", "Pending", "Done")
MAX_TITLE_LENGTH = 100
DATE_FORMAT = "%Y-%m-%d"
MIN_YEAR = 2000


@dataclass
class Task:
    id: int
    title: str
    priority: str
    due_date: Optional[str]
    done: bool


def validate_task_input(
    title: str, priority: str, due_date: str
) -> Tuple[str, str, Optional[str]]:
    """Return cleaned (title, priority, due_date) or raise ValueError."""
    title = title.strip()
    if not title:
        raise ValueError("The title must not be empty.")
    
    if len(title) > MAX_TITLE_LENGTH:
        raise ValueError(f"The title may have at most {MAX_TITLE_LENGTH} characters.")

    if priority not in PRIORITIES:
        raise ValueError("Please choose a valid priority.")

    due_date = due_date.strip()
    # strip() removes leading and trailing whitespaces
    if not due_date:
        return title, priority, None
    try:# strptime converts the text into a real date (raises ValueError if invalid)
        parsed = datetime.strptime(due_date, DATE_FORMAT)
    except ValueError:
        raise ValueError("Please enter the date as YYYY-MM-DD (e.g. 2026-12-31).")
    if parsed.year < MIN_YEAR:
        raise ValueError("Please enter a Gregorian date (e.g. 2026-12-31).")
    # strftime turns the date back into standard text, e.g. 2026-01-05
    return title, priority, parsed.strftime(DATE_FORMAT)


class TaskRepository:
    # Database layer: all SQL queries are in this class.

    def __init__(self, db_path=DB_FILE):
        self._conn = sqlite3.connect(db_path)
        # lets us write row["title"] instead of row[1]
        self._conn.row_factory = sqlite3.Row
        self._create_table()

    def _create_table(self) -> None:
        with self._conn:
            self._conn.execute(
                """
                CREATE TABLE IF NOT EXISTS tasks (
                    id       INTEGER PRIMARY KEY AUTOINCREMENT,
                    title    TEXT    NOT NULL,
                    priority TEXT    NOT NULL,
                    due_date TEXT,
                    done     INTEGER NOT NULL DEFAULT 0
                )
                """
            )

    def add(self, title: str, priority: str, due_date: str) -> int:
        title, priority, due = validate_task_input(title, priority, due_date)
        with self._conn:
            cursor = self._conn.execute(
                "INSERT INTO tasks (title, priority, due_date) VALUES (?, ?, ?)",
                (title, priority, due),
            )
        return cursor.lastrowid

    def update(self, task_id: int, title: str, priority: str, due_date: str) -> None:
        title, priority, due = validate_task_input(title, priority, due_date)
        with self._conn:
            self._conn.execute(
                "UPDATE tasks SET title = ?, priority = ?, due_date = ? WHERE id = ?",
                (title, priority, due, task_id),
            )

    def delete(self, task_id: int) -> None:
        with self._conn:
            self._conn.execute("DELETE FROM tasks WHERE id = ?", (task_id,))

    def toggle_done(self, task_id: int) -> None:
        with self._conn: # one transaction: everything is saved, or nothing
            self._conn.execute("UPDATE tasks SET done = 1 - done WHERE id = ?", (task_id,))

    def list_tasks(self, search: str = "", status: str = "All") -> List[Task]:
        query = "SELECT id, title, priority, due_date, done FROM tasks WHERE 1 = 1"
        params: list = []
        if search.strip():
            query += " AND title LIKE ?"
            params.append(f"%{search.strip()}%")
        if status == "Pending":
            query += " AND done = 0"
        elif status == "Done":
            query += " AND done = 1"
        # pending tasks first, then by due date (no date last), then by priority.
        query += """
            ORDER BY done ASC,
                     due_date IS NULL ASC,
                     due_date ASC,
                     CASE priority WHEN 'High' THEN 0 WHEN 'Medium' THEN 1 ELSE 2 END
        """
        rows = self._conn.execute(query, params).fetchall()
        return [
            Task(r["id"], r["title"], r["priority"], r["due_date"], bool(r["done"]))
            for r in rows
        ]

    def close(self) -> None:
        self._conn.close()
        

# GUI: window, widgets and button actions
class TaskManagerApp:
    def __init__(self, root: tk.Tk, repository: TaskRepository):
        self.root = root
        self.repo = repository

        self.title_var = tk.StringVar()
        self.priority_var = tk.StringVar(value=PRIORITIES[1])
        self.due_var = tk.StringVar()
        self.search_var = tk.StringVar()
        self.status_var = tk.StringVar(value=STATUS_FILTERS[0])

        root.title("Task Manager")
        root.geometry("820x580")
        root.minsize(700, 420)
        root.columnconfigure(0, weight=1)
        root.rowconfigure(3, weight=1)

        self._apply_style()
        self._build_header()
        self._build_form()
        self._build_filters()
        self._build_table()
        self._build_buttons()
        self.refresh()

    # widgets
    def _build_form(self) -> None:
        frame = ttk.LabelFrame(self.root, text="Task", padding=10)
        frame.grid(row=1, column=0, sticky="ew", padx=10, pady=(10, 5))
        frame.columnconfigure(1, weight=1)

        ttk.Label(frame, text="Title:").grid(row=0, column=0, sticky="w")
        ttk.Entry(frame, textvariable=self.title_var).grid(
            row=0, column=1, columnspan=3, sticky="ew", padx=5, pady=2
        )

        ttk.Label(frame, text="Priority:").grid(row=1, column=0, sticky="w")
        ttk.Combobox(
            frame, textvariable=self.priority_var, values=PRIORITIES,
            state="readonly", width=12,
        ).grid(row=1, column=1, sticky="w", padx=5, pady=2)

        ttk.Label(frame, text="Due (YYYY-MM-DD):").grid(row=1, column=2, sticky="e")
        ttk.Entry(frame, textvariable=self.due_var, width=14).grid(
            row=1, column=3, sticky="w", padx=5, pady=2
        )

    def _build_filters(self) -> None:
        frame = ttk.Frame(self.root)
        frame.grid(row=2, column=0, sticky="ew", padx=10, pady=5)
        frame.columnconfigure(1, weight=1)

        ttk.Label(frame, text="Search:").grid(row=0, column=0, sticky="w")
        ttk.Entry(frame, textvariable=self.search_var).grid(
            row=0, column=1, sticky="ew", padx=5
        )
        # rebuild the table every time the search text changes
        self.search_var.trace_add("write", lambda *_: self.refresh())

        ttk.Label(frame, text="Status:").grid(row=0, column=2, padx=(10, 0))
        status_box = ttk.Combobox(
            frame, textvariable=self.status_var, values=STATUS_FILTERS,
            state="readonly", width=10,
        )
        status_box.grid(row=0, column=3, padx=5)
        status_box.bind("<<ComboboxSelected>>", lambda _event: self.refresh())

    def _build_table(self) -> None:
        frame = ttk.Frame(self.root)
        frame.grid(row=3, column=0, sticky="nsew", padx=10, pady=5)
        frame.columnconfigure(0, weight=1)
        frame.rowconfigure(0, weight=1)

        columns = ("title", "priority", "due", "status")
        self.tree = ttk.Treeview(frame, columns=columns, show="headings", selectmode="browse")
        for name, heading, width in (
            ("title", "Title", 360),
            ("priority", "Priority", 90),
            ("due", "Due date", 110),
            ("status", "Status", 90),
        ):
            self.tree.heading(name, text=heading)
            self.tree.column(name, width=width, anchor="w")
        self.tree.tag_configure("done", foreground="#2CBC44")
        self.tree.tag_configure("overdue", foreground="#c0392b")
        self.tree.bind("<<TreeviewSelect>>", self._on_select)
        self.tree.grid(row=0, column=0, sticky="nsew")

        scrollbar = ttk.Scrollbar(frame, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=scrollbar.set)
        scrollbar.grid(row=0, column=1, sticky="ns")

    def _build_buttons(self) -> None:
        frame = ttk.Frame(self.root)
        frame.grid(row=4, column=0, sticky="ew", padx=10, pady=(5, 10))
        buttons = (
            ("Add", self.add_task, "TButton"),
            ("Update", self.update_task, "TButton"),
            ("Toggle done", self.toggle_done, "Success.TButton"),
            ("Delete", self.delete_task, "Danger.TButton"),
        )
        for text, command, style_name in buttons:
            ttk.Button(frame, text=text, command=command, style=style_name).pack(
                side="left", padx=(0, 8))

    def _build_header(self) -> None:
        frame = ttk.Frame(self.root)
        frame.grid(row=0, column=0, sticky="ew", padx=10, pady=(15, 5))
        ttk.Label(frame, text="Task Manager", style="Title.TLabel").pack(anchor="w")
        ttk.Label(frame, text="Everything you need to do, in one place.", style="Subtitle.TLabel").pack(anchor="w")

    def _apply_style(self) -> None:
        bg = "#f4f6f8"
        style = ttk.Style()
        style.theme_use("clam")
        self.root.configure(bg=bg)

        style.configure(".", font=("Segoe UI", 10), background=bg)
        style.configure("TLabelframe.Label", font=("Segoe UI", 10, "bold"))
        style.configure("Title.TLabel", font=("Segoe UI", 20, "bold"), foreground="#2c3e50")
        style.configure("Subtitle.TLabel", foreground="#7f8c8d")

        style.configure("Treeview", rowheight=28, background="white", fieldbackground="white")
        style.configure("Treeview.Heading", font=("Segoe UI", 10, "bold"))
        style.map("Treeview", background=[("selected", "#2980b9")], foreground=[("selected", "white")])

        style.configure("TButton", padding=(14, 7), background="#2980b9", foreground="white", borderwidth=0)
        style.map("TButton", background=[("active", "#1f618d"), ("pressed", "#154360")])
        style.configure("Danger.TButton", padding=(14, 7), background="#c0392b", foreground="white", borderwidth=0)
        style.map("Danger.TButton", background=[("active", "#a93226"), ("pressed", "#922b21")])
        style.configure("Success.TButton", padding=(14, 7), background="#27ae60", foreground="white", borderwidth=0)
        style.map("Success.TButton", background=[("active", "#1e8449"), ("pressed", "#196f3d")])

    def refresh(self) -> None:
        """Reload the table from the database using the current filters."""
        self.tree.delete(*self.tree.get_children())
        today = date.today().strftime(DATE_FORMAT)
        for task in self.repo.list_tasks(self.search_var.get(), self.status_var.get()):
            if task.done:
                status, tags = "Done", ("done",)
            elif task.due_date and task.due_date < today:
                status, tags = "Overdue", ("overdue",)
            else:
                status, tags = "Pending", ()

            self.tree.insert(
                "", "end", iid=str(task.id), tags=tags,
                values=(
                    task.title, task.priority, task.due_date or "–", status
                ),
            )

    def _selected_id(self) -> Optional[int]:
        selection = self.tree.selection()
        return int(selection[0]) if selection else None

    def _require_selection(self) -> Optional[int]:
        task_id = self._selected_id()
        if task_id is None:
            messagebox.showinfo("Info", "Please select a task in the list first.")
        return task_id

    def _clear_form(self) -> None:
        self.title_var.set("")
        self.priority_var.set(PRIORITIES[1])
        self.due_var.set("")

    def _on_select(self, _event=None) -> None:
        task_id = self._selected_id()
        if task_id is None:
            return
        title, priority, due, _status = self.tree.item(str(task_id), "values")
        self.title_var.set(title)
        self.priority_var.set(priority)
        self.due_var.set("" if due == "–" else due)

    # buttons
    def add_task(self) -> None:
        try:
            self.repo.add(self.title_var.get(), self.priority_var.get(), self.due_var.get())
        except ValueError as error:
            messagebox.showwarning("Invalid input", str(error))
            return
        self._clear_form()
        self.refresh()

    def update_task(self) -> None:
        task_id = self._require_selection()
        if task_id is None:
            return
        try:
            self.repo.update(
                task_id, self.title_var.get(), self.priority_var.get(), self.due_var.get()
            )
        except ValueError as error:
            messagebox.showwarning("Invalid input", str(error))
            return
        self.refresh()

    def toggle_done(self) -> None:
        task_id = self._require_selection()
        if task_id is None:
            return
        self.repo.toggle_done(task_id)
        self.refresh()

    def delete_task(self) -> None:
        task_id = self._require_selection()
        if task_id is None:
            return
        if messagebox.askyesno("Delete", "Really delete this task?"):
            self.repo.delete(task_id)
            self._clear_form()
            self.refresh()


def main() -> None:
    repository = TaskRepository()
    root = tk.Tk()
    TaskManagerApp(root, repository)

    def on_close() -> None:
        repository.close()
        root.destroy()

    root.protocol("WM_DELETE_WINDOW", on_close)
    root.mainloop()


if __name__ == "__main__":
    main()
