"""A count-based SID retriever with a fixed code list and two within-code priors."""
import argparse
import json
import math
from collections import Counter, defaultdict
from statistics import NormalDist
from pathlib import Path

import numpy as np
import pyarrow as pa
import pyarrow.csv as pc
from kuaisar_days import ROOT, af, at, restrict, refit, co
from joint_scores import score, target_changes


def clicked(folder, role, m):
    if role == "search":
        source, stamp, context, label = "src_inter.csv", "search_session_timestamp", "keyword", "click_cnt"
    else:
        source, stamp, context, label = "rec_inter.csv", "timestamp", "user_id", "click"
    fields = {"user_id":pa.int64(), "item_id":pa.int64(), stamp:pa.float64(), label:pa.int64()}
    if role == "search":
        fields[context] = pa.string()
    reader = pc.open_csv(folder / source,
        read_options=pc.ReadOptions(use_threads=False, block_size=8000000),
        convert_options=pc.ConvertOptions(column_types=fields, include_columns=list(fields)))
    ids = np.array(m.items, dtype=np.int64)
    for b in reader:
        if any(x.null_count for x in b.columns):
            raise ValueError("Missing fields in click history")
        hit = (b[label].to_numpy() > 0) & (b[stamp].to_numpy() < at(31))
        b = b.filter(pa.array(hit))
        items = b["item_id"].to_numpy()
        i = np.searchsorted(ids, items).clip(0, len(ids)-1)
        i[ids[i] != items] = -1
        yield i, b["user_id"].to_numpy(), b[stamp].to_numpy(), b[context].to_numpy(zero_copy_only=False)


def codes(hist, marginal, popular):
    # Every code outside this union has zero context count and ranks below the first 50.
    pool = set(popular).union(hist)
    mass = sum(hist.values()) + 1
    p = {g: (hist[g] + marginal[g]) / mass for g in pool}
    return [(g, p[g]) for g in sorted(p, key=lambda g: (-p[g], g))[:50]]


def top_ten(logscores):
    """Expected Hit and NDCG for each target including ties across the cutoff."""
    groups = defaultdict(list)
    for i, value in logscores.items():
        groups[value].append(i)
    result, rank = {}, 1
    for value in sorted(groups, reverse=True):
        tied = groups[value]
        end = min(rank + len(tied), 11)
        dcg = math.fsum(1 / math.log2(k+1) for k in range(rank, end))
        for i in tied:
            result[i] = ((end-rank)/len(tied), dcg/len(tied))
        rank += len(tied)
        if rank > 10:
            break
    return result


def shortlist(members, logs):
    # More than ten strictly better siblings rule out a top-10 slot for any code score.
    # Retain all ties and near-ties at the boundary.
    result = {}
    for g, ids in members.items():
        if len(ids) <= 10:
            result[g] = ids
            continue
        cut = [sorted((p[i] for i in ids), reverse=True)[9] for p in logs]
        result[g] = [i for i in ids if any(p[i] >= t-1e-10 for p,t in zip(logs,cut))]
    return result


def rank(beam, members, logpriors):
    codes = [(members[g],math.log(p)) for g,p in beam]
    return [top_ten({i:lp + dist[i] for group,lp in codes for i in group})
            for dist in logpriors]


def evaluate(folder):
    m, encode = restrict(folder)
    fit = co.meta(co.cached_fit(encode(0, at(28,20)), encode(at(28,20),at(29)),m))
    previous = json.loads((ROOT / "reports/comparisons/kuaisar_days.json").read_text())
    for kind in ("blind","aware"):
        for name in ("alpha","beta","kind"):
            if fit[kind].get(name) != previous["choices"][kind].get(name):
                raise ValueError("Unexpected estimator")
    members = defaultdict(list)
    for i,g in enumerate(m.group):
        members[int(g)].append(i)
    priors = {day:refit(encode(0, at(day)),m,fit) for day in (29,30)}
    by_user = defaultdict(lambda: np.zeros((2,3)))
    by_catalog_user = defaultdict(lambda: np.zeros((2,3)))
    changes = defaultdict(list)
    sums = defaultdict(lambda: np.zeros(5))
    cross_checks = 0
    for r, role in enumerate(af.ROLES):
        hist = {d:defaultdict(Counter) for d in (29,30)}
        tests = {d:defaultdict(list) for d in hist}
        for ids, users, times, keys in clicked(folder,role,m):
            for day in hist:
                earlier = (times < at(day)) & (ids >= 0)
                for k,g in zip(keys[earlier], m.group[ids[earlier]]):
                    hist[day][k][int(g)] += 1
                inside = (times >= at(day)) & (times < at(day+1))
                u, count = np.unique(users[inside], return_counts=True)
                for user,n in zip(u,count):
                    by_user[int(user)][r,0] += n
                sums[role,day,"all"][0] += int(inside.sum())
                keep = inside & (ids >= 0)
                for i,u,k in zip(ids[keep],users[keep],keys[keep]):
                    tests[day][k].append((int(i),int(u)))
        for day in hist:
            prior = [priors[day][x]["probabilities"][r] for x in ("blind","aware")]
            logs = [[math.log(x) for x in p] for p in prior]
            counts = np.full(len(m.sizes), 1/len(m.sizes))
            for c in hist[day].values():
                for g,n in c.items():
                    counts[g] += n
            marginal = counts / counts.sum()
            popular = np.argsort(-marginal, kind="stable")[:50].tolist()
            fallback = codes(Counter(),marginal,popular)
            compact = shortlist(members,logs)
            default = rank(fallback,compact,logs)
            checked = 0
            for context, test in tests[day].items():
                history = hist[day].get(context)
                beam = codes(history,marginal,popular) if history else fallback
                covered = {g for g,_ in beam}
                # Look up the already selected codes. No target enters candidate selection.
                top = rank(beam,compact,logs) if history else default
                ranking_changed = top[0] != top[1]
                for i,u in test:
                    ph,pn = top[0].get(i,(0.,0.))
                    th,tn = top[1].get(i,(0.,0.))
                    in_beam = m.group[i] in covered
                    if in_beam and checked < 25:
                        row = dict(task=role,target=str(i),codes=[dict(id=str(g),logp=math.log(p),
                            members=[dict(id=str(j),pool=prior[0][j],task=prior[1][j]) for j in members[g]])
                            for g,p in beam])
                        ref = score(row,10)
                        np.testing.assert_allclose([ph,pn,th,tn], [*ref["pool"],*ref["task"]],atol=1e-12,rtol=0)
                        checked += 1
                    by_user[u][r,1:] += (th-ph,tn-pn)
                    v = np.array([1.,ph,pn,th,tn])
                    sums[role,day,"all"][1:] += v[1:]
                    sums[role,day,"catalog"] += v
                    by_catalog_user[u][r] += (1,th-ph,tn-pn)
                    if ranking_changed:
                        sums[role,day,"different_top10"] += v
                    if m.collision[i]:
                        sums[role,day,"shared"] += v
                    if in_beam:
                        sums[role,day,"beam"] += v
                    if (ph,pn)!=(th,tn):
                        changes[role].append(((ph, pn), (th, tn)))
                        sums[role,day,"changed"] += v
            cross_checks += checked
    def report(v):
        n,ph,pn,th,tn = v
        return dict(events=int(n), hit=dict(pool=ph/n,task=th/n,delta=(th-ph)/n),
                    ndcg=dict(pool=pn/n,task=tn/n,delta=(tn-pn)/n)) if n else {"events":0}
    daily, combined = {}, {}
    for role in af.ROLES:
        for day in (29,30):
            daily[f"{role}-{day}"] = {k:report(sums[role,day,k])
                                      for k in ("all","catalog","shared","beam","changed","different_top10")}
        combined[role] = {k:report(sums[role,29,k]+sums[role,30,k]) for k in daily[f"{role}-29"]}
    # First-order influence for the two equal-weighted task means, clustered over days and roles.
    def summarize(records, subset):
        a = np.stack(list(records.values()))
        total = a.sum(axis=0)
        means = total[:,1:] / total[:,0,None]
        influence = ((a[:,:,1:] - a[:,:,:1]*means) / total[:,0,None]).mean(axis=1)
        se = np.sqrt((influence**2).sum(axis=0) * len(a)/(len(a)-1))
        q = NormalDist().inv_cdf(1-.05/4)
        macro = {}
        for i,name in enumerate(("hit","ndcg")):
            v = {k:sum(combined[r][subset][name][k] for r in af.ROLES)/2 for k in ("pool","task","delta")}
            delta = v["delta"]
            np.testing.assert_allclose(delta, means[:,i].mean(), atol=1e-12)
            macro[name] = dict(**v,se=se[i],family95=[delta-q*se[i],delta+q*se[i]])
        return macro
    macro = summarize(by_user, "all")
    conditional = summarize(by_catalog_user, "catalog")
    return dict(target_changes={r: target_changes(changes[r]) for r in af.ROLES},
                eligible_items=len(m.items),users=len(by_user),catalog_users=len(by_catalog_user),catalog_macro=conditional,checks=cross_checks,beam_size=50,
                k=10,unit="positive click row",choices=fit,daily=daily,combined=combined,macro=macro)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder",type=Path)
    print(json.dumps(evaluate(parser.parse_args().folder),indent=2,allow_nan=False))
