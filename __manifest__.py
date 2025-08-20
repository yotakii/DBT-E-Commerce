{
    'name': 'DBT E-commerce App',
    'version': '1.0',
    'category': 'Website',
    'summary': 'E-commerce Application with Affiliate, Bosta & Echash Integration',
    'sequence': 1,
    'author': 'Your Company',
    'website': 'https://www.yourcompany.com',
    'description': """
        E-commerce Application with:
        - Affiliate Code (auto sequence)
        - Bosta delivery tracking
        - Echash payment integration
        - API endpoints for Postman
    """,
    "depends": ["base", "sale", "account", "website", "website_sale", "utm" ,"contacts" , "sale_coupon" ,"sale_loyalty" , "portal","point_of_sale"],
    'data': [
        'security/influencer_security.xml',
        'security/ir.model.access.csv',
        'data/reward_cron.xml',
        'views/res_partner_views.xml',
        'views/coupon_program_views.xml',
        'views/influencer_reward_views.xml',
        'views/portal_templates.xml',
    ],
    'installable': True,
    'application': True,
    'auto_install': False,
    'license': 'LGPL-3',
}
