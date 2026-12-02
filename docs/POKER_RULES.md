# Poker rules and training semantics

## Verified behavior

- The 3A simulation models $1/$2 with whole-dollar amounts and an $800 gross cap across pots. Its engine documents provisional opponents and no rake deduction without a configured rule. The legacy practice engine and observational tools have their own behavior and units.
- HandLogger distinguishes observed actions and amounts from inferred or unverified shorthand. Its structured editor labels recorded wager amounts as whole-dollar raise-to values.
- High Stakes observations can be promoted to training hands. Preserve recorded facts and track unknown amounts and ante attribution explicitly. High Stakes often expresses amounts in big blinds.
- Pluribus displays recorded-action agreement at hand completion. Its score is separate from solver EV and strategy optimality.
- Helena behavioral rules are assumptions. The 2009 online pool artifact is a descriptive dataset with documented limitations and cannot establish live Helena frequencies.

## Proposed verification rules

Require deterministic replays for relevant position, legal action, card visibility, pot and stack changes. For simulations, check chip conservation and legal actions at each street. Do not fill an unknown observation with an inferred action unless the UI and saved record identify it as inference.

## Product owner decisions

Confirm live cap and rake details by room and treatment of straddles, antes, all-ins and partial histories when those rules affect a feature.

## Six-handed naming

MCT-003 uses UTG as the canonical six-handed early-position label and accepts LJ as an alias when the six-handed context is established. Source observations keep their original labels. See [Position naming and mapping](POSITION_MAPPING.md).
