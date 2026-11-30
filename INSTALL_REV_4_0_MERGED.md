# MCT HandLogger Rev 4.0 — merged with Rev 3.9 Supabase persistence

This package replaces the HandLogger module files, not the entire MCT repository.

1. Back up your GitHub repository and download the HandLogger JSON backup.
2. Upload `handlogger.py`, `handlogger_engine.py`, and `mct_handlogger_supabase.py` into the repository root (alongside `app.py`). Replace existing files of the same names.
3. Keep your existing `app.py`, Supabase project, table, and Streamlit secrets unchanged.
4. If the earlier 403 permission error still occurs, run the following in Supabase SQL editor (service-role key must be server-side only):

```sql
grant usage on schema public to service_role;
grant select, insert, update on table public.mct_handlogger_state to service_role;
```

5. Reboot the Streamlit app. Confirm the `HandLogger · Rev 4.0` heading and cloud caption.
6. Test a Montana table (ME = Brian Metzger), High Stakes Live (Garrett), and High Stakes Online (Linus/PrOdigy). Test save, refresh, reload, and seat persistence.

## Caveats
- Amounts are optional and deferred.
- Dealer button should be set before relying on automatic inferred folds.
- Inferred folds are not directly observed actions.
- Action capture and persistence have not been end-to-end tested against your live Supabase account.
- Existing historical player IDs are reused by name where present; check any preexisting duplicate aliases.
