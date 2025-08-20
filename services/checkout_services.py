import math
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from typing import List, Optional, Dict, Any

from odoo.tools.safe_eval import datetime
from ..utils.responses import ErrorResponse, StatusCode, ApiMessageResponse, SuccessResponse
from ..utils.date import format_iso_datetime, format_date
import logging
import re

_logger = logging.getLogger(__name__)


@dataclass
class AddressData:
    id: int
    name: str
    street: str
    city: str
    street2: Optional[str] = None
    zip: Optional[str] = None
    country: Optional[str] = None
    state: Optional[str] = None
    phone: Optional[str] = None


@dataclass
class OrderLineData:
    id: int
    product_id: int
    quantity: float
    price_unit: float
    price_subtotal: float
    price_total: Optional[float] = None
    product_name: Optional[str] = None
    product_default_code: Optional[str] = None
    quantity_delivered: Optional[float] = None
    quantity_invoiced: Optional[float] = None
    taxes: Optional[List[Dict[str, Any]]] = None
    image_url: Optional[str] = None


@dataclass
class InvoiceData:
    id: int
    name: str
    state: str
    amount_total: float
    amount_residual: float
    payment_state: str
    invoice_date: Optional[str] = None
    invoice_date_due: Optional[str] = None


@dataclass
class OrderData:
    id: int
    name: str
    order_date: Optional[str]
    order_time: Optional[str]
    amount_total: float
    amount_tax: float
    amount_untaxed: float
    state: str
    partner_id: int
    partner_name: str
    invoice_status: str
    order_lines: list[dict[str, Any]]
    shipping_address: Optional[dict[str, Any]] = None
    delivery_status: Optional[str] = None
    payment_status: Optional[str] = None
    invoices: Optional[List[InvoiceData]] = None


class CheckoutServices:
    def __init__(self, request):
        self.request = request

    def _get_order_domain(self, user_id: int, order_id: Optional[int] = None, state: List[str] = None) -> List[tuple]:
        """Generate domain for order search."""
        domain = [
            ('partner_id', '=', user_id),
            ('website_id', '!=', False)
        ]
        if order_id:
            domain.append(('id', '=', order_id))
        if state:
            domain.append(('state', 'in', state))
        return domain

    def _format_order_line(self, line, include_taxes: bool = True, context: Optional[dict] = None) -> dict[str, Any]:
        """Format order line data."""
        taxes = None
        if include_taxes and line.tax_id:
            taxes = [{'id': tax.id, 'name': tax.name, 'amount': tax.amount} for tax in line.tax_id]

        # Apply context to product if provided
        product = line.product_id
        if context:
            product = product.with_context(context)

        return OrderLineData(
            id=line.id,
            product_id=product.id,
            quantity=line.product_uom_qty,
            price_unit=line.price_unit,
            price_subtotal=line.price_subtotal,
            price_total=line.price_total,
            product_name=re.sub(r'^\[[^\]]*\]\s*', '', product.display_name),
            product_default_code=product.default_code or '',
            quantity_delivered=getattr(line, 'qty_delivered', None),
            quantity_invoiced=getattr(line, 'qty_invoiced', None),
            taxes=taxes,
            image_url=f"/web/image/product.product/{product.id}/image_128"
        ).__dict__

    def _format_address(self, partner, context: Optional[dict] = None) -> dict[str, Any] | None:
        """Format address data."""
        if not partner:
            return None

        # Apply context if provided
        if context:
            partner = partner.with_context(context)
            country = partner.country_id.with_context(context) if partner.country_id else None
            state = partner.state_id.with_context(context) if partner.state_id else None
        else:
            country = partner.country_id
            state = partner.state_id

        return AddressData(
            id=partner.id,
            name=partner.name,
            street=partner.street,
            street2=partner.street2 or '',
            city=partner.city,
            zip=partner.zip,
            country=country.name if country else None,
            state=state.name if state else None,
            phone=partner.phone
        ).__dict__

    def _format_order_data(self, order, include_invoices: bool = False, context: Optional[dict] = None) -> OrderData:
        """Format order data."""
        # Apply context if provided
        if context:
            order = order.with_context(context)

        order_lines = [self._format_order_line(line, context=context) for line in order.order_line]

        invoices = None
        if include_invoices:
            invoices = [
                InvoiceData(
                    id=invoice.id,
                    name=invoice.name,
                    state=invoice.state,
                    amount_total=invoice.amount_total,
                    amount_residual=invoice.amount_residual,
                    payment_state=invoice.payment_state,
                    invoice_date=format_date(invoice.invoice_date.isoformat()) if invoice.invoice_date else None,
                    invoice_date_due=format_date(
                        invoice.invoice_date_due.isoformat()) if invoice.invoice_date_due else None
                ).__dict__ for invoice in order.sudo().with_context(context).invoice_ids
            ]

        return OrderData(
            id=order.id,
            name=order.name,
            order_date=format_iso_datetime(order.date_order.isoformat())['date'] if order.date_order else None,
            order_time=format_iso_datetime(order.date_order.isoformat())['time'] if order.date_order else None,
            amount_total=order.amount_total,
            amount_tax=order.amount_tax,
            amount_untaxed=order.amount_untaxed,
            state=order.state,
            partner_id=order.partner_id.id,
            partner_name=order.partner_id.name,
            shipping_address=self._format_address(order.partner_shipping_id),
            invoice_status=order.invoice_status,
            order_lines=order_lines,
            delivery_status=order.delivery_status if hasattr(order, 'delivery_status') else None,
            payment_status=order.payment_status if hasattr(order, 'payment_status') else None,
            invoices=invoices
        )

    from datetime import datetime, date
    from decimal import Decimal

    def _make_json_safe(value):
        """Recursively convert values to JSON serializable types."""
        if isinstance(value, (datetime, date)):
            return value.isoformat()
        elif isinstance(value, Decimal):
            return float(value)
        elif hasattr(value, 'ids'):  # Odoo recordset
            return value.ids
        elif isinstance(value, dict):
            return {k: value._make_json_safe(v) for k, v in value.items()}
        elif isinstance(value, (list, tuple, set)):
            return [value._make_json_safe(v) for v in value]
        elif hasattr(value, '__dict__'):
            return value._make_json_safe(vars(value))
        return value

    def confirm_order(self, env, user, order_id: int) -> ErrorResponse | SuccessResponse:
        """
        Confirm a draft order.

        Args:
            env: Odoo environment
            user: Current user record
            order_id: ID of the order to confirm

        Returns:
            SuccessResponse with confirmed order data or ErrorResponse
        """
        try:
            context = {
                'lang': user.sudo().lang,
                'bin_size': True,
                'display_default_code': False,
                'force_translation': True
            }
            # Search for the draft order using helper method
            domain = self._get_order_domain(
                user_id=user.partner_id.id,
                order_id=order_id,
                state=['draft']
            )
            order = env['sale.order'].sudo().with_context(context).search(domain, limit=1)

            if not order:
                return ErrorResponse(
                    status_code=StatusCode.NOT_FOUND,
                    message=ApiMessageResponse.RECORD_NOT_FOUND.value[1],
                    errors={'order_id': f'Order {order_id} not found or not accessible'}
                )

            # Confirm the order
            order.action_confirm()

            # Format order data
            order_data = self._format_order_data(order, include_invoices=False, context=context)

            # Convert order data to JSON-safe format
            safe_order_data = self._make_json_safe(order_data)

            return SuccessResponse(
                status_code=StatusCode.SUCCESS,
                message=ApiMessageResponse.ORDER_CONFIRMED.value[1],
                data={'order': safe_order_data}
            )

        except Exception as e:
            _logger.error("Error in confirm_order: %s", str(e))
            return ErrorResponse(
                status_code=StatusCode.INTERNAL_SERVER_ERROR,
                message=ApiMessageResponse.SERVER_ERROR.value[1],
                errors={'server': str(e)}
            )

    def get_order(self, env, user, order_id: int) -> ErrorResponse | SuccessResponse:
        """
        Get order details by ID.

        Args:
            env: Odoo environment
            user: Current user record
            order_id: ID of the order to retrieve
            lang: Language code for translations (default: 'en_US')

        Returns:
            SuccessResponse with order data or ErrorResponse
        """
        try:
            context = {
                'lang': user.sudo().lang,
                'bin_size': True,
                'display_default_code': False,
                'force_translation': True
            }
            # Search for the sale order using helper method
            domain = self._get_order_domain(
                user_id=user.partner_id.id,
                order_id=order_id,
                state=['sale', 'cancel']
            )
            order = env['sale.order'].sudo().with_context(context).search(domain, limit=1)

            if not order:
                return ErrorResponse(
                    status_code=StatusCode.NOT_FOUND,
                    message=ApiMessageResponse.RECORD_NOT_FOUND.value[1],
                    errors={'order_id': f'Order {order_id} not found or not accessible'}
                )

            # Format order data using helper method
            order_data = self._format_order_data(order, include_invoices=True, context=context)

            return SuccessResponse(
                status_code=StatusCode.SUCCESS,
                message=ApiMessageResponse.ORDER_FETCHED.value[1],
                data={'order': order_data.__dict__}
            )

        except Exception as e:
            _logger.error("Error in get_order: %s", str(e))
            return ErrorResponse(
                status_code=StatusCode.INTERNAL_SERVER_ERROR,
                message=ApiMessageResponse.SERVER_ERROR.value[1],
                errors={'server': str(e)}
            )

    def get_orders(self, env, user, page: int = 1, limit: int = 10) -> ErrorResponse | SuccessResponse:
        """
        Get list of orders for the user with pagination.

        Args:
            env: Odoo environment
            user: Current user record
            page: Page number for pagination (default: 1)
            limit: Number of records per page (default: 10)
            lang: Language code for translations (default: 'en_US')

        Returns:
            SuccessResponse with orders list and pagination data or ErrorResponse
        """
        try:
            context = {
                'lang': user.sudo().lang,
                'bin_size': True,
                'display_default_code': False,
                'force_translation': True
            }
            # Calculate offset based on page and limit
            offset = (page - 1) * limit

            # Search for sale orders using helper method
            domain = self._get_order_domain(
                user_id=user.partner_id.id,
                state=['sale', 'cancel']
            )
            orders = env['sale.order'].sudo().with_context(context).search(domain, offset=offset, limit=limit)
            total_count = env['sale.order'].sudo().with_context(context).search_count(domain)

            # Format orders data using helper method
            orders_data = [self._format_order_data(order, include_invoices=False, context=context).__dict__ for order in orders]

            # Calculate pagination info
            total_pages = math.ceil(total_count / limit)
            pagination = {
                'page': page,
                'limit': limit,
                'total_count': total_count,
                'total_pages': total_pages,
                'has_next': page < total_pages,
                'has_prev': page > 1
            }

            return SuccessResponse(
                status_code=StatusCode.SUCCESS,
                message=ApiMessageResponse.ORDER_FETCHED.value[1],
                data={'orders': orders_data, 'pagination': pagination}
            )

        except Exception as e:
            _logger.error("Error in get_orders: %s", str(e))
            return ErrorResponse(
                status_code=StatusCode.INTERNAL_SERVER_ERROR,
                message=ApiMessageResponse.SERVER_ERROR.value[1],
                errors={'server': str(e)}
            )
