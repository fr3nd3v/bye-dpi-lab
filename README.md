<p align="center">
  <img src="docs/images/banner.svg" width="100%" alt="ByeDPI Lab. Подбор профилей и DNS для YouTube">
</p>

<p align="center">
  <a href="#установка-на-windows">Установка</a> ·
  <a href="docs/ByeDPI-Lab.pdf">Презентация PDF</a> ·
  <a href="docs/ByeDPI-Lab.pptx">PowerPoint</a> ·
  <a href="docs/GUIDE.md">Руководство</a> ·
  <a href="docs/API.md">API</a>
</p>

# ByeDPI Lab

**[Скачать ByeDPI-Lab.exe для Windows x64](https://github.com/fr3nd3v/bye-dpi-lab/releases/latest/download/ByeDPI-Lab.exe)** · [Контрольная сумма SHA-256](https://github.com/fr3nd3v/bye-dpi-lab/releases/latest/download/ByeDPI-Lab.exe.sha256) · [Все версии](https://github.com/fr3nd3v/bye-dpi-lab/releases)

**ByeDPI Lab подбирает профили ByeDPI и DNS для воспроизведения YouTube в вашей сети.** Запустите один файл. Программа откроет панель в браузере и сразу начнёт проверку шести адресов YouTube. Внутри уже есть [ByeDPI](https://github.com/hufrea/byedpi) 17.3, Python, Chromium и собранный интерфейс. Настраивать пути и запускать скрипты не требуется.

![Автоматическая проверка адресов в процессе работы](docs/images/launch.png)

*На снимке показан запуск в сети, где исходящие соединения HTTPS отклоняются. Ошибка одного адреса не прерывает проверку остальных.*

## Что проверяет лаборатория

- **Доступность сайта.** Проверяет DNS, соединение через SOCKS5, сертификат TLS и содержимое ответа YouTube.
- **Воспроизведение.** Chromium отслеживает загрузку видеоданных с Google Video и движение времени в плеере как минимум на три секунды.
- **Стабильность.** Статус «Стабильно» получают профили с тремя и более успешными проверками без прерываний. Рядом с рейтингом можно сравнить скорость с контрольными попытками.
- **DNS.** Сравнивает системный DNS, Cloudflare, Google, Quad9, AdGuard, OpenDNS и пользовательские публичные IP. Выбранный сервер разрешает имя для конкретной пробы. Системные параметры сети остаются прежними.

<details>
<summary><strong>Посмотреть настройки поиска и редактор профилей</strong></summary>

![Параметры автоподбора](docs/images/scan.png)

![Редактор и импорт профилей](docs/images/editor.png)

<p align="center"><img src="docs/images/mobile.png" width="320" alt="Мобильная вёрстка панели"></p>

</details>

## Установка на Windows

1. Сохраните [ByeDPI-Lab.exe](https://github.com/fr3nd3v/bye-dpi-lab/releases/latest/download/ByeDPI-Lab.exe) и запустите в Windows 10 или 11 x64. Распаковка встроенных компонентов занимает несколько секунд. Бинарный файл без цифровой подписи. Для проверки файла сравните результат `Get-FileHash .\ByeDPI-Lab.exe -Algorithm SHA256` с контрольной суммой из релиза.
2. Панель [127.0.0.1:8765](http://127.0.0.1:8765) откроется автоматически. Если закрыли вкладку, повторно запустите EXE. Действующая сессия продолжится без дублирования.
3. Для остановки приложения нажмите кнопку питания в правом верхнем углу. При закрытии вкладки локальный сервер продолжает работать. Незаконченная сессия при выходе сохраняется на паузе.

Для запуска без автоматических запросов к YouTube используйте `ByeDPI-Lab.exe --no-scan`. Проверить только встроенные компоненты можно командой `ByeDPI-Lab.exe --self-test`. История и журнал запуска находятся в `%LOCALAPPDATA%\ByeDPI Lab`.

<details>
<summary><strong>Запуск из исходников на Windows для разработки</strong></summary>

Установите [Python 3.12](https://www.python.org/downloads/windows/) и [Node.js 22.12+](https://nodejs.org/). Распакуйте [исходники](https://github.com/fr3nd3v/bye-dpi-lab/archive/refs/heads/main.zip), выполните `install.cmd`, затем `start.cmd`. Если `bin\ciadpi.exe` отсутствует и переменная `BYEDPI_PATH` не задана, скрипт установки загрузит архив из официального релиза и проверит SHA-256 архива и файла. Существующий движок остаётся на месте.

Для сборки собственного EXE в чистом виртуальном окружении Python 3.12 x64 установите зависимости командой `python -m pip install -r requirements.txt "pyinstaller>=6.15,<7"`. Выполните `./packaging/windows/build.ps1` в PowerShell 7.4+. Файлы появятся в `dist`. [Сценарий сборки](.github/workflows/windows.yml) проверяет запуск упакованного EXE в отдельном каталоге.

</details>

<details>
<summary><strong>Установка из исходников на Linux</strong></summary>

Используйте Python 3.11+ и Node.js 22.12+. Соберите [оригинальный ciadpi](https://github.com/hufrea/byedpi) отдельно. Chromium требует установленных системных библиотек.

```bash
git clone https://github.com/fr3nd3v/bye-dpi-lab.git
cd bye-dpi-lab
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m playwright install chromium
npm --prefix web ci
npm --prefix web run build
export BYEDPI_PATH=/absolute/path/to/ciadpi
python run.py
```

Если нужна работа без автоматического открытия вкладки, используйте `python run.py --no-browser`. Путь к локальному Chromium можно передать в `LAB_CHROMIUM`. Поддержка macOS пока не проверена.

</details>

## Первый подбор

Проверка начинается при запуске. Для каждого из адресов `www.youtube.com`, `youtube.com`, `youtu.be`, `ytimg.com`, `i.ytimg.com` и `googlevideo.com` отображается собственный результат. В списке справа от «Проверка адресов» можно выбрать контроль или отдельную попытку с ByeDPI. При воспроизведении дополнительно учитываются фактические узлы CDN.

По умолчанию Quick проверит до шести пар с системным DNS и Cloudflare, включая тест видео. Одна задача выполняется за раз. Бюджет прикладного трафика составляет 200 МБ и не включает служебный трафик.

| Задача | Где искать |
|---|---|
| Оценить задержку DNS без запуска ByeDPI | Тест DNS |
| Ограничить трафик или сменить ролик | Автоподбор |
| Выбрать Quick, Random, Smart, Genetic или Continuous | Автоподбор |
| Загрузить собственные аргументы или проверить один профиль | Конфигурации |
| Сравнить пары, изучить ошибку, сохранить TXT, CSV или JSON | Результаты |
| Посмотреть лучшие профили и мутации по поколениям | Оптимизация |
| Вернуться к прежней сессии | Список с иконкой часов справа от заголовка |

**Оценка до 100 баллов** складывается из доступности сайта (30), воспроизведения (30), скорости (20), стабильности (15) и задержки (5). Веса можно изменить. Прочерк означает отсутствие измерения. Переключение на быструю проверку без видео исключает подтверждение стабильности.

Подробности о [формуле рейтинга, контрольных замерах и форматах импорта](docs/GUIDE.md) помогут интерпретировать результаты. Профиль, найденный у одного провайдера, может дать другой результат в другой сети.

## Локальные данные и ограничения

Сервер слушает только `127.0.0.1:8765`. При запуске из исходников история хранится в `data/lab.sqlite`. Приложение обращается к выбранным DNS и сервисам YouTube. После проверки временные процессы завершаются. Лаборатория не меняет прокси браузера пользователя и не применяет найденные параметры автоматически.

Сквозное воспроизведение с реального CDN требует проверки в вашей сети. Поддерживается ограниченный набор ключей оригинального движка. QUIC отключён для сопоставимости TCP-проб. При обнаружении CAPTCHA, требования авторизации или HTTP 429 подбор приостанавливается. Доступность ролика и поведение плеера зависят от региона и изменений YouTube.

## Разработка

Клиент использует React, TypeScript, Vite, Tailwind CSS, Lucide и Recharts. Локальный сервер работает на FastAPI, asyncio, SQLAlchemy и SQLite. Playwright управляет Chromium. Интерфейс доступен на русском и английском языках.

```bash
python -m pytest -q
npm --prefix web test
npm --prefix web run build
```

При заданном `BYEDPI_PATH` тесты проверят настоящий локальный процесс. Для браузерных тестов после сборки задайте `LAB_E2E=1`, установите FFmpeg и освободите порт 8765. Тест плеера использует локальный WebM и подменённые ответы. Для реальных сетевых проверок запустите приложение.

[Архитектура](ARCHITECTURE.md) · [API](docs/API.md) · [Этапы разработки](ROADMAP.md) · [Проверки сборки](TASKS.md)

---

Автор [@fr3nd3v](https://github.com/fr3nd3v). ByeDPI Lab — независимый проект. Оригинальный [ByeDPI](https://github.com/hufrea/byedpi) разрабатывает [@hufrea](https://github.com/hufrea). Сборка включает оригинальный ciadpi.exe с [лицензией MIT](packaging/windows/ByeDPI-LICENSE.txt).

[Проверка сборки Windows x64](https://github.com/fr3nd3v/bye-dpi-lab/actions/workflows/windows.yml) · [Исходный релиз ByeDPI 17.3](https://github.com/hufrea/byedpi/releases/tag/v0.17.3)
