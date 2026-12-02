# Position naming and mapping

The MCT-003 Product Architect derived these acceptance criteria from the supplied convention and the existing poker engines. The Pluribus catalog already uses `UTG` for the first six-max seat to act preflop. The previous table renderer displayed `LJ` for the same seat.

| Criterion | Expected behavior |
|---|---|
| AC-1 | At a known six-handed table, preflop seat order is UTG, HJ, CO, BTN, SB and BB. Clockwise from the small blind it is SB, BB, UTG, HJ, CO and BTN. Correctly handle wrapped blinds. Leave ambiguous Pluribus positions unknown. |
| AC-2 | Interpret LJ and UTG as the same six-max seat when comparing known context, including actor and aggressor filters, adaptive analysis and seat inference. Derived labels use UTG. Retain original source labels and stored metadata. |
| AC-3 | Preserve existing action order and non-six-max position semantics. In particular, UTG and LJ can designate distinct seats at larger tables. Do not infer six-max semantics for a row with unknown table size unless its dataset contract establishes the size. |
| AC-4 | In an isolated HandLogger snapshot test, input the existing alias StanleyTang and verify the canonical Stanley Tang identity, player ID, room, seat and hand after reopening a fresh SQLite database. Verify that a stale write is rejected and does not replace the winning snapshot. |
| AC-5 | The unchanged regression assertions and all AppTests pass locally and in GitHub CI for the exact PR candidate. Report separate QA and integration evidence. |

## Data boundary

Normalize only derived positions or values used at comparison boundaries. Keep imported action sequences, explicitly recorded positions, index artifacts, and saved training data intact. Preflop and postflop action order follow the relevant engine and source context. The naming convention does not change betting order or ante and straddle handling.

The HandLogger snapshot criterion covers the standalone adapter against a fake store. The active app's durability and production schema are documented in [Data persistence](DATA_PERSISTENCE.md).
