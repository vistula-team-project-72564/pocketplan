import os, subprocess, tempfile, time, urllib.request, sys
from playwright.sync_api import sync_playwright

base = "http://127.0.0.1:8765"


def start():
    proc = subprocess.Popen(
        [
            sys.executable,
            "-m",
            "uvicorn",
            "main:app",
            "--port",
            "8765",
            "--log-level",
            "warning",
        ]
    )
    for _ in range(60):
        try:
            urllib.request.urlopen(base + "/api/health")
            return proc
        except OSError:
            time.sleep(0.1)
    raise RuntimeError


with tempfile.TemporaryDirectory() as d, sync_playwright() as pw:
    os.environ["SECURE_COOKIE"] = "0"
    os.environ["DB_PATH"] = d + "/demo.db"
    s = start()
    try:
        b = pw.chromium.launch(executable_path=os.getenv("CHROME_PATH"))
        p = b.new_page(viewport={"width": 1280, "height": 920})
        p.set_default_timeout(3000)
        p.on("pageerror", lambda e: print(e))
        p.on("dialog", lambda a: a.accept())
        p.goto(base)

        def click(t):
            p.get_by_role("button", name=t, exact=True).first.click()

        def fill(n, v):
            p.fill("[name=" + n + "]", v)

        fill("username", "campus_demo")
        fill("password", "local-demo-only")
        click("Create account")
        p.wait_for_selector("#board")
        p.fill("#month", "2026-12")
        p.dispatch_event("#month", "change")
        p.wait_for_timeout(150)
        click("Set budget")
        fill("amount", "2400")
        click("Save")
        p.wait_for_selector('#limit:text("Edit budget")')
        for day, name, cat, cost in [
            ("01", "Dorm rent", "Housing", "970"),
            ("03", "Monthly transit pass", "Travel", "55"),
            ("07", "Film club tickets", "Leisure", "48"),
            ("10", "Groceries", "Food", "184.30"),
            ("14", "Database systems textbook", "Study", "115"),
            ("18", "Campus lunch", "Food", "28.50"),
        ]:
            click("＋ Add expense")
            fill("title", name)
            fill("day", "2026-12-" + day)
            p.select_option("[name=category]", cat)
            fill("amount", cost)
            click("Save")
            p.get_by_text(name, exact=True).wait_for()
        p.screenshot(path="docs/dashboard.png", full_page=True)
        click("Edit")
        p.screenshot(path="docs/edit.png")
        fill("title", "Lunch updated")
        click("Save")
        p.get_by_text("Lunch updated").wait_for()
        s.terminate()
        s.wait()
        s = start()
        p.reload()
        p.wait_for_selector("#board")
        p.fill("#month", "2026-12")
        p.dispatch_event("#month", "change")
        p.get_by_text("Lunch updated").wait_for()
        p.set_viewport_size({"width": 390, "height": 844})
        p.select_option("#filter", "Food")
        assert p.locator(".row").count() == 2
        assert p.evaluate("document.documentElement.scrollWidth") <= 390
        p.screenshot(path="docs/mobile.png", full_page=True)
        click("Delete")
        p.get_by_text("Lunch updated").wait_for(state="detached")
        click("Sign out")
        p.wait_for_selector("#auth")
        print("Browser passed")
    finally:
        s.terminate()
        s.wait()
