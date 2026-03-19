import frappe
from frappe.model.document import Document


class SalesOrder(Document):

    def validate(self):
        self.calculate_total()

    def on_submit(self):
        self.db_set("status", "已确认")

    def on_cancel(self):
        self.db_set("status", "已取消")

    def calculate_total(self):
        total = sum((item.qty or 0) * (item.unit_price or 0) for item in self.items)
        self.total_amount = total

    def update_receipt_status(self):
        """由收款记录调用，更新回款状态"""
        received = frappe.db.sql(
            "SELECT COALESCE(SUM(amount),0) FROM `tabPayment Record` WHERE sales_order=%s AND docstatus=1",
            self.name
        )[0][0]
        self.db_set("received_amount", received)
        total = self.total_amount or 0
        if received <= 0:
            self.db_set("receipt_status", "未回款")
        elif received >= total:
            self.db_set("receipt_status", "已回款")
        else:
            self.db_set("receipt_status", "部分回款")
