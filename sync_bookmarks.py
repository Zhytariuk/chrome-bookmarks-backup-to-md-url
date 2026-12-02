"""Additive sync of selected Google Chrome bookmark folders to .url and .md files."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sys
from datetime import datetime, timedelta
from pathlib import Path
from typing import Iterator

__version__ = "0.1.0"

DEFAULT_OUTPUT_DIR = Path(r"D:\Chrome_Archive")
DEFAULT_PROFILE = "Default"
MAX_NAME_LENGTH = 70
MAX_WIN_PATH = 240

WINDOWS_RESERVED_NAMES = frozenset(
    {
        "CON",
        "PRN",
        "AUX",
        "NUL",
        *(f"COM{i}" for i in range(1, 10)),
        *(f"LPT{i}" for i in range(1, 10)),
    }
)

_INVALID_CHARS_RE = re.compile(r'[\\/*?:"<>|\x00-\x1f]+')


def configure_stdio() -> None:
    """Ensure UTF-8 console output on Windows when supported."""
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if callable(reconfigure):
            try:
                reconfigure(encoding="utf-8", errors="replace")
            except Exception:
                pass


def get_chrome_bookmarks_path(
    profile: str = DEFAULT_PROFILE,
    bookmarks_file: Path | None = None,
) -> Path:
    """Return the path to the Chrome Bookmarks JSON file."""
    if bookmarks_file is not None:
        return bookmarks_file
    local_app_data = os.environ.get("LOCALAPPDATA", "")
    return Path(local_app_data) / "Google" / "Chrome" / "User Data" / profile / "Bookmarks"


def sanitize_filename(
    name: str,
    fallback: str = "Untitled_Bookmark",
    max_length: int = MAX_NAME_LENGTH,
) -> str:
    """Clean a Chrome item name so it is valid and safe on Windows filesystems."""
    clean = _INVALID_CHARS_RE.sub("-", name or "").strip().rstrip(". -")
    if not clean:
        clean = fallback

    stem = clean.split(".", 1)[0].upper()
    if stem in WINDOWS_RESERVED_NAMES:
        clean = f"_{clean}"

    if len(clean) > max_length:
        clean = clean[:max_length].rstrip(". -")
        if not clean:
            clean = fallback[:max_length]

    return clean


def truncate_with_hash(name: str, max_length: int, seed: str) -> str:
    """Shorten a name to max_length while keeping a short deterministic suffix."""
    if len(name) <= max_length:
        return name
    if max_length < 12:
        return name[:max_length].rstrip(". ") or "item"

    digest = hashlib.sha1(seed.encode("utf-8", errors="replace")).hexdigest()[:6]
    prefix_len = max_length - 7  # "~" + 6 hex chars
    prefix = name[:prefix_len].rstrip(". -")
    if not prefix:
        prefix = name[:prefix_len]
    return f"{prefix}~{digest}".rstrip(". ")


def chrome_time_to_str(chrome_timestamp: str | int | None) -> str:
    """Convert Chrome WebKit timestamp (microseconds since 1601-01-01) to UTC string."""
    try:
        microseconds = int(chrome_timestamp)  # type: ignore[arg-type]
        if microseconds <= 0:
            return "Unknown"
        dt = datetime(1601, 1, 1) + timedelta(microseconds=microseconds)
        return dt.strftime("%Y-%m-%d %H:%M:%S")
    except (ValueError, TypeError, OverflowError):
        return "Unknown"


def iter_folders(roots: dict) -> Iterator[tuple[str, int, dict]]:
    """Yield (breadcrumb_path, depth, folder_node) for every folder in Chrome roots."""

    def _walk(node: dict, parts: list[str], depth: int) -> Iterator[tuple[str, int, dict]]:
        if node.get("type") != "folder":
            return
        name = node.get("name") or "Unnamed"
        current_parts = [*parts, name]
        yield " / ".join(current_parts), depth, node
        for child in node.get("children", []):
            if isinstance(child, dict) and child.get("type") == "folder":
                yield from _walk(child, current_parts, depth + 1)

    for root_node in roots.values():
        if isinstance(root_node, dict):
            yield from _walk(root_node, [], 0)


def find_folders_by_name(roots: dict, target_name: str) -> list[tuple[str, dict]]:
    """Find all folders matching target_name (case-insensitive) with breadcrumb paths."""
    needle = target_name.strip().lower()
    if not needle:
        return []
    matches: list[tuple[str, dict]] = []
    for breadcrumb, _depth, node in iter_folders(roots):
        if (node.get("name") or "").strip().lower() == needle:
            matches.append((breadcrumb, node))
    return matches


def extract_url_from_shortcut(url_file: Path) -> str | None:
    """Extract the exact URL= value from an existing Windows .url shortcut."""
    try:
        content = url_file.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return None

    for line in content.splitlines():
        stripped = line.strip()
        if stripped[:4].upper() == "URL=":
            return stripped[4:].strip()
    return None


def get_unique_base_path(
    directory: Path,
    base_name: str,
    url: str,
    planned_targets: dict[Path, str] | None = None,
) -> Path:
    """Return a collision-free base Path (without extension) in directory for url."""
    counter = 0
    while True:
        suffix = f" ({counter})" if counter > 0 else ""
        candidate_base = directory / f"{base_name}{suffix}"
        candidate_url_file = directory / f"{base_name}{suffix}.url"

        if planned_targets is not None and candidate_base in planned_targets:
            if planned_targets[candidate_base] == url:
                return candidate_base
            counter += 1
            continue

        if not candidate_url_file.exists():
            return candidate_base

        if extract_url_from_shortcut(candidate_url_file) == url:
            return candidate_base

        counter += 1


def resolve_child_dir(current_dir: Path, raw_folder_name: str, stats: dict) -> Path:
    """Compute a safe child directory path respecting Windows MAX_PATH limits."""
    budget = MAX_WIN_PATH - len(str(current_dir)) - 1 - 24
    if budget < 12:
        stats["warnings"].append(
            f"Досягнуто ліміту довжини шляху в '{current_dir}'; підпапку '{raw_folder_name}' об'єднано в поточну."
        )
        return current_dir

    max_len = min(MAX_NAME_LENGTH, budget)
    safe = sanitize_filename(raw_folder_name, fallback="Untitled_Folder", max_length=MAX_NAME_LENGTH)
    if len(safe) > max_len:
        safe = truncate_with_hash(safe, max_len, raw_folder_name)
    return current_dir / safe


def resolve_file_base_name(current_dir: Path, raw_name: str, url: str) -> str:
    """Compute a safe base filename fitting inside current_dir under MAX_WIN_PATH."""
    budget = MAX_WIN_PATH - len(str(current_dir)) - 12  # reserve for '\' + ' (99).url'
    max_len = max(8, min(MAX_NAME_LENGTH, budget))
    safe = sanitize_filename(raw_name, fallback="Untitled_Bookmark", max_length=MAX_NAME_LENGTH)
    if len(safe) > max_len:
        safe = truncate_with_hash(safe, max_len, url)
    return safe


def build_url_content(url: str) -> str:
    """Build standard Windows InternetShortcut (.url) file contents."""
    return f"[InternetShortcut]\r\nURL={url}\r\n"


def build_md_content(raw_name: str, url: str, date_added: str) -> str:
    """Build Markdown note contents with valid YAML frontmatter."""
    yaml_title = json.dumps(raw_name.replace("\r", " ").replace("\n", " "), ensure_ascii=False)
    yaml_url = json.dumps(url, ensure_ascii=False)
    safe_label = (
        raw_name.replace("\r", " ")
        .replace("\n", " ")
        .replace("[", r"\[")
        .replace("]", r"\]")
    )
    return (
        f"---\n"
        f"title: {yaml_title}\n"
        f"url: {yaml_url}\n"
        f"date_added: {date_added}\n"
        f"source: Chrome Bookmarks\n"
        f"---\n\n"
        f"# [{safe_label}](<{url}>)\n\n"
        f"- **Посилання:** <{url}>\n"
        f"- **Додано в Chrome:** {date_added}\n"
    )


def export_node(
    node: dict,
    current_dir: Path,
    stats: dict,
    dry_run: bool = False,
    planned_targets: dict[Path, str] | None = None,
) -> None:
    """Recursively export a Chrome bookmark folder node into .url and .md pairs."""
    if planned_targets is None:
        planned_targets = {}

    if not dry_run:
        current_dir.mkdir(parents=True, exist_ok=True)

    for child in node.get("children", []):
        if not isinstance(child, dict):
            continue

        node_type = child.get("type")
        raw_name = child.get("name") or "Untitled"

        if node_type == "folder":
            next_dir = resolve_child_dir(current_dir, raw_name, stats)
            export_node(
                child,
                next_dir,
                stats,
                dry_run=dry_run,
                planned_targets=planned_targets,
            )

        elif node_type == "url":
            url = (child.get("url") or "").strip()
            if not url:
                stats["skipped"] += 1
                continue

            date_added = chrome_time_to_str(child.get("date_added"))
            base_name = resolve_file_base_name(current_dir, raw_name, url)
            base_filepath = get_unique_base_path(
                current_dir,
                base_name,
                url,
                planned_targets=planned_targets,
            )

            url_file = base_filepath.with_suffix(".url")
            md_file = base_filepath.with_suffix(".md")
            is_new = (base_filepath not in planned_targets) and (not url_file.exists())
            planned_targets[base_filepath] = url

            if not dry_run:
                with url_file.open("w", encoding="utf-8", newline="") as f:
                    f.write(build_url_content(url))
                with md_file.open("w", encoding="utf-8", newline="\n") as f:
                    f.write(build_md_content(raw_name, url, date_added))

            if is_new:
                stats["added"] += 1
            else:
                stats["updated"] += 1


def disambiguated_folder_name(breadcrumb: str, folder_name: str) -> str:
    """Create a deterministic folder name from a Chrome breadcrumb path."""
    safe_base = sanitize_filename(folder_name, fallback="Untitled_Folder")
    digest = hashlib.sha1(breadcrumb.encode("utf-8", errors="replace")).hexdigest()[:6]
    max_prefix = max(12, MAX_NAME_LENGTH - 9)  # " (" + 6 + ")"
    if len(safe_base) > max_prefix:
        safe_base = safe_base[:max_prefix].rstrip(". ")
    return f"{safe_base} ({digest})"


def select_matched_folders(
    matched: list[tuple[str, dict]],
    all_matches: bool = False,
    interactive: bool = True,
) -> list[tuple[str, dict]]:
    """Select which matched folders to export when multiple folders share a name."""
    if len(matched) <= 1 or all_matches:
        return matched

    if not interactive:
        print(f"\nЗнайдено кілька папок ({len(matched)}). Використовуються всі збіги:")
        for idx, (breadcrumb, _node) in enumerate(matched, 1):
            print(f"  {idx}. {breadcrumb}")
        return matched

    print(f"\nЗнайдено кілька папок з такою назвою ({len(matched)}):")
    for idx, (breadcrumb, _node) in enumerate(matched, 1):
        print(f"  {idx}. {breadcrumb}")

    choice = input("Введи номер (наприклад, 1) або 'all' для всіх [all]: ").strip().lower()
    if not choice or choice == "all":
        return matched

    try:
        selected_idx = int(choice)
        if 1 <= selected_idx <= len(matched):
            return [matched[selected_idx - 1]]
    except ValueError:
        pass

    print("Некоректний вибір. Вихід.")
    return []


def load_bookmarks_roots(bookmarks_path: Path) -> dict:
    """Load and return the 'roots' dictionary from a Chrome Bookmarks JSON file."""
    with bookmarks_path.open("r", encoding="utf-8") as f:
        data = json.load(f)
    roots = data.get("roots", {})
    if not isinstance(roots, dict):
        raise ValueError("Некоректний формат файлу Bookmarks: відсутній об'єкт 'roots'.")
    return roots


def print_folder_tree(roots: dict, max_depth: int = 3) -> None:
    """Print available Chrome bookmark folders up to max_depth."""
    print("=== Папки у закладках Chrome ===")
    count = 0
    for breadcrumb, depth, node in iter_folders(roots):
        if depth > max_depth:
            continue
        children = node.get("children", [])
        url_count = sum(1 for c in children if isinstance(c, dict) and c.get("type") == "url")
        indent = "  " * depth
        name = node.get("name") or "Unnamed"
        print(f"{indent}- {name} ({url_count} закл.)  [{breadcrumb}]")
        count += 1
    if count == 0:
        print("(Папок не знайдено)")


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    """Parse CLI arguments."""
    parser = argparse.ArgumentParser(
        description="Адитивна синхронізація вибраної папки Chrome Bookmarks у .url та .md файли."
    )
    parser.add_argument(
        "-f",
        "--folder",
        help="Точна назва папки в Chrome (без урахування регістру).",
    )
    parser.add_argument(
        "-o",
        "--output",
        type=Path,
        default=DEFAULT_OUTPUT_DIR,
        help=f"Папка вивантаження на диску (за замовчуванням: {DEFAULT_OUTPUT_DIR}).",
    )
    parser.add_argument(
        "-p",
        "--profile",
        default=DEFAULT_PROFILE,
        help=f"Профіль Chrome (за замовчуванням: {DEFAULT_PROFILE}).",
    )
    parser.add_argument(
        "-b",
        "--bookmarks-file",
        type=Path,
        help="Явний шлях до файлу Chrome Bookmarks JSON (перевизначає --profile).",
    )
    parser.add_argument(
        "-l",
        "--list-folders",
        action="store_true",
        help="Показати папки у закладках Chrome і вийти.",
    )
    parser.add_argument(
        "--max-depth",
        type=int,
        default=3,
        help="Максимальна глибина дерева для --list-folders (за замовчуванням: 3).",
    )
    parser.add_argument(
        "-n",
        "--dry-run",
        action="store_true",
        help="Симуляція синхронізації без запису файлів на диск.",
    )
    parser.add_argument(
        "--all-matches",
        action="store_true",
        help="При кількох однойменних папках вивантажувати всі без запиту.",
    )
    parser.add_argument(
        "-V",
        "--version",
        action="version",
        version=f"%(prog)s {__version__}",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    """CLI entry point."""
    configure_stdio()
    args = parse_args(argv)

    bookmarks_path = get_chrome_bookmarks_path(
        profile=args.profile,
        bookmarks_file=args.bookmarks_file,
    )

    if not bookmarks_path.exists():
        print(f"[ПОМИЛКА] Файл закладок не знайдено за шляхом:\n{bookmarks_path}")
        return 1

    try:
        roots = load_bookmarks_roots(bookmarks_path)
    except (OSError, json.JSONDecodeError, ValueError) as exc:
        print(f"[ПОМИЛКА] Не вдалося прочитати файл закладок: {exc}")
        return 1

    if args.list_folders:
        print_folder_tree(roots, max_depth=args.max_depth)
        return 0

    print(f"=== Chrome Bookmarks -> .URL & Markdown Sync (v{__version__}) ===")

    interactive = args.folder is None
    target_folder = (args.folder or "").strip()
    if not target_folder:
        target_folder = input("\nВведи точну назву папки з Chrome для вивантаження: ").strip()

    if not target_folder:
        print("Назву не введено. Вихід.")
        return 1

    matched = find_folders_by_name(roots, target_folder)
    if not matched:
        print(f"\n[!] Папку '{target_folder}' не знайдено у закладках Chrome.")
        return 1

    selected = select_matched_folders(
        matched,
        all_matches=args.all_matches,
        interactive=interactive,
    )
    if not selected:
        return 1

    stats: dict = {"added": 0, "updated": 0, "skipped": 0, "warnings": []}
    planned_targets: dict[Path, str] = {}
    output_base: Path = args.output

    for breadcrumb, folder_node in selected:
        raw_folder_name = folder_node.get("name") or target_folder
        if len(selected) > 1:
            dest_name = disambiguated_folder_name(breadcrumb, raw_folder_name)
        else:
            dest_name = sanitize_filename(raw_folder_name, fallback="Untitled_Folder")

        dest_dir = output_base / dest_name
        mode_tag = "[DRY-RUN] " if args.dry_run else ""
        print(f"{mode_tag}Синхронізація '{breadcrumb}' -> {dest_dir} ...")
        export_node(
            folder_node,
            dest_dir,
            stats,
            dry_run=args.dry_run,
            planned_targets=planned_targets,
        )

    print("\n=== ГОТОВО ===" + (" (DRY-RUN)" if args.dry_run else ""))
    print(f"Додано нових закладок: {stats['added']} (пар .url + .md)")
    print(f"Оновлено існуючих:     {stats['updated']}")
    if stats["skipped"]:
        print(f"Пропущено без URL:     {stats['skipped']}")
    print(f"Шлях на диску:         {output_base}")

    if stats["warnings"]:
        print(f"\nПопередження ({len(stats['warnings'])}):")
        for warning in stats["warnings"][:10]:
            print(f"  - {warning}")
        if len(stats["warnings"]) > 10:
            print(f"  ... і ще {len(stats['warnings']) - 10}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
