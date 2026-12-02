# Design standards

## Verified implementation

MCT uses Streamlit native controls with custom felt and card rendering. HandLogger uses native player selection and seat pills and styles Streamlit selectors for compact mobile use. `app.py` selects a wide layout. The tracked dark theme is in root `config.toml`; the deployed theme is unverified.

## Proposed acceptance standards

Use existing controls and labels where they match the task. Preserve keyboard operation, visible focus, descriptive accessible labels, and text equivalents for color-coded actions. Make saves, validation errors, unavailable data and inferred values identifiable. Keep critical controls accessible at narrow widths and verify keyboard navigation, touch targets and overflow in a browser. AppTest verifies Python widget behavior and cannot establish rendered layout. Product owner approval is needed for the supported device, browser and viewport matrix.
