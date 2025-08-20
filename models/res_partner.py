

from odoo import models , fields


class ResPartner(models.Model):
    _inherit = "res_partner"


    is_influencer = fields.Boolean(string="Is Influencer" , default=False)

    influencer_points = fields.Integer(string="Influencer Points" , default=0)

    coupon_program_ids = fields.One2many("coupon_program", "influencer_id", string="Coupon Program")

    influencer_reward_ids = fields.one2many("influencer.reward","influencer_id", string="Influencer Rewards")


    instagram_url = fields.Char(string="Instagram URL")
    influencer_screenshot = fields.Binary(string = "Influencer Account Screenshot",attachment = True)