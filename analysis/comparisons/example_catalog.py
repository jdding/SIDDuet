"""Write a tiny, invented, two-task example. No external files needed."""
import argparse
import csv
import json
from pathlib import Path


def create(out):
    out.mkdir(parents=True, exist_ok=False)
    with (out / "map.csv").open("w", newline="") as fp:
        w = csv.writer(fp)
        w.writerow(["item_id","sid"])
        for i,item in enumerate("abcdef"):
            w.writerow([item,json.dumps([i//3,i])])
    for split, time in [("train",1), ("validation",2), ("audit",2)]:
        with (out / (split + ".jsonl")).open("w") as fp:
            for u in range(24):
                for r,role in enumerate(["search","rec"]):
                    seq = ["a","a","b","d","de","d","ac","f"] if not r else ["b","b","d","e","ab","e","b","e"]
                    if split != "train":
                        seq = ["a","b","c","a","b","df","de","d"] if not r else ["b","b","b","f","e","e","e","e"]
                    row = dict(split=split,user_hash=f"{split}-{u}",request_hash=f"{split}-{u}-{r}",
                        role=role,timestamp_start=time,timestamp_end=time,exposed_item_ids=list(seq[u%8]))
                    print(json.dumps(row),file=fp)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("out",type=Path)
    create(parser.parse_args().out)
