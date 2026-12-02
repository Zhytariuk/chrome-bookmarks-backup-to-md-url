# Chrome Bookmarks Sync (`.url` & `.md`)

Скрипт для **адитивної синхронізації** вибраних папок із закладок Google Chrome у локальну файлову структуру на Windows у двох форматах одночасно:
- `.url` — стандартні Windows-ярлики для миттєвого пошуку через **Everything** і відкриття у браузері подвійним кліком;
- `.md` — Markdown-нотатки з YAML-метаданими (`title`, `url`, `date_added`, `source`) для **Obsidian** або **NotebookLM**.

## Ключова особливість: Адитивна синхронізація
Скрипт додає нові закладки та оновлює існуючі, але **ніколи не видаляє** вже вивантажені файли на диску. Це дозволяє безпечно вивантажувати папки на диск і за потреби чистити закладки в Chrome (щоб вкластися в ліміт синхронізації Google), не втрачаючи локального архіву.

## Вимоги
- Windows 10 / 11
- Python 3.10+ (використовується лише стандартна бібліотека, жодних `pip install`)

## Швидкий старт

Інтерактивний режим (запитає назву папки):
```powershell
python sync_bookmarks.py
```

Переглянути список папок у Chrome:
```powershell
python sync_bookmarks.py --list-folders
```

Тестовий прогін без запису на диск (`--dry-run`):
```powershell
python sync_bookmarks.py --folder "AI" --dry-run
```

Вивантаження конкретної папки у вказану директорію:
```powershell
python sync_bookmarks.py --folder "AI" --output "D:\Chrome_Archive"
```

Вибір іншого профілю Chrome (наприклад, `Profile 1`):
```powershell
python sync_bookmarks.py --folder "AI" --profile "Profile 1"
```

## Параметри CLI

| Параметр | Опис | За замовчуванням |
| --- | --- | --- |
| `-f`, `--folder` | Точна назва папки в Chrome (без урахування регістру) | Інтерактивний запит |
| `-o`, `--output` | Папка вивантаження на диску | `D:\Chrome_Archive` |
| `-p`, `--profile` | Назва профілю Chrome | `Default` |
| `-b`, `--bookmarks-file` | Явний шлях до файлу `Bookmarks` Chrome | Автопошук у `%LOCALAPPDATA%` |
| `-l`, `--list-folders` | Показати дерево папок Chrome і вийти | — |
| `--max-depth` | Максимальна глибина для `--list-folders` | `3` |
| `-n`, `--dry-run` | Симуляція без створення або зміни файлів | Вимкнено |
| `--all-matches` | Експортувати всі знайдені папки при збігу кількох імен | Вимкнено |
| `-V`, `--version` | Показати версію скрипта | — |

## Тестування

```powershell
python -m unittest discover -s tests -v
```
