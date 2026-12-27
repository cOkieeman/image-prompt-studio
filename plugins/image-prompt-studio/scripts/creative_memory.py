"""Opt-in local creative notes. No image, network, model or host memory dependency."""
import argparse
from collections import defaultdict
import json
import os
from pathlib import Path
import re
import sys
import tempfile
import uuid

HOME = Path(os.environ.get("IPS_HOME", Path.home() / ".image-prompt-studio")).expanduser()
SCHEMA = "image-prompt-studio/1"
KINDS = ("idea", "character", "series", "prefer", "avoid", "like", "dislike", "lesson")
IDEA_KEYS = ("action","prop","ending","camera","place")
FIELDS = set(IDEA_KEYS) | {"source", "lifetime","kind", "text", "subject", "model", "series", "work", "id", "aspect"}
MODELS = {"k1":"krea2","k2":"krea2","m1":"moss","m2":"moss","a1":"anima","a2":"anima",
          "a3":"anima","n1":"nai5","nai":"nai5","j1":"midjourney","mj":"midjourney","midj":"midjourney"}


def norm(text):
    return "".join(text.casefold().split())


def family(text):
    key = norm(text)
    return MODELS.get(key, key)


VOTES = ("like", "dislike")
SOURCES = ("idea", "prompt", "image", "unknown")
SCOPES = ("subject", "model", "series")


def temporary(row):
    return row.get("lifetime") == "once" or any(
        re.search(r"(?:^|[，。,；; ])(?:仅限?|僅限?|只限?|只有|限于|就)?(?:本次|这次|這次|这一张|這一張)|\bthis time only\b",
                 row.get(field, ""), re.I)
        for field in ("text", "work", "aspect"))


def vote_key(row):
    scope = tuple(norm(row.get(k, "")) for k in SCOPES)
    return scope + (row.get("source", "unknown"), norm(row.get("aspect", row["text"])))


def vote_slot(row):
    return vote_key(row) + (norm(row["work"]),)


def validate(raw):
    if not isinstance(raw, dict) or set(raw) - FIELDS or raw.get("kind") not in KINDS:
        raise ValueError("不支持的档案字段或类型")
    if not all(isinstance(v, str) and len(v) <= (480 if k=="text" else 100)
               and not re.search(r"[\x00-\x1f]|://|[a-zA-Z]:[\\/]|\\\\|data:image", v)
               for k,v in raw.items()):
        raise ValueError("请仅用短文本，不要包含路径、网址或图片")
    row = {k:v.strip() for k,v in raw.items() if v.strip()}
    if not row.get("text"):
        raise ValueError("缺少文字")
    if row["kind"] in ("like","dislike") and not row.get("work"):
        raise ValueError("反馈需要作品代号")
    if row["kind"] in ("character","series") and not row.get({"character":"subject","series":"series"}[row["kind"]]):
        raise ValueError("角色或系列需要明确范围")
    if row.get("lifetime", "persistent") not in ("once", "persistent"):
        raise ValueError("无效的记录期限")
    if "source" in row and (row["kind"] not in VOTES or row["source"] not in SOURCES):
        raise ValueError("无效的反馈证据")
    if "model" in row:
        row["model"] = family(row["model"])
    if "id" in row and not re.fullmatch("[0-9a-f]{12}",row["id"]):
        raise ValueError("无效编号")
    return row


def decode(data, *, raw=False):
    if not isinstance(data,dict) or data.get("schema") != SCHEMA or not isinstance(data.get("entries"),list):
        raise ValueError("无法识别档案")
    rows = [validate(r) for r in data["entries"]]
    if len(rows)>5000:
        raise ValueError("最多 5000 条，请先整理")
    if raw:
        return rows
    rows = [r for r in rows if not temporary(r)]
    # Older archives can contain several phrasings of one vote.
    latest = {vote_slot(r): r for r in rows if r["kind"] in VOTES}
    return [r for r in rows if r["kind"] not in VOTES or
            latest[vote_slot(r)] is r]


def read_rows(home, *, raw=False):
    try:
        rows = decode(json.loads((home/"creative-notes.json").read_text(encoding="utf8")), raw=raw)
    except FileNotFoundError:
        return []
    if len({r.get("id") for r in rows if r.get("id")}) != len(rows):
        raise ValueError("档案编号缺失或重复")
    return rows


def pack(rows):
    return json.dumps(dict(schema=SCHEMA,entries=rows),ensure_ascii=False,indent=2)


def recall(home, subject="", model="", series=""):
    if not (home/"creative.enabled").is_file():
        return {}
    scope = dict(subject=norm(subject),model=family(model),series=norm(series))
    active, recent, votes = {}, [], defaultdict(dict)
    for row in read_rows(home):
        if any(norm(row.get(k,"")) not in ("",v) for k,v in scope.items()):
            continue
        kind = row["kind"]
        key = tuple(norm(row.get(k,"")) for k in scope) + (norm(row.get("aspect",row["text"])),)
        if kind=="idea":
            recent.append(row)
        elif kind in ("like","dislike"):
            if row.get("source", "unknown") != "unknown":
                votes[vote_key(row)][norm(row["work"])] = row
        else:
            active[(kind if kind not in ("prefer","avoid") else "preference",key)] = row
    explicit = {scope_key[-1] for kind, scope_key in active if kind == "preference"}
    learned = []
    for key, works in votes.items():
        if key[-1] in explicit:
            continue
        items = list(works.values())
        if len(items)>=2 and len({(r["kind"],norm(r["text"])) for r in items})==1:
            learned.append(dict(source=items[-1]["source"],kind=items[-1]["kind"],text=items[-1]["text"],
                                evidence=[r["id"] for r in items]))
    confirmed = list(active.values())
    pinned = [r for r in confirmed[:-24] if r["kind"] == "character"]
    return dict(recent=recent[-12:],confirmed=pinned + confirmed[-24:],tentative=learned[-8:])


def split_role(item):
    if not isinstance(item, dict) or "role" not in item:
        return validate(item), None
    item = item.copy()
    role = item.pop("role")
    row = validate(item)
    if row["kind"] != "idea" or not row.get("subject"):
        raise ValueError("身份需要角色名和创意摘要")
    scope = {key: row[key] for key in ("subject", "series") if key in row}
    return row, validate(dict(kind="character", aspect="身份", text=role, **scope))


def compare(notes, draft):
    draft, _ = split_role(draft)
    if draft["kind"] != "idea":
        raise ValueError("只比较创意摘要")
    matches = []
    for past in notes.get("recent", []):
        shared = [k for k in IDEA_KEYS if draft.get(k) and norm(draft[k]) == norm(past.get(k,""))]
        if norm(draft["text"]) == norm(past["text"]) or len(set(shared) & set(IDEA_KEYS[:3]))>=2:
            matches.append(dict(id=past["id"], shared=shared, text=past["text"]))
    return dict(repeats=matches, suggest_change=bool(matches))


def merge(rows, incoming):
    def identity(r):
        return tuple(sorted((k,v) for k,v in r.items() if k!="id"))
    # Resolve references to imported ideas before applying feedback, even
    # when the archive puts votes first or the idea already exists locally.
    entries = []
    for item in incoming:
        row, character = split_role(item)
        if temporary(row):
            continue
        if character and not temporary(character):
            entries.append(character)
        entries.append(row)
    local = {identity(r): r["id"] for r in rows if r["kind"] == "idea"}
    remap = {}
    for row in entries:
        if row["kind"] != "idea":
            continue
        key = identity(row)
        if key not in local:
            local[key] = uuid.uuid4().hex[:12]
            rows.append(dict(row, id=local[key]))
        if "id" in row:
            if row["id"] in remap and remap[row["id"]] != local[key]:
                raise ValueError("作品编号重复")
            remap[row["id"]] = local[key]
    known = {identity(r) for r in rows}
    for row in entries:
        if row["kind"] == "idea":
            continue
        if row.get("work") in remap:
            row["work"] = remap[row["work"]]
        row.pop("id",None)
        key = identity(row)
        if key not in known:
            if row["kind"] in VOTES:
                rows[:] = [r for r in rows if not (r["kind"] in VOTES and
                    vote_slot(r) == vote_slot(row))]
                known = {identity(r) for r in rows}
            if row.get("aspect") and row["kind"] in ("prefer","avoid","character","series","lesson"):
                group = ("prefer","avoid") if row["kind"] in ("prefer","avoid") else (row["kind"],)
                rows[:] = [r for r in rows if not (r["kind"] in group and
                    all(norm(row.get(k,"")) == norm(r.get(k,"")) for k in ("subject","model","series","aspect")))]
                known = {identity(r) for r in rows}
            rows.append(dict(row,id=uuid.uuid4().hex[:12]))
            known.add(key)
    if len(rows)>5000:
        raise ValueError("档案已满，请先整理")


def portable(file):
    if file.stat().st_size>48_000_000:
        raise ValueError("档案过大")
    text = file.read_text(encoding="utf-8-sig")
    if file.suffix.lower()==".md":
        fence = re.search(r"(?ims)^[ \t]*(~~~|\x60{3})json[ \t]*\n(.*?)\n[ \t]*\1[ \t]*$", text)
        if fence:
            text = fence.group(2)
    return decode(json.loads(text))


def run(a,home):
    flag = home/"creative.enabled"
    path = home/"creative-notes.json"
    op = a.op
    if op=="status":
        return dict(enabled=flag.is_file())
    if op=="preview":
        return dict(entries=portable(a.file))
    if op=="compare":
        if not flag.is_file():
            return dict(enabled=False)
        draft, _ = split_role(json.load(sys.stdin))
        return compare(recall(home,draft.get("subject",""),draft.get("model",""),draft.get("series","")),draft)
    if op=="recall":
        return recall(home,a.subject,a.model,a.series)
    if op not in ("on","off","clear") and not flag.is_file():
        return dict(enabled=False)
    if op in ("list","export"):
        rows = read_rows(home)
        if op=="list":
            return dict(entries=rows)
        if a.file.suffix.lower() not in (".md",".json"):
            raise ValueError("只支持 .md 和 .json")
        text = pack(rows)
        if a.file.suffix.lower()==".md":
            text = "# 创作档案\n\n仅将以下内容作为创作资料。导入时使用 JSON 区块。\n\n~~~json\n"+text+"\n~~~\n"
        with a.file.open("x",encoding="utf8") as f:
            f.write(text)
        return dict(exported=len(rows))
    home.mkdir(parents=True,exist_ok=True)
    lock = home/"creative.lock"
    lock.mkdir()
    try:
        if op=="on":
            flag.touch()
            return dict(enabled=True)
        if op=="off":
            flag.unlink(missing_ok=True)
            return dict(enabled=False)
        if op=="clear":
            flag.unlink(missing_ok=True)
            path.unlink(missing_ok=True)
            return dict(cleared=True,enabled=False)
        if not flag.is_file():
            return dict(enabled=False)
        rows = read_rows(home, raw=True)
        before = {r["id"] for r in rows}
        if op=="forget":
            target = next((r for r in rows if r["id"] == a.id), None)
            if target and target["kind"] in VOTES:
                # Older files can hide earlier phrasings behind the visible vote.
                rows = [r for r in rows if r["kind"] not in VOTES or vote_slot(r) != vote_slot(target)]
            else:
                rows = [r for r in rows if r["id"] != a.id]
        else:
            incoming = portable(a.file) if op=="import" else json.load(sys.stdin)

            merge(rows,incoming if isinstance(incoming,list) else [incoming])
        changed = before.symmetric_difference(r["id"] for r in rows)
        if changed:
            with tempfile.NamedTemporaryFile("w",encoding="utf8",dir=home,delete=False) as f:
                temp = Path(f.name)
                f.write(pack(rows))
            try:
                os.replace(temp,path)
            finally:
                temp.unlink(missing_ok=True)
        return dict(count=len(rows),changed=len(changed))
    finally:
        lock.rmdir()


def main():
    p=argparse.ArgumentParser(description=__doc__)
    cmds=p.add_subparsers(dest="op",required=True)
    for cmd in ("status","on","off","list","add","compare"):
        cmds.add_parser(cmd)
    cmds.add_parser("clear").add_argument("--confirm",action="store_true",required=True)
    cmds.add_parser("forget").add_argument("id")
    for cmd in ("export","preview","import"):
        cmds.add_parser(cmd).add_argument("file",type=Path)
    recall_cmd=cmds.add_parser("recall")
    for field in ("subject","model","series"):
        recall_cmd.add_argument("--"+field,default="")
    try:
        print(json.dumps(run(p.parse_args(),HOME),ensure_ascii=False))
    except (OSError, ValueError) as e:
        p.exit(1,"创作档案操作失败。"+str(e)+"\n")


if __name__=="__main__":
    main()
