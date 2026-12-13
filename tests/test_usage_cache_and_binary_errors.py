import dataclasses
import struct

import pytest

from arklight.backend.js import render
from arklight.ir import binary
from arklight.ir.build import IRNode, IRPage, WebsiteIR


def _ir() -> WebsiteIR:
    root = IRNode(type="Page", props={"on_click": "scroll-to"}, children=["hi"])
    return WebsiteIR(site_name="s", pages=[IRPage(route="/", root=root)])


def test_usage_scan_runs_once_per_ir(monkeypatch):
    calls = []
    scan = render._scan_usage
    monkeypatch.setattr(render, "_scan_usage", lambda ir: calls.append(ir) or scan(ir))
    ir = _ir()
    render._build_runtime_js(ir)
    render.collect_used_runtime_features(ir)
    assert len(calls) == 1
    render.collect_used_runtime_features(dataclasses.replace(ir))
    assert len(calls) == 2


def _file(*strings: bytes, body: bytes = b"") -> bytes:
    table = b"".join(struct.pack("<I", len(s)) + s for s in strings)
    header = binary.MAGIC + struct.pack("<HI", binary.FORMAT_VERSION, 0)
    return header + struct.pack("<I", len(strings)) + table + body


def _one_page(props: bytes) -> bytes:
    # site name, lang, app_shell, page count, route, node type, props, children
    body = struct.pack("<IIBIIIII", 0, 0, 0, 1, 0, 0, 1, 0) + struct.pack("<II", 2, 2)
    return _file(b"x", props, b"{}", body=body)


@pytest.mark.parametrize(
    "props", [b"{not json", b"[1]", b"[" * 100_000, b"1" * 10_000],
    ids=["bad-json", "not-object", "deep-json", "huge-int"],
)
def test_bad_json_value_raises_format_error(props):
    with pytest.raises(binary.ArklightFormatError):
        binary.decode_arklight(_one_page(props))


def test_short_string_table_entry_raises_format_error():
    data = _file()[:-4] + struct.pack("<II", 1, 50) + b"abc"
    with pytest.raises(binary.ArklightFormatError, match="declares 50 bytes"):
        binary.decode_arklight(data)


def test_every_truncation_raises_format_error():
    data = binary.encode_arklight(_ir())
    for end in range(len(data)):
        with pytest.raises(binary.ArklightFormatError):
            binary.decode_arklight(data[:end])


def test_too_deep_node_tree_raises_format_error():
    # One `{}`-propped node per level, each with a single node child.
    level = struct.pack("<IIIB", 0, 1, 1, binary._CHILD_NODE)
    body = struct.pack("<IIBII", 0, 0, 0, 1, 0) + level * 100_000
    with pytest.raises(binary.ArklightFormatError, match="nested too deeply"):
        binary.decode_arklight(_file(b"x", b"{}", body=body))
