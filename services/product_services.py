from odoo import fields
from ..utils.responses import SuccessResponse, ErrorResponse, StatusCode, ApiMessageResponse


def _get_product_images(product):
    """Get all product images"""
    return [{
        'id': image.id,
        'url': f"/web/image/product.image/{image.id}/image_1920",
        'thumbnail': f"/web/image/product.image/{image.id}/image_512",
        'alt_text': image.name or product.name,
    } for image in product.product_template_image_ids]


class ProductService:
    def __init__(self, request):
        self.request = request

    @staticmethod
    def prepare_product_domain(search_query, category_id, in_stock, **kwargs):
        """Prepare search domain for products"""
        domain = [
            ('sale_ok', '=', True),
            ('is_published', '=', True),
            ('active', '=', True)
        ]
        if search_query:
            domain += [
                '|', '|', '|',
                ('name', 'ilike', search_query),
                ('default_code', 'ilike', search_query),
                ('description', 'ilike', search_query),
                ('description_sale', 'ilike', search_query)
            ]

        if category_id and category_id.isdigit():
            domain.append(('public_categ_ids', 'child_of', int(category_id)))

        if in_stock:
            domain.append(('qty_available', '>', 0))

        if kwargs.get('price_min'):
            domain.append(('list_price', '>=', float(kwargs['price_min'])))
        if kwargs.get('price_max'):
            domain.append(('list_price', '<=', float(kwargs['price_max'])))

        return domain

    def get_pricelist_for_currency(self, currency_code):
        """Get a singleton pricelist for the specified currency"""
        if not currency_code:
            return None

        company = self.request.env['res.company'].sudo()._get_main_company()
        return self.request.env['product.pricelist'].sudo().search([
            ('currency_id.name', '=', currency_code),
            ('active', '=', True),
            ('company_id', '=', company.id)
        ], limit=1)

    def get_products_with_pagination(self, domain, context, page, per_page):
        """Get products with pagination"""
        ProductTemplate = self.request.env['product.template'].with_context(context).sudo()
        total_products = ProductTemplate.search_count(domain)
        products = ProductTemplate.search(
            domain,
            offset=(page - 1) * per_page,
            limit=per_page
        )
        return products, total_products

    def prepare_success_response(self, products, pricelist, context, page, per_page, total_products, user=None):
        """Prepare success response with products"""
        data = self._prepare_product_data(products, pricelist, context, user)
        meta = {
            'current_page': page,
            'per_page': per_page,
            'total': total_products,
            'total_pages': (total_products + per_page - 1) // per_page,
        }
        return SuccessResponse(
            message=ApiMessageResponse.SUCCESS.value[1],
            data={'products': data, 'meta': meta}
        ).to_response()

    def _prepare_product_data(self, products, pricelist, context, user=None):
        """Prepare product data for response"""
        ProductProduct = self.request.env['product.product'].with_context(context)
        company = self.request.env['res.company'].sudo()._get_main_company()

        currency = pricelist.currency_id if pricelist else company.currency_id
        result = []

        for product in products:
            variants = ProductProduct.sudo().search([
                ('product_tmpl_id', '=', product.id),
                ('active', '=', True)
            ])
            if not variants:
                continue

            # Categories
            categories = self._get_category_hierarchy(product, context.get('lang'))
            main_category = categories[0][-1] if categories else None

            # Inventory
            total_qty = sum(v.qty_available for v in variants)

            # Pricing
            price = self._get_product_price(product.with_context(context), pricelist, currency)
            original_price = product.list_price
            if currency and currency != product.currency_id:
                original_price = product.sudo().currency_id._convert(
                    original_price, currency, product.company_id, fields.Date.today()
                )

            has_discount = price < original_price
            discount_percentage = round(((original_price - price) / original_price) * 100, 2) if has_discount else 0.0

            # Variant data
            variant_data = []
            product_in_wishlist = False
            for variant in variants:
                variant_price = self._get_variant_price(variant.with_context(context), pricelist, currency)
                variant_in_wishlist = self._check_wishlist(variant, user) if user else False
                variant_data.append({
                    'id': variant.id,
                    'sku': variant.default_code or '',
                    'barcode': variant.barcode or '',
                    'name': variant.display_name,
                    'price': variant_price,
                    'in_wishlist': variant_in_wishlist,
                    'original_price': original_price,
                    'has_discount': has_discount,
                    'discount_percent': discount_percentage,
                    'in_stock': variant.qty_available > 0,
                    'stock_quantity': variant.qty_available,
                    'weight': variant.weight,
                    'volume': variant.volume,
                    'attributes': self._get_variant_attributes(variant),
                    'images': self._get_variant_images(variant)
                })
                if variant_in_wishlist:
                    product_in_wishlist = True

            # Prepare product dict
            product_data = {
                'id': product.id,
                'name': product.name,
                'description': product.description_sale or '',
                'categories': categories,
                'main_category': main_category,
                'product_variant_id': product.product_variant_id.id,
                'meta_title': product.website_meta_title or product.name,
                'meta_description': product.website_meta_description or product.description_sale or '',
                'meta_keywords': product.website_meta_keywords or '',
                'rating': product.rating_avg or 0,
                'rating_count': product.rating_count or 0,
                'tags': [t.name for t in product.product_tag_ids],
                'delivery_info': {'weight': product.weight, 'volume': product.volume},
                'price': price,
                'original_price': original_price,
                'has_discount': has_discount,
                'discount_percent': f"{discount_percentage}%",
                'currency': {"code": currency.name, "symbol": currency.symbol},
                'in_stock': total_qty > 0,
                'stock_quantity': total_qty,
                'in_wishlist': product_in_wishlist,
                'main_image': self._get_image_url(product),
                'images': _get_product_images(product),
                'attributes': [],
                'variants': variant_data,
                'has_variants': product.product_variant_count > 1,
            }
            result.append(product_data)

        return result

    @staticmethod
    def _get_product_price(product, pricelist, currency):
        """Get product price"""
        if not pricelist:
            return currency.round(product.list_price)
        price, _ = pricelist._get_product_price_rule(product=product, quantity=product.qty_available, target_currency=currency)
        return currency.round(price)

    @staticmethod
    def _get_variant_price(variant, pricelist, currency):
        """Get variant price"""
        if not pricelist:
            return currency.round(variant.lst_price)
        price, _ = pricelist._get_product_price_rule(product=variant, quantity=variant.qty_available, target_currency=currency)
        return currency.round(price)

    # ---------------- Helper methods ----------------
    def _check_wishlist(self, variant, user):
        return bool(self.request.env['product.wishlist'].sudo().search([
            ('partner_id', '=', user.sudo().partner_id.id),
            ('product_id', '=', variant.id)
        ], limit=1))

    @staticmethod
    def _get_variant_attributes(variant):
        return [{
            'attribute_id': attr.attribute_id.id,
            'attribute_name': attr.attribute_id.name,
            'value_id': attr.product_attribute_value_id.id,
            'value_name': attr.product_attribute_value_id.name,
            'html_color': attr.product_attribute_value_id.html_color,
            'image_url': ProductService._get_attribute_image_url(attr.product_attribute_value_id)
        } for attr in variant.product_template_attribute_value_ids]

    @staticmethod
    def _get_variant_images(variant):
        return [{
            'id': img.id,
            'url': f"/web/image/product.image/{img.id}/image_1920",
            'thumbnail': f"/web/image/product.image/{img.id}/image_512",
            'alt_text': img.name or variant.display_name
        } for img in variant.product_variant_image_ids]

    @staticmethod
    def _get_image_url(product):
        if not product.image_1920:
            return None
        return f"/web/image/product.template/{product.id}/image_1920?unique={fields.Datetime.to_string(product.write_date)}"

    @staticmethod
    def _get_attribute_image_url(attr_value):
        if attr_value.image and attr_value.image != 'False':
            return f"/web/image/product.attribute.value/{attr_value.id}/image"
        return None

    def _get_category_hierarchy(self, product, lang):
        """Get full category paths"""
        category_obj = self.request.env['product.public.category'].with_context(lang=lang)
        categories = []
        for cat in product.public_categ_ids:
            path = []
            current = cat
            while current:
                path.insert(0, {'id': current.id, 'name': current.name})
                current = current.parent_id
            if path:
                categories.append(path)
        return categories
