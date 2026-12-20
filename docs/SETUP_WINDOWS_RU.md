# Пошаговая инструкция для Windows

Всё делается в PowerShell. Команды копируйте по одной строке.

## 1. Что установить (один раз)

1. **Git for Windows**: https://git-scm.com/download/win. При установке можно везде нажимать «Next».
2. **Docker Desktop**: https://www.docker.com/products/docker-desktop/. При установке оставьте галочку
   «Use WSL 2». После установки перезагрузите компьютер и запустите Docker Desktop: внизу слева
   должно появиться «Engine running».
3. **VS Code**: https://code.visualstudio.com/. Это редактор, в нём удобно открывать файлы и терминал.
4. **Python 3.13**: https://www.python.org/downloads/. При установке обязательно поставьте галочку
   «Add python.exe to PATH». Python нужен только для скрипта проверок `check_all.py`.
5. **Node.js 22 LTS** (необязательно): https://nodejs.org/. Нужен, только если хотите запускать
   фронтенд без Docker или делать `npm run lint` у себя.
6. Аккаунт на https://github.com.

Проверка, что всё стоит (каждая команда должна напечатать версию):

```powershell
git --version
docker --version
docker compose version
python --version
```

## 2. Папка проекта

```powershell
mkdir C:\projects
cd C:\projects
```

Распакуйте архив `course-catalog-team.zip` в `C:\projects`, чтобы получилась папка
`C:\projects\course-catalog-team` (внутри лежат `api`, `web`, `docs`, `docker-compose.yml`).

Откройте её в VS Code: «File → Open Folder…» → `C:\projects\course-catalog-team`.
Терминал: «Terminal → New Terminal» (откроется PowerShell уже в этой папке).

## 3. Файл .env (настройки и секреты)

```powershell
copy .env.example .env
python -c "import secrets; print(secrets.token_urlsafe(48))"
```

Вторая команда напечатает длинную случайную строку. Откройте `.env` в VS Code и вставьте её
после `SECRET_KEY=` вместо `replace-me-...`. Сохраните (Ctrl+S).
Файл `.env` никогда не попадает в git: он записан в `.gitignore`.

## 4. Запуск

```powershell
docker compose up --build
```

Первый раз сборка идёт несколько минут. Когда в логах появятся строки `Uvicorn running` и
`Ready`, откройте в браузере:

- сайт: http://localhost:3000
- документация API: http://localhost:8000/docs
- GraphQL: http://localhost:8000/graphql

Войти можно демо-аккаунтами из README.md (например `aruzhan@studium.test` / `aruzhan-demo-password`).

Остановить: в этом окне Ctrl+C, затем `docker compose down`. Данные сохраняются.
Начать с чистой базы: `docker compose down -v`.

## 5. Проверка скриптом

Откройте второй терминал («Terminal → New Terminal»), стек при этом должен работать:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install httpx==0.29.0 websockets==17.4
python check_all.py
```

Если PowerShell пишет, что запуск скриптов запрещён, выполните один раз
`Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` и повторите вторую строку.

Последняя строка должна быть `347 of 347 as expected` (число растёт с каждым этапом).

## 6. Свой репозиторий на GitHub

1. На github.com: «+» → «New repository», имя `course-catalog-team`, **не** ставьте галочки
   README и .gitignore (они уже есть). Нажмите «Create repository» и скопируйте адрес вида
   `https://github.com/ВАШ-ЛОГИН/course-catalog-team.git`.
2. Добавьте одногруппников: «Settings → Collaborators → Add people».
3. Первая отправка: только каркас (README, .gitignore и т. п.), чтобы остальной код шёл через
   pull requests (по ТЗ в `main` нельзя коммитить напрямую, GIT-01):

```powershell
git init
git branch -M main
git config user.name "Ваше Имя"
git config user.email "ваш-email-с-github"
git add README.md .gitignore .gitattributes .env.example
git commit -m "Repository skeleton: README, .gitignore, .env.example"
git remote add origin https://github.com/ВАШ-ЛОГИН/course-catalog-team.git
git push -u origin main
```

4. Защитите `main`: «Settings → Branches → Add branch ruleset» (или «Add rule») для `main`:
   «Require a pull request before merging», «Required approvals: 1».
5. Дальше каждый участник заливает свою часть в своей ветке и открывает pull request,
   который проверяет другой участник. Например:

```powershell
git checkout -b backend-start
git add api
git status            # проверьте: в списке НЕТ файла .env
git commit -m "API-01, API-02, API-04, SEC-01-03: FastAPI backend, starting point"
git push -u origin backend-start
```

На GitHub появится кнопка «Compare & pull request». В описании напишите, что сделано, номера
требований и как проверить. После одобрения нажмите «Merge».

Удобное деление первой части: Backend: папка `api`; Frontend: папка `web`;
третий участник: `docker-compose.yml`, `check_all.py`, `.github`, `docs`.

6. В README замените `OWNER/REPO` в значке CI на свой логин и имя репозитория.

## 7. Как обновить проект до нового этапа

Распаковывайте архив **не** в папку проекта, а во временную, и копируйте оттуда: так `.git` и
`.env` точно останутся на месте. Windows называет повторно скачанный архив
`course-catalog-team (1).zip`, `(2)` и так далее: берите самый новый
(`Get-ChildItem $HOME\Downloads\course-catalog-team*.zip`).

```powershell
docker compose down
Remove-Item C:\temp-stage -Recurse -Force -ErrorAction SilentlyContinue
Expand-Archive -LiteralPath "$HOME\Downloads\course-catalog-team (N).zip" -DestinationPath C:\temp-stage -Force
Copy-Item -Path C:\temp-stage\course-catalog-team\* -Destination C:\projects\course-catalog-team\course-catalog-team -Recurse -Force
git status
docker compose up --build
```

Потом во втором терминале `python check_all.py`. Новые настройки, если они есть, видны в
`.env.example`: перенесите их в свой `.env`. Изменения заливайте по частям через ветки и pull
requests (шаг 6.5): `api` и `docs` от одного участника, `web`, `check_all.py` и `README.md` от
другого.

## 8. Важно по правилам ТЗ

- Каждый участник должен сам делать pull requests и уметь объяснить каждую строку своего кода:
  на защите могут попросить изменить код прямо на месте (раздел 7.2).
- Использование AI-ассистентов описывается в `docs/AI_USE.md`: что сгенерировано, кто проверил,
  что поменяли руками. Заполните таблицу честно.
- В `docs/TEAM.md` впишите свои имена, роли и номера закрытых требований.

## Если что-то не так

| Что видите | Что сделать |
| --- | --- |
| `Cannot connect to the Docker daemon` / `error during connect` | запустите Docker Desktop и дождитесь «Engine running» |
| `set SECRET_KEY in .env` или `SECRET_KEY must be at least 32 characters` | в `.env` нет ключа или он короче 32 символов (шаг 3) |
| `port is already allocated` или `ports are not available` | порт 3000 или 8000 занят другой программой (например, старой лабой): остановите её |
| сайт открывается, но вход не работает | откройте именно http://localhost:3000, а не 127.0.0.1 |
| `check_all.py` пишет, что API недоступен | стек не запущен: шаг 4 |
