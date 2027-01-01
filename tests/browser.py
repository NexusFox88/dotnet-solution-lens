"""Exercise partial reads and recovery in the installed MCP Apps resource."""

from importlib.resources import files
from pathlib import Path
from tempfile import TemporaryDirectory

from playwright.sync_api import sync_playwright

from solution_lens.model import model
from solution_lens.render import render


def report(path, dependencies=()):
    return {
        "projectPath": str(path),
        "success": True,
        "targetFrameworks": ["net11.0"],
        "projectReferences": [{"path": p} for p in dependencies],
        "packageReferences": [{"name": "Tools.Core", "version": "1.2.3"}],
    }


def payload(solution, reports):
    data = model(solution, reports)
    svg = render(data)
    narrow = render(data, True)
    assert svg and narrow
    return {"_meta": {"solution-lens": {"data": data, "svg": svg, "narrow": narrow}}}


def show(page, result):
    page.evaluate(
        """params => new Promise(resolve => {
            addEventListener('message', function seen(event) {
                if (event.data.method !== 'ui/notifications/tool-result') return;
                removeEventListener('message', seen);
                resolve();
            });
            postMessage({jsonrpc:'2.0',method:'ui/notifications/tool-result',params}, '*');
        })""",
        result,
    )


def check(browser, base):
    solution = base / "Demo.slnx"
    app = base / "app/Lib.csproj"
    tests = base / "tests/Lib.csproj"
    reports = {app: None, tests: report(tests, ["../app/Lib.csproj"])}
    page = browser.new_page(offline=True)
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.set_content(files("solution_lens").joinpath("view.html").read_text())
    show(page, payload(solution, reports))
    assert "1 confirmed reference" in page.inner_text("#stats")
    assert "Unknown" in page.inner_text("#links")
    assert "0 direct packages" not in page.get_attribute(
        "[data-part-id=p0]", "aria-label"
    )
    page.press("#coverage button", "Enter")
    assert "Unknown" in page.inner_text("h2")
    assert "tests/Lib.csproj" in page.inner_text("#links")
    page.press("#mode", "Space")
    assert "confirmed" in page.inner_text("li")
    page.set_viewport_size({"width": 390, "height": 820})
    page.wait_for_selector("[data-part-id=p0][aria-pressed=true]")
    assert page.evaluate("document.documentElement.scrollWidth") == 390
    assert "app/Lib.csproj" in page.text_content("#path")

    reports[app] = report(app)
    show(page, payload(solution, reports))
    assert not page.is_visible("#coverage")
    assert "1 shared package" in page.inner_text("#stats")
    assert "None" in page.inner_text("#links")
    page.press("[data-part-id=p0]", "Enter")
    assert "Direct packages · 1" == page.inner_text("h2")
    page.click("#mode")
    assert page.locator("li button").count() == 2

    reports[app]["packageReferences"] = []
    show(page, {"_meta": {"solution-lens": {"data": model(solution, reports)}}})
    page.select_option("select", "0")
    assert page.inner_text("h2") == "Direct packages · 0"
    assert page.inner_text("li") == "None"

    show(page, {"content": [{"type": "text", "text": "Plain result"}]})
    page.set_viewport_size({"width": 1024, "height": 900})
    page.evaluate("new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r)))")
    assert page.inner_text("main") == "Plain result"
    assert not errors, errors
    page.close()


if __name__ == "__main__":
    with TemporaryDirectory() as tmp, sync_playwright() as pw:
        browser = pw.chromium.launch(channel="chrome")
        check(browser, Path(tmp).resolve())
        browser.close()
    print("Partial, recovered, zero, and text-only results passed.")
