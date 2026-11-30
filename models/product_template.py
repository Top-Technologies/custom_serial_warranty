from odoo import fields, models


class ProductTemplate(models.Model):
    _inherit = "product.template"

    warranty_plan_id = fields.Many2one(
        "warranty.plan",
        string="Default Warranty Plan",
        help="Default warranty plan assigned to serial numbers of this product.",
    )