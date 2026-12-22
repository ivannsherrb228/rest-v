# Система расчета тарифов на страхование имущества

Учебный проект: Щербатюк Иван Павлович, УИБО-04-25. C++17, REST API, SQLite. Основой послужил учебный сервер mal-corp/rest-c из предоставленного архива курса (исходная лицензия сохранена). Сервер предназначен для локального запуска, не для эксплуатации. Тарифы и коэффициенты — условные учебные значения, не предложения страховщиков.

## Сборка и запуск

**macOS** (Xcode Command Line Tools; CMake 3.15+ необязателен):
```bash
xcode-select --install # только если инструменты не установлены
clang++ -std=c++17 -pthread main.cpp -lsqlite3 -o rest_server
./rest_server
```
**Windows** (Visual Studio Build Tools с C++ и CMake, Developer PowerShell):
```powershell
cmake -S . -B build
cmake --build build --config Release
.\build\Release\rest_server.exe
```
**Linux** (GCC, SQLite dev, CMake):
```bash
cmake -S . -B build
cmake --build build
./build/rest_server
```
На Windows используется SQLite из winsqlite3.dll либо sqlite3.dll. Запускать из корня проекта; база создаётся в data/rest.db. Сервер слушает 127.0.0.1:8080. Откройте frontend/index.html. Демонстрационные учётные записи user1, admin1, owner1 (пароль совпадает с именем); реальные данные не вводить.

## Контракт

POST /api/v1.1/works/calc-individual (Authorization: Bearer TOKEN, Content-Type: application/json).

Общие поля — целые числа: mode (1/2), property_type (1 квартира, 2 дом, 3 коммерческий объект), risk_level (1 низкий, 2 средний, 3 высокий), security (0 нет, 1 есть), months (1–12). Ровно одно дополнительное поле: insured_sum (mode=1) или budget (mode=2); оба в целых рублях от 1 до 1 000 000 000.

| Тип имущества | Базовый годовой тариф |
| --- | --- |
| Квартира | 0,15 % |
| Дом | 0,25 % |
| Коммерческий объект | 0,40 % |

Коэффициент риска 1; 1,25; 1,5. Коэффициент защиты 1 без защиты или 0,9 при её наличии. Тариф за срок равен годовому тарифу, умноженному на months/12. Премия — сумма страхования × тариф за срок / 100; округляется до копеек. Обратная задача вычисляет максимум целых рублей страховой суммы без превышения бюджета по неокруглённой премии, не более 1 млрд руб. Расчёт ведётся на целых числах, исключая погрешность при определении максимума.

Прямая задача:
```json
{"mode":1,"property_type":2,"risk_level":2,"security":1,"months":12,"insured_sum":4000000}
```
Обратная задача:
```json
{"mode":2,"property_type":2,"risk_level":2,"security":1,"months":12,"budget":11250}
```
В обоих случаях тариф 0,28125 %, сумма 4 000 000 руб. и премия 11 250 руб. Ответ: mode, insured_sum, annual_tariff_percent, period_tariff_percent, premium, limit_reached (true в обратной задаче при достижении 1 млрд руб.).

## Тестирование

```bash
g++ -std=c++17 tests/test_insurance.cpp -o test_insurance
./test_insurance
```
При наличии CMake: `ctest --test-dir build -C Release --output-on-failure`. Маршрут /api/v1.1/admin/run-tests — 20 базовых и 20 индивидуальных тестов. Запуск HTTP-тестов требует остановить текущий сервер. Скрипты используют временную БД, не меняют существующую.
```bash
python3 tests/http_checks.py ./rest_server insurance evidence_local
python3 tests/capture_coursework.py --binary ./rest_server --api-only --output api_evidence
```
В evidence хранятся действительные протоколы испытаний в Linux. Базовый вариант восстановлен из учебного архива (ROMI/ROAS, 20 тестов, исходная обработка ошибок). Четыре отклонения RBAC сохранены и описаны в отчёте. На macOS (arm64, Apple Clang 21.0.0) подтверждены 13 из 13 HTTP-проверок и 40 из 40 встроенных тестов; протокол — `evidence/macos-checks.json`. Автоматический CI (Build and test) выполняет сборку, модульные и HTTP-тесты на Linux и Windows при каждом push или pull request. Дополнительная проверка macOS сохраняет тот же набор тестов и запускается вручную во вкладке Actions (macOS build and test → Run workflow), поскольку runner macOS периодически недоступен. Результаты локальной проверки macOS приведены в протоколе выше.

## Получение скриншотов на macOS

Распакуйте архив, откройте Terminal и перейдите в каталог проекта. Выполните:
```bash
bash Снять_скриншоты_macOS.command
```
Скрипт установит Playwright в отдельное временное окружение, соберёт сервер, запустит его на временной базе и выполнит реальные HTTP-запросы через браузер. Сохраняет десять PNG и протоколы в папку и ZIP «Скриншоты_ГГГГММДД_ЧЧММСС». Интернет нужен для установки Playwright и при необходимости Chromium. Если порт 8080 занят, остановите другой сервер. Ничего из этой папки не подменяется изображениями-макетами.
