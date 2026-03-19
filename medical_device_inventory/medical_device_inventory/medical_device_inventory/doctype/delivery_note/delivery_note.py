import frappe
from frappe.model.document import Document


class DeliveryNote(Document):

    def validate(self):
        # ERPNext hooks expect posting_date and company
        self.posting_date = self.delivery_date
        if not self.company:
            self.company = frappe.db.get_single_value("Global Defaults", "default_company")

    def on_submit(self):
        self.validate_stock()
        self.update_inventory_ledger("out")
        self.update_sales_order_status()

    def on_cancel(self):
        self.update_inventory_ledger("cancel")
        self.update_sales_order_status()

    def validate_stock(self):
        for item in self.items:
            balance = self._get_current_balance(item.item_code, item.batch_no, self.warehouse)
            if balance < item.qty:
                frappe.throw(
                    f"库存不足：{item.item_name}（批号 {item.batch_no}）"
                    f"当前库存 {balance}，需要 {item.qty}"
                )

    def update_inventory_ledger(self, action):
        for item in self.items:
            current_balance = self._get_current_balance(item.item_code, item.batch_no, self.warehouse)
            if action == "out":
                qty_in, qty_out = 0, item.qty
                balance = current_balance - item.qty
            else:
                qty_in, qty_out = item.qty, 0
                balance = current_balance + item.qty

            ledger = frappe.get_doc({
                "doctype": "Inventory Ledger",
                "posting_date": self.delivery_date,
                "item_code": item.item_code,
                "item_name": item.item_name,
                "batch_no": item.batch_no,
                "warehouse": self.warehouse,
                "movement_type": "销售出库" if action == "out" else "销售出库冲销",
                "qty_in": qty_in,
                "qty_out": qty_out,
                "balance_qty": balance,
                "unit_price": item.unit_price,
                "amount": item.qty * (item.unit_price or 0),
                "reference_doctype": "Delivery Note",
                "reference_name": self.name,
            })
            ledger.insert(ignore_permissions=True)

    def _get_current_balance(self, item_code, batch_no, warehouse):
        result = frappe.db.sql(
            "SELECT balance_qty FROM `tabInventory Ledger` WHERE item_code=%s AND batch_no=%s AND warehouse=%s ORDER BY posting_date DESC, creation DESC LIMIT 1",
            (item_code, batch_no or "", warehouse)
        )
        return result[0][0] if result else 0

    def update_sales_order_status(self):
        if not self.sales_order:
            return
        submitted_deliveries = frappe.db.count("Delivery Note", {"sales_order": self.sales_order, "docstatus": 1})
        so = frappe.get_doc("Sales Order", self.sales_order)
        so.db_set("status", "部分发货" if submitted_deliveries > 0 else "已确认")
