# MCT parser patch — safe first stage

Upload `high_stakes_parser.py` to the **repository root** of `DrBrianMetzger/montana-cash-trainer` on `main`. Optionally upload `test_high_stakes_parser.py` to the root to retain regression tests.

This module is standalone and **does not modify the existing app** until wired in. It has no Supabase dependencies or schema changes.

## Integration into the current high_stakes_log.py

Because the exact latest `main` version could not be fetched, do **not** replace the entire current file with an older version. Instead, add:

```python
from high_stakes_parser import parse_hand
```

Inside the `render_log` function, replace the existing `rows = preview_rows(note)` with:

```python
parsed_result = parse_hand(note)
rows = parsed_result['rows']
validation = parsed_result['validation']
```

Immediately after the formatted preview, add:

```python
st.caption(f"Verified actions: {validation['verified_actions']} · "
           f"Unparsed/context fragments: {validation['unparsed_fragments']}")
for warning in validation['warnings']:
    st.warning(warning)
```

Keep the existing save operation and the original `shorthand` field unchanged. Do not automatically promote observations from the parser's output.

For previously saved observations, in the saved-observations rendering path, calculate `parsed_result = parse_hand(record['shorthand'])` and display `parsed_result['rows']` **without overwriting** `record['parsed']`. The old database rows remain intact and can be reviewed before a separate explicit update/promotion.

## Important next integration

The existing `Review & promote to training` handler must be inspected before replacing it. It should use verified action rows, never the total number of preview rows, and should require explicit user confirmation of unparsed fragments, hole cards and action order. This standalone module intentionally always sets `ready_for_automatic_promotion=False`.
