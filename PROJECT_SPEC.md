# Student Tracker

## Student Performance Analytics and Early Intervention System

Teachers, faculty members and academic mentors use academic records to examine performance, identify students who may need support and plan follow-up. Scope excludes learning management, college administration, examination portals and Learning Gap Mapper.

## Mandatory features

1. **Dynamic dataset upload.** Accept CSV and Excel via drag-and-drop and file selection. Preview rows and map columns, distinguishing required and optional fields. Validate formats, missing required columns and invalid values with actionable feedback. Provide downloadable fictional samples. Persist originals and support varying subjects, departments, classes and assessment periods without hard-coded datasets.
2. **Data quality and preprocessing.** Use Pandas and NumPy to detect missing values, duplicates, type errors, invalid attendance and marks, and potential outliers using the interquartile range (IQR). Present a quality summary, original versus cleaned comparison, faculty-reviewed cleaning actions and cleaned dataset export. Preserve originals. Never automatically discard valid extremes or struggling students.
3. **Class performance dashboard.** Calculate total students, average marks, average attendance, pass percentage, highest and lowest marks, students requiring academic support, performance distribution and risk distribution from the active dataset. Provide interactive charts, relevant filters and a summary of students needing attention.
4. **Attendance and performance.** Plot paired attendance and marks on a scatter plot and calculate Pearson correlation. Show the paired observation count and explain when correlation is undefined. Avoid causal claims.
5. **Subject analysis.** Discover subjects from records and compare performance by subject with class and assessment filters. Show sample sizes and label mark scales to support fair comparisons.
6. **Individual analytics.** Search and filter students, distinguish students with matching names and show individual performance, attendance and academic history across subjects and periods.
7. **Risk and intervention.** Let faculty configure academic risk criteria, review the reasons for flags, record intervention notes and set follow-up dates. Persist settings and student-linked intervention history in SQLite across restarts. Keep decisions with faculty.
8. **Trends.** Order assessment periods chronologically and compare performance over time for selected cohorts, subjects and individuals. Identify missing periods and avoid treating missing scores as zero.
9. **Statistical insights.** Automatically generate evidence-based observations and recommendations using local statistics and transparent rules. Show supporting metrics and limitations. Use no external AI.
10. **Reports.** Generate functional class, student, subject, risk, intervention and data quality reports. Each supports CSV and printable PDF exports reflecting the selected scope and filters.

## Approved Phase 10 visualization addition

Use Seaborn with Matplotlib's non-interactive Agg backend alongside the existing
Chart.js views. Provide interactive, responsive heatmaps and PNG retrieval for
student-by-subject normalized marks, subject-by-assessment performance and Pearson
correlations of observed academic variables. Use scoped cleaned records only, label
evidence counts and scales, preserve zeros, and explain missing or insufficient
evidence. Keep all ten features and the remaining roadmap intact. Report integration
remains in Phase 11.

## Approved single-faculty authentication and security

Keep the ten existing workflows and academic schema. Require the one locally
provisioned faculty account for every private page, API, download and documentation
route. There is no public registration, student login or administrator console.
Provide responsive sign-in, visible faculty identity and logout. Keep account
creation and password reset in a local interactive terminal.

Use salted Argon2id hashes and server-side, origin-bound sessions in a separate
private SQLite database. Require expiry, revocation, HttpOnly SameSite cookies,
Secure cookies over HTTPS, loopback-only HTTP, temporary login cooldowns,
same-origin checks and CSRF tokens for writes. Keep credentials out of logs
and browser storage. Restrict static assets, validate inputs and prevent caching
of academic responses. Document recovery, test with temporary accounts and
fictional records and keep private artifacts out of version control.

This is a trusted local academic demonstration. Public deployment with
confidential records needs additional security and operational review.

## Implementation constraints

Use HTML, CSS, JavaScript and Chart.js for responsive interactive dashboards with a premium navy-blue sidebar, white workspace and blue and teal accents. Use Python, FastAPI REST endpoints, Uvicorn, Pandas, NumPy, OpenPyXL for Excel and persistent SQLite storage. Develop in VS Code with an isolated Python environment. Verify Python compatibility before installing dependencies. Exclude Streamlit, Lovable, paid services, external AI APIs and unnecessary frameworks.

Verify the Student Tracker workspace before changes. Work exclusively here. Never access, copy, modify or delete anything in Learning Gap Mapper. Preserve existing working files and databases. Never silently replace implementations. All ten features are mandatory. Do not substitute placeholders, remove features or reduce scope without explicit approval.

Maintain README.md and DEVELOPMENT_STATUS.md. Verify each phase, explain results in beginner-friendly language and wait for approval before Phase 3.
