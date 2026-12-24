# Installation and Setup Guide

This guide covers setting up `fakturama-image-to-cash` safely on Windows 10/11 using a **disposable Fakturama workspace** so production accounting data is never touched.

---

## 1. Prerequisites

| Requirement | Supported Version / Details |
|---|---|
| Operating System | Windows 10 or Windows 11 (Windows UI Automation is required) |
| Python | Python 3.9+ (tested locally on Python `3.12.10`) |
| Fakturama | Fakturama `2.2.0` desktop installation (default: `C:\Program Files\Fakturama2\Fakturama.exe`) |
| LLM API Access | Groq API key (`GROQ_API_KEY`) for default model `openai/gpt-oss-120b` (or optional `ANTHROPIC_API_KEY`) |
| OCR Engine | `easyocr` (installed via `requirements.txt`; downloads models on first run) or optional Tesseract binary |

---

## 2. Python Virtual Environment & Package Installation

Run from the repository root (`fakturama-image-to-cash/`):

```powershell
# Create virtual environment
python -m venv .venv

# Activate virtual environment (PowerShell)
.\.venv\Scripts\Activate.ps1

# Install dependencies
pip install -r requirements.txt

# Install the f2c package in editable mode (registers f2c.exe CLI)
pip install -e .
```

---

## 3. Environment Configuration (`.env`)

Copy `.env.example` to `.env` and populate your local values:

```powershell
Copy-Item .env.example .env
```

Example `.env` template (never commit `.env` or real API keys):

```dotenv
# --- Extraction ---
F2C_PROVIDER=groq
GROQ_API_KEY=<your-groq-api-key>
F2C_MODEL=openai/gpt-oss-120b
F2C_EXTRACTION_MODE=ocr
# F2C_OCR_ENGINE=auto

# --- Target Application ---
F2C_FAKTURAMA_EXE=C:\Program Files\Fakturama2\Fakturama.exe

# Point strictly to a DISPOSABLE workspace, NEVER your production workspace!
F2C_WORKSPACE=D:\Fakturama2-Disposable-Test
```

| Variable | Default | Purpose |
|---|---|---|
| `F2C_PROVIDER` | `groq` | LLM provider (`groq` or `anthropic`) |
| `GROQ_API_KEY` | *(required for groq)* | API key for Groq chat-completions |
| `F2C_MODEL` | `openai/gpt-oss-120b` | Model used for structured tool-call extraction |
| `F2C_EXTRACTION_MODE` | `ocr` | `ocr` (EasyOCR + text LLM) or `vision` (multimodal) |
| `F2C_OCR_ENGINE` | `auto` | `auto`, `easyocr`, or `tesseract` |
| `F2C_FAKTURAMA_EXE` | *(unset)* | Path to `Fakturama.exe` |
| `F2C_WORKSPACE` | `~/Fakturama2` | Fakturama workspace folder containing `Database/` |

---

## 4. Isolating a Safe Disposable Fakturama Workspace

Fakturama stores Eclipse workbench preferences (including which workspace folder to open) in its `-data` metadata directory (default `%USERPROFILE%\.fakturama2`). Launching bare `Fakturama.exe` opens your default/production workspace.

To guarantee **complete isolation** from production data:

1. Create two disposable directories, e.g. `D:\Fakturama2-Disposable-Meta` and `D:\Fakturama2-Disposable-Test`.
2. Launch Fakturama explicitly with `-data`:
   ```powershell
   & "C:\Program Files\Fakturama2\Fakturama.exe" -data D:\Fakturama2-Disposable-Meta
   ```
3. On first launch, choose `D:\Fakturama2-Disposable-Test` as the workspace directory.
4. Close Fakturama gracefully once and reopen it so HSQLDB checkpoints the initial Liquibase schema into `D:\Fakturama2-Disposable-Test\Database\Database.script`.
5. Confirm the main window title bar reads:
   ```text
   Fakturama - D:\Fakturama2-Disposable-Test
   ```
6. Ensure `.env` has `F2C_WORKSPACE=D:\Fakturama2-Disposable-Test`.

---

## 5. Verify Setup with `f2c doctor`

```powershell
.\.venv\Scripts\f2c.exe doctor
```

Expected healthy output:
- `ok` for `pydantic`, `yaml`, `uiautomation`, `comtypes`, `win32api`, `PIL`, `mss`, `cv2`, `numpy`, `requests`, `easyocr`, `tkinter`.
- `executable` pointing to `Fakturama.exe`.
- `workspace` and `database` pointing to your **disposable** `Database.script`.
- `selectors`: `115 logical controls, 235 strategies`.
- Final line: `ready`.
