"""Patch Streamlit widget IDs in render_helena_experiment without replacing app.py.
Run via the accompanying GitHub Actions workflow.
"""
import ast
from pathlib import Path

PATH = Path('helena_experiment_ui.py')
WIDGETS = {
    'selectbox', 'multiselect', 'radio', 'checkbox', 'toggle', 'slider',
    'select_slider', 'number_input', 'text_input', 'text_area', 'button',
    'download_button', 'date_input', 'time_input', 'file_uploader',
    'color_picker', 'pills', 'segmented_control', 'feedback',
}

def main():
    if not PATH.exists():
        raise SystemExit('Missing helena_experiment_ui.py in repository root')
    src = PATH.read_text(encoding='utf-8')
    tree = ast.parse(src)
    funcs = [n for n in tree.body if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) and n.name == 'render_helena_experiment']
    if len(funcs) != 1:
        raise SystemExit('Expected exactly one render_helena_experiment function; no changes made')
    func = funcs[0]
    if '_mct_helena_widget_prefix' in src:
        print('Already patched; nothing to change')
        return
    lines = src.splitlines(keepends=True)
    line_offsets = [0]
    for line in lines:
        line_offsets.append(line_offsets[-1] + len(line))
    def pos(line, col):
        return line_offsets[line - 1] + col
    changes = []
    count = 0
    for node in ast.walk(func):
        if not isinstance(node, ast.Call) or not isinstance(node.func, ast.Attribute):
            continue
        if node.func.attr not in WIDGETS:
            continue
        # Restrict to direct st.widget calls; avoids modifying other APIs.
        if not isinstance(node.func.value, ast.Name) or node.func.value.id != 'st':
            continue
        if any(k.arg == 'key' for k in node.keywords):
            continue
        if any(k.arg is None for k in node.keywords):
            raise SystemExit(f'Widget at line {node.lineno} uses **kwargs; inspect manually')
        count += 1
        end = pos(node.end_lineno, node.end_col_offset)
        if src[end - 1] != ')':
            raise SystemExit(f'Unexpected widget syntax at line {node.lineno}')
        insertion = f'key=f"{{_mct_helena_widget_prefix}}_{count}"'
        # Handle calls with or without existing arguments and trailing comma.
        body = src[pos(node.lineno, node.col_offset):end-1]
        trailing = body.rstrip()
        separator = '' if trailing.endswith('(') or trailing.endswith(',') else ', '
        changes.append((end-1, separator + insertion))
    if count == 0:
        raise SystemExit('No unkeyed st widgets found in render_helena_experiment')
    # Derive stable unique IDs from the Python call site (e.g., app.py vs Simulation Lab).
    # Each caller's source line gets its own widget namespace.
    indent = ' ' * (func.body[0].col_offset if func.body else func.col_offset + 4)
    setup = (
        f'{indent}import inspect as _mct_helena_inspect\n'
        f'{indent}_mct_helena_caller = _mct_helena_inspect.currentframe().f_back\n'
        f'{indent}_mct_helena_widget_prefix = (\n'
        f'{indent}    f"mct_helena_{{_mct_helena_caller.f_code.co_filename}}_{{_mct_helena_caller.f_lineno}}"\n'
        f'{indent})\n'
    )
    # Place after docstring, if present, else at first statement.
    first = func.body[0]
    if isinstance(first, ast.Expr) and isinstance(first.value, (ast.Constant, ast.Str)) and isinstance(getattr(first.value, 'value', None), str):
        insert_at = pos(first.end_lineno, first.end_col_offset)
        changes.append((insert_at, '\n' + setup.rstrip('\n')))
    else:
        insert_at = pos(first.lineno, 0)
        changes.append((insert_at, setup))
    for at, value in sorted(changes, reverse=True):
        src = src[:at] + value + src[at:]
    ast.parse(src)
    PATH.write_text(src, encoding='utf-8')
    print(f'Patched {count} unkeyed widgets in {PATH}; app.py unchanged')

if __name__ == '__main__':
    main()
