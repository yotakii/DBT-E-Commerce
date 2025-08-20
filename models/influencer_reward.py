import self
import vals

from odoo import models , fields , api


class InfluencerReward(models.Model):
    _name = "influencer.reward"
    _description = "Influencer Reward"
    _order = "create_date_desc"

    name = fields.Char(string = "Reference" , readonly = True , default=lambda self:"New")
    influencer_id = fields.Many2many("res.partner" , required=True , domain="[('is_influencer', '=', True)]")
    order_id = fields.Many2one("sale.order", string="Sale Order")
    pos_order_id = fields.Many2one("pos.order", string="POS Order")
    coupon_program_id = fields.Many2one("coupon.program", string="Coupon Catalog" , required=True)
    coupon_code = fields.Char("Coupon Code")
    reward_type = fields.Selection([
        ("fixed" , "Fixed"),
        ("percent" , "Percentage"),
        ("points" , "loyalty Points")
         ], required=True, default="fixed")
    amount_base = fields.Monetary("Order Total" , currency_field="currency_id")
    amount_reward = fields.Monetary("Reward Amount" , currency_field="currency_id")
    points_reward = fields.Integer("Reward Points")
    state = fields.Selection([
        ("to_pay" , "To Pay")
        ("paid" , "Paid")
        ("cancelled" , "Cancelled")
    ], default="to_pay", index=True)

    vendor_bill_id = fields.Many2one("account.move", string="Vendor Bill")
    currency_id = fields.Many2one("res.currency", default=lambda self: self.env.company.currency_id.id)

    @api.model
    def create(self, vals):
        # Assign sequence on creation
        if vals.get("name") == "New":
            vals["name"] = self.env["ir.sequence"].next_by_code("influencer.reward") or "New"
        return super().create(vals)

    @api.model
    def create_from_order(self, order, catalog, coupon_code):
        """Create a reward record based on the order and coupon program"""
        reward_type = catalog.reward_type
        vals = {
            "influencer_id": catalog.influencer_id.id,
            "order_id": order.id if order._name == "sale_order" else False,
            "pos_order_id": order.id if order._name == "pos_order" else False,
            "coupon_program_id": catalog.id,
            "coupon_code": coupon_code,
            "reward_type": reward_type,
            "amount_base": order.amount_total,
            "currency_id": order.currency_id.id if hasattr(order, "currency_id") else order.company_id.currency_id.id,
            "state": "to_pay",
        }
        if reward_type == "percent":
            vals["amount_reward"] = (order.amount_total * (catalog.percent or 0)) / 100.0
        elif reward_type == "fixed":
            vals["amount_reward"] = catalog.fixed or 0.0
        elif reward_type == "points":
            vals["points_reward"] = int(round((order.amount_total / 100.0) * (catalog.points_per_100 or 0)))
            if vals["points_reward"]:
                catalog.influencer_id.sudo().write({
                    "influencer_points": catalog.influencer_id.influencer_points + vals["points_reward"]
                })
        return self.create(vals)

    def action_cancel(self):
        """Cancel reward if order is cancelled"""
        for rec in self:
            rec.state = "cancelled"

    @api.model
    def _cron_generate_payouts(self):
        """Scheduled job to generate vendor bills for influencer rewards"""
        rewards = self.search([("state", "=", "to_pay"), ("reward_type", "in", ("fixed", "percent"))])
        grouped = {}
        for r in rewards:
            grouped.setdefault(r.influencer_id, []).append(r)

        for partner, items in grouped.items():
            total = sum(i.amount_reward for i in items)
            if not total:
                continue
            bill_vals = {
                "move_type": "in_invoice",
                "partner_id": partner.id,
                "invoice_line_ids": [(0, 0, {
                    "name": "Influencer Rewards",
                    "quantity": 1.0,
                    "price_unit": total,
                })]
            }
            bill = self.env["account.move"].sudo().create(bill_vals)
            bill.action_post()
            for r in items:
                r.write({"state": "paid", "vendor_bill_id": bill.id})