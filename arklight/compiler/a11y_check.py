"""
Build-time warnings for accessibility gaps that would otherwise ship
silently: an image with no `alt`, a form control with no accessible name.

Warnings only -- nothing here fails a build.
"""

from __future__ import annotations

import warnings

from arklight.ir.build import IRNode, WebsiteIR

_CONTROLS = frozenset({"Input", "Textarea", "Select"})
_SELF_NAMED_INPUT_TYPES = frozenset({"hidden", "submit", "reset"})


def _walk(node: IRNode, path: str):
    yield node, path
    for index, child in enumerate(node.children):
        if isinstance(child, IRNode):
            yield from _walk(child, f"{path}/{child.type}[{index}]")


def _has_text(node: IRNode, *props: str) -> bool:
    return any(str(node.props.get(prop) or "").strip() for prop in props)


def find_a11y_problems(ir: WebsiteIR) -> list[str]:
    """One message per offending node, in page then document order."""
    problems: list[str] = []
    for page in ir.pages:
        nodes = list(_walk(page.root, page.root.type))
        # Collected first: a Label may come after the control it names.
        labelled_ids = {
            str(node.props[key])
            for node, _ in nodes
            if node.type == "Label" and any(str(c).strip() for c in node.children)
            for key in ("for", "for_", "html_for")
            if node.props.get(key)
        }
        for node, path in nodes:
            if str(node.props.get("aria_hidden", "")).lower() == "true":
                continue
            where = f"route {page.route!r} at {path}"
            if node.type == "Image":
                if "alt" not in node.props and node.props.get("role") not in ("none", "presentation"):
                    problems.append(
                        f"Image has no alt text ({where}). Describe it with alt=\"...\", "
                        'or pass alt="" if it is purely decorative.'
                    )
            elif node.type in _CONTROLS:
                kind = str(node.props.get("type", "")).lower() if node.type == "Input" else ""
                if kind in _SELF_NAMED_INPUT_TYPES:
                    continue
                if kind == "button" and _has_text(node, "value"):
                    continue
                if kind == "image" and _has_text(node, "alt"):
                    continue
                if _has_text(node, "aria_label", "aria_labelledby", "title"):
                    continue
                if str(node.props.get("id") or "") in labelled_ids:
                    continue
                problems.append(
                    f"{node.type} has no label ({where}). Add Label(\"...\", for_=<its id>) "
                    "or aria_label=\"...\"; a placeholder is not a label."
                )
    return problems


def warn_a11y_problems(ir: WebsiteIR) -> None:
    for problem in find_a11y_problems(ir):
        warnings.warn(f"[ARKlight a11y] {problem}", stacklevel=2)
