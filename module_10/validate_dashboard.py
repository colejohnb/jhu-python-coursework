"""Validate artifacts, Dash callbacks, and browser behavior; capture dashboard.png."""

import json
import math
import csv
import hashlib

import numpy as np
import pandas as pd
from playwright.sync_api import sync_playwright

from dashboard import APP, DATA, RAW, update_region
from visualization import ROOT, TITLE, summarize


def validate_missingness():
    """Independently verify raw blanks, missingness denominators, and exclusions."""
    with (ROOT / "data" / "Loan_Default.csv").open(newline="", encoding="utf-8") as source:
        blank_rows = [row for row in csv.DictReader(source) if not row["age"].strip()]
    assert len(blank_rows) == 200
    assert all(row["Status"] == "1" for row in blank_rows)
    assert RAW[["ID", "Status"]].equals(DATA[["ID", "Status"]])
    assert set(RAW.loc[RAW.age.isna(), "ID"]) == {int(row["ID"]) for row in blank_rows}
    recorded = json.loads((ROOT / "data" / "source.json").read_text())
    assert recorded["csv_sha256"] == hashlib.sha256(
        (ROOT / "data" / "Loan_Default.csv").read_bytes()).hexdigest()
    audit = pd.read_csv(ROOT / "reports" / "missingness_by_status.csv", index_col="column")
    assert set(audit.index) == set(RAW.columns)
    for column in RAW:
        missing = RAW[column].isna()
        row = audit.loc[column]
        for outcome, label in [(0, "nondefault"), (1, "default")]:
            count = int((missing & RAW.Status.eq(outcome)).sum())
            assert row[f"missing_{label}_n"] == count
            assert math.isclose(row[f"missing_pct_{label}"],
                                count / RAW.Status.eq(outcome).sum() * 100, abs_tol=1e-10)
    assert audit.loc["Interest_rate_spread", "missingness_gap_pp"] == 100
    assert audit.loc["rate_of_interest", "missing_default_n"] == 36439
    scenarios = pd.read_csv(ROOT / "reports" / "exclusion_sensitivity.csv")
    masks = [RAW.Status.notna(), RAW.age.notna(),
             RAW[["age", "income", "dtir1", "Credit_Score"]].notna().all(axis=1),
             RAW.notna().all(axis=1)]
    for row, mask in zip(scenarios.to_dict("records"), masks):
        assert row["n"] == int(mask.sum())
        assert row["defaults"] == RAW.loc[mask, "Status"].sum()
        assert math.isclose(row["rate_pct"], RAW.loc[mask, "Status"].mean() * 100)
    assert scenarios.iloc[-1].defaults == 0
    ages = pd.read_csv(ROOT / "reports" / "age_sensitivity.csv")
    full = ages[ages.scenario.eq("All records")].drop(columns="scenario").reset_index(drop=True)
    known = ages[ages.scenario.eq("Age observed")].drop(columns="scenario").reset_index(drop=True)
    pd.testing.assert_frame_equal(full, known)
    return {"raw_blank_age_n": len(blank_rows), "raw_blank_age_defaults": 200,
            "all_original_columns_audited": len(audit),
            "known_age_rates_unchanged": True, "complete_case_defaults": 0}


def validate_trace(figure, subset):
    """Verify every plotted count and Wilson bound against original grouped rows."""
    trace = figure.data[0]
    assert "Unknown" not in trace.x
    for age, amount, values in zip(trace.x, trace.y, trace.customdata):
        loans = subset.loc[subset.age.eq(age) & subset.amount_band.eq(amount), "Status"]
        size, defaults = len(loans), int(loans.sum())
        assert size >= 100 and values[0] == size and values[1] == defaults
        rate, z_squared = defaults / size, 1.96**2
        midpoint = (defaults + z_squared / 2) / (size + z_squared)
        halfwidth = 1.96 * math.sqrt(defaults * (1 - rate) + z_squared / 4) / (size + z_squared)
        assert np.allclose(values[2:5],
                           [rate * 100, (midpoint - halfwidth) * 100,
                            (midpoint + halfwidth) * 100])
    assert any(f"Blank age: {int(subset.age.eq('Unknown').sum()):,} records" in note.text
               for note in figure.layout.annotations)


def validate_data_and_routes():
    """Verify denominators, chart statistics, and actual Dash callback responses."""
    assert len(DATA) == 148670
    assert int(DATA.Status.sum()) == 36639
    assert DATA.age.isna().sum() == 0
    assert DATA.term_band.isna().sum() == 0
    assert (DATA.term_band == "Unknown").sum() == 41
    for name in ["age", "loan_terms"]:
        table = pd.read_csv(ROOT / "reports" / f"{name}_rates.csv")
        assert table.n.sum() == len(DATA)
        assert table.defaults.sum() == DATA.Status.sum()
        assert np.allclose(table.rate, table.defaults / table.n)
        assert ((table.lower <= table.rate) & (table.upper >= table.rate)).all()
    client = APP.server.test_client()
    for route in ["/", "/_dash-layout", "/_dash-dependencies",
                  "/assets/borrower_segments.png", "/assets/loan_characteristics.png"]:
        assert client.get(route).status_code == 200, route
    checks = []
    for region in ["All regions"] + sorted(DATA.Region.unique()):
        figure = update_region(region)
        subset = DATA if region == "All regions" else DATA.loc[DATA.Region.eq(region)]
        expected = summarize(subset.loc[subset.age.ne("Unknown")], ["age", "amount_band"])
        expected = expected.loc[expected.n >= 100]
        assert len(figure.data[0].x) == len(expected)
        assert np.allclose(figure.data[0].marker.color, expected.rate * 100)
        assert np.allclose(figure.data[0].customdata[:, 0], expected.n)
        validate_trace(figure, subset)
        response = client.post("/_dash-update-component", json={
            "output": "risk-chart.figure",
            "outputs": {"id": "risk-chart", "property": "figure"},
            "inputs": [{"id": "region", "property": "value", "value": region}],
            "state": [], "changedPropIds": ["region.value"],
        })
        assert response.status_code == 200, response.data
        checks.append({"region": region, "records": len(subset), "visible_groups": len(expected)})
    return checks


def validate_browser():
    """Check rendered charts, filter interaction, offline HTML, and narrow layout."""
    errors = []
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        page = browser.new_page(viewport={"width": 1600, "height": 1150}, device_scale_factor=1)
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.goto("http://127.0.0.1:8050", wait_until="networkidle")
        page.locator("#risk-chart .main-svg").first.wait_for()
        assert page.locator("h1").inner_text() == TITLE
        assert page.locator("p").count() == 3
        assert page.locator("section img").evaluate_all(
            "images => images.every(image => image.complete && image.naturalWidth > 0)"
        )
        page.locator("#region").click()
        page.get_by_text("North-East", exact=True).click()
        page.wait_for_function("document.querySelector('#risk-chart .gtitle').textContent.includes('North-East')")
        page.get_by_text("No groups meet the minimum", exact=False).wait_for()
        page.locator("#region").click()
        page.get_by_text("North", exact=True).click()
        page.wait_for_function("document.querySelector('#risk-chart .gtitle').textContent.includes('· North')")
        page.locator("#risk-chart .scatterlayer .point").first.wait_for()
        bubble = page.locator("#risk-chart .scatterlayer .point").first.bounding_box()
        page.mouse.move(bubble["x"] + bubble["width"] / 2,
                        bubble["y"] + bubble["height"] / 2)
        page.locator("#risk-chart .hovertext").wait_for()
        tooltip = page.locator("#risk-chart .hoverlayer").text_content()
        assert "Observed default rate:" in tooltip and "95% Wilson interval:" in tooltip
        assert "%{" not in tooltip and ".0" not in tooltip.split("Records:")[1].split("Defaults:")[0]
        page.mouse.move(10, 10)
        page.locator("#region").click()
        page.get_by_text("All regions", exact=True).click()
        page.wait_for_function("document.querySelector('#risk-chart .gtitle').textContent.includes('All regions')")
        page.locator("#risk-chart .scatterlayer .point").first.wait_for()
        page.screenshot(path=str(ROOT / "dashboard.png"), full_page=True)
        page.set_viewport_size({"width": 390, "height": 844})
        page.wait_for_timeout(500)
        assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth"), "Mobile overflow"
        page.goto((ROOT / "assets" / "interactive_risk.html").as_uri(), wait_until="load")
        page.locator(".main-svg").first.wait_for()
        assert page.locator(".scatterlayer .point").count() > 0
        page.locator(".updatemenu-header").click()
        page.locator(".updatemenu-dropdown-button").filter(has_text="North-East").click()
        page.wait_for_function("document.querySelector('.gtitle').textContent.includes('North-East')")
        page.get_by_text("No groups meet the minimum", exact=False).wait_for()
        assert page.locator(".scatterlayer .point").count() == 0
        page.locator(".updatemenu-header").click()
        page.locator(".updatemenu-dropdown-button").filter(has_text="All regions").click()
        page.locator(".scatterlayer .point").first.wait_for()
        page.locator(".updatemenu-header").click()
        page.locator(".updatemenu-dropdown-button").filter(has_text="South").click()
        page.wait_for_function("document.querySelector('.gtitle').textContent.includes('South')")
        page.get_by_text("Blank age: 200 records", exact=False).wait_for()
        assert page.locator(".scatterlayer .point").count() == 26
        assert not errors, errors
        browser.close()
    return {"javascript_errors": errors, "screenshot": "dashboard.png",
            "mobile_overflow": False, "offline_html_filter": "passed"}


if __name__ == "__main__":
    result = {"missingness": validate_missingness(),
              "data_and_callback_checks": validate_data_and_routes(),
              "browser": validate_browser(), "status": "passed"}
    (ROOT / "reports" / "validation.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
    print(json.dumps(result, indent=2))
