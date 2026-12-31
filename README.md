# Student Tracker

Student Performance Analytics and Early Intervention System for faculty.
The objective is to help faculty review academic evidence, identify learners
who may benefit from support and document follow-up decisions. This is a
**local academic prototype** with one faculty login. Use fictional or
anonymized records on a trusted machine. It does not provide multi-user isolation.
See [the specification](PROJECT_SPEC.md) for all ten features and
[development status](DEVELOPMENT_STATUS.md) for verification results.

## First faculty sign-in

Open the Student Tracker project root in VS Code. Use the integrated
PowerShell terminal. The current workspace has the dependencies installed.
For a new checkout complete [dependency setup](#recreate-dependencies-in-a-fresh-workspace)
first. Close old Student Tracker processes before upgrading. Older versions
do not enforce the new authentication boundary.

1. Run `.\.venv\Scripts\python.exe -m backend.faculty setup` once. Enter an
   email or username, then type a unique passphrase twice. The password prompt
   stays blank as you type. Use 15–1024 characters. No preset credentials exist.
2. Start the [demo](#demonstration) or the [standard server](#start-in-vs-code).
   They share the same local faculty account but use separate academic files.
3. Open the exact URL printed by Uvicorn. Enter the case-sensitive account
   name and password and choose **Sign in**. Overview opens on success.
4. Confirm the faculty identity in the header. Choose **Log out** before
   leaving the computer. Save work first. The same-origin tabs return to sign-in.
5. To replace a forgotten password run
   `.\.venv\Scripts\python.exe -m backend.faculty reset` in a local terminal.
   Supply the existing account name and the new passphrase twice. This revokes
   all sessions, including those on other ports. It preserves academic data.

Anyone who controls the local files and terminal can reset the account or read
the SQLite files. Restrict Windows file permissions and protect the Windows
account. Do not send credentials over chat, pass them on the command line,
or use shared cloud folders for confidential records.

### How access is enforced

- `backend/security.py` checks requests before the routers. Only the login
  page, its CSS and JavaScript and the login POST are public. Academic pages,
  API calls, samples, private static assets, exports, images, health checks
  and Swagger require a session. Report files are produced in the signed-in
  browser. Downloads already saved to disk are outside the session boundary.
- `backend/faculty.py` uses `data/faculty.sqlite3` for a single Argon2id
  verifier with a random 16-byte salt, 64 MiB memory, three iterations
  and parallelism two. Five failed credentials in five minutes trigger a
  five-minute cooldown for the local account. A successful login rotates
  the browser session. Server storage contains only a SHA-256 digest of the
  32-byte random token. The cookie is HttpOnly, SameSite=Strict and Secure
  over HTTPS. Plain HTTP is limited to loopback. Sessions bind to the exact
  origin. Browsers can send cookies to other ports on the same host, so
  avoid untrusted local services on this computer.
- Sessions expire after 30 minutes without authenticated activity or eight
  hours from sign-in. To customize, set positive integer seconds in PowerShell
  before launching, for example `$env:TRACKER_IDLE_SECONDS='900'` and
  `$env:TRACKER_ABSOLUTE_SECONDS='14400'`. Expiry prompts sign-in again.
  Already rendered data can remain visible until the next server check.
- Login is a same-origin JSON POST to `/auth/login`. Keep the session cookie
  and read `/auth/session` for identity, remaining seconds and the CSRF value.
  Every private write, including POST `/auth/logout`, requires the matching
  Origin and `X-CSRF-Token`. The UI handles these automatically. There is no
  cross-origin access. Use the local Swagger interface after login.
- Responses use no-store, a same-origin content policy, frame protection
  and restricted static file paths. SQL inputs use bound values. The existing
  upload, safe text rendering and CSV protections remain in effect.

### Recovery and limits

Stop the relevant servers before restoring data. Preserve a copy of the
current files first. Use a verified SQLite backup for the matching academic
file, restore it with the server stopped, then check the dataset list and
revision history. Keep backups private and separate from source control.
Do not restore old session files to recover a password. Use the local reset
command. Protect exported files, backups and any sync history separately.
SQLite files are not encrypted by this app. There is no MFA, per-user
authorization or security audit service. Confidential or public use requires
additional security, privacy, network and operational review.

## Demonstration

In a fresh checkout, follow [dependency setup](#recreate-dependencies-in-a-fresh-workspace)
first. Set up the faculty account above, then start the fictional demo in PowerShell.

```powershell
.\.venv\Scripts\python.exe demo.py
```

Open the loopback URL printed by Uvicorn. This launcher assigns the existing
backend database setting to `data/demonstration.sqlite3` in this process only.
It seeds an empty demo in one transaction and preserves subsequent changes.
The standard server below uses `data/tracker.sqlite3`. Do not use the standard
server for practice imports. Each server has its own port.

### Faculty walkthrough

1. **Overview** opens on Fictional seminar.csv. Select revision 1 and clear
   academic filters if necessary. Expect 60 students, 900 results, 66.71% mean
   marks, 78.07% attendance and 15 students requiring support. Review the
   Academic Insights panel below the charts.
2. **Upload Dataset** lets you preview `samples/clean.xlsx` and map its columns.
   Stop before confirmation to keep the prepared demo unchanged.
3. **Data Quality** shows the original issues in `imperfect.xlsx`. Compare the
   original with revision 1. The demo restores rows 3–5 from the paired clean
   source, excludes added copies 901–902 and retains low and missing observations.
   Return to Fictional seminar.csv for the remaining steps.
4. **Class Analytics** compares subjects. Open the subject-by-assessment Seaborn image.
5. **Student Analytics** shows the student-by-subject heatmap. Search for
   `0001` and open Learner 01 for marks, attendance and class comparisons.
6. **Attendance Analysis** shows paired observations, Pearson r and the
   correlation heatmap. Inspect the counts before interpreting the association.
7. **Risk Monitoring** shows 5 High Risk, 10 Needs Attention, 43 On Track and
   2 Insufficient Data at the demonstration thresholds. Open Learner 01 to
   inspect the fictional support plan and follow-up.
8. **Performance Trends** compares Quiz 1, Midterm and Final. Select Learner 01
   for the individual history and switch adjacent assessment pairs.
9. **Reports** supports six report types. Choose Learner 01 for Individual
   and Intervention. Use Download CSV or Print / Save as PDF.
10. **Settings** shows the separate pass, screening marks and attendance
    thresholds. Saves persist in the active database.

## Architecture and technology

The browser uses HTML, CSS, JavaScript modules and locally served Chart.js.
Uvicorn hosts FastAPI REST routes and the static interface on one origin.
Pydantic validates requests. The intake service parses CSV and OpenPyXL workbooks.
SQLite repositories store original files, reviewed revisions, thresholds and
interventions. Filtered SQL reads feed Pandas and NumPy analytics, screening,
trends and deterministic insights. Seaborn renders PNGs through Matplotlib Agg.
The browser produces CSV and printable reports from the displayed evidence.

## Local delivery and source control

Keep database files, local credentials, uploads, generated exports, screenshots,
browser profiles and dependency folders outside source control. The included
four sample files are fictional. Never overwrite them with private records.
Review the staged filenames and content before committing. Ignore rules do
not remove previously tracked files. No public deployment is required.

## Start in VS Code

Open the Student Tracker folder and select .venv\Scripts\python.exe as the Python interpreter.
Run this command in the PowerShell terminal from the project root.

```powershell
Get-Location
Get-Content PROJECT_SPEC.md -First 1
.\.venv\Scripts\python.exe -m uvicorn backend.main:app --host 127.0.0.1 --port 0 --no-access-log --no-proxy-headers
```

Confirm the folder is Student Tracker and the first heading is Student Tracker
before starting Uvicorn. Port 0 asks Windows for an available port. Open the
actual HTTP address printed after **Uvicorn running on**. Leave that terminal
open. Use the same host and port for every path below. Expand **Connection
check** below the dashboard to retest.
The page requests GET /api/health and checks that the local Chart.js library loaded.
The API reads an application identifier from SQLite and returns HTTP 503 if unavailable.
Press Ctrl+C in the terminal to stop the server.

### If the website does not open

Use the latest terminal URL. An old bookmark may point to a stopped process
or an earlier backend. Port 8000 may already be occupied. Leave unrelated
services running. Open the app through Uvicorn instead of opening index.html
directly or using Live Server. After sign-in at the current server address, check
`/api/health` for a connected database and `/openapi.json` for the Student Tracker
title and `/analytics/insights` route. Reload with Ctrl+F5 if assets look stale.
Only use this application on a trusted local computer.

## Phase 11 academic insights and reports

Use a fresh server and open **Overview**, **Class Analytics**, **Attendance**,
**Performance Trends** or a student profile to see Academic Insights.
`GET /api/datasets/{dataset_id}/analytics/insights?version_id=1` accepts the
same scope as trends, including optional `student_id`. Use the saved version ID.
The response includes summary statistics, screening distribution, thresholds,
sources and findings with evidence and suggestions. All calculations run locally.

Subject rankings use valid normalized means and include ties. A single scored
subject or identical means cannot establish a strongest and weakest subject.
Changes show the latest example of each direction and its frequency among
comparable pairs. Pearson r uses complete pairs. A small sample can be misleading.
Screening counts unique students and lists up to three flagged examples.
Use Risk Monitoring for the full list. These descriptions cannot establish
causes or predict failure. Faculty choose whether to intervene.

Open **Reports** at `/#reports`, set the filters and select a report.
Individual and intervention reports require a student. Intervention records
span the student's history in this dataset. Filters limit the supporting
academic evidence. Data quality covers the complete original upload and is
available before the first revision. Its warnings and errors are source checks.

- **Download CSV** saves the displayed sections, including supporting chart
  values and evidence, as UTF-8 text. Sections have different column layouts.
  Fields are quoted and formula-like text is prefixed with an apostrophe.
  In spreadsheet software import identifiers as text to retain leading zeros.
- **Print / Save as PDF** opens the browser print dialog. Choose Save as PDF
  and landscape orientation. Scrollable tables expand for printing.
  Class, subject and risk reports include the first Seaborn tile and its
  numerical table when available. The caption states both page totals.
  Use the analytics pages for other tiles. Main report tables cover the
  entire selected scope. CSV carries values rather than image files.
- Exports reflect the report already on screen. Reload after edits in another
  tab. Protect downloaded files as student records, especially intervention notes.

## Phase 10 performance trends

Start a fresh server for the new route. Open **Performance Trends** at
`/#trends` and select a cleaned revision. Use the shared subject filter for
a subject series or choose a student for an individual series. Select an
adjacent pair to compare results. **Show all assessments** clears only the
assessment filter. Chart legends toggle series and tooltips show valid counts.

`GET /api/datasets/{dataset_id}/analytics/trends?version_id=1` returns the
grouped history in one request. Substitute the saved version ID. Optional
`department_id`, `class_id`, `section_id`, `subject_id` and `student_id`
restrict the records. Adding `period_id` returns a single snapshot with
no previous comparison. Use the numeric IDs from the workspace and student APIs.

- Periods follow saved position (first appearance on import). Arrange new
  files chronologically. A period present elsewhere in the revision stays
  visible as a gap when a filter removes its results. Periods missing from
  the entire revision cannot be inferred.
- Each scored result contributes equally to mean marks as 100 × marks / maximum.
  Attendance averages recorded percentages independently. Passing academic
  results are scores at or above the dataset pass threshold (40% demonstration
  default), divided by valid scores for the rate. Students are counted once
  per period. The participants and subject mix may change.
- Changes subtract the previous percentage from the current one in percentage
  points (pp), using six-decimal measurements. Positive, negative and zero
  marks changes mean improving, declining and unchanged respectively. Either
  missing mean gives insufficient history. No comparison skips over a gap.
  Zero is valid. Null and dashes indicate unavailable evidence. Direction
  describes the observed averages and makes no claim of statistical significance.

## Phase 10 heatmaps

Choose a dataset and approved revision, then select any academic filters. Open a
heatmap cell by clicking it or focusing it with the keyboard. The detail line
identifies both axes, the underlying value or reason for missing evidence, and
the valid count. **Show Seaborn image** renders a PNG on demand using Matplotlib
Agg. **Download this page** saves just the visible tile. The interactive grid
and PNG share a single backend calculation. Chart.js views remain available.

| Location | API kind | Evidence in each cell |
| --- | --- | --- |
| Student Analytics directory | student-subject | Mean of valid normalized marks for that student and subject across selected assessments |
| Class Analytics | subject-period | Mean of valid normalized marks for a subject in the indicated assessment |
| Attendance Analysis | correlation | Pearson coefficient for measured marks and attendance percentages using complete pairs |

Score scales run from 0 to 100%. Each valid result has equal weight after dividing
marks by the maximum and multiplying by 100. Zero counts as evidence. Gray cells
with a dash mean missing or undefined. Correlations range from −1 to +1. The diagonal
uses each variable's own valid observations. Constant values or fewer than two
complete observations give an undefined coefficient. An entirely absent variable
is omitted. With one available variable, no cross-variable comparison is possible.
Identifiers and maximum marks are not independent academic measurements.

GET /api/datasets/{dataset_id}/heatmaps/{kind} returns JSON. Append /image before
the query string to retrieve image/png. Both require version_id and accept
department_id, class_id, section_id, subject_id, period_id, row_page and column_page.
Pages start at one and contain at most 15 rows and six columns for legibility.
PNG labels can be shortened. The interactive grid retains full labels. The PNG
contains student identifiers and names for student views, so use only fictional or
anonymized records. Rendering uses an in-memory buffer with no server image archive.

Example using illustrative IDs

```text
GET /api/datasets/1/heatmaps/subject-period/image?version_id=1&section_id=1
```

The approved addition uses Seaborn 0.13.2 and Matplotlib 3.11.2 in .venv.
Local verification images are generated from fictional data and excluded from source control.
The first image request may take longer while Matplotlib initializes its font cache.
Report heatmaps are described in the Phase 11 section above.

## Phase 9 integration and reliability

Use the current server process for both the frontend and API. A server started
before Phase 9 will lack the new workspace endpoint. When starting a fresh instance,
choose a free localhost port and use that port in the example links below.

GET /api/datasets/{dataset_id}/workspace returns compact revision choices and
department, class, section, subject and period options from one cleaned revision.
The optional version_id selects a revision by database ID. Omitting it chooses the
latest revision. An unrelated revision returns 404. A dataset without a cleaned
revision returns empty options so the interface can direct faculty to Data Quality.
Full review decisions are still available through the existing clean-versions API.

- Dataset changes reset the revision and academic filters. Revision changes clear
  the academic filters. Department and class changes clear dependent selections.
  Only IDs represented in the active revision are offered. Repeated names include
  context to help distinguish them. An empty intersection offers a filter reset.
- Dashboard, class, attendance, student, screening, trend and academic report views
  share the selection. Choosing an approved revision in Data Quality changes the
  active revision. Starting from originals is a review action only. Original quality
  checks cover the whole source file. Intervention history and threshold settings
  remain dataset-wide. Report previews label these exceptions.
- Passing results means passing scored academic observations divided by all valid
  marks. A student with several assessments can contribute multiple results. Student
  counts and screening counts use distinct student IDs. Missing evidence stays missing.
- Navigation cancels older reads. Searches wait 200 ms after typing, and older
  responses cannot replace current results. Requests in flight share identical
  reads within a view. If a save cannot be confirmed, reload the saved list before
  attempting another submission. Retry a failed read using the page's retry control.
- Academic filters are applied in SQLite before Pandas builds its working table.
  Upload and review still operate on a complete file. The current browser loads
  the complete student and screening lists. Trend charts use grouped reads.

## Phase 8 faculty workspace

Use the sidebar or the navigation button in the header. The sidebar collapses to icons
on desktop and opens as a drawer on smaller screens. The home page shows upload
instructions until a dataset exists. To explore with fictional data, download a sample,
upload it, review it and approve a revision. These manual imports persist locally.

| Page | Path | Available controls |
| --- | --- | --- |
| Overview | /#overview | Class KPIs, subject and screening charts, support list, attendance and trends |
| Upload Dataset | /upload | File selection, drag and drop, preview, mapping and import |
| Data Quality | /upload#quality | Review, correction, comparison, approval and cleaned CSV |
| Class Analytics | /#class | Class statistics, distributions and subject comparison |
| Student Analytics | /#students | Search by name or identifier, then open a profile and compare academic history |
| Attendance Analysis | /#attendance | Pearson correlation, scatter plot, distribution and counts |
| Risk Monitoring | /#risk | Search, category filter, screening reasons and student intervention forms |
| Performance Trends | /#trends | Ordered class and individual means with evidence counts |
| Reports | /#reports | Six reports with CSV and browser Print / Save as PDF |
| Settings | /#settings | Save pass, screening marks and screening attendance thresholds separately |

The dataset and academic filters persist for this browser tab. The newest saved revision
is initially selected. Expand **Academic filters** on phones. The settings page applies
to an entire dataset. Original quality summaries and intervention histories have their
own scopes as indicated on the page. Save forms and review decisions before navigating.
Only explicit form submissions change the database.

Cleaned CSV export is also available from Data Quality.

The shared shell, workspace styles and UI helpers are in frontend/shell.js,
workspace.css and ui.js. app.js manages routes and filters. api.js scopes requests.
charts.js, analysis-pages.js, support.js and reports.js render the page content.
intake-page.js connects existing upload and review logic to the same navigation.

## Phase 7 academic screening and faculty interventions

Use Swagger UI at `/docs` on the local server. Upload and approve
a cleaned revision first. Example IDs below are illustrative. Use the numeric student_id
from the screening result, distinct from the student's external identifier.

All paths in the table follow /api/datasets/{dataset_id}.

| Method | Path | Purpose |
| --- | --- | --- |
| GET | /risk?version_id=1 | Distribution, unique student counts, evidence, reasons and suggestions |
| GET | /risk/students/{student_id}?version_id=1 | One student's screening in the same academic scope |
| GET | /thresholds | Previously configured percentages only |
| PUT | /thresholds/risk_marks | Set the inclusive marks threshold |
| PUT | /thresholds/risk_attendance | Set the inclusive attendance threshold |
| POST | /students/{student_id}/interventions | Record a faculty decision, returning HTTP 201 |
| GET | /students/{student_id}/interventions | List that student's records, newest first |
| PATCH | /students/{student_id}/interventions/{intervention_id} | Update status or follow-up date, or both |

Both screening endpoints require the cleaned version ID and accept department_id,
class_id, section_id, subject_id and period_id together. The list also accepts q
for a literal case-insensitive name or identifier search and category for an exact
category label. For example, use /api/datasets/1/risk?version_id=1&q=Alex&category=High%20Risk.
The distribution and total_students reflect the full academic selection before search
and category filtering. matched_students counts the displayed list. requiring_support
counts High Risk plus Needs Attention. Insufficient Data is counted separately.

### Reading a screening

Every GET reads the current thresholds and reviewed results together. Each student
appears once, including those whose selected records have no usable scores.
observations counts selected rows. Normalize each mark as 100 × marks / maximum,
then average the valid percentages using valid_marks as the denominator. Independently
average recorded attendance percentages using valid_attendance. Each recorded value
has equal weight, including repeated attendance and genuine zeros. Missing values
contribute no weight. The two metrics need not come from the same rows. Means are
rounded to 12 decimal places before applying inclusive thresholds.

The demonstration defaults are 50% marks and 75% attendance. Each response names the
source of each threshold. Use the existing PUT route with a numeric body such as
`{"percentage":60}` to override either threshold for the entire dataset, including
earlier revisions. The separate pass setting affects performance summaries only.

| Evidence | Category | Example marks / attendance |
| --- | --- | --- |
| Either average unavailable | Insufficient Data | missing / 0% |
| Both below their limits | High Risk | 40% / 40% |
| Exactly one below its limit | Needs Attention | 60% / 74% |
| Both at or above their limits | On Track | 50% / 75% |

Reasons compare each available mean with its configured limit. Suggestions follow
the observed conditions. Missing evidence takes priority. Screening neither predicts
failure nor identifies causes. Only faculty decide whether to create a record.

### Record a decision

Example POST body

```json
{
  "notes": "Reviewed the latest assessment together.",
  "recommended_action": "Offer a guided practice session.",
  "follow_up": "2028-02-29",
  "status": "open"
}
```

Notes and action each accept 1–4,000 characters after trimming. Provide a valid
YYYY-MM-DD date. Status defaults to open. Other values are in_progress and closed.
Example PATCH body: `{"status":"in_progress","follow_up":"2028-03-05"}`.
Omit unchanged fields. Empty patches, nulls and invalid values return 422.
Missing students, versions and mismatched references return 404.

Interventions belong to one dataset student across revisions. Threshold changes and
screening never edit them. The existing notes column holds a tagged JSON object
with separate notes and recommended_action fields. Older plain text remains readable
with a null action. No schema migration is required. Updates preserve the notes and
action and change the current follow-up and status in place. History lists interventions,
without a separate audit trail of each edit. Lists are unpaginated. This local API
uses the single faculty login and has no per-record author history. Use anonymized or fictional data only.

## Phase 6 performance analytics

Start the local server, then open Swagger UI at `/docs`.
Choose a dataset using GET /api/datasets and a saved version using GET
/api/datasets/{dataset_id}/clean-versions. Originals alone cannot produce analytics.
Use the version's database id, which can differ from its revision number.

All five GET paths start with /api/datasets/{dataset_id}/analytics.

| Suffix | What it returns |
| --- | --- |
| /class | Unique students, result counts, averages, extremes, pass rate and score distribution |
| /subjects | Side-by-side subject summaries and the highest and lowest subject means |
| /attendance | Attendance distribution, complete scatter points, Pearson r and any reason for an undefined value |
| /students | Matching students in this scope. Optional q searches literal substrings in names and external identifiers, ignoring case. |
| /students/{student_id} | Profile, subject summaries, relative strengths and weaknesses, history and class comparisons. Use the numeric student_id from search. |

Example requests with illustrative IDs

```text
GET /api/datasets/1/analytics/class?version_id=1&section_id=2
GET /api/datasets/1/analytics/subjects?version_id=1
GET /api/datasets/1/analytics/attendance?version_id=1&subject_id=3
GET /api/datasets/1/analytics/students?version_id=1&q=001
GET /api/datasets/1/analytics/students/1?version_id=1
```

Every endpoint requires version_id. Optional department_id, class_id, section_id,
subject_id and period_id narrow the selection together. Without a class filter the
class summary covers the full selected scope, which can span multiple classes.
Every response echoes that scope. Missing datasets, unrelated versions and profiles
outside the scope return 404. Invalid query parameters return 422. Empty selections
return zero counts, empty lists and null statistics where there is no evidence.

### Reading the numbers

| Metric | Calculation and denominator |
| --- | --- |
| students / observations | Distinct student IDs / total cleaned rows, including rows with missing scores |
| score | 100 × marks obtained divided by that row's positive maximum. History also exposes the raw marks and maximum. |
| average_marks | Sum of normalized scores divided by valid_marks. Every scored result has equal weight, so students with more results contribute more. |
| highest_marks / lowest_marks | Largest and smallest valid normalized scores |
| average_attendance | Sum of attendance percentages divided by valid_attendance, independently of marks. Repeated attendance across subjects counts once per recorded row. |
| passed / pass_rate | Results at or above the threshold / 100 × passed divided by valid_marks. This measures passing results, not the fraction of distinct students passing. |
| Distributions | Counts of valid scores or attendance percentages in [0,20), [20,40), [40,60), [60,80), [80,100]. The final interval includes 100. |
| Subject comparison | Apply the same calculations per subject. Rank by mean score with ties. Exclude unscored subjects from ranking. With fewer than two different means, return empty rankings. |
| Pearson r | Sum of paired deviations multiplied together, divided by the square root of the product of the two sums of squared deviations. Each complete row contributes one pair. Fewer than two pairs or a constant series gives null and an explanation. |
| Profile | Summaries restrict results to one student. Strengths and weaknesses use that student's highest and lowest subject means. They are relative comparisons only. |
| Class comparison | For every history entry, average all valid results matching its class, subject and period within the filters, including the student. difference_points equals the student's percentage minus the benchmark. class_summary pools the matching rows across these groups. |

Missing values never become zero. Zero is valid evidence. Scores are rounded to 12
decimal places before comparisons to limit floating-point boundary errors. Derived
statistics and ranks use six displayed decimals. History follows saved period positions.
These are observed results only. Correlation cannot establish causation, and repeated
observations of a student need not be statistically independent.

The dataset's current **pass** threshold applies to all its revisions. If missing,
the API uses **40% for demonstration** and returns threshold_source=demonstration_default.
It writes no default to the database. Configure it through PUT
/api/datasets/{dataset_id}/thresholds/pass with e.g. `{"percentage":50}`.
Analytics read a single revision into memory per request. Search and scatter responses
are unpaginated. Screening uses separate Phase 7 endpoints.

## Upload and review

Open Upload Dataset at `/upload` on the running local server.
Use fictional or anonymized data only. Imports persist in the active server's
database. Previewing alone saves nothing.

1. Download clean.csv, clean.xlsx, imperfect.csv or imperfect.xlsx from the page or
   samples/ folder. Each contains 60 fictional students, two sections, five subjects
   and three periods. The clean files have 900 rows. The imperfect files add two rows.
2. Choose or drop one UTF-8 comma-separated CSV or single-sheet XLSX. Use one header
   row and one result per student, subject and period. Arrange periods chronologically
   by first appearance. The preview shows up to ten rows.
3. Review suggested columns before importing. A single matching header such as
   `student_name`, `class_name` or `attendance_percentage` is selected automatically.
   If two headers match one field, choose manually. You can override any suggestion.
   Map distinct columns to student ID, name and marks. For department, class, section,
   subject, period and maximum, map a column or confirm a single default by entering
   the value and choosing **Confirm mapping & import originals**. Defaults apply only
   to absent columns. Unmapped attendance remains missing. Store IDs as text.
4. Review the issues. Counts refer to flags, so one row can contribute multiple flags.
   Detected source duplicates count repeated copies. All rows with the same student ID,
   subject and period block saving until one verified result remains for that key.
   Correct a key only if it is wrong. Exclude a copy only after comparison.
5. Verify invalid numbers against the source. Marks and attendance may be cleared if
   unknown. The system never fills them automatically. A positive maximum is required.
   Outliers are warnings. Keep valid extremes. For groups of at least four eligible
   observations, NumPy computes the 1.5 IQR fences for marks as a percentage of maximum
   and for attendance, grouped by department, class, subject and period across sections.
6. Select **Check proposed changes**, compare the original mapped values with the inputs
   and select **Approve & save revision**. Switch between saved revisions to inspect
   decisions. Switching discards unsaved edits. The CSV link exports only retained
   rows. Import the ID column as text in spreadsheet software to retain leading zeros.
   Potential formula prefixes in text are escaped with an apostrophe on export.

For the fictional imperfect files, inspect data rows 3–5 for invalid values, 7 and 901
for a duplicate and 8 and 902 for a conflict. The low score in row 1 is intentional.
The page numbers data rows from 1 after the header.

## Phase 5 REST API

| Method and path | Input and behavior |
| --- | --- |
| POST /api/uploads/preview | Multipart file. Returns headers, total and preview. |
| POST /api/uploads/import | Multipart file and mapping JSON string. Creates protected original rows and source bytes, returns dataset_id. |
| GET /api/datasets/{dataset_id}/quality | Original mapped rows, counts, errors, warnings and review token |
| POST /api/datasets/{dataset_id}/review | Check proposed edits and exclusions without saving |
| POST /api/datasets/{dataset_id}/clean-versions | Repeat the decisions with the returned token and confirmed set to true. Creates one revision atomically. |
| GET /api/datasets/{dataset_id}/clean-versions/{version_id}/export | Download UTF-8 CSV for that dataset and version |

Example mapping for an alternative file layout

```json
{"columns":{"student_id":"Roll","name":"Person","marks":"Result","subject":"Topic"},
 "defaults":{"department":"Design","class":"Studio","section":"East","period":"May","maximum":"25"}}
```

Review accepts JSON such as `{"edits":{"3":{"marks":""}},"exclude":[901]}`.
Row numbers are local to the selected dataset. Cell edits are strings. Errors return
413 for size limits, 415 for unsupported extensions, 422 for malformed input and 409
for blocked decisions, repeat imports with identical bytes and mapping, or repeated
revision decisions. The token binds the source, dataset and proposed changes.

Limits include 5 MiB per file, 10,000 rows, 50 columns, 4,096 characters per cell,
5 Mi characters of decoded values and a 24 MiB expanded XLSX limit. Use plain values
instead of Excel formulas, errors or macros. Simple zero-padded Excel number formats
are supported. Leading zeros already lost in the source cannot be inferred.
Review processes the whole dataset in memory. The browser shows 25 rows at a time.
Student names are shared across revisions for an identifier. A conflicting name
must be reconciled before saving. Original files and decisions are retained locally.

## Project layout

- backend/main.py serves the page, local assets and REST health check.
- backend/routes.py defines API operations, backend/schemas.py validates requests and responses,
  and backend/services.py coordinates dataset checks and transactions.
- backend/database.py manages connections and upgrades using backend/schema.sql.
- backend/repository.py stores and retrieves dataset-specific records.
- backend/intake.py parses files, backend/quality.py checks revisions and backend/uploads.py handles import, review, persistence and export.
- backend/analytics.py loads the selected revision and computes statistics. backend/analytics_routes.py declares the analytics endpoints and Swagger models.
- backend/screening.py evaluates student evidence. backend/interventions.py validates and persists faculty decisions.
- frontend/ contains HTML, CSS and JavaScript.
- data/tracker.sqlite3 is created on first startup. Preserve this file between runs.
- demo.py starts the separate demo using data/demonstration.sqlite3.
- tests/smoke.py uses temporary databases and browser profiles in the project.

## Database design

Startup upgrades a fresh or Phase 2 database to SQLite user_version 1 in one transaction.
Repeated starts skip the migration. Future schema changes need a new migration.
The existing app_metadata table continues to identify the application.

| Tables | Purpose and relationships |
| --- | --- |
| datasets | Filename, import time, JSON column mapping and optional original file bytes |
| departments, classes, sections | Each section belongs to a class and each class to a department |
| students, subjects, periods | Dataset-specific student identifiers, subject names and ordered assessments |
| original_records | Immutable JSON rows keyed by source row number, including invalid values and duplicates |
| clean_versions | Numbered revisions with review notes and creation times |
| clean_records | Links a source row and revision to a student, section, subject and period with optional marks and maximum |
| attendance | Optional percentage for one cleaned result |
| thresholds | Configurable percentage per named criterion per dataset |
| interventions | Student notes, creation time, optional YYYY-MM-DD follow-up and open, in_progress or closed status |

Use connection(path) for a transaction or connection(path, readonly=True) for reads.
Inside the context, create_dataset returns an ID. Bind Repository(db, dataset_id)
to that ID before calling add, rows, results(version_id), set_threshold or update_follow_up.
Let exceptions leave the context to roll back all changes. Always use the shared connection
so SQLite enforces foreign keys. Composite keys require both sides of a link to share a dataset.

Each revision allows one result per student, subject and assessment period. Use distinct
periods for separate assessments and supply their chronological positions. A result needs
a section. A missing score stays NULL and a recorded score needs a positive maximum.
Attendance can be absent. Student identifiers are unique within a dataset. No automatic
identity matching occurs across files. Status changes update the intervention in place.
The home page retains a collapsible connection check.

## Phase 4 API

With the server running, open Swagger UI at `/docs`.
Expand an operation, select **Try it out**, enter the parameters and select **Execute**.
Swagger uses local browser assets. The protected JSON contract is available at /openapi.json.
Keep the server on localhost. Sign in before using the API.

GET /api/health checks the database. GET /api/datasets lists metadata without file bytes.
An empty installation returns []. Use the following paths under /api/datasets/{dataset_id}.

| Method | Suffix | Result |
| --- | --- | --- |
| GET | (none) | Dataset metadata and mapping |
| GET | /departments, /classes, /sections | Separate lists with hierarchy IDs |
| GET | /students, /students/{student_id} | Student list or individual record by database ID |
| GET | /subjects, /periods | Subject list or chronologically ordered periods |
| GET | /clean-versions | Available revisions and their database IDs |
| GET | /records | Filtered page of cleaned records |
| GET | /thresholds | Current settings |
| PUT | /thresholds/{criterion} | Save and return one setting |

For example, GET /api/datasets/1/records?version_id=1&page=1&page_size=50
requires a version belonging to dataset 1. Use the version ID rather than the revision number.
Optional department_id, class_id, section_id, student_id, subject_id and period_id
filters combine with AND. Page size defaults to 50 and permits 1 through 100.
Responses contain page, page_size, total and items ordered by record ID.
An unmatched filter returns no items. Missing datasets, students and versions return 404.
Invalid input returns 422. Database unavailability returns 503.

PUT /api/datasets/1/thresholds/pass accepts {"percentage":45} and persists the change.
Use 1 to 80 ASCII letters, digits, underscores or hyphens for the case-sensitive
criterion, starting with a letter or digit. Supply a number from 0 through 100.
The separate screening criteria are documented under Phase 7.
The example IDs refer to temporary test fixtures only.

## Verify locally

The workspace tests use Chrome and, when installed at its standard Windows
path, Edge. They use separate temporary profiles. Chrome renders the PDFs.
If Edge reports printing unavailable, the test records this limitation and
still checks print CSS and downloaded files.

```powershell
.\.venv\Scripts\python.exe -m pip check
.\.venv\Scripts\python.exe -m unittest -v tests.test_security
.\.venv\Scripts\python.exe -m unittest -v tests.test_database
.\.venv\Scripts\python.exe -m unittest -v tests.test_api
.\.venv\Scripts\python.exe -m unittest -v tests.test_uploads
.\.venv\Scripts\python.exe -m unittest -v tests.test_analytics
.\.venv\Scripts\python.exe -m unittest -v tests.test_screening
.\.venv\Scripts\python.exe -m unittest -v tests.test_workspace
.\.venv\Scripts\python.exe -m unittest -v tests.test_trends
.\.venv\Scripts\python.exe -m unittest -v tests.test_insights
.\.venv\Scripts\python.exe -m unittest -v tests.test_reliability
.\.venv\Scripts\python.exe -m unittest -v tests.test_heatmaps
.\.venv\Scripts\python.exe -m unittest -v tests.test_final_qa
.\.venv\Scripts\python.exe -m tests.smoke
```

The workspace test requires Node.js 24 and local Chrome. It runs against a disposable
SQLite database and a private headless Chrome profile at three simulated viewport sizes.
It checks dashboard values against HTTP responses, switches revisions and datasets,
delays a real search response, interrupts a read and retries, saves an intervention,
and verifies records after restarting Uvicorn. It also selects files through Chrome
for 10,000-row CSV and 900-row XLSX imports. The reliability tests cover the upper
row limit and reject 10,001 rows. Timings are local observations, not guarantees.
To refresh the fictional screenshots in verification/, set
`$env:TRACKER_SCREENSHOTS='1'` in PowerShell before running tests.test_workspace.

## Recreate dependencies in a fresh workspace

Use 64-bit Python 3.14 and Node.js 24 with npm. Skip these steps for an existing setup.
Proceed with installation only if the dry run succeeds.

```powershell
py -3.14 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --dry-run --only-binary=:all: -r requirements.txt
.\.venv\Scripts\python.exe -m pip install --only-binary=:all: -r requirements.txt
npm.cmd ci --ignore-scripts --no-audit --no-fund
```
