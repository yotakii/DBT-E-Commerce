from odoo import models , fields

class CouponProgram(models.Model):
    _inherit = "coupon.program"

    influencer_id = fields.many2one("res.partner" ,
                                    string ="influencer" ,
                                    domain = "[('is_influencer', '=' , True)]",
                                    help = "link this coupon program to an influencer"
                                    )

    #Reward configuration feilds
    reward_type = fields.Selection([
        ("fixed" , "Fixed"),
        ("percent" , "Percentage"),
        ("points" , "Loyalty Points")
    ] , string = "Influence Rewards Type", default = "fixed")


    percent = fields.Float("Percent Reward (%)")
    fixed = fields.Monetary("Fixed Reward" , currency_field="currency_id")
    points_per_100 = fields.Integer("Points Per 100 Currency")
    currency_id = fields.Many2one("res.currency", default=lambda self: self.env.user.company.currency_id.id)
