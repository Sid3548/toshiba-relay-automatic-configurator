"""Read GR-TIEMS "Setting" CSV exports. Read-only.

  settings_csv.py engineered FILE.csv        group 1 values that differ from an unused group
  settings_csv.py diff A.csv B.csv           settings that differ between two relays
  settings_csv.py check FILE.csv             values outside the range printed in the file
"""
import csv
import re
import sys
from collections import Counter, namedtuple

Row = namedtuple("Row", "id path name value unit range")
GROUP = re.compile(r"/Group (\d+)(?=/|$)")
NUM = r"[-+]?\d+(?:\.\d+)?"


def load(path):
    head, rows = {}, []
    with open(path, encoding="utf-8-sig", newline="") as f:
        for r in csv.reader(f):
            if len(r) >= 6 and r[1].startswith("/"):
                rows.append(Row(*(c.strip() for c in r[:5]), ",".join(r[5:]).strip()))
            elif len(r) >= 2 and r[0].endswith(":"):
                head[r[0][:-1]] = r[1].strip()
    if not rows:
        raise SystemExit(f"{path}: no settings found")
    return head, rows


def keyed(rows):
    """Key by id + path + name; the id alone repeats across groups."""
    out = {}
    for r in rows:
        k = (r.id, r.path, r.name)
        if k in out and out[k].value != r.value:
            raise SystemExit(f"duplicate setting with two values: {k}")
        out[k] = r
    return out


def engineered(rows):
    """Group 1 rows whose value differs from the value shared by most other groups."""
    groups = {}
    for r in rows:
        m = GROUP.search(r.path)
        if m:
            k = (GROUP.sub("/Group *", r.path), r.id, r.name)
            groups.setdefault(k, {})[int(m[1])] = r
    for g in groups.values():
        others = Counter(r.value for n, r in g.items() if n != 1)
        if 1 in g and others:
            base, _ = others.most_common(1)[0]
            if g[1].value != base:
                yield g[1], base, len(others) == 1


def in_range(r):
    """True/False, or None when the range text is not one we understand."""
    m = re.fullmatch(rf"({NUM}) - ({NUM})", r.range)
    if m:
        if not re.fullmatch(NUM, r.value):
            return False
        return float(m[1]) <= float(r.value) <= float(m[2])
    if " / " in r.range:
        return r.value in [x.strip() for x in r.range.split(" / ")]
    m = re.fullmatch(r"(\d+) characters", r.range)
    if m:
        return len(r.value) <= int(m[1])
    return None


def main(a):
    if len(a) == 2 and a[0] == "engineered":
        head, rows = load(a[1])
        print(head.get("Bay"), head.get("Device"), head.get("Type"), len(rows), "settings")
        for r, base, same in engineered(rows):
            print(f"{r.path} | {r.name} = {r.value} {r.unit} | other groups {base}"
                  f"{'' if same else ' (mixed)'} | {r.range}")
    elif len(a) == 3 and a[0] == "diff":
        x, y = (keyed(load(p)[1]) for p in a[1:])
        for k in dict.fromkeys([*x, *y]):
            v, w = x.get(k), y.get(k)
            if v is None or w is None or v.value != w.value:
                print(f"{k[1]} | {k[2]}: {v.value if v else '(absent)'} -> {w.value if w else '(absent)'}")
    elif len(a) == 2 and a[0] == "check":
        rows = load(a[1])[1]
        res = Counter()
        for r in rows:
            ok = in_range(r)
            res[ok] += 1
            if ok is False:
                print(f"OUT {r.path} | {r.name} = {r.value!r} | {r.range}")
        print(f"in range {res[True]}, out {res[False]}, range not understood {res[None]}")
    else:
        raise SystemExit(__doc__)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main(sys.argv[1:])
