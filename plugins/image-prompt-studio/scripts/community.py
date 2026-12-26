"""Small public metadata lookups. No prompt, authentication, uploads or persistent cache."""
import base64
import csv
import io
import json
import re
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import Request, urlopen
import zlib

ANIMA = "https://animadex.net"
KREA = "https://raw.githubusercontent.com/ukr8b3g-cmyk/Krea2-Character-Catalog/main/lists/"
MOSS = "https://huggingface.co/spaces/hide1/MOSS-Image-Character-Catalog"
DRESS = "https://raw.githubusercontent.com/hayde0096/Kisegaeningyou/main/"
BLOCK = re.compile(
    r"私設|私设|私人|私有|自設|自设|原創|原创|自創|自创|我家|自家|自有角色|"
    r"(?:不|沒|没|無|无|禁止|禁用|別|别|勿|拒絕|拒绝|關閉|关闭|停用|關掉|关掉)"
    r".{0,10}(?:[網网]|[連连聯联][線线]|[線线]上|在[線线]|外查|外部|查[證证]|搜[尋索]|查[詢询]|[檢检]索|瀏覽|浏览|web|online)|"
    r"禁[網网]|[離离][線线]|[斷断][網网]|[僅仅只]用本[地機机]|[僅仅只]用[現现]有|本[地機机]限定|"
    r"(?<![a-z])(?:oc|offline|private|original character|local only|"
    r"(?:no|without|never|do not|don['’]t|avoid|disable|skip)[ -]+(?:use |go |search |the |any )*"
    r"(?:internet|web|brows\w*|online|network|search\w*|external|lookups?))(?![a-z])", re.I)
VALID = re.compile(r"[\w .'\-()・·＆&ー]{1,72}",re.UNICODE)


def clean(value):
    return re.sub(r"[\W_]+","",str(value or "").casefold())


def extract(query):
    """Extract explicit cues locally. Unknown aliases are never sent over the wire."""
    title = re.search(r"《([^》]{1,64})》",query)
    work = title[1] if title else ""
    version = re.search(r"([\w・-]{1,14}(?:時期|时期|時代|时代|篇|形態|形态|靈基|灵基|再臨|再临|版本))",query)
    era = version[1] if version else ""
    alias = re.search(r"(?:又名|英文名|別名|别名|aka)\s*[:：]?\s*([^，,。;；()（）]{1,50})", query, re.I)
    name = ""
    marked = re.search(r"(?:角色名?|主角|人物|畫一下|画一下|畫個|画个|想畫|想画|來張|来张|畫一張|画一张|幫我畫|帮我画|畫|画)\s*[:：]?\s*(?:《[^》]+》的?)?([^,，。！？、;；（()）]{1,60})",query)
    if title:
        after = re.match(r"\s*的?\s*([^,，。！？、;；（()）]{1,45})",query[title.end():])
        if after:
            name = after[1]
    if not name and marked:
        name = marked[1]
    if not name:
        parts = re.split(r"[，,、]",query)
        if len(parts)>1 and re.fullmatch(r"\s*(?:krea\s*2|anima|moss|nai5)\s*",parts[0],re.I):
            name = parts[1]
    name = re.split(r"穿著|穿着|穿上|穿一|站在|坐在|走在|跑在|幫我|帮我|的(?:夏|冬|春|秋|造型|衣服|服裝|服装)|吧$|(?:又名|別名|别名)",name)[0]
    parenthetical = re.search(r"[（(]([A-Za-z][A-Za-z .'-]{1,45})[）)]", query)
    if era and era in name:
        name = name.split(era)[0]
    return dict(name=name.strip(" 的「」"), work=work, era=era,
                alias=alias[1].strip() if alias else parenthetical[1] if parenthetical else "")


def download(url, cap=500000):
    request = Request(url, headers={"User-Agent":"ImagePromptStudio/0.7 (public catalog lookup)",
                                    "Accept":"application/json, text/plain, */*"})
    with urlopen(request, timeout=6) as stream:
        blob = stream.read(cap+1)
    if len(blob)>cap:
        raise ValueError("metadata over limit")
    return blob.decode("utf-8-sig")


def moss_pages(fetch):
    tree = fetch("https://huggingface.co/api/spaces/hide1/MOSS-Image-Character-Catalog/tree/main")
    chunks = sorted(x["path"] for x in json.loads(tree)
                    if re.fullmatch(r"moss-index-[a-f0-9]+-v\d+-search-\d+\.txt",x["path"]))
    if not chunks:
        raise ValueError("unknown index")
    for file in chunks[:4]:
        url = MOSS+"/raw/main/"+file
        data = base64.b64decode(fetch(url,2600000))
        decoder = zlib.decompressobj(31)
        raw = decoder.decompress(data,24000000)
        if not decoder.eof:
            raise ValueError("incomplete index")
        page = json.loads(raw)
        yield url,[dict(zip(page["fields"],row[2:])) for row in page["rows"]]


def local_rows(path):
    if path.stat().st_size > 80000000:
        raise ValueError("unsupported catalog size")
    with path.open(encoding="utf-8-sig") as f:
        if path.suffix.lower()==".csv":
            return list(csv.DictReader(f))
        if path.suffix.lower()==".jsonl":
            return [json.loads(line) for line in f if line.strip()]
        data = json.load(f)
    if isinstance(data, list):
        return data
    for key in ("entries","items","results","characters","records"):
        if isinstance(data.get(key),list):
            return data[key]
    raise ValueError("unknown local format")


def select(rows, names, work, era, topic, model):
    hits = []
    for row in rows:
        if not isinstance(row,dict):
            continue
        kind = row.get("kind","")
        if kind and kind not in (topic, "artist" if topic=="style" else topic):
            continue
        if row.get("model") and not clean(row["model"]).startswith(model):
            continue
        name = str(row.get("name") or row.get("title") or "")
        series = str(row.get("copyright_name") or row.get("copyright") or row.get("work") or "")
        period = str(row.get("era") or row.get("version") or "")
        aliases = row.get("aliases") or []
        keys = [clean(name), *map(clean,aliases if isinstance(aliases,list) else [aliases])]
        if not any(n and (n==k or (len(n)>=3 and n in k)) for n in names for k in keys):
            continue
        if work and clean(work) not in clean(series + " " + name):
            continue
        if era and clean(era) not in clean(period + " " + name):
            continue
        fields = dict(name=name[:140],work=series[:100],era=period[:80])
        for key, candidates in (("community_tags",("tags","copy_tags","trigger")),("model_example",("copy_prompt","prompt"))):
            val = next((row.get(k) for k in candidates if row.get(k)),None)
            if val:
                fields[key] = (", ".join(map(str,val)) if isinstance(val,list) else str(val))[:360]
        # A class or an alternate form in parentheses is not the primary name.
        base = clean(name.split("(")[0])
        rank = 0 if names.intersection(keys) else 1 if base in names else 2 if any(
            base.startswith(n) for n in names) else 3
        hits.append((rank,fields))
    hits.sort(key=lambda item:item[0])
    if hits and hits[0][0] < 3:
        hits = [hit for hit in hits if hit[0]<3]
    return [x[1] for x in hits[:5]]


def resolve(query, model, *, subject="", public="", aliases=(), work="", era="", topic="character",
            catalog=None, offline=False, dress_id="", fetch=download):
    cues = extract(query)
    name = subject or cues["name"]
    local_names = {clean(n) for n in (name,public,cues["alias"],*aliases) if clean(n)}
    out = {"cues": cues, "topic":topic}
    if catalog and local_names:
        try:
            local = select(local_rows(Path(catalog)), local_names,work or cues["work"],era or cues["era"],topic,model)
            if local:
                return dict(out,state="local",results=local,ambiguous=len(local)>1)
            out["local"]="no_match"
        except (OSError,ValueError,TypeError,AttributeError,csv.Error):
            out["local"]="invalid"
    if offline or any(BLOCK.search(v) for v in (query, subject, work, era, *aliases)):
        return dict(out,state="offline")
    if not public and not dress_id and topic=="outfit":
        return dict(out,state="browse",source="https://hayde0096.github.io/kisegae/")
    if not public and not dress_id:
        return dict(out,state="identify" if name else "not_needed")
    if public and (not VALID.fullmatch(public) or not clean(public) or BLOCK.search(public)
                   or re.search(r"(?i)(?:\.safetensors|\.json|\.sqlite|\.png|\.ckpt|\.webp|\.csv|\.txt|\.py)$",public)):
        return dict(out,state="private_or_invalid")
    names = {clean(public)}
    try:
        if topic=="outfit":
            if not re.fullmatch(r"images[2-5]?/\d+\.(?:png|jpg|webp)\.desc\.txt",dress_id):
                return dict(out,state="browse",source="https://hayde0096.github.io/kisegae/")
            url = DRESS+dress_id
            description = fetch(url,12000).strip()
            return dict(out,state="matched" if description else "no_match",source=url,
                        results=[dict(outfit_tags=description[:400])] if description else [])
        if not public:
            return dict(out,state="not_needed")
        if model=="anima":
            url = ANIMA+"/api/"+("artists" if topic=="style" else "characters")+"/search?"+urlencode({"q":public})
            rows = json.loads(fetch(url))["results"]
            results = select(rows,names,work,era,topic,model)
        elif model=="krea2":
            url = KREA+topic+"-pass.csv"
            rows = csv.DictReader(io.StringIO(fetch(url)))
            results = select(rows,names,work,era,topic,model)
        elif model=="moss":
            results = []
            for url,rows in moss_pages(fetch):
                results = select(rows,names,work,era,topic,model)
                if results:
                    break
        else:
            return dict(out,state="unsupported")
        return dict(out,state="matched" if results else "no_match",source=url,results=results,
                    ambiguous=len(results)>1)
    except (OSError,ValueError,TypeError,KeyError,IndexError,AttributeError,csv.Error,zlib.error) as exc:
        return dict(out,state="unavailable",error=type(exc).__name__)
