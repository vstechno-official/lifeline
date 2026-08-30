# Records a scripted walkthrough of the Lifeline UI and saves it as
# docs/preview-raw.webm. Requires the ISOLATED pair:
#   backend:   LIFELINE_DATA_DIR=<temp dir> uvicorn lifeline.main:app --port 8001
#   frontend:  npx vite --config vite.recorder.config.ts   (port 5174, proxy -> 8001)
# The recording runs on a throwaway vault - your real vault on :8000 is untouched.
import pathlib

from playwright.sync_api import sync_playwright

BASE = "http://localhost:5174"
OUT = pathlib.Path(r"f:\apps\experiments\Lifeline_app\docs")
OUT.mkdir(exist_ok=True)
PW = "demo-vault-only-2026"  # recording-only throwaway vault; never a real secret
CSV = "date, description, amount\n2026-08-22, SWIGGY BANGALORE, 412.50\n2026-09-05, JIO RECHARGE UPI, 239.00\n"


def pause(ms=900):
    page.wait_for_timeout(ms)


with sync_playwright() as p:
    browser = p.chromium.launch()
    ctx = browser.new_context(
        viewport={"width": 1280, "height": 800},
        device_scale_factor=1,
        locale="en-IN",
        timezone_id="Asia/Kolkata",
        record_video_dir=str(OUT),
        record_video_size={"width": 1280, "height": 800},
        color_scheme="light",
    )
    page = ctx.new_page()

    # -- gate: create the vault ---------------------------------------------------
    page.goto(BASE, wait_until="networkidle")
    page.wait_for_timeout(1800)

    page.fill("#pw", PW)
    pause(700)
    page.fill("#anchor", "12500")
    pause(500)
    page.fill("#pw2", PW)
    pause(900)
    page.click('button:has-text("create vault")')
    page.wait_for_selector('a[href="#/commitments"]', timeout=30000)
    pause(1400)

    # -- commitments page: add a monthly income (salary) ---------------------------
    page.click('a[href="#/commitments"]')
    page.wait_for_selector('button:has-text("+ add income or commitment")', timeout=15000)
    pause(700)
    page.click('button:has-text("+ add income or commitment")')
    page.wait_for_selector("#c-label", timeout=10000)
    pause(500)
    page.fill("#c-label", "salary")
    page.type("#c-amount", "45000", delay=45)
    page.select_option("#c-kind", "income")
    page.select_option("#c-freq", "monthly")
    page.fill("#c-date", "2026-09-01")
    pause(700)
    page.click('button[type="submit"]:has-text("add commitment")')
    page.wait_for_selector("text=salary", timeout=10000)
    pause(1400)

    # -- commitments page: add a monthly expense (bus pass) ------------------------
    page.click('button:has-text("+ add income or commitment")')
    page.wait_for_selector("#c-label", timeout=10000)
    pause(500)
    page.fill("#c-label", "Bus pass")
    page.type("#c-amount", "1200", delay=45)
    page.select_option("#c-kind", "expense")
    page.select_option("#c-freq", "monthly")
    page.fill("#c-date", "2026-09-01")
    pause(700)
    page.click('button[type="submit"]:has-text("add commitment")')
    page.wait_for_selector("text=Bus pass", timeout=10000)
    pause(1400)

    # -- home page: voice-to-plan (typed) -> confirm --------------------------------
    page.click('a[href="#/home"]')
    page.wait_for_selector('button:has-text("plan it")', timeout=15000)
    page.fill('section[aria-label="voice to plan"] input.field', "salary 12000 on 5th")
    pause(800)
    page.click('button:has-text("plan it")')
    page.wait_for_selector("text=new future expense detected", timeout=15000)
    pause(2200)
    page.click('section[aria-label="voice to plan"] button:has-text("confirm")')
    page.wait_for_timeout(1500)

    # -- import page: paste CSV -> preview -> confirm import -------------------------
    page.click('a[href="#/import"]')
    page.wait_for_selector("textarea", timeout=15000)
    page.fill("textarea", CSV)
    pause(600)
    page.click('button:has-text("preview")')
    page.wait_for_selector("text=SWIGGY", timeout=15000)
    pause(2200)
    page.click('button:has-text("confirm import")')
    page.wait_for_selector("text=imported", timeout=15000)
    pause(1600)

    # -- goals page: add the laptop goal, show the income-aware plan ------------------
    page.click('a[href="#/goals"]')
    page.wait_for_selector('button:has-text("+ add goal")', timeout=15000)
    pause(600)
    page.click('button:has-text("+ add goal")')
    page.wait_for_selector("#g-label", timeout=10000)
    pause(400)
    page.fill("#g-label", "New laptop")
    page.type("#g-target", "55000", delay=45)
    page.fill("#g-date", "2026-10-29")
    pause(600)
    page.click('button[type="submit"]:has-text("add goal")')
    page.wait_for_selector("text=New laptop", timeout=10000)
    pause(900)
    page.click('button:has-text("show plan")')
    page.wait_for_selector("text=goal-first trajectory", timeout=15000)
    pause(3200)

    # -- home page: shock test --------------------------------------------------------
    page.click('a[href="#/home"]')
    shock = page.locator('section[aria-label="shock test"]')
    shock.scroll_into_view_if_needed()
    page.wait_for_timeout(900)
    shock.locator('button:has-text("income late by 15d")').click()
    page.wait_for_selector("text=running deterministic fold", timeout=10000)
    page.wait_for_selector('section[aria-label="shock test"] p:has-text("after // income late by 15d")', timeout=15000)
    pause(2800)

    # -- close on the hero --------------------------------------------------------------
    page.evaluate("window.scrollTo({top:0, behavior:'instant'})")
    pause(2400)

    video = page.video
    ctx.close()
    raw = video.path()
    browser.close()

    target = str(OUT / "preview-raw.webm")
    if pathlib.Path(raw) != pathlib.Path(target):
        pathlib.Path(raw).replace(target)
    print("RAW_OK", target)