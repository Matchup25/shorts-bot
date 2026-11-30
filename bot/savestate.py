"""Save a JSON history list back to GitHub even when another workflow changed it in the meantime.

Several workflows (news Shorts, World Explained, stories) add records to the same files at nearly the same time;
a plain rebase then stops on a conflict and the record is lost. This merges the lists instead.

  python -m bot.savestate merge MINE.json data/ig_history.json   (adds MINE's records missing from the file)
"""
import json
import sys


def _key(rec: dict) -> str:
    for k in ("media_id", "video_id", "permalink"):
        if rec.get(k):
            return f"{k}:{rec[k]}"
    return json.dumps({k: rec.get(k) for k in ("slot", "title", "date")}, sort_keys=True)


def merge(mine_path: str, target_path: str) -> int:
    with open(mine_path, encoding="utf-8") as fh:
        mine = json.load(fh)
    try:
        with open(target_path, encoding="utf-8") as fh:
            theirs = json.load(fh)
    except FileNotFoundError:
        theirs = []
    known = {_key(r): i for i, r in enumerate(theirs)}
    added = 0
    for rec in mine:
        k = _key(rec)
        if k in known:
            theirs[known[k]] = {**theirs[known[k]], **rec}   # keep the newest details (e.g. stats)
        else:
            theirs.append(rec)
            known[k] = len(theirs) - 1
            added += 1
    theirs.sort(key=lambda r: str(r.get("date") or r.get("slot") or ""))
    with open(target_path, "w", encoding="utf-8") as fh:
        json.dump(theirs[-500:], fh, indent=1, ensure_ascii=False)
    print(f"{target_path}: {added} new record(s) merged")
    return added


if __name__ == "__main__":
    if len(sys.argv) == 4 and sys.argv[1] == "merge":
        merge(sys.argv[2], sys.argv[3])
    else:
        sys.exit(__doc__)
