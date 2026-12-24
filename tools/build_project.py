"""Write the Power BI project (PBIP) as text files: python tools/build_project.py"""
import shutil
from pathlib import Path

import pbip
from pbip import C, S, column, field, guid, indent, measure, save, table, visual

pbip.NAMESPACE = NAME = "budget-gaps"
ROOT = Path(__file__).resolve().parents[1]
MODEL, REPORT = ROOT / f"{NAME}.SemanticModel", ROOT / f"{NAME}.Report"

# ---------------------------------------------------------------- Power Query
DATA = '''
let
    Raw = Csv.Document(
        Web.Contents("https://data.ny.gov", [
            RelativePath = "resource/yg77-3tkj.csv",
            Query = [
                #"$select" = "month,scenario,agency,general_ledger,amount",
                #"$where" = "fiscal_year >= " & FirstYear & " AND financial_plan_year = fiscal_year AND expense_type = 'NREIMB' AND type = 'Total Expenses Before Non-Cash Liability Adjs.' AND (scenario = 'Actual' OR scenario = 'Adopted Budget')",
                #"$order" = "month,agency,general_ledger,scenario",
                #"$limit" = "200000"]]),
        [Delimiter = ",", Encoding = 65001, QuoteStyle = QuoteStyle.Csv]),
    Named = Table.PromoteHeaders(Raw, [PromoteAllScalars = true]),
    Rows = List.Transform(Table.ToRecords(Named), (r) =>
        let
            Value = Number.FromText(r[amount], "en-US"),
            Real = r[scenario] = "Actual"
        in
            [month_start = #date(Number.FromText(Text.Start(r[month], 4)), Number.FromText(Text.Middle(r[month], 5, 2)), 1),
             agency = r[agency], item = r[general_ledger],
             budget = if Real then 0 else Value, actual = if Real then Value else 0,
             n_budget = if Real then 0 else 1, n_actual = if Real then 1 else 0]),
    Typed = Table.FromRecords(Rows, type table [month_start = date, agency = text, item = text, budget = number, actual = number, n_budget = Int64.Type, n_actual = Int64.Type]),
    Summed = Table.Group(Typed, {"month_start", "agency", "item"}, {
        {"budget", each List.Sum([budget]), type number}, {"actual", each List.Sum([actual]), type number},
        {"n_budget", each List.Sum([n_budget]), Int64.Type}, {"n_actual", each List.Sum([n_actual]), Int64.Type}}),
    Gap = Table.AddColumn(Summed, "gap", each [budget] - [actual], type number),
    Key = Table.AddColumn(Gap, "line", each [agency] & " | " & [item], type text)
in
    Table.Buffer(Key)
'''
MONTHS = '''
let
    Grouped = Table.Group(Data, {"month_start"}, {{"rows_budget", each List.Sum([n_budget]), Int64.Type}, {"rows_actual", each List.Sum([n_actual]), Int64.Type}}),
    Last = List.Max(Grouped[month_start]),
    Year = Table.AddColumn(Grouped, "Year", each Text.From(Date.Year([month_start])), type text),
    Same = Table.AddColumn(Year, "same_months", each Date.Month([month_start]) <= Date.Month(Last), type logical),
    Now = Table.AddColumn(Same, "this_year", each Date.Year([month_start]) = Date.Year(Last), type logical),
    Recent = Table.AddColumn(Now, "recent", each [month_start] > Date.AddMonths(Last, -24), type logical),
    Status = Table.AddColumn(Recent, "status", each if [rows_budget] = 0 or [rows_actual] = 0 then "Budget or actual missing" else "OK", type text),
    Sort = Table.AddColumn(Status, "month_sort", each Date.Year([month_start]) * 100 + Date.Month([month_start]), Int64.Type),
    Name = Table.AddColumn(Sort, "Month", each Date.ToText([month_start], [Format = "MMM yyyy", Culture = "en-US"]), type text)
in
    Name
'''
TESTS = '''
let
    Accounting = {"Functional Allocations", "Other Exp Adj-Top Level", "Other Exp Adjustments", "Reimbursable Overhead"},
    AllMonths = List.Buffer(List.Sort(List.Distinct(Data[month_start]))),
    N = List.Count(AllMonths),
    Kind = (gaps as list, budgets as list) as text =>
        let
            Total = List.Sum(gaps),
            Alike = List.Count(List.Select(gaps, (v) => Number.Sign(v) = Number.Sign(Total)))
        in
            if List.MatchesAll(budgets, (b) => b = 0) then "No budget"
            else if Number.Abs(Total) < 1000000 then "Small"
            else if Alike >= 5 then "Steady" else "Swings",
    PerLine = Table.Group(Table.SelectRows(Data, each not List.Contains(Accounting, [item])), {"line"}, {{"w", (t) =>
        let
            Records = List.Buffer(Table.ToRecords(t)),
            Full = List.Buffer(List.Transform(AllMonths, (m) =>
                let
                    Hit = List.Select(Records, (r) => r[month_start] = m)
                in
                    if List.IsEmpty(Hit) then [gap = 0, budget = 0] else [gap = Hit{0}[gap], budget = Hit{0}[budget]])),
            Gaps = List.Buffer(List.Transform(Full, (r) => r[gap])),
            Budgets = List.Buffer(List.Transform(Full, (r) => r[budget]))
        in
            List.Transform({5 .. N - 1}, (i) =>
                let
                    Six = List.Range(Gaps, i - 5, 6),
                    Total = List.Sum(Six),
                    Next = if i + 3 < N then List.Sum(List.Range(Gaps, i + 1, 3)) else null
                in
                    [line = Records{0}[line], agency = Records{0}[agency], item = Records{0}[item], month_end = AllMonths{i}, last = i = N - 1,
                     kind = Kind(Six, List.Range(Budgets, i - 5, 6)), six_months = Total,
                     held = if Next = null then null else if Number.Sign(Next) = Number.Sign(Total) then 1 else 0]), type list}}),
    Result = Table.FromRecords(List.Combine(PerLine[w]), type table [line = text, agency = text, item = text, month_end = date, last = logical, kind = text, six_months = number, held = Int64.Type])
in
    Table.Buffer(Result)
'''
LINES = '''
let
    Names = [NYCT = "New York City Transit", LIRR = "Long Island Rail Road", MNR = "Metro-North Railroad", MTABC = "MTA Bus", MTAHQ = "MTA Headquarters", BT = "Bridges and Tunnels",
             SIR = "Staten Island Railway", CBDTP = "Congestion pricing", CD = "Construction", GCMCOC = "Grand Central Madison", FMTAC = "MTA insurance company"],
    All = Table.Distinct(Table.SelectColumns(Data, {"line", "agency", "item"}), {"line"}),
    Live = Table.SelectColumns(Table.SelectRows(Tests, each [last]), {"line", "kind", "six_months"}),
    Joined = Table.ExpandTableColumn(Table.NestedJoin(All, {"line"}, Live, {"line"}, "k", JoinKind.LeftOuter), "k", {"kind", "six_months"}),
    Kind = Table.TransformColumns(Joined, {{"kind", each if _ = null then "Accounting entry" else _, type text}}),
    Ask = Table.AddColumn(Kind, "question", each
        if [kind] = "Steady" and [six_months] < 0 then "Over budget month after month. Is the budget realistic, and what changes now?"
        else if [kind] = "Steady" then "Under budget month after month. Real saving, or work not done and posts left empty?"
        else if [kind] = "Swings" then "Goes up and down. Which invoice is early or late, and when does it come back?"
        else if [kind] = "No budget" then "Money spent with no budget in the file. Who approved it, and where is the plan?"
        else null, type text),
    Named = Table.AddColumn(Ask, "Agency", each Record.FieldOrDefault(Names, [agency], [agency]), type text),
    Result = Table.RenameColumns(Table.SelectColumns(Named, {"line", "Agency", "item", "kind", "question"}), {{"item", "Item"}, {"kind", "Kind"}, {"question", "Question to ask"}})
in
    Result
'''
GAPS = '''
let
    Kept = Table.SelectColumns(Data, {"month_start", "line", "budget", "actual", "gap"}),
    Result = Table.TransformColumns(Kept, {{"budget", each _ / 1000000, type number}, {"actual", each _ / 1000000, type number}, {"gap", each _ / 1000000, type number}})
in
    Result
'''

# ------------------------------------------------------------------------ DAX
NOW = "KEEPFILTERS(Months[this_year] = TRUE())"
SAME = "KEEPFILTERS(Months[same_months] = TRUE())"
RECENT = "KEEPFILTERS(Months[recent] = TRUE())"
USD = r'\$#,0\M;-\$#,0\M;\$0'  # the Gaps table is in millions of dollars
GAPF = r'+\$#,0\M;-\$#,0\M;\$0'
PAY, OT = 'KEEPFILTERS(Lines[Item] = "Payroll")', 'KEEPFILTERS(Lines[Item] = "Overtime")'
MEASURES = [  # name, DAX, format, description
    ("Budget this year", f"CALCULATE(SUM(Gaps[budget]), {NOW})", USD, "Adopted budget, same months as the actual figures."),
    ("Spent this year", f"CALCULATE(SUM(Gaps[actual]), {NOW})", USD, ""),
    ("Gap this year", f"CALCULATE(SUM(Gaps[gap]), {NOW})", GAPF, "Budget minus actual. Plus: under budget. Minus: over budget."),
    ("Payroll gap", f"CALCULATE([Gap this year], {PAY})", GAPF, ""),
    ("Overtime gap", f"CALCULATE([Gap this year], {OT})", GAPF, ""),
    ("Payroll and overtime together", "[Payroll gap] + [Overtime gap]", GAPF, ""),
    ("Overtime over budget by", f"-DIVIDE([Overtime gap], CALCULATE([Budget this year], {OT}))", "0%", ""),
    ("Key message", '''"Payroll is $" & FORMAT([Payroll gap], "0", "en-US") & "M under budget, but overtime is $" & FORMAT(-[Overtime gap], "0", "en-US") & "M over. Together: $" & FORMAT(-[Payroll and overtime together], "0", "en-US") & "M too much."''', "", ""),
    ("Payroll", f"CALCULATE(SUM(Gaps[gap]), {PAY}, {RECENT})", GAPF, "By month, last 24 months."),
    ("Overtime", f"CALCULATE(SUM(Gaps[gap]), {OT}, {RECENT})", GAPF, "By month, last 24 months."),
    ("Payroll, same months", f"CALCULATE(SUM(Gaps[gap]), {PAY}, {SAME})", GAPF, "Same months of each year, to compare fairly."),
    ("Overtime, same months", f"CALCULATE(SUM(Gaps[gap]), {OT}, {SAME})", GAPF, "Same months of each year, to compare fairly."),
    ("Gap to explain", '''IF(NOT ISBLANK(SELECTEDVALUE(Lines[Question to ask])), [Gap this year])''', GAPF, "Lines with a question only."),
    ("Size of the gap", "ABS([Gap to explain])", USD, "To rank the lines."),
    ("Steady lines", 'CALCULATE(COUNTROWS(Lines), Lines[Kind] = "Steady")', "#,0", "The last 6 months point the same way at least 5 times."),
    ("Swinging lines", 'CALCULATE(COUNTROWS(Lines), Lines[Kind] = "Swings")', "#,0", ""),
    ("Steady gaps that went on", 'CALCULATE(AVERAGE(Tests[held]), Tests[kind] = "Steady")', "0%", "Share of cases when the next 3 months went the same way."),
    ("Swinging gaps that went on", 'CALCULATE(AVERAGE(Tests[held]), Tests[kind] = "Swings")', "0%", "Close to a coin toss, 50%."),
    ("Budget figures", "SUM(Months[rows_budget])", "#,0", ""),
    ("Actual figures", "SUM(Months[rows_actual])", "#,0", ""),
    ("First month", "MIN(Months[month_start])", "mm/yyyy", ""),
    ("Last month", "MAX(Months[month_start])", "mm/yyyy", ""),
    ("Lines in this group", "COUNTROWS(Lines)", "#,0", ""),
    ("Data status", '''COUNTROWS(ALL(Months)) & " months read, up to " & FORMAT(CALCULATE(MAX(Months[month_start]), REMOVEFILTERS(Months)), "mmmm yyyy", "en-US") & ". Months with a missing side: " & (CALCULATE(COUNTROWS(Months), REMOVEFILTERS(Months), Months[status] <> "OK") + 0) & "."''', "", ""),
]
M = lambda n: field("Gaps", n, True)


def build_model():
    d = MODEL / "definition"
    save(MODEL / "definition.pbism", {"$schema": S + "item/semanticModel/definitionProperties/1.0.0/schema.json", "version": "4.2", "settings": {}})
    save(d / "database.tmdl", "database\n\tcompatibilityLevel: 1600")
    save(d / "model.tmdl", """model Model
	culture: en-US
	defaultPowerBIDataSourceVersion: powerBI_V3
	sourceQueryCulture: en-US
	dataAccessOptions
		legacyRedirects
		returnErrorValuesAsNull

	annotation __PBI_TimeIntelligenceEnabled = 0

	annotation PBI_QueryOrder = ["FirstYear","Data","Months","Tests","Lines","Gaps"]

ref table Months
ref table Lines
ref table Tests
ref table Gaps
""")
    save(d / "expressions.tmdl", f"""expression FirstYear = "2023" meta [IsParameterQuery=true, Type="Text", IsParameterQueryRequired=true]
	lineageTag: {guid('e1')}

	annotation PBI_ResultType = Text

expression Data =
{indent(DATA, 2)}
	lineageTag: {guid('e2')}

	annotation PBI_ResultType = Table
""")
    save(d / "relationships.tmdl", f"relationship {guid('r1')}\n\tfromColumn: Gaps.month_start\n\ttoColumn: Months.month_start\n\n"
                                   f"relationship {guid('r2')}\n\tfromColumn: Gaps.line\n\ttoColumn: Lines.line")
    save(d / "tables" / "Months.tmdl", table("Months", MONTHS, [
        column("month_start", "date", False, ["isKey"]), column("rows_budget", "int", True), column("rows_actual", "int", True), column("Year", "text"),
        column("same_months", "bool", True), column("this_year", "bool", True), column("recent", "bool", True), column("status", "text"),
        column("month_sort", "int", True), column("Month", "text", False, ["sortByColumn: month_sort"])]))
    save(d / "tables" / "Lines.tmdl", table("Lines", LINES, [
        column("line", "text", True, ["isKey"]), *[column(c, "text") for c in ("Agency", "Item", "Kind", "Question to ask")]]))
    save(d / "tables" / "Tests.tmdl", table("Tests", TESTS, [
        column("line", "text", True), column("agency", "text", True), column("item", "text", True), column("month_end", "date", True),
        column("last", "bool", True), column("kind", "text", True), column("six_months", "num", True), column("held", "int", True)]))
    save(d / "tables" / "Gaps.tmdl", table("Gaps", GAPS, [
        column("month_start", "date", True), column("line", "text", True), *[column(c, "num", True) for c in ("budget", "actual", "gap")]],
        "\n".join(measure(*m) for m in MEASURES) + "\n"))


TITLE = (24, 4, 1200, 74)
PAGES = [
    ("saved", "Did we really save money?", [
        visual("title", "textbox", TITLE, text="We spent less on salaries. Did we really save money?", order=0, size="24pt"),
        visual("k1", "card", (24, 84, 296, 100), {"Values": [M("Payroll gap")]}, "Payroll, against the budget", order=1),
        visual("k2", "card", (336, 84, 296, 100), {"Values": [M("Overtime gap")]}, "Overtime, against the budget", order=2),
        visual("k3", "card", (648, 84, 296, 100), {"Values": [M("Payroll and overtime together")]}, "Both together", order=3),
        visual("k4", "card", (960, 84, 296, 100), {"Values": [M("Overtime over budget by")]}, "Overtime over budget by", order=4),
        visual("message", "card", (24, 194, 1232, 66), {"Values": [M("Key message")]}, "Key message (plus: under budget, minus: over budget)", order=5, card=18),
        visual("months", "clusteredColumnChart", (24, 270, 800, 220), {"Category": [C("Months", "Month")], "Y": [M("Payroll"), M("Overtime")]}, "Gap to the budget by month, last 24 months", order=6),
        visual("years", "clusteredColumnChart", (836, 270, 420, 220), {"Category": [C("Months", "Year")], "Y": [M("Payroll, same months"), M("Overtime, same months")]}, "The same story every year (same months)", order=7),
        visual("agencies", "tableEx", (24, 500, 1232, 170), {"Values": [C("Lines", "Agency"), M("Budget this year"), M("Spent this year"), M("Gap this year"), M("Payroll gap"), M("Overtime gap")]}, "By agency, this year, operating expenses", order=8, sort=M("Budget this year")),
        visual("status", "card", (24, 676, 1232, 36), {"Values": [M("Data status")]}, order=9, card=11),
    ]),
    ("ask", "Which gaps need a question?", [
        visual("title", "textbox", TITLE, text="Which gaps need a question?", order=0, size="24pt"),
        visual("k1", "card", (24, 84, 296, 100), {"Values": [M("Steady lines")]}, "Lines with a steady gap", order=1),
        visual("k2", "card", (336, 84, 296, 100), {"Values": [M("Steady gaps that went on")]}, "Steady gaps that went on", order=2),
        visual("k3", "card", (648, 84, 296, 100), {"Values": [M("Swinging lines")]}, "Lines that go up and down", order=3),
        visual("k4", "card", (960, 84, 296, 100), {"Values": [M("Swinging gaps that went on")]}, "Swinging gaps that went on", order=4),
        visual("list", "tableEx", (24, 194, 1232, 400), {"Values": [C("Lines", "Agency"), C("Lines", "Item"), M("Gap to explain"), C("Lines", "Kind"), C("Lines", "Question to ask"), M("Size of the gap")]}, "Questions for each manager, biggest gap first", order=5, sort=M("Size of the gap")),
        visual("note", "textbox", (24, 604, 1232, 104), text="Steady: at least 5 of the last 6 months point the same way. Tested on every 6-month period since 2023: did the next 3 months go the same way? A steady gap is a real subject. A swinging gap is often a matter of timing: ask, then wait a month before acting.", order=6, size="12pt"),
    ]),
    ("data", "Is the data safe?", [
        visual("title", "textbox", TITLE, text="Is the data safe?", order=0, size="24pt"),
        visual("rule", "textbox", (24, 78, 1232, 96), text="Each month needs both a budget and an actual figure. Operating expenses only: revenue, debt, depreciation and work paid back by others are left out. The budget is the one adopted at the start of the year, never the version corrected later.", order=1),
        visual("months", "tableEx", (24, 184, 600, 180), {"Values": [C("Months", "Year"), C("Months", "status"), M("First month"), M("Last month"), M("Budget figures"), M("Actual figures")]}, "Months read", order=2),
        visual("kinds", "tableEx", (656, 184, 600, 220), {"Values": [C("Lines", "Kind"), M("Lines in this group"), M("Gap this year")]}, "How the lines are sorted", order=3),
        visual("source", "textbox", (24, 430, 1232, 200), text="Congestion pricing started without a line in the adopted budget of this file, so all its spending appears as a gap. It is shown as No budget, not as a mistake. Four kinds of accounting entries have no manager to ask: they stay in the totals but not in the list. Source: Metropolitan Transportation Authority, Statement of Operations, data.ny.gov. The report reads it online.", order=4),
    ]),
]


def build_report():
    d = REPORT / "definition"
    save(REPORT / "definition.pbir", {"$schema": S + "item/report/definitionProperties/2.0.0/schema.json", "version": "4.0",
                                      "datasetReference": {"byPath": {"path": f"../{NAME}.SemanticModel"}}})
    save(d / "version.json", {"$schema": S + "item/report/definition/versionMetadata/1.0.0/schema.json", "version": "2.0.0"})
    save(d / "report.json", {"$schema": S + "item/report/definition/report/2.0.0/schema.json", "themeCollection": {}})
    save(d / "pages" / "pages.json", {"$schema": S + "item/report/definition/pagesMetadata/1.0.0/schema.json",
                                      "pageOrder": [p[0] for p in PAGES], "activePageName": PAGES[0][0]})
    for name, title, visuals in PAGES:
        save(d / "pages" / name / "page.json", {"$schema": S + "item/report/definition/page/2.0.0/schema.json", "name": name,
                                                "displayName": title, "displayOption": "FitToPage", "height": 720, "width": 1280})
        for vname, v in visuals:
            save(d / "pages" / name / "visuals" / vname / "visual.json", v)


if __name__ == "__main__":
    for old in (MODEL, REPORT):
        shutil.rmtree(old, ignore_errors=True)
    build_model()
    build_report()
    for folder, kind in ((MODEL, "SemanticModel"), (REPORT, "Report")):
        save(folder / ".platform", {"$schema": S + "gitIntegration/platformProperties/2.0.0/schema.json",
                                    "metadata": {"type": kind, "displayName": NAME}, "config": {"version": "2.0", "logicalId": guid(kind)}})
    save(ROOT / f"{NAME}.pbip", {"$schema": S + "pbip/pbipProperties/1.0.0/schema.json", "version": "1.0",
                                 "artifacts": [{"report": {"path": f"{NAME}.Report"}}], "settings": {"enableAutoRecovery": True}})
    print("project written")
