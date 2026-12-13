# trAIning — Genetic Algorithm-Based Injury Risk Assessment & Training Optimization System

A web application built for **CSC171 (Introduction to Artificial Intelligence)** that uses a **Genetic Algorithm (GA)** to generate personalized daily or 7-day training routines for dancers and athletes—maximizing performance goals while keeping predicted injury risk safe given past injuries, current soreness, fatigue, and illness.

> **Disclaimer:** This system is an academic AI decision-support tool, not medical advice. It does not diagnose medical conditions or replace guidance from a licensed physician or physical therapist.

---

## Project Structure

```text
CSC171-Training-Optimization-System/
├── app.py                  # Flask entry point & routes
├── requirements.txt        # Python dependencies
├── static/
│   └── css/
│       └── style.css       # Application styles
└── templates/
    ├── base.html           # Base HTML layout
    └── index.html          # Homepage
└── tests/                  # test_ga.py (demo), test_engine.py (safety tests)
```

---

## Prerequisites

- **Python 3.10+** (tested on Python 3.14)
- **Git** (optional, for cloning)

---

## Setup & Installation

### 1. Open the project folder
```powershell
cd path\to\CSC171-Training-Optimization-System
```

### 2. Create a virtual environment
```powershell
python -m venv .venv
```
*(If `python` is not in your `PATH`, use the full path to your Python executable, e.g. `& "C:\Users\ASUS\AppData\Local\Python\bin\python.exe" -m venv .venv`.)*

### 3. Activate the virtual environment

- **Windows (PowerShell):**
  ```powershell
  .\.venv\Scripts\Activate.ps1
  ```
  > If PowerShell blocks script execution, run this once and try activating again:
  > ```powershell
  > Set-ExecutionPolicy -Scope CurrentUser RemoteSigned
  > ```

- **Windows (Command Prompt):**
  ```cmd
  .venv\Scripts\activate.bat
  ```

- **macOS / Linux:**
  ```bash
  source .venv/bin/activate
  ```

### 4. Install dependencies
```powershell
pip install -r requirements.txt
```

---

## Running the App

With `.venv` activated, start the development server:

```powershell
flask --app app run --debug
```

Then open your browser and visit:
```text
http://127.0.0.1:5000
```

Press `Ctrl + C` in the terminal to stop the server.
