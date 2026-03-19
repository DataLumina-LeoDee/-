import frappe
from frappe.model.document import Document


class InvoiceVerification(Document):

    def validate(self):
        self.validate_invoice_no()

    def on_submit(self):
        self.mark_verified()

    def on_cancel(self):
        self.mark_unverified()

    def validate_invoice_no(self):
        if not self.invoice_no:
            frappe.throw("发票号码不能为空")
        # 检查发票号是否重复
        existing = frappe.db.exists("Invoice Verification", {
            "invoice_no": self.invoice_no,
            "invoice_type": self.invoice_type,
            "docstatus": 1,
            "name": ["!=", self.name or ""]
        })
        if existing:
            frappe.throw(f"发票号 {self.invoice_no} 已存在，请勿重复录入")

    def mark_verified(self):
        self.db_set("verification_status", "已核销")
        # 更新关联单据的发票状态
        if self.reference_doctype and self.reference_name:
            frappe.db.set_value(
                self.reference_doctype,
                self.reference_name,
                "invoice_status",
                "已开票"
            )

    def mark_unverified(self):
        self.db_set("verification_status", "待核销")
        if self.reference_doctype and self.reference_name:
            # 检查是否还有其他有效发票关联到同一单据
            other = frappe.db.exists("Invoice Verification", {
                "reference_doctype": self.reference_doctype,
                "reference_name": self.reference_name,
                "docstatus": 1,
                "name": ["!=", self.name]
            })
            if not other:
                frappe.db.set_value(
                    self.reference_doctype,
                    self.reference_name,
                    "invoice_status",
                    "未开票"
                )
