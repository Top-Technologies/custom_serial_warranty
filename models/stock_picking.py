from odoo import _, fields, models


class StockPicking(models.Model):
    _inherit = "stock.picking"

    def button_validate(self):
        res = super().button_validate()
        for picking in self:
            if picking.picking_type_code != "outgoing":
                continue
            start_date = (picking.date_done or fields.Datetime.now()).date()
            for move_line in picking.move_line_ids:
                lot = move_line.lot_id
                if not lot:
                    continue
                plan = lot.warranty_plan_id or lot.product_id.warranty_plan_id
                if plan and plan.start_trigger == "delivery":
                    lot.action_activate_warranty(
                        start_date=start_date,
                        trigger_label=_("Delivery %s") % picking.name,
                    )
        return res