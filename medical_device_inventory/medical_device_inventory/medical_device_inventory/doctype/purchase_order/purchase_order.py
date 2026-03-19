import frappe
from frappe.model.document import Document


class PurchaseOrder(Document):

    def validate(self):
        self.calculate_total()

    def on_submit(self):
        self.db_set("status", "已确认")
        self.db_set("payment_status", "未付款")

    def on_cancel(self):
        self.db_set("status", "已取消")

    def calculate_total(self):
        total = sum((item.qty or 0) * (item.unit_price or 0) for item in self.items)
        self.total_amount = total
