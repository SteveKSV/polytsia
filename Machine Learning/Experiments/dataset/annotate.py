"""Допоміжне: показ партії фрагментів і запис міток.
    python dataset/annotate.py show 1            # партія 1 (e001–e010)
    python dataset/annotate.py add "e001 sad,lov > lov" "e002 neu" ...   # мітки; після «>» — головна (якщо мітка одна — можна не писати)
"""
import json
import sys

AB = {"ang": "anger", "con": "contempt", "dis": "disgust", "fea": "fear", "fru": "frustration", "gra": "gratitude",
      "joy": "joy", "lov": "love", "neu": "neutral", "sad": "sadness", "sur": "surprise"}
F = [json.loads(l) for l in open("data/eltec500.jsonl", encoding="utf-8")]
OUT = "data/labels_eltec.jsonl"

if sys.argv[1] == "show":
    b = int(sys.argv[2]); size = int(sys.argv[3]) if len(sys.argv) > 3 else 10
    for f in F[(b - 1) * size: b * size]:
        print(f"### {f['id']} | {f['author']}, «{f['title']}» ({f['year']}) | {f['words']} сл.\n{f['text']}\n")
elif sys.argv[1] == "add":
    done = {json.loads(l)["id"] for l in open(OUT, encoding="utf-8")} if __import__("os").path.exists(OUT) else set()
    with open(OUT, "a", encoding="utf-8") as fo:
        for spec in sys.argv[2:]:
            fid, rest = spec.split(" ", 1)
            labs, _, prim = rest.partition(">")
            labs = [AB[x.strip()] for x in labs.split(",") if x.strip()]
            prim = AB[prim.strip()] if prim.strip() else labs[0]
            assert prim in labs, spec
            assert not ("neutral" in labs and len(labs) > 1), spec
            assert fid not in done, f"{fid} уже є"
            fo.write(json.dumps({"id": fid, "labels": labs, "primary": prim}, ensure_ascii=False) + "\n"); done.add(fid)
    print(len(done), "розмічено")
