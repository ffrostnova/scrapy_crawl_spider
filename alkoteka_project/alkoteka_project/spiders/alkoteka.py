import json
import time

import scrapy

from alkoteka_project.items import ProductItem


class AlkotekaApiSpider(scrapy.Spider):
    """
    Паук для alkoteka.com:

    1. /web-api/v1/product?city_uuid=...&root_category_slug=... — листинг категории.
    2. /web-api/v1/product/{slug}?city_uuid=... — детальная карточка.
    3. На выходе — словари в формате ТЗ (см. ProductItem).
    """

    name = "alkoteka_api"
    allowed_domains = ["alkoteka.com"]

    # UUID города (по ТЗ: регион Краснодар). Убедитесь, что это именно Краснодар.
    city_uuid = "e8240a82-1c05-11ea-8100-00155d2fc707"

    # Список категорий (минимум 3 по ТЗ, здесь больше).
    categories_slugs = [
        "vino",
        "konjak",
        "whisky",
        "rom",
        "tequila",
        "liqueur",
        "pivo",
        "slaboalkogolnye-napitki-2",
        "vino-igristoe",
        "shampanskoe",
        "sider",
        "misc",
    ]

    def start_requests(self):
        """Формируем стартовые запросы к API листинга по каждой категории."""
        per_page = 20
        for slug in self.categories_slugs:
            url = (
                "https://alkoteka.com/web-api/v1/product"
                f"?city_uuid={self.city_uuid}"
                f"&root_category_slug={slug}"
                f"&page=1"
                f"&per_page={per_page}"
            )
            yield scrapy.Request(
                url,
                callback=self.parse_category,
                meta={"slug": slug},
            )

    def parse_category(self, response):
        """Парсим список товаров категории и запускаем детальные запросы."""
        data = json.loads(response.text)

        # В API список товаров лежит в "results", мета — в "meta"
        products = data.get("results", [])
        meta = data.get("meta") or {}

        for product in products:
            slug = product.get("slug")
            if not slug:
                continue

            detail_url = (
                f"https://alkoteka.com/web-api/v1/product/{slug}"
                f"?city_uuid={self.city_uuid}"
            )

            # Пробрасываем часть инфы из листинга в meta.
            yield scrapy.Request(
                detail_url,
                callback=self.parse_product,
                meta={
                    "list_product": product,
                    "category_slug": product.get("category_slug"),
                    "root_category_slug": response.meta.get("slug"),
                },
            )

        # Пагинация
        has_more = meta.get("has_more_pages")
        current_page = meta.get("current_page")
        per_page = meta.get("per_page", 20)
        slug = response.meta.get("slug")

        if has_more and current_page and slug:
            next_page = current_page + 1
            next_url = (
                "https://alkoteka.com/web-api/v1/product"
                f"?city_uuid={self.city_uuid}"
                f"&root_category_slug={slug}"
                f"&page={next_page}"
                f"&per_page={per_page}"
            )
            yield scrapy.Request(
                next_url,
                callback=self.parse_category,
                meta={"slug": slug},
            )

    def parse_product(self, response):
        """Парсим детальную информацию о товаре и приводим к требуемому формату."""
        data = json.loads(response.text)
        product = data.get("results") or {}

        list_product = response.meta.get("list_product") or {}
        category_from_list = list_product.get("category") or {}

        item = ProductItem()

        # --- timestamp ---
        item["timestamp"] = int(time.time())

        # --- RPC (vendor_code) ---
        vendor_code = product.get("vendor_code") or list_product.get("vendor_code")
        item["RPC"] = str(vendor_code) if vendor_code is not None else ""

        # --- url ---
        product_url = list_product.get("product_url")
        if not product_url:
            slug = list_product.get("slug") or ""
            cat_slug = list_product.get("category_slug") or category_from_list.get(
                "slug", ""
            )
            if slug and cat_slug:
                product_url = f"https://alkoteka.com/product/{cat_slug}/{slug}"
        item["url"] = product_url or ""

        # --- title (добавляем объем/цвет) ---
        base_title = product.get("name") or list_product.get("name") or ""
        filter_labels = product.get("filter_labels") or list_product.get(
            "filter_labels"
        ) or []

        volume_label = next(
            (f.get("title") for f in filter_labels if f.get("filter") == "obem"),
            None,
        )
        color_label = next(
            (f.get("title") for f in filter_labels if f.get("filter") == "cvet"),
            None,
        )

        title_parts = [base_title] if base_title else []
        if volume_label and volume_label not in base_title:
            title_parts.append(volume_label)
        if color_label and color_label not in base_title:
            title_parts.append(color_label)
        item["title"] = ", ".join(p for p in title_parts if p) if title_parts else ""

        # --- marketing_tags ---
        marketing_tags = []

        # Из фильтров
        for fl in filter_labels:
            code = fl.get("filter")
            if code in {"tovary-so-skidkoi", "novinka", "do-10-onlayn"}:
                t = fl.get("title")
                if t:
                    marketing_tags.append(t)

        # Из price_details (например «Выгодная цена»)
        for pd in product.get("price_details") or []:
            t = pd.get("title")
            if t:
                marketing_tags.append(t)

        item["marketing_tags"] = marketing_tags

        # --- brand ---
        brand = ""
        for block in product.get("description_blocks") or []:
            if block.get("code") == "brend":
                values = block.get("values") or []
                if values:
                    brand = values[0].get("name", "") or ""
                break
        item["brand"] = brand

        # --- section ---
        # например: ['Слабоалкогольные напитки', 'Пиво']
        category = product.get("category") or category_from_list
        section = []
        if category:
            parent = category.get("parent") or {}
            if parent.get("name"):
                section.append(parent["name"])
            if category.get("name"):
                section.append(category["name"])
        item["section"] = section

        # --- price_data ---
        price = product.get("price") or list_product.get("price")
        prev_price = product.get("prev_price") or list_product.get("prev_price")

        try:
            price = float(price) if price is not None else None
        except (TypeError, ValueError):
            price = None

        try:
            prev_price = float(prev_price) if prev_price is not None else None
        except (TypeError, ValueError):
            prev_price = None

        current = price if price is not None else prev_price or 0.0
        original = prev_price if prev_price is not None else current

        sale_tag = ""
        if original and original > current:
            discount = round((original - current) / original * 100)
            sale_tag = f"Скидка {int(discount)}%"

        item["price_data"] = {
            "current": float(current) if current is not None else 0.0,
            "original": float(original) if original is not None else 0.0,
            "sale_tag": sale_tag,
        }

        # --- stock ---
        in_stock = bool(product.get("available", True))

        count = product.get("quantity_total")
        if count is None:
            availability = product.get("availability") or {}
            stores = availability.get("stores") or []
            total = 0
            for s in stores:
                q = s.get("quantity")
                if not q:
                    continue
                # формат "7 шт"
                parts = str(q).split()
                try:
                    total += int(parts[0])
                except (ValueError, IndexError):
                    continue
            count = total if total > 0 else 0

        try:
            count_int = int(count) if count is not None else 0
        except (TypeError, ValueError):
            count_int = 0

        item["stock"] = {
            "in_stock": in_stock,
            "count": count_int,
        }

        # --- assets ---
        main_image = product.get("image_url") or list_product.get("image_url") or ""
        item["assets"] = {
            "main_image": main_image,
            "set_images": [main_image] if main_image else [],
            "view360": [],
            "video": [],
        }

        # --- metadata ---
        metadata = {}

        # описание
        text_blocks = product.get("text_blocks") or []
        description = ""
        if text_blocks:
            description = text_blocks[0].get("content", "") or ""
        metadata["__description"] = description

        if vendor_code is not None:
            metadata["Артикул"] = str(vendor_code)
        if product.get("country_name"):
            metadata["Страна"] = product["country_name"]

        # характеристики из description_blocks
        for block in product.get("description_blocks") or []:
            title = block.get("title")
            if not title:
                continue

            value = ""
            btype = block.get("type")

            if btype == "select":
                names = [
                    v.get("name")
                    for v in (block.get("values") or [])
                    if v.get("name")
                ]
                value = ", ".join(names)
            elif btype == "range":
                u = block.get("unit") or ""
                v_min = block.get("min")
                v_max = block.get("max")
                if v_min is not None and v_max is not None:
                    if v_min == v_max:
                        value = f"{v_min}{u}"
                    else:
                        value = f"{v_min}–{v_max}{u}"

            if value:
                metadata[title] = value

        item["metadata"] = metadata

        # --- variants ---
        # На сайте для одного slug явных вариантов (объем/цвет) как отдельных
        # сущностей нет, считаем 0.
        item["variants"] = 0

        yield item


