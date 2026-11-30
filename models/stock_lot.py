from odoo import api, fields, models, _
from odoo.exceptions import ValidationError


class StockLot(models.Model):
    _inherit = "stock.lot"

    warranty_plan_id = fields.Many2one(
        "warranty.plan",
        string="Warranty Plan",
        tracking=True,
    )
    warranty_start_date = fields.Date(
        string="Warranty Start Date",
        tracking=True,
    )
    warranty_expiry_date = fields.Date(
        string="Warranty Expiry Date",
        compute="_compute_warranty_expiry_date",
        store=True,
        readonly=False,
        tracking=True,
    )
    warranty_state = fields.Selection(
        [
            ("draft", "Draft / Pending"),
            ("active", "Active"),
            ("expired", "Expired"),
            ("void", "Void"),
        ],
        string="Warranty Status",
        default="draft",
        required=True,
        tracking=True,
    )

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if not vals.get("warranty_plan_id") and vals.get("product_id"):
                product = self.env["product.product"].browse(vals["product_id"])
                if product.warranty_plan_id:
                    vals["warranty_plan_id"] = product.warranty_plan_id.id
        lots = super().create(vals_list)
        for lot in lots:
            if lot.warranty_start_date and lot.warranty_state == "draft":
                lot.warranty_state = "active"
        return lots

    @api.depends("warranty_plan_id", "warranty_start_date")
    def _compute_warranty_expiry_date(self):
        for lot in self:
            if lot.warranty_plan_id and lot.warranty_start_date:
                lot.warranty_expiry_date = lot.warranty_plan_id.compute_expiry_date(
                    lot.warranty_start_date
                )
            elif not lot.warranty_start_date:
                lot.warranty_expiry_date = False

    @api.constrains("warranty_start_date", "warranty_expiry_date")
    def _check_warranty_dates(self):
        for lot in self:
            if (
                lot.warranty_start_date
                and lot.warranty_expiry_date
                and lot.warranty_expiry_date < lot.warranty_start_date
            ):
                raise ValidationError(
                    _("Warranty expiry date cannot be earlier than warranty start date.")
                )

    def action_activate_warranty(self, start_date=None, trigger_label=None):
        """Activate warranty from start_date (defaults to today) and compute expiry."""
        today = fields.Date.context_today(self)
        for lot in self:
            if lot.warranty_state == "void":
                continue
            plan = lot.warranty_plan_id or lot.product_id.warranty_plan_id
            if not plan:
                continue
            effective_start = start_date or lot.warranty_start_date or today
            effective_expiry = plan.compute_expiry_date(effective_start)
            new_state = "expired" if effective_expiry and effective_expiry < today else "active"

            lot.write(
                {
                    "warranty_plan_id": plan.id,
                    "warranty_start_date": effective_start,
                    "warranty_expiry_date": effective_expiry,
                    "warranty_state": new_state,
                }
            )
            lot.message_post(
                body=_(
                    "Warranty %(state)s (Plan: %(plan)s, Start: %(start)s, Expiry: %(expiry)s)%(reason)s"
                )
                % {
                    "state": new_state,
                    "plan": plan.display_name,
                    "start": effective_start,
                    "expiry": effective_expiry,
                    "reason": _(" via %s") % trigger_label if trigger_label else "",
                }
            )

    def write(self, vals):
        tracked_keys = {"warranty_plan_id", "warranty_start_date", "warranty_expiry_date", "warranty_state"}
        audit_notes = []
        if tracked_keys.intersection(vals.keys()) and not self.env.context.get("skip_warranty_audit"):
            for lot in self:
                changes = []
                if "warranty_start_date" in vals and vals["warranty_start_date"] != lot.warranty_start_date:
                    changes.append(_("Start: %s → %s") % (lot.warranty_start_date, vals["warranty_start_date"]))
                if "warranty_expiry_date" in vals and vals["warranty_expiry_date"] != lot.warranty_expiry_date:
                    changes.append(_("Expiry: %s → %s") % (lot.warranty_expiry_date, vals["warranty_expiry_date"]))
                if "warranty_state" in vals and vals["warranty_state"] != lot.warranty_state:
                    changes.append(_("Status: %s → %s") % (lot.warranty_state, vals["warranty_state"]))
                if changes:
                    audit_notes.append((lot.id, ", ".join(changes)))

        res = super().write(vals)

        today = fields.Date.context_today(self)
        for lot in self:
            if lot.warranty_state == "active" and lot.warranty_expiry_date and lot.warranty_expiry_date < today:
                lot.with_context(skip_warranty_audit=True).write({"warranty_state": "expired"})

        for lot_id, summary in audit_notes:
            self.browse(lot_id).message_post(body=_("Warranty updated: %s") % summary)

        return res

    def check_claim_eligibility(self, claim_date=None):
        """Return (status, reason) for a warranty claim on this serial number."""
        self.ensure_one()
        check_date = claim_date or fields.Date.context_today(self)

        if not self.exists():
            return ("invalid_serial", _("Serial number record does not exist."))
        if self.warranty_state == "void":
            return ("out_of_warranty", _("Warranty is void."))
        if not self.warranty_start_date or not self.warranty_expiry_date or self.warranty_state == "draft":
            return ("manual_review", _("Warranty start/expiry date is not yet activated."))
        if check_date < self.warranty_start_date:
            return ("manual_review", _("Claim date is before warranty start date."))
        if check_date > self.warranty_expiry_date or self.warranty_state == "expired":
            return ("out_of_warranty", _("Warranty expired on %s.") % self.warranty_expiry_date)
        return ("eligible", _("Within active warranty period (valid through %s).") % self.warranty_expiry_date)