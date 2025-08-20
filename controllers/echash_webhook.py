from odoo import http
from odoo.http import request

class EchashWebhook(http.Controller):

    @http.route('/api/echash/payment', type='json', auth='public', methods=['POST'], csrf=False)
    def echash_payment(self, **post):
        """
        Endpoint to receive payment response from Echash
        """
        order_id = post.get('order_id')              # The related sale order ID
        payment_status = post.get('status')          # Payment status (e.g., 'success' or 'failed')
        transaction_id = post.get('transaction_id')  # Echash transaction ID
        amount = post.get('amount')                  # Paid amount

        if not order_id:
            return {'status': 'error', 'message': 'Missing order_id'}

        sale_order = request.env['sale.order'].sudo().search([('id', '=', order_id)], limit=1)
        if not sale_order:
            return {'status': 'error', 'message': 'Order not found'}

        if payment_status == 'success':
            sale_order.sudo().write({
                'state': 'sale',                   # Mark order as confirmed
                'payment_transaction_id': transaction_id
            })
        else:
            sale_order.sudo().write({
                'state': 'cancel'                  # Cancel the order if payment failed
            })

        return {'status': 'success', 'message': 'Payment processed'}
