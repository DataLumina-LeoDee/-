import frappe
from frappe.model.document import Document


class GoodsReceipt(Document):

    def on_submit(self):
        self.update_inventory_ledger("in")
        self.update_purchase_order_status()

    def on_cancel(self):
        self.update_inventory_ledger("cancel")
        self.update_purchase_order_status()

    def update_inventory_ledger(self, action):
        for item in self.items:
            # 查当前结存数量
            current_balance = self._get_current_balance(item.item_code, item.batch_no, self.warehouse)

            if action == "in":
                qty_in = item.qty
                qty_out = 0
                balance = current_balance + item.qty
            else:
                qty_in = 0
                qty_out = item.qty
                balance = current_balance - item.qty

            ledger = frappe.get_doc({
                "doctype": "Inventory Ledger",
                "posting_date": self.receipt_date,
                "item_code": item.item_code,
                "item_name": item.item_name,
                "batch_no": item.batch_no,
                "warehouse": self.warehouse,
                "movement_type": "采购入库" if action == "in" else "采购入库冲销",
                "qty_in": qty_in,
                "qty_out": qty_out,
                "balance_qty": balance,
                "unit_price": item.unit_price,
                "amount": item.qty * (item.unit_price or 0),
                "reference_doctype": "Goods Receipt",
                "reference_name": self.name,
            })
            ledger.insert(ignore_permissions=True)

    def _get_current_balance(self, item_code, batch_no, warehouse):
        result = frappe.db.sql("""
            SELECT balance_qty FROM `tabInventory Ledger`
            WHERE item_code = %s AND batch_no = %s AND warehouse = %s
            ORDER BY posting_date DESC, creation DESC
            LIMIT 1
        """, (item_code, batch_no or "", warehouse))
        return result[0][0] if result else 0

    def update_purchase_order_status(self):
        if not self.purchase_order:
            return
        po = frappe.get_doc("Purchase Order", self.purchase_order)
        submitted_receipts = frappe.db.count("Goods Receipt", {
            "purchase_order": self.purchase_order,
            "docstatus": 1
        })
        if submitted_receipts > 0:
            po.db_set("status", "部分到货")
        else:
            po.db_set("status", "已确认")
