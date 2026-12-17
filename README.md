# Task Manager

A desktop task management application built with Python, Tkinter, and SQLite.

## Features

- Add, update, toggle completion status, and delete tasks with input validation
- Priority levels (`High`, `Medium`, `Low`) with custom sorting (`High` first)
- Optional due dates (`YYYY-MM-DD`, year `2000` and above) with overdue highlighting
- Live search by title and status filtering (`All`, `Pending`, `Done`)
- Local persistence using SQLite (`tasks.db`)

## Tech Stack

- **Language:** Python 3
- **GUI:** Tkinter (`ttk`)
- **Database:** SQLite (`sqlite3`)

  ## Run locally

  ```bash
  python task_manager.py

  The SQLite databases file(tasks.db)is created automatically in the project directory on first run.
