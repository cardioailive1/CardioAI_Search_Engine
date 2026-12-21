"""In-process search engine: BM25F ranking, synonym expansion, typo tolerance, prefix matching, facets, snippets, suggestions.
Pure Python so it behaves the same on SQLite (local) and Postgres (Render). Rebuilt from the database on demand."""
import math, re, difflib
from collections import defaultdict, Counter

STOP = set("a an and are as at be by for from has in is it of on or that the to with we our your this these those i you can how what do does".split())
SYN = {
    "ecg": ["electrocardiogram", "ekg"], "ekg": ["ecg", "electrocardiogram"], "electrocardiogram": ["ecg", "ekg"],
    "afib": ["atrial", "fibrillation"], "af": ["atrial", "fibrillation"], "hf": ["heart", "failure"],
    "mi": ["myocardial", "infarction", "heart", "attack"], "ami": ["myocardial", "infarction"],
    "mace": ["adverse", "cardiovascular", "events"], "payer": ["insurer", "claims", "plan"], "insurer": ["payer", "claims"],
    "echo": ["echocardiogram", "ultrasound"], "echocardiogram": ["echo"], "mri": ["magnetic", "resonance", "cmr"],
    "wearable": ["iomt", "device", "monitoring"], "rpm": ["remote", "monitoring"], "scd": ["sudden", "cardiac", "death"],
    "cvd": ["cardiovascular", "disease"], "women": ["womens", "female"], "womens": ["women", "female"],
    "hospital": ["health", "system", "provider"], "risk": ["prediction", "stratification"],
}
FIELD_W = {"title": 3.0, "tags": 2.0, "body": 1.0}
K1, B = 1.4, 0.75


def stem(t):
    for suf in ("ing", "es", "s"):
        if len(t) > len(suf) + 3 and t.endswith(suf):
            return t[: -len(suf)]
    return t


def tokens(text):
    return [stem(w) for w in re.findall(r"[a-z0-9]+", (text or "").lower()) if w not in STOP]


class Index:
    def __init__(self, docs):
        """docs: list of dict(id, type, title, body, tags(list), url, scope('public'|'admin'), extra(dict))"""
        self.docs = {d["id"]: d for d in docs}
        self.tf = {}        # id -> Counter(term -> weighted tf)
        self.len = {}
        self.df = defaultdict(int)
        for d in docs:
            c = Counter()
            for field, w in FIELD_W.items():
                text = " ".join(d.get(field) or []) if field == "tags" else d.get(field, "")
                for t in tokens(text):
                    c[t] += w
            self.tf[d["id"]] = c
            self.len[d["id"]] = sum(c.values()) or 1
            for t in c:
                self.df[t] += 1
        self.N = max(len(docs), 1)
        self.avg = sum(self.len.values()) / self.N if docs else 1
        self.vocab = sorted(self.df)
        self.titles = sorted({d["title"] for d in docs if d.get("scope") == "public"} | {tg for d in docs if d.get("scope") == "public" for tg in d.get("tags") or []})

    # --- query expansion -------------------------------------------------------------------
    def _expand(self, q):
        out = []   # (term, weight)
        raw = [w for w in re.findall(r"[a-z0-9]+", q.lower()) if w not in STOP]
        for i, w in enumerate(raw):
            s = stem(w)
            if s in self.df:
                out.append((s, 1.0))
            else:
                if i == len(raw) - 1:   # last token: prefix match while typing
                    for v in self.vocab:
                        if v.startswith(s) and len(s) >= 2:
                            out.append((v, 0.6))
                near = difflib.get_close_matches(s, self.vocab, n=2, cutoff=0.78 if len(s) > 4 else 0.85)
                out += [(n, 0.7) for n in near]
            for syn in SYN.get(w, []):
                ss = stem(syn)
                if ss in self.df:
                    out.append((ss, 0.5))
        merged = {}
        for t, wgt in out:
            merged[t] = max(merged.get(t, 0), wgt)
        return merged

    def search(self, q, scope="public", types=None, limit=10, offset=0):
        terms = self._expand(q)
        scored = []
        for did, d in self.docs.items():
            if scope == "public" and d.get("scope") != "public":
                continue
            if types and d["type"] not in types:
                continue
            tf, L = self.tf[did], self.len[did]
            s = 0.0
            for t, qw in terms.items():
                f = tf.get(t, 0)
                if not f:
                    continue
                idf = math.log(1 + (self.N - self.df[t] + 0.5) / (self.df[t] + 0.5))
                s += qw * idf * f * (K1 + 1) / (f + K1 * (1 - B + B * L / self.avg))
            if s > 0:
                scored.append((s, did))
        scored.sort(key=lambda x: -x[0])
        facets = Counter(self.docs[d]["type"] for _, d in scored)
        page = scored[offset: offset + limit]
        hl = set(terms)
        results = [{**{k: v for k, v in self.docs[d].items() if k != "scope"}, "score": round(s, 3),
                    "snippet": snippet(self.docs[d].get("body", ""), hl)} for s, d in page]
        return {"query": q, "total": len(scored), "facets": dict(facets), "results": results,
                "did_you_mean": self._dym(q) if not scored else None}

    def _dym(self, q):
        words = re.findall(r"[a-z0-9]+", q.lower())
        fixed = [(difflib.get_close_matches(stem(w), self.vocab, n=1, cutoff=0.6) or [w])[0] for w in words]
        s = " ".join(fixed)
        return s if s != " ".join(words) else None

    def suggest(self, prefix, limit=6):
        p = prefix.lower().strip()
        if not p:
            return []
        starts = [t for t in self.titles if t.lower().startswith(p)]
        contains = [t for t in self.titles if p in t.lower() and t not in starts]
        return (starts + contains)[:limit]


def snippet(body, terms, width=170):
    if not body:
        return ""
    low = body.lower()
    pos = min((low.find(t) for t in terms if low.find(t) >= 0), default=0)
    start = max(0, pos - 40)
    frag = body[start:start + width].strip()
    return ("…" if start else "") + frag + ("…" if start + width < len(body) else "")
