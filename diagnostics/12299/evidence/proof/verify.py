"""Check the frozen targets and deliberately weakened answers."""
# SPDX-License-Identifier: MIT
import argparse
import hashlib
import os
from pathlib import Path
import subprocess
import tempfile


SPEC_SHA = "8c180df3fac99450ffce43e50408946a96f2bb680beb197a0f05d59d81eb0dc8"
FUSION_SHA = "07a98877911ddf50c2698baac93e4b496c178539ff944809cd8f7352356918cf"
TARGET = "Slice12299.accepted"
FUSED = "Slice12299.fused"
SOURCE = Path(__file__).with_name("SliceProof.lean")


def digest(data):
    return hashlib.sha256(data).hexdigest()


def require(condition, what):
    if not condition:
        raise SystemExit("Check failed for " + what)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("lean", type=Path, help="path to a pinned Lean executable")
    replay = parser.add_mutually_exclusive_group()
    replay.add_argument("--kernels", action="store_true",
                        help="also use the export tools bundled with this release")
    replay.add_argument("--module-replay", action="store_true",
                        help="use the earlier module-based leanchecker on Lean 4.29")
    replay.add_argument("--export-replay", action="store_true",
                        help="use only leanexport and leanchecker from a source build")
    args = parser.parse_args()
    binary = args.lean.absolute()
    env = dict(os.environ)
    env["PATH"] = str(binary.parent) + os.pathsep + env["PATH"]
    env["LEAN_NUM_THREADS"] = "1"
    env["LEAN_PATH"] = "." + (os.pathsep + env["LEAN_PATH"] if env.get("LEAN_PATH") else "")
    text = SOURCE.read_text(encoding="utf-8")
    marker = "/- Proofs -/\n"
    require(text.count(marker) == 1, "proof section")
    spec = text.split(marker)[0] + marker
    require(digest(spec.encode()) == SPEC_SHA, "frozen specification")
    print("Specification SHA-256 (LF)", SPEC_SHA)
    print("Solution SHA-256 (LF)", digest(text.encode()))
    answer = "⟨semantics, boundary, words⟩"
    entry = "theorem accepted : Claim.{u} :="
    require(text.count(answer) == text.count(entry) == 1, "unique acceptance point")
    bad = text.replace(answer, "⟨semantics, weakBoundary, words⟩")
    changed = bad.replace(entry, "theorem accepted : SemanticClaim.{u} ∧ "
                          "WeakBoundaryClaim.{u} ∧ WordClaim.{u} :=")
    fusion = SOURCE.with_name("SliceFusion.lean").read_text(encoding="utf-8")
    fusion_spec = fusion.split(marker)[0] + marker
    require(digest(fusion_spec.encode()) == FUSION_SHA, "frozen fusion specification")
    print("Fusion specification SHA-256 (LF)", FUSION_SHA)
    print("Fusion solution SHA-256 (LF)", digest(fusion.encode()))
    # Test the specific failure of accepting bounded enumeration as a universal proof.
    claim = fusion_spec.split("def FusionClaim : Prop :=\n")[1].split(marker)[0]
    limited = claim.replace("(ops : List Op),", "(ops : List Op), ops.length ≤ 5 →")
    short = (fusion + "\nnamespace Slice12299\nuniverse u\n"
             "def ShortClaim : Prop :=\n" + limited +
             "\ntheorem short : ShortClaim.{u} := fun α xs ops _ => fused α xs ops\n"
             "theorem mustFail : FusionClaim.{u} := short\nend Slice12299\n")

    with tempfile.TemporaryDirectory(prefix="slice-proof-") as tmp:
        def run(*cmd, expected=0, save=None):
            print("$", " ".join(cmd) + ((" > " + save) if save else ""))
            exe = binary if cmd[0] == "lean" else binary.with_name(cmd[0])
            process = subprocess.run([exe, *cmd[1:]], cwd=tmp, env=env,
                                     capture_output=True, timeout=120)
            output = process.stderr
            if save:
                require(process.stdout, cmd[0] + " produced an empty export")
                (Path(tmp) / save).write_bytes(process.stdout)
                print("Export bytes", len(process.stdout), "SHA-256", digest(process.stdout))
            else:
                output += process.stdout
            log = output.decode("utf-8", errors="replace")
            print(log, end="")
            print("Exit", process.returncode)
            require(process.returncode == expected, " ".join(cmd))
            return log

        def build(name, source, *, expected=0):
            (Path(tmp) / (name + ".lean")).write_text(source, encoding="utf-8")
            log = run("lean", "-j1", "-o", name + ".olean", name + ".lean", expected=expected)
            if not expected and not name.endswith("Challenge"):
                tags = ("loop", "semantics", "boundary", "words", "weakBoundary", "accepted")
                if name == "SliceFusion":
                    tags = ("compose", "fused", "fuseAll", "migrations")
                for tag in tags:
                    require("'Slice12299." + tag + "' depends on axioms: [propext]" in log,
                            tag + " axiom audit")
                require("sorry" not in log and "error:" not in log, name + " diagnostics")
            return log

        def check_export(module, target, challenge, *extras):
            path = module + ".ndjson"
            run("leanexport", module, "--", target, *extras, save=path)
            run("leanchecker", "--silent", "--from-export", path)
            if not args.kernels:
                return
            run("leanchecker-paranoid", "--silent", "--from-export", path)
            for checker in ("con-leche", "con-ron"):
                log = run(checker, "--verified", "--jobs=1", "--compare", challenge, path)
                require("axiom " + target + " justified by the solution" in log,
                        checker + " must certify " + target)

        run("lean", "--version")
        if args.export_replay:
            require(env["LEAN_PATH"] == ".", "use the source build's own library")
            for name in ("lean", "leanexport", "leanchecker"):
                print(name, "SHA-256", digest(binary.with_name(name).read_bytes()))
            lib = binary.parent.parent / "lib/lean/Init/Data/Array/Lemmas.olean"
            print("Array.Lemmas.olean SHA-256", digest(lib.read_bytes()))
        build("SliceProof", text)
        build("SliceFusion", fusion)
        print("Negative control A. The fixed target must reject the restricted answer.")
        bad_log = build("WrongAnswer", bad, expected=1)
        require("type mismatch" in bad_log.lower() and "weakBoundary" in bad_log and
                "BoundaryClaim" in bad_log and bad_log.count("error:") == 1,
                "diagnostic at the restricted answer")
        if args.kernels:
            print("Negative control B. The weaker target compiles on its own.")
            build("Weak", changed)
            # Only the challenge has a hole. The checked solution never imports it.
            challenge = spec + "axiom accepted : Claim.{u}\nend Slice12299\n"
            build("Challenge", challenge)
            for name in ("Challenge", "Weak"):
                run("leanexport", name, "--", TARGET, save=name + ".ndjson")
            for checker in ("con-leche", "con-ron"):
                log = run(checker, "--verified", "--jobs=1", "--compare",
                          "Challenge.ndjson", "Weak.ndjson", expected=1)
                require(TARGET in log and "another type" in log,
                        checker + " must reject the changed target")
        print("Negative control C. The fusion target must reject a five-step limit.")
        short_log = build("Short", short, expected=1)
        require("type mismatch" in short_log.lower() and "ShortClaim" in short_log and
                "FusionClaim" in short_log and short_log.count("error:") == 1,
                "diagnostic at the length restriction")
        print("Rebuild the original solutions.")
        build("SliceProof", text)
        build("SliceFusion", fusion)
        if args.module_replay:
            log = run("leanchecker", "--verbose", "SliceProof", "SliceFusion")
            for name in ("SliceProof", "SliceFusion"):
                require("replaying " + name in log, name + " module replay")
        if args.kernels or args.export_replay:
            check_export("SliceProof", TARGET, "Challenge.ndjson")
            if args.kernels:
                build("FusionChallenge", fusion_spec + "axiom fused : FusionClaim.{u}\nend Slice12299\n")
                run("leanexport", "FusionChallenge", "--", FUSED, save="FusionChallenge.ndjson")
            check_export("SliceFusion", FUSED, "FusionChallenge.ndjson", "Slice12299.migrations")
    print("PASS")


if __name__ == "__main__":
    main()
