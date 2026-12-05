"""Build the portable Power BI project from the notebook's SQLite export.

Run with Python 3.10+ from any directory. No third-party packages are required.
Writes the shipped report layout and semantic model under power_bi/.
"""
from __future__ import annotations

import base64
import csv
import hashlib
import json
from pathlib import Path
import uuid
import zlib

ROOT = Path(__file__).resolve().parent
PROJECT = ROOT / "power_bi"
NAME = "Bank Campaign Conversion"
REPORT = PROJECT / f"{NAME}.Report"
MODEL = PROJECT / f"{NAME}.SemanticModel"
DEFINITION = REPORT / "definition"

SCHEMA = "https://developer.microsoft.com/json-schemas/fabric"
RS = f"{SCHEMA}/item/report/definition"
TABLE = "Campaign"
NAVY = "#142C37"
MUTED = "#42606D"
TEAL = "#087E79"
PAPER = "#EEF4F5"
WHITE = "#FFFFFF"
BORDER = "#D6E3E6"


def write_json(path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def lineage(name):
    return str(uuid.uuid5(uuid.NAMESPACE_URL, f"urn:bank-campaign-conversion:{name}"))


def artifact_name(name):
    return hashlib.sha256(name.encode()).hexdigest()[:20]


def build_model():
    column_specs = [
        ("contact_type", "Contact type", "string", None),
        ("band_sort", "Band sort", "int64", None),
        ("band_label", "Contact band", "string", "Band sort"),
        ("prior_outcome", "Prior outcome", "string", None),
        ("last_contact_month", "Last contact month", "string", "Month sort"),
        ("month_sort", "Month sort", "int64", None),
        ("prior_contact_group", "Prior contact group", "string", None),
        ("eligible_records", "Record count", "int64", None),
        ("subscribed_records", "Subscription count", "int64", None),
        ("contact_attempts", "Attempt count", "int64", None),
        ("outreach_rank", "Rank value", "int64", None),
        ("segment", "Segment", "string", None),
        ("rank_scope", "Rank scope", "string", None),
    ]
    with (ROOT / "data" / "report_input.csv").open(encoding="utf-8", newline="") as stream:
        rows = []
        for row in csv.DictReader(stream):
            row["segment"] = f"{row['contact_type']} / {row['band_label']} / {row['prior_outcome']}"
            row["rank_scope"] = "Ranked" if row["outreach_rank"] else "Other"
            rows.append([row[key] or None for key, *_ in column_specs])
    if not rows:
        raise ValueError("The SQL export contains no eligible records.")

    # This follows the Power Query Enter Data pattern. Embedding the import
    # avoids machine-dependent CSV paths, gateways and credentials.
    compressor = zlib.compressobj(level=9, wbits=-15)
    payload = base64.b64encode(
        compressor.compress(json.dumps(rows, ensure_ascii=False).encode()) + compressor.flush()
    ).decode()
    text_fields = ", ".join(f'#"{name}" = nullable text' for _, name, _, _ in column_specs)
    numbers = ", ".join(
        f'{{"{name}", Int64.Type}}' for _, name, kind, _ in column_specs if kind == "int64"
    )
    source = [
        "let",
        "    // SQL report_input view. Regenerate with build_powerbi.py after refreshing the notebook.",
        f'    Packed = "{payload}",',
        "    Values = Json.Document(Binary.Decompress(Binary.FromText(Packed, BinaryEncoding.Base64), Compression.Deflate)),",
        f"    Source = Table.FromRows(Values, type table [{text_fields}]),",
        f'    Typed = Table.TransformColumnTypes(Source, {{{numbers}}}, "en-US")',
        "in",
        "    Typed",
    ]

    columns = []
    for _, name, kind, sort in column_specs:
        spec = {
            "name": name, "sourceColumn": name, "dataType": kind, "summarizeBy": "none",
            "lineageTag": lineage(f"column/{name}"),
        }
        if kind == "int64" or name == "Rank scope":
            spec["isHidden"] = True
        if sort:
            spec["sortByColumn"] = sort
        columns.append(spec)

    measure_specs = [
        ("Eligible records", "SUM('Campaign'[Record count])", "#,##0"),
        ("Subscriptions", "SUM('Campaign'[Subscription count])", "#,##0"),
        ("Recorded attempts", "SUM('Campaign'[Attempt count])", "#,##0"),
        ("Conversion", "DIVIDE([Subscriptions], [Eligible records])", "0.00%"),
        ("Attempts per subscription", "DIVIDE([Recorded attempts], [Subscriptions])", "#,##0.00"),
        ("Historical rank", "SELECTEDVALUE('Campaign'[Rank value])", "0"),
        ("Conversion card", 'IF(ISBLANK([Conversion]), UNICHAR(8203), FORMAT([Conversion], "0.00%"))', None),
        ("Effort card", 'IF(ISBLANK([Attempts per subscription]), UNICHAR(8203), FORMAT([Attempts per subscription], "#,##0.00"))', None),
    ]
    measures = []
    for name, expression, format_string in measure_specs:
        measure = {"name": name, "expression": expression, "lineageTag": lineage(f"measure/{name}")}
        if format_string:
            measure["formatString"] = format_string
        else:
            measure["isHidden"] = True
        measures.append(measure)

    write_json(MODEL / "definition.pbism", {
        "$schema": f"{SCHEMA}/item/semanticModel/definitionProperties/1.0.0/schema.json",
        "version": "1.0",
        "settings": {},
    })
    write_json(MODEL / "model.bim", {
        "name": NAME,
        "compatibilityLevel": 1600,
        "model": {
            "culture": "en-US",
            "sourceQueryCulture": "en-US",
            "defaultPowerBIDataSourceVersion": "powerBI_V3",
            "discourageImplicitMeasures": True,
            "dataAccessOptions": {"legacyRedirects": True, "returnErrorValuesAsNull": True},
            "annotations": [
                {"name": "PBI_QueryOrder", "value": '["Campaign"]'},
                {"name": "__PBI_TimeIntelligenceEnabled", "value": "0"},
            ],
            "tables": [{
                "name": TABLE,
                "description": "Additive SQLite aggregates of eligible campaign records. "
                               "One cell per channel, band, prior outcome, last month and prior-contact group.",
                "lineageTag": lineage("table/Campaign"),
                "columns": columns, "measures": measures,
                "partitions": [{
                    "name": TABLE,
                    "mode": "import",
                    "source": {"type": "m", "expression": source},
                }],
            }],
        },
    })


def literal(value):
    if isinstance(value, bool):
        encoded = str(value).lower()
    elif isinstance(value, str):
        encoded = "'" + value.replace("'", "''") + "'"
    else:
        encoded = f"{value}D"
    return {"expr": {"Literal": {"Value": encoded}}}


def color(hex_code):
    return {"solid": {"color": literal(hex_code)}}


def props(**properties):
    return [{"properties": {
        key: literal(value) if isinstance(value, (str, int, float)) else value
        for key, value in properties.items()
    }}]


def field(kind, name, source=None):
    ref = {"Source": source} if source is not None else {"Entity": TABLE}
    return {kind: {"Expression": {"SourceRef": ref}, "Property": name}}


def col(name, label=None):
    return ("Column", name, label)


def measure(name, label=None):
    return ("Measure", name, label)


def query(roles, sort=None):
    state = {}
    for role, items in roles.items():
        projections = []
        for kind, name, label in items:
            projection = {
                "field": field(kind, name),
                "queryRef": f"{TABLE}.{name}",
                "nativeQueryRef": label or name,
            }
            if label:
                projection["displayName"] = label
            projections.append(projection)
        if role == "Category" or role == "Values" and len(items) == 1 and items[0][0] == "Column":
            projections[0]["active"] = True
        state[role] = {"projections": projections}
    result = {"queryState": state}
    if sort:
        kind, name, direction = sort
        result["sortDefinition"] = {"sort": [{"field": field(kind, name), "direction": direction}]}
    return result


def chrome(title=None, subtitle=None, panel=True):
    result = {
        "background": props(show=panel, color=color(WHITE), transparency=0),
        "border": props(show=panel, color=color(BORDER), radius=7),
    }
    if title:
        result["title"] = props(show=True, text=title, fontSize=13, titleWrap=True, fontColor=color(NAVY))
    else:
        result["title"] = props(show=False)
    if subtitle:
        result["subTitle"] = props(show=True, text=subtitle, fontSize=10, fontColor=color(MUTED))
    return result


class Page:
    def __init__(self, label, height):
        self.label = label
        self.name = artifact_name(f"page/{label}")
        self.path = DEFINITION / "pages" / self.name
        self.height = height
        self.entries = {}
        self.non_filters = set()

    def add(self, key, visual_type, bounds, *, roles=None, sort=None, objects=None,
            title=None, subtitle=None, panel=True, filter_config=None):
        name = artifact_name(f"{self.label}/{key}")
        x, y, width, height = bounds
        order = 1000 * (1 + len(self.entries))
        config = {"visualType": visual_type, "visualContainerObjects": chrome(title, subtitle, panel)}
        if roles:
            config["query"] = query(roles, sort)
        if objects:
            config["objects"] = objects
        if visual_type != "slicer":
            config["drillFilterOtherVisuals"] = False
        visual = {
            "$schema": f"{RS}/visualContainer/2.7.0/schema.json",
            "name": name,
            "position": {"x": x, "y": y, "width": width, "height": height, "z": order, "tabOrder": order},
            "visual": config,
        }
        if filter_config:
            visual["filterConfig"] = filter_config
        self.entries[key] = name
        write_json(self.path / "visuals" / name / "visual.json", visual)

    def text(self, key, bounds, *paragraphs):
        content = [{"textRuns": [{"value": value, "textStyle": {
            "fontFamily": "'Segoe UI', sans-serif",
            "fontSize": f"{size}pt",
            "color": hex_code,
            **({"fontWeight": "bold"} if bold else {}),
        }}]} for value, size, hex_code, bold in paragraphs]
        self.add(key, "textbox", bounds, objects={
            "general": [{"properties": {"paragraphs": content}}],
        }, panel=False)

    def slicers(self):
        for key, property_name, left in (
            ("contact", "Contact type", 932),
            ("prior", "Prior outcome", 1178),
        ):
            self.add(key, "slicer", (left, 30, 230, 70),
                     roles={"Values": [col(property_name)]},
                     objects={"data": props(mode="Dropdown"), "header": props(show=True)})

    def card(self, key, bounds, value, label, subtitle=None):
        self.add(key, "card", bounds, roles={"Values": [measure(value)]},
                 title=label, subtitle=subtitle, objects={
                     "labels": props(color=color(TEAL), fontSize=33, labelDisplayUnits=1),
                     "categoryLabels": props(show=False),
                 })

    def bar_chart(self, key, bounds, column, label, subtitle):
        self.add(key, "columnChart", bounds, roles={
            "Category": [col(column)], "Y": [measure("Conversion")],
            "Tooltips": [measure("Eligible records"), measure("Subscriptions"), measure("Recorded attempts")],
        }, sort=("Column", column, "Ascending"), title=label, subtitle=subtitle, objects={
            "dataPoint": props(fill=color(TEAL)),
            "labels": props(show=True, color=color(NAVY), fontSize=10, labelDisplayUnits=1),
            "categoryAxis": props(showAxisTitle=False),
            "valueAxis": props(showAxisTitle=False, start=0),
        })
        self.non_filters.add(key)

    def metrics_table(self, key, bounds, columns, sort, title, subtitle=None, filter_config=None):
        self.add(key, "tableEx", bounds, roles={"Values": columns},
                 sort=sort, title=title, subtitle=subtitle, filter_config=filter_config, objects={
                     "grid": props(gridHorizontal=True, gridHorizontalColor=color(BORDER), rowPadding=4),
                     "columnHeaders": props(backColor=color(TEAL), fontColor=color(WHITE), fontSize=10),
                     "values": props(backColorPrimary=color(WHITE), backColorSecondary=color(PAPER), fontSize=10),
                     "total": props(totals=False),
                 })
        self.non_filters.add(key)

    def finish(self):
        interactions = [
            {"source": self.entries[source], "target": target, "type": "NoFilter"}
            for source in sorted(self.non_filters)
            for key, target in self.entries.items() if key != source
        ]
        write_json(self.path / "page.json", {
            "$schema": f"{RS}/page/2.0.0/schema.json",
            "name": self.name,
            "displayName": self.label,
            "displayOption": "FitToPage",
            "width": 1440,
            "height": self.height,
            "objects": {"background": props(color=color(PAPER), transparency=0)},
            "visualInteractions": interactions,
        })


def rank_filter():
    return {"filters": [{
        "name": artifact_name("ranked-only"),
        "field": field("Column", "Rank scope"),
        "type": "Categorical",
        "howCreated": "User",
        "isHiddenInViewMode": True,
        "isLockedInViewMode": True,
        "filter": {
            "Version": 2,
            "From": [{"Name": "c", "Entity": TABLE, "Type": 0}],
            "Where": [{"Condition": {"In": {
                "Expressions": [field("Column", "Rank scope", source="c")],
                "Values": [[{"Literal": {"Value": "'Ranked'"}}]],
            }}}],
        },
    }]}


def build_report():
    write_json(PROJECT / f"{NAME}.pbip", {
        "$schema": f"{SCHEMA}/pbip/pbipProperties/1.0.0/schema.json",
        "version": "1.0",
        "artifacts": [{"report": {"path": REPORT.name}}],
        "settings": {"enableAutoRecovery": True},
    })
    write_json(REPORT / "definition.pbir", {
        "$schema": f"{SCHEMA}/item/report/definitionProperties/2.0.0/schema.json",
        "version": "4.0",
        "datasetReference": {"byPath": {"path": f"../{MODEL.name}"}},
    })
    write_json(DEFINITION / "version.json", {
        "$schema": f"{RS}/versionMetadata/1.0.0/schema.json", "version": "2.0.0",
    })
    write_json(DEFINITION / "report.json", {
        "$schema": f"{RS}/report/3.0.0/schema.json",
        "themeCollection": {
            "baseTheme": {
                "name": "CY24SU10",
                "type": "SharedResources",
                "reportVersionAtImport": {"visual": "1.8.95", "report": "2.0.95", "page": "1.3.95"},
            },
        },
    })

    overview = Page("Campaign performance", 1000)
    overview.text("heading", (32, 20, 870, 82),
                  ("Bank campaign conversion", 28, NAVY, True),
                  ("Term deposits · UCI Bank Marketing · May 2008–November 2010", 13, MUTED, False))
    overview.slicers()
    for index, (key, value, label, helper) in enumerate([
        ("records", "Eligible records", "Eligible records", "Denominator for conversion"),
        ("subscriptions", "Subscriptions", "Subscribed records", "Denominator for attempts per subscription"),
        ("conversion", "Conversion card", "Conversion rate", "Subscriptions ÷ eligible records"),
        ("effort", "Effort card", "Recorded attempts per subscription", "All recorded attempts ÷ subscriptions"),
    ]):
        overview.card(key, (32 + index * 348, 115, 332, 116), value, label, helper)

    overview.bar_chart("bands", (32, 248, 540, 236), "Contact band",
                       "Conversion by recorded contact band", "Hover to see the eligible record count.")
    overview.metrics_table("band counts", (32, 493, 540, 158),
                           [col("Contact band", "Attempts"), measure("Eligible records"),
                            measure("Subscriptions"), measure("Conversion")],
                           ("Column", "Contact band", "Ascending"), "Band denominators")
    overview.add("volume", "scatterChart", (588, 248, 820, 403),
                 title="Recorded outreach volume vs. conversion",
                 subtitle="One point per channel × band × prior outcome. Bubble size represents eligible records.",
                 roles={
                     "Category": [col("Segment")],
                     "Series": [col("Contact type")],
                     "X": [measure("Recorded attempts")],
                     "Y": [measure("Conversion")],
                     "Size": [measure("Eligible records")],
                     "Tooltips": [measure("Subscriptions"), measure("Attempts per subscription")],
                 }, objects={
                     "legend": props(show=True, position="Top"),
                     "bubbles": props(bubbleSize=-14, markerRangeType="magnitude"),
                 })
    overview.non_filters.add("volume")
    overview.metrics_table("rank", (32, 668, 1376, 276), [
        measure("Historical rank", "Rank"),
        col("Contact type"), col("Contact band"), col("Prior outcome"),
        measure("Eligible records"), measure("Subscriptions"), measure("Conversion"),
        measure("Recorded attempts"), measure("Attempts per subscription", "Attempts / subscription"),
    ], ("Measure", "Historical rank", "Ascending"), "Below-overall segments ranked by outreach",
       "At least 100 eligible records per segment. The overall benchmark and historical ranks are fixed across filters.",
       rank_filter())
    overview.text("footer", (32, 951, 1376, 32),
                  ("Campaign records are the reporting unit. Contact type describes the last contact. The ranked table scrolls.", 11, MUTED, False))
    overview.finish()

    timing = Page("Timing and contact history", 820)
    timing.text("heading", (32, 20, 870, 82),
                ("Last-contact month and prior history", 26, NAVY, True),
                ("Historical conversion by calendar month, pooled across the release", 13, MUTED, False))
    timing.slicers()
    timing.bar_chart("months", (32, 118, 1376, 312), "Last contact month",
                     "Conversion by last-contact month",
                     "Month of year pooled across the file. Hover for eligible records and subscriptions.")
    timing.metrics_table("month support", (32, 447, 672, 318), [
        col("Last contact month", "Month"), measure("Eligible records"), measure("Subscriptions"),
        measure("Conversion"), measure("Recorded attempts"),
    ], ("Column", "Last contact month", "Ascending"), "Month denominators")
    timing.metrics_table("prior groups", (720, 447, 688, 318), [
        col("Prior contact group"), measure("Eligible records"), measure("Subscriptions"),
        measure("Conversion"), measure("Attempts per subscription", "Attempts / subscription"),
    ], ("Column", "Prior contact group", "Ascending"), "Prior-contact history",
       "Never previously contacted is derived from pdays = −1.")
    timing.text("footer", (32, 773, 1376, 32),
                ("The data pool different campaigns and customer mixes. Month comparisons are descriptive.", 11, MUTED, False))
    timing.finish()
    write_json(DEFINITION / "pages" / "pages.json", {
        "$schema": f"{RS}/pagesMetadata/1.0.0/schema.json",
        "pageOrder": [overview.name, timing.name],
        "activePageName": overview.name,
    })


if __name__ == "__main__":
    build_model()
    build_report()
