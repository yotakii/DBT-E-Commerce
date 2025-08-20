from odoo import models, fields


class ProductPricelist(models.Model):
    _inherit = 'product.pricelist'

    image_1920 = fields.Image(string="Image", max_width=1920, max_height=1920)


