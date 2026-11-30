"""Matched cross-concept SSR benchmark; adapted, not an exact paper replay.

The unit is one human respondent or one independent generated profile.
No private source data is bundled, and no score promotes a simulation grade.
"""
from __future__ import annotations

import argparse
import json
import math
import random
import statistics as st
from pathlib import Path

from simulation.evaluation import _normalize, ks_similarity, tvd


def mean_pmf(rows):
    return [st.mean(row[i] for row in rows) for i in range(5)]


def human_pmf(ratings):
    return [ratings.count(i)/len(ratings) for i in range(1,6)]


def expected(p):
    return math.fsum((i+1)*v for i,v in enumerate(p))


def correlation(a,b):
    if len(set(a))<2 or len(set(b))<2:
        return None
    return st.correlation(a,b)


def benchmark(request):
    design=request["design"]
    for field in ("human_collection_and_use_permitted","holdout_isolated",
                  "anchors_and_model_frozen","independent_units_attested",
                  "same_construct_and_stimulus_per_concept"):
        if design.get(field) is not True:
            raise ValueError("Missing design attestation: "+field)
    for field in ("construct","anchor_version","model_version","population","provenance"):
        if not isinstance(design.get(field),str) or not design[field].strip():
            raise ValueError("Missing metadata: "+field)
    concepts=request["concepts"]
    if not isinstance(concepts,list) or len(concepts)<3:
        raise ValueError("At least three held-out concepts required")
    cohort_design=request.get("cohort_design","FIXED_SIZE")
    if cohort_design not in ("FIXED_SIZE","PER_CONCEPT_HALF"):
        raise ValueError("Unknown cohort design")
    size=request.get("split_size")
    if cohort_design=="PER_CONCEPT_HALF" and size is not None:
        raise ValueError("Per-concept half design must not declare a common split size")
    draws=request["draws"]
    seed=request["seed"]
    if ((cohort_design=="FIXED_SIZE" and (type(size) is not int or size<2))
            or type(draws) is not int
            or not 1<=draws<=20000 or type(seed) is not int):
        raise ValueError("Declare split size >=2, 1..20000 draws and integer seed")
    ids=set()
    units=set()
    data=[]
    for concept in sorted(concepts,key=lambda c:c["concept_id"]):
        cid=concept["concept_id"]
        if not isinstance(cid,str) or not cid or cid in ids:
            raise ValueError("Unique concept IDs required")
        ids.add(cid)
        humans=[]
        models=[]
        for row in sorted(concept["human"],key=lambda r:r["unit_id"]):
            uid=row["unit_id"]
            rating=row["rating"]
            if not isinstance(uid,str) or not uid or uid in units:
                raise ValueError("Independent globally unique unit IDs required; "
                                 "repeated-person design unsupported")
            if type(rating) is not int or not 1<=rating<=5:
                raise ValueError("Human rating must be integer 1..5")
            units.add(uid)
            humans.append(rating)
        for row in sorted(concept["synthetic"],key=lambda r:r["unit_id"]):
            uid=row["unit_id"]
            if not isinstance(uid,str) or not uid or uid in units:
                raise ValueError("Independent globally unique generated IDs required")
            units.add(uid)
            models.append(_normalize(row["rating_probabilities"]))
        split_n=len(humans)//2 if cohort_design=="PER_CONCEPT_HALF" else size
        if split_n<2 or len(humans)<2*split_n or len(models)<split_n:
            raise ValueError("Need >=2*split_size human and >=split_size synthetic "
                             "units per concept")
        data.append((cid,humans,models,split_n))
    by_concept=[]
    for cid,h,p,split_n in data:
        hp=human_pmf(h)
        mp=mean_pmf(p)
        cosine=(math.fsum(x*y for x,y in zip(hp,mp,strict=True))
                / (math.hypot(*hp)*math.hypot(*mp)))
        by_concept.append({"concept_id":cid,"n_human":len(h),"n_synthetic":len(p),
                           "cohort_size":split_n,
                           "human_pmf":hp,"synthetic_pmf":mp,"human_mean":expected(hp),
                           "synthetic_mean":expected(mp),"ks_similarity":ks_similarity(mp,hp),
                           "tvd":tvd(mp,hp),"distribution_cosine":cosine})
    rng=random.Random(seed)
    hh=[]
    hs=[]
    invalid=0
    for _ in range(draws):
        a,b,m=[],[],[]
        for _,h,p,split_n in data:
            # Disjoint human halves, equal-sized synthetic cohort; use PMF means,
            # not categorical draws. This is a declared adaptation.
            picked=rng.sample(h,2*split_n)
            a.append(st.mean(picked[:split_n]))
            b.append(st.mean(picked[split_n:]))
            m.append(expected(mean_pmf(rng.sample(p,split_n))))
        x,y=correlation(a,b),correlation(a,m)
        if x is None or y is None:
            invalid+=1
        else:
            hh.append(x)
            hs.append(y)
    denominator=st.mean(hh) if hh else None
    numerator=st.mean(hs) if hs else None
    return {"by_concept":by_concept,
            "mean_ks_similarity":st.mean(r["ks_similarity"] for r in by_concept),
            "mean_tvd":st.mean(r["tvd"] for r in by_concept),
            "mean_distribution_cosine":st.mean(r["distribution_cosine"] for r in by_concept),
            "concept_mean_pearson":correlation([r["human_mean"] for r in by_concept],
                                              [r["synthetic_mean"] for r in by_concept]),
            "mean_human_human_split_correlation":denominator,
            "mean_human_synthetic_split_correlation":numerator,
            "split_half_attainment":(numerator/denominator
                                     if denominator is not None and denominator>0 else None),
            "draws":draws,"valid_draws":len(hh),"undefined_draws":invalid,
            "seed":seed,"split_size":size,"cohort_design":cohort_design,
            "odd_human_rule":"Randomly omit one per draw when using PER_CONCEPT_HALF",
            "method":"MATCHED_COHORT_EXPECTED_RATING_SPLIT_HALF_ADAPTATION",
            "validation_status":"HOLDOUT_ATTESTED_NOT_INDEPENDENTLY_VERIFIED",
            "grade_promotion":False,
            "limitations":["Per-concept half design follows Appendix A.3 cohort sizing; "
                           "odd counts use an explicit adaptation. "
                           "Ratio of average correlations, not individual accuracy "
                           "or a longitudinal retest.",
                           "Undefined draws excluded jointly; denominator near zero "
                           "makes attainment unstable.",
                           "Independent units within and across concepts required; "
                           "repeated or clustered designs unsupported.",
                           "Stated ordinal response fidelity does not establish purchases "
                           "or intervention effects."]}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input",type=Path)
    parser.add_argument("output",type=Path)
    args=parser.parse_args()
    result=benchmark(json.loads(args.input.read_text(encoding="utf-8")))
    with args.output.open("x",encoding="utf-8") as out:
        json.dump(result,out,indent=2,allow_nan=False)
        out.write("\n")


if __name__=="__main__":
    main()
