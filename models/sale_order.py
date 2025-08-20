from odoo import models, fields, api
import logging

_logger = logging.getLogger(__name__)

class SaleOrder(models.Model):
    _inherit = 'sale.order'

    #  Bosta delivery fields
    bosta_tracking_number = fields.Char(string="Bosta Tracking Number")
    delivery_status = fields.Selection([
        ('draft', 'Draft'),
        ('shipped', 'Shipped'),
        ('delivered', 'Delivered'),
    ], string="Delivery Status", default='draft')

    #  Echash payment field
    payment_transaction_id = fields.Char('Payment Transaction ID')

    # Influencer reward field
    influencer_reward_id = fields.Many2one(
        'influencer.reward',
        string='Influencer Reward',
        readonly=True
    )


    # Override confirm action
    def action_confirm(self):
        result = super(SaleOrder, self).action_confirm()

        Reward = self.env["influencer.reward"]

        for order in self:
            # applied_coupon_ids logic
            for applied in order.applied_coupon_ids:  # field provided by sale_coupon
                program = applied.program_id
                code = applied.code
                if program and program.influencer_id:
                    Reward.sudo().create_from_order(order, program, code)

            # create_influencer_reward_if_needed logic
            order._create_influencer_reward_if_needed()

        return result

    # cancel action

    def action_cancel(self):
        result = super(SaleOrder, self).action_cancel()

        # Cancel rewards linked by legacy method
        rewards = self.env["influencer.reward"].search([("order_id", "in", self.ids)])
        rewards.action_cancel()

        # Cancel reward linked via influencer_reward_id
        for order in self:
            if order.influencer_reward_id:
                order.influencer_reward_id.write({'state': 'cancelled'})

        return result


    # Helper methods

    def _create_influencer_reward_if_needed(self):
        """Create influencer reward if coupon is used and linked to influencer"""
        self.ensure_one()
        try:
            if not self.applied_coupon_ids:
                _logger.debug("Order %s has no coupons applied", self.name)
                return False

            coupon_program = self.applied_coupon_ids[0].program_id
            if not coupon_program or not coupon_program.influencer_id:
                _logger.debug("Coupon program %s has no linked influencer",
                              coupon_program.name if coupon_program else 'None')
                return False

            influencer = coupon_program.influencer_id
            reward_amount = self._calculate_reward_amount(coupon_program)

            reward_vals = {
                'influencer_id': influencer.id,
                'coupon_program_id': coupon_program.id,
                'sale_order_id': self.id,
                'reward_amount': reward_amount,
                'state': 'confirmed',
            }

            if hasattr(coupon_program, 'reward_type') and coupon_program.reward_type == 'loyalty_points':
                reward_vals['loyalty_points'] = self._calculate_loyalty_points(coupon_program)
                reward_vals['reward_amount'] = 0

            reward = self.env['influencer.reward'].create(reward_vals)
            self.write({'influencer_reward_id': reward.id})
            _logger.info("Created influencer reward %s for order %s", reward.name, self.name)
            return True

        except Exception as e:
            _logger.error("Failed to create influencer reward for order %s: %s", self.name, str(e))
            return False

    def _calculate_reward_amount(self, coupon_program):
        self.ensure_one()
        if coupon_program.reward_type == 'fixed_amount':
            return coupon_program.reward_fixed_amount or 0
        elif coupon_program.reward_type == 'percentage':
            return (self.amount_total * coupon_program.reward_percentage) / 100
        elif coupon_program.reward_type == 'loyalty_points':
            return 0
        return 0

    def _calculate_loyalty_points(self, coupon_program):
        self.ensure_one()
        if (hasattr(coupon_program, 'loyalty_points_mode') and
                coupon_program.loyalty_points_mode == 'per_order'):
            points_per_amount = coupon_program.loyalty_points_per_order or 0
            base_amount = coupon_program.loyalty_points_base_amount or 100
            return (self.amount_total / base_amount) * points_per_amount
        elif (hasattr(coupon_program, 'loyalty_points_mode') and
              coupon_program.loyalty_points_mode == 'fixed'):
            return coupon_program.loyalty_points_fixed or 0
        return 0
