# HandLogger Rev 3.3 — Pluribus-styled mobile table

Based on the uploaded MCT repository's `pluribus_table.py` visual style and existing `handlogger.py` Rev 3.2.

## Install
1. Extract this ZIP.
2. In your GitHub MCT repository, replace **handlogger.py** with the included file.
3. Commit the change and let Streamlit redeploy. No app.py changes are needed.

## Changes
- Replaces the four nested Streamlit column rows (which overflowed mobile screens) with one responsive HTML/CSS oval and absolute-positioned seat badges, using the felt/rail design from Pluribus.
- Seat 1 bottom left; fixed live dealer below; Cat's Paw eight seats by default, optional ninth.
- Uses compact native Streamlit `st.pills` for selecting a seat immediately below the visual diagram. This deliberately separates reliable tap input from the static table display; **seat badges in the diagram are not directly clickable**.
- During setup, choose player then tap S1-S9 pill to assign. During logging, tap S1-S9 pill to edit estimated stack or empty seat.
- Keeps the existing roster, parsing, stack audit, notes, and persistence behavior.

## Validation
Python syntax compilation passed. Automated tests could not run in this build environment because Streamlit is not installed here. Please test on your phone after deployment.
