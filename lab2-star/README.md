В этой лабе я делала самовосстановление и лимиты под нагрузкой. Запускала всё в GitHub Codespaces, потому что Docker Desktop на локальной машине не установился (возникли проблемы с WSL).

**1. Самовосстановление**

В docker-compose.yml для сервисов я добавила:

- healthcheck:
  - db: pg_isready -U cats -d cats;
  - backend: python-запрос на http://127.0.0.1:8000/health.
- restart: unless-stopped у всех сервисов. Если контейнер упал сам, докер его поднимет.
- depends_on с condition: service_healthy: backend стартует только после здоровой БД, frontend после здорового backend.

В main.py добавила:

- GET /health для healthcheck. Он не ходит в БД, иначе backend считался бы unhealthy каждый раз, когда падает БД.
- GET /health/db, который делает SELECT 1. Он нужен для демонстрации: 200, если БД жива, 500, если нет.
- connect_timeout=3 в параметрах подключения, чтобы запросы не висели, пока БД недоступна.

Переподключаться к БД backend умел и раньше: он открывает новое соединение на каждый запрос, поэтому после возвращения БД всё работает без перезапуска backend.

![](docs/image.png)
![](docs/image-1.png)

**Демонстрация**

Сначала добавила запись Barsik через POST. Потом запустила в одном терминале цикл, который опрашивает /health/db каждые 0.1 с, а в другом уронила БД.

С первого раза не получилось, убивала БД через docker compose kill db, и она не поднялась: статус Exited (137) (скрин для подтверждения я потеряла). Чтобы показать именно аварию, убила главный процесс Postgres изнутри контейнера: docker compose exec db kill -QUIT 1

В итоге наблюдатель показал 200 → 500 → 500 → 500 → 200, то есть БД была недоступна примерно полсекунды. После этого:

- db показывает Up 8 seconds (healthy), а backend и frontend работают 34 минуты без перезапуска. БД подняла заново, остальное не трогала.
- запись Barsik на месте, потому что данные лежат в именованном томе pgdata
- в логах БД видно database system was interrupted и automatic recovery in progress, потом ready to accept connections

![](docs/image-2.png)
![](docs/image-3.png)
![](docs/image-4.png)

**2. Лимиты под нагрузкой**

Нагрузку давала утилитой hey (-z 30s -c 50) и смотрела docker stats. 

**Троттлинг CPU: backend 0.1 CPU / 128M, GET**

- в docker stats CPU backend около 10%;
- cpu.stat: nr_throttled 535 из nr_periods 541, то есть процесс был притормозён почти в каждом периоде, суммарно около 62 с ожидания (throttled_usec 62066996);
- hey: только 25 ответов 200 и 16 648 ошибок connection reset by peer. Успешные ответы шли 6–20 с (в среднем 13 с).
- RestartCount=3, OOMKilled=false. Судя по логам, backend не падал с ошибкой Python. Почему он перезапускался, я точно не выяснила. Возможно, healthcheck не успевал отвечать за таймаут из-за нагрузки, но это не проверено.

![](docs/image-5.png)
![](docs/image-6.png)
![](docs/image-7.png)

**OOM: backend 0.5 CPU / 16M**

- docker inspect: OOMKilled=true, ExitCode=137, RestartCount=11, статус Restarting
- backend убивается по памяти раз за разом, а restart: unless-stopped каждый раз его поднимает
- docker compose up -d завершился ошибкой dependency backend failed to start ... unhealthy, frontend остался в статусе Created: он ждёт здорового backend
- логи backend пустые: процесс убивают раньше, чем он что-то успевает написать

![](docs/image-8.png)
![](docs/image-9.png)
![](docs/image-10.png)

**Подбор значений**

Сравнивала на одной нагрузке (GET, -c 50, 30 с):

| Лимиты backend | 200 OK | Ошибки | Что наблюдала |
| --- | --- | --- | --- |
| 0.1 CPU / 128M | 25 | 16 648 (connection reset) | троттлинг (535 из 541 периодов), RestartCount=3, ответы 6–20 с |
| 0.5 CPU / 512M | 204 | 14 (таймауты hey по 20 с) | работает, средний ответ 7.3 с |
| 0.5 CPU / 256M | 191 | 0 | стабильно: OOMKilled=false, RestartCount=0, память 193.6 MiB из 256 MiB (~76%), CPU около 51% |
| 0.5 CPU / 16M | — (не стартует) | — | OOM, RestartCount=11 |

В строках 0.1 CPU / 128M и 0.5 CPU / 512M различается и CPU, и память, так что разницу нельзя целиком списать на CPU.

![](docs/image-11.png)
![](docs/image-12.png)

**Итоговые лимиты (стабильные значения)**

Лимиты заданы в docker-compose.yml через `deploy.resources.limits`:

- backend: 0.5 CPU / 256M (держит нагрузку без перезапусков, запас по памяти около 25%);
- db: 0.5 CPU / 256M (под нагрузкой около 55 MiB и до 6% CPU);
- frontend: 0.25 CPU / 64M (около 10 MiB, CPU около 0%).