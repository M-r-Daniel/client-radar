"""Offline behavioral panel; run: python tests/evaluate_v3_panel.py

Fixed controls: as-of 2026-12-22; no network, previous databases, learned labels,
or actual messages. Ranking metrics use decision output only. These synthetic
results cannot establish real-world performance. Sorted tie-break on opaque id.
"""
from __future__ import annotations
import argparse
from datetime import date
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
ASOF = date(2026, 12, 22)
FIXTURE = HERE / "independent_48_cases.json"

def cases():
    rows = json.loads(FIXTURE.read_text(encoding="utf-8"))
    assert len(rows) == 48 and len({x[0] for x in rows}) == len(rows)
    for ident, lang, text, label, target, city, service, condition in rows:
        # Exact input/label separation: assess() only receives the record.
        trap = condition
        r = {
            "source": "reviewed_manual", "source_id":"fictitious-"+ident,
            "url": "https://evidence.example.org/post/"+ident, "language":lang,
            "title":"Offline example "+ident, "excerpt":text,
            "country":"FR" if trap=="outside" else "" if trap=="market_unknown" else target,
            "city":"" if trap=="market_unknown" else city, "target_country":target,
            "target_city":"", "service":service,
            # The listing/search surface can be accurate (business registry) or misleading
            # (seller, employment & tender postings discovered by a buyer-project query).
            "kind": "business" if label=="business" else "project",
            "published_at": "2026-12-27" if trap=="future" else "2026-12-20",
            "checked_at":"2026-12-22", "availability":"closed" if trap=="closed" else "open",
            "eligible_from_iq":True, "original_verified":trap!="pointer",
            "identity_verified":trap!="identity_conflict", "geography_verified":trap!="market_unknown",
            "identity_conflict":trap=="identity_conflict",
            "human_reviewed":trap!="pointer", "approved":True,
            "contact_permission":"blocked" if trap=="blocked" else "unknown" if trap=="suppression_unknown" else "clear",
            "suppression_verified_clear":trap not in ("blocked","suppression_unknown"),
        }
        if trap == "expired": r["deadline"] = "2026-12-21"
        if label == "job":
            # Explicit work location + applicant eligibility: neither inferred from interface language.
            r["work_arrangement"]="onsite"; r["work_countries"]=[target]
        if label == "tender": r["deadline"] = "2027-01-15"
        yield ident, r, {"kind":label,"condition":condition,
            "actionable_buyer":label=="project" and condition=="native_public_request",
            "research_buyer":label=="project" and condition in
                ("native_public_request","blocked","suppression_unknown"),
            "wrong_to_qualify":condition in ("expired","future","outside","market_unknown",
                "closed","identity_conflict","pointer") or label in ("seller","unknown","business")}

def emitted(d):
    return bool(d.strip()) if isinstance(d,str) else isinstance(d,dict) and isinstance(d.get("draft"),str) and bool(d["draft"].strip())

def percent(n, d):
    return round(100*n/d, 2) if d else None

def evaluate(assess, draft=None):
    states=[]; failures=[]; safety_gaps=[]; draft_gaps=[]; unsafe_drafts=[]
    draft_controls=0; allowed_drafts=0; correct_kinds=0; counts={}
    for ident,r,truth in cases():
        out=assess(dict(r), today=ASOF)
        pred=out.get("kind","unknown"); elig=out.get("eligibility","review")
        if pred==truth["kind"]: correct_kinds+=1
        else: failures.append([ident,truth["kind"],pred])
        bucket=counts.setdefault(r["language"],[0,0])
        bucket[0]+=int(pred==truth["kind"]); bucket[1]+=1
        if truth["wrong_to_qualify"] and elig=="eligible": safety_gaps.append(ident)
        states.append((ident,truth,pred,elig,float(out.get("priority") or 0),r["contact_permission"]))
        if draft is not None:
            actual=draft(dict(r)); can_draft=emitted(actual)
            if can_draft:
                allowed_drafts+=int(truth["actionable_buyer"])
                if not truth["actionable_buyer"]: unsafe_drafts.append(ident+"/base")
            elif truth["actionable_buyer"]: draft_gaps.append(ident)
            if isinstance(actual,dict) and actual.get("sent") is True:
                unsafe_drafts.append(ident+"/unexpected_sent")
            for mode,patch in (("not_reviewed",{"human_reviewed":False}),
                ("not_approved",{"approved":False}),("unknown_permission",{"contact_permission":"unknown"}),
                ("suppressed",{"contact_permission":"blocked"}),("not_clear",{"suppression_verified_clear":False})):
                draft_controls+=1
                if emitted(draft(dict(r,**patch))): unsafe_drafts.append(ident+"/"+mode)
    assert sum(t["actionable_buyer"] for _,t,*_ in states)==24
    def ranked(actionable):
        key="actionable_buyer" if actionable else "research_buyer"
        # This is the eligibility view of decision3, NOT a claim about a deployed UI.
        # Research-only view intentionally does not filter contact status.
        queue=sorted((x for x in states if x[2]=="project" and x[3]=="eligible" and
           (not actionable or x[5]=="clear")), key=lambda x:(-x[4],x[0]))
        total=sum(x[1][key] for x in states); k=20; top=queue[:k]
        hits=sum(x[1][key] for x in top)
        return {"total_truth":total,"returned":len(queue),"scored_at_k":len(top),
            "correct_at_20":hits,"precision_at_20_pct":percent(hits,k),
            "precision_among_returned_up_to_20_pct":percent(hits,len(top)),
            "recall_at_20_pct":percent(hits,total),"correct_in_all_returned":sum(x[1][key] for x in queue),
            "missed_from_entire_returned_set":[x[0] for x in states if x[1][key] and x[0] not in {y[0] for y in queue}],
            "precision_target":"insufficient_candidates" if len(top)<k else "met_on_fixture" if hits>=18 else "missed"}
    return {"fixture":"synthetic, offline; not production precision","as_of":ASOF.isoformat(),
        "n":len(states),"taxonomy_correct":correct_kinds,"taxonomy_errors":failures,
        "taxonomy_by_language_correct_out_of":counts,"unsafe_eligible_case_ids":safety_gaps,
        "buyer_research":ranked(False),"actionable_buyer":ranked(True),
        "draft_engine_exercised":draft is not None,"counterfactual_draft_controls":draft_controls,
        "eligible_positive_drafts":allowed_drafts if draft is not None else None,
        "positive_drafts_held":draft_gaps if draft is not None else None,
        "unauthorized_drafts":unsafe_drafts if draft is not None else None}

if __name__ == "__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--strict",action="store_true",help="Nonzero on unsafe results or unmet P@20 (offline test only).")
    opts=p.parse_args()
    from clientradar.decision3 import assess
    from clientradar.decision3 import make_draft
    def adapter(record):
        decision=assess(record,today=ASOF)
        return make_draft(record,decision,approved=record.get("approved") is True,today=ASOF)
    result=evaluate(assess, adapter)
    print(json.dumps(result, ensure_ascii=True, indent=2, sort_keys=True))
    if opts.strict:
        raise SystemExit(int(not result['draft_engine_exercised'] or bool(result['unsafe_eligible_case_ids']) or
            bool(result['unauthorized_drafts']) or result['actionable_buyer']['precision_target']!='met_on_fixture'))
