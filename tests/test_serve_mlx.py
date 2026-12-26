import importlib.util
from pathlib import Path

spec = importlib.util.spec_from_file_location("serve_mlx", Path(__file__).resolve().parent.parent / "scripts/serve_mlx.py")
serve_mlx = importlib.util.module_from_spec(spec)
spec.loader.exec_module(serve_mlx)


def test_double_braces_in_tool_example_become_single():
    old = r'{{- "<tool_call>\n{{\"name\": <function-name>, \"arguments\": <args-json-object>}}\n</tool_call><|im_end|>\n" }}'
    new = r'{{- "<tool_call>\n{\"name\": <function-name>, \"arguments\": <args-json-object>}\n</tool_call><|im_end|>\n" }}'
    assert serve_mlx.fix_template(old) == new
    assert serve_mlx.fix_template(new) == new
