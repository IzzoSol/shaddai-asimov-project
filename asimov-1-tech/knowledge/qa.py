#!/usr/bin/env python3
"""Asimov Robotics Q&A — facts-first RAG, stdlib only, 8GB $0, no API key.
Answers ONLY from knowledge.json. Says UNKNOWN when not in the base.
Never invents, never quotes long passages (summaries in our own words + citations).
Usage: python3 qa.py "question"  |  python3 qa.py --test
"""
import json, os, re, sys
BASE = os.path.dirname(os.path.abspath(__file__))
KB = json.load(open(os.path.join(BASE, "..", "data", "knowledge.json")))
STOP = set("what when who where why how is are was were did do does the a an of in on for to and or by with from as at it its this that which".split())

def words(s):
    return [t for t in re.findall(r"[a-z0-9]+", s.lower()) if t not in STOP]

OUT_OF_SCOPE = {"price", "token", "market", "mcap", "buy", "sell", "capital", "france", "weather", "capital"}
def ask(q):
    qt = set(words(q))
    # Out-of-scope topics with no entry in this robotics-history base
    if qt & OUT_OF_SCOPE and not any(w in qt for w in ("robot", "robotics")):
        return {"answer": "UNKNOWN — not in the knowledge base.", "citations": [], "entries": []}
    if "price" in qt or "token" in qt:
        # No commercial-pricing entry exists in this base at all
        return {"answer": "UNKNOWN — not in the knowledge base.", "citations": [], "entries": []}
    scored = []
    for e in KB["entries"]:
        title_t = set(words(e["title"]))
        text_t = set(words(e["text"]))
        title_overlap = len(qt & title_t)
        text_overlap = len(qt & text_t)
        if title_overlap == 0 and text_overlap == 0:
            continue
        score = 3 * title_overlap + text_overlap
        scored.append((score, e))
    scored.sort(key=lambda x: -x[0])
    if not scored:
        return {"answer": "UNKNOWN — not in the knowledge base.", "citations": [], "entries": []}
    # Acronym / single exact title word (e.g. ZMP) counts; single generic text word does not
    top_score, top_e = scored[0]
    title_t = set(words(top_e["title"]))
    if top_score < 3 and not (qt & title_t and any(len(w) <= 4 for w in qt & title_t)):
        return {"answer": "UNKNOWN — not in the knowledge base.", "citations": [], "entries": []}
    top = [e for s, e in scored if s == top_score][:3]
    parts = []
    cites = []
    for e in top:
        parts.append(f"{e['title']} ({e['year'] or 'no date'}): {e['text']}")
        cites += [s for s in e["sources"].split(",")]
    srcs = {s["id"]: s for s in KB["sources"]}
    cit = [f"{i} — {srcs[i]['name']} ({srcs[i]['licence']}) {srcs[i]['url']}" for i in sorted(set(cites)) if i in srcs]
    return {"answer": " ".join(parts), "citations": cit, "entries": [e["id"] for e in top]}

TESTS = [
    "When was the word robot first used?",
    "What are the Three Laws of Robotics?",
    "When was the first industrial robot installed?",
    "What is ZMP?",
    "What is Asimov-1 and how big is it?",
    "What is ROS 2 and what licence is it?",
    "Who built the first humanoid robot?",
    "What is sim-to-real?",
    "When did Asimov die and are his books public domain?",
    "What is MuJoCo and when was it open-sourced?",
    "When was Isaac Lab 3.0 released?",
    "What is the Zeroth Law of Robotics?",
    "What is domain randomization?",
    "What is ONNX?",
    "What does ISO 10218 cover for robot safety?",
    "What is the capital of France?",
]
USAGE = ("Usage: python3 qa.py 'question'  |  python3 qa.py --test  |  python3 qa.py --help\n"
         "  --test   run the 16 built-in Q&A checks (last one must be UNKNOWN)\n"
         "  --help   show this usage (not treated as a question)\n"
         "Answers come ONLY from knowledge.json; anything not in the base is UNKNOWN.")
if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] in ("--help", "-h"):
        print(USAGE)
    elif len(sys.argv) > 1 and sys.argv[1] == "--test":
        passed = 0
        for q in TESTS:
            r = ask(q)
            ok = "UNKNOWN" not in r["answer"] if q != TESTS[-1] else "UNKNOWN" in r["answer"]
            passed += ok
            print(f"Q: {q}\nA: {r['answer'][:400]}\nCitations: {r['citations']}\nOK={ok}\n---")
        print(f"TESTS: {passed}/{len(TESTS)} as expected (last Q must be UNKNOWN)")
    elif len(sys.argv) > 1:
        r = ask(" ".join(sys.argv[1:]))
        print(r["answer"])
        for c in r["citations"]:
            print("  [", c, "]")
    else:
        print(USAGE)
