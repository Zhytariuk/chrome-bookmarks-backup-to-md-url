# Chrome Bookmarks Backup to `.md` & `.url`

> **Українська версія:** [README.md](README.md)

A pure-Python CLI tool for **additive synchronization** of selected Google Chrome bookmark folders into a local Windows folder structure in two formats at once:
- `.url` — standard Windows Internet Shortcuts (`[InternetShortcut]`) for instant filename search (e.g., Everything) and double-click opening in your browser;
- `.md` — UTF-8 Markdown notes with YAML frontmatter (`title`, `url`, `date_added`, `source`) for knowledge bases and AI tools.

> Detailed design, sync behavior, and roadmap: [docs/PRD.md](docs/PRD.md) (in Ukrainian).

## Key Feature: Additive Sync (Why It Exists)
Google Chrome's cloud bookmark sync has a practical limit of around ~100,000 bookmarks. When a library grows past 200,000+ items, cloud sync stops working reliably.

This tool uses **additive one-way synchronization (`Chrome → Disk`)**: it adds new bookmarks and updates existing ones, **and never deletes** already-exported files on disk. That lets you safely offload bookmark folders to your local archive and then remove them from Chrome to stay under the ~100k sync limit without losing any saved links.

## Requirements
- Windows 10 / 11
- Python 3.10+ (standard library only — zero third-party runtime dependencies)

## Quick Start

Interactive mode (prompts for the folder name):
```powershell
python sync_bookmarks.py
```

List available folders in Chrome:
```powershell
python sync_bookmarks.py --list-folders
```

Safe simulation without writing files (`--dry-run`):
```powershell
python sync_bookmarks.py --folder "Bookmarks bar" --dry-run
```

Export specific folders into `D:\Chrome_Archive`:
```powershell
python sync_bookmarks.py --folder "Bookmarks bar"
python sync_bookmarks.py --folder "Other bookmarks"
```

Select a different Chrome profile (e.g., `Profile 1`) or custom output folder:
```powershell
python sync_bookmarks.py --folder "AI" --profile "Profile 1" --output "D:\Chrome_Archive"
```

## CLI Options

| Flag | Description | Default |
| --- | --- | --- |
| `-f`, `--folder` | Exact Chrome folder name (case-insensitive) | Interactive prompt |
| `-o`, `--output` | Output directory on disk | `D:\Chrome_Archive` |
| `-p`, `--profile` | Chrome profile directory name | `Default` |
| `-b`, `--bookmarks-file` | Explicit path to Chrome `Bookmarks` JSON file | Auto-detect in `%LOCALAPPDATA%` |
| `-l`, `--list-folders` | Print Chrome folder tree and exit | — |
| `--max-depth` | Maximum tree depth for `--list-folders` | `3` |
| `-n`, `--dry-run` | Simulate sync without creating or modifying files | Disabled |
| `--all-matches` | Export all matching folders when names collide without prompting | Disabled |
| `-V`, `--version` | Show script version | — |

## Project Structure

```text
├── docs/
│   └── PRD.md                 # Requirements, sync logic, and roadmap
├── tests/
│   ├── fixtures/
│   │   └── sample_bookmarks.json
│   └── test_sync_bookmarks.py # Unit tests (unittest)
├── sync_bookmarks.py          # Core CLI script
├── CHANGELOG.md               # Version history
├── LICENSE                    # MIT License
├── README.md                  # Ukrainian README
└── README.en.md               # English README
```

## Testing

```powershell
python -m unittest discover -s tests -v
```

## Roadmap
- **v0.1.0** — Core additive CLI sync script, Windows path & filename safety, unit tests.
- **v0.2.0** — Skip unchanged files optimization, batch export from a folder list, and `.bat` launcher.
- **v0.3.0** — Windows desktop GUI frontend built on top of the Python backend.

## License
Distributed under the [MIT License](LICENSE).
