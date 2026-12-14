"""Serve the Module 10 single-page loan-default dashboard."""

from dash import Dash, Input, Output, dcc, html
from visualization import ASSETS, TITLE, generate, load_data, risk_figure

if not (ASSETS / "borrower_segments.png").exists():
    generate()

RAW, DATA, EDGES = load_data()
KNOWN_RATE = DATA.loc[DATA.age.ne("Unknown"), "Status"].mean()
BLANK_AGE = DATA.loc[DATA.age.eq("Unknown")]
SPREAD_MISSING = RAW.groupby("Status")["Interest_rate_spread"].agg(
    lambda column: column.isna().mean())
APP = Dash(__name__, title="Module 10 | Loan default", assets_folder=str(ASSETS))
server = APP.server
APP.layout = html.Main([
    html.Header([
        html.Div("JOHNS HOPKINS  /  MODULE 10", className="eyebrow"),
        html.H1(TITLE),
        html.P("Compare observed borrower and loan patterns in 2019 records, "
               "with missing information examined separately."),
    ]),
    html.Div([
        html.Div([html.Strong(f"{len(DATA):,}"), html.Span("loan records · 2019")]),
        html.Div([html.Strong(f"{DATA.Status.mean():.2%}"),
                  html.Span("overall default rate")]),
        html.Div([html.Strong(f"{int(DATA.Status.sum()):,}"),
                  html.Span("recorded defaults · Status = 1")]),
    ], className="metrics"),
    html.Div([
        html.Section([html.Img(src="/assets/borrower_segments.png",
                               alt="Default rates by age, sample counts "
                                   "and 95% Wilson intervals")]),
        html.Section([html.Img(src="/assets/loan_characteristics.png",
                               alt="Default rates by loan amount quartile and loan term")]),
    ], className="chart-grid"),
    html.Section([
        html.Div([
            html.Label("Compare a region", htmlFor="region"),
            dcc.Dropdown(id="region", options=["All regions"] +
                         sorted(DATA.Region.unique()),
                         value="All regions", clearable=False, searchable=False),
            html.Span("Bubble area = records · color = default rate · "
                      "hover for counts and intervals"),
        ], className="controls"),
        dcc.Graph(id="risk-chart", figure=risk_figure(DATA), config={"displaylogo": False}),
    ]),
    html.Footer([
        html.P(f"Raw-data check: all {len(BLANK_AGE):,} blank-age records are labeled defaults; "
               f"excluding them changes the overall rate from {DATA.Status.mean():.2%} to "
               f"{KNOWN_RATE:.2%}, while interest-rate spread is missing for "
               f"{SPREAD_MISSING[1]:.0%} of defaults versus {SPREAD_MISSING[0]:.0%} "
               "of non-defaults."),
        html.P("These descriptive associations do not establish causes or U.S. population "
               "risks; age plots omit blank ages, the heatmap omits 41 blank terms, "
               "and cells below 100 records are hidden."),
        html.Div("Amount quartile boundaries (source currency unspecified): " +
                 " / ".join(f"{value:,.0f}" for value in EDGES)),
        html.A("Dataset: Yasser H · Kaggle Loan Default Dataset",
               href="https://www.kaggle.com/datasets/yasserh/loan-default-dataset",
               target="_blank"),
    ]),
])


@APP.callback(Output("risk-chart", "figure"), Input("region", "value"))
def update_region(region):
    """Recalculate group denominators for the selected region."""
    return risk_figure(DATA, region)


if __name__ == "__main__":
    APP.run(debug=False, host="127.0.0.1", port=8050)
