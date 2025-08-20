from odoo import models

class PosOrder(models.Model):
    _inherit = "pos.order"

    def action_pos_order_paid(self):
        res = super().action_pos_order_paid()
        Reward = self.env["influencer.reward"]
        for order in self:
            for applied in order.coupon_ids:
                program = applied.program_id
                code = applied.code
                if program and program.influencer_id:
                    Reward.sudo().create_from_order(order, program, code)
        return res
 