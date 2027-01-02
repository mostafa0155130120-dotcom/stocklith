"""Synthetic QA only. Start with a disposable workspace."""

from playwright.sync_api import sync_playwright
import os, uuid

with sync_playwright() as p:
    browser = p.chromium.launch(
        executable_path=os.getenv("CHROME", "/usr/bin/chromium"),
        args=["--no-sandbox", "--disable-dev-shm-usage"],
    )
    page = browser.new_page(viewport=dict(width=1280, height=800))
    page.set_default_timeout(5000)
    page.on("pageerror", lambda e: print("ERROR", e))
    page.on("console", lambda e: print(e.text[:200]) if e.type == "error" else None)
    page.goto("http://127.0.0.1:8000")

    def click(text):
        page.get_by_text(text, exact=True).first.click()

    def fill(key, value):
        page.locator("[name=" + key + "]").fill(value)

    click("إنشاء حساب لمحل جديد")
    fill("shop", "محل تجريبي")
    fill("login", str(uuid.uuid4()))
    fill("password", str(uuid.uuid4()))
    click("إنشاء الحساب")
    click("صنف جديد")
    fill("name", "فلتر زيت")
    fill("price", "129")
    fill("qty", "6")
    click("تأكيد إضافة صنف")
    page.get_by_label("إغلاق").click()
    click("المخزون")
    click("بيع")
    fill("qty", "2")
    click("تأكيد بيع")
    page.get_by_text("258.00 ج.م", exact=True).first.wait_for()
    page.get_by_label("إغلاق").click()
    click("نظرة عامة")
    page.get_by_text("258.00 ج.م", exact=True).first.wait_for()
    page.screenshot(path="/tmp/dash.png")
    page.set_viewport_size(dict(width=390, height=844))
    assert page.evaluate("document.body.scrollWidth<=390")
    page.screenshot(path="/tmp/phone.png")
    click("المساعد")
    fill("text", "فلتر زيت")
    click("إرسال")
    page.get_by_text("المتاح 4", exact=False).first.wait_for()
    print("PASS browser: signup, add, sale, dashboard, mobile layout and grounded chat")
    browser.close()
