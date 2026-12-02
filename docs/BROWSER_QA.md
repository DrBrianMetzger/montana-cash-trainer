# MCT browser QA

The explicit Playwright suite uses Chromium desktop and mobile emulation at 1440 × 900, 390 × 844 and 360 × 800. Each parameterized flow opens a fresh browser context and starts the dedicated loopback staging launcher with a temporary data directory. The browser blocks requests outside loopback. The launcher starts with no inherited application or Supabase credentials. B-07 restarts the Streamlit process using the same isolated data directory and compares the exported hand identity, actions, board and player assignments before and after.

## Run the suite

From the repository root with the pinned Python virtual environment active:

```sh
python -m pip install -r requirements-browser.txt
python -m playwright install chromium
MCT_BROWSER_ARTIFACT_DIR=reports/browser \
  python -m pytest -q tests/browser_acceptance.py --junitxml=reports/browser/junit.xml
```

Linux runners may need Playwright's Chromium system dependencies. CI installs them with `python -m playwright install --with-deps chromium`. Set `MCT_BROWSER_CHROMIUM_EXECUTABLE` to an installed executable only when intentionally testing a different Chromium build. Set `MCT_BROWSER_CANDIDATE_SHA` to the expected full HEAD SHA to enforce the candidate. Use a clean checkout for acceptance evidence. Local dirty runs label the report accordingly.

The suite evaluates nine scenario IDs at each viewport in three browser flows per viewport. The default pytest suite remains independent. Use the individual pytest node from `visual-results.json` to reproduce a flow. The designated artifact directory receives that JSON report, scenario PNGs, pre-reveal Pluribus PNGs and Streamlit startup logs. The report lists expected and observed behavior, browser and fixture identification, diagnostics, and measured horizontal widths. Functional passes and visual defects can appear on the same row. Interpret visual findings independently using [design standards](DESIGN_STANDARDS.md).

## Compare approved references

By default, captures are evidence only. To opt in to comparison, set `MCT_BROWSER_APPROVED_REFERENCE_DIR` to an approved reference directory separate from the output. Provide the approved PNGs and an `approved-references.json` file keyed by screenshot filename. Each entry records the human review and environment:

| Field | Required value |
|---|---|
| `approved_by` | Named human reviewer |
| `source_sha` | Full candidate SHA used to capture the approved PNG |
| `viewport` | The CSS viewport as width and height |
| `browser_version` | Exact Chromium version from the approved run |
| `fixture_revision` | Fixture revision or fingerprint from the approved run |
| `theme` | Theme setting used to capture the PNG |
| `max_changed_pixel_fraction` | Reviewer-approved fractional pixel tolerance from 0 to less than 1 |

The suite compares only entries in that manifest. A mismatch above the approved tolerance fails the corresponding scenario and publishes a difference image alongside actual evidence. Untested or unmatched screenshots remain evidence only. Use the same browser version, fixture and theme as the reference. Avoid approving unstable captures, including generated IDs, browser-specific focus state and time-varying text, until a reviewed masking strategy exists. The runner never writes an approved reference or changes approval metadata.
