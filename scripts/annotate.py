#!/usr/bin/env python3
"""Blind pair annotation in the browser, for the human evaluation sets.

Each annotator runs this on their own machine; nobody sees anyone else's
labels or the system's prediction. Every answer is saved immediately, so you
can close the page and resume later.

    python scripts/annotate.py --pool nli_ablation --annotator ana
    python scripts/annotate.py --pool semantic_ablation --annotator ana
    python scripts/annotate.py --pool mined_pairs --annotator ana
    python scripts/annotate.py --pairs my_pairs.json --task relation --annotator ana

Then open http://127.0.0.1:8765. Keys: 1/2/3 (relation task: 1-5), Backspace to
go back one pair. Labels go to data/evaluation/human/<pool>__<annotator>.json in
the same format as the LLM-judge files, so scripts/score_judge_pools.py --human
and scripts/evaluate_argument_check.py --labels read them directly.

Pairs files: JSON list of {"id", "sentence_a", "sentence_b"}, optionally with
"date_a"/"date_b" (shown for the relation task). Identical pairs are shown once
and the label is saved for every id.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import random
import re
import sys
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from scripts.eval_common import load_file, pair_key  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
EVAL = ROOT / "data" / "evaluation"

TASKS = {
    "same_claim": {
        "key": "same_claim",
        "question": "Do A and B report the same real-world claim or event?",
        "options": [("Same claim", True), ("Different", False), ("Unsure", None)],
        "guide": "Same claim: the same people or organisations doing the same thing at the same time, in any "
        "wording, from any outlet, with or without a site name at the end. Different: another meeting, date, "
        "delegation or company, or unrelated text, even if the wording is almost identical. "
        "Full rules and examples: data/evaluation/GUIDELINES.md.",
    },
    "contradiction": {
        "key": "contradiction",
        "question": "Do A and B contradict each other about the same event?",
        "options": [("Contradiction", True), ("No contradiction", False), ("Unsure", None)],
        "guide": "Step 1: is it the same event (same participants, occasion and time)? If not, answer No "
        "contradiction, however different the details. Step 2: if it is, can both be true at once? If not "
        "(12 vs. 2 injured; signed vs. collapsed; confirmed vs. denied), answer Contradiction. "
        "Full rules and examples: data/evaluation/GUIDELINES.md.",
    },
    "extract_event": {
        "key": "verdict", "box": ["Sentence", "Extracted event"],
        "question": "Is the extracted event correct for this sentence?",
        "options": [("Correct", "correct"), ("Wrong event type", "wrong_type"),
                    ("Not an event (nothing of this kind is reported)", "not_event"),
                    ("Event right, participants wrong", "wrong_participants"), ("Unsure", None)],
        "guide": "Correct: the sentence reports an occurrence of this type and the listed participants take part in it "
        "(missing minor participants are fine). Wrong event type: something happens, but of another type. Not an event: "
        "the trigger word does not report an occurrence here. Participants wrong: the type is right but the listed "
        "participants are not the ones involved.",
    },
    "extract_time": {
        "key": "verdict", "box": ["Sentence", "Extracted time"],
        "question": "Is the normalised value of this time expression correct?",
        "options": [("Correct", "correct"), ("Wrong value", "wrong_value"),
                    ("Not a time expression", "not_time"), ("Unsure", None)],
        "guide": "The publication date of the article is shown as the anchor: relative expressions (last week, Friday) "
        "should resolve against it. 'unresolved' is correct only when the text gives no way to resolve it.",
    },
    "extract_entity": {
        "key": "verdict", "box": ["Sentence", "Extracted entity"],
        "question": "Is the highlighted mention a correct entity of the given type?",
        "options": [("Correct", "correct"), ("Wrong type", "wrong_type"),
                    ("Not an entity / wrong span", "not_entity"), ("Unsure", None)],
        "guide": "Correct: the text names this entity and the type (person, organisation, location, country) is right.",
    },
    "lifecycle_state": {
        "key": "state", "box": ["Sentence", "Event type"],
        "question": "Which stage of the event does this sentence report?",
        "options": [],  # per item: the states of its event type, plus 'none of these' and Unsure
        "guide": "Choose the stage the sentence reports for this event (e.g. signed, held, announced). 'None of these' "
        "when it reports no stage of this event type.",
    },
    "relation_review": {
        "key": "relation",
        "question": "Same story with a different aspect (one says something, the other reports an action), or a different story?",
        "options": [("Unrelated: different story", "unrelated"), ("Consistent: same story, different aspect", "consistent"),
                    ("Unsure: keep for discussion", None)],
        "guide": "Rule added after reconciliation and applied to every pair labelled Unrelated: if both texts are "
        "about the same story and can both be true (for instance one is a statement, the other an action), the "
        "label is Consistent. Unrelated is only for genuinely different stories. See data/evaluation/GUIDELINES.md.",
    },
    "relation": {
        "key": "relation",
        "question": "How do A and B relate, given their dates?",
        "options": [("Contradiction", "contradiction"), ("Evolution", "evolution"),
                    ("Consistent", "consistent"), ("Unrelated", "unrelated"), ("Unsure", None)],
        "guide": "The dates are the publication dates of the two articles. Contradiction: the two statements are "
        "about the same story at the same time and cannot both be true. Evolution: the same story at different "
        "times, where the later statement updates the earlier one (a role, then an exclusion; proposed, then "
        "signed). Consistent: compatible statements. Unrelated: different stories after all. "
        "Full rules: data/evaluation/GUIDELINES.md.",
    },
}
POOL_TASK = {"nli_ablation": "contradiction", "semantic_ablation": "same_claim", "mined_pairs": "same_claim",
             "relation_pool": "relation", "relation_pool2": "relation", "relation_poolB": "relation", "relation_review": "relation_review",
             "extract_events": "extract_event", "extract_times": "extract_time",
             "extract_entities": "extract_entity", "lifecycle_states": "lifecycle_state"}
FAST_SECONDS = 3.0  # an answer faster than this is kept but marked, see label_pairs.py history


_MARKUP = re.compile(r"<[^>]*>?|https?://\S+|&[a-z]+;")


def readable(text: str) -> str:
    """Display form only: no HTML, links or blank runs. Ids and stored data are unchanged."""
    lines = (re.sub(r"[ \t]+", " ", line).strip() for line in _MARKUP.sub(" ", text or "").splitlines())
    out = "\n".join(line for line in lines if line)
    if len(out.split()) < 5:
        return (out + "\n[no readable text: answer Unsure]").strip()
    if len(out) > 150 and re.search(r"[A-Za-z0-9,]$", out):
        out += " [\u2026]"  # cut in the source, not by the page
    return out


def load_units(pairs_path: Path, annotator: str) -> list[dict]:
    """Group identical pairs; shuffle with a per-annotator seed (order effects differ per person)."""
    units: dict[tuple, dict] = {}
    for p in json.loads(pairs_path.read_text(encoding="utf-8")):
        key = pair_key(p["sentence_a"], p["sentence_b"])
        unit = units.setdefault(key, {"ids": [], "a": readable(p["sentence_a"]), "b": readable(p["sentence_b"]),
                                       "date_a": p.get("date_a"), "date_b": p.get("date_b"),
                                       "choices": p.get("choices")})
        unit["ids"].append(p["id"])
    out = list(units.values())
    random.Random(int(hashlib.sha256(annotator.encode()).hexdigest(), 16)).shuffle(out)
    for i, u in enumerate(out):
        u["uid"] = i
    return out


class Store:
    def __init__(self, path: Path, annotator: str, task: str, source: str) -> None:
        self.path = path
        self.data = {"annotator": annotator, "task": task, "source": source, "items": []}
        if path.exists():
            self.data = json.loads(path.read_text(encoding="utf-8"))
        self.by_id = {i["id"]: i for i in self.data["items"]}

    def save(self, ids: list[str], key: str, value, seconds: float, extra: dict | None = None, write: bool = True) -> None:
        for pid in ids:
            item = {"id": pid, key: value, "seconds": round(seconds, 1),
                    "fast": seconds < FAST_SECONDS, "labelled_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
                    **(extra or {})}
            if key == "relation":
                item["contradiction"] = None if value is None else value == "contradiction"
            self.by_id[pid] = item
        if write:
            self.write()

    def write(self) -> None:
        self.data["items"] = list(self.by_id.values())
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(json.dumps(self.data, ensure_ascii=False, indent=1), encoding="utf-8")
        tmp.replace(self.path)  # atomic: a crash never leaves a half-written file


PAGE = """<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>Pair annotation</title>
<style>
:root{--bg:#f6f6f4;--card:#fff;--ink:#1d1d1b;--muted:#6b6b66;--line:#dcdcd6;--accent:#2f5d8a}
@media (prefers-color-scheme:dark){:root{--bg:#161615;--card:#21211f;--ink:#ecece8;--muted:#9a9a93;--line:#3a3a36;--accent:#7aa7d6}}
body{margin:0;background:var(--bg);color:var(--ink);font:16px/1.5 system-ui,sans-serif}
main{max-width:860px;margin:0 auto;padding:20px 16px 60px}
header{display:flex;justify-content:space-between;align-items:baseline;gap:12px;flex-wrap:wrap}
h1{font-size:18px;margin:0}.muted{color:var(--muted);font-size:14px}
.bar{height:6px;background:var(--line);border-radius:3px;margin:12px 0 18px}.bar i{display:block;height:100%;background:var(--accent);border-radius:3px}
.q{font-weight:600;margin:0 0 12px}
.s{background:var(--card);border:1px solid var(--line);border-radius:8px;padding:14px 16px;margin:0 0 10px;white-space:pre-wrap;overflow-wrap:anywhere}
.s b{display:block;font-size:12px;color:var(--muted);letter-spacing:.05em;margin-bottom:4px}
.opts{display:flex;flex-wrap:wrap;gap:8px;margin:16px 0}
button{font:inherit;padding:10px 14px;border-radius:8px;border:1px solid var(--line);background:var(--card);color:var(--ink);cursor:pointer;min-height:44px}
button:hover,button:focus-visible{border-color:var(--accent);outline:none}
button kbd{font:12px ui-monospace,monospace;color:var(--muted);margin-right:6px}
details{margin-top:24px}.done{font-size:18px;margin-top:40px}
</style></head><body><main>
<header><h1 id="title"></h1><span class="muted" id="count"></span></header>
<div class="bar"><i id="prog" style="width:0"></i></div>
<div id="card"></div>
<details><summary>Guidelines</summary><p id="guide" class="muted"></p>
<p class="muted">Judge only from the two texts. Use Unsure rarely. Backspace goes back one pair.</p></details>
</main><script>
let S=null,pos=0,shown=0;
async function load(){S=await (await fetch('/state')).json();document.title=S.title;
 document.getElementById('title').textContent=S.title;document.getElementById('guide').textContent=S.guide;
 pos=S.units.findIndex(u=>!u.done);if(pos<0)pos=S.units.length;render();}
function esc(t){const d=document.createElement('div');d.textContent=t;return d.innerHTML}
function render(){const done=S.units.filter(u=>u.done).length;
 document.getElementById('count').textContent=done+' / '+S.units.length+' labelled';
 document.getElementById('prog').style.width=(100*done/S.units.length)+'%';
 const c=document.getElementById('card');
 if(pos>=S.units.length){c.innerHTML='<p class="done">All pairs labelled. Thank you! The file is saved: '+esc(S.out)+'</p>';return}
 const u=S.units[pos],d=(x)=>x?' <span class="muted">('+esc(x)+')</span>':'';
 c.innerHTML='<p class="q">'+esc(S.question)+'</p>'+
  '<div class="s"><b>'+esc(S.box[0])+(S.dates?d(u.date_a):'')+'</b>'+esc(u.a)+'</div>'+
  '<div class="s"><b>'+esc(S.box[1])+(S.dates?d(u.date_b):'')+'</b>'+esc(u.b)+'</div>'+
  (u.note?'<p class="muted"><b>Earlier answers:</b> '+esc(u.note)+'</p>':'')+
  '<div class="opts">'+(u.options||S.options).map((o,i)=>'<button data-i="'+i+'"'+(u.value_index===i?' style="border-color:var(--accent)"':'')+'><kbd>'+(i+1)+'</kbd>'+esc(o)+'</button>').join('')+'</div>'+
  '<p class="muted">Pair '+(pos+1)+' of '+S.units.length+(u.done?' (already labelled, choose again to change)':'')+'</p>';
 c.querySelectorAll('button').forEach(b=>b.onclick=()=>answer(+b.dataset.i));shown=performance.now();}
async function answer(i){const u=S.units[pos];const r=await fetch('/label',{method:'POST',headers:{'Content-Type':'application/json'},
 body:JSON.stringify({uid:u.uid,option:i,seconds:(performance.now()-shown)/1000})});
 if(!r.ok){alert('Not saved: '+await r.text());return}
 u.done=true;u.value_index=i;pos=S.units.findIndex((x,k)=>k>pos&&!x.done);if(pos<0)pos=S.units.findIndex(x=>!x.done);if(pos<0)pos=S.units.length;render();}
document.addEventListener('keydown',e=>{if(!S||e.target.tagName==='INPUT')return;
 if(e.key==='Backspace'){e.preventDefault();pos=Math.max(0,Math.min(pos,S.units.length)-1);render();return}
 const n=parseInt(e.key,10);if(pos<S.units.length&&n>=1&&n<=(S.units[pos].options||S.options).length)answer(n-1);});
load();
</script></body></html>"""


def unit_options(u: dict, task: dict) -> list[tuple]:
    if u.get("choices"):
        return [(c.replace("_", " "), c) for c in u["choices"]] + [("None of these", "none"), ("Unsure", None)]
    return task["options"]


def make_handler(units, store: Store, task: dict, title: str, show_dates: bool):

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):  # quiet console
            pass

        def _send(self, code: int, body: bytes, ctype: str) -> None:
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self):
            if self.path == "/":
                return self._send(200, PAGE.encode(), "text/html; charset=utf-8")
            if self.path == "/state":
                state = []
                for u in units:
                    item = store.by_id.get(u["ids"][0])
                    done = item is not None and task["key"] in item
                    opts = unit_options(u, task)
                    values = [v for _, v in opts]
                    state.append({"uid": u["uid"], "a": u["a"], "b": u["b"], "date_a": u["date_a"],
                                  "options": [label for label, _ in opts],
                                  "date_b": u["date_b"], "done": done, "note": u.get("note"),
                                  "value_index": values.index(item[task["key"]]) if done else None})
                body = {"title": title, "question": task["question"], "guide": task["guide"],
                        "options": [label for label, _ in task["options"]], "units": state,
                        "dates": show_dates, "out": str(store.path.relative_to(ROOT)),
                        "box": task.get("box", ["A", "B"])}
                return self._send(200, json.dumps(body).encode(), "application/json")
            self._send(404, b"not found", "text/plain")

        def do_POST(self):
            if self.path != "/label":
                return self._send(404, b"not found", "text/plain")
            try:
                req = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0)) or 0))
                unit = units[int(req["uid"])]
                value = [v for _, v in unit_options(unit, task)][int(req["option"])]
                store.save(unit["ids"], task["key"], value, float(req.get("seconds", 0)), unit.get("extra"))
            except (ValueError, KeyError, IndexError, TypeError) as exc:
                return self._send(400, f"bad request: {exc}".encode(), "text/plain")
            self._send(200, b"ok", "text/plain")

    return Handler


def prepare_adjudication(units: list[dict], store: Store, task: dict, names: list[str], labels: list[dict]) -> list[dict]:
    """Keep agreed pairs as they are; return only the pairs the two annotators disagree on."""
    todo, added = [], False
    for u in units:
        shown = {v: label for label, v in unit_options(u, task)}
        la, lb = (lab.get(u["ids"][0]) for lab in labels)
        agreed = la is not None and la == lb
        extra = {"source": "agreement" if agreed else "adjudication", names[0]: la, names[1]: lb}
        if agreed:
            if u["ids"][0] not in store.by_id:
                store.save(u["ids"], task["key"], la, 0.0, extra, write=False)
                added = True
            continue
        u["extra"] = extra
        u["note"] = f"{names[0]}: {shown.get(la, 'not labelled')}  \u00b7  {names[1]}: {shown.get(lb, 'not labelled')}"
        todo.append(u)
    if added:
        store.write()  # once, not once per agreed pair
    for i, u in enumerate(todo):
        u["uid"] = i
    return todo


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--annotator", help="your short name, e.g. ana (letters, digits, - or _)")
    ap.add_argument("--adjudicate", choices=sorted(POOL_TASK), metavar="POOL",
                    help="reconciliation round: show only the pairs two annotators disagree on")
    ap.add_argument("--annotators", nargs=2, metavar=("A", "B"), help="with --adjudicate: the two annotators")
    ap.add_argument("--pool", choices=sorted(POOL_TASK), help="one of the released pools in data/evaluation/")
    ap.add_argument("--pairs", type=Path, help="any pairs file instead of --pool")
    ap.add_argument("--task", choices=sorted(TASKS), help="required with --pairs")
    ap.add_argument("--port", type=int, default=8765)
    args = ap.parse_args()
    if args.adjudicate:
        if not args.annotators:
            ap.error("--adjudicate needs --annotators A B")
        args.annotator, args.pool = "adjudicated", args.adjudicate
    if not args.annotator or not re.fullmatch(r"[A-Za-z0-9_-]{1,32}", args.annotator):
        ap.error("--annotator: use letters, digits, '-' or '_' only")
    if bool(args.pool) == bool(args.pairs):
        ap.error("give exactly one of --pool or --pairs")
    if args.pool:
        pairs, task_name, name = EVAL / f"{args.pool}_blind.json", POOL_TASK[args.pool], args.pool
    else:
        if not args.task:
            ap.error("--pairs needs --task")
        pairs, task_name, name = args.pairs, args.task, args.pairs.stem.removesuffix("_blind")
    task = TASKS[task_name]
    out = EVAL / "human" / f"{name}__{args.annotator}.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    units = load_units(pairs, args.annotator)
    store = Store(out, args.annotator, task_name, str(pairs))
    title = f"{name} · {args.annotator}"
    if args.adjudicate:
        files = [EVAL / "human" / f"{name}__{n}.json" for n in args.annotators]
        missing = [str(f.relative_to(ROOT)) for f in files if not f.exists()]
        if missing:
            ap.error("no labels yet: " + ", ".join(missing))
        units = prepare_adjudication(units, store, task, args.annotators,
                                     [load_file(f, task["key"]) for f in files])
        title = f"{name} · reconciliation ({args.annotators[0]} + {args.annotators[1]})"
    server = ThreadingHTTPServer(("127.0.0.1", args.port), make_handler(units, store, task, title, any(u.get("date_a") for u in units)))
    done = sum(1 for u in units if u["ids"][0] in store.by_id)
    print(f"{len(units)} pairs ({done} already labelled). Open http://127.0.0.1:{args.port}  (Ctrl-C to stop)")
    print(f"Labels are saved to {out.relative_to(ROOT)}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopped. Run the same command to continue.")


if __name__ == "__main__":
    main()
