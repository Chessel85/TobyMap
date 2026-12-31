"""P4-T17ba3: the report dialog in the browser, in Chromium and Firefox (INF-10, DP227, ACC-7). The test pack's
North Atlantic Ocean has more than 25 features on its shores, so its Bordering group ends in Run report."""
import pytest

from tests.web.test_shell_page import open_app

pytest.importorskip("playwright")

AZORES = {"lat": 38.5, "lon": -28.0, "zoom_m": 1000000, "step_m": 25000}


def open_report(page, site_url):
    open_app(page, site_url, state=AZORES)
    page.keyboard.press("Control+f")
    page.locator("#search-field").type("North Atlantic Ocean")
    page.locator("#search-list option").first.wait_for(timeout=15000)
    page.keyboard.press("Enter")
    page.locator("#searchdialog").wait_for(state="hidden")
    page.keyboard.press("Shift+Digit3")
    page.wait_for_function("document.activeElement.getAttribute('aria-level') === '1'"
                           " && document.activeElement.getAttribute('aria-expanded') === 'true'", timeout=30000)
    if "North Atlantic" not in page.evaluate("document.activeElement.getAttribute('aria-label')"):
        # The search found the South Atlantic Ocean first; North Atlantic Ocean is its first neighbour.
        page.keyboard.press("ArrowRight")
        page.keyboard.press("Enter")
        page.wait_for_function("window.tobymap.announcements.some(a => a.text.startsWith('North Atlantic Ocean'))", timeout=30000)
        page.keyboard.press("Shift+Digit3")
        page.wait_for_function("document.activeElement.getAttribute('aria-label').startsWith('Bordering North Atlantic')", timeout=30000)
    page.keyboard.press("ArrowRight")   # onto its first item
    for _ in range(60):   # down the tree, as a person does, to the Run report line
        if page.evaluate("document.activeElement.textContent.startsWith('Run report')"):
            break
        if page.evaluate("document.activeElement.getAttribute('aria-expanded') === 'false'"
                         " && document.activeElement.getAttribute('aria-label').startsWith('Shores')"):
            page.keyboard.press("ArrowRight")   # a long subgroup is listed once it is opened (P6-T104)
            page.wait_for_function("document.activeElement.querySelector('[role=treeitem]') !== null", timeout=15000)
        page.keyboard.press("ArrowDown")
        page.wait_for_timeout(30)
    assert page.evaluate("document.activeElement.textContent.startsWith('Run report')"), page.evaluate("document.activeElement.getAttribute('aria-label')")
    page.keyboard.press("Enter")
    page.locator("#report-list").wait_for(state="visible", timeout=30000)
    page.wait_for_function("document.querySelectorAll('#report-list [role=option]').length > 0"
                           " && document.querySelector('#report-row-0').textContent !== ''", timeout=30000)


def test_it_opens_with_only_the_rows_in_view_and_the_place(page, site_url):
    open_report(page, site_url)
    assert page.evaluate("document.activeElement.id") == "report-list"
    rows = page.locator("#report-list [role=option]")
    assert rows.count() == 25
    size = int(rows.first.get_attribute("aria-setsize"))
    assert size > 25
    assert page.locator("#report-place").inner_text() == f"1 of {size:,}"
    assert page.locator("#report-close").inner_text() == "Close"


def test_down_moves_through_the_list_asking_for_more_rows(page, site_url):
    open_report(page, site_url)
    for _ in range(30):
        page.keyboard.press("ArrowDown")
    page.wait_for_function("document.querySelector('#report-list').getAttribute('aria-activedescendant') === 'report-row-30'"
                           " && document.querySelector('#report-row-30').textContent !== ''", timeout=15000)
    assert page.locator("#report-list [role=option]").count() == 25
    size = int(page.locator("#report-list [role=option]").first.get_attribute("aria-setsize"))
    assert page.locator("#report-place").inner_text() == f"31 of {size:,}"


def test_largest_first_puts_the_largest_country_first(page, site_url):
    """P6-T65: the Order list has it for a list of areas."""
    open_report(page, site_url)
    page.locator("#report-sort").select_option(label="Largest first")
    page.wait_for_function("document.querySelector('#report-row-0').textContent.startsWith('Canada,')", timeout=30000)
    assert page.locator("#report-sort").input_value() == "area"


def test_the_filter_narrows_the_list(page, site_url):
    open_report(page, site_url)
    before = int(page.locator("#report-list [role=option]").first.get_attribute("aria-setsize"))
    page.locator("#report-filter").fill("zzzzqq")
    page.wait_for_function("document.querySelector('#report-shown').textContent.startsWith('0')"
                           " || document.querySelector('#report-list [role=option]') === null", timeout=60000)
    assert page.locator("#report-list [role=option]").count() == 0 and before > 0


def test_go_to_closes_and_close_lets_it_go(page, site_url):
    open_report(page, site_url)
    page.locator("#report-close").click()
    page.locator("#reportdialog").wait_for(state="hidden")
    open_report(page, site_url)
    page.keyboard.press("Enter")
    page.locator("#reportdialog").wait_for(state="hidden", timeout=15000)


def test_escape_closes_it_too(page, site_url):
    open_report(page, site_url)
    page.keyboard.press("Escape")
    page.locator("#reportdialog").wait_for(state="hidden")
