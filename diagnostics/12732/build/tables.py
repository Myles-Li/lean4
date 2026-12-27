from pathlib import Path
from statistics import median
import json

def data(name):
    return json.loads(Path(name).read_bytes())

def cells(nums):
    x,y = nums
    delta=[b-a for a,b in zip(x,y,strict=True)]
    return f"{median(x):.1f} | {median(y):.1f} | {median(delta):+.1f} | {min(delta):+.1f} to {max(delta):+.1f} | {sum(d>0 for d in delta)}/{len(delta)} |"

def table_header():
    print("| Case | Stock median | Candidate median | Median paired change | Paired range | Slower pairs |")
    print("| --- | ---: | ---: | ---: | ---: | ---: |")

def lsp():
    main=data("audit/stage1/comparison.json")
    stress=data("audit/stage1/stress-comparison.json")["stress"]
    table_header()
    for d,case,label in ((main,"private","Private"),(main,"meta-repeated","128 settings"),(stress,None,"4,096 keys")):
        for operation in (["build","lsp"] if case else ["lsp"]):
            rows = [r for r in d["rows"] if r["round"] and (case is None or r["case"]==case)]
            xy = [[r[operation]["ms"] for r in rows if r["label"] == a] for a in ("stock","candidate")]
            assert all(len(v)==6 for v in xy)
            print("| "+label+" · "+dict(build="Lake",lsp="LSP")[operation]+" |",cells(xy))

def cli(metric,source="evidence/cli.json"):
    d=data(source)
    table_header()
    for mode in ("batch","inServer"):
        for phase in ("fresh","save","load"):
            rows = [r for r in d["runs"] if r["n"] and r["mode"]==mode and r["phase"]==phase]
            xy=[[r[metric] for r in rows if r["arm"]==a] for a in ("base","patched")]
            print("| "+mode+" · "+phase+" |",cells(xy))

if __name__ == "__main__":
    lsp()
    print()
    cli("wall_ms")
    print()
    cli("cpu_ms")
    print()
    cli("wall_ms","evidence/cli-equal.json")
    print()
    cli("cpu_ms","evidence/cli-equal.json")
