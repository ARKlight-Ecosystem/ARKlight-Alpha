"""
Regression tests for `Site(trusted_fetch_origins=[...])` actually
reaching the build-time `Action.fetch_json(...)` trust check.

Bug: `Site.__init__` (arklight/api.py) validated and stored
`trusted_fetch_origins`, and `build_website_ir` (arklight/ir/build.py)
accepted it and checked literal `url=` values against it -- but
`arklight/compiler/pipeline.py`'s call into `build_website_ir(...)`
never passed it through. The allowlist had no effect at all: every
cross-origin `Action.fetch_json(..., url=...)` was rejected during a
real `arklight build`/`compile_site_file(...)` run regardless of what
the site file listed, even though the exact same site, exercised
directly against `build_website_ir(...)`, built fine.
"""

import pytest

from arklight.api import Action, Button, Heading, Page, Site, State
from arklight.compiler.pipeline import CompileError, compile_site_file
from arklight.ir.build import build_website_ir
from arklight.ir.normalize import normalize_ark_ast
from arklight.ir.validate import validate_ark_ast


def write_site(tmp_path, source: str):
    path = tmp_path / "site.py"
    path.write_text(source)
    return path


_TRUSTED_SITE = """
# include <stdlib.ARKlight>

site = Site(trusted_fetch_origins=["https://api.example.com"])

@site.page("/")
def home():
    return Page(
        State("r", initial=None),
        Heading("Hi"),
        Button("Go", on_click=Action.fetch_json(
            "r", url="https://api.example.com/data",
        )),
    )
"""

_UNTRUSTED_SITE = """
# include <stdlib.ARKlight>

site = Site()

@site.page("/")
def home():
    return Page(
        State("r", initial=None),
        Heading("Hi"),
        Button("Go", on_click=Action.fetch_json(
            "r", url="https://api.example.com/data",
        )),
    )
"""


# -- build_website_ir(...) directly: this half already worked ---------------


def _page_with_fetch_json():
    return Page(
        State("r", initial=None),
        Heading("Hi"),
        Button("Go", on_click=Action.fetch_json("r", url="https://api.example.com/data")),
    )


def test_build_website_ir_honors_trusted_fetch_origins_directly():
    pages = {"/": _page_with_fetch_json()}
    normalized = normalize_ark_ast(pages)
    validate_ark_ast(normalized)

    ir = build_website_ir(
        "site", normalized, trusted_fetch_origins=["https://api.example.com"]
    )

    assert ir.trusted_fetch_origins == ["https://api.example.com"]
    assert ir.uses_fetch_json is True


def test_build_website_ir_rejects_untrusted_origin_directly():
    pages = {"/": _page_with_fetch_json()}
    normalized = normalize_ark_ast(pages)
    validate_ark_ast(normalized)

    with pytest.raises(ValueError, match="trusted_fetch_origins"):
        build_website_ir("site", normalized)


# -- the actual pipeline entry point (`arklight build`'s own code path) -----


def test_compile_site_file_honors_trusted_fetch_origins(tmp_path):
    """
    The real regression: the exact same site that builds fine straight
    against `build_website_ir(...)` must also build fine through
    `compile_site_file(...)`, since that's what `arklight build` (and
    everything else under `arklight/compiler/pipeline.py`) actually
    calls.
    """
    path = write_site(tmp_path, _TRUSTED_SITE)

    ir = compile_site_file(path)

    assert ir.trusted_fetch_origins == ["https://api.example.com"]
    assert ir.uses_fetch_json is True


def test_compile_site_file_still_rejects_unlisted_origin(tmp_path):
    path = write_site(tmp_path, _UNTRUSTED_SITE)

    with pytest.raises(CompileError, match="trusted_fetch_origins"):
        compile_site_file(path)


def test_untrusted_origin_is_reported_as_compile_error(tmp_path):
    from arklight.compiler.pipeline import build

    site = tmp_path / "site.py"
    site.write_text(
        "from arklight import *\n"
        "site = Site('r')\n"
        "@site.page('/')\n"
        "def home():\n"
        "    return Page(State('data', []), Button('go', on_click=Action.fetch_json(\n"
        "        'data', url='https://api.example.com/x')), title='t')\n"
    )
    with pytest.raises(CompileError, match="trusted_fetch_origins"):
        build(site, output_dir=tmp_path / "out")
    assert not (tmp_path / "out").exists()
