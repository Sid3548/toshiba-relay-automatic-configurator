"""Compare bay controller binary inputs: approved drawing PDF vs GR-TIEMS .prj (read only).

usage: check_bi.py PROJECT.prj BAY=DRAWING.pdf [BAY=DRAWING.pdf ...]
Names are abbreviated differently in each source, so both are reduced to a canonical key.
Anything that cannot be reduced is reported as UNSURE, never as a match.
"""
import os
import re
import sys
import pymupdf

OTHER_BAY = os.getenv("OTHER_BAY", "")  # bay number of a neighbouring bay whose switches also appear


def key(s):
    t = re.sub(r"\s+", " ", s.upper().replace("L0W", "LOW").replace("CONTOL", "CONTROL")).strip(" .")
    if t in ("", "SPARE") or re.fullmatch(r"#\d+_BI\d+", t):
        return "SPARE"
    gas = re.search(r"(\d)-(\d)\s*([RYB/]*)", t)
    if gas and ("GAS" in t or re.match(r"(L\d|Z) ?", t)):
        ph = gas[3].replace("/", "")
        ph = "" if ph in ("RYB", "") else ph
        lvl = re.search(r"LVL-(\d)|^L(\d)", t)
        kind = "ZONE" if ("ZONE" in t or t.startswith("Z ")) else "L" + (lvl[1] or lvl[2] if lvl else "?")
        return f"GAS {kind} {gas[1]}-{gas[2]}{ph}"
    dev = re.search(r"\b(?:(\d{3})[- ]?)?Q0*(\d+)\b", t)
    st = re.search(r"\b(OPEN|OPN|CLOSED?|CLS|OP?|CL)$", t) or re.search(r"\b(OPEN|CLOSE)\b", t)
    if dev and st:
        ph = re.search(r"\b(R/Y/B|[RYB])(?:-?PH)?\b", t)
        state = "OPEN" if st[1].startswith("O") else "CLOSE"
        return f"{dev[1] + '-' if dev[1] and dev[1] == OTHER_BAY else ''}Q{dev[2]} {ph[1] if ph else ''} {state}".replace("  ", " ")
    m = re.search(r"\b(86|96)-(\d+)\b", t)
    if m:
        return f"{m[1]}-{m[2]} " + ("SUPERVISION" if re.search("SUPERV|SUPV|SPV|UNH", t) else "OPERATED")
    m = re.search(r"TC-?(\d)(?:\s*([RYB])\b|\s*([RYB])-?PH)?", t)
    if m and re.search("FAULT|FLTY", t):
        return f"TC{m[1]}{m[2] or m[3] or ''} FAULTY"
    m = re.search(r"\bM([12])TP R", t)
    if m:
        return f"M{m[1]}TP RELAY " + ("FAIL" if re.search(r"F(AI)?L", t) else "OPERATED")
    m = re.search(r"\b(?:C|CORE)-(\d) MCB TRIP VT-?(\d)", t) or re.search(r"\bC-(\d) VT(\d)", t)
    if m:
        return f"VT{m[2]} CORE{m[1]} MCB"
    m = re.search(r"\bM([12])([RYB])\b", t)
    if m:
        return f"M{m[1]}{m[2]} OPERATED"
    rules = [
        (r"EXCESS TIME|OPEX|OP EX", "DS/ES EXCESS TIME"), (r"SPCHI|INCOMPLETE", "SPRING INCOMPLETE"),
        (r"SPRING DISCH", "SPRING DISCHARGED"), (r"SPR\w* CH", "SPRING CHARGED"), (r"TH OL|THERMAL", "MOTOR OVERLOAD"), (r"POLE DI", "POLE DISCREPANCY"),
        (r"GCB M.*(SPLY|SUPPLY|SP F)", "GCB MOTOR SUPPLY"), (r"(TRIP|T|TC)-?1 .*(SPLY|SUPPLY|SP ?F)", "TRIP-1 SUPPLY"),
        (r"(TRIP|T|TC)-?2 .*(SPLY|SUPPLY|SP ?F)", "TRIP-2 SUPPLY"), (r"^GCB C.*(SPL|SUPPLY|SP F)", "GCB CONTROL SUPPLY"),
        (r"DS.*HES.* M", "DS/ES MOTOR SUPPLY"), (r"DS.*HES.*(SPL|SUPPLY|SP ?F)", "DS/ES CONTROL SUPPLY"),
        (r"EM\w* TR", "EMERGENCY TRIP"), (r"ANN", "ANNUNCIATOR SUPPLY"), (r"230V", "230V AC FAIL"), (r"^AC S", "AC SUPPLY FAIL"),
        (r"MET\w* VT", "METERING VT MCB"), (r"BCU VT", "BCU VT MCB"), (r"AR IN", "AR IN SERVICE"),
        (r"CAR\w* CH-?1", "CARRIER CH1"), (r"CAR\w* CH-?2", "CARRIER CH2"),
        (r"DT REC\w* CH-?(II|2)\b", "DT RECEIVE CH2"), (r"DT REC\w* CH-?(I|1)\b", "DT RECEIVE CH1"),
        (r"CRP", "CRP DC FAIL"), (r"^M([12])\w* (RLY|RELAY)", None),
    ]
    for pat, name in rules:
        m = re.search(pat, t)
        if m:
            return name or f"M{m[1]} RELAY OPERATED"
    m = re.search(r"DC (?:S-|SOURCE-|S)(1/2|II|I|1|2)", t) or re.search(r"DC-(1|2)", t)
    if m:
        n = {"I": "1", "II": "2"}.get(m[1], m[1])
        return f"DC{n} " + ("MCB" if "MCB" in t else "SUPPLY" if re.search("SPLY|SUPPLY", t) else "FAIL")
    m = re.search(r"S43\w*.*\b(LOCAL|REMOTE|REM|NORMAL|NORM?|MAINT\w*|L|R|N)$", t) or re.search(r"(?:LR|L/R).*\b(REMOTE|LOCAL)$", t)
    if m:
        return ("S43NM " if "NM" in t else "S43RL ") + m[1][0]
    return None


def from_prj(path):
    b = open(path, "rb").read()
    s = [m.group().decode("utf-16le") for m in re.finditer(rb"(?:[\x20-\x7e]\x00){2,}", b)]
    out, bay = {}, None
    for i, x in enumerate(s):
        if re.fullmatch(r"BCU_40\d(R[AB])?", x):
            bay = x[4:7]
        m = re.fullmatch(r"Slot(\d+) \((BI\d|BIO\d)\)", x)
        if m and bay and (bay, int(m[1])) not in out:
            # every channel name is stored twice (name, default) in sequence
            seq = s[i + 1:i + 65]
            if len(seq) == 64 and all(seq[j] == seq[j + 1] for j in range(0, 64, 2)):
                out[bay, int(m[1])] = seq[0::2]
            else:
                out[bay, int(m[1])] = None
    return out


def from_pdf(path):
    out = {}
    for page in pymupdf.open(path):
        words = [w[:5] for w in page.get_text("words")]
        mat = page.rotation_matrix
        words = [(*(pymupdf.Rect(w[:4]) * mat), w[4]) for w in words]
        heads = [(w[0], w[1], int(m[1])) for w in words if (m := re.fullmatch(r"BI\d?A?-T(\d+)", w[4]))]
        for hx, hy, slot in heads:
            col = sorted(((w[1] + w[3]) / 2, w) for w in words
                         if re.fullmatch(r"BI:?\d+", w[4].replace(".", "")) and abs(w[0] - hx) < 25 and w[1] > hy)
            if len(col) < 8:
                continue
            nxt = min([h[0] for h in heads if h[0] > hx + 40], default=1e9)
            pitch = (col[-1][0] - col[0][0]) / (len(col) - 1)
            rows = {}
            for yc, lab in col:
                n = int(re.sub(r"\D", "", lab[4]))
                txt = [w for w in words if lab[2] - 1 < w[0] < nxt - 12 and abs((w[1] + w[3]) / 2 - yc) < pitch / 2
                       and w[0] < lab[0] + 190]
                rows[n] = " ".join(w[4] for w in sorted(txt, key=lambda w: (round(w[1] / 4), w[0])))
            out[slot] = (page.number + 1, rows)
    return out


def main():
    prj = from_prj(sys.argv[1])
    for arg in sys.argv[2:]:
        bay, pdf = arg.split("=", 1)
        dwg = from_pdf(pdf)
        print(f"\n=== Bay {bay}: drawing cards {sorted(dwg)}; project cards {sorted(k[1] for k in prj if k[0] == bay)}")
        tot = dict(same=0, moved=0, diff=0, unsure=0)
        where = {key(n): (s, i + 1) for (b, s), v in prj.items() if b == bay and v for i, n in enumerate(v)}
        for slot, (pg, rows) in sorted(dwg.items()):
            names = prj.get((bay, slot))
            if not names:
                print(f"  card {slot} (page {pg}): not readable in project, skipped")
                continue
            for n, d in sorted(rows.items()):
                p = names[n - 1] if n <= len(names) else ""
                kd, kp = key(d), key(p)
                if kd is None or kp is None:
                    r = "unsure"
                elif kd == kp:
                    r = "same"
                elif kd != "SPARE" and kd in where:
                    r = "moved"
                else:
                    r = "diff"
                tot[r] += 1
                if r != "same":
                    print(f"  {r.upper():6} card {slot} BI{n:<2} drawing '{d}' | project '{p}'" +
                          (f" | now at card {where[kd][0]} BI{where[kd][1]}" if r == "moved" else ""))
        print("  TOTAL", tot)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf8")
    main()
