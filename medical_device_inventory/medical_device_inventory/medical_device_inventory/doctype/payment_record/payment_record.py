import frappe
from frappe.model.document import Document


class PaymentRecord(Document):

    def validate(self):
        self.validate_direction_fields()
        self.validate_amount()

    def on_submit(self):
        if self.direction == "付款":
            self._update_purchase_order_paid()
        else:
            self._update_sales_order_received()

    def on_cancel(self):
        if self.direction == "付款":
            self._update_purchase_order_paid()
        else:
            self._update_sales_order_received()

    def validate_direction_fields(self):
        if self.direction == "付款" and not self.purchase_order:
            frappe.throw("付款单必须关联采购订单")
        if self.direction == "收款" and not self.sales_order:
            frappe.throw("收款单必须关联销售订单")

    def validate_amount(self):
        if self.amount <= 0:
            frappe.throw("金额必须大于 0")

        if self.direction == "付款":
            po = frappe.get_doc("Purchase Order", self.purchase_order)
            already_paid = self._get_paid_amount("purchase_order", self.purchase_order, exclude_self=True)
            po_total = po.total_amount or 0
            if already_paid + self.amount > po_total:
                frappe.throw(
                    f"付款金额超出采购订单金额。订单总额 {po_total}，已付 {already_paid}，本次 {self.amount}"
                )
        else:
            so = frappe.get_doc("Sales Order", self.sales_order)
            already_received = self._get_paid_amount("sales_order", self.sales_order, exclude_self=True)
            so_total = so.total_amount or 0
            if already_received + self.amount > so_total:
                frappe.throw(
                    f"收款金额超出销售订单金额。订单总额 {so_total}，已收 {already_received}，本次 {self.amount}"
                )

    def _get_paid_amount(self, field, value, exclude_self=False):
        conditions = f"{field} = %s AND docstatus = 1"
        params = [value]
        if exclude_self and self.name:
            conditions += " AND name != %s"
            params.append(self.name)
        result = frappe.db.sql(
            f"SELECT COALESCE(SUM(amount), 0) FROM `tabPayment Record` WHERE {conditions}",
            params
        )
        return result[0][0] if result else 0

    def _update_purchase_order_paid(self):
        paid = self._get_paid_amount("purchase_order", self.purchase_order)
        po = frappe.get_doc("Purchase Order", self.purchase_order)
        po_total = po.total_amount or 0
        po.db_set("paid_amount", paid)
        if paid <= 0:
            po.db_set("payment_status", "未付款")
        elif paid >= po_total:
            po.db_set("payment_status", "已付清")
        else:
            po.db_set("payment_status", "部分付款")

    def _update_sales_order_received(self):
        received = self._get_paid_amount("sales_order", self.sales_order)
        so = frappe.get_doc("Sales Order", self.sales_order)
        so_total = so.total_amount or 0
        so.db_set("received_amount", received)
        if received <= 0:
            so.db_set("receipt_status", "未回款")
        elif received >= so_total:
            so.db_set("receipt_status", "已回款")
        else:
            so.db_set("receipt_status", "部分回款")
