from custom_addons.dbt_ecommerce_app.schemas.influencer import InfluencerSchema
from odoo import http
from odoo.exceptions import ValidationError
from odoo.http import request


class InfluencerAPI(http.Controller):
    @http.route('/api/influencer/ping', type="http", auth="public", methods=["GET"], csrf=False , cors='*')
    def ping(self, **kw):
        return {"status": "ok", "message": "API is working!"}



    @http.route("/api/influencer/rewards", type="http", auth="user", methods=["GET"], csrf=False , cros='*')
    def list_rewards(self, **kw):
        partner = request.env.user.partner_id
        if not partner.is_influencer:
            return {"error": "You are not an influencer"}

        rewards = request.env["influencer.reward"].sudo().search_read(
            [("influencer_id", "=", partner.id)],
            ["name", "order_id", "pos_order_id", "coupon_code", "amount_reward", "points_reward", "state",
             "create_date"]
        )
        return {"count": len(rewards), "rewards": rewards}

    @http.route('/api/influencer/register', type='http', auth='public', methods=['POST'], csrf=False , cros='*')
    def register_influencer(self, **kwargs):
        """
        Public API to register influencer account.
        Expected fields: name, phone, email, instagram_url, screenshot (base64).
        """
        # Validate request with schema
        is_valid, errors = InfluencerSchema.validate(kwargs)
        if not is_valid:
            return {
                "success": False,
                "message": "Validation failed",
                "errors": errors,
            }

        try:
            # Create partner with influencer flag
            partner = request.env['res.partner'].sudo().create({
                "name": kwargs['name'],
                "phone": kwargs['phone'],
                "email": kwargs['email'],
                "instagram_url": kwargs['instagram_url'],
                "is_influencer": True,
                "influencer_screenshot": kwargs['screenshot'],
            })

            return {
                "success": True,
                "message": "Influencer account registered successfully",
                "partner_id": partner.id,
            }

        except ValidationError as ve:
            return {
                "success": False,
                "message": str(ve),
            }
        except Exception as e:
            return {
                "success": False,
                "message": "Server error occurred",
                "error": str(e),
            }