# Лабораторна 8. Логи в EFK

Малий HTTP API на Python генерує JSON-логи. Fluentd приймає їх через HTTP, додає `environment: local-lab` і передає в Elasticsearch. У Kibana ці логи можна переглядати і фільтрувати.

## Запуск

Потрібні Docker Compose v2, Python 3.8+ і приблизно 4 ГБ RAM для Docker. Це локальний стенд: Elasticsearch працює без автентифікації, а всі опубліковані порти прив’язані до 127.0.0.1. Не виставляйте їх в інтернет.

```sh
docker compose up -d --build
python3 demo.py
```

Скрипт надішле три запити, перевірить, що всі три логи потрапили в Elasticsearch і тільки один з них має рівень ERROR, а потім створить представлення даних у Kibana. На старт стеку може піти кілька хвилин.

| Маршрут | Відповідь | Рівень логу |
| --- | --- | --- |
| `/demo/info` | HTTP 200 | INFO |
| `/demo/warn` | HTTP 429 | WARN |
| `/demo/error` | HTTP 503 | ERROR |

Перейдіть на http://127.0.0.1:5601/app/discover, виберіть **Lab 8 API logs** і час **Last 15 minutes**. Для перегляду лише помилок введіть `level: "ERROR"` у режимі KQL. Значення 429 і 503 створюються навмисно, це тестові події.

Зупинити: `docker compose down`. Додайте `--volumes`, лише якщо треба видалити локальні логи.

## Документація

- [Fluentd: HTTP input](https://docs.fluentd.org/input/http)
- [Fluentd: record_transformer](https://docs.fluentd.org/filter/record_transformer)
- [Elastic: Discover](https://www.elastic.co/guide/en/kibana/8.19/discover-get-started.html)
