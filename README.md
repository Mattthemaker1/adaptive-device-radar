# Adaptive Device Radar v2

Clinical discovery dashboard + daily HTML email digest for rehabilitation and assistive technology teams.

## What's included
- Five patient-relevant categories: **upper extremity and hand function**, **daily living and self-care**, **wheelchair and mobility**, **communication and access**, **pediatric and play**.
- Functional search terms (e.g. universal cuff, zipper pull, AAC, wheelchair joystick, switch-adapted toy), not merely the word 'adaptive'.
- Heuristic relevance score (0–100) and explanation for each result. **Not clinical validation**.
- "NEW" flag means *first seen by this scanner*, not newly published by the designer. The first scan is a baseline.
- Interactive HTML dashboard with search, sort, source filter, save, new-only view, CSV export.
- Daily email in HTML with clickable model/project links. Email sending requires an SMTP account.
- Scheduled GitHub Actions run and optional GitHub Pages hosted dashboard.

## Repositories and caveats
- GitHub: public recently updated repositories. A GitHub project is **not necessarily an STL or a newly published design**.
- Printables and MakerWorld: optional FetchLayer third-party API integration; requires `FETCHLAYER_API_KEY` and may incur cost. API response fields and availability may change. Check source status in each report.
- Thingiverse and NIH 3D are **not connected yet**.
- No patient data is requested or transmitted. Do not include PHI in searches or saved notes.

## Run locally
1. Extract the ZIP.
2. Run `python radar.py` in the extracted folder (Python 3.9+).
3. Open `report.html`. This is a self-contained dashboard snapshot. `dashboard.html` can load `report.json` manually.
4. Run again on later days to see which links are first seen. Keep `seen.json` between runs.

## Daily dashboard + email setup
1. Create a GitHub repository, preferably **private**, and upload the extracted files including `.github/workflows/daily.yml`.
2. In GitHub **Settings > Pages**, set **Build and deployment > Source: GitHub Actions**. Note: availability and public visibility of GitHub Pages from private repositories depends on your GitHub plan. **Pages may publish results publicly** even if repository is private. Use only public model metadata and check your organization's hosting policy.
3. Under **Settings > Secrets and variables > Actions**, add optional `FETCHLAYER_API_KEY` to enable Printables and MakerWorld.
4. For email delivery add `SMTP_HOST`, `SMTP_PORT` (optional, defaults to 587), `SMTP_USER`, `SMTP_PASSWORD`, `SMTP_FROM`, and `REPORT_TO`. The SMTP provider must allow STARTTLS with username/password. Work Microsoft 365 mail may block basic SMTP authentication; use an organization-approved relay or another approved delivery method.
5. In **Actions > Daily adaptive device scan**, select **Run workflow**. After the first successful run, check its Pages deployment URL and download the `adaptive-device-daily-report` artifact if needed.
6. Scheduled daily at **14:17 UTC** (8:17 AM CST / 9:17 AM CDT). GitHub scheduled jobs may run late or be skipped. GitHub cache history can expire or be evicted, causing a new baseline.

**Both delivery modes require you to configure hosting and email credentials.** They are not activated just by downloading the ZIP. If you do not want a publicly accessible dashboard, skip Pages deployment and use the HTML report artifact privately instead (remove the Pages steps from workflow and the `environment` field).

## Review and safety
- Clinical relevance is based on text matches and functional context, not expert review. False positives and omissions are possible.
- Inspect STL/3MF availability, license, printing parameters, structural integrity, fit, skin contact, infection control, durability and patient-specific safety before using any design.
- Image previews are not guaranteed because repositories may not return stable thumbnail URLs. Email uses formatted text cards and links.
- The scan is a lead-generation tool, not a validated clinical-device recommendation system.
