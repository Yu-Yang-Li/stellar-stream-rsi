# Stellar-Stream-RSI（星流-RSI）

An LLM agent fits the GD-1 stellar-stream forward model of Price-Whelan & Bonaca (2018, Figure 2) by calling the model and reading its residuals, and an outer SkillOpt loop rewrites the agent's tuning Skill from its own trial records.

Stellar-Stream-RSI（星流-RSI）是一个把大模型 Agent 接入恒星流（stellar stream）正演模型的闭环实验框架，由两层闭环组成：

- **调参闭环（Agent 内环）**：Agent 反复调用 GD-1 星流正演模型（Price-Whelan & Bonaca 2018，图 2），根据残差修改参数，反推前身星团的当前位置和瓦解时间。
- **经验闭环（RSI 外环）**：SkillOpt 读取 Agent 自己的调参记录，改写它遵循的调参经验（Skill），再由验证门决定接受还是拒绝。

本仓库提供正演模型、评估服务、基于 PenguinHarness 的 Agent 运行框架、SkillOpt 接口、各版 Skill，以及下文全部结果的汇总数据。

<p align="center"><img src="figures/framework.png" width="620" alt="Stellar-Stream-RSI 的三层结构：正演模型、Agent 内环和 RSI 外环"></p>

## 主要结果

- **内环**：在 12 个合成目标上各重复 3 次。正演预算从 10 次增加到 20 次，初版 Skill 两项参数均命中的次数从 17/36 提高到 29/36；手写的等比扫描 Skill 达到 32/36。
- **外环**：SkillOpt 连续两步的改写被验证门接受。改写后的 Skill 在 12 个验证目标上从 22/36 提高到 29/36，其中瓦解时间短、中两档从 10/24 提高到 21/24（符号检验单侧 p = 0.016），长瓦解时间档有小幅下降（12/12 降到 8/12）。
- **真实 GD-1**：改写后的 Skill 把留出得分的中位数从 0.746 降到 0.621（越低越好），5 次运行中有 3 次到达网格扫描的最优区域。

## 方法

### 正演模型

kit/simulate.py 按原作者 notebook 的流程计算一条 GD-1 星流。银河系势场和 GD-1 轨道采用原作者的拟合结果；前身星团的质量随时间线性下降，沿轨道释放恒星（gala 0.3 的 dissolved Fardal stream）。可调参数有两个：

- **位置 phi1**：前身星团当前在轨道上的位置，取值范围 −60° 到 0°。
- **瓦解时间**：前身星团完全瓦解距今的时间，取值范围 20 到 1500 Myr。

模拟结果按原论文图 2 的分箱给出四个观测量：密度、轨迹位置 phi2 和两个自行分量。kit/scoring.py 把每个分箱的残差除以观测误差，四个通道各取均方根后求平均，作为总分，越低越好。分箱交替划为两组：一组对 Agent 可见（搜索箱），另一组只用于最终判分（留出箱）。

### Agent 内环

Agent 每次提交一对参数，评估服务运行一次正演（3 个随机种子，约 10 到 20 秒），返回总分、各通道得分、种子间散布和逐箱残差。Agent 根据返回结果决定下一组参数，用完预算（10 次或 20 次正演）后提交答案。Agent 遵循的调参经验即 Skill，以 AGENTS.md 的形式装入 PenguinHarness 的 Agent。

合成目标由同一个正演模型加一组隐藏的真值生成。位置误差不超过 2°、且瓦解时间在真值的 1.25 倍以内，记为命中。

### RSI 外环

rsi/run_skillopt.py 把上述试验接入 SkillOpt。每一步中，SkillOpt 让 Agent 用当前 Skill 运行一批训练目标，根据运行记录分析成功和失败的原因，把修改合并为候选 Skill，再在选择目标上比较候选与当前版本的得分：候选更高则接受，否则拒绝。比较采用连续的 soft 分：位置和瓦解时间各占 0.5，位置偏差达到 10° 或时间偏差达到 4 倍时，该项记 0。

## 试验隔离

Agent 以无特权用户 pwagent 运行在独立的挂载命名空间中：/mnt 为空，/tmp 为本次试验私有，/home/pwagent/trials 下只能看到自己的试验目录。工作目录中只有一个 ./evaluate 脚本，它携带一次性令牌访问 127.0.0.1:18765 上的评估服务。真值、目标数据和 API 密钥位于 private/ 下，pwagent 无权读取，agent/run_agent.sh 在每次运行前检查这一点。评估次数由评估服务计数，超出预算的请求被直接拒绝。

## 仓库结构

| 路径 | 内容 |
|---|---|
| kit/simulate.py, kit/scoring.py | 正演模型和打分 |
| kit/evalcore.py, kit/eval_server.py, kit/score_answer.py | 计次的评估服务和最终判分 |
| kit/make_targets.py | 生成带隐藏真值的合成目标（固定随机种子） |
| kit/baselines.py | 同预算下的单纯形法和随机搜索 |
| kit/summarize_val.py | 汇总验证结果，按目标计算 bootstrap 区间 |
| kit/diag_train.py, kit/diag_train_pos.py | 仅使用训练目标的时间扫描和位置扫描 |
| kit/scan_real.py | 真实 GD-1 上的网格扫描，瓦解时间从 0 到 1000 Myr |
| kit/identifiability.py | 检查 Agent 可见的得分能否把参数约束到命中容差之内 |
| agent/run_agent.sh | 一次 Agent 试验：建立隔离环境、运行 PenguinHarness、判分，启动失败时自动重试 |
| agent/run_validation.sh | 多个 Skill 在 12 个验证目标上交错重复运行 |
| agent/install.sh | 安装 PenguinHarness 0.2.18（mmsp 锁定 0.5.7）并创建 pwagent 用户 |
| agent/instruction.md | 交给 Agent 的任务说明 |
| rsi/run_skillopt.py | SkillOpt 接口 |
| rsi/run_outer_loop.sh, rsi/configs/outer_loop.yaml | RSI 外环的完整运行脚本和配置 |
| skills/initial.md | 初版 Skill |
| skills/skillopt-step1.md 至 skillopt-step3.md | SkillOpt 各步给出的候选 Skill，其中 skillopt-step2.md 是最终接受的版本 |
| skills/geoscan.md | 手写的等比扫描 Skill |
| results/ | 汇总结果和 SkillOpt 日志 |
| docs/development-log.md | 外环设置的调整过程；rsi/、skills/ 和 results/ 中的其余文件是这一过程的记录 |

## 安装

已在 Linux 上测试（WSL 2 下的 Ubuntu 24.04），需要 sudo 权限。仓库应放在 pwagent 无法进入的目录中，例如当前用户的 home 目录。

~~~bash
git clone https://github.com/Yu-Yang-Li/stellar-stream-rsi && cd stellar-stream-rsi
git clone https://github.com/adrn/GD1-DR2 external/GD1-DR2 && git -C external/GD1-DR2 checkout 106b629
git clone https://github.com/microsoft/SkillOpt external/SkillOpt && git -C external/SkillOpt checkout 45f65ca

# 正演环境：Python 3.7 + gala 0.3
micromamba create -p ./envs/kit -f environment.yml
export KIT_PYTHON=$PWD/envs/kit/bin/python
# PyPI 上 gala 0.3 的源码包附带旧版 Cython 生成的 C 文件，无法在 Python 3.7 上编译，
# 因此先用环境中的 Cython 0.29 重新生成，再安装
$KIT_PYTHON -m pip download --no-deps --no-binary :all: astro-gala==0.3 -d envs/dl
tar -xzf envs/dl/astro-gala-0.3.tar.gz -C envs
(cd envs/astro-gala-0.3 && find gala -name '*.pyx' -exec $(dirname $KIT_PYTHON)/cython -I . {} \; \
  && $KIT_PYTHON -m pip install --no-build-isolation .)

# PenguinHarness 和 pwagent 用户（默认安装到 /opt/gd1-rsi-penguin，可通过 PENGUIN_PREFIX 修改）
bash agent/install.sh

# 模型接口：任意 OpenAI 兼容端点，默认为 SCNet 上的 DeepSeek-V4.1-Flash-1017
mkdir -p private && printf '%s' "<API key>" > private/llm.key && chmod 600 private/llm.key
# 可选：LLM_MODEL、LLM_BASE_URL、LLM_CLIENT_TYPE、HTTPS_PROXY

# SkillOpt 环境（Python ≥ 3.10）
python3 -m venv envs/skillopt && envs/skillopt/bin/pip install -e external/SkillOpt
~~~

PenguinHarness 需使用 0.2.18，并把 @prismshadow/mmsp 锁定在 0.5.7，agent/install.sh 已按这两个版本安装。直接安装会得到 mmsp 0.5.12，在 SCNet 上工具调用的参数为空。

## 运行

~~~bash
# 合成目标：1 个校准、8 个训练、4 个选择、12 个验证
mkdir -p runs
(cd kit && $KIT_PYTHON make_targets.py targets && $KIT_PYTHON make_targets.py val)

# 评估服务，之后的所有 Agent 试验都通过它调用正演模型
(cd kit && nohup $KIT_PYTHON -W ignore eval_server.py > ../runs/eval_server.log 2>&1 &)

# 一次试验：等比扫描 Skill，验证目标 val-05，20 次正演
bash agent/run_agent.sh runs/demo/val-05 val-05 skills/geoscan.md 20

# 真实 GD-1（没有真值，只报告留出箱得分）
bash agent/run_agent.sh runs/real/r1 gd1-real skills/initial.md 10

# 验证：两个 Skill × 12 个目标 × 3 次，20 次正演
bash agent/run_validation.sh inner-20 20 3 geoscan initial

# 同预算的固定算法
(cd kit && BASELINE_DIR=baselines-b20 $KIT_PYTHON baselines.py 20 val-00 val-01 val-02 val-03 val-04 val-05 val-06 val-07 val-08 val-09 val-10 val-11)

# RSI 外环：SkillOpt 连续 3 步，之后验证被接受的 Skill
bash rsi/run_outer_loop.sh

# 真实 GD-1 网格（瓦解时间从 0 起）和识别性检查，只用 CPU
(cd kit && $KIT_PYTHON -W ignore scan_real.py && $KIT_PYTHON -W ignore identifiability.py)

# 汇总
$KIT_PYTHON -W ignore kit/summarize_val.py runs/inner-20 val runs/summary.json baselines-b20
~~~

Agent 的超时默认为每次正演 54 秒乘以预算，轮数上限为预算的 4 倍（可通过 AGENT_TIMEOUT、AGENT_MAX_TURNS 修改）。在 20 次预算的验证中，单次试验耗时的中位数约 6.5 分钟，四分之三在 10 分钟以内；单次试验 token 用量的中位数，等比扫描 Skill 约 14 万，初版 Skill 约 19 万。这些数字随模型、端点和机器负载变化。

每次试验启动一个 PenguinHarness 服务。并发较高或机器负载较重时，启动阶段可能返回 503，脚本最多重试 6 次，失败的尝试保存在 <run_dir>.invalid-N。

## 结果

全部结果使用的模型为 DeepSeek-V4.1-Flash-1017，thinking 设为 high。

### 内环：合成目标上的参数反演

12 个验证目标，Agent 每个目标重复 3 次（results/inner-loop-10-evals.json、results/inner-loop-20-evals.json）。

| Skill 或方法 | 正演预算 | 两项均命中 | 瓦解时间命中 | 瓦解时间命中：短 / 中 / 长三档 |
|---|---|---|---|---|
| 初版 Skill | 10 | 17/36 | 20/36 | 4/12、8/12、8/12 |
| 初版 Skill | 20 | 29/36 | 32/36 | 8/12、12/12、12/12 |
| 等比扫描 Skill（手写） | 20 | 32/36 | 35/36 | 12/12、12/12、11/12 |
| 单纯形法 | 10 | 4/12 | 6/12 | |
| 单纯形法 | 20 | 12/12 | 12/12 | |
| 随机搜索 | 10 | 0/12 | 2/12 | |
| 随机搜索 | 20 | 2/12 | 3/12 | |

固定算法每个目标只运行一次，因此分母为 12。

- **增加预算的效果明确**：同一个初版 Skill，正演次数从 10 增加到 20，两项均命中从 17/36 提高到 29/36，按目标 bootstrap 的 95% 区间整体大于 0。
- **Skill 的写法进一步提高命中率**：手写的等比扫描 Skill 比同预算的初版多命中 3 次，增量集中在瓦解时间最短的一档，该档的时间命中从 8/12 提高到 12/12。

### 真实 GD-1

留出箱得分，越低越好，每个参数点 4 个随机种子（results/gd1-real-repeat.json）。

| 参数（phi1，瓦解时间） | 留出得分 |
|---|---|
| 原作者模型 1（−13.5°，50 Myr） | 0.662 |
| 原作者模型 2（−20°，550 Myr） | 0.815 |
| Agent 的最优答案（−30°，20 Myr） | 0.609 |
| 随机搜索的最优答案（−36.5°，43.9 Myr） | 0.636 |
| 单纯形法的最优答案（−15°，58.9 Myr） | 0.678 |

以上为 10 次正演预算下的结果。Agent 提交的答案给出三个不同的位置，瓦解时间都在 20 到 30 Myr，接近允许范围的下限。这些答案在留出箱上的密度残差为 1.36σ 到 1.55σ，说明这个光滑模型无法拟合观测到的密度起伏。

**网格扫描**（results/scan-real-t0.json，kit/scan_real.py）：12 个位置 × 12 个瓦解时间，瓦解时间从 0 到 1000 Myr。每个格点运行两组、每组 3 个随机种子，两组之间差异的中位数为 0.006。得分最优的区域是一片谷地：位置在 −50° 到 −30°，瓦解时间在 0 到 20 Myr，留出得分 0.60 到 0.62，最低 0.598（−50°，0 Myr）。20 Myr 以下的瓦解时间彼此无法区分。

原作者的两个模型在同一网格上的得分：模型 1 按论文所述的"正在瓦解"（−13.5°，0 Myr）为 0.643，按 notebook 中的 50 Myr 为 0.659；模型 2 按论文的 500 Myr 为 0.811，按 notebook 的 550 Myr 为 0.809。

### 参数可辨识性

在全部 28 个合成目标上，把一个参数固定在真值、沿另一个参数扫描，Agent 可见的得分最低点都落在命中容差之内（28/28；results/identifiability.json，kit/identifiability.py）。

### RSI 外环

从初版 Skill 出发连续运行 3 步，被接受的 Skill 作为下一步的起点（results/skillopt.log、results/skillopt-steps.json）。每一步包含三个阶段：

- **运行训练目标**：Agent 用当前 Skill 运行 8 个训练目标各 2 次，每次 10 次正演。
- **改写 Skill**：优化器根据运行记录只修改 1 处，Skill 长度不超过 2500 字符。
- **验证门**：在按瓦解时间分层的 8 个选择目标上各运行 2 次，候选的 soft 分高于当前 Skill 才被接受。

优化器收到的反馈中包含每次试验的搜索诊断：尝试了几个不同的瓦解时间，最接近真值的一次相差几倍，得分最优的一次距真值多远，属于哪一类失败。诊断只使用相对真值的比例。

| 步 | 当前 Skill 在训练目标上的命中 | 候选长度（字符） | 验证门（候选对当前） | 结论 |
|---|---|---|---|---|
| 1 | 7/16 | 439 → 1863 | 7/16，0.740 对 7/16，0.724 | 接受 |
| 2 | 14/16 | 1863 → 2478 | 11/16，0.860 对 0.740 | 接受 |
| 3 | 13/16 | 2478 → 2808 | 超过长度上限，未运行 | 拒绝 |

外环设置的调整过程见 [docs/development-log.md](docs/development-log.md)。

**独立验证**：第 2 步接受的 Skill 与初版在 12 个验证目标上各重复 3 次，每次 10 次正演，两者交错运行（results/skillopt-step2-vs-initial.json）。

| Skill | 两项均命中 | 瓦解时间短 / 中 / 长三档 | 单次 token 中位数 |
|---|---|---|---|
| 初版 Skill | 22/36（61%） | 3/12、7/12、12/12 | 14.8 万 |
| SkillOpt 改写后的 Skill | 29/36（81%） | 10/12、11/12、8/12 | 21.2 万 |

按目标配对比较，6 个目标提高、2 个下降、4 个持平。此前的第一次验证测量（results/validation-first-measurement.json）为 15/26 对 24/36，方向一致。

提升来自瓦解时间短、中两档（results/skillopt-step2-by-dissolution-time.json）。此前 Agent 的失分集中在这两档，外环的诊断反馈针对的也是这一点。这 8 个目标（36 到 317 Myr）合计从 10/24 提高到 21/24，按目标差值 +0.46，95% 区间 [+0.21, +0.71]；6 个目标提高，没有目标下降，符号检验单侧 p = 0.016。这一分档差异在第一次验证测量之后提出，上述数字来自随后单独进行的重复实验。

长瓦解时间档有小幅下降（12/12 降到 8/12）：改写后的 Skill 要求先从参数范围的中心出发逐轴扫描，真实位置远离中心时，在中心扫描瓦解时间得到的信息有限。

在真实 GD-1 上各运行 5 次（results/gd1-real-skillopt-step2.json）：初版 Skill 提交了 4 次答案，留出得分中位数 0.746，没有一次进入网格扫描的最优谷地；改写后的 Skill 5 次都提交了答案，中位数 0.621，其中 3 次在网格最低值 0.598 的 0.025 以内。

### 结论

两层闭环均已完整运行。RSI 外环根据运行诊断自动改写出更有效的调参经验：在被指出的薄弱环节（瓦解时间短、中两档）上提升显著，在真实 GD-1 上更常到达最优谷地，12 个验证目标上两项均命中从 22/36 提高到 29/36。长瓦解时间档有小幅下降（12/12 降到 8/12）。

## 后续工作

本仓库的外环由微软开源的 SkillOpt 和一个适配器（rsi/run_skillopt.py）组成。后续建议改用 PenguinHarness 生态中的 SkillOpt 训练模板（@penguinharness/skillopt-rsi-toolkit）：轮数、每步的修改预算、接受门槛和跨轮的慢更新均由模板规定，无需手工设定外环参数。长瓦解时间档的小幅下降也可以在这一流程中继续改进。

## 参考

- Price-Whelan, A. M., & Bonaca, A. 2018, *Off the Beaten Path: Gaia Reveals GD-1 Stars outside of the Main Stream*, ApJL, 863, L20；代码见 [adrn/GD1-DR2](https://github.com/adrn/GD1-DR2)。
- SkillOpt：[microsoft/SkillOpt](https://github.com/microsoft/SkillOpt)。

## 许可

本仓库代码按 MIT 许可发布。来自 PenguinHarness 生态、原作者 GD1-DR2 仓库和 SkillOpt 的部分保留各自的许可，详见 NOTICE.md。
