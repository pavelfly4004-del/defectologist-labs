# Планировщик дефектолога

Учебный проект практических работ 1–8. Python 3 и стандартная библиотека, HTML, JavaScript, SQLite, Nginx и OpenSSL. Разработка и проверка выполнены на macOS 15.8.3.

Публичный репозиторий — https://github.com/pavelfly4004-del/defectologist-labs.
Pull Request улучшения калькулятора — https://github.com/pavelfly4004-del/defectologist-labs/pull/1.

## Быстрый запуск

Распаковать архив исходного кода и открыть терминал в папке defectologist. Сторонние Python-пакеты не требуются.

```sh
python3 server.py --stage 8 --port 8769 --db data/lab08.sqlite3
```

Открыть http://127.0.0.1:8769. База и таблица создаются автоматически. Завершить сервер сочетанием Ctrl+C.

Отдельные программы

```sh
python3 maximum.py
python3 calculator.py
```

## Этапы работ

| Работа | Команда запуска | Формат списка |
| --- | --- | --- |
| 4 | `python3 server.py --stage 4 --port 8764` | Массив, хранение в памяти |
| 5 | `python3 server.py --stage 5 --port 8766 --db data/lab05.sqlite3` | Массив, SQLite и CRUD |
| 6 | `python3 server.py --stage 6 --port 8767 --db data/lab06.sqlite3` | Поиск, страницы, статистика |
| 7 | `python3 server.py --stage 7 --port 8768 --db data/lab07.sqlite3` | Массив, SQLite и CRUD |
| 8 | `python3 server.py --stage 8 --port 8769 --db data/lab08.sqlite3` | Поиск, страницы, статистика |

Для промежуточного состояния работы 6 добавить `--features stages/lab06/search.json`, `--features stages/lab06/pagination.json` или `--features stages/lab06/statistics.json`. Для работы 8 используются одноимённые файлы в stages/lab08. Перед сменой состояния остановить процесс на соответствующем порту.

## HTTPS и Nginx

Nginx должен быть установлен отдельно. На компьютере выполнения собрана версия 1.30.7 из официальных исходников. Локальный исполняемый файл расположен в ../../work/nginx/sbin/nginx относительно папки outputs/defectologist. На другом компьютере использовать свой путь к Nginx.

Создать сертификат в корне проекта

```sh
mkdir -p certs logs
openssl req -x509 -newkey rsa:2048 -nodes -keyout certs/localhost.key -out certs/localhost.crt -days 365 -subj /CN=localhost -addext subjectAltName=DNS:localhost,IP:127.0.0.1
nginx -p "$PWD/" -c nginx-stages.conf -t
nginx -p "$PWD/" -c nginx-stages.conf
curl --cacert certs/localhost.crt https://localhost:8448/apihealth
```

Сначала запустить приложение Python. Nginx обслуживает client.html и передаёт API по loopback-интерфейсу. Адреса стадий — https://localhost:8444 для работы 4, порты 8445, 8446, 8447 и 8448 для работ 5–8. Конфигурация сопоставляет их с портами приложения из таблицы.

Самоподписанный сертификат не входит в системное хранилище доверия. Команда curl явно проверяет его через --cacert. Закрытые ключи, рабочие базы и журналы в архив исходного кода и Git не включаются.

Остановка Nginx

```sh
nginx -p "$PWD/" -c nginx-stages.conf -s stop
```

## Проверки

```sh
python3 -m unittest discover -s tests -v
```

Выполнены 44 теста. Проверки используют временные базы и отдельные локальные порты. Проверены CRUD, валидация, сохранность после перезапуска, поиск на кириллице, фильтры, страницы 10/10/3 при 23 записях, ошибки параметров и статистика 40% → 60%.

## Вариант выполнения

Работа выполнена на macOS без гостевой Linux. Используется один аккаунт и один публичный репозиторий. Улучшение калькулятора оформлено реальными веткой и Pull Request. Закрытый репозиторий и обмен с другим участником в данном варианте не выполнялись. Эти отличия от исходных заданий 1 и 2 требуют согласования с преподавателем.
