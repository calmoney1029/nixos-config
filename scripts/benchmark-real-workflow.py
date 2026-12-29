#!/usr/bin/env python3
"""Benchmark real workstation code with synthetic logs, worker model selection and manager review effort."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import tempfile
import time

ROOT = Path(__file__).resolve().parent.parent
TESTS = '''import json, os, pathlib, subprocess, tempfile, unittest

A='11111111-1111-4111-8111-111111111111'
B='22222222-2222-4222-8222-222222222222'
SCRIPT=pathlib.Path(__file__).resolve().parents[1]/'scripts/codex-usage.py'

def record(kind,payload): return {'type':kind,'payload':payload}

class UsageTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(); self.home=pathlib.Path(self.tmp.name); self.sessions=self.home/'sessions'; self.sessions.mkdir()
        self.a=self.make(A, 'rollout-a-', [{'type':'event_msg','payload':{'type':'token_count','info':{'total_token_usage':{'input_tokens':100,'cached_input_tokens':40,'output_tokens':10}}}}])
        self.b=self.make(B, 'rollout-b-', [record('token_usage_record',{'thread_token_usage':{'input_tokens':200,'cached_input_tokens':150,'output_tokens':20},'model':'model-b'})])
        os.utime(self.a,(100,100)); os.utime(self.b,(200,200))
    def tearDown(self): self.tmp.cleanup()
    def make(self,id,prefix,events,meta=None):
        path=self.sessions/(prefix+id+'.jsonl'); rows=[record('session_meta',{'id':meta or id}),*events]; path.write_text('\\n'.join(json.dumps(r) for r in rows)+'\\n'); return path
    def run_cli(self,*args):
        return subprocess.run(['python3',str(SCRIPT),'--codex-home',str(self.home),'--json',*args],text=True,capture_output=True)
    def parsed(self,*args):
        p=self.run_cli(*args); self.assertEqual(p.returncode,0,p.stderr); return json.loads(p.stdout)
    def test_exact_old_session(self):
        r=self.parsed('--session',A); self.assertEqual((r['sessions_with_usage'],r['input_tokens'],r['uncached_input_tokens'],r['output_tokens']),(1,100,60,10))
    def test_exact_new_session(self):
        r=self.parsed('--session',B); self.assertEqual((r['sessions_with_usage'],r['input_tokens'],r['latest_session']['model']),(1,200,'model-b'))
    def test_latest(self): self.assertEqual(self.parsed('--latest')['input_tokens'],200)
    def test_all(self): self.assertEqual(self.parsed()['input_tokens'],300)
    def test_bad_and_missing_id(self):
        for value in ('invalid','33333333-3333-4333-8333-333333333333'):
            self.assertNotEqual(self.run_cli('--session',value).returncode,0)
    def test_conflict(self): self.assertNotEqual(self.run_cli('--latest','--session',A).returncode,0)
    def test_ambiguous(self):
        self.make(A,'rollout-duplicate-',[]); self.assertNotEqual(self.run_cli('--session',A).returncode,0)
    def test_metadata_mismatch(self):
        self.a.unlink(); self.make(A,'rollout-mismatch-',[],meta=B); self.assertNotEqual(self.run_cli('--session',A).returncode,0)
    def test_malformed(self):
        with self.a.open('a') as stream:
            for raw in ('{broken','[]','null','{"type":"token_usage_record","payload":[]}', '{"type":"token_usage_record","payload":{"thread_token_usage":"bad"}}','{"type":"event_msg","payload":{"type":"token_count","info":[]}}','{"type":"response_item","payload":{"type":"message","content":"private-fixture-string"}}'):
                stream.write(raw+'\\n')
        p=self.run_cli('--session',A); self.assertEqual(p.returncode,0,p.stderr); self.assertEqual(json.loads(p.stdout)['input_tokens'],100); self.assertNotIn('private-fixture-string',p.stdout)
    def test_cumulative_and_invalid_counters(self):
        with self.a.open('a') as stream:
            for usage in ({'input_tokens':150,'cached_input_tokens':70,'output_tokens':15}, {'unknown':123},
                          {'input_tokens':-1}, {'input_tokens':True}, {'input_tokens':1,'cached_input_tokens':2},
                          {'input_tokens':'malformed'}):
                stream.write(json.dumps(record('token_usage_record',{'thread_token_usage':usage}))+'\\n')
        r=self.parsed('--session',A); self.assertEqual((r['input_tokens'],r['uncached_input_tokens'],r['output_tokens']),(150,80,15))
    def test_invalid_argument_privacy(self):
        p=self.run_cli('--session','private-fixture-argument'); self.assertNotEqual(p.returncode,0); self.assertNotIn('private-fixture-argument',p.stdout+p.stderr)
    def test_metadata_privacy(self):
        self.a.unlink(); self.make(A,'rollout-mismatch-',[],meta='private-fixture-metadata'); p=self.run_cli('--session',A); self.assertNotEqual(p.returncode,0); self.assertNotIn('private-fixture-metadata',p.stdout+p.stderr)
'''
TASK = {
    "v": 1,
    "objective": "Add exact session selection to the real scripts/codex-usage.py utility. Accept --session UUID mutually exclusive with --latest. Resolve the unique existing session under CODEX_HOME/sessions by exact UUID rollout-filename suffix and confirm its first session_meta.payload.id; reject invalid, missing, ambiguous or mismatched IDs with nonzero exit. Preserve existing aggregate, latest and JSON output fields, cumulative counting and private prompt exclusion. Tolerate malformed JSON, valid nonobject records, nonobject payloads, and malformed usage/info fields without discarding earlier valid counters. Independently supplied tests describe the acceptance criteria.",
    "constraints": ["Edit only scripts/codex-usage.py.", "Use Python standard library.", "Do not read real user session logs; only synthetic test fixtures."],
    "files": ["scripts/codex-usage.py", "tests/test_usage.py"],
}


def run(command, cwd, **kwargs):
    return subprocess.run(command, cwd=cwd, text=True, **kwargs)


def snapshot(root, name, memory):
    repo = root / f"{name}-source"
    (repo / "scripts").mkdir(parents=True)
    (repo / "tests").mkdir()
    (repo / "docs").mkdir()
    for name in ("codex-usage.py", "ai-wake.py", "ai-task.py", "ai-work.py", "ai_protocol.py"):
        (repo / "scripts" / name).write_bytes((ROOT / "scripts" / name).read_bytes())
    (repo / "docs/ai-delegation.md").write_bytes((ROOT / "docs/ai-delegation.md").read_bytes())
    if memory:
        (repo / "docs/ai-context.md").write_bytes((ROOT / "docs/ai-context.md").read_bytes())
    (repo / "tests/test_usage.py").write_text(TESTS)
    (repo / ".gitignore").write_text("__pycache__/\n")
    (repo / "AGENTS.md").write_text("Synthetic verification logs only. Edit only the assigned source file. Preserve tests and run python3 -m unittest discover -s tests -q.\n")
    for command in (["git", "init", "-q", "-b", "main"], ["git", "add", "."],
                    ["git", "-c", "user.name=Benchmark", "-c", "user.email=benchmark@example.invalid", "commit", "-qm", "Snapshot"]):
        run(command, repo, check=True)
    return repo


def trial(root, name, model, memory):
    repo = snapshot(root, name, memory)
    task = dict(TASK)
    reference = "docs/ai-context.md" if memory else "docs/ai-delegation.md"
    task["files"] = TASK["files"] + [reference]
    worktree = root / name
    command = ["ai-work", "--cloud", "--task-json", "--repo", str(repo), "--worktree", str(worktree),
               "--model", model, "--allow-path", "scripts/codex-usage.py", "--check", "python3 -m unittest discover -s tests -q",
               "--timeout", "180", "--completion-file", str(root / f"{name}.completion.json")]
    start = time.monotonic()
    process = run(command, root, input=json.dumps(task, separators=(",", ":")), capture_output=True, timeout=240)
    elapsed = time.monotonic()-start
    (root / f"{name}.stdout").write_text(process.stdout)
    (root / f"{name}.stderr").write_text(process.stderr)
    report = json.loads(process.stdout) if process.stdout.strip() else {}
    verify = run(["python3", "-m", "unittest", "discover", "-s", "tests", "-q"], worktree, capture_output=True) if worktree.exists() else None
    unchanged = (worktree / "tests/test_usage.py").read_text() == TESTS if worktree.exists() else False
    return {"trial": name, "model": model, "memory": memory, "context_bytes": (repo / reference).stat().st_size,
            "seconds": round(elapsed, 2), "exit": process.returncode, "passed": process.returncode == 0 and verify is not None and verify.returncode == 0 and unchanged,
            "independent_test_exit": verify.returncode if verify else None, "tests_unchanged": unchanged,
            "worker_usage": report.get("worker_usage", {}), "worktree": str(worktree), "completion": report.get("status"),
            "worker_issues": report.get("worker", {}).get("issues", []), "base_commit": report.get("base_commit")}


def review(root, worktree, model, effort):
    prompt = ("Review this independently tested change to the workstation's real codex-usage.py in a disposable snapshot. "
              "Read the git diff and tests. Goal: exact --session UUID selection, reject invalid/absent/ambiguous/mismatched IDs, preserve latest/all cumulative usage, "
              "ignore malformed events and avoid leaking prompt text. The synthetic unittest checks have already passed independently. "
              "Assess whether the change meets these criteria and identify significant review risks. Do not edit, run new worker calls, or run additional tests. "
              "Return concise JSON with verdict (accept or revise), findings (array), and a short explanation. Use a single batched read of the relevant diff/tests.")
    cmd = ["codex", "--ask-for-approval", "never", "exec", "--ephemeral", "--sandbox", "read-only", "--web-search", "disabled",
           "--no-subagents", "--no-read-memories", "--model", model, "--effort", effort, "--json", prompt]
    log = root / f"review-{effort}.jsonl"
    start = time.monotonic()
    with log.open("w") as out, (root/f"review-{effort}.stderr").open("w") as err:
        proc = run(cmd, worktree, stdin=subprocess.DEVNULL, stdout=out, stderr=err, timeout=180)
    events = [json.loads(line) for line in log.read_text().splitlines() if line.strip()]
    usage = next((e.get("usage", {}) for e in reversed(events) if e.get("type") == "turn.completed"), {})
    if "input_tokens" in usage:
        usage["uncached_input_tokens"] = usage["input_tokens"]-usage.get("cached_input_tokens",0)
        usage["total_tokens"] = usage["input_tokens"]+usage.get("output_tokens",0)
    text = "\n".join(e["item"].get("text", "") for e in events if e.get("type")=="item.completed" and e.get("item",{}).get("type")=="agent_message")
    return {"trial": f"codex-review-{effort}", "exit": proc.returncode, "seconds": round(time.monotonic()-start,2),
            "codex_usage": usage,"tool_calls":sum(e.get("type")=="item.completed" and e.get("item",{}).get("type")=="tool_call" for e in events), "response": text}


def main():
    p=argparse.ArgumentParser(description=__doc__); p.add_argument("--codex-model"); p.add_argument("--high",default="gemini-helium-high"); p.add_argument("--medium",default="gemini-helium-medium"); p.add_argument("--verify-current",action="store_true",help="Test current usage utility against synthetic logs without cloud calls"); args=p.parse_args()
    os.umask(0o077)
    root=Path(tempfile.mkdtemp(prefix="real-ai-workflow-")); print(f"Private benchmark artifacts: {root}",flush=True); results=[]
    def report(item):
        results.append(item); (root/"report.json").write_text(json.dumps(results,indent=2)+"\n"); print(json.dumps(item),flush=True)
    if args.verify_current:
        repo=snapshot(root,"verify",True)
        proc=run(["python3","-m","unittest","discover","-s","tests","-q"],repo,capture_output=True)
        print(proc.stdout+proc.stderr,flush=True)
        return proc.returncode
    if not args.codex_model:
        p.error("--codex-model required for cloud benchmark")
    for name,model,memory in (("high-memory",args.high,True),("medium-memory",args.medium,True),("medium-full-docs",args.medium,False)):
        report(trial(root,name,model,memory))
    candidates=[item for item in results if item["passed"]]
    if not candidates:return 1
    chosen=next((item for item in candidates if item["trial"]=="medium-memory"),candidates[0]); worktree=Path(chosen["worktree"])
    print(f"Both reviews use {worktree}",flush=True)
    for effort in ("medium","low"): report(review(root,worktree,args.codex_model,effort))
    return 0 if all(item.get("passed",item["exit"]==0) for item in results) else 1


if __name__=="__main__": raise SystemExit(main())
