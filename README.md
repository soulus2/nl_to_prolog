# Prologger

Turn simple natural language statements into Prolog facts and answer basic questions.

## Requirements

- Python 3.9+ (includes Tkinter on most installs)
- Optional: `pyinstaller` for building executables

## Run

```bash
python main.py
```

## Usage examples

Statements:
- `Bear is an animal`
- `Dogs and cats are animals`
- `Cats love fish and milk`
- `My friends are Alice, Bob, Carol`

Questions:
- `What is a bear`
- `Who are animals`
- `What do cats love`
- `Who loves fish`
- `Who are my friends`

Facts are stored in `facts.pl`. The sidebar shows all facts and supports import/export.

## Build executables (Windows/Linux/macOS)

```bash
python -m pip install -r requirements.txt
pyinstaller --onefile --noconsole --icon icon.ico --add-data "icon.png;." --add-data "icon.ico;." main.py
```

The executable will be created in `dist/`.

Notes:
- On macOS/Linux, use a colon instead of a semicolon in `--add-data`:
  `--add-data "icon.png:." --add-data "icon.ico:."`
- The app uses `icon.png` for the window icon and `icon.ico` for the Windows executable.
