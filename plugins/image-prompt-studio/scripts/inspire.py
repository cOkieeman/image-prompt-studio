"""Read approved local sources and optionally verify a public catalog entry."""
import argparse
from collections import defaultdict
from contextlib import closing
import heapq
import json
import os
from pathlib import Path
import re
import sqlite3
import tempfile
import subprocess
import sys

HOME = Path(os.environ.get("IPS_HOME", Path.home() / ".image-prompt-studio")).expanduser()
CACHE = HOME / "index-v1.json"
SOURCES = ("loras", "recipes", "wildcard", "hub", "raf", "nai", "evaluator", "mounts", "catalog")


def connections(home):
    file = home / "connections-v1.json"
    if not file.is_file():
        return {}
    data = read(file)
    if not isinstance(data, dict) or data.get("version") != 1 or not isinstance(data.get("approved"), dict):
        raise ValueError("invalid connections")
    return {k: v["path"] for k, v in data["approved"].items() if k in SOURCES
            and isinstance(v, dict) and v.get("origin") == "user" and isinstance(v.get("path"), str)
            and Path(v["path"]).is_absolute()}


def legacy(home):
    file = home / "sources.json"
    if not file.is_file():
        return {}
    old = read(file)
    if not isinstance(old, dict):
        raise ValueError("invalid sources.json")
    return {k: v for k,v in old.items() if k in SOURCES and isinstance(v,str) and v}


def settings(home, overrides):
    try:
        data = connections(home)
    except (OSError, ValueError, TypeError):
        return {}, "invalid connections-v1.json"
    return {k: Path(overrides.get(k) or data[k]).expanduser().absolute() for k in SOURCES
            if overrides.get(k) or k in data}, None


def configure(home, overrides, remove=()):
    data = connections(home)
    for key in remove:
        data.pop(key, None)
    for key, value in overrides.items():
        if value:
            data[key] = str(Path(value).expanduser().absolute())
    home.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile("w", dir=home, delete=False, encoding="utf8") as f:
        json.dump({"version": 1, "approved": {k: dict(path=v, origin="user") for k,v in data.items()}},
                  f, ensure_ascii=False, indent=2)
    os.replace(f.name, home / "connections-v1.json")


def management(query):
    query = query.strip()
    if re.fullmatch(r"(?:查看|列出|看看|顯示|显示)(?:我的|目前|当前|當前|已|本機|本机)*(?:資料|资料)?(?:連接|连接|連線|接入)(?:狀態|状态|的來源|的来源|的資料庫|的资料库)?[。？?]?",query):
        return "status", None, None
    match = re.fullmatch(r"(連接|连接|接入|斷開|断开|取消連接|取消连接)\s*(?:我的)?(Prompt Hub|LoRAs?|配方庫?|配方库|本地法典|法典|Wildcard|RAF|Hub|NAI|全部)(?:\s*[：:]\s*|\s+)?(.*)",query,re.I)
    if not match:
        return None
    verb, name, path = match.groups()
    key = {"prompt hub":"hub", "lora":"loras", "配方庫":"recipes", "配方库":"recipes", "配方":"recipes",
           "法典":"catalog", "本地法典":"catalog", "全部":"all"}.get(name.lower(),name.lower())
    path = path.strip().strip('"「」')
    if verb in ("斷開","断开","取消連接","取消连接"):
        return None if path else ("disconnect", key, None)
    if key == "all" or not path or not Path(path).is_absolute():
        return "need_path", key, None
    return "connect", key, Path(path)


IMAGES = (".webp", ".jpeg", ".jpg", ".png")
TERMS = {"煙火 烟火 花火": "fireworks", "夏天 夏日": "summer", "水彩": "watercolor",
         "夕陽 夕阳 日落": "sunset", "海邊 海边": "beach", "雨": "rain", "夜": "night",
         "寫真 写真": "photography", "逆光": "backlight",
         "祭典 夏祭": "festival", "膠片 胶片": "film", "雪": "snow", "油畫 油画": "oil painting"}


def norm(s):
    return re.sub(r"[\s_./-]", "", str(s or "").casefold())


PRESETS = {"k1":"Krea 2", "k2":"Krea 2", "m1":"MOSS", "m2":"MOSS",
           "a1":"Anima", "a2":"Anima", "n1":"NAI5", "nai":"NAI5", "j1":"Midjourney", "mj":"Midjourney", "midj":"Midjourney"}


def canonical(model):
    return PRESETS.get(norm(model), model)


def family(value):
    v = norm(canonical(value))
    for prefix in ("krea2", "moss", "anima", "nai5", "minimax"):
        if v.startswith(prefix):
            return prefix
    return v


def variant(value):
    v = norm(canonical(value))
    return "krea2" if v in ("krea2raw", "krea2base") else v


def read(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def preview(stem, hint=None):
    # Never follow saved absolute paths. Only use a neighbouring file.
    names = [stem.name + suffix + ext for suffix in ("", ".preview") for ext in IMAGES]
    if hint and Path(hint).name in names:
        names.insert(0, Path(hint).name)
    for name in names:
        path = stem.with_name(name)
        if not path.is_symlink() and path.is_file():
            return str(path)
    return None


def pick(data, names):
    return {k: data[k] for k in names.split() if k in data}


def parse(path, root):
    a = read(path) if path.suffix == ".json" else {}
    if path.name.endswith(".recipe.json"):
        row = pick(a, "id title folder base_model checkpoint fingerprint has_workflow")
        row.update(kind="recipe", stem=path.name[:-12],
                   params=pick(a.get("gen_params") or {}, "prompt negative_prompt size steps cfg_scale sampler seed denoising_strength"),
                   loras=[pick(x, "file_name hash modelName modelVersionName modelVersionId strength isDeleted hashInvalid exclude")
                          for x in a.get("loras") or []])
        return row
    cv = a.get("civitai") or {}
    stem = path.name.removesuffix(".metadata.json").removesuffix(".safetensors")
    row = pick(a, "sha256 base_model favorite exclude tags usage_tips")
    row.update(kind="lora", stem=stem, category=path.parent.name,
               aliases=[v for v in (stem, a.get("model_name"), a.get("file_name"),
                                    (cv.get("model") or {}).get("name"), cv.get("name")) if v],
               modelVersionId=cv.get("id"), version=cv.get("name"),
               triggers=a.get("trainedWords") or cv.get("trainedWords") or [],
               preview_name=Path(a.get("preview_url") or "").name,
               folder_base=path.relative_to(root).parts[0])
    return row


def allowed_folder(path, root, mounts):
    if path.is_symlink():
        return False
    if not getattr(path, "is_junction", lambda: path.resolve() != path.absolute())():
        return True
    # Existing Desktop root mappings only. Never traverse arbitrary nested junctions.
    return (mounts is not None and path.parent == root and
            path.resolve() == mounts / path.name)


def index(root, cache=CACHE, mounts=None, recipes_only=False, weights_only=False):
    if not root.is_dir():
        return [], {"unavailable": str(root)}
    try:
        old = read(cache)
        old = old["files"] if old["root"] == str(root) else {}
        if not isinstance(old, dict) or not all(isinstance(x, dict) and isinstance(x.get("item"), dict) for x in old.values()):
            old = {}
    except (OSError, ValueError, TypeError, KeyError):
        old = {}
    files, errors, changed = {}, [], 0
    for directory, folders, names in os.walk(root, onerror=lambda e: errors.append(e.filename)):
        folder = Path(directory)
        folders[:] = [n for n in folders if allowed_folder(folder / n, root, mounts)]
        if weights_only:
            folders[:] = [n for n in folders if n.casefold() != "recipes"]
        for name in names:
            if weights_only and name.endswith(".recipe.json"):
                continue
            if recipes_only and not name.endswith(".recipe.json"):
                continue
            if not name.endswith((".recipe.json", ".safetensors")):
                continue
            p = folder / name
            if p.is_symlink():
                continue
            key = str(p.relative_to(root))
            try:
                meta = p.with_suffix(".metadata.json")
                source = meta if p.suffix == ".safetensors" and meta.is_file() and not meta.is_symlink() else p
                sig = [[s.st_size, s.st_mtime_ns] for s in (p.stat(), source.stat())]
                if old.get(key, {}).get("sig") == sig:
                    files[key] = old[key]
                else:
                    files[key] = dict(sig=sig, item=parse(source, root))
                    changed += 1
            except (OSError, ValueError, TypeError, AttributeError):
                errors.append(key)
    removed = len(old.keys() - files.keys())
    if changed or removed:
        try:
            cache.parent.mkdir(parents=True, exist_ok=True)
            with tempfile.NamedTemporaryFile("w", dir=cache.parent, delete=False, encoding="utf8") as out:
                json.dump(dict(root=str(root), files=files), out, ensure_ascii=False)
            os.replace(out.name, cache)
        except OSError:
            errors.append("cache unavailable")
    return [dict(v["item"], path=str(root / k)) for k, v in files.items()], dict(
        changed=changed, removed=removed, errors=errors[:5], count=len(files))


def tokens(query):
    words = re.findall(r"[a-z0-9@][a-z0-9@_-]*|[\u3400-\u9fff]+", query.lower())
    words.extend(en for cn, en in TERMS.items() if any(w in query for w in cn.split()))
    return {norm(w) for w in words if len(norm(w)) >= 2}


def score(text, terms):
    s = norm(text)
    return sum(min(len(t), 12) for t in terms if t in s)


def links(rows):
    lookup = defaultdict(list)
    for r in rows:
        if r["kind"] == "lora":
            for k in {norm(r.get("sha256")), norm(r.get("modelVersionId")), *map(norm, r["aliases"])} - {""}:
                lookup[k].append(r)
    return lookup


def resolve(x, lookup, model):
    if any(x.get(k) for k in ("exclude", "isDeleted", "hashInvalid")):
        return "disabled", None
    for field in ("hash", "modelVersionId", "file_name", "modelName"):
        key = norm(x.get(field))
        if not key:
            continue
        found = lookup.get(key, [])
        if not found:
            continue
        eligible = [r for r in found if family(r.get("base_model") or r["folder_base"]) == family(model)
                    and not r.get("exclude")]
        if not eligible:
            return "incompatible", None
        if len(eligible) > 1 and (not eligible[0].get("sha256") or len({r.get("sha256") for r in eligible}) > 1):
            return "ambiguous", None
        r = eligible[0]
        if x.get("hash") and r.get("sha256") and norm(x["hash"]) != norm(r["sha256"]):
            return "hash conflict", None
        if x.get("modelVersionId") and r.get("modelVersionId") and str(x["modelVersionId"]) != str(r["modelVersionId"]):
            return "version conflict", None
        return field, r
    return "missing", None


def search(rows, model, query, limit=4, lock=None):
    keys, lookup = tokens(query), links(rows)
    pools = {"recipe": [], "lora": []}
    for r in rows:
        base = r.get("base_model") or r.get("folder_base")
        if lock:
            if r["kind"] != "recipe" or lock not in (r.get("id"), r.get("title"), r["stem"]):
                continue
        elif family(base) != family(model) or r.get("exclude"):
            continue
        if r["kind"] == "recipe":
            value = score([r.get("title"), r.get("folder"), r["loras"]], keys) * 2 + score(r["params"].get("prompt"), keys)
        else:
            value = score([r["aliases"], r["triggers"], r.get("tags"), r["category"]], keys)
        exact = bool(r.get("base_model")) and variant(base) == variant(model)
        if value or lock:
            pools[r["kind"]].append(((exact, value, bool(r.get("favorite"))), r))
    result = {}
    for kind, items in pools.items():
        found = []
        seen = set()
        for rank, item in sorted(items, key=lambda x: x[0], reverse=True):
            identity = str(item.get("sha256") or item["path"])
            if not lock and identity in seen:
                continue
            seen.add(identity)
            if len(found) >= limit:
                break
            r = item.copy()
            r["exact_base"] = rank[0]
            r["preview"] = preview(Path(r["path"]).with_name(r["stem"]), r.get("preview_name"))
            if kind == "recipe":
                r["params"] = r["params"].copy()
                if not lock:
                    r["params"] = {k: v[:240] if isinstance(v, str) else v for k, v in r["params"].items()}
                r["loras"] = []
                for x in item["loras"]:
                    state, target = resolve(x, lookup, model)
                    sample = None
                    if target:
                        sample = preview(Path(target["path"]).with_name(target["stem"]), target.get("preview_name"))
                    r["loras"].append(dict(x, match=state, local=target and target["path"], preview=sample,
                                           compatible=target and variant(target.get("base_model")) == variant(model),
                                           triggers=target and target["triggers"]))
                r["mixed"] = len(r["loras"]) > 1
            found.append(r)
        result[kind] = found
    if lock:
        result["lock_matches"] = len(pools["recipe"])
    return result


def hub_rows(path, model):
    with closing(sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True, timeout=0.25)) as db:
        db.execute("pragma query_only=on")
        db.execute("pragma trusted_schema=off")
        tables = {x[0] for x in db.execute("select name from sqlite_master where type='table'")}
        count = 0
        if {"entries", "user_marks"} <= tables:
            fields = {x[1] for x in db.execute("pragma table_info(entries)")}
            base = "e.model_family" if "model_family" in fields else "null"
            sql = ("select e.id,e.title,substr(e.content,1,600)," + base +
                   " from user_marks m join entries e using(source_id,external_id) where m.favorite=1")
            for uid, title, body, base_model in db.execute(sql):
                if family(base_model) in ("krea2","anima","moss","nai5","minimax") and family(base_model) != family(model):
                    continue
                yield uid, title, body
            count += 1
        if "creative_recipes" in tables:
            for uid, title, snapshot in db.execute("select recipe_id,name,snapshot_json from creative_recipes where favorite=1"):
                try:
                    item = json.loads(snapshot)
                    if not isinstance(item, dict):
                        continue
                    body = " ".join(v for k, v in item.items() if k in
                                    ("prompt","positive","content","style","body","description","base_prompt") and isinstance(v,str))
                    outputs = item.get("outputs")
                    if isinstance(outputs, dict):
                        output = outputs.get(family(model))
                        if isinstance(output, dict) and isinstance(output.get("positive"), str):
                            body = output["positive"]
                        elif not body and isinstance(item.get("project"), dict):
                            body = item["project"].get("brief_zh", "")
                except (ValueError, TypeError):
                    body = ""
                yield "recipe/" + str(uid), title, body
            count += 1
        if "gallery_assets" in tables:
            columns = {x[1] for x in db.execute("pragma table_info(gallery_assets)")}
            tags = "tags_json" if "tags_json" in columns else "null"
            for uid,title,note,keywords in db.execute("select asset_id,title,note," + tags +
                                                       " from gallery_assets where favorite=1"):
                yield "gallery/" + str(uid), title, (note or "") + " " + (keywords or "")
            count += 1
        if not count:
            raise ValueError("unknown Hub schema")


def extras(source, path, terms, limit, model):
    """Read local snippets. Do not import or run code from a data source."""
    def feed():
        if source == "hub":
            yield from hub_rows(path, model)
        elif source == "wildcard":
            owned = path.parent / "owned/index.json" if path.name == "master" else path / "owned/index.json"
            if owned.is_file():
                catalog = read(owned)
                if catalog.get("schema", 1) != 1:
                    raise ValueError("unsupported catalog")
                active = set(catalog["active"])
                for x in catalog["scenes"]:
                    uid = x["id"]
                    review = x.get("review") or {}
                    decision = (review.get("models") or {}).get(family(model))
                    if isinstance(decision, dict):
                        decision = decision.get("status")
                    if review.get("status") in ("reject", "edit") or decision in ("reject", "edit"):
                        continue
                    if uid in active and family(model) in catalog["models"].get(uid, []):
                        body = x.get("anima_tags") if family(model) == "anima" else x.get("nl_core")
                        if body:
                            facets = " ".join(map(str, (x.get("facets") or {}).values()))
                            yield uid, x.get("title_zh"), body, facets
                for key in ("parts","components"):
                    for x in catalog.get(key, []):
                        body = x.get("tags" if family(model) == "anima" else "nl")
                        if body and x["id"] not in catalog.get("aliases", {}):
                            yield x["id"], x.get("title_zh") or x.get("category"), body
                return
            review = (path.parent if path.name == "master" else path) / "review/verdicts.json"
            verdicts = read(review).get("verdicts", {}) if review.exists() else {}
            for txt in sorted(path.glob("*.txt")):
                with txt.open(encoding="utf-8-sig") as f:
                    for i, line in enumerate(f, 1):
                        if line.strip() and not line.lstrip().startswith("#"):
                            yield f"{txt.stem}/{i}", txt.stem, line.strip()
            for p in sorted(path.glob("*.json")):
                if p.name.startswith(("04_", "05_", "06_")) and family(model) not in p.name:
                    continue
                for x in read(p).get("entries", []):
                    verdict = verdicts.get(x.get("id"), {})
                    if isinstance(verdict, str):
                        verdict = {"status": verdict}
                    status = verdict.get("models", {}).get(family(model), "")
                    if isinstance(status, dict):
                        status = status.get("status")
                    if {"reject", "edit"}.intersection((verdict.get("status"), status)) or family(model) in x.get("exclude_models", []):
                        continue
                    yield x.get("id"), x.get("title_zh"), (x.get("anima_tags") if family(model) == "anima" else x.get("nl_core")) or x.get("composition")
        elif source == "nai":
            for name in ("artist_recipe_catalog.jsonl", "whiteboard_714_recipes.jsonl"):
                if not (path / name).is_file():
                    continue
                with (path / name).open(encoding="utf-8-sig") as f:
                    for line in f:
                        x = json.loads(line)
                        yield x.get("recipe_key") or x.get("id"), x.get("artist_string") or x.get("artists"), x.get("clean_style_prompt") or x.get("family_key")
        elif source == "raf":
            with path.open(encoding="utf-8-sig") as f:
                for i, line in enumerate(f):
                    if line.strip() and not line.startswith("#"):
                        fields = line.strip().split(",", 2)
                        if len(fields) == 3 and all(v.strip().isdigit() for v in fields[:2]):
                            yield fields[0].strip(), "Raffle", fields[2].strip()[:600]
                        else:
                            yield i + 1, "Raffle", line.strip()[:600]
    if source == "wildcard":
        if path.name == "index.json" and path.parent.name == "owned":
            path = path.parent.parent / "master"
        elif (path / "owned/index.json").is_file() or (path / "master").is_dir():
            path = path / "master"
        elif path.name == "owned" and (path / "index.json").is_file():
            path = path.parent / "master"
        if not ((path.name == "master" and (path.parent / "owned/index.json").is_file()) or
                any(path.glob("*.txt")) or any(path.glob("*.json"))):
            return {"unavailable": "missing wildcard library"}
    elif source == "nai":
        if not any((path / name).is_file() for name in ("artist_recipe_catalog.jsonl", "whiteboard_714_recipes.jsonl")):
            return {"unavailable": "missing NAI index"}
    elif not path.is_file():
        return {"unavailable": "missing file"}
    try:
        matches = ((score(row, terms), str(row[0]), str(row[1])[:120], str(row[2])[:300]) for row in feed())
        ranked = heapq.nlargest(limit * 5, (x for x in matches if x[0] or (source == "hub" and not terms)))
        selected = []
        seen = set()
        for item in ranked:
            key = (item[1] if source == "hub" else norm(item[3] or item[2]))
            if key and key not in seen:
                seen.add(key)
                selected.append(item)
            if len(selected) == limit:
                break
        return selected
    except (OSError, sqlite3.Error, ValueError, TypeError, AttributeError, KeyError, IndexError) as error:
        return {"unavailable": type(error).__name__}


NUM = r"[一二兩两三四五六七八九十\d]+"

def number(value):
    if value.isdigit():
        return int(value)
    value = value.replace("兩", "二").replace("两", "二")
    if "十" in value:
        a, b = value.split("十", 1)
        return 10 * (number(a) if a else 1) + (number(b) if b else 0)
    return "零一二三四五六七八九".find(value)


def route(query, previous=None):
    """Hints for the conversation agent. Explicit intent always wins."""
    if re.search(r"^(?:刚才|剛才|上面|上一|前一|这|這|那)(?:的)?(?:那|这|這|一)?[张張幅版].{0,6}(?:只改|只换|只換|改成|换成|換成)", query.strip()):
        return dict(mode="revise", targets=[previous] if previous else [], body_only=True)
    targets = [int(x) if x.isdecimal() else ord(x)-ord("①")+1 for x in re.findall("[①-⑳]", query)]
    targets += [number(n) for n in re.findall(r"第\s*("+NUM+r")\s*[張张版幅]", query)]
    count = re.search("("+NUM+r")\s*[張张幅]", query)
    variants = re.search("("+NUM+r")\s*[個个]?版", query)
    short = re.match(r"^(\d+)[，,、 ]+.*(?:改|換|换|近|遠|远|暗|亮)", query)
    if short:
        targets.append(int(short[1]))
    if previous and re.search("全[組组部]|都改", query):
        return dict(mode="revise", targets="all", body_only="正文" in query)
    if targets or previous and re.match(r"^(再|只改|只換|只换|原配方|沿用|別動|别动|保留|換成|换成|回到|還是|还是|頭髮|头发|更|不夠|不够|無聊|无聊)", query):
        return dict(mode="revise", targets=targets or [previous], body_only=bool(re.search("只改正文|只要正文", query)))
    if re.search(r"每[題题行]|批量|逐[張张]", query):
        return dict(mode="batch")
    if re.search(r"系列|一[組组套]|連作|连作|分[鏡镜]", query) or (count and number(count[1]) > 1 and not variants and "\n" not in query.strip()):
        return dict(mode="series", count=number(count[1]) if count else 6)
    if "\n" in query.strip():
        return dict(mode="batch")
    if variants:
        return dict(mode="variants", count=number(variants[1]))
    if re.search("抽卡|沒想法|没想法|幾個方向|几个方向", query):
        return dict(mode="ideas", count=3)
    return dict(mode="quick")


def audit(plan):
    issues = []
    shots = plan["shots"]
    if len(shots) != plan.get("count", len(shots)):
        issues.append("count")
    fields = ("event", "scale", "angle", "location", "light")
    for i, shot in enumerate(shots, 1):
        if any(not shot.get(k) for k in fields):
            issues.append(f"{i}: incomplete")
        if shot.get("back_only") and shot.get("face_visible"):
            issues.append(f"{i}: back/face")
        if shot.get("scale") == "detail" and shot.get("full_body"):
            issues.append(f"{i}: crop")
        if shot.get("hands_used", 0) > 2:
            issues.append(f"{i}: hands per person")
        if any(shot.get(k, v) != v for k,v in plan.get("fixed", {}).items()):
            issues.append(f"{i}: fixed")
        if i > 1:
            prev = shots[i-2]
            if sum(prev.get(k) != shot.get(k) for k in fields) < 2 and not plan.get("intentional_repeat"):
                issues.append(f"{i}: similar")
            if "before" in shot and prev.get("after") != shot["before"]:
                issues.append(f"{i}: continuity")
    if not plan.get("intentional_repeat"):
        for i, shot in enumerate(shots, 1):
            for j, other in enumerate(shots[:i-1], 1):
                if norm(shot.get("event")) == norm(other.get("event")) and shot.get("event"):
                    issues.append(f"{j}/{i}: repeated event")
                if all(shot.get(k) for k in ("action","motive")) and all(
                        norm(shot.get(k)) == norm(other.get(k)) for k in ("action","motive")):
                    issues.append(f"{j}/{i}: repeated action and motive")
            for key in ("prop","costume","time"):
                if i > 1 and key in shot and key in shots[i-2] and shot[key] != shots[i-2][key] and not shot.get("transition"):
                    issues.append(f"{i}: unexplained {key} change")
    if len(shots) >= 6 and not plan.get("intentional_repeat"):
        for k in ("scale", "event"):
            if len({x.get(k) for x in shots}) < 3:
                issues.append("distribution: " + k)
    return issues



def shortlist(result, limit=4):
    candidates = [(x["preview"], "character", x["name"], False)
                  for x in result.get("character_candidates", []) if x.get("preview")]
    for group in ("recipe", "lora"):
        for item in result.get(group, []):
            if item.get("preview"):
                candidates.append((item["preview"], group, item["stem"], item.get("mixed", False)))
            for x in item.get("loras", []):
                if x.get("preview"):
                    candidates.append((x["preview"], "component", x.get("file_name"), False))
    priority = ("character", "recipe", "lora", "component")
    seen, output = set(), []
    groups = defaultdict(list)
    for row in candidates:
        groups[row[1]].append(row)
    for i in range(limit):
        for kind in priority:
            if i >= len(groups[kind]):
                continue
            path, _, name, mixed = groups[kind][i]
            if path in seen:
                continue
            seen.add(path)
            record = dict(path=path, kind=kind, name=name, mixed=mixed, visual_review="required")
            try:
                from PIL import Image
                with Image.open(path) as im:
                    record["size"] = im.size
                    im.verify()
            except ImportError:
                record["decoder"] = "use image viewer"
            except (OSError, ValueError, SyntaxError, EOFError, Image.DecompressionBombError):
                record["visual_review"] = "unreadable"
            output.append(record)
            if len(output) == limit:
                return output
    return output


def eval_preview(paths, rows, names, model, kind, trigger):
    """Offline only. The evaluator is explicitly selected by the user, never by a recipe."""
    script, root = paths.get("evaluator"), paths.get("loras")
    if not script or not root or not script.is_file() or script.name != "lora_eval.py":
        raise ValueError("configure a trusted lora_eval.py and LoRA root")
    profiles = read(script.with_name("eval_profiles.json"))
    if Path(profiles["comfy_loras_dir"]).resolve() != root.resolve():
        raise ValueError("evaluator LoRA root differs from configured library")
    if "wildcard" not in paths:
        raise ValueError("connect the evaluator Wildcard catalog first")
    approved = paths["wildcard"].resolve()
    wc = Path(profiles["wildcard_root"]).resolve()
    if approved != wc:
        raise ValueError("evaluator Wildcard root differs from approved library")
    if not (wc / "dist/review_catalog.json").is_file():
        raise ValueError("evaluator review catalog missing")
    if family(model) not in profiles["models"] or profiles["defaults"]["eval_prompts"] != 6:
        raise ValueError("unsupported model or evaluation profile")
    weights = []
    for name in names:
        matches = [x for x in rows if x["kind"] == "lora" and not x.get("exclude")
                   and name in (x["stem"], x["path"]) and family(x.get("base_model")) == family(model)]
        if len(matches) != 1:
            raise ValueError("missing, excluded, ambiguous or incompatible candidate")
        p = Path(matches[0]["path"])
        if not p.is_file() or not p.is_relative_to(root) or p.suffix != ".safetensors":
            raise ValueError("invalid candidate")
        weights.append(str(p.relative_to(root)))
    with tempfile.TemporaryDirectory(prefix="ips-eval-") as folder:
        plan = Path(folder) / "plan.json"
        command = [sys.executable, "-B", "-X", "utf8", str(script), "eval", "--dry-run",
                   "--name", "StudioPreview", "--model", family(model), "--kind", kind,
                   "--trigger", trigger, "--plan-out", str(plan), "--lora", *weights]
        process = subprocess.run(command, capture_output=True, text=True, encoding="utf8",
                                 timeout=45, cwd=folder, env=dict(os.environ, SODA_EVAL_SSH_18190="0"))
        if process.returncode:
            raise ValueError("lora_eval dry-run failed: " + process.stderr[-200:])
        result = read(plan)
        items = result["items"]
        if len(items) != 6 or len({x["id"] for x in items}) != 6 or len({x["seed"] for x in items}) != 6:
            raise ValueError("invalid comparison plan")
        return dict(dry_run=True, base_control=True, images_generated=0, candidates=weights,
                    plan_seed=result["plan_seed"], questions=[pick(x, "id slot seed") for x in items])


def character_profile(rows, model, query, subject="", aliases=(), work="", era="", limit=4, selected=None):
    """Live view over approved incremental indexes. Never merge different weights' descriptions."""
    pool = []
    names = set()
    for row in rows:
        if row["kind"] != "lora" or row.get("exclude"):
            continue
        labels = [str(x) for x in row["aliases"] if x]
        if not re.search("character|角色|人物", str(row.get("category")), re.I) and not (
                "character" in (row.get("tags") or []) or re.search("character|角色", str(Path(row["path"]).parent), re.I)):
            continue
        pool.append((row, labels))
        if not subject:
            for label in labels:
                for name in re.findall(r"[\u3400-\u9fff]{2,12}|[A-Za-z][A-Za-z0-9_]{3,}", label):
                    if name in ("角色", "人物", "模型", "测试", "底图", "参考图", "版本") or norm(name) in {"anima","moss","krea","krea2","character","lora","image","anime","style","soda"}:
                        continue
                    if name.casefold() in query.casefold() and not re.search(r"[（(]" + re.escape(name), label):
                        names.add(name)
    if not subject:
        names = {n for n in names if not any(n != m and n in m for m in names)}
        if len(names) != 1:
            return None, []
        subject = names.pop()
    keys = [norm(n) for n in (subject, *aliases) if norm(n)]
    found = []
    for r, labels in pool:
        identifiers = labels + list(r.get("tags") or [])
        if not any(n in norm(label) for n in keys for label in identifiers):
            continue
        label = next((x for x in labels[1:] if any(n in norm(x) for n in keys)), labels[0])
        periods = re.findall(r"[（(]([^()（）]{1,24})[）)]", label)
        contextual = any(t in query or (t.endswith("时期") and t[:-2] in query) for t in periods)
        eligible_context = (not era or norm(era) in norm(labels)) and (not work or norm(work) in norm(labels))
        base = r.get("base_model") or r.get("folder_base")
        current = family(base) == family(model)
        direct = any(n in norm(label.split("（")[0].split("(")[0]) for n in keys)
        score_key = (current, eligible_context, contextual, direct, not periods, variant(base)==variant(model), bool(r["triggers"]))
        found.append((score_key, r, label, base))
    if not found:
        return None, []
    found.sort(key=lambda x:x[0], reverse=True)
    period_requested = any(rank[2] for rank, *_ in found)
    plain_available = any(rank[0] and rank[1] and rank[4] for rank, *_ in found)
    versions, selected_rows, hashes, eligible = [], [], set(), []
    for rank, r, label, base in found:
        versions.append(dict(model=base, label=label, name=r["stem"], has_triggers=bool(r["triggers"])))
        if period_requested and not rank[2]:
            continue
        if not era and not period_requested and plain_available and not rank[4]:
            continue
        if all(rank[:2]):
            eligible.append((r, label, base))
    choices = []
    for index, (r, label, base) in enumerate(eligible, 1):
        choices.append(dict(number=index, name=r["stem"], label=label,
                            preview=preview(Path(r["path"]).with_name(r["stem"]), r.get("preview_name"))))
    if selected:
        eligible = [item for item in eligible if item[0]["stem"] == selected]
        if len(eligible) != 1:
            return dict(name=subject, model=model, choices=choices, candidates=[], error="选择已失效或重名，请重新核对"), []
    for r, label, base in eligible[:limit]:
        if r.get("sha256"):
            hashes.add(str(r["sha256"]).lower())
        selected_rows.append(dict(name=r["stem"], label=label, triggers=r["triggers"],
                                  manager=manager_guide(r, model),
                                  exact_base=variant(base)==variant(model),
                                  preview=preview(Path(r["path"]).with_name(r["stem"]), r.get("preview_name"))))
    related = []
    for r in rows:
        if r["kind"] != "recipe" or family(r.get("base_model")) != family(model) or r.get("exclude"):
            continue
        linked = any(str(x.get("hash")).lower() in hashes and not any(x.get(k) for k in ("isDeleted","exclude","hashInvalid"))
                     for x in r["loras"])
        if linked or any(n in norm(r.get("title")) for n in keys):
            related.append(dict(title=r.get("title"), id=r.get("id"), evidence="hash" if linked else "title"))
    related.sort(key=lambda x:x["evidence"] != "hash")
    form = None
    if len(choices)>1 and not selected:
        form = {"questions":[{"title":f"{subject} · {model} 这次用哪一版？",
                             "options":[f"{x['number']} · {x['name']}" for x in choices]+["先不选"]}]}
    return dict(name=subject, model=model, versions=versions, candidates=selected_rows,
                choices=choices, form=form, selected=selected,
                recipes=related[:limit]), selected_rows


def manager_guide(row, model):
    """Read only the selected neighbouring sidecar, never remote resources."""
    import html
    path = Path(row["path"]).with_suffix(".metadata.json")
    if path.is_symlink() or not path.is_file():
        return {}
    try:
        data = read(path)
    except (ValueError, OSError):
        return {"error": "unreadable metadata"}
    if not isinstance(data, dict):
        return {}
    cv = data.get("civitai") or {}
    def plain(raw):
        raw = re.sub(r"(?is)<(script|style)\b[^>]*>.*?</\1>", "", str(raw or ""))
        raw = re.sub(r"(?i)<(?:br\b[^>]*|/(?:p|h[1-6]|li|pre|div|tr))>", "\n", raw)
        lines = html.unescape(re.sub(r"<[^>]+>", "", raw)).splitlines()
        return "\n".join(line.strip() for line in lines if line.strip())
    description = plain(data.get("modelDescription") or (cv.get("model") or {}).get("description"))
    pattern = r"(?im)^\s*(anima|krea\s*2|moss(?:\s*image)?|illustrious|sdxl|noobai)\s*(?:版本|version|notes)?\s*[:：]?\s*$"
    sections = list(re.finditer(pattern, description))
    if sections:
        parts = [description[:sections[0].start()].strip()]
        for i, match in enumerate(sections):
            if family(match[1]) == family(model):
                end = sections[i+1].start() if i+1 < len(sections) else len(description)
                parts.append(description[match.start():end].strip())
        description = "\n".join(parts)
    return dict(modelDescription=description, versionDescription=plain(cv.get("description")),
                notes=plain(data.get("notes")), usage_tips=data.get("usage_tips"),
                trainedWords=data.get("trainedWords"), versionWords=cv.get("trainedWords"))


def display_plan(rows, model, recipe_id=None, additions=()):
    """Resolve only the requested stack. Do not load weights or submit a workflow."""
    import math
    from urllib.parse import quote
    out = dict(model=model, stack=[], images=[], issues=[], submitted=False)
    lookup = links(rows)
    recipes = [r for r in rows if r["kind"]=="recipe" and family(r.get("base_model"))==family(model)]
    seen = set()

    def picture(r):
        path = preview(Path(r["path"]).with_name(r["stem"]), r.get("preview_name"))
        if path and path not in seen:
            seen.add(path)
            url = quote(Path(path).as_posix(), safe="/:")
            out["images"].append(dict(path=path, markdown=f"![{r['kind']}](<{url}>)"))
        return bool(path)

    items = []
    if recipe_id:
        found = [r for r in recipes if recipe_id in (r.get("id"), r["stem"], r.get("title"))]
        if len(found)!=1:
            out["issues"].append("配方缺失、重名或底模不符")
            return out
        recipe = found[0]
        out["recipe"] = recipe.get("title")
        out["original_params"] = recipe.get("params", {})
        if not picture(recipe):
            out["missing_recipe_preview"] = True
        for x in recipe["loras"]:
            if x.get("exclude") or x.get("isDeleted") or x.get("strength")==0:
                continue
            state, target = resolve(x, lookup, model)
            items.append((x.get("file_name"), target, x.get("strength"), state))
    for spec in additions:
        name, sep, strength = spec.partition("=")
        found = [r for r in rows if r["kind"]=="lora" and not r.get("exclude")
                 and r["stem"]==name and family(r.get("base_model") or r.get("folder_base"))==family(model)]
        items.append((name, found[0] if len(found)==1 else None, strength if sep else None, "manual"))
    if not items:
        out["issues"].append("无启用项")
    used = set()
    for name, target, strength, source in items:
        entry = dict(slot=len(out["stack"])+1, name=name, source=source)
        out["stack"].append(entry)
        if not target:
            out["issues"].append(f"{name} 未唯一匹配 ({source})")
            continue
        uid = target.get("sha256") or target["path"]
        if uid in used:
            out["issues"].append(f"{name} 重复加载")
        used.add(uid)
        entry.update(name=target["stem"], path=target["path"], category=target["category"],
                     manager=manager_guide(target, model))
        try:
            weight = float(strength)
            if not math.isfinite(weight) or not weight:
                raise ValueError
            entry["strength"] = weight
        except (ValueError, TypeError):
            out["issues"].append(f"{name} 强度待定")
            entry["references"] = [dict(title=r.get("title"), strength=x.get("strength"))
                for r in recipes for x in r["loras"] if x.get("hash") and norm(x["hash"])==norm(target.get("sha256"))
                and not any(x.get(k) for k in ("exclude","isDeleted","hashInvalid"))][:4]
        if not recipe_id and not picture(target):
            entry["missing_preview"] = True
    return out


def reference_plan(target, source, profile, same_outfit=False):
    target = canonical(target)
    if target not in ("NAI5", "Midjourney") or family(source) not in ("anima","moss","krea2"):
        raise ValueError("底图来源用 Krea 2、Anima 或 MOSS，目标用 NAI5 或 Midjourney")
    state = "need_source"
    if profile and profile.get("form"):
        state = "choose_version"
    elif profile and profile.get("candidates") and not profile.get("error"):
        state = "plan_base_image"
    route = (dict(mode="precise_character", prefer_same_outfit=same_outfit, framing="clear face and silhouette")
             if target=="NAI5" else dict(mode="inspiration", framing="match final pose, aspect and composition"))
    return dict(target=target, source=canonical(source), state=state, generated=False, uploaded=False,
                transfer_loras=False, **route)


def base_route(target, source, profile, method=None, supplied=False, same_outfit=False, status=None):
    plan = reference_plan(target, source, profile, same_outfit)
    found = plan["state"] != "need_source"
    if found and not method:
        plan.update(state="choose_method", form={"questions":[{
            "title":"这张角色底图怎么做？",
            "options":["用本地角色 LoRA 生成底图", "用参考图，让内置生图做一张底图"]}]})
    elif method == "builtin" or not found:
        message = ""
        if method != "builtin":
            if status in ("invalid", "partial"):
                message = "本地 LoRA 库未能完整读取。"
            elif status != "ready":
                message = "当前没有可用的本地 LoRA 连接。"
            elif profile and profile.get("error"):
                message = "原先选定的 LoRA 已不可用。"
            else:
                message = "本地没有找到匹配的角色 LoRA。"
        plan.update(state="plan_builtin" if supplied else "need_reference", source="builtin",
                    message=message + ("我会用你贴的参考图，通过内置生图做一张底图。" if supplied else
                                      "请贴一张角色参考图，我会用内置生图做一张底图。"))
    return plan


def shot_direction(query, intent, independent=False):
    if intent.get("mode") == "revise" and not independent:
        return "局改只动指定变量，保留原动作、镜位、道具位置和配方。"
    focus = "把情绪落实为正在发生的动作、受力点和可见后果，遮住标题也能看懂。"
    if re.search("远景|遠景|遠一點|远一点|小小|全景",query):
        focus = "缩到缩略图检查轮廓、明暗和环境尺度，用明显的身体方向代替微表情。"
    elif re.search("情绪|情緒|忍|哭|心虚|心虛|紧张|緊張",query):
        focus = "让眼神指向正在处理的物件，抓动作受阻的那一瞬；脸与关键接触点都要看清。"
    elif re.search("搞笑|好笑|喜剧|喜劇|滑稽",query):
        focus = "让身体反应与画面中明确可见的意外形成反差，不靠解释笑点。"
    return ("独立构图，重新选配方和道具。" if independent else "对照上两镜，改变景别、视角、前景关系至少两项。") + focus


def writing_brief(rows, model, query, card, lock=None, limit=3, explore=""):
    """Resolve recipe stacks before ranking. Reject wrong characters and broken components."""
    prefix = "masterpiece, best quality, high detail" if family(model) == "krea2" else None
    result = dict(quality_prefix=prefix, recipes=[], check="studio.py check")
    if card and (card.get("form") or card.get("error")):
        return dict(result, choose=card)
    selected = {x["name"] for x in (card or {}).get("candidates", [])}
    lookup = links(rows)
    ranked = []
    terms = tokens(query) | {norm(query)}
    visual = tokens(explore) - tokens((card or {}).get("name",""))
    for r in rows:
        if r["kind"] != "recipe" or family(r.get("base_model")) != family(model) or r.get("exclude"):
            continue
        if lock and lock not in (r.get("title"), r.get("id"), r["stem"]):
            continue
        stack, characters = [], set()
        for x in r["loras"]:
            if x.get("exclude") or x.get("isDeleted") or x.get("strength")==0:
                continue
            _, target = resolve(x, lookup, model)
            if not target or x.get("strength") is None or (x.get("hash") and not target.get("sha256")):
                break
            if re.search("character|角色|人物", target.get("category",""),re.I) or "character" in (target.get("tags") or []):
                characters.add(target["stem"])
            stack.append([target["stem"], x["strength"]])
        else:
            if not stack or characters - selected or len(characters)>1:
                continue
            title = r.get("title") or r["stem"]
            points = score(title, terms)
            if explore and not lock and re.search(r"(?i)\{(?:prompt|tigger|trigger)\}", title):
                continue
            def relevance(text):
                return sum(min(12,len(t)) for t in visual
                           if (re.search(r"(?<![a-z])"+re.escape(t)+r"(?![a-z])",text.lower())
                               if t.isascii() else t in text))
            style_score = 2*relevance(title) + relevance(str(r["params"].get("prompt") or "")[:700]) if visual else 0
            if not (lock or points or characters or style_score):
                continue
            image = preview(Path(r["path"]).with_name(r["stem"]), r.get("preview_name"))
            rank = (style_score, bool(characters), points, bool(image))
            ranked.append((rank, dict(title=title, id=r.get("id") or r["stem"], preview=image,
                stack=stack, includes_character=bool(characters), prompt_start=str(r["params"].get("prompt") or "")[:420])))
    seen = set()
    for _, item in sorted(ranked, key=lambda x:x[0], reverse=True):
        signature = tuple(sorted(name for name, weight in item["stack"]))
        if signature in seen:
            continue
        seen.add(signature)
        result["recipes"].append(item)
        if len(result["recipes"]) == limit:
            break
    if lock and not ranked:
        result["error"] = "指定配方无法完整匹配，检查底模、连接、冲突角色和缺失组件，不得自动替换"
    return result


def edition_rows(rows, edition):
    if edition == "full":
        return rows
    def tagged(item):
        return any(re.search(r"nsfw|r[-_ ]?18|成人向", str(item.get(k) or ""), re.I)
                   for k in ("title", "stem", "folder", "category", "tags", "aliases", "file_name", "modelName"))
    return [r for r in rows if not tagged(r) and not any(tagged(x) for x in r.get("loras", []))]


def discover(args, paths, home):
    intent = route(args.query, args.previous)
    if args.lock and intent["mode"] == "quick" and re.match("只[換换改]|沿用", args.query):
        intent.update(mode="revise", targets=[args.previous] if args.previous else [])
    result = dict(intent=intent)
    if re.search("不查(?:任何)?[庫库]|完全自由發揮|完全自由发挥|禁用檢索|禁用检索", args.query):
        return result
    if intent["mode"] == "revise" and not (args.brief or args.subject or args.lock or args.eval_lora or args.extra or re.search("素材庫|素材库|收藏|wildcard|raffle", args.query, re.I)):
        return result
    query = args.query + " " + args.keywords
    rows = []
    status = result["sources"] = {}
    for key, word in (("loras",r"lora[s]?"), ("recipes", "配方"), ("catalog", "法典")):
        if re.search(r"(?:不用|别用|別用|不要用|禁用|不查)\s*(?:本地|本機|本机|我的)?"+word, args.query, re.I):
            paths.pop(key, None)
    if args.reference_source and args.base_method == "builtin":
        return result
    for source in (("loras",) if args.reference_source else ("loras", "recipes")):
        root = paths.get(source)
        if not root:
            continue
        is_recipe = source == "recipes"
        cache = home / ("recipes-v2.json" if is_recipe else "weights-v2.json")
        try:
            records, stats = index(root, cache, paths.get("mounts"), is_recipe, not is_recipe)
            if is_recipe:
                rows = [row for row in rows if row["kind"] != "recipe"]
            rows.extend(records)
            result["index" if not is_recipe else "recipe_index"] = stats
            status[source] = "invalid" if "unavailable" in stats else "partial" if stats["errors"] else "ready"
        except (OSError, TypeError, ValueError, AttributeError, KeyError):
            status[source] = "invalid"
    rows = edition_rows(rows, args.edition)
    if args.show_recipe or args.show_lora:
        return display_plan(rows, args.model, args.show_recipe, args.show_lora)
    card = None
    if args.topic == "character" and "loras" in paths:
        card, chosen = character_profile(rows, args.model, args.query, args.subject,
                                         args.alias, args.work, args.era, args.limit, args.pick_character)
        if args.reference_source and not chosen and not args.pick_character:
            for other in ("Krea 2", "Anima", "MOSS"):
                if family(other) == family(args.model):
                    continue
                alternate, hits = character_profile(rows, other, args.query, args.subject,
                                                     args.alias, args.work, args.era, args.limit)
                if hits:
                    card, chosen, args.model = alternate, hits, other
                    break
        if card:
            result["profile"] = card
            query += " " + card["name"]
            result["character_candidates"] = chosen
    if args.reference_source:
        return result
    if args.brief:
        independent = args.independent or bool(re.search("独立[创創作主画一]|獨立|另起|全新主题|不接上|不延续|重新构思|重新構思", args.query))
        brief = writing_brief(rows, args.model, query, card, args.lock,
                              explore=(args.keywords + " " + args.query) if independent else "")
        brief["direction"] = shot_direction(args.query, intent, independent)
        if args.pick_character and not (card or {}).get("candidates"):
            brief.update(recipes=[], error="指定角色版本未匹配")
        return dict(intent=intent, sources=status, brief=brief,
                    character_candidates=result.get("character_candidates", []))
    matches = search(rows, args.model, query, args.limit, args.lock)
    result.update(matches)
    result["review"] = shortlist(result, min(4, args.limit))
    if args.eval_lora:
        try:
            result["evaluation"] = eval_preview(paths, rows, args.eval_lora, args.model, args.kind, args.trigger)
        except (OSError, ValueError, KeyError, TypeError, subprocess.TimeoutExpired) as exc:
            result["evaluation"] = dict(unavailable=str(exc))
    requested = set(args.extra)
    if re.search(r"wildcards?|素材[庫库]|抽素材|母[庫库]|找素材|用素材|查素材|抽[取個个]?場景|抽[取個个]?场景", args.query, re.I):
        requested.add("wildcard")
    if re.search(r"(?<![a-z])raf(?:fle)?(?![a-z])|隨機標籤|随机标签", args.query, re.I):
        requested.add("raf")
    if re.search(r"收藏|星標|星标", args.query):
        requested.add("hub")
    auto = {"hub", "wildcard"} & paths.keys()
    if re.search("不用|別用|别用|不要用|不查|禁用", args.query):
        for name, pattern in (("wildcard","wildcard|素材[庫库]"),("hub","收藏|hub"),("raf","raf")):
            if re.search(r"(?:不用|別用|别用|不要用|不查|禁用)\s*(?:" + pattern + ")", args.query, re.I):
                requested.discard(name)
                auto.discard(name)
    if family(args.model) == "nai5" and "nai" in paths:
        auto.add("nai")
    if args.lock:
        auto.clear()
    for source in sorted(requested | auto):
        if source not in paths:
            status[source] = "unconfigured"
            continue
        terms = tokens(query)
        if source == "hub" and source in requested and not args.keywords:
            terms = tokens(re.sub(r"我的|查找|查看|收藏|星標|星标|hub|列出|顯示|显示", "", args.query, flags=re.I))
        value = extras(source, paths[source], terms, args.limit, args.model)
        result[source] = value
        status[source] = "invalid" if isinstance(value, dict) else "matched" if value else "no_match"
    if card:
        card["hub"] = [h for h in result.get("hub", []) if isinstance(h, dict)
                       and norm(card["name"]) in norm(h)]
    return result


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("query", nargs="?", default="")
    p.add_argument("--edition", type=str.lower, choices=("full","sfw"))
    p.add_argument("--model", default="Krea 2")
    p.add_argument("--keywords", default="")
    p.add_argument("--lock")
    p.add_argument("--pick-character", help="Exact character stem selected for this request")
    p.add_argument("--show-recipe")
    p.add_argument("--show-lora", action="append", default=[])
    p.add_argument("--base-method", choices=("lora","builtin"))
    p.add_argument("--has-reference", action="store_true")
    p.add_argument("--reference-source", help="Local base image model for NAI or MJ")
    p.add_argument("--same-outfit", action="store_true")
    p.add_argument("--independent", action="store_true", help="Prioritize visual fit for a fresh concept")
    p.add_argument("--series", default="")
    p.add_argument("--no-memory", action="store_true")
    p.add_argument("--brief", action="store_true")
    p.add_argument("--profile", action="store_true", help="Only show the local character card")
    p.add_argument("--subject", default="", help="Local character or style name")
    p.add_argument("--alias", action="append", default=[])
    p.add_argument("--work", default="")
    p.add_argument("--era", default="")
    p.add_argument("--topic", choices=("character","style","outfit"), default="character")
    p.add_argument("--public-name", default="", help="Only a verified public entity, never the full request")
    p.add_argument("--dress-id", default="")
    p.add_argument("--offline", action="store_true")
    p.add_argument("--previous", type=int)
    p.add_argument("--limit", type=int, choices=range(1, 11), default=4)
    p.add_argument("--audit", type=Path)
    p.add_argument("--extra", choices=["wildcard","raf","hub","nai"], action="append", default=[])
    p.add_argument("--configure", "--connect", action="store_true", help="Save explicitly approved paths")
    p.add_argument("--disconnect", choices=(*SOURCES,"all"))
    p.add_argument("--confirm-legacy", choices=SOURCES, help="Confirm exactly one previously reviewed connection")
    p.add_argument("--active", action="store_true")
    p.add_argument("--status", action="store_true")
    p.add_argument("--eval-lora", action="append", help="Offline lora_eval.py dry-run, exact local stem")
    p.add_argument("--kind", choices=["style","character"], default="style")
    p.add_argument("--trigger", default="")
    for name in SOURCES:
        p.add_argument("--"+name, type=Path)
    args = p.parse_args()
    args.model = canonical(args.model)
    target = args.model
    if args.reference_source:
        args.model = canonical(args.reference_source)
        args.profile = True
        try:
            reference_plan(target, args.model, None)
        except ValueError as exc:
            p.error(str(exc))
    if args.profile:
        args.offline = True
    if not (args.status or args.configure or args.disconnect or args.confirm_legacy or args.audit or management(args.query)):
        from studio import startup
        try:
            state = startup()
        except (OSError, ValueError):
            print(json.dumps({"next_action":"repair_preferences"}))
            return
        args.edition = args.edition or state["edition"]
        if state["first_use"]:
            print(json.dumps(state, ensure_ascii=False))
            return
    if args.active:
        paths, error = settings(HOME,{})
        print(json.dumps(dict(active=sorted(paths), config_error=error)))
        return
    if args.audit:
        plan = json.load(sys.stdin) if str(args.audit) == "-" else read(args.audit)
        print(json.dumps(audit(plan), ensure_ascii=False))
        return
    overrides = {key: getattr(args, key) for key in SOURCES}
    manage = management(args.query)
    if manage:
        action, key, path = manage
        if action == "need_path":
            print(json.dumps({"need_path":key}))
            return
        if action == "status":
            args.status = True
        elif action == "disconnect":
            args.disconnect = key
        else:
            args.configure = True
            overrides[key] = path
    if args.configure or args.disconnect or args.confirm_legacy or args.status:
        try:
            if args.confirm_legacy:
                old = Path(legacy(HOME)[args.confirm_legacy])
                if not old.is_absolute():
                    raise ValueError("legacy path must be absolute")
                overrides = {args.confirm_legacy:old}
            if args.disconnect:
                configure(HOME, {}, SOURCES if args.disconnect == "all" else [args.disconnect])
            elif args.configure or args.confirm_legacy:
                configure(HOME, overrides)
            paths = connections(HOME)
            result = {k: "connected" if k in paths else "unconfigured" for k in SOURCES}
            result["approved"] = paths
            try:
                result["unverified_legacy"] = sorted(set(legacy(HOME)) - paths.keys())
            except (OSError, ValueError):
                result["config_error"] = "invalid sources.json"
        except (ValueError, KeyError, OSError) as error:
            result = dict(config_error=type(error).__name__)
    else:
        paths, args.config_error = settings(HOME, overrides)
        import community
        if re.search(r"(?:不用|不要用|別用|别用|禁用|不查|不讀|不读)(?:任何)?(?:本機|本机|本地|個人|个人)(?!法典|配方|庫裡的)", args.query):
            paths.clear()
        cues = community.extract(args.query)
        args.keywords = " ".join((args.keywords, args.subject, args.public_name, *args.alias,
                                  cues["alias"], cues["name"], args.work or cues["work"],args.era or cues["era"])).strip()
        result = discover(args, paths, HOME)
        if ("intent" in result and not args.profile and not args.no_memory
                and not re.search(r"不查(?:任何)?[庫库]|完全自由发挥|完全自由發揮|别记|別記|不要记|不要記|不记住|不記住|不留记录|不留紀錄|禁用检索|禁用檢索|(?:不用|不读|不讀|不要用|别用|別用|不查|忽略|跳过|跳過).{0,5}(?:记忆|記憶|档案|檔案|本地|本机|本機|偏好)", args.query)):
            from creative_memory import recall
            try:
                notes = recall(HOME, args.subject or (result.get("profile") or {}).get("name",""),
                               target, args.series)
                if notes:
                    result.get("brief",result)["creative_memory"] = notes
            except (ValueError, OSError):
                result["memory_error"] = "档案读取失败，原文件保留，本次不使用"
        if "intent" not in result:
            print(json.dumps(result, ensure_ascii=False))
            return
        if not args.brief and not args.reference_source and (result["intent"]["mode"] != "revise" or args.subject or args.public_name or args.dress_id):
            skip = re.search("不查(?:任何)?[庫库]|完全自由發揮|完全自由发挥|禁用檢索|禁用检索", args.query)
            if not skip:
                result["community"] = community.resolve(args.query, family(args.model),
                    subject=args.subject, public=args.public_name, aliases=args.alias,
                    work=args.work, era=args.era, topic=args.topic, catalog=paths.get("catalog"),
                    offline=args.offline or bool(community.BLOCK.search(args.keywords)), dress_id=args.dress_id)
        if args.config_error:
            result["config_error"] = args.config_error
    if args.profile and "intent" in result:
        result = dict(profile=result.get("profile"), sources=result.get("sources", {}), config_error=result.get("config_error"))
    if args.reference_source and "profile" in result:
        plan = base_route(target, args.model, result["profile"], args.base_method,
                          args.has_reference, args.same_outfit, result["sources"].get("loras"))
        result["reference"] = plan
        if plan["state"] not in ("choose_version","plan_base_image"):
            result.pop("profile", None)
    print(json.dumps(result, ensure_ascii=False))


if __name__ == "__main__":
    main()
