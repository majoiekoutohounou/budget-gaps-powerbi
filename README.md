# We spent less on salaries. Did we really save money?

**A Power BI case study in business analysis.** Real public accounts of the New York transit authority (MTA), January 2023 to November 2026, read online by the report. The conversation with the director is fictional.

![Report page: payroll is 180 million dollars under budget, but overtime is 297 million over](docs/report.jpg)

## The question

A director says: *"We are $180 million under budget on salaries this year. Good news, isn't it?"*

## The answer: not on its own

| January to November 2026 | Gap to the budget |
|---|---|
| Payroll | $180M under |
| Overtime | **$297M over (35%)** |
| **Both together** | **$117M over** |

- **The saving is paid back, and more.** At New York City Transit alone, payroll is $230M under and overtime $269M over.
- **It is not an accident.** Every year since 2023, over the same months, payroll ends under budget and overtime ends $250M to $297M over.
- **So the budget itself is the subject.** A line missed by about a third four years in a row is not a surprise, it is a wrong plan.

## The recommendation

1. **Always show payroll and overtime side by side.** Alone, each one tells the wrong story.
2. **Start with New York City Transit:** which posts are empty, and which of them create the overtime?
3. **Rebuild the overtime budget for next year** from what was really spent, or decide what will change.

These figures do not prove that empty posts cause the overtime. Bad weather and absences also play a part. That is the first thing to check with the managers.

## The automated part: the right question for each manager

A gap can be a saving, a late invoice, or work that was not done. At each refresh, the report sorts every line and prepares the question to ask:

| Kind | Rule | Question |
|---|---|---|
| Steady, over | 5 of the last 6 months the same way | Is the budget realistic, and what changes now? |
| Steady, under | same | Real saving, or work not done and posts left empty? |
| Swings | goes up and down | Which invoice is early or late, and when does it come back? |
| No budget | money spent, no plan in the file | Who approved it? |

**Was the rule worth anything?** I tested it on every six-month period since 2023. When a gap was steady, the next three months went the same way 78% of the time. When it was swinging, 59%, not far from a coin toss. The test periods overlap, so read these as orders of magnitude.

## Is the data safe?

- Actual fares and overtime for 2026 match the figures published in the MTA's finance committee reports.
- The report compares with the budget **adopted at the start of the year**, never with a version corrected later. Otherwise, gaps disappear by themselves.
- Congestion pricing has spending but no adopted budget in this file ($100M). It is shown as "No budget", not as a mistake.

## Open it

1. Download this repository and open `budget-gaps.pbip` with Power BI Desktop.
2. Click **Refresh**. If asked, choose **Anonymous** access and the **Public** privacy level.

No data is stored here: the report reads it from the source. On 24 December 2026 the figures matched a separate calculation in Python: [`results/`](results/expected_figures_2026-12-24.json), written by `tools/expected_figures.py`.

## Limits

- Operating expenses only. Revenue, debt, depreciation and work paid back by others are left out.
- The accounts show money, not results. Whether the trains ran as planned needs another source.
- The report prepares the questions. Only the managers have the answers.

Data: Metropolitan Transportation Authority, [Statement of Operations](https://data.ny.gov/Transportation/MTA-Statement-of-Operations-Beginning-2019/yg77-3tkj), data.ny.gov. Independent work, not linked to the MTA.
