# Windows Tasks

Windows utility app for small maintenance tasks.

## Current Tasks

- Clear the Windows icon cache
- Uninstall all pip packages from the current Python interpreter except pip itself
- Preview and remove empty directories beneath a folder you choose

## Requirements

- Python 3.10+
- Windows for task behavior
- Dependencies from `requirements.txt`

## Install

```bash
python setup.py --venv
```

Or manually:

```bash
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

## Run

```bash
python windows-tasks.py
```

On Windows, opening `windows-tasks.py` uses the first `python` on `PATH` through
its shebang. Install the requirements into that interpreter; it also needs a
Python installation with Tk support.

To remove empty directories, choose a folder and preview the paths first. The app
shows paths that are empty now or become empty after their empty children are
removed. It skips links, junctions, and nested Git checkouts. It never removes
the chosen folder or any files. The Remove button asks for confirmation and
rechecks the preview before using non-recursive directory removal. If the folder
changes, scan again. Choose a narrower folder if more than 1,000 paths qualify.
The task is built into `windows-tasks.py`; the main script needs no companion
module to launch.

Some tasks may require administrator privileges. Review the UI text before running destructive maintenance actions.
