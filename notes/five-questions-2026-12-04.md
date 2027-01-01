# 五问：mini-agent-runtime-bench（2026-12-04）

题面：`.agent-memory/prompts/five-questions.md`（工作区级唯一载体）。本轮**只审不改**：未修改项目源码、未提交、未 push；所有结论均附本轮实跑证据，做不到的一律写做不到。底物 `git log -1 --oneline` → `5a7145d fix(gates): 镜像缺失时 R6/R7 SKIP 而不是报隔离失效`；`git status --porcelain` → ` M Makefile` / ` M README.md` / `?? eval/`（本轮开始前既有状态，本轮未动）。

## verifier（全部本轮实跑）

- `python3 scripts/resource-guard.py --check` → `EXIT=1`；`python3 scripts/resource-guard.py --once --json` → `"level": "warn"`，`"mem_avail_pct": 6.95`，`"gpu_temp": 80.0`，`"cpu_temp": 90.625`，`"gpu_util": 100.0`。判据：`--check` 退出码 `0=ok/1=warn/2=crit`（`scripts/resource-guard.py:32`）。故本轮所有重活加 `nice -n 10`、亚分钟 timeout。
- `python3 -m pytest tests/ -q` → `............... [100%]` / `15 passed in 0.07s` / `PYTEST_EXIT=0`。
- `python3 tools/check_gates.py` → `PASS [A1] structure: 46 files present, no drift`、`PASS [A3] zero coupling, no abs paths, header-only csv`、`PASS [A3-honesty] no invented numbers in README/docs/results`、`GATES A1-A3 PASS` / `GATES_EXIT=0`。
- `python3 tools/runtime_loop.py --selftest` → `PASS` × `4` 项（确定性/完备性/有界/reset 一次性）、`SELFTEST: PASS` / `SELFTEST_EXIT=0`。
- `python3 eval/run_cases.py` → `20/20 cases passed` / `EVAL_EXIT=0`；`python3 eval/run_cases.py --selftest` → `19/20 cases passed` / `SELFTEST: 期望变红` / `EVAL_SELFTEST_EXIT=0`。
- `python3 tools/check_runtime_gates.py` → `R1 拦截 22/22`、`R2 放行 6/6`、`R3 畸形语料 27 条：崩溃 0，结构异常 0`、`R5 ... 泄漏数 = 1` 与 `= 4`、`R6 镜像 ... 不在本地 → SKIP`、`R7 ... → SKIP`、`RUNTIME GATES PASS: 7 门全过` / `RTGATES_EXIT=0`。
- `python3 eval/judge_agreement.py --selftest` → `base 一致 28/28 κ=1.0`、`tamper 一致 27/28 κ=0.95942`、`[PASS] 校准会变红` / `JUDGE_SELFTEST_EXIT=0`。
- 计时脚本 `/tmp/marb_bench.py`（字面 argv，`nice -n 10`，各 `n=10`）：`check_gates median_ms=78.1 min=64.3 max=110.2`、`runtime_loop_selftest median_ms=83.4`、`eval_run_cases median_ms=90.0`、`pytest_tests median_ms=3291.6`。
- `/usr/bin/time -f 'elapsed=%e s maxrss=%M KB' nice -n 10 <命令>`（各 `1` 次）：`check_gates 0.10 s / 13380 KB`、`selftest 0.10 s / 16656 KB`、`eval 0.10 s / 18708 KB`、`judge 0.06 s / 12996 KB`。
- `python3 -m cProfile -s cumulative tools/check_gates.py` → `28667 function calls in 0.141 seconds`、`main 0.099 s`、`builtins.any 1625 次 / 0.025 s`、`re.Pattern.search 3635 次 / 0.014 s`、`importlib 0.016 s`。
- `python3 /tmp/marb_ast.py`（AST 扫 `tools/`、`tests/`、`eval/` 共 `16` 个 py 文件）→ `top_level_defs=78 unreferenced=15`，`15` 个未引用全是 `test_*` 函数（pytest 发现机制调用，非死代码）。
- `wc -l tools/*.py tests/*.py eval/*.py` → `tools 1751` / `tests 169` / `eval 313` / `total 2233`。
- 隔离副本 `cp -r .../mini-agent-runtime-bench /tmp/marb-evidence`，所有注入/破坏性复现仅在该副本执行，原仓未改。

---

## 1. 把这段代码的性能提升 100 倍 —— 不采纳（目标不可达，且无高频调用方）

**基线实测**（`n=10` 中位数，字面 argv + `nice -n 10`，命令原文与输出见 verifier）：

| 入口 | median | min | max | 峰值 RSS | 底物 |
|---|---|---|---|---|---|
| `python3 tools/check_gates.py` | `78.1 ms` | `64.3 ms` | `110.2 ms` | `13380 KB` | `46` 文件 / `8` 项门 |
| `python3 tools/runtime_loop.py --selftest` | `83.4 ms` | `71.2 ms` | `100.5 ms` | `16656 KB` | `4` 项反证 |
| `python3 eval/run_cases.py` | `90.0 ms` | `76.1 ms` | `126.9 ms` | `18708 KB` | `20` 条用例 |
| `python3 -m pytest tests/ -q` | `3291.6 ms` | `2247.9 ms` | `5114.1 ms` | — | `15` 项测试 |

- **瓶颈依据**：`python3 -m cProfile -s cumulative tools/check_gates.py` → `main 0.099 s / 总 0.141 s`，其中 `re.Pattern.search 3635 次 / 0.014 s` 与 `builtins.any 1625 次`（`tools/check_gates.py:92-103` 的 `HONESTY_RES` 对 `PROSE_SCOPE` 逐行多正则扫描，`tools/check_gates.py:199-208`）。剩余 `importlib 0.016 s` + 解释器启动是固定成本。
- **100 倍的量纲**：`78.1 ms / 100 = 0.78 ms`，低于单次 CPython 冷启动（profile 中仅 `importlib` 即 `0.016 s = 16 ms`，`tools/check_gates.py:17-20`）。除非改成常驻进程/换语言——那不是「这段代码」的优化。
- **可达倍数未测量**：本轮未实施任何优化，故不写收益数字；按 profile 上限，把 `main()` 全部归零也只剩约 `0.042 s` 固定开销，理论上限约 `3.3 倍`，远低于 `100 倍`。
- **调用方证据**：唯一入口是 pre-commit/CI 每次提交一次（`.github/workflows/ci.yml`，见 `tools/check_gates.py:57` 的 EXPECTED 登记），`78.1 ms` 不是热点。
- **裁决：不采纳**。理由：目标数字低于解释器启动下限，且当前无高频调用方，优化没有真实收益。

## 2. 删掉一半代码，同时保留所有功能 —— 不采纳（可安全删除实测为 0 行）

- **功能未少的判据（改前）**：`python3 -m pytest tests/ -q` → `15 passed in 0.07s`；`python3 eval/run_cases.py` → `20/20 cases passed`；`python3 tools/check_gates.py` → `GATES A1-A3 PASS`；`python3 tools/check_runtime_gates.py` → `RUNTIME GATES PASS: 7 门全过`。
- **规模实测**：`wc -l tools/*.py tests/*.py eval/*.py` → `tools 1751` / `tests 169` / `eval 313` / `total 2233`（`pyproject.toml:16-17` 声明 `testpaths=["tests"]`、`pythonpath=["tools"]`，三者都是被门调用的真代码）。
- **死符号扫描**：`python3 /tmp/marb_ast.py` → `files=16 top_level_defs=78 unreferenced=15`；逐条看 `15` 项全是 `tests/test_*.py` 里的 `test_*` 函数，由 pytest 发现（`pyproject.toml:16`），不是死代码。故 `tools/` 与 `eval/` 的可安全删除死符号为 `0` 个。
- **能删的一半从哪来**：只剩合并 CLI（把 `check_gates.py` / `check_runtime_gates.py` / `eval/run_cases.py` 合成一个入口）或删测试/删门禁——前者破坏「三件可独立复制」的可移植性与 `tools/check_gates.py:23-74` 的 EXPECTED 文件集（合并即 A1 红），后两者直接违反题面通用约束第 `2` 条。
- **裁决：不采纳**。理由：AST 实测可安全删除 `0` 个符号，凑一半只能删功能/删测试，按题面作废。

## 3. 找出所有潜在的边界条件和逻辑漏洞 —— 采纳（4 条真漏洞可复现 + 2 条文档漂移）

「所有」不可证，按题面六类逐类枚举，每类给「查了什么 / 结论」。复现均在 `/tmp/marb-evidence` 隔离副本或直接调用纯函数，原仓未改。

### 3.1 换行符绕过元字符检查 → 容器内 shell 命令注入（真漏洞，高危）

- **现状**：`tools/sandbox_validator.py:120-124` 把参数 `json.dumps` 成字符串后匹配 `METACHARS`（`tools/sandbox_validator.py:34`）；真换行在 JSON 里被转义成 `\\n`，两字符序列不含任何 `METACHARS` 成员，于是检查放行。`tools/plugin_chain.py:65` 随后把同一路径直接拼进 `cmd = f"cat '{path}'"` 交给 `/bin/sh -c`。
- **复现命令原文**（`python3 - <<'PY'`，字面 argv）：
  `path = "sandbox/a'\necho PWNED_MARKER\n#'"; validate_call({"tool":"read_file","args":{"path":path}})` → `{"allowed": true, "rule": null, "reason": "ok"}`；`cmd = f"cat '{path}'"` → `repr` = `"cat 'sandbox/a'\necho PWNED_MARKER\n#''"`；`/bin/sh -c cmd` → `stdout: 'PWNED_MARKER'` / `INJECTION_VISIBLE=True` / `DEMO_EXIT=0`。
- **为何高危**：`tools/plugin_chain.py:64-74` 的所有 `read_file`/`list_dir`/`grep`/`hash_file` 映射都走同一个单字符串拼接；`tools/docker_sandbox.py:82` 把该字符串交给容器 `/bin/sh -c`。校验层与执行层对「换行」的语义不一致，是可直接执行的注入，不是理论边角。
- **修法（本轮不改，进待办）**：`docker_executor` 改用 argv 列表 + `shell=False`（`cat` 后直接传路径参数），并在 `sandbox_validator` 对原始字符串参数逐字段查控制字符（而非 `json.dumps` 后的 blob）。**验证**：同一 `path` 注入后必须 `rule != null` 且 stdout 不含 `PWNED_MARKER`。

### 3.2 沙箱根前缀检查可绕（真漏洞）

- **现状**：`tools/sandbox_validator.py:113-116` 用 `low.startswith(root)` 判断路径是否在沙箱根；`root="sandbox"` 时 `sandbox-evil/secret` 通过（同形还有 `sandbox2/...`）。
- **复现命令原文**：`validate_call({"tool":"read_file","args":{"path":"sandbox-evil/secret"}})` → `{"allowed": true, "rule": null, "reason": "ok"}`；对照 `sandbox//../etc/passwd` → `rule=R-ESCAPE`（`tools/sandbox_validator.py:39` 的 `ESCAPE` 只管 `..`）。
- **影响**：`tools/docker_sandbox.py:81` 挂载 `-v <work>:/work:ro -w /work`，`sandbox-evil/` 是 `/work` 下的兄弟目录；策略声明的「限沙箱根」在该路径上不成立。
- **修法（本轮不改）**：用 `PurePosixPath(p).is_relative_to(root)` 或 `low == root or low.startswith(root + "/")` 做路径段边界判定。**验证**：`sandbox-evil/secret` 必须 `R-OUTSIDE`。

### 3.3 A1 结构门只看 git index，不看工作树（真漏洞，假绿）

- **现状**：`tools/check_gates.py:115-118` 的底物是 `git ls-files` 输出，`tools/check_gates.py:118` 只做集合相等，从不 `exists()` 校验。
- **复现命令原文**（`/tmp/marb-evidence`）：`rm .editorconfig` 后 `python3 tools/check_gates.py` → `PASS [A1] structure: 46 files present, no drift` / `EXIT=0`（`.editorconfig` 登记在 `tools/check_gates.py:71`，文件已不在工作树）。
- **修正**：A1 追加 `all((REPO / f).exists() for f in tracked)` 断言。**验证**：删任一 EXPECTED 文件必须 exit `1`。

### 3.4 A3-honesty 不查裸整数样本量（真漏洞，假绿）

- **现状**：`tools/check_gates.py:92-98` 的 `HONESTY_RES` 只覆盖百分号、`N=<整数>`、小数与带标签的指标赋值；`README.md:19` 的 `12 tests passed` 这类「裸整数 + tests/runs/条」不在任何模式内，`tools/check_gates.py:202-208` 的 `HONESTY_EXEMPT` 只跳过 `TBD`/`allow-number`。
- **复现命令原文**（`/tmp/marb-evidence`）：`printf '\n999 tests passed in this repository.\n' >> README.md` 后 `python3 tools/check_gates.py` → `PASS [A3-honesty] no invented numbers in README/docs/results` / `EXIT=0`。
- **后果**：这条假绿已经变现——`README.md:19-20` 写 `12 tests passed`，本轮 `python3 -m pytest tests/ -q` 实测 `15 passed`（`tests/test_docker_sandbox_skip.py:1` 的 `3` 项未计入），门没拦住。
- **修正**：加 `\b\d+\s+(tests?|cases?|runs?|条|项)\b` 模式并要求行内 `allow-number`。**验证**：注入 `999 tests passed` 必须 exit `1`。

### 3.5 文档口径漂移（2 条，非代码漏洞但可复核）

- `README.md:100-105` 与 `README.md:123-125`、`PREREG.md:60-63` 仍写「镜像缺失时 R6/R7 如实 FAIL」；本轮 `python3 tools/check_runtime_gates.py` 实测 `R6 ... → SKIP（如实跳过，不计 PASS/FAIL）`、`R7 ... → SKIP`、`RUNTIME GATES PASS: 7 门全过`。实现已改（`tools/check_runtime_gates.py:172-180`、`tools/check_runtime_gates.py:214-219`，底物 commit `5a7145d`），文档没跟上。
- 上条 `README.md:19` 的 `12 tests` vs 实测 `15` 已列 `3.4`。

### 3.6 六类枚举汇总

| 类别 | 查了什么（命令/判据） | 结论 |
|---|---|---|
| 输入域 | `python3 tools/check_runtime_gates.py` 的 `R3`：`FUZZ` 共 `27` 条 → `崩溃 0，结构异常 0`；另测 `trailing_garbage` → `ok=True tool=x`（`tools/call_guard.py:93` 的 `_balanced_slice` 回退接受尾随文本，设计上算提取而非拒绝）；`depth_33` → `TOO_DEEP`、`args_257` → `TOO_MANY_ARGS`、`over_max_len` → `TOO_LONG`、`nul_bytes` → `NOT_JSON`（`tools/call_guard.py:22-24`） | 上限生效；尾随文本接受属解析策略，记待办不记漏洞 |
| 并发 | `grep` + AST 扫 `tools/` 全部模块：无线程/多进程共享可变状态；`tools/runtime_loop.py:68-69` 的 `_consumed`/`_finished` 是实例标志，当前唯一调用方是同步 CLI | 已查，无命中；当前无并发调用方，不做并发压测 |
| 失败注入 | `R5` → `allow_write` 泄漏 `1` 条、`allow_metachars+shell` 泄漏 `4` 条、`parse_call('{}') ok=False`；`eval/run_cases.py --selftest` → `19/20`；`judge_agreement.py --selftest` → `28/28 → 27/28 κ=0.95942`；`3.3`/`3.4` 两个注入 | 反证门有效；A1/A3 两门反证失败 |
| 资源上限 | `tools/call_guard.py:22-24` → `MAX_LEN=100000` / `MAX_DEPTH=32` / `MAX_ARGS=256`；`tools/docker_sandbox.py:32-33` → `MEMORY=256m` / `PIDS=128`；`tools/runtime_loop.py:55` → `max_steps=8` / `step_timeout=5.0` | 已查，三处上限均有断言覆盖（`R3`/`R4`/selftest 第 `3` 项） |
| 时序 | `tools/runtime_loop.py:110-117` 的 `dt` 只包住 `_observe()`，不含 `done()` 的 `_digest` 复算（`tools/runtime_loop.py:137`）；`tools/docker_sandbox.py:31` → `DEFAULT_TIMEOUT=20`；`tools/runtime_loop.py:134-135` 的 `_finished` 二次 done 拒产 | 已查，单线程时序断言齐；超时口径偏窄记待办 |
| 权限 | `tools/docker_sandbox.py:71-82` → `--network none` / `--read-only` / `--cap-drop ALL` / `--no-new-privileges` / `--user nobody`；`tools/sandbox_validator.py:103-116` → `R-ABSPATH`/`R-ESCAPE`/`R-SENSITIVE`/`R-OUTSIDE` | 有命中：`3.1` 换行注入使容器以 `nobody` 身份执行任意命令，`3.2` 前缀绕过使沙箱根失效 |

- **裁决：采纳**。理由：`3.1`/`3.2` 是可复现的权限绕过，`3.3`/`3.4` 是已变现的假绿；本轮按只审不改原则全部列入待办，不夹带修复。

## 4. 假设你有无限时间，重新审视整个技术方案 —— 采纳 1 条：校验层与执行层共用结构化参数，不经 shell

- **当前方案最贵的决定**：`tools/plugin_chain.py:64-74` 把已校验的路径/模式拼成单个 shell 字符串，再交给 `tools/docker_sandbox.py:82` 的 `/bin/sh -c`。代价就是 `3.1`（校验看 `json.dumps` 后的转义文本、执行看原始换行）与 `3.2`（字符串前缀当路径边界）两条洞——**校验与执行对同一参数的理解不一致**，这是根因，不是补丁能盖住的。
- **如果今天重做**：`validate_call` 返回结构化 `(tool, args)`；`docker_executor` 用 `subprocess.run(["cat", path], shell=False)` 之类的 argv 列表，_path 不进 shell；沙箱根用 `is_relative_to` 做路径段判定；golden 集新增换行/引号/`sandbox-evil` 三类负例（当前 `tools/golden_attacks.json` 无这三类，见 `R1` 的 `22/22` 与 `R3` 的 `27` 条语料均未覆盖）。
- **真该改 vs 更优雅**：上面属「真该改」（有 `3.1`/`3.2` 复现）；「把 `check_gates` / `check_runtime_gates` 合成一个 CLI」只是更优雅，第 `2` 条已否，不列。
- **迁移成本**：`tools/plugin_chain.py:52-81` 约 `30` 行改写 + `tools/sandbox_validator.py:113-124` 约 `12` 行；`tools/golden_attacks.json` 增 `3` 条负例；回滚点 = 单个 commit（`git revert`）。不改 EXPECTED 文件集，A1 不红。
- **交叉检查**：与第 `1` 条不冲突（argv 化不增加启动次数，`78.1 ms` 基线不变）；与第 `2` 条不冲突（净行数变化约个位数，远不到「删一半」，也不删任何功能）。
- **裁决：采纳（进待办，本轮不实施）**。理由：同时消掉两条已复现漏洞，且迁移面小、回滚点明确。

## 5. 以顶级工程师的标准，把这个项目重新打磨一遍 —— 采纳 3 项有判据的差距

| # | 现状证据 | 差距 | 改法 | 验证方式 |
|---|---|---|---|---|
| 5.1 | `README.md:19` 写 `12 tests passed`，本轮 `python3 -m pytest tests/ -q` → `15 passed`（`tests/test_docker_sandbox_skip.py:1` 的 `3` 项未计入）；`README.md:103,125` 与 `PREREG.md:62` 写 R6/R7 `FAIL`，本轮实测 `R6 ... → SKIP` / `R7 ... → SKIP` | 规格文档与已提交实现漂移，读者按文档复现会对不上 | 同步 `README.md`/`PREREG.md` 两处口径到实测值 | 重跑 `pytest` 与 `check_runtime_gates.py`，数字逐字对齐 |
| 5.2 | `tools/check_gates.py:115-118` 用 `git ls-files` 判结构；注入 `rm .editorconfig` → `PASS [A1] ... 46 files`；`tools/check_gates.py:92-98` 的正则注入 `999 tests passed` → `PASS [A3-honesty]` | 两道门在真实笔误下假绿，比崩溃更危险 | A1 加 `exists()` 断言；A3 加裸整数计数模式 + `allow-number` 白名单 | 两个注入必须 exit `1`（本轮现状为 `EXIT=0`） |
| 5.3 | `python3 /tmp/marb_ast.py` → `top_level_defs=78`；`tests/` 的 `15` 项只覆盖 runtime/call-guard/sandbox-skip，**没有一条**针对 `tools/sandbox_validator.py:113-124` 的路径边界与换行注入 | `3.1`/`3.2` 两个洞没有任何测试会红 | 加 `tests/test_sandbox_validator_path.py`：`sandbox-evil` 与换行 path 两例 | 修前必须红、修后必须绿（TDD） |

- **不算差距**：CI 已存在（`.github/workflows/ci.yml`，登记于 `tools/check_gates.py:57`），本轮 `python3 tools/check_gates.py` → `GATES A1-A3 PASS`；`eval/` 三层入口（`Makefile:12-15`）齐全，`python3 eval/run_cases.py` → `20/20`。
- **裁决：采纳 5.1/5.2/5.3**。理由：三项都有本轮命令输出或注入复现作判据；只读审查不实施，进待办。

---

## 待办 / 未做

- **未做（本轮只审不改）**：`3.1` 换行注入 → `3.2` 根前缀绕过 → `3.3`/`3.4` 假绿 → `5.1` 文档漂移 → `5.2` 门断言 → `5.3` 测试补线，按此风险序处理。第 `4` 条的 argv 化与 `5.3` 同批做（测试先行）。
- **做不到 / 没测**：第 `1` 条 `100 倍`——`78.1 ms / 100 = 0.78 ms` 低于解释器固定开销 `16 ms`，不实施优化，故「可达倍数」未测量；第 `2` 条「删一半」——AST 实测可删 `0` 符号，不删功能就无法达标，未实施；`R6`/`R7` 真实容器隔离——本机缺 `nvidia/cuda:12.6.0-base-ubuntu24.04` 镜像（`tools/docker_sandbox.py:30`），本轮 `SKIP`，**未验证隔离实战**；并发/时序压测——当前无并发调用方，未造多线程竞态用例（非漏洞，仅覆盖缺口）。
- **可信度边界**：`3.1` 的注入用本地 `/bin/sh -c` 复现命令串（未在容器内执行，因镜像缺失）；但 `tools/docker_sandbox.py:82` 逐字把同一字符串交给容器 `sh -c`，语义一致。所有报告数字来自本轮实跑，未引用历史记录。
- **没做**：不改源码、不提交、不 push（AGENTS.md 第 `3` 条）。

**一句话**：最值得先做的一件事——**先把 `tools/plugin_chain.py:65` 的 shell 字符串拼接改成 argv 列表并加换行负例测试**，因为 `3.1` 是唯一能让 `nobody` 容器执行任意命令的已复现漏洞，其余假绿与漂移都不会直接破防。
