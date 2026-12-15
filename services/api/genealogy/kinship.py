"""How are two people related? (WP16 stage 5, ADR-061)

Worked out from the parent and partner links in a project's tree: the nearest common
ancestors, the generations up from each person, and the English name for it (first
cousin once removed, great-aunt, half-brother). Every other way they're related is
listed too (cousins can also be related through a second line). With no blood
relationship, one marriage or partnership is tried on either side (sister-in-law,
uncle by marriage). Nothing is stored; it's only as good as the links in the tree.
"""

from __future__ import annotations

from collections import defaultdict, deque
from typing import Any

from history.models import Person

from .models import RelationKind, Relationship

ORDINALS = ["", "first", "second", "third", "fourth", "fifth", "sixth", "seventh",
            "eighth", "ninth", "tenth"]  # fmt: skip
REMOVED = {1: "once removed", 2: "twice removed", 3: "three times removed"}


def _w(sex: str, male: str, female: str, neutral: str) -> str:
    return male if sex == "M" else female if sex == "F" else neutral


def _greats(n: int) -> str:
    """0 → '', 1 → 'great-', 2 → 'great-great-', 3+ → '3× great-'."""
    if n <= 0:
        return ""
    return "great-" * n if n <= 2 else f"{n}× great-"


def term(up_a: int, up_b: int, sex_b: str, half: bool = False) -> str:
    """What B is to A, when A is `up_a` generations below their common ancestor and B is
    `up_b` generations below it."""
    if up_a == 0 and up_b == 0:
        return "the same person"
    if up_b == 0:  # B is A's ancestor
        base = _w(sex_b, "father", "mother", "parent")
        if up_a == 1:
            return base
        return _greats(up_a - 2) + "grand" + base
    if up_a == 0:  # B is A's descendant
        base = _w(sex_b, "son", "daughter", "child")
        if up_b == 1:
            return base
        return _greats(up_b - 2) + "grand" + base
    if up_a == 1 and up_b == 1:
        word = _w(sex_b, "brother", "sister", "sibling")
        return f"half-{word}" if half else word
    if up_a == 1:  # B descends from A's sibling
        base = _w(sex_b, "nephew", "niece", "niece or nephew")
        return _greats(up_b - 2) + base
    if up_b == 1:  # B is a sibling of A's ancestor
        base = _w(sex_b, "uncle", "aunt", "aunt or uncle")
        return _greats(up_a - 2) + base
    degree = min(up_a, up_b) - 1
    removed = abs(up_a - up_b)
    name = f"{ORDINALS[degree] if degree < len(ORDINALS) else f'{degree}th'} cousin"
    if removed:
        name += " " + REMOVED.get(removed, f"{removed} times removed")
    return name


class Tree:
    def __init__(self, project) -> None:
        self.people = {p.id: p for p in Person.objects.filter(project=project)}
        self.parents: dict[Any, set] = defaultdict(set)
        self.partners: dict[Any, set] = defaultdict(set)
        for r in Relationship.objects.filter(project=project):
            if r.kind == RelationKind.PARENT:
                self.parents[r.relative_id].add(r.person_id)
            else:
                self.partners[r.person_id].add(r.relative_id)
                self.partners[r.relative_id].add(r.person_id)

    def ancestors(self, pid) -> dict[Any, tuple[int, list]]:
        """{ancestor: (generations up, path from pid to it)}, nearest route first."""
        out: dict[Any, tuple[int, list]] = {pid: (0, [pid])}
        queue = deque([pid])
        while queue:
            cur = queue.popleft()
            depth, path = out[cur]
            for parent in self.parents.get(cur, ()):
                if parent not in out:
                    out[parent] = (depth + 1, [*path, parent])
                    queue.append(parent)
        return out

    def blood(self, a, b) -> list[dict[str, Any]]:
        """Every way B is related to A by descent, nearest first."""
        up_a, up_b = self.ancestors(a), self.ancestors(b)
        common = set(up_a) & set(up_b)
        if not common:
            return []
        # Keep only the nearest common ancestors: those not above another common one.
        lowest = {c for c in common if not any(c != d and c in self.ancestors(d) for d in common)}
        routes: dict[tuple[int, int], list] = defaultdict(list)
        for c in lowest:
            routes[(up_a[c][0], up_b[c][0])].append(c)
        out = []
        for (ga, gb), via in sorted(routes.items(), key=lambda kv: sum(kv[0])):
            half = (
                ga == 1
                and gb == 1
                and len(via) == 1
                and len(self.parents.get(a, ())) == 2
                and len(self.parents.get(b, ())) == 2
            )
            ancestor = via[0]
            path = up_a[ancestor][1] + list(reversed(up_b[ancestor][1]))[1:]
            out.append({
                "term": term(ga, gb, self.people[b].sex, half),
                "up_from_a": ga,
                "up_from_b": gb,
                "through": via,
                "path": path,
            })  # fmt: skip
        return out


def _partner_word(sex: str) -> str:
    return _w(sex, "husband or partner", "wife or partner", "partner")


def _through_partner(t: str, sex_b: str, partner_word: str) -> str:
    """B is related by blood to A's partner, and is `t` to that partner."""
    fixed = {
        "father": "father-in-law", "mother": "mother-in-law", "parent": "parent-in-law",
        "brother": "brother-in-law", "sister": "sister-in-law", "sibling": "sibling-in-law",
        "son": "stepson", "daughter": "stepdaughter", "child": "stepchild",
    }  # fmt: skip
    return fixed.get(t, f"{partner_word}'s {t}")


def _partner_of_relative(t: str, sex_b: str) -> str:
    """B is the partner of A's blood relative, who is `t` to A."""
    if t in ("brother", "sister", "sibling") or t.startswith("half-"):
        return _w(sex_b, "brother-in-law", "sister-in-law", "sibling-in-law")
    if t in ("son", "daughter", "child"):
        return _w(sex_b, "son-in-law", "daughter-in-law", "child-in-law")
    if t in ("father", "mother", "parent"):
        return _w(sex_b, "stepfather", "stepmother", "step-parent")
    for word in ("aunt or uncle", "uncle", "aunt"):
        if t.endswith(word):
            return t[: -len(word)] + _w(sex_b, "uncle", "aunt", "aunt or uncle") + " by marriage"
    return f"{t}'s {_partner_word(sex_b)}"


def relationship(project, a_id, b_id) -> dict[str, Any]:
    tree = Tree(project)
    if a_id not in tree.people or b_id not in tree.people:
        raise KeyError("Both people must be in this tree.")
    a, b = tree.people[a_id], tree.people[b_id]
    if a_id == b_id:
        return {"found": True, "summary": "That's the same person.", "ways": []}
    ways = []
    for r in tree.blood(a_id, b_id):
        ways.append({**r, "kind": "blood"})
    if not ways:
        # One marriage or partnership on either side.
        if b_id in tree.partners.get(a_id, ()):
            ways.append({"kind": "partner", "term": _partner_word(b.sex), "path": [a_id, b_id]})
        for p in tree.partners.get(a_id, ()):  # B is related to A's partner
            for r in tree.blood(p, b_id)[:1]:
                t = _through_partner(r["term"], b.sex, _partner_word(tree.people[p].sex))
                ways.append({"kind": "by marriage", "term": t, "path": [a_id, *r["path"]]})
        for p in tree.partners.get(b_id, ()):  # B is the partner of A's relative
            if p == a_id:
                continue
            for r in tree.blood(a_id, p)[:1]:
                t = _partner_of_relative(r["term"], b.sex)
                ways.append({"kind": "by marriage", "term": t, "path": [*r["path"], b_id]})
    for w in ways:
        w["summary"] = f"{b.name} is {a.name}'s {w['term']}"
    return {
        "found": bool(ways),
        "summary": ways[0]["summary"]
        if ways
        else f"No link between {a.name} and {b.name} is recorded in this tree.",
        "ways": ways,
        "people": {
            str(pid): tree.people[pid].name
            for w in ways
            for pid in [*w["path"], *w.get("through", [])]
        },
    }
