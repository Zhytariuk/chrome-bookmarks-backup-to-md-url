# Chrome Bookmarks Backup to `.md` & `.url`

> **English version:** [README.en.md](README.en.md)

CLI-інструмент на чистому Python для **адитивної синхронізації** вибраних папок із закладок Google Chrome у локальну файлову структуру на Windows у двох форматах одночасно:
- `.url` — стандартні Windows-ярлики (`[InternetShortcut]`) для миттєвого пошуку й відкриття у браузері подвійним кліком;
- `.md` — Markdown-нотатки з YAML-метаданими (`title`, `url`, `date_added`, `source`) для баз знань і AI-інструментів.

> Докладний опис задуму, логіки синхронізації та архітектурних рішень: [docs/PRD.md](docs/PRD.md).

## Ключова особливість: Адитивна синхронізація
Скрипт додає нові закладки та оновлює існуючі, але **ніколи не видаляє** вже вивантажені файли на диску. Це дозволяє безпечно переносити папки закладок у локальний архів і чистити Chrome, щоб залишатися в межах ліміту хмарної синхронізації (~100 тис. закладок), не втрачаючи зібраних посилань.

## Вимоги
- Windows 10 / 11
- Python 3.10+ (лише стандартна бібліотека, жодних сторонніх пакетів)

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
python sync_bookmarks.py --folder "Панель закладок" --dry-run
```

Вивантаження обох основних гілок закладок у `D:\Chrome_Archive`:
```powershell
python sync_bookmarks.py --folder "Панель закладок"
python sync_bookmarks.py --folder "Інші закладки"
```

Вибір іншого профілю Chrome (наприклад, `Profile 1`) або іншої папки вивантаження:
```powershell
python sync_bookmarks.py --folder "AI" --profile "Profile 1" --output "D:\Chrome_Archive"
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

## Структура проєкту

```text
├── docs/
│   └── PRD.md                 # Вимоги, логіка роботи та дорожня карта
├── tests/
│   ├── fixtures/
│   │   └── sample_bookmarks.json
│   └── test_sync_bookmarks.py # Автотести (unittest)
├── sync_bookmarks.py          # Основний CLI-скрипт
├── CHANGELOG.md               # Історія версій
├── LICENSE                    # Ліцензія MIT
├── README.md                  # Основний README (українською)
└── README.en.md               # English README
```

## Тестування

```powershell
python -m unittest discover -s tests -v
```

## Дорожня карта
- **v0.1.0** — базовий CLI-скрипт адитивної синхронізації, захист шляхів Windows, модульні тести.
- **v0.2.0** — пропуск незмінених файлів, пакетне вивантаження за списком папок та `.bat`-лаунчер.
- **v0.3.0** — графічний інтерфейс для Windows поверх Python-бекенда.

## Ліцензія
Проєкт поширюється за ліцензією [MIT](LICENSE).
