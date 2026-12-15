# Day 2 maize guide review

Run commands in the repository root. The exercise uses local keyword search for team review. The source register starts at `pending`. Only the review path searches a pending guide. Approval needs a separate team decision. The SQL exercise checks visibility of approved sources independently.

## Import and search

Use the text-readable *Guide to Maize Production in Northern Nigeria*, revised edition 2020, A.Y. Kamara, N. Kamai, L.O. Omoigui, A. Togola, F. Ekeleme and J.E. Onyibe, IITA. The [catalogue entry](https://agris.fao.org/search/en/providers/123818/records/67236f3ab605bda15e0b0d6f) lists [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The importer normalizes whitespace and splits extracted text into passages. Check the PDF for tables, headings and content that crosses page boundaries.

Use the same PDF as Emmanuel. On Windows, save it in Downloads as `GuidetoMaizeProductioninNorthernNigeria.pdf`. For a different file location, add the quoted path as an argument to `import-guide`. Use your installed Python version consistently, for example `py -3.13` or `py -3.14`. On macOS and Linux use `python3` and `npm`.

```powershell
py -3.14 day1.py setup
py -3.14 day2.py import-guide
py -3.14 day2.py search "What colour does the maize silk turn when fresh maize is ready to harvest?"
py -3.14 -m unittest discover -s backend/tests -p test_day2_maize.py -v
```

Expected first citation is Harvesting, printed page 14. The team's 26-page PDF shows that page at viewer page 21. Repeating the import replaces the local index. Compare the reported SHA-256 fingerprint and passage count across laptops. Files in data/corpus/raw and data/corpus/processed stay local. Day 1 practice commands still use the notebook.

## After the team merges the web and voice contributions

Build the frontend with Node.js in a terminal from the root, then launch the server.

```powershell
npm.cmd --prefix frontend ci
npm.cmd --prefix frontend run build
py -3.14 day1.py serve
```

Visit http://127.0.0.1:8000/ and select the IITA review option. The guide route is POST /api/day2/retrieve. Its PDF links use GET /api/day2/guide.pdf. Day 1 practice still uses POST /api/retrieve. In a second terminal at the root run the checks below. The voice command prompts for a transcript and confirmation.

```powershell
py -3.14 backend/tests/day2_api_check.py
py -3.14 -m backend.app.services.voice.day1 --guide
py -3.14 evaluation/day2/check_guide.py
py -3.14 evaluation/day2/check_guide.py --api http://127.0.0.1:8000
py -3.14 day1.py qa-live
```

## Database exercise

```powershell
npm.cmd --prefix backend/day1-db-check ci
node backend/day1-db-check/guide.mjs --guide
```

The portable PostgreSQL database disappears when the test ends. The script tests pending, approved and retired states on a fictional record. The real guide stays pending, with zero approved rows. API retrieval reads the local JSON index. Vector retrieval and generated answers are future milestones.
