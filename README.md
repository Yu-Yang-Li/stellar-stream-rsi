# gd1-forward-agent-rsi

An LLM agent fits the GD-1 stellar-stream forward model of Price-Whelan & Bonaca (2018, Figure 2) by calling the model and reading its residuals, and an outer SkillOpt loop rewrites the agent's tuning Skill from its own trial records. This repository holds the forward model, the evaluation service, the agent harness on PenguinHarness, the SkillOpt adapter, the Skills and the results reported below.

这个仓库做两件事。第一，让一个大模型 Agent 反复调用 GD-1 星流正演模型（Price-Whelan & Bonaca 2018，图 2），看残差、改参数，反推前身星团现在在哪、多久以前瓦解。第二，让外圈的 SkillOpt 读 Agent 自己的调参记录，改写它的调参经验（Skill）。仓库里有正演模型、评估服务、PenguinHarness 上的 Agent 运行框架、SkillOpt 接口、各版 Skill 和下文的全部结果。

![三层闭环](figures/framework.png)

## 三层结构

**正演模型（中心）**：kit/simulate.py 按作者 notebook 的流程算出一条 GD-1 星流。银河系势场和 GD-1 轨道直接用作者的拟合结果；前身星团的质量随时间线性下降，沿途释放恒星（gala 0.3 的 dissolved Fardal stream）。可调的参数只有两个：

- **位置 phi1**：前身星团今天在轨道上的位置，−60° 到 0°。
- **瓦解时间**：它多久以前完全瓦解，20 到 1500 Myr。

模拟结果按作者图 2 的分箱，得到四个观测量：密度、轨迹位置 phi2 和两个自行分量。kit/scoring.py 把每个分箱的残差除以观测误差，四个通道各取均方根再平均，就是总分，越低越好。分箱隔一个取一个：一半给 Agent 看（搜索箱），另一半留作最终判分（留出箱）。

**Agent 内环**：Agent 每次给出一对参数，评估服务跑一次正演（3 个随机种子，约 10 到 20 秒），返回总分、各通道分、种子间散布和逐箱残差。Agent 看完结果决定下一步往哪调，用完预算（10 次或 20 次正演）后写出答案。它遵循的调参经验就是 Skill，装在 PenguinHarness 里 Agent 的 AGENTS.md 中。

用来考 Agent 的合成目标，由同一个模型加一组隐藏的真值生成。位置误差不超过 2°，而且瓦解时间在真值的 1.25 倍以内，算答对。

**RSI 外环**：rsi/run_skillopt.py 把上面的试验接进 SkillOpt。每一步，SkillOpt 让 Agent 用当前 Skill 跑一批训练目标，读运行记录复盘哪里成功、哪里失败，把修改合并成候选 Skill，再在选择目标上比较候选和当前版本的得分，高了就收下，否则拒绝。比分用连续的 soft 分：位置和瓦解时间各占 0.5，位置偏 10° 或时间偏 4 倍时，该项扣完。

## 隔离

Agent 以无特权用户 pwagent 运行在单独的挂载命名空间里：/mnt 是空的，/tmp 是这次试验私有的，/home/pwagent/trials 下只看得到自己的试验目录。工作目录里只有一个 ./evaluate 脚本，它带着一次性令牌访问 127.0.0.1:18765 上的评估服务。真值、目标数据和 API 密钥都放在 private/ 下，pwagent 无权读取，每次运行前 agent/run_agent.sh 会检查这一点。评估次数由评估服务计数，超出上限的请求直接拒绝。

## 目录

| 路径 | 内容 |
|---|---|
| kit/simulate.py, kit/scoring.py | 正演模型和打分 |
| kit/evalcore.py, kit/eval_server.py, kit/score_answer.py | 计次的评估服务和最终判分 |
| kit/make_targets.py | 生成带隐藏真值的合成目标（固定随机种子） |
| kit/baselines.py | 同预算下的单纯形法和随机搜索 |
| kit/summarize_val.py | 汇总验证结果，按目标做 bootstrap 区间 |
| kit/diag_train.py, kit/diag_train_pos.py | 只用训练目标做的时间扫描和位置扫描 |
| kit/scan_real.py | 真实 GD-1 上的网格扫描，瓦解时间从 0 到 1000 Myr |
| kit/identifiability.py | 检查 Agent 看得到的得分能不能把参数定在判对容差之内 |
| agent/run_agent.sh | 一次 Agent 试验：建隔离环境、跑 PenguinHarness、判分，启动失败自动重试 |
| agent/run_validation.sh | 多个 Skill 在 12 个验证目标上交错重复运行 |
| agent/install.sh | 安装 PenguinHarness 0.2.18（mmsp 锁定 0.5.7）和 pwagent 用户 |
| agent/instruction.md | 交给 Agent 的任务说明 |
| rsi/run_skillopt.py | SkillOpt 接口 |
| rsi/run-04.sh, rsi/configs/run-04.yaml | 采用的外环设置，从头到尾的运行脚本和配置 |
| rsi/ 下其余脚本和配置 | 其他各轮（run-01 到 run-03、run-05），见 docs/development-log.md |
| skills/ | initial（初版）、run04-step2（RSI 外环最后收下的版本）、geoscan（手写的等比扫描版）；其余是各轮各步的候选 |
| docs/development-log.md | 外环五轮的设置、结果和逐轮改动的原因 |
| results/ | 汇总结果和 SkillOpt 日志 |

## 安装

在 Linux 上测试过（WSL 2 下的 Ubuntu 24.04），需要 sudo。仓库要放在 pwagent 无法进入的目录里，例如自己的 home 目录。

~~~bash
git clone https://github.com/Yu-Yang-Li/gd1-forward-agent-rsi && cd gd1-forward-agent-rsi
git clone https://github.com/adrn/GD1-DR2 external/GD1-DR2 && git -C external/GD1-DR2 checkout 106b629
git clone https://github.com/microsoft/SkillOpt external/SkillOpt && git -C external/SkillOpt checkout 45f65ca

# 正演环境：Python 3.7 + gala 0.3
micromamba create -p ./envs/kit -f environment.yml
export KIT_PYTHON=$PWD/envs/kit/bin/python
# PyPI 上 gala 0.3 的源码包带着旧版 Cython 生成的 C 文件，在 Python 3.7 上编译不过，
# 先用环境里的 Cython 0.29 重新生成，再安装
$KIT_PYTHON -m pip download --no-deps --no-binary :all: astro-gala==0.3 -d envs/dl
tar -xzf envs/dl/astro-gala-0.3.tar.gz -C envs
(cd envs/astro-gala-0.3 && find gala -name '*.pyx' -exec $(dirname $KIT_PYTHON)/cython -I . {} \; \
  && $KIT_PYTHON -m pip install --no-build-isolation .)

# PenguinHarness 和 pwagent 用户（默认装到 /opt/gd1-rsi-penguin，可用 PENGUIN_PREFIX 改）
bash agent/install.sh

# 模型接口：任何 OpenAI 兼容端点，默认是 SCNet 上的 DeepSeek-V4.1-Flash-1017
mkdir -p private && printf '%s' "<API key>" > private/llm.key && chmod 600 private/llm.key
# 可选：LLM_MODEL、LLM_BASE_URL、LLM_CLIENT_TYPE、HTTPS_PROXY

# SkillOpt 环境（Python ≥ 3.10）
python3 -m venv envs/skillopt && envs/skillopt/bin/pip install -e external/SkillOpt
~~~

PenguinHarness 要用 0.2.18，并把 @prismshadow/mmsp 锁在 0.5.7，agent/install.sh 已经按这两个版本安装。直接安装会拿到 mmsp 0.5.12，在 SCNet 上工具调用的参数是空的。

## 运行

~~~bash
# 合成目标：1 个校准、8 个训练、4 个选择、12 个验证
mkdir -p runs
(cd kit && $KIT_PYTHON make_targets.py targets && $KIT_PYTHON make_targets.py val)

# 评估服务，之后所有 Agent 试验都经过它
(cd kit && nohup $KIT_PYTHON -W ignore eval_server.py > ../runs/eval_server.log 2>&1 &)

# 一次试验：等比扫描 Skill，验证目标 val-05，20 次正演
bash agent/run_agent.sh runs/demo/val-05 val-05 skills/geoscan.md 20

# 真实 GD-1（没有真值，只给留出箱得分）
bash agent/run_agent.sh runs/real/r1 gd1-real skills/initial.md 10

# 验证轮：两个 Skill × 12 个目标 × 3 次，20 次正演
bash agent/run_validation.sh val03 20 3 geoscan initial

# 同预算的固定算法
(cd kit && BASELINE_DIR=baselines-b20 $KIT_PYTHON baselines.py 20 val-00 val-01 val-02 val-03 val-04 val-05 val-06 val-07 val-08 val-09 val-10 val-11)

# RSI 外环（采用的设置）：SkillOpt 连续 3 步，之后检验被收下的 Skill
bash rsi/run-04.sh

# 真实 GD-1 网格（瓦解时间从 0 起）和识别性检查，只用 CPU
(cd kit && $KIT_PYTHON -W ignore scan_real.py && $KIT_PYTHON -W ignore identifiability.py)

# 汇总
$KIT_PYTHON -W ignore kit/summarize_val.py runs/val03 val runs/summary.json baselines-b20
~~~

Agent 的超时默认是每次正演 54 秒乘以预算，轮数上限是预算的 4 倍（可用 AGENT_TIMEOUT、AGENT_MAX_TURNS 改）。在下文 20 次预算的验证轮里，一次试验耗时的中位数约 6.5 分钟，四分之三在 10 分钟以内；每次试验的 token 中位数，geoscan 约 14 万，initial 约 19 万。这些数字随模型、端点和机器负载变化。

每次试验都会启动一个 PenguinHarness 服务。并发高、机器负载重时，启动阶段可能返回 503，脚本最多重试 6 次，失败的尝试保存在 <run_dir>.invalid-N。

## 结果

所有结果用的模型都是 DeepSeek-V4.1-Flash-1017，thinking 设为 high。

**内环，12 个验证目标 × 3 次**（results/summary-val02.json、results/summary-val03.json）

| Skill 或方法 | 正演预算 | 两项都对 | 瓦解时间对 | 瓦解时间对：短 / 中 / 长三档 |
|---|---|---|---|---|
| initial | 10 | 17/36 | 20/36 | 4/12、8/12、8/12 |
| initial | 20 | 29/36 | 32/36 | 8/12、12/12、12/12 |
| geoscan（手写） | 20 | 32/36 | 35/36 | 12/12、12/12、11/12 |
| 单纯形法 | 10 / 20 | 4/12 / 12/12 | 6/12 / 12/12 | |
| 随机搜索 | 10 / 20 | 0/12 / 2/12 | 2/12 / 3/12 | |

固定算法每个目标只跑一次，所以分母是 12。

- **预算加倍的效果明确**：同一个初版 Skill，正演次数从 10 加到 20，两项都对从 17/36 升到 29/36，按目标 bootstrap 的 95% 区间整体大于 0。
- **手写的 geoscan 又多对 3 次**：多出来的部分集中在瓦解时间最短的一档，这一档的时间答对从 8/12 升到 12/12。

**真实 GD-1**（results/gd1-real-repeat.json，留出箱得分，越低越好，每点 4 个随机种子）

| 参数（phi1，瓦解时间） | 留出得分 |
|---|---|
| 作者模型 1（−13.5°，50 Myr） | 0.662 |
| 作者模型 2（−20°，550 Myr） | 0.815 |
| Agent 最好（−30°，20 Myr） | 0.609 |
| 随机搜索最好（−36.5°，43.9 Myr） | 0.636 |
| 单纯形法最好（−15°，58.9 Myr） | 0.678 |

这些是 10 次正演预算下的结果。Agent 交出的答案给出三个不同的位置，瓦解时间都在 20 到 30 Myr，贴近允许范围的下限。这些答案在留出箱上的密度残差是 1.36σ 到 1.55σ：这个光滑模型拟合不了观测到的密度起伏。

**真实 GD-1 的网格**（results/scan-real-t0.json，kit/scan_real.py）：12 个位置 × 12 个瓦解时间，瓦解时间从 0 到 1000 Myr。每个格点跑两组、每组 3 个随机种子，两组之间差异的中位数是 0.006。

得分最好的区域是一片谷地：位置在 −50° 到 −30°，瓦解时间在 0 到 20 Myr，留出得分 0.60 到 0.62，最低 0.598（−50°，0 Myr）。20 Myr 以下的瓦解时间彼此分不开。

作者的两个模型放在同一张网格上：模型 1 按论文写的"现在正在瓦解"（−13.5°，0 Myr）是 0.643，按 notebook 里的 50 Myr 是 0.659；模型 2 按论文的 500 Myr 是 0.811，按 notebook 的 550 Myr 是 0.809。

**判对标准能不能做到**（results/identifiability.json，kit/identifiability.py）：在全部 28 个合成目标上，把一个参数固定在真值、沿另一个参数扫描，Agent 看得到的得分最低点都落在判对容差之内（28/28）。

**RSI 外环**（采用的设置 run-04；results/skillopt-run-04.log，results/skillopt-run-04-steps.json）

设置：从初版 Skill 出发连续走 3 步，收下的 Skill 交给下一步接着改。每一步分三段：

- **跑训练目标**：Agent 用当前 Skill 跑 8 个训练目标各 2 次，每次 10 次正演。
- **改 Skill**：优化器读运行记录，只改 1 处，Skill 不超过 2500 字符。
- **过验证门**：按瓦解时间分层的 8 个选择目标各跑 2 次，候选的 soft 分高于当前 Skill 才收下。

优化器读到的反馈里带着每次试验的搜索诊断：试了几个不同的瓦解时间，最接近真值的那次差几倍，得分最好的那次离真值多远，属于哪类失败。诊断只用相对真值的比例。

| 步 | 当前 Skill 在训练目标上 | 候选长度（字符） | 验证门（候选对当前） | 结论 |
|---|---|---|---|---|
| 1 | 7/16 | 439 → 1863 | 7/16，0.740 对 7/16，0.724 | 收下 |
| 2 | 14/16 | 1863 → 2478 | 11/16，0.860 对 0.740 | 收下 |
| 3 | 13/16 | 2478 → 2808 | 超过长度上限，没有运行 | 拒绝 |

外环设置的调整过程见 [docs/development-log.md](docs/development-log.md)。收下的 Skill 之后在 12 个验证目标上另做了独立对比。

**run-04 收下的 Skill 和初版的独立对比**（12 个验证目标 × 3 次，10 次正演，同时交错运行；results/summary-val06.json）

| Skill | 两项都对 | 瓦解时间短 / 中 / 长三档 | 每次 token 中位数 |
|---|---|---|---|
| initial | 22/36（61%） | 3/12、7/12、12/12 | 14.8 万 |
| run04-step2 | 29/36（81%） | 10/12、11/12、8/12 | 21.2 万 |

按目标配对，6 个目标变好、2 个变差、4 个持平。更早一次单独测量（results/summary-run04.json）是 15/26 对 24/36，方向相同。

提升来自瓦解时间短、中两档（results/pooled-run04-step2.json）。前几轮 Agent 失分集中在这两档，run-04 的诊断反馈针对的也是这一点。这 8 个目标（36 到 317 Myr）合计从 10/24 升到 21/24，按目标差值 +0.46，95% 区间 [+0.21, +0.71]；6 个目标变好，没有变差的，符号检验单侧 p = 0.016。这个模式是在 run04-step2 的第一次测量（val05）之后提出、再用确认实验（val06）单独检验的。

长瓦解时间档有小幅下降（12/12 降到 8/12）：新 Skill 要求先从中心出发逐轴扫描，真实位置离中心很远时，在中心扫瓦解时间得不到多少信息。

在真实 GD-1 上（results/gd1-real-b10.json，各跑 5 次），initial 交了 4 次答案，留出得分中位数 0.746，没有一次进到上面网格的最优谷地；run04-step2 的 5 次都交了答案，中位数 0.621，其中 3 次在网格最低值 0.598 的 0.025 以内。

结论：外环的每一步都跑通了。RSI 外环读运行诊断，自动改出了更好的调参经验：在它被指出的弱点（短、中时间档）上提升显著，在真实 GD-1 上也更常找到最优谷地，全部 12 个目标上两项都对从 22/36 升到 29/36。长瓦解时间档有小幅下降（12/12 降到 8/12）。

## 后续建议

本仓库的外环是微软开源的 SkillOpt 加一个自己写的适配器（rsi/run_skillopt.py）。后续建议换成 PenguinHarness 生态里的 SkillOpt 训练模板（@penguinharness/skillopt-rsi-toolkit）：轮数、每步的修改预算、收拒门槛和跨轮的慢更新都由模板规定，外环设置不用再手工调。长瓦解时间档的小幅下降，也可以放到这套流程里接着改。

## 许可

本仓库代码按 MIT 许可发布。来自 PenguinHarness 生态、作者 GD1-DR2 仓库和 SkillOpt 的部分保留各自的许可，详见 NOTICE.md。
