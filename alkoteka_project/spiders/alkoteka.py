import scrapy
import json
import time

from alkoteka_project.items import ProductItem


class AlkotekaApiSpider(scrapy.Spider):
    name = "alkoteka_api"
    allowed_domains = ["alkoteka.com"]
    custom_settings = {
        "FEEDS": {
            "result.json": {
                "format": "json",
                "encoding": "utf8",
                "overwrite": True
            }
        }
    }

    city_uuid = "e8240a82-1c05-11ea-8100-00155d2fc707"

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
        "misc"
    ]

    def start_requests(self):
        for slug in self.categories_slugs:
            url = f"https://alkoteka.com/web-api/v1/product?city_uuid={self.city_uuid}&root_category_slug={slug}&page=1&per_page=20"
            yield scrapy.Request(url, callback=self.parse_category, meta={"slug": slug})

    def parse_category(self, response):
        try:
            data = json.loads(response.text)
        except json.JSONDecodeError:
            self.logger.error(f"Failed to parse JSON from {response.url}")
            return

        # В реальном API список товаров лежит в поле "results"
        products = data.get("results") or []

        for product in products:
            item = ProductItem()

            # timestamp
            item["timestamp"] = int(time.time())

            # RPC (vendor_code)
            vendor_code = product.get("vendor_code")
            item["RPC"] = str(vendor_code) if vendor_code is not None else ""

            # URL карточки товара
            item["url"] = product.get("product_url") or ""

            # title (+ объём / цвет, если есть в фильтрах)
            base_title = product.get("name") or ""
            filter_labels = product.get("filter_labels") or []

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

            # marketing_tags – из action_labels
            marketing_tags = []
            for al in product.get("action_labels") or []:
                t = al.get("title")
                if t:
                    marketing_tags.append(t)
            item["marketing_tags"] = marketing_tags

            # brand – в выдаче категории нет, оставляем пустым (будет заполнено при парсинге детальной страницы)
            item["brand"] = ""

            # section – иерархия разделов
            section = []
            category = product.get("category") or {}
            parent = category.get("parent") or {}
            if parent.get("name"):
                section.append(parent["name"])
            if category.get("name"):
                section.append(category["name"])
            item["section"] = section

            # price_data
            price = product.get("price")
            prev_price = product.get("prev_price")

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

            # stock
            in_stock = bool(product.get("available", True))
            count = product.get("quantity_total") or 0
            try:
                count = int(count)
            except (TypeError, ValueError):
                count = 0
            item["stock"] = {"in_stock": in_stock, "count": count}

            # assets
            main_image = product.get("image_url") or ""
            item["assets"] = {
                "main_image": main_image,
                "set_images": [main_image] if main_image else [],
                "view360": [],
                "video": [],
            }

            # metadata – описание в листинге нет, заполняем базовые поля
            metadata = {"__description": ""}
            if vendor_code is not None:
                metadata["Артикул"] = str(vendor_code)
            item["metadata"] = metadata

            # variants – по листингу считать сложно, ставим 0
            item["variants"] = 0

            yield item

        slug = response.meta["slug"]

        # Пагинация по данным API
        meta_info = data.get("meta") or {}
        has_more = meta_info.get("has_more_pages")
        current_page = meta_info.get("current_page")
        per_page = meta_info.get("per_page", 20)

        if has_more and current_page and slug:
            next_page = current_page + 1
            next_url = (
                f"https://alkoteka.com/web-api/v1/product"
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
