"""C-line gates A1-A3: fail closed, stdlib only.

A1 structure: exactly the expected file set present (no drift, no extras).
A2 docs: W1/W2/W3 + placeholder spec non-empty; README declares TBD/empty;
    README is reviewable (vision/pillars/non-goals/contract/gates/roadmap);
    W1/W2/W3 are independently reviewable (schema + anti-gaming + acceptance).
A3 isolation & honesty: no unallowlisted evolve/gsm8k/rag_demo references;
    no import of A-line in code; no absolute parent paths in prose;
    flip_rate_empty.csv holds header only (zero data rows = zero evidence,
    not a measured zero) with byte-exact header. results/flip_rate.csv may
    hold rows only when every row has trace ids and an evidence file, and
    the README measured block matches a fresh recomputation. No invented
    numeric claims (percentages, sample sizes, metric assignments,
    decimals-as-results) in README/docs/results outside TBD/allow-number
    lines and outside that measured block.

This script is infrastructure (assertions only, stdlib only). It implements
zero bench semantics and is therefore not bench implementation code.
"""

import re
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
EXPECTED = {
    "LICENSE", "README.md", ".gitignore", ".editorconfig", ".gitattributes",
    "Makefile", "FAILURE_MODES.md",
    "docs/gates-A1-A3.md", "docs/resume-placeholder-spec.md",
    "docs/W1-environment.md", "docs/W2-runtime.md", "docs/W3-experience.md",
    "results/flip_rate_empty.csv", "results/README.md",
    "results/flip_rate.csv",              # scripted-policy numerators/denominators
    "results/flip_rate_summary.json",     # same counts, recomputed
    "results/scripted_traces.jsonl",      # baseline + replay traces for those rows
    "snapshots/w1/tasks.jsonl",           # COPY-frozen hand-authored tasks
    "snapshots/w1/manifest.json",         # sha256 of the frozen copy
    "tools/check_gates.py",  # this gate itself (infrastructure, zero bench code)
    "PHASE_LOG.md",  # phase gate log (process record, zero bench code)
    # P3-HARDEN runtime gates (infrastructure, zero bench code; no bench numbers)
    "tools/sandbox_validator.py",  # 安执：策略校验器
    "tools/golden_attacks.json",  # 安执 golden 集（危险/合法调用，纯数据）
    "tools/call_guard.py",  # 解析守卫（畸形输入零崩溃）
    "tools/agent_scoring.py",  # 三分/选人/记忆块（确定性纯函数）
    "tools/check_runtime_gates.py",  # 上述三者的 fail-closed 门（含非空性反证）
    "docs/p3-runtime-gates.md",  # 运行门说明（无杜撰数字）
    # P3-HARDEN 二轮：真实容器沙箱 + 插件执行链（补首轮「未迁移」项）
    "tools/docker_sandbox.py",  # 真实容器执行器（加固参数 + 超时 fail-closed）
    "tools/plugin_chain.py",  # 插件执行链（每步先过安执校验）
    "tools/capability_probe.py",  # Docker/GPU/沙箱 能力探测（把假设变成事实）
    # P4-NOISE-FLOOR judge 判分金标门（接线基础设施；未取证时 SKIP）
    "tools/check_judge_gold_gate.py",
    "docs/p4-noise-floor-gate.md",  # 噪声下限门说明（无杜撰数字）
    # W2 运行时最小闭环雏形（M2：契约可执行、契约可判定、空表仍诚实）
    "tools/runtime_loop.py",  # reset/step/done + 八字段轨迹 + 确定性重放
    "docs/m2-runtime-loop.md",  # M2 说明（数字均带 allow-number）
    # M3-C：8 个手写动作序列的真实轨迹（无 LLM 被调用；非 agent benchmark）
    "tools/w2_runs.py",             # runtime_loop + call_guard 序列层拒绝策略
    "tools/scripted_policies.py",   # 三个脚本策略（不读题面、不调用 LLM）
    "tools/compute_flip_rate.py",   # 重算翻转率并在漂移时失败
    "tools/run_offline_tests.py",   # 标准库测试运行器（make check 不需要 pytest）
    "results/w2_runs.jsonl",        # 8 条轨迹（verdict/evidence 自洽，非任务完成率）
    "docs/m3-runtime-runs.md",      # M3-C 说明（口径与"不许叫 benchmark"写死）
    "docs/m3-plan.md",              # M3 选型依据（环境弹药实测表 + 三项候选）
    # A 级加固：离线测试 + CI + 打包 + 预注册（基础设施与规格，零 bench 语义）
    "tests/test_runtime_loop.py",   # runtime_loop 契约/RED-GREEN 离线测试
    "tests/test_call_guard.py",     # call_guard 畸形输入零崩溃测试
    "tests/test_flip_rate.py",      # 脚本策略翻转率：确定性为 0、flaky 非 0、证据链
    "pyproject.toml",               # pytest 配置（testpaths=tests, pythonpath=tools）
    ".github/workflows/ci.yml",     # CI：pytest + A1-A3 门 + selftest
    "PREREG.md",                    # 预注册规格（H1-H3 假设/成功标准/边界）
    "tests/test_docker_sandbox_skip.py",  # 沙箱跳过判据（镜像缺失≠隔离破损）
    "tests/test_check_gates_structure.py",  # A1 结构判据纯函数单测（fake 仓库造漂移）
    "PREREG-rescue-2.md",  # Design only. Track the file without claiming a run.
    # CI 与可复现环境（基础设施，无 bench 语义）
    "requirements.txt",  # 本仓的可选/开发依赖声明
    ".github/workflows/static-checks.yml",  # CI 入口
    # OSSF gap-fix 批次（远端已跟踪；2026-11-13 补进 EXPECTED——原表漏列，门在远端树上本自红）
    ".github/dependabot.yml",  # 依赖自动升级
    ".github/workflows/packaging.yml",  # 打包构建
    ".github/workflows/pr-checks.yml",  # PR 预检
    ".github/workflows/publish.yml",  # 发布流水线
    ".github/workflows/sast.yml",  # 静态安全扫描
    "SECURITY.md",  # 安全策略声明
    # 2026-12-04 补：三份已提交但漏登的文件（ee86b9f 加 editorconfig/gitattributes，
    # 54d5996 加 Makefile）。在此之前，干净 clone 上 A1 必红——门自红，不是环境噪声。
    ".editorconfig",  # 编辑器口径
    ".gitattributes",  # 行尾/语言统计口径
    "Makefile",  # 一键重跑入口
    # 2026-12-11 补：两份已提交但漏登的文件（干净 clone 上 A1 曾报 drift）
    ".github/workflows/python-floor.yml",  # Python 版本下限 CI
    "notes/five-questions-2026-12-04.md",  # 设计问答记录
}

CSV_HEADER = "trace_id,task_id,condition,run_id,flip_occurred,flip_type,evidence_path,notes"

# Scope note: honesty & coupling prose scans cover the evidence-facing
# surfaces only (README + docs + results). LICENSE (legal boilerplate),
# PHASE_LOG.md (process record) and *.py (infrastructure) are out of scope.
PROSE_SCOPE = ["README.md", "FAILURE_MODES.md", "PREREG.md"] + sorted(
    str(p.relative_to(REPO)) for p in (REPO / "docs").glob("*.md")
) + ["results/README.md", "results/flip_rate_empty.csv"]
COUPLING_TOKENS = ("evolve", "gsm8k", "rag_demo")
ABS_PATH_TOKENS = ("/home/", "/root/", "/data1", "Administrator")
# A prohibition line names the forbidden thing without depending on it.
# Such lines (and explicit allow-coupling markers) are exempt from the
# coupling scan; everything else with a coupling token fails.
COUPLING_EXEMPT = (
    "allow-coupling",
    "禁",
    "禁止",
    "不得",
    "严禁",
    "NOT",
    "never",
    "forbidden",
    "prohibit",
)
IMPORT_ALINE_RE = re.compile(r"(?i)\bimport\b.*(A\s*线|A-line)")
HONESTY_RES = (
    re.compile(r"\d+\s*%"),  # percentage claim, e.g. 90%
    re.compile(r"\b[Nn]\s*=\s*\d+"),  # sample-size claim, e.g. N=30
    re.compile(r"\b\d+\.\d+\b"),  # decimal-as-result, e.g. 0.95
    re.compile(
        r"(?i)(accuracy|flip[\s_-]?rate|latency|score|f1|auc|"
        r"p[\s_-]?value|准确率|翻转率|延迟|得分)\s*[:=]\s*\d"
    ),
)
# A version number is not a result. Strip one from the line before scanning
# ("sentence_transformers 6.1.0" must not read as a decimal-as-result claim);
# the version itself stays in the prose.
VERSION_RE = re.compile(r"\b\d+\.\d+(?:\.\d+)+\b")
HONESTY_EXEMPT = ("TBD", "allow-number")


def fail(msg):
    print(f"FAIL: {msg}")
    sys.exit(1)


def file_set_drift(actual, expected):
    """A1 结构判据的纯函数：返回越轨描述，无漂移返回 None。

    底物是「仓库提交了哪些文件」，与 git 状态无关——所以这里只收集合，
    由调用方决定集合从 `git ls-files` 还是别处来（单测用它造 fake 仓库）。
    """
    extra = sorted(set(actual) - set(expected))
    missing = sorted(set(expected) - set(actual))
    if not extra and not missing:
        return None
    return f"A1 file set drift: extra={extra} missing={missing}"


def main():
    # 底物取 git 跟踪集，不取 rglob：rglob 会把本机 .pytest_cache/ 与本地
    # 生成的 Makefile 当"多余文件"，那是工作树噪声，不是仓库结构。
    # 判"仓库结构有没有漂移"的底物只能是它提交了哪些文件。
    tracked = subprocess.run(
        ["git", "ls-files"], cwd=REPO, capture_output=True, text=True, check=True
    ).stdout.split()
    drift = file_set_drift(tracked, EXPECTED)
    if drift:
        fail(drift)
    print(f"PASS [A1] structure: {len(EXPECTED)} files present, no drift")

    for d in [
        "docs/W1-environment.md",
        "docs/W2-runtime.md",
        "docs/W3-experience.md",
        "docs/resume-placeholder-spec.md",
        "results/README.md",
    ]:
        if not (REPO / d).read_text(encoding="utf-8").strip():
            fail(f"A2 empty doc: {d}")
    readme = (REPO / "README.md").read_text(encoding="utf-8")
    if "TBD" not in readme and "empty" not in readme:
        fail("A2 README must declare TBD/empty status")
    print("PASS [A2] docs: W1/W2/W3 + placeholder spec + results contract complete")

    lines = readme.splitlines()
    if len(lines) < 30:
        fail(f"A2-readme facade: README only {len(lines)} lines (<30), expand to reviewable depth")
    for kw in ("愿景", "W1", "W2", "W3", "非目标", "空仓契约", "门禁", "路线图", "check_gates"):
        if kw not in readme:
            fail(f"A2-readme facade: README missing required section '{kw}'")
    print("PASS [A2-readme] README is reviewable (vision/pillars/non-goals/contract/gates/roadmap)")

    for d in ("docs/W1-environment.md", "docs/W2-runtime.md", "docs/W3-experience.md"):
        text = (REPO / d).read_text(encoding="utf-8")
        if len(text) < 1000:
            fail(f"A2-pillars facade: {d} only {len(text)} chars (<1000)")
        for kw in ("字段", "schema"):
            if kw in text:
                break
        else:
            fail(f"A2-pillars facade: {d} missing schema (字段表)")
        if "反作弊" not in text and "anti-gaming" not in text:
            fail(f"A2-pillars facade: {d} missing anti-gaming")
        if "验收" not in text:
            fail(f"A2-pillars facade: {d} missing acceptance criteria")
        if "TBD" not in text or "trace_id" not in text:
            fail(f"A2-pillars facade: {d} must carry TBD + trace_id contract")
        n_rules = sum(1 for ln in text.splitlines() if re.match(r"\s*-\s*\*\*AG-W", ln))
        if n_rules < 3:
            fail(f"A2-pillars facade: {d} has {n_rules} anti-gaming rules (<3)")
    print(
        "PASS [A2-pillars] W1/W2/W3 independently reviewable (schema + anti-gaming>=3 + acceptance)"
    )

    for rel in PROSE_SCOPE:
        for ln in (REPO / rel).read_text(encoding="utf-8").splitlines():
            low = ln.lower()
            if any(t in low for t in COUPLING_TOKENS) and not any(m in ln for m in COUPLING_EXEMPT):
                fail(f"A3 isolation breach (unallowlisted coupling) in {rel}: {ln.strip()[:80]}")
            if IMPORT_ALINE_RE.search(ln) and not any(m in ln for m in COUPLING_EXEMPT):
                fail(f"A3 isolation breach (import A-line) in {rel}: {ln.strip()[:80]}")
            for pat in ABS_PATH_TOKENS:
                if pat in ln:
                    fail(f"A3 isolation breach '{pat}' in {rel}")
    for p in (REPO / "tools").glob("*.py"):
        for ln in p.read_text(encoding="utf-8").splitlines():
            s = ln.strip()
            if s.startswith(("import ", "from ")) and any(t in s.lower() for t in COUPLING_TOKENS):
                fail(f"A3 code coupling in {p.name}: {s[:80]}")
    rows = (
        (REPO / "results" / "flip_rate_empty.csv").read_text(encoding="utf-8").strip().splitlines()
    )
    if len(rows) != 1 or not rows[0].startswith("trace_id,"):
        fail("A3 csv must hold header only (zero data rows)")
    print("PASS [A3] zero coupling, no abs paths, empty-sentinel csv header-only")

    header = rows[0].strip()
    if header != CSV_HEADER:
        fail(f"A3-header drift: got '{header}'")
    print("PASS [A3-header] flip_rate_empty.csv header matches contract")

    for rel in PROSE_SCOPE:
        for i, ln in enumerate((REPO / rel).read_text(encoding="utf-8").splitlines(), 1):
            if any(m in ln for m in HONESTY_EXEMPT):
                continue
            scan = VERSION_RE.sub(" ", ln)  # version strings are not results
            for rx in HONESTY_RES:
                if rx.search(scan):
                    fail(f"A3-honesty invented number in {rel}:{i}: {ln.strip()[:80]}")
    print("PASS [A3-honesty] no invented numbers in README/docs/results")

    # Populated flip-rate rows are allowed only when trace ids and evidence
    # resolve, and only when the README block matches a fresh recomputation.
    # The empty sentinel stays header-only inside commit_problems as well.
    sys.path.insert(0, str(REPO / "tools"))
    import compute_flip_rate
    problems = compute_flip_rate.commit_problems()
    if problems:
        fail("A3-evidence " + "; ".join(problems))
    print("PASS [A3-evidence] flip-rate rows have trace ids and evidence; "
          "measured block matches recomputation")

    print("\nGATES A1-A3 PASS: empty sentinel intact; "
          "populated flip-rate is trace-linked")


if __name__ == "__main__":
    main()
