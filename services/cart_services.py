from odoo import fields
from ..utils.responses import SuccessResponse, ErrorResponse, StatusCode, ApiMessageResponse
from .product_services import ProductService


class CartServices:
    def __init__(self, request):
        self.request = request

    def get_or_create_cart(self, env, partner, context, pricelist=None):
        """Get or create cart for partner"""
        SaleOrder = env['sale.order']
        domain = [
            ('partner_id', '=', partner.id),
            ('state', '=', 'draft'),
            ('website_id', '!=', False)
        ]
        if pricelist:
            domain.append(('pricelist_id', '=', pricelist.id))

        order = SaleOrder.sudo().with_context(context).search(domain, limit=1, order='id desc')

        if not order:
            data = None
            if pricelist:
                data = {
                    'partner_id': partner.id,
                    'website_id': self.request.env['website'].sudo().search([('id', '=', 1)], limit=1).id,
                    'pricelist_id': pricelist.id
                }
            else:
                data = {
                    'partner_id': partner.id,
                    'website_id': self.request.env['website'].sudo().search([('id', '=', 1)], limit=1).id
                }
            order = SaleOrder.sudo().create(data)

        return order

    def _get_variant_attributes(self, product, context):
        """Get variant attributes for display"""
        return [{
            'attribute_id': attr.attribute_id.id,
            'name': attr.attribute_id.name,
            'value': attr.name
        } for attr in product.product_template_attribute_value_ids.with_context(context)]

    def add_product_to_cart(self, env, pricelist, user, context, product_data):
        try:
            # Get or create cart
            order = self.get_or_create_cart(env, user.partner_id, context, pricelist)
            product = ProductService(self.request).check_product_exists(product_data['product_id'])
            if isinstance(product, ErrorResponse):
                return product

            # Add to cart
            order._cart_update(
                product_id=product.id,
                add_qty=product_data['quantity'],
                attributes=product_data.get('variant_attributes', {}),
            )

            return SuccessResponse(
                status_code=StatusCode.SUCCESS,
                message=ApiMessageResponse.CART_ITEM_ADDED.value[1],
                data=self.prepare_cart_data(order, context)
            )
        except Exception as e:
            return ErrorResponse(
                status_code=StatusCode.INTERNAL_SERVER_ERROR,
                message=ApiMessageResponse.SERVER_ERROR.value[1],
                status=ApiMessageResponse.SERVER_ERROR.value[0],
                errors={'server': str(e)}
            )

    def remove_product_from_cart(self, env, user, context, pricelist, line_id):
        try:
            # Get cart
            order = self.get_or_create_cart(env, user.partner_id, context, pricelist)
            line = env['sale.order.line'].sudo().search([
                ('id', '=', int(line_id)),
                ('order_id', '=', order.id)
            ], limit=1)

            if not line:
                return ErrorResponse(
                    status_code=StatusCode.NOT_FOUND,
                    message=ApiMessageResponse.CART_ITEM_NOT_FOUND.value[1],
                    errors={'line_id': 'Cart item not found'}
                )

            # Remove line
            line.unlink()

            return SuccessResponse(
                status_code=StatusCode.SUCCESS,
                message=ApiMessageResponse.CART_ITEM_REMOVED.value[1],
                data=self.prepare_cart_data(order, context)
            )
        except Exception as e:
            return ErrorResponse(
                message=ApiMessageResponse.SERVER_ERROR.value[1],
                status=ApiMessageResponse.SERVER_ERROR.value[0],
                status_code=StatusCode.INTERNAL_SERVER_ERROR
            )

    def update_product_cart(self, env, user, context, line_id, new_quantity):
        try:
            # Get Cart pricelist
            pricelist = ProductService(self.request).get_pricelist_for_currency(user.preferred_currency_id.name)
            print(user.preferred_currency_id.name)
            print(pricelist)
            # Get cart line
            line = env['sale.order.line'].sudo().with_user(user).search([
                ('id', '=', int(line_id)),
                ('order_id.partner_id', '=', user.partner_id.id),
                ('order_id.state', '=', 'draft'),
                ('order_id.pricelist_id', '=', pricelist.id)
            ], limit=1)

            if not line:
                return ErrorResponse(
                    status_code=StatusCode.NOT_FOUND,
                    message=ApiMessageResponse.CART_ITEM_NOT_FOUND.value[1],
                    errors={'line_id': 'Cart item not found'}
                )

            # Update quantity
            line.sudo().order_id.with_context(context)._cart_update(
                product_id=line.product_id.id,
                line_id=line.id,
                set_qty=float(new_quantity)
            )

            return SuccessResponse(
                status_code=StatusCode.SUCCESS,
                message=ApiMessageResponse.CART_ITEM_UPDATED.value[1],
                data={
                    'line_id': line.id,
                    'new_quantity': new_quantity,
                    'new_price': line.price_total,
                    'cart_total': line.order_id.amount_total
                }
            )
        except Exception as e:
            return ErrorResponse(
                status_code=StatusCode.INTERNAL_SERVER_ERROR,
                message=ApiMessageResponse.SERVER_ERROR.value[1],
                status=ApiMessageResponse.SERVER_ERROR.value[0],
                errors={'server': str(e)}
            )

    def prepare_cart_data(self, order, context):
        """Format cart data with detailed tax information"""
        order = order.with_context(context)

        # Calculate tax percentages and breakdown
        tax_details = self._get_tax_breakdown(order)

        return {
            'id': order.id,
            'amount_total': order.amount_total,
            'amount_untaxed': order.amount_untaxed,
            'tax_information': tax_details,
            'currency': {
                'code': order.currency_id.name,
                'symbol': order.currency_id.symbol,
                'position': order.currency_id.position,
                'decimal_places': order.currency_id.decimal_places
            },
            'items': [self._prepare_cart_line_data(line, context) for line in order.order_line],
            'item_count': len(order.order_line)
        }

    def _get_tax_breakdown(self, order):
        """Calculate detailed tax information"""
        tax_lines = order.order_line.mapped('tax_id')
        tax_groups = {}

        # Group taxes by name/rate
        for line in order.order_line:
            for tax in line.tax_id:
                key = (tax.name, tax.amount)
                if key not in tax_groups:
                    tax_groups[key] = {
                        'name': tax.name,
                        'rate': tax.amount,
                        'amount': 0.0,
                        'percentage': f"{tax.amount}%"
                    }
                tax_groups[key]['amount'] += line.price_tax

        # Convert to list and calculate percentages
        tax_list = list(tax_groups.values())
        total_tax = order.amount_tax

        for tax in tax_list:
            tax['percentage_of_total'] = f"{round((tax['amount'] / total_tax) * 100, 2)}%" if total_tax else "0%"

        return {
            'total_tax': order.amount_tax,
            'tax_breakdown': tax_list,
            'tax_percentage_over_subtotal': f"{round((order.amount_tax / order.amount_untaxed) * 100, 2)}%" if order.amount_untaxed else "0%"
        }

    def _prepare_cart_line_data(self, line, context):
        """Enhanced line data with tax details"""
        line = line.with_context(context)
        return {
            'id': line.id,
            'product_id': line.product_id.id,
            'product_name': line.product_id.display_name,
            'quantity': line.product_uom_qty,
            'price_unit': line.price_unit,
            'price_total': line.price_total,
            'tax_details': self._get_line_tax_details(line),
            'currency': line.currency_id.name,
            'image_url': f"/web/image/product.product/{line.product_id.id}/image_128",
            'variant_attributes': self._get_variant_attributes(line.product_id, context)
        }

    def _get_line_tax_details(self, line):
        """Get tax details for a specific line"""
        return {
            'tax_amount': line.price_tax,
            'tax_rate': f"{sum(line.tax_id.mapped('amount'))}%",
            'tax_included': any(tax.price_include for tax in line.tax_id),
            'tax_breakdown': [{
                'name': tax.name,
                'rate': f"{tax.amount}%",
                'amount': line.price_total - (line.price_total / (1 + tax.amount / 100))
            } for tax in line.tax_id]
        }
