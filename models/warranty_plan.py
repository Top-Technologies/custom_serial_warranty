from dateutil.relativedelta import relativedelta
from odoo import api, fields, models, _
from odoo.exceptions import ValidationError


class WarrantyPlan(models.Model):
    _name = "warranty.plan"
    _description = "Warranty Plan"
    _order = "name"

    name = fields.Char(string="Warranty Plan Name", required=True)
    active = fields.Boolean(default=True)
    duration_type = fields.Selection(
        [
            ("months", "Months"),
            ("days", "Days"),
        ],
        string="Duration Unit",
        default="months",
        required=True,
    )
    duration_value = fields.Integer(string="Duration Value", required=True, default=12)
    start_trigger = fields.Selection(
        [
            ("delivery", "Delivery (Outgoing Picking)"),
            ("invoice", "Customer Invoice"),
            ("installation", "Installation / Commissioning"),
        ],
        string="Start Trigger",
        default="delivery",
        required=True,
    )
    coverage_notes = fields.Text(string="Coverage & Terms")
    product_ids = fields.Many2many("product.product", string="Applicable Products")
    category_ids = fields.Many2many("product.category", string="Applicable Categories")

    @api.constrains("duration_value")
    def _check_duration_positive(self):
        for plan in self:
            if plan.duration_value <= 0:
                raise ValidationError(_("Warranty duration must be greater than zero."))

    def compute_expiry_date(self, start_date):
        """Return expiry date given a start_date (datetime.date)."""
        self.ensure_one()
        if not start_date:
            return False
        if self.duration_type == "months":
            return start_date + relativedelta(months=self.duration_value)
        return start_date + relativedelta(days=self.duration_value)