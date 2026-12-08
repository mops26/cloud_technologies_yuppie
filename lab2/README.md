В этой лабе сначала я скопировала проект 0 лабы в папку lab2, добавила два новых докер файла и .dockerignore, в yml сделала две сети вместо одной и замерила размеры образов и время пересборки.

## Плохой докерфайл

![bad](docs/bad_dockerfile.png)

Bad practices:
1) В нем я не фиксировала версию базового образа, FROM python:latest, из-за чего сборка сначала упала, я заменила ее на python 3.13, для которого нет готовых wheels psycopg2-binary и pydantic-core, pip пытался собрать их из исходников, но не смог
2) нет .dockerignore
3) запуск от root, нет юзера
4) COPY стоит до pip install, поэтому любое изменение кода будет ломать кеш и переустанавливать зависимости
5) apt-get update и install разными RUN, в финальном образе остаются gcc, vim, curl
6) pip install без --no-cache-dir
7) написала пароль БД в env, докер сам предупреждает что не стоит для sensitive data использовать env

## Хороший докерфайл

![good](docs/good_dockerfile.png)

![dockerignore](docs/dockerignore.png)

Исправила все недостатки
1) multi stage build, в финал копируется только готовый venv
2)пользователь app
3) зафиксировала версию базового образа
4) есть .dockerignore чтоб всякий мусор не оставался
5) правильный порядок слоев, сначала requirements, потом pip install, затем main.py
6) healthcheck без curl, через urllib
7) пароль передается через yml, а не в env

![yml](docs/yml.png)

## Результаты замеров:

cats-bad 1,83 GB, 50.08 s
cats-good 292MB, 2.92 s

![размеры образов](docs/images_sizes.png)

![whoami](docs/whoami.png)

![время пересборки](docs/rebuild_time.png)

## Запуск

Все три сервиса поднимаются командой docker compose up -d --build

![compose](docs/compose_ps.png)

![фронт](docs/frontend.png)

## Сетевая изоляция

В docker-compose.yml две сети: front_net и db_net. В db_net только db и backend, а во front_net только frontend и backend. У frontend нет доступа к db.

![изоляция](docs/network_isolation.png)

## Удаление контейнера

Данные PostgreSQL лежат в именованном томе pgdata. Я зафиксировала что вначале было 7 записей, затем удалила контейнер БД, подняла заново и посмотрела количество записей снова, не изменилось

![volume](docs/volume.png)
