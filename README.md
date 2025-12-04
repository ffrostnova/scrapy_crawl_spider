# Alkoteka Scrapy Parser

Парсер интернет-магазина [alkoteka.com](https://alkoteka.com), реализованный на Scrapy.  
Собирает товары из списка категорий и формирует JSON-файл в формате тестового задания.

## Возможности

- Использует публичное Web API (`/web-api/v1/product` + `city_uuid` для г. Краснодар).
- Обходит пагинацию и собирает минимум 3 категории (в проекте настроено больше).
- Приводит карточки к структуре:
  `timestamp`, `RPC`, `url`, `title`, `marketing_tags`, `brand`, `section`,  
  `price_data`, `stock`, `assets`, `metadata`, `variants`.
- Поддерживает заготовку под прокси (`SimpleProxyMiddleware`).

## Требования

- Python 3.9+
- Установленный Scrapy (`pip install scrapy`)

## Установка и запуск

```bash
git clone git@github.com:ffrostnova/scrapy_crawl_spider.git
cd scrapy_crawl_spider
python -m venv .venv && source .venv/bin/activate
pip install scrapy
scrapy crawl alkoteka_api -O result.json
```

После выполнения появится `result.json` с подробной информацией по товарам.

## Настройка категорий/региона

- Файл `alkoteka_project/spiders/alkoteka.py`
  - `city_uuid` — UUID города (по умолчанию Краснодар).
  - `categories_slugs` — список категорий для обхода.

## Использование прокси (опционально)

Добавьте прокси в `SimpleProxyMiddleware.proxies` (`alkoteka_project/middlewares.py`).  
Мидлварь уже подключена в `settings.py`.

## Формат результата

Каждая запись в `result.json` соответствует требуемому шаблону тестового задания.


