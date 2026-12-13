"""
`renderRepeat`: `vdom-7` (REFACTOR-INDEX.md [retired -- see CHANGELOG.md] row 15) --
the runtime half of `Repeat(name, template=...)` (`arklight.api.Repeat`).

Per `ARCHITECTURE-VDOM.md` [retired -- see CHANGELOG.md] SS6.2, list
items are reconciled by *value*, not by index: each item's vnode `key`
is `JSON.stringify(item)` itself. That's a deliberate, documented
simplification for this stage -- it assumes no duplicate values in a
given list, the least-bad default for a plain value list with no
separate identity field of its own (there's also no in-place "edit
item" action shipped yet -- only `Action.append`/`Action.remove` --
so an item's rendered content never needs to change once created; only
whether/where it appears does). Keying by *index* was deliberately
rejected -- see SS6.2 -- since `Action.remove(name, i)` removing index
`i` would then make the vendored `patch()` treat every later item as
"the same key, new content" and re-render them all, instead of
recognizing that exactly one item left and the rest just shifted.

**The hydration problem, and why `renderRepeat`'s first call is
special.** The vendored core has no dedicated hydration pass (see
`show.py`'s docstring in this package for the fuller version of this
same problem) -- `patch()` always starts a fresh diff from
`emptyNodeAt(realElement)`, i.e. "this element has zero known
children," discarding whatever the HTML backend already rendered
there. Patching against that on page load would duplicate every
server-rendered item (the diff sees an empty old list and a full new
one, so it *creates* everything again) rather than reconciling against
it. So the first time `renderRepeat` runs for a given container, it
doesn't call `arkPatch` at all: it builds the same vnode tree a real
patch would, walks it down in lockstep with the container's actual
DOM children (`arkAdoptVnode`), and manually stamps `.elm` onto each
vnode from the matching real element -- "adopting" the server-rendered
markup as the baseline instead of re-creating it. This is sound
specifically *because* every real element and its vnode came from the
exact same template + item list (`data-ark-repeat-template` and the
store's current value for `name` agree by construction on load, before
any `Action.*(...)` has run) -- a general-purpose hydration algorithm
would need to handle mismatches; this doesn't, because there aren't
any. Every later call -- always triggered by an actual
`Action.append(...)`/`Action.remove(...)`, via `store.subscribe` -- is
a genuine `arkPatch()` diff against that adopted baseline.

Deliberately scoped to a *single* dynamic value per item (see
`arklight.api.Repeat`'s docstring for what that means for authors) and,
for a template's static attributes, `class`/`id` plus one
`on_click=Action.*(...)` per node (`arkApplyRepeatAttrs`) -- other
props render correctly for the items the server already produced
(`arklight/backend/html/page_render.py`'s `_render_repeat` goes
through the full, unrestricted `_render_node`/`_attr_string` pipeline
for those), but won't be reproduced for an item added purely
client-side via `Action.append(...)`. Both are real, documented
limitations of this stage -- see REFACTOR-INDEX.md row
15 for what's left for a future version.
"""

from __future__ import annotations

RENDER_REPEAT_JS = """  function arkAdoptVnode(vnode, realElm) {
    vnode.elm = realElm;
    if (vnode.children && realElm) {
      for (var i = 0; i < vnode.children.length; i++) {
        arkAdoptVnode(vnode.children[i], realElm.children[i]);
      }
    }
  }

  function arkApplyRepeatAttrs(elm, spec, index) {
    var attrs = spec.attrs || {};
    Object.keys(attrs).forEach(function (name) { elm.setAttribute(name, attrs[name]); });
    if (spec.on_click) {
      elm.setAttribute("data-ark-on-click", "action:" + spec.on_click.action);
      elm.setAttribute("data-ark-action-state", spec.on_click.state);
      var args = {};
      var specArgs = spec.on_click.args || {};
      Object.keys(specArgs).forEach(function (key) {
        var value = specArgs[key];
        args[key] = (value && value.__item_index__) ? index : value;
      });
      elm.setAttribute("data-ark-action-args", JSON.stringify(args));
    }
  }

  function arkBuildRepeatVnode(spec, item, index) {
    var children;
    if (spec.text && spec.text.item_value) {
      children = String(item);
    } else if (typeof spec.text === "string") {
      children = spec.text;
    } else if (spec.children && spec.children.length) {
      children = spec.children.map(function (child) {
        return arkBuildRepeatVnode(child, item, index);
      });
    } else {
      children = [];
    }
    var data = {
      key: JSON.stringify(item),
      hook: {
        create: function (empty, vn) { arkApplyRepeatAttrs(vn.elm, spec, index); },
        update: function (old, vn) { arkApplyRepeatAttrs(vn.elm, spec, index); }
      }
    };
    return snabbdom.h(spec.tag, data, children);
  }

  // A list mixing Repeat(...) with other children: the items are the
  // siblings between two <template> markers. Items are matched by value,
  // as elsewhere; matched elements are moved, not rebuilt. `originalItems`
  // is `name`'s server-rendered (pre-persist) value when a persisted
  // State(...) overrode it before this first ran -- see `renderRepeat`'s
  // call site and its comment for why that matters here.
  function arkRenderRepeatRange(start, spec, vnodes, originalItems) {
    var parent = start.parentNode;
    var old = [];
    var end = start.nextElementSibling;
    while (end && !end.hasAttribute("data-ark-repeat-end")) {
      old.push(end);
      end = end.nextElementSibling;
    }
    if (!end) { throw new Error("list end marker is missing"); }
    if (!start.__arkRepeatInit) {
      // Bugfix: the real elements here were rendered from `originalItems`
      // (the store's pre-persist value), not from `vnodes` (its current,
      // possibly-persisted one) -- adopting `vnodes[i]` directly, as this
      // used to do unconditionally, stamps each element's `__arkVnode`
      // with a key that may not match what's actually on screen, so the
      // key-matching loop just below wrongly treats it as already
      // up to date and never patches it. Building the adopted baseline
      // from `originalItems` instead keeps every key honest, so that
      // loop's own existing by-key diff -- unchanged below -- corrects
      // any real difference, same as it already does for an
      // Action.append(...)/Action.remove(...) later.
      var baseline = originalItems
        ? originalItems.map(function (item, index) { return arkBuildRepeatVnode(spec, item, index); })
        : vnodes;
      old.forEach(function (elm, i) {
        if (baseline[i]) {
          arkAdoptVnode(baseline[i], elm);
          elm.__arkVnode = baseline[i];
        }
      });
      start.__arkRepeatInit = true;
    }
    var next = vnodes.map(function (vnode, index) {
      for (var i = 0; i < old.length; i++) {
        if (old[i] && old[i].__arkVnode && old[i].__arkVnode.key === vnode.key) {
          var kept = old[i];
          old[i] = null;
          // Patching runs the update hooks, so nested per-item
          // attributes (a button's index) are refreshed too.
          if (kept.__arkVnode !== vnode) { arkPatch(kept.__arkVnode, vnode); }
          kept.__arkVnode = vnode;
          return kept;
        }
      }
      var placeholder = document.createElement(spec.tag);
      parent.insertBefore(placeholder, end);
      var created = arkPatch(placeholder, vnode).elm;
      created.__arkVnode = vnode;
      return created;
    });
    old.forEach(function (elm) { if (elm) { parent.removeChild(elm); } });
    var cursor = end;
    for (var j = next.length - 1; j >= 0; j--) {
      if (next[j].nextSibling !== cursor) { parent.insertBefore(next[j], cursor); }
      cursor = next[j];
    }
  }

  function renderRepeat(store) {
    document.querySelectorAll("[data-ark-repeat]").forEach(function (container) {
      // 0.06505: per-container guard (RUNTIME-ERROR-HANDLING-PROPOSAL.md,
      // 3a) -- a malformed data-ark-repeat-template on one container must
      // not stop the other lists, or Show(...), from updating.
      try {
        var name = container.getAttribute("data-ark-repeat");
        var spec = JSON.parse(container.getAttribute("data-ark-repeat-template"));
        var list = store.get(name) || [];
        var vnodes = list.map(function (item, index) { return arkBuildRepeatVnode(spec, item, index); });
        // Bugfix: `State(..., persist=True)` can override `name`'s value
        // (see `runtime/state.py`'s `initState()`) before this first ever
        // runs, so the real DOM here was rendered from a different list
        // than `list`/`vnodes` above, even when the two happen to be the
        // same length. `store.__arkPersistedOriginals[name]`, when
        // present, is that server-rendered value -- `null` otherwise, so
        // the ordinary (far more common) unpersisted-or-unchanged case
        // keeps building its hydration baseline straight from `vnodes`,
        // exactly as before.
        var persistedOriginals = store.__arkPersistedOriginals || {};
        var originalItems = Object.prototype.hasOwnProperty.call(persistedOriginals, name)
          ? (persistedOriginals[name] || [])
          : null;
        if (container.tagName === "TEMPLATE") {
          arkRenderRepeatRange(container, spec, vnodes, originalItems);
          return;
        }
        if (!container.__arkRepeatInit) {
          // First call: the server rendered this container from
          // `originalItems` (or, absent a persisted override, from this
          // same `list`) -- adopt *that* as the baseline vnode tree
          // instead of patching directly, so hydration never duplicates
          // or discards server-rendered content. Every later call (after
          // a real Action.append(...)/Action.remove(...), or a persisted
          // value that genuinely differs from what got rendered) then
          // runs a real `arkPatch` from that honest baseline to the
          // current `vnodes`, which correctly creates/moves/removes/
          // updates by key -- including, now, an item whose *content*
          // changed without the list's length changing, which adopting
          // `vnodes` itself as its own baseline (as this used to do
          // unconditionally) could never detect: patching a vnode tree
          // against literally the same objects it was built to compare
          // against is always a silent no-op, whatever the real DOM
          // underneath happens to still show.
          var real = container.children;
          var baselineItems = originalItems !== null ? originalItems : list;
          var baselineVnodes = baselineItems === list
            ? vnodes
            : baselineItems.map(function (item, index) { return arkBuildRepeatVnode(spec, item, index); });
          var overlapLength = Math.min(baselineVnodes.length, real.length);
          for (var i = 0; i < overlapLength; i++) {
            arkAdoptVnode(baselineVnodes[i], real[i]);
          }
          var adopted = snabbdom.h(arkSelectorFor(container), {}, baselineVnodes.slice(0, overlapLength));
          adopted.elm = container;
          container.__arkVnode = adopted;
          container.__arkRepeatInit = true;
          var target = snabbdom.h(arkSelectorFor(container), {}, vnodes);
          arkPatch(container.__arkVnode, target);
          container.__arkVnode = target;
          return;
        }
        var next = snabbdom.h(arkSelectorFor(container), {}, vnodes);
        arkPatch(container.__arkVnode, next);
        container.__arkVnode = next;
      } catch (err) {
        arkReportError("A list on this page couldn't be updated -- it may be out of date.", err);
      }
    });
  }

"""
