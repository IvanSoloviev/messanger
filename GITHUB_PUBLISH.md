# Как опубликовать этот репозиторий в GitHub

Сейчас в репозитории нет `origin`, поэтому коммиты есть только локально.

## Вариант 1 (быстро): через готовый скрипт

Из корня проекта (`/workspace/messanger`) запусти:

```bash
./scripts/connect_github_remote.sh <URL_твоего_репозитория> work
```

Примеры URL:

- SSH: `git@github.com:<username>/messanger.git`
- HTTPS: `https://github.com/<username>/messanger.git`

После выполнения ветка `work` появится в GitHub.

## Вариант 2 (вручную)

```bash
git remote add origin <URL_твоего_репозитория>
git push -u origin work
```

Если `origin` уже существует:

```bash
git remote set-url origin <URL_твоего_репозитория>
git push -u origin work
```

## Проверка

```bash
git remote -v
git branch -vv
```

## Дальше: создать Pull Request

После push можно открыть PR из `work` в `main` через UI GitHub.
