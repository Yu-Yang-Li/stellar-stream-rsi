# gd1-forward-agent-rsi

An LLM agent fits the GD-1 stellar-stream forward model of Price-Whelan & Bonaca (2018, Figure 2) by calling the model and reading its residuals, and an outer SkillOpt loop rewrites the agent's tuning Skill from its own trial records. This repository holds the forward model, the evaluation service, the agent harness on PenguinHarness, the SkillOpt adapter, the Skills and the results reported below.

一个大模型 Agent 反复调用 GD-1 星流正演模型、读残差、改参数，反推前身星团的位置和瓦解时间；外圈用 SkillOpt 根据 Agent 自己的调参记录改写它的调参经验（Skill）。本仓库包含正演模型、评估服务、PenguinHarness 上的 Agent 运行框架、SkillOpt 接口、各版 Skill 和下文的全部结果。

![三层闭环](figures/framework.png)

## 三层结构

**正演模型（中心）**：kit/simulate.py 按作者 notebook 的流程计算一条 GD-1 星流。银河系势场和 GD-1 轨道取作者的拟合结果，前身星团的质量线性下降、沿途释放恒星（gala 0.3 的 dissolved Fardal stream）。可调的只有两个参数：前身星团今天在轨道上的位置 phi1（−60° 到 0°），以及它多久以前完全瓦解（20 到 1500 Myr）。模拟结果按作者图 2 的分箱得到四个观测量：密度、轨迹位置 phi2、两个自行分量。kit/scoring.py 把每个分箱的残差除以观测误差，四个通道各取均方根再平均，得到总分。分箱隔一个取一个，一半给 Agent 看（搜索箱），另一半留作最终判分（留出箱）。

**Agent 内环**：Agent 每次给出一对参数，评估服务跑一次正演（3 个随机种子，约 10 到 20 秒），返回总分、各通道分、种子间散布和逐箱残差。Agent 读完结果决定下一步怎么调，用完预算（10 次或 20 次正演）后写出答案。Agent 遵循的调参经验就是 Skill，它被装成 PenguinHarness 中 Agent 的 AGENTS.md。合成目标用同一模型加隐藏的真值生成，位置误差 ≤ 2° 且瓦解时间在真值的 1.25 倍以内算答对。

**RSI 外环**：rsi/run_skillopt.py 把上述试验接入 SkillOpt。SkillOpt 让 Agent 用当前 Skill 跑一批训练目标，读运行记录复盘成功和失败，合并修改得到候选 Skill，再在选择目标上比较候选和当前版本的得分，决定收下还是拒绝。

## 隔离

Agent 以无特权用户 pwagent 运行在一个看不到 /mnt 的挂载命名空间里，工作目录中只有一个 ./evaluate 脚本，它带着一次性令牌访问 127.0.0.1:18765 上的评估服务。真值、目标数据和 API 密钥都在 private/ 下，pwagent 无权读取，运行前 agent/run_agent.sh 会检查这一点。评估次数上限由评估服务计数，超出的请求直接拒绝。

## 目录

| 路径 | 内容 |
|---|---|
| kit/simulate.py, kit/scoring.py | 正演模型和打分 |
| kit/evalcore.py, kit/eval_server.py, kit/score_answer.py | 计次的评估服务和最终判分 |
| kit/make_targets.py | 生成带隐藏真值的合成目标（固定随机种子） |
| kit/baselines.py | 同预算下的单纯形法和随机搜索 |
| kit/summarize_val.py | 汇总验证结果，按目标做 bootstrap 区间 |
| kit/diag_train.py, kit/diag_train_pos.py | 只用训练目标做的时间扫描和位置扫描 |
| agent/run_agent.sh | 一次 Agent 试验：建隔离环境、跑 PenguinHarness、判分，启动失败自动重试 |
| agent/run_validation.sh | 多个 Skill 在 12 个验证目标上交错重复运行 |
| agent/install.sh | 安装 PenguinHarness 0.2.18（mmsp 锁定 0.5.7）和 pwagent 用户 |
| agent/instruction.md | 交给 Agent 的任务说明 |
| rsi/run_skillopt.py, rsi/configs/ | SkillOpt 接口和两轮的配置 |
| skills/ | initial（初版）、candidate-run01 和 candidate-run02（SkillOpt 产出）、geoscan（手写的等比扫描版） |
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

# 一轮 SkillOpt（run-01 要加 ROLLOUT_REPEATS=1）
PYTHONPATH=external/SkillOpt envs/skillopt/bin/python rsi/run_skillopt.py --config rsi/configs/run-02.yaml

# 汇总
$KIT_PYTHON -W ignore kit/summarize_val.py runs/val03 val runs/summary.json baselines-b20
~~~

Agent 的超时默认是每次正演 54 秒乘以预算，轮数上限是预算的 4 倍（AGENT_TIMEOUT、AGENT_MAX_TURNS 可改）。在下文 20 次预算的验证轮里，一次试验耗时的中位数约 6.5 分钟，四分之三在 10 分钟以内，每次试验 token 用量的中位数是 geoscan 约 14 万、initial 约 19 万。

## 结果

所有结果用的模型都是 DeepSeek-V4.1-Flash-1017，thinking 设为 high。

**内环，12 个验证目标 × 3 次**（results/summary-val02.json、results/summary-val03.json）

| Skill 或方法 | 正演预算 | 两项都对 | 瓦解时间对 | 瓦解时间对：短 / 中 / 长三档 |
|---|---|---|---|---|
| initial | 10 | 17/36 | 20/36 | 4/12、8/12、8/12 |
| candidate-run01（SkillOpt） | 10 | 20/36 | 24/36 | 7/12、8/12、9/12 |
| candidate-run02（SkillOpt） | 10 | 20/36 | 24/36 | 5/12、9/12、10/12 |
| initial | 20 | 29/36 | 32/36 | 8/12、12/12、12/12 |
| geoscan（手写） | 20 | 32/36 | 35/36 | 12/12、12/12、11/12 |
| 单纯形法 | 10 / 20 | 4/12 / 12/12 | 6/12 / 12/12 | |
| 随机搜索 | 10 / 20 | 0/12 / 2/12 | 2/12 / 3/12 | |

固定算法每个目标只跑一次，所以分母是 12。

- **预算加倍的效果确定**：同一个初版 Skill 从 10 次加到 20 次，两项都对从 17/36 升到 29/36，按目标 bootstrap 的 95% 区间整体大于 0。
- **两版 SkillOpt 候选的提升在运行间波动之内**：都比初版多对 3 次，区间跨 0。同一个初版 Skill 三次重复分别对了 7、3、7 次。
- **geoscan 比 20 次预算的初版多对 3 次**：区间同样跨 0。差别集中在瓦解时间最短的一档。

**真实 GD-1**（results/gd1-real-repeat.json，留出箱得分，越低越好，每点 4 个随机种子）

| 参数（phi1，瓦解时间） | 留出得分 |
|---|---|
| 作者模型 1（−13.5°，50 Myr） | 0.662 |
| 作者模型 2（−20°，550 Myr） | 0.815 |
| Agent 最好（−30°，20 Myr） | 0.609 |
| 随机搜索最好（−36.5°，43.9 Myr） | 0.636 |
| 单纯形法最好（−15°，58.9 Myr） | 0.678 |

这些是 10 次正演预算下的结果。五次 Agent 运行有四次交了答案，给出三个不同的位置，瓦解时间都在 20 到 30 Myr，贴近允许范围的下限。这些答案在留出箱上的密度残差是 1.36σ 到 1.55σ，这个光滑模型拟合不了观测到的密度起伏。

**RSI 外环**（results/skillopt-run-0*.log）

| 轮次 | 训练试验 | Skill 长度 | 验证门（soft 分，候选对初版） | 结论 |
|---|---|---|---|---|
| run-01 | 8 个目标 × 1 次，答对 4 | 439 → 2382 字符 | 0.918 对 0.926 | 不会被收下 |
| run-02 | 8 个目标 × 2 次，答对 7 | 439 → 约 6100 字符 | 0.765 对 0.785 | 拒绝 |

run-01 的 SkillOpt 进程在评估候选 Skill 时，因为 PenguinHarness 启动阶段的 HTTP 503 退出了（results/skillopt-run-01.err.log）。之后 agent/helper.mjs 加了对 503 的重试。表中候选的 0.918 是在 SkillOpt 之外用同样的 4 个选择目标补跑得到的。两轮都从初版 Skill 出发，各改写一次。闭环的每一步都跑通了，但两轮的候选都没有通过验证门，所以多轮连续自我改进还没有演示。

## 已知限制

- 合成目标和打分用的是同一个正演模型，所以内环成绩衡量的是参数反推能力，不涉及模型本身对不对。
- PenguinHarness 必须用 0.2.18，并把 @prismshadow/mmsp 锁在 0.5.7。直接安装会拿到 0.5.12，在 SCNet 上工具调用的参数是空的。
- 每次 Agent 试验都启动一个 PenguinHarness 服务。并发较高、机器负载重时，启动阶段会出现 503，脚本最多重试 6 次，失败的尝试保存在 <run_dir>.invalid-N。
- 运行时间和 token 用量随模型、端点和负载变化很大，上面的数字只反映这一套环境。

## 许可

本仓库代码按 MIT 许可发布。来自 PenguinHarness 生态、作者 GD1-DR2 仓库和 SkillOpt 的部分保留各自的许可，详见 NOTICE.md。
