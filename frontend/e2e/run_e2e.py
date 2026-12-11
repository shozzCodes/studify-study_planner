"""End-to-end test: starts the real app on the TEST database and drives it in a browser.

One-time setup:   pip install playwright && playwright install chromium
                  python -m backend.tests.prepare_test_db        (marks your Neon test branch)
Build the UI first (cd frontend && npm install && npm run build), then run:
                  python e2e/run_e2e.py
The test database is erased first (guarded: see backend/tests/dbtest.py).
Screenshots of the main screens are written to e2e/screenshots/.
"""
import json
import os
import re
import subprocess
import sys
import time
import urllib.request
from datetime import date, timedelta
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from backend.tests import dbtest  # noqa: E402
SHOTS = str(Path(__file__).resolve().parent / "screenshots")
Path(SHOTS).mkdir(exist_ok=True)
PORT = 8765
BASE = f"http://127.0.0.1:{PORT}"
problems, steps = [], []


def d(n): return (date.today() + timedelta(days=n)).isoformat()
def step(name): steps.append(name); print("✓", name)

def seed(api):
    api.post(BASE + "/api/auth/register", data={"username": "omar", "password": "password123", "display_name": "Omar Ali"})
    subs = {}
    for n, c in [("Data Structures", "indigo"), ("Mathematics", "green"), ("Physics", "orange")]:
        subs[n] = api.post(BASE + "/api/subjects", data={"name": n, "color": c, "description": f"About {n}"}).json()["id"]
    tasks = [("Implement the AVL tree", "assignment", "high", d(1), "Data Structures"),
             ("Problem set 7", "homework", "high", d(0), "Mathematics"),
             ("Lab report: pendulum", "assignment", "medium", d(2), "Physics"),
             ("Submit scholarship form", "other", "medium", d(-2), None),
             ("Email professor", "other", "low", None, None)]
    for t, c, p, due, s in tasks:
        api.post(BASE + "/api/tasks", data={"title": t, "category": c, "priority": p, "due_date": due, "subject_id": subs.get(s) if s else None})
    for off, st, dur, s, o in [(0, "09:00", 45, "Data Structures", "Graph traversal notes"), (0, "14:30", 60, "Mathematics", "Practice integration"), (-1, "10:00", 90, "Physics", "Lab prep")]:
        # finished focus sessions: the timer logs one row when it is finished
        api.post(BASE + "/api/sessions", data={"session_date": d(off), "start_time": st, "duration_minutes": dur, "actual_minutes": dur, "subject_id": subs[s], "objective": o})

def run():
    with sync_playwright() as p:
        browser = p.chromium.launch()
        ctx = browser.new_context(viewport={"width": 1440, "height": 900})
        seed(ctx.request)
        page = ctx.new_page()
        page.on("pageerror", lambda e: problems.append(f"pageerror: {e}"))
        page.on("console", lambda m: problems.append(f"console {m.type}: {m.text}") if m.type == "error" and "status of 4" not in m.text else None)
        page.on("response", lambda r: problems.append(f"http {r.status}: {r.url}") if r.status >= 500 else None)

        page.goto(BASE + "/tasks"); page.wait_for_load_state("networkidle")
        expect(page.get_by_text("Implement the AVL tree")).to_be_visible(); step("tasks load for a logged-in cookie")
        expect(page).to_have_title("Tasks · Studify"); step("browser tab title shows the page and the Studify name")

        # ---- complete / reopen
        row = page.locator("main li").filter(has_text="Email professor")
        row.get_by_role("checkbox").click()
        expect(page.get_by_text("Email professor")).to_have_count(0); step("completing removes it from the Open view")
        page.get_by_role("radio", name="Done").click()
        expect(page.get_by_text("Email professor")).to_be_visible(); step("completed task shows under Done")
        page.locator("main li").filter(has_text="Email professor").get_by_role("checkbox").click()
        page.get_by_role("radio", name="Open").click()
        expect(page.get_by_text("Email professor")).to_be_visible(); step("reopening returns it to Open")

        # ---- edit
        page.get_by_role("button", name='Edit "Problem set 7"').click()
        dlg = page.get_by_role("dialog")
        expect(dlg.get_by_label("Title")).to_have_value("Problem set 7")
        dlg.get_by_label("Title").fill("Problem set 8")
        dlg.get_by_role("radio", name="Low").click()
        dlg.get_by_role("button", name="Save changes").click()
        expect(page.get_by_text("Task updated").last).to_be_visible()
        expect(page.get_by_text("Problem set 8")).to_be_visible(); step("edit saves and the list updates")

        # ---- delete + undo
        page.get_by_role("button", name='Delete "Lab report: pendulum"').click()
        expect(page.get_by_text("Lab report: pendulum")).to_have_count(1)  # only inside the toast
        expect(page.get_by_text("Task deleted")).to_be_visible()
        page.get_by_role("button", name="Undo").click()
        expect(page.get_by_text("Task restored")).to_be_visible()
        expect(page.locator("main li").filter(has_text="Lab report: pendulum")).to_have_count(1); step("delete then Undo restores the task")

        # ---- delete from dialog with confirmation
        page.get_by_role("button", name='Edit "Email professor"').click()
        page.get_by_role("dialog").get_by_role("button", name="Delete").click()
        expect(page.get_by_role("alertdialog")).to_contain_text("Delete this task?")
        page.get_by_role("alertdialog").get_by_role("button", name="Cancel").click()
        expect(page.get_by_role("dialog")).to_be_visible()
        page.get_by_role("dialog").get_by_role("button", name="Delete").click()
        page.get_by_role("alertdialog").get_by_role("button", name="Delete").click()
        expect(page.locator("main li").filter(has_text="Email professor")).to_have_count(0); step("dialog delete asks for confirmation")

        # ---- search + filters
        page.get_by_label("Search tasks").fill("avl")
        expect(page.get_by_text("6 tasks")).to_have_count(0)
        expect(page.get_by_text("1 task", exact=True)).to_be_visible(); step("search narrows the list")
        page.get_by_label("Search tasks").fill("zzzz")
        expect(page.get_by_text("No tasks match")).to_be_visible()
        page.get_by_role("button", name="Clear filters").click()
        page.get_by_label("Subject", exact=True).select_option(label="Physics")
        expect(page.locator("main li")).to_have_count(1); step("subject filter and empty-result state work")
        page.get_by_role("button", name="Clear", exact=True).click()
        page.get_by_role("radio", name="Overdue").click()
        expect(page.get_by_text("Submit scholarship form")).to_be_visible()
        expect(page.locator("main li")).to_have_count(1); step("overdue filter")
        page.get_by_role("radio", name="Open").click()
        page.get_by_label("Sort by").select_option(label="Sort: Title")
        first = page.locator("main li").first
        expect(first).to_contain_text("Implement the AVL tree"); step("sort by title")

        # ---- focus (the Focus Timer replaced "Plan session")
        page.get_by_role("link", name="Focus").click()
        expect(page.get_by_text("Weekly goal")).to_be_visible()
        expect(page.get_by_role("button", name="Plan session")).to_have_count(0)
        page.get_by_role("radio", name="Day").click()
        expect(page.get_by_text("Graph traversal notes")).to_be_visible(); step("focus: today's logged sessions")
        page.get_by_text("Practice integration").click()
        dlg = page.get_by_role("dialog")
        dlg.get_by_label("What you worked on").fill("Practice integration by parts")
        dlg.get_by_label("Time studied (minutes)").fill("50")
        dlg.get_by_role("button", name="Save changes").click()
        expect(page.get_by_text("Practice integration by parts")).to_be_visible(); step("focus: edit a logged session")
        # Start the timer, fast-forward its banked time through storage, then finish and log it.
        page.get_by_role("button", name="Start focus").first.click()
        dlg = page.get_by_role("dialog")
        dlg.get_by_label("What will you work on?").fill("E2E timer run")
        dlg.get_by_role("button", name="Start").click()
        expect(page.get_by_role("timer")).to_be_visible(); step("focus: timer starts")
        page.evaluate("""() => { const s = JSON.parse(localStorage.getItem('focus-timer')); s.bankedMs = 12 * 60000; s.runningSince = null;
            const v = JSON.stringify(s); localStorage.setItem('focus-timer', v);
            window.dispatchEvent(new StorageEvent('storage', { key: 'focus-timer', newValue: v })); }""")
        page.get_by_role("button", name=re.compile(r"^Finish")).click()
        expect(page.get_by_text(re.compile(r"^Logged")).last).to_be_visible()
        expect(page.get_by_text("E2E timer run")).to_be_visible(); step("focus: finishing logs one session")
        page.get_by_role("button", name="Previous day").click()
        expect(page.get_by_text("Lab prep")).to_be_visible()
        page.get_by_role("radio", name="Week").click()
        expect(page.get_by_text("Lab prep")).to_be_visible(); step("focus: navigation and week view")
        page.screenshot(path=SHOTS + "/20-focus-week.png", full_page=True)

        # ---- calendar
        page.get_by_role("link", name="Calendar").click()
        page.get_by_role("button", name=re.compile(r"^" + date.today().strftime("%A, %B ") + str(date.today().day) + r"(,|$)")).click()
        page.get_by_role("button", name="Add task on this day").click()
        dlg = page.get_by_role("dialog")
        expect(dlg.get_by_label("Due date")).to_have_value(d(0))
        dlg.get_by_label("Title").fill("Calendar-made task")
        dlg.get_by_role("button", name="Add task").click()
        expect(page.get_by_text("Calendar-made task").first).to_be_visible(); step("calendar: add a task on the selected day")
        page.get_by_role("radio", name="Week").click()
        expect(page.get_by_text("Calendar-made task").first).to_be_visible()
        page.get_by_role("button", name="Next week").click(); page.get_by_role("button", name="Today").click()
        page.get_by_role("radio", name="Month").click()
        page.get_by_role("button", name="Next month").click()
        page.get_by_role("button", name="Previous month").click(); step("calendar: week/month switching and navigation")

        # ---- subjects
        page.get_by_role("link", name="Subjects").click()
        page.get_by_role("link", name="Open Physics").click()
        expect(page.get_by_role("heading", name="Physics")).to_be_visible()
        page.get_by_role("button", name="Add task").first.click()
        dlg = page.get_by_role("dialog")
        expect(dlg.get_by_label("Subject")).to_have_value(re.compile(r"\d+"))
        dlg.get_by_label("Title").fill("Physics homework")
        dlg.get_by_role("button", name="Add task").click()
        expect(page.get_by_text("Physics homework")).to_be_visible(); step("subject detail: add a task pre-assigned to the subject")
        page.get_by_role("button", name="Edit", exact=True).click()
        dlg = page.get_by_role("dialog")
        dlg.get_by_label("Name").fill("Physics 101")
        dlg.get_by_role("button", name="Save changes").click()
        expect(page.get_by_role("heading", name="Physics 101")).to_be_visible(); step("subject detail: rename")
        page.get_by_role("button", name="Edit", exact=True).click()
        page.get_by_role("dialog").get_by_role("button", name="Delete").click()
        expect(page.get_by_role("alertdialog")).to_contain_text("are kept")
        page.get_by_role("alertdialog").get_by_role("button", name="Delete subject").click()
        page.get_by_role("link", name="Tasks", exact=True).click()
        expect(page.get_by_text("Physics homework")).to_be_visible(); step("deleting a subject keeps its tasks")
        page.goto(BASE + "/subjects/9999")
        expect(page.get_by_text("Subject not found")).to_be_visible(); step("unknown subject shows a not-found state")

        # ---- analytics
        page.get_by_role("link", name="Analytics").click()
        page.get_by_role("radio", name="7 days").click()
        expect(page.get_by_text("Last 7 days")).to_be_visible()
        page.get_by_role("radio", name="90 days").click()
        expect(page.get_by_text("Last 90 days")).to_be_visible(); step("analytics: ranges")

        # ---- settings: theme, week start, profile, password
        page.get_by_role("link", name="Settings").click()
        page.get_by_role("radio", name="Dark").click()
        expect(page.locator("html")).to_have_class(re.compile("dark"))
        page.screenshot(path=SHOTS + "/21-settings-dark.png", full_page=True); step("settings: dark theme applies instantly")
        page.reload(); page.wait_for_load_state("networkidle")
        expect(page.locator("html")).to_have_class(re.compile("dark")); step("theme persists after reload")
        page.get_by_role("link", name="Dashboard").click(); page.wait_for_timeout(700)
        page.screenshot(path=SHOTS + "/22-dashboard-dark.png", full_page=True)
        # ---- sidebar theme slider: instant, keyboard friendly, saved after a short pause
        slider = page.get_by_role("slider", name="Theme")
        expect(slider).to_have_attribute("aria-valuetext", "Dark")
        slider.fill("1")
        expect(slider).to_have_attribute("aria-valuetext", "System")
        slider.fill("0")
        expect(page.locator("html")).not_to_have_class(re.compile("dark")); step("sidebar slider: Light applies instantly")
        slider.fill("2")
        expect(page.locator("html")).to_have_class(re.compile("dark")); step("sidebar slider: Dark applies instantly")
        page.wait_for_timeout(900)          # the save is sent once the slider stops moving
        page.reload(); page.wait_for_load_state("networkidle")
        expect(page.get_by_role("slider", name="Theme")).to_have_attribute("aria-valuetext", "Dark"); step("sidebar slider: choice persists after reload")
        page.get_by_role("slider", name="Theme").focus(); page.keyboard.press("Home")
        expect(page.locator("html")).not_to_have_class(re.compile("dark")); step("sidebar slider: keyboard works")
        page.wait_for_timeout(900)
        page.get_by_role("link", name="Settings").click()
        page.get_by_role("radio", name="Light").click()
        page.get_by_role("radio", name="Sunday").click()
        page.get_by_label("Display name").fill("Omar A.")
        page.get_by_label("Daily study goal (hours)").fill("3")
        page.get_by_role("button", name="Save changes").click()
        expect(page.get_by_text("Settings saved")).to_be_visible()
        expect(page.get_by_text("Omar A.").first).to_be_visible(); step("settings: profile and planning save")
        page.get_by_label("Daily study goal (hours)").fill("0")
        page.get_by_role("button", name="Save changes").click()
        expect(page.get_by_text("Must be between 15 and 1440 minutes.")).to_be_visible()
        page.get_by_label("Daily study goal (hours)").fill("2"); step("settings: server validation message shown")
        page.get_by_role("link", name="Focus").click()
        expect(page.get_by_text("SUN", exact=False).first).to_be_visible(); step("week start preference changes the Focus page")
        page.get_by_role("link", name="Settings").click()
        page.get_by_label("Current password").fill("wrong-password")
        page.get_by_label("New password").fill("brand-new-pass")
        page.get_by_role("button", name="Change password").click()
        expect(page.get_by_text("Your current password is not correct.")).to_be_visible()
        page.get_by_label("Current password").fill("password123")
        page.get_by_role("button", name="Change password").click()
        expect(page.get_by_text("Password changed").first).to_be_visible(); step("settings: change password")
        with page.expect_download() as dl:
            page.get_by_role("link", name="Export data (JSON)").click()
        exported = json.load(open(dl.value.path()))
        assert exported["user"]["username"] == "omar" and len(exported["tasks"]) >= 4 and len(exported["subjects"]) == 2, exported["user"]
        step("export downloads the user's data")

        # ---- logout / login
        page.get_by_role("button", name="Log out").first.click()
        expect(page.get_by_role("button", name="Log in")).to_be_visible(); step("logout returns to the login screen")
        expect(page.get_by_role("heading", name="Studify")).to_be_visible()
        expect(page.get_by_text("Study smarter. Stay organized.")).to_be_visible()
        expect(page).to_have_title("Studify – Study smarter. Stay organized."); step("login screen shows the Studify name, tagline and title")
        page.get_by_label("Username").fill("omar"); page.get_by_label("Password").fill("password123")
        page.get_by_role("button", name="Log in").click()
        expect(page.get_by_text("Invalid username or password.")).to_be_visible(); step("old password is rejected")
        page.get_by_label("Password").fill("brand-new-pass")
        page.get_by_role("button", name="Log in").click()
        expect(page.get_by_role("heading", level=1)).to_contain_text("Settings"); step("login with the new password (stays on the same page)")
        page.reload(); page.wait_for_load_state("networkidle")
        expect(page.get_by_role("heading", level=1)).to_contain_text("Settings"); step("session survives a reload")
        page.get_by_role("link", name="Dashboard").click()
        expect(page.get_by_role("heading", level=1)).to_contain_text("Omar")

        # ---- task dialog screenshot
        page.get_by_role("link", name="Tasks", exact=True).click()
        page.get_by_role("button", name="New task").first.click()
        page.get_by_role("dialog").get_by_label("Title").fill("Screenshot task"); page.wait_for_timeout(300)
        page.screenshot(path=SHOTS + "/23-task-dialog.png")
        page.keyboard.press("Escape")

        # ---- mobile
        m = browser.new_context(viewport={"width": 390, "height": 844}, storage_state=ctx.storage_state())
        mp = m.new_page()
        mp.on("pageerror", lambda e: problems.append(f"mobile pageerror: {e}"))
        mp.goto(BASE); mp.wait_for_load_state("networkidle"); mp.wait_for_timeout(600)
        mp.screenshot(path=SHOTS + "/30-mobile-dashboard.png", full_page=True)
        assert mp.evaluate("document.documentElement.scrollWidth <= window.innerWidth + 1"), "horizontal overflow on mobile dashboard"
        mp.get_by_role("button", name="Open menu").click()
        mp.screenshot(path=SHOTS + "/31-mobile-menu.png")
        mp.get_by_role("link", name="Tasks").click()
        mp.wait_for_timeout(500)
        for name, path in [("tasks", "/tasks"), ("focus", "/focus"), ("calendar", "/calendar"), ("analytics", "/analytics"), ("settings", "/settings"), ("subjects", "/subjects")]:
            mp.goto(BASE + path); mp.wait_for_load_state("networkidle"); mp.wait_for_timeout(600)
            ok = mp.evaluate("document.documentElement.scrollWidth <= window.innerWidth + 1")
            mp.screenshot(path=f"{SHOTS}/32-mobile-{name}.png", full_page=True)
            assert ok, f"horizontal overflow on mobile {name}"
        step("mobile: all pages fit the screen width, menu opens")
        browser.close()

    print("\nPROBLEMS:" if problems else "\nno page errors, no 5xx responses", *problems, sep="\n  ")


def main():
    url = dbtest.reset_database(dbtest.require_url())      # refuses anything that is not a marked test database
    server = subprocess.Popen(
        [sys.executable, "-m", "uvicorn", "backend.main:create_app", "--factory", "--port", str(PORT)],
        cwd=ROOT, env={**os.environ, "DATABASE_URL": url, "APP_ENV": "development"},
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        for _ in range(60):
            try:
                urllib.request.urlopen(BASE + "/api/health", timeout=1)
                break
            except OSError:
                time.sleep(0.25)
        else:
            sys.exit("server did not start")
        run()
    finally:
        server.terminate()
        server.wait(timeout=10)
    if problems:
        sys.exit(1)


if __name__ == "__main__":
    main()
