{
    "name": "Serialized Warranty Management (C-02)",
    "version": "1.0",
    "category": "Inventory/Warranty",
    "depends": ["stock", "product", "sale_management", "account"],
    "data": [
        "security/ir.model.access.csv",
        "views/warranty_plan_views.xml",
        "views/product_template_views.xml",
        "views/stock_lot_views.xml",
    ],
    "installable": True,
    "application": False,
}