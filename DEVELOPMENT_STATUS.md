# Development status

## Faculty authentication and essential security

The single-faculty enhancement is implemented. Follow **First faculty sign-in**
in README.md before starting the standard server or demo. The account is
created only by the local owner. No live account or default password was created.
Eight verified pre-authentication services were stopped with approval. Older
archives and old server processes do not provide this protection.

The backend restricts requests by default to an authenticated loopback session.
Protected routes include all 35 existing API operations, both workspace pages,
sample files, CSV and PNG downloads, Swagger and its JSON contract. Access to
report data is enforced by the scoped APIs. CSV and print output remain local
to the signed-in browser. Assets for Swagger are served locally.

Account setup and reset use hidden terminal input and Argon2id. A separate
data/faculty.sqlite3 stores a verifier, login cooldown counters and hashed
session identifiers. Session expiry defaults to 30 minutes idle and eight
hours absolute. See README.md for configuration, CSRF, recovery and limits.

### Verification

- The pre-change 46-test suite and restart smoke checks passed. The final
  run passed 53 tests in 168.284 seconds, including all 46 regressions plus
  seven security tests. JavaScript syntax, pip check, the authenticated
  browser smoke test and persistence across restart passed.
- Temporary databases and generated test accounts exercised real sign-in,
  incorrect credentials, cooldown, account setup and reset, hash salting,
  session rotation, expiration and revocation, origin and CSRF checks, direct
  route denial, input validation and private file isolation.
- Chrome and Edge exercised the login UI and ten pages at 1440, 820 and
  390 px. Both tested all three heatmaps, six CSV downloads and print layouts.
  Chrome rendered six PDFs. Headless Edge PDF generation was unavailable.
  Live TLS and physical mobile devices were not tested.
- Integrity-checked pre-change backups were created under the ignored backups
  directory. Both existing academic database SHA-256 values matched after
  testing. The academic schema was unchanged. No live records were used in tests.
- No Git metadata was found in this workspace or its ancestors. The Git
  executable was unavailable. Ignore rules cover local data, credentials,
  temporary fixtures, backups, generated reports and dependency directories.
  No staging, publication or history changes occurred.
- Three ignored temporary directories remain after an early test cleanup
  failure. Two contain only disposable test databases. The third is empty.
  They are outside data/ and are never loaded by either launcher.

This remains a local academic prototype. Access to the host filesystem can
expose data or allow password reset. Public use requires further review.

## Post-implementation fixes and verification

Student profile cards now read the pass threshold and its source from the
profile context, alongside counts from its summary. CSV and XLSX previews
suggest unique matching aliases, including student_name, class_name and
attendance_percentage. Manual choices and required-field checks remain active.

All 46 tests passed in 168.781 seconds, plus the restart smoke test. Regression
checks cover profile thresholds including zero and fractional settings,
ambiguous headers, manual overrides and independent notes and action values
after retrieval and restart. Intervention logic required no change. Both
browsers checked all six CSV files and print layouts. Chrome generated six
PDFs. Headless Edge PDF generation remained unavailable.

A separate temporary import with 5,000 fictional students and 10,000 scores
verified a 75% mean, 9,000 attendance values and 500 students without screening
evidence at the same scale as the reported manual test.

Phase 1 workspace and tools verification completed. Phase 2 foundation completed.
Phase 3 SQLite database design and persistence completed. Phase 4 REST APIs completed.
Phase 5 dataset upload and preprocessing completed. Phase 6 statistical and performance
analytics backend completed. Phase 7 academic screening and faculty intervention APIs
completed. Phase 8 professional frontend and Phase 9 integration completed.
Phase 10 performance trends and the approved Seaborn heatmaps are complete.
Phase 11 implements Features 9 and 10. All ten mandatory features are implemented.

## Phase 13 local academic prototype delivery

The standard application continues to use data/tracker.sqlite3. Running demo.py
starts the same FastAPI application on loopback with data/demonstration.sqlite3.
Only an empty demo is seeded. The two source datasets contain 1,802 fictional
original rows and 1,800 reviewed results across two revisions, one per dataset.
SQLite integrity and foreign key checks passed. The standard database and
PROJECT_SPEC.md hashes matched their pre-delivery values.

### Final feature audit

All 45 tests passed across the initial run and affected reruns. The first
run passed 43 tests. Both browser scenarios completed their application
checks but Windows locked files during temporary profile cleanup. The harness
now requests graceful browser shutdown and retries transient cleanup errors.
Both affected suites passed on rerun in 215.560 seconds. JavaScript syntax
and the separate Excel, Chart.js, database and restart smoke checks passed.
The three simulated viewport widths were 1440, 820 and 390 pixels.

| Feature | Live demonstration and supporting checks |
| --- | --- |
| 1. Upload | Previewed clean.xlsx and mapping. Browser regression covers actual CSV and XLSX imports. |
| 2. Preprocessing | Opened the imperfect workbook review. Restored three known fixture fields and excluded two added copies in its saved revision. |
| 3. Dashboard | Fictional seminar shows 60 students, 900 scores, 66.71% mean marks and 811 passing results. |
| 4. Attendance | 870 observations, 78.07% mean, scatter plot and Seaborn correlation image. |
| 5. Subjects | Five dynamic subjects, comparison bars and subject-by-period image. |
| 6. Students | Student-by-subject image, search for 0001 and individual profile. |
| 7. Screening | 5 High Risk, 10 Needs Attention, 43 On Track and 2 Insufficient Data. Learner 01 has one fictional follow-up in progress. |
| 8. Trends | Class means of 62.79%, 66.48% and 70.87% across Quiz 1, Midterm and Final. Individual chart verified. |
| 9. Insights | Scoped local findings and support suggestions rendered alongside recorded evidence. |
| 10. Reports | Six CSV downloads and six Chrome PDF renders for the live demo. |

The live walkthrough covered all ten pages and captured 12 screenshots including
the individual profile and intervention detail. Local archives in verification/
separate source from generated evidence. Only the four checked fictional samples
are included as datasets in source. Git was unavailable and the workspace had no
local .git directory. Source selection and ignore rules were reviewed locally.
No remote publication or staging was performed.

At Phase 13 delivery, login was absent. Single-faculty authentication was added later. Keep the
prototype on loopback. Headless Edge does not expose PDF generation on this host.

## Phase 12 requirement audit

Final verification passed in two batches, 43 tests in 48.600 seconds and two
browser suites in 110.015 seconds. This covers the original 41 and four additions.
The separate restart smoke check exited 0. JavaScript syntax and pip check passed.
Both project database and PROJECT_SPEC.md hashes matched before and after.

Chrome and Edge opened the verified preview and tested ten pages at 1440, 820
and 390 px in headless mode. Both checked menu focus, Escape, keyboard heatmap
details, form validation, six downloaded CSV files and print CSS. Chrome rendered
six PDF documents. Edge reported printing unavailable via its headless protocol.
Interactive OS print dialogs, screen readers and physical mobile devices were
not tested. This predates the faculty login. This remains a local faculty demonstration.

The 10,000-row import through approval took 4.333 s in Chrome and 4.111 s
in Edge. A separate 100-period trend read took 0.128 s. These are local timings.

All test records were fictional. Private browser profiles and temporary SQLite
files kept imports, reviews, settings, downloads and interventions separate from
the project data. No schema or specification changes.

| Feature | Evidence checked |
| --- | --- |
| 1. Upload | File selection, drop, CSV and XLSX mapping, defaults, leading zeros, other academic structures, rejection of malformed or oversized inputs and worksheet formulas |
| 2. Quality | Missing values, duplicates, conflicts, invalid values, IQR warnings, review, approval, multiple revisions, original protection and cleaned CSV |
| 3. Dashboard | Filtered KPI values, passing-result denominator, distributions and painted Chart.js canvases compared with HTTP results |
| 4. Attendance | Complete pairs, negative and positive Pearson r, constant and insufficient evidence, scatter values and correlation heatmap |
| 5. Subjects | Dynamic subject means, ties, pass counts, filter resets and subject-by-assessment heatmap |
| 6. Students | ID and name search, delayed responses, profile history, class benchmarks and student-by-subject heatmap |
| 7. Support | All four categories, equality, missing evidence, intervention validation, follow-up, status and restart persistence |
| 8. Trends | Stored order, gaps, changes in counts, comparisons and 100 periods across 10,000 records |
| 9. Insights | Repeatable findings, threshold changes, missing evidence, subject contrasts and scoped screening |
| 10. Reports | Six CSV downloads, selected May values, original quality scope, intervention text, print styles and PDF output in Chrome |

Independent fixtures used different CSV and XLSX labels and departments.
Scores 0/20, 10/20 and 80/80 gave 0%, 50% and 100%. A fourth score was absent.
Mean marks and attendance were both 50%. Two of three scores passed. The three
complete pairs gave r = −0.5. Adjacent means rose from 25% to 100%, with two
scores then one. The two-period screening example is separate from the May
report fixture, where two students meet both risk conditions in May and one
does across all assessments.

Port 8000 was occupied outside the project virtual environment. An older
Student Tracker service lacked the insights route. The original opening
failure could not be attributed conclusively. README.md now explains how to
choose a free loopback port and confirm the running application.

Cleaned CSV protection now covers invisible formatting before formula prefixes
and full-width variants. The mobile navigation drawer transfers keyboard focus
to the active page and restores focus when closed. Report tests include literal
markup in fictional faculty text and a formula-like field.

## Phase 11 academic insights and exports

- The read-only insights endpoint aggregates one filtered revision and reuses
  screening, subject ranking, paired attendance and adjacent-period calculations.
  Findings include counts, thresholds and suggestions for faculty review.
- Class, student, subject, risk, intervention and original data quality reports
  support quoted UTF-8 CSV with formula protection and browser Print / Save as PDF.
  The selected scope, evidence and heatmap page limits travel with the report.
  Intervention notes remain dataset-wide for the student. No schema changes.
- All 41 automated tests passed in 92.778 seconds on temporary databases.
  JavaScript syntax and the separate restart smoke test passed. Chrome verified
  1440, 820 and 390 px layouts. Additional desktop checks read six downloaded
  CSV files, verified print visibility and rendered six PDFs. The preview startup
  left the project database hash unchanged.
- PDF saving uses the local browser dialog. CSV contains chart values. Report
  heatmaps include only the first tile. Reload to reflect changes in other tabs.

## Phase 10 interactive charts and performance trends

Feature 8 uses a grouped GET /api/datasets/{dataset_id}/analytics/trends read
for each class, subject or student series. The overview and Performance Trends
share the same results. A selected assessment limits the response to one point.
The history uses saved revision order and keeps gaps for missing evidence.
Comparisons show adjacent means, passing percentages, percentage-point changes
and changing denominators. Direction follows the sign of the mean marks change.
See README.md for ordering, evidence rules and scope limitations.

Verification used temporary databases and fictional imports. All 39 tests passed,
including four trend tests, plus the restart smoke check and JavaScript syntax
checks. Chrome verified rendered charts and all ten pages at 1440, 820 and 390 px.
One grouped HTTP read for 10,000 results across 100 assessments took 124 ms
locally, excluding upload and review. The local preview database hash was
unchanged after startup. No schema changes.

## Phase 10 approved visualization enhancement

- Added interactive student × subject, subject × assessment and Pearson correlation
  heatmaps alongside Chart.js. Seaborn 0.13.2 and Matplotlib 3.11.2 use Agg in
  the existing Python 3.14.6 environment. pip check passed.
- Two read-only GET operations deliver evidence matrices and downloadable PNGs
  for all three views. Both apply the selected dataset, revision and academic filters.
  The current correlation inputs are normalized marks and attendance where measured.
- All 35 automated tests passed in 88.522 seconds, plus the separate smoke checks.
  Covered unequal mark scales, missing versus zero, correlation evidence, empty and
  constant inputs, isolated revisions, large pages and decoded PNG colors. Chrome
  verified cell interaction and image rendering at 1440, 820 and 390 px. Swagger
  rendered all 33 operations. The existing Chart.js and workflow checks passed.
- Demo images in verification/ were produced from fictional data using a temporary
  database. No schema changes. The project database remained empty and its hash
  was unchanged across preview startup. No reports were added or modified.

## Phase 9 integration verification

- Reused the existing UI and API services. Added GET /api/datasets/{dataset_id}/workspace for revision-specific options and compact revision metadata. No schema or specification changes.
- Corrected stale filter state, cross-page revision selection, duplicate class reads, out-of-order search and trend responses, delayed form updates and passing-result labels.
- Chrome tested all ten pages at 1440, 820 and 390 px. The browser audit compared KPI values, subject bars, risk counts, scatter points, period means and support-list links with the API. It checked empty results, delayed responses, failed reads and retry, settings, intervention updates, six previews and restart persistence.
- All 28 previous database, API, upload, analytics and screening tests passed in 25.052 seconds. Phase 2 smoke checks and frontend JS syntax passed. Swagger rendered 31 API operations. The expanded Phase 8 browser test and two new reliability tests passed. Tests used disposable SQLite databases and fictional records.
- A 10,000-row CSV with 1,000 students, mixed maximum marks and 8,000 pairs took 4.439 seconds from browser selection to approval and 1.399 seconds for navigation through dashboard chart verification. The 900-row XLSX took 1.138 and 0.441 seconds respectively. The single filtered class read across 1,000 results measured 0.162 seconds before SQL filtering and 0.025 seconds afterward in separate local runs. These measurements vary with load.
- Verified project identity, current preview API, connected health, zero project datasets and unchanged project database file hash across preview startup.
- Phase 10 retains dedicated trend work. Phase 11 retains automatic insights and final report exports.

## Phase 8 verification

- Built ten responsive views with HTML, CSS, JavaScript and local Chart.js. Preserved the existing API, database schema, upload logic, original records and PROJECT_SPEC.md.
- Chrome tested empty and fictional data states and all ten pages at 1440×1000, 820×1100 and 390×844. The final workspace test passed in 14.970 seconds. It checks navigation, filters, chart instances and painted pixels, page overflow, student history, intervention creation and status updates, thresholds and six report previews.
- All 28 Phase 3–7 tests passed, including browser upload, correction and export. Phase 2 smoke tests and frontend JavaScript syntax checks passed. Test data stayed in temporary databases.
- Local preview verification confirmed the Student Tracker OpenAPI title, risk API, frontend entry module, upload page, connected health endpoint and empty project dataset list.
- Reports are labeled previews. Cleaned CSV remains operational. See README.md for Phase 9 integration considerations.

## Phase 7 verification

- Added five API operations for screening and interventions. Swagger rendered all 30 API operations. No schema, frontend, dependency or specification changes.
- Six screening tests passed in 3.891 seconds. Eight fictional observations produced six unique students, one High Risk, two Needs Attention, one On Track and two Insufficient Data. Equality at 50% marks and 75% attendance qualified as On Track.
- Verified filter and threshold recalculation, evidence counts, name and ID search, category filtering, dataset and version isolation, invalid dates and statuses, legacy notes and persistence across threshold changes and a server restart.
- All 22 previous unit and integration tests passed in 19.323 seconds. Phase 2 smoke checks, pip check and JavaScript syntax also passed. Temporary test servers stopped. A read-only check found zero project datasets, integrity ok and no foreign key violations.
- README.md explains thresholds, evidence denominators, faculty decisions and the tagged JSON format in the existing notes column.

## Phase 6 verification

- Added five read-only routes for class, subject, attendance, student search and profile analytics. All require one dataset and one cleaned version. README.md documents filters, denominators and the disclosed 40% demonstration threshold.
- Six analytics tests passed in 6.463 seconds. The five-row fixture produced 55% mean marks, 50% mean attendance and three complete pairs. Threshold changes, ties, constant series, empty selections, revision isolation and matched class benchmarks passed.
- All four existing sample files were imported in temporary databases. The clean CSV and XLSX each produced 900 pairs and Pearson r of 0.019989. The reviewed imperfect samples each produced 896 pairs and r of 0.030704. Independent standard-library calculations confirmed score means and correlations.
- All 16 previous database, API and upload tests passed in 16.713 seconds. Chrome verified 25 Swagger operations. The Phase 2 smoke test, pip check and JavaScript syntax check passed.
- The project database remained empty with integrity ok and no foreign key violations. Test servers stopped. No schema, original records, frontend, dependencies or project specification changes.

## Phase 5 verification

- Added /upload, four fictional downloads, column mapping, quality checks, review, versioned persistence and cleaned CSV exports. No database schema or specification changes.
- All 16 combined tests passed in 27.296 seconds. Six upload tests, six database tests and four API tests ran with temporary databases. Chrome rendered all 20 API operations in Swagger.
- The browser test exercised file selection, drop, preview, import, correction, approval, CSV retrieval and comparison of saved and original values.
- Both clean files contained 900 results and both imperfect files contained 902. After explicit test review each yielded 900 retained results. Tests preserved a valid low score, blank values, source bytes and leading zeros. Additional synthetic layouts covered alternative headers, subjects and Excel number formats.
- Verified conflict blocking, duplicate submissions, version persistence across restart, dataset isolation and rollback on forced failures during original and cleaned writes.
- JavaScript syntax, pip check and the Phase 2 smoke suite passed. The read-only project database check returned zero datasets, integrity ok and no foreign key violations. Servers stopped.
- README.md documents limits, sample usage and review decisions. Dashboard and risk calculations remain outside this phase.

## Phase 4 verification

- Added 13 dataset API operations and retained the health endpoint. Chrome rendered all 14 API operations in Swagger UI. Requests were exercised over HTTP with temporary SQLite databases.
- Four API tests passed covering metadata, collections, empty datasets, student detail, ordered periods, version selection, filtering, pagination, validation, isolation, Swagger and threshold persistence across a Uvicorn restart.
- All six Phase 3 tests, pip check and the Phase 2 browser, Excel, NumPy and restart checks passed.
- Read-only project database verification found 14 tables, zero datasets, no foreign key violations and a successful integrity and health check.
- The frontend, database schema and project specification are unchanged. Academic data is read-only through the API. Only threshold settings are writable.

## Phase 3 verification

- Inspected the existing version 0 database and preserved its sole application metadata row.
- Added 13 tables and retained app_metadata. Initialized the project database twice. Version 1 passed integrity and foreign key checks, health returned connected and the dataset count stayed zero.
- Six temporary database tests passed covering upgrade, failed migration rollback, transaction rollback, constraints, dataset isolation and persistence of versioned records, thresholds and interventions.
- pip check passed. Repeated the Phase 2 smoke test including Excel, NumPy, Chrome, Chart.js, HTTP health and a Uvicorn restart. Both server runs passed and stopped.
- No upload workflow, analytics engine or frontend changes. See README.md for schema assumptions.

## Phase 2 verification

- Confirmed empty Student tracker workspace before setup.
- Checked Python 3.14 compatibility before installation. Used cached Pandas 3.0.6 and NumPy 2.5.1 after a download timeout. pip check found no broken requirements.
- Installed FastAPI, Uvicorn, OpenPyXL and python-multipart in .venv. Recorded Python versions in requirements.txt and local Chart.js dependencies in package-lock.json.
- Initialized data/tracker.sqlite3 and verified the application identifier through the health function. Phase 2 stored only application metadata.
- Passed tests.smoke with two Uvicorn startups. Chrome fetched HTML, CSS, JavaScript and Chart.js and displayed the successful API connection. GET /api/health returned HTTP 200.
- Wrote and read an Excel workbook with Pandas and OpenPyXL and verified its mean with NumPy. A temporary SQLite record survived a server restart.
- Test servers stopped. See README.md for startup and test commands.
