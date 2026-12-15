## Пайплайн

Файл `.github/workflows/ci.yml`, запускается на push в main при изменениях в `lab2/backend`, `lab3` и в самом workflow. Стадии:

1. **lint-test**: `ruff check` и `pytest` (тест в `lab3/tests/`, БД не нужна).
2. **build-scan**: сборка образа из лабы 2 (`docker/build-push-action`), отчёт Trivy по HIGH и CRITICAL (не валит пайплайн) и security-gate: Trivy падает на CRITICAL.
3. **deploy**: заглушка, запускается только если предыдущие стадии зелёные (`needs`).

Что я сделала:

- кеширование: зависимости pip (`cache: pip`) и слои Docker (`cache-from/cache-to: type=gha`);
- секретов в yaml нет, права токена `contents: read`;
- версии экшенов зафиксированы тегами (`@v4`, `@v5`, `@v6`, `trivy-action@v0.36.0`). Строже было бы закрепить по SHA коммита: в марте 2026 теги `trivy-action` перезаписали вредоносным кодом, из-за чего старые теги вроде `0.28.0` пришлось пересоздавать. У меня на этом тоже упал первый прогон (`unable to find version 0.28.0`).

## 1. Пайплайн ловит плохой код

Я намеренно сломала тест: в `lab3/tests/test_api.py` поменяла ожидаемый статус `422` на `200` (коммит `demo: failing test`).

Результат: `lint-test` красный, `build-scan` и `deploy` пропущены, т.е. плохой код до сборки образа и деплоя не дошел. После `git revert` пайплайн снова зелёный.

![](docs/image.png)
!![](docs/image-1.png)

## 2. Security-gate

Gate: `trivy image` с `severity: CRITICAL` и `exit-code: 1`. Образ собирается из Dockerfile лабы 2 (`Dockerfile.good`, база `python:3.11.9-slim-bookworm`).

**До.** Gate упал: в образе нашлось 11 CRITICAL (пакеты Debian 12.7: `libexpat1`, `libgnutls30`, `libssl3`, `openssl`, `perl-base`, `libsqlite3-0`, `zlib1g`). Образ с закреплённой версией `3.11.9` заморожен во времени, поэтому за два года в нём накопились устаревшие пакеты Debian. Деплой не запустился.

![](docs/image-2.png)
![](docs/image-3.png)
![](docs/image-4.png)
![](docs/image-5.png)
![](docs/image-6.png)
![](docs/image-7.png)

**Что чинила.** Взяла свежий патч-релиз той же базы (`python:3.11.18-slim-bookworm`, Debian 12.15), тоже закреплённый на конкретную версию, и вынесла исправленный Dockerfile в `lab3/Dockerfile.fixed` (файлы лабы 2 не менялись).

| | Debian | Python-пакеты | Всего |
|---|---|---|---|
| до (`3.11.9-slim`, Debian 12.7) | 157 (HIGH 146, CRITICAL 11) | 9 (HIGH 9, CRITICAL 0) | **HIGH 155, CRITICAL 11** |
| после (`3.11.18-slim`, Debian 12.15) | 87 (HIGH 85, CRITICAL 2) | 7 (HIGH 7, CRITICAL 0) | **HIGH 92, CRITICAL 2** |

![](docs/image-9.png)
![](docs/image-10.png)
![](docs/image-11.png)
![](docs/image-12.png)
![](docs/image-13.png)
![](docs/image-14.png)
![](docs/image-15.png)
![](docs/image-16.png)
![](docs/image-17.png)
![](docs/image-18.png)
![](docs/image-19.png)
![](docs/image-20.png)
![](docs/image-21.png)
![](docs/image-22.png)
![](docs/image-23.png)
![](docs/image-24.png)
![](docs/image-25.png)
![](docs/image-26.png)
![](docs/image-27.png)
![](docs/image-28.png)
![](docs/image-29.png)
![](docs/image-30.png)
![](docs/image-31.png)
![](docs/image-32.png)
![](docs/image-33.png)
![](docs/image-34.png)
![](docs/image-35.png)
![](docs/image-36.png)
![](docs/image-37.png)
![](docs/image-38.png)

**Что закрыть не удалось и почему.** Остались 2 CRITICAL, и исправления для них нет в самом Debian (столбец `Fixed Version` пустой):

- `zlib1g`, CVE-2023-45853, статус `will_not_fix`: в Debian решили не выпускать исправление. Из описания уязвимость в функции создания zip-архивов, наш сервис архивы не создаёт;
- `libsqlite3-0`, CVE-2025-7458, статус `affected`: исправления пока нет. Приложение работает с PostgreSQL, а `libsqlite3-0` стоит в образе как зависимость Debian.

Это моя оценка по описаниям CVE, на практике не проверялась. Поэтому в gate добавлено `ignore-unfixed: "true"`: он блокирует всё, что можно исправить обновлением, и не блокирует неисправимое.

После фикса пайплайн зелёный: образ собран, просканирован, deploy-заглушка выполнена. Зеленая галочка на гите ощущается как второе пришествие...

![](docs/image-8.png)

## Выводы

- Закрепленная версия базового образа дает воспроизводимость, но не обновляется сама: образ надо периодически пересобирать со свежей базой, и скан в CI это вовремя показывает.
- Тег экшена в `uses:` можно перезаписать, поэтому для критичных экшенов (вроде сканера безопасности) надёжнее закреплять SHA коммита.
- Gate на CRITICAL с `ignore-unfixed` не мешает работе из-за уязвимостей, которые ни мы, ни Debian исправить не можем.