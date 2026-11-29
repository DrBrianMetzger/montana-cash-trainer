MCT High Stakes Parser Metadata Upgrade

Upload these TWO files to the ROOT of DrBrianMetzger/montana-cash-trainer, replacing existing files:
  high_stakes_parser.py
  high_stakes_log.py

No SQL change required. The original observation is never overwritten by the correction form.

Recognizes:
  Game 100/200, ante 200
  Stacks:\nGarrett BB: 377000\nHJ: 15000
  HJ raises to 600 with Jc9d
  Garrett raises to 2500 with AsQd
  Flop: 6h 8h 7s
  Turn: Jd

The review screen now displays extracted blinds, ante, stacks and hole cards.
Promotion uses known stacks and cards, with effective stack calculated only when both are known.
Other unknown fields remain null.

Validation: syntax compilation and a representative Garrett hand parser test passed locally.
Integration with the live GitHub main branch and deployed Streamlit remains unverified because direct access to that branch was unavailable in this session.

IMPORTANT: Review the green-table drill to ensure opponents' shown cards remain hidden until reveal. Do not use a promoted hand for blind prediction until this is confirmed.
