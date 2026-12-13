import warnings

from arklight.compiler.a11y_check import find_a11y_problems
from arklight.compiler.pipeline import build
from arklight.ir.build import IRNode, IRPage, WebsiteIR


def _problems(*nodes):
    root = IRNode(type="Page", props={}, children=list(nodes))
    return find_a11y_problems(WebsiteIR(site_name="s", pages=[IRPage(route="/", root=root)]))


def _node(type_, children=(), **props):
    return IRNode(type=type_, props=props, children=list(children))


def test_missing_alt_and_label_are_reported():
    found = _problems(_node("Image", src="a.png"), _node("Input", placeholder="Name"),
                      _node("Textarea"), _node("Select"))
    assert len(found) == 4
    assert "Page/Image[0]" in found[0]


def test_named_or_exempt_nodes_are_not_reported():
    assert not _problems(
        _node("Image", src="a.png", alt="A cat"),
        _node("Image", src="a.png", alt=""),
        _node("Input", id="n"),
        _node("Label", ["Name"], for_="n"),  # after its control
        _node("Input", aria_label="Search"),
        _node("Input", type="hidden"),
        _node("Input", type="submit"),
    )


def test_empty_label_does_not_count():
    assert len(_problems(_node("Label", [], for_="n"), _node("Input", id="n"))) == 1


def test_build_warns_but_still_succeeds(tmp_path):
    site = tmp_path / "site.py"
    site.write_text(
        "from arklight import *\nsite = Site('a')\n@site.page('/')\n"
        "def home():\n    return Page(Input(), title='t')\n"
    )
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        build(site, output_dir=tmp_path / "out")
    assert any("[ARKlight a11y] Input has no label" in str(w.message) for w in caught)
    assert (tmp_path / "out" / "index.html").exists()
