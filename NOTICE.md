# Third-party material

The repository's own code is under the MIT License (LICENSE). The files and dependencies
below come from other projects and keep their own licenses.

| Path or dependency | Source | License |
|---|---|---|
| agent/run.sh | Prism-Shadow/penguin-harness-benchmark, agents/penguin_agent/run.sh at commit a59cffa, unmodified | Apache-2.0 (LICENSES/Apache-2.0.txt) |
| agent/helper.mjs | same repository and commit, agents/penguin_agent/helper.mjs. Modified: set-max-turns also retries HTTP 503 while the server is still starting | Apache-2.0 (LICENSES/Apache-2.0.txt) |
| agent/system_config.yaml | default Agent configuration of PenguinHarness 0.2.18 (@prismshadow/penguin-core), copied unchanged | Apache-2.0 (LICENSES/Apache-2.0.txt) |
| kit/simulate.py runs notebook cells 3, 4, 5 and 7 of notebooks/4-orbit-fit-model-stream.ipynb | adrn/GD1-DR2 at commit 106b629 (Price-Whelan & Bonaca 2018), cloned to external/GD1-DR2, not redistributed | MIT |
| kit/inputs/stream_track_recomputed.ecsv, kit/inputs/orbit_fit_parameters.npy | the GD-1 track table and orbit-fit parameters, recomputed from Gaia DR2 by replaying the GD1-DR2 notebooks | derived from GD1-DR2 (MIT) and Gaia DR2 data |
| PenguinHarness 0.2.18 (@prismshadow/penguin-cli) | npm, installed by agent/install.sh | Apache-2.0 |
| SkillOpt | microsoft/SkillOpt at commit 45f65ca, cloned to external/SkillOpt | MIT |
| gala 0.3 | astro-gala on PyPI | MIT |
