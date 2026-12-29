# TOAW4ScenarioCreator

[简体中文](#中文指南) · [English](#english-guide) · [命令速查 / Command reference](#commands) · [北德输入 / Northern Germany inputs](#north)

为 **The Operational Art of War IV（TOAW IV）** 制作六角格地图和战役剧本。用 Python 复现地图，用 Codex 或其他大语言模型（LLM）整理史料、编写地区脚本、设计双方作战方案，再由你审阅和试玩。

Build hex maps and scenarios for **The Operational Art of War IV**. Reproduce a map with Python, then work with Codex or another language model to research a theater, write a regional builder and design plans for both sides. You review the results and playtest them.

| 想做什么 / Goal | 从哪里开始 / Start here |
| --- | --- |
| 先看地图 / Explore a map | [北京 Beijing](baseline/) · [德国中部 Central Germany](releases/Germany-1985/) · [冰岛 Iceland](releases/Iceland-1960/v03/) |
| 跑通第一个示例 / Run the first example | [安装与复算](#install-zh) · [Install and reproduce](#install-en) |
| 让模型协助创作 / Work with an LLM | [中文提示词](#prompts-zh) · [English prompts](#prompts-en) |
| 制作和验收剧本 / Build and test a scenario | [剧本流程](#scenario-zh) · [Scenario workflow](#scenario-en) · [SCE 151](SCE.md) |

## 中文指南

**只想看成品？** 下载示例目录，在本地浏览器打开其中的 HTML。试试在 [北京预览](baseline/北京地图预览%20v2.html) 里搜索地名、切换图层。浏览无需安装 Python 或游戏。要在游戏里编辑，请用 TOAW IV 编辑器打开 GAM 副本并另存，或将 MML 导入目标剧本，核对每格公里数与年代。

| 文件 | 用途 |
| --- | --- |
| `.mml` | 只有 `GAME/MAP`，可把同一张地图用于其他剧本。没有日历、部队或事件。 |
| `.gam` | 可编辑的 XML。随库地图是底稿。完整剧本还要配置双方战斗序列（OOB）、部署、补给、增援、事件和胜负条件。 |
| `.sce` + `.bmp` | 游戏剧本和同目录同名简介图。实验性 SCE 151 写入器需要指定的本地模板。 |
| HTML、CSV、`项目名 Meta/` | 离线预览、检查表、来源索引及原始资料。历史样例只收录其中一部分。 |

<a id="install-zh"></a>
### 安装并复现北京地图

准备 Git 和 **Python 3.12**。在有仓库访问权限的终端运行以下命令。已克隆的用户直接进入仓库根目录。首次安装依赖通常需要联网，之后北京示例可以离线运行，无需配置模型或 API 密钥。

```sh
git clone https://github.com/Akashi-san/TOAW4ScenarioCreator.git
cd TOAW4ScenarioCreator
```

**Windows PowerShell**

```powershell
py -3.12 -m venv .venv
$py = '.\.venv\Scripts\python.exe'
& $py atlas.py verify
& $py -m pip install -r requirements.txt
& $py atlas.py reproduce --full
```

**macOS / Linux**

```sh
python3.12 -m venv .venv
.venv/bin/python atlas.py verify
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python atlas.py reproduce --full
```

`verify` 仅用标准库，检查冻结文件的哈希、网格和两份地图。`reproduce --full` 从离线瓦片重建北京 2.5 km/格地图，比较规范化后的 MAP。看到 **`6699 cells, 521 places, matching GAM/MML`** 和 **`Frozen MAP reproduced successfully.`** 即复算成功。

打开 `out/北京地图预览 v2.html` 查看结果。旁边有 `Beijing 2.5km v2.gam`、同名 MML、地名索引和 Meta。日常改图用 `python atlas.py build`，默认从北京第一版格网开始。**两条构建命令都会更新同名输出**，有旧成果时先保留整套副本，或在新克隆中操作。

下文的 `python` 指虚拟环境解释器。PowerShell 可换成 `& $py`，macOS/Linux 可换成 `.venv/bin/python`。若 `py -3.12` 找不到解释器，用已安装的 Python 3.12 可执行文件完整路径创建环境。依赖按 Windows 环境固定，换版本后请重跑完整复算。不要使用 `-O`，它会关闭部分检查。

<a id="prompts-zh"></a>
### 和 Codex 或其他 LLM 协作

在 Codex 或能读写文件、运行终端的助手中打开**仓库根目录**。请它先读 [AGENTS.md](AGENTS.md)、本页和地区说明。新地区需要模型协助编写代码、准备输入、在 `atlas.py` 注册命令。命令行没有直接接收地名或自然语言的参数。

若使用纯聊天模型，贴出相关规则、目录结构和脱敏后的输入样例，让它返回补丁、运行命令和预期结果。在本机检查补丁并运行，再把错误、格坐标或检查表片段反馈给模型。游戏原件、私有模板、存档和密钥留在本机。

**第一次试用**可以直接复制这段。

> 先读 AGENTS.md 和 README.md。检查 Git 状态和 Python 3.12 环境，运行 atlas.py verify。确认不会覆盖旧输出后，复现北京地图。告诉我预览路径、格数、地名数和 GAM/MML 是否一致。列出实际运行的命令和未验证项，不改冻结文件。

**新建地图**时，给出图幅、年份、比例和需要考证的细节。以下是一个新开发任务。

> 只做地图。以 1944 年 6 月的卡昂为中心，覆盖东西约 120 公里、南北约 90 公里，每格 2.5 公里。先列出图幅、投影和史料缺口。用同期地图核对桥梁、铁路与港口，标明哪些地形来自现代数据。新增独立地区流程和测试，保留北京基线。输出到 out/ 下的新版本目录，交付同名 GAM/MML、可缩放预览、来源和检查表。逐港核查深水通道，区分普通登陆格和仅两栖格，报告道路断点。

**把地图扩展为剧本**时，说明双方、开局日、回合长度、总回合数、部队层级和目标。下面的参数是设计示例。

> 基于刚才的卡昂地图，用两步模式设计盟军对德军的剧本。1944 年 6 月 6 日开局，每回合半天，共 20 回合，以营为主。以滩头补给、奥恩河渡口和卡昂控制权为胜负依据。先读 SCE.md，检查本地底稿，列出缺项。把有史料支持的番号、推定部署和游戏平衡调整分开。先交地图、双方 OOB、代表算子与全表、五套双方同图的行动方案和中英简报，等我明确批准再制作事件和正式剧本。

<a id="scenario-zh"></a>
### 剧本制作与验收

1. **选模式。** 新建或重制可玩剧本时，未指定模式就先询问并等待答复。两步模式先审阅，批准后制作。一步模式直接制作，随成品附同样的审阅材料。单独制图、只读审查和引擎开发无需选模式。
2. **审阅方案。** 检查双方编制、装备、补给、增援和部署。五套方案每套都在同一张地图上用红蓝箭头画出各编队路线，说明双方目标。核对英文简报及中文对照。游戏内简报、结局和事件新闻用英文。反馈时指出方案、编队、坐标和预期变化。修改后用新目录重新审阅。
3. **生成并回读。** [北德流程](#north) 展示如何从审阅到批准。其他地区按 [SCE.md](SCE.md) 准备完整 GAM 和受支持的模板。缺模板时仍可做地图、整理编制并走编辑器导入流程。只有 MML 时，即使写出 SCE 也只是地图底稿。
4. **进游戏验收。** 分项记录文件回读、编辑器载入、实际开局、双方完整回合和电脑对手（PO）各轨执行情况。核对占领、增援、换轨、结算和存档。只做过文件检查的版本应标明“未在游戏内验证”。

更多地区、测试、北德私有输入恢复和故障处理见[双语速查](#commands)。

## English guide

**Just want to see a map?** Download a sample folder and open its HTML file locally. Try searching for a place or toggling layers in the [Beijing preview](baseline/北京地图预览%20v2.html). Browsing requires neither Python nor the game. To edit a map in TOAW IV, open a copy of the GAM in the editor and save under a new name, or import the MML into a scenario and check its date and scale.

| File | What it contains |
| --- | --- |
| `.mml` | Just `GAME/MAP`. Reuse the map in another scenario and set the calendar, forces and events there. |
| `.gam` | Editable XML. The bundled maps are starting points. A full scenario also needs orders of battle (OOBs), deployment, supply, reinforcements, events and victory conditions. |
| `.sce` + `.bmp` | The game scenario and its briefing image, kept together with the same base name. The experimental SCE 151 writer requires a specific local template. |
| HTML, CSV, `<project> Meta/` | Offline previews, audit tables, source index and archived materials. Historical samples include a subset. |

<a id="install-en"></a>
### Install and reproduce the Beijing map

Use Git and **Python 3.12**. Clone with an account that has repository access. If you already have a checkout, start in its root directory. Installing dependencies usually requires internet access. The Beijing example then runs offline without an LLM or API key.

```sh
git clone https://github.com/Akashi-san/TOAW4ScenarioCreator.git
cd TOAW4ScenarioCreator
```

**Windows PowerShell**

```powershell
py -3.12 -m venv .venv
$py = '.\.venv\Scripts\python.exe'
& $py atlas.py verify
& $py -m pip install -r requirements.txt
& $py atlas.py reproduce --full
```

**macOS / Linux**

```sh
python3.12 -m venv .venv
.venv/bin/python atlas.py verify
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python atlas.py reproduce --full
```

`verify` uses only the standard library to check frozen file hashes, grid coverage and the map pair. `reproduce --full` rebuilds Beijing at 2.5 km/hex from offline tiles and compares the normalized MAP to the baseline. Look for **`6699 cells, 521 places, matching GAM/MML`** and **`Frozen MAP reproduced successfully.`**

Open `out/北京地图预览 v2.html`. The same folder contains `Beijing 2.5km v2.gam`, its matching MML, a place index and the Meta folder. For everyday edits, `python atlas.py build` starts from the Beijing v1 grid. **Both builds update files with the same names.** Preserve any previous output as a complete set or use a fresh clone.

Below, replace `python` with `& $py` in the same PowerShell session or `.venv/bin/python` on macOS/Linux. If the Windows launcher cannot find 3.12, use the full path to your Python 3.12 executable to create the environment. Dependencies were pinned on Windows. Repeat the full reproduction check after changing versions. Avoid `-O` because it disables assertions.

<a id="prompts-en"></a>
### Work with Codex or another LLM

Open the **repository root** in Codex or another assistant that can edit files and run commands. Ask it to read [AGENTS.md](AGENTS.md), this guide and the regional notes first. For a new theater, the assistant can prepare data, write a regional builder and register a command in `atlas.py`. The CLI accepts named commands, so a place name alone won't generate a map.

With a chat-only model, share relevant rules, the directory layout and sanitized input samples. Ask for a patch, commands and expected results. Inspect and run the patch locally, then share errors, hex coordinates or excerpts from the audit tables. Keep game files, private templates, saves and credentials local.

**Try the existing example**

> Read AGENTS.md and README.md. Check Git status and the Python 3.12 environment, then run atlas.py verify. Once you know existing output is safe, reproduce the Beijing map. Report the preview path, hex and place counts, and whether the GAM and MML match. List the commands you ran and any checks still outstanding. Leave the frozen files unchanged.

**Create a new map** by specifying bounds, date, scale and features to research. This example requires a new builder.

> Map only. Center the map on Caen in June 1944, about 120 km east to west and 90 km north to south at 2.5 km/hex. Start with the bounds, projection and gaps in the sources. Check bridges, railways and ports against period maps. Identify terrain derived from modern data. Add a regional builder and tests, preserving the Beijing baseline. Deliver a matching GAM/MML pair, zoomable preview, sources and checks in a new version folder under out/. Trace deep-water access to each port, distinguish ordinary from amphibious-only landing hexes and flag road breaks.

**Turn that map into a scenario** by adding the sides, start date, turn length, duration, unit scale and objectives. These are example design choices.

> Design a two-step Allied vs. German scenario on the Caen map. Start on 6 June 1944 with 20 half-day turns and mainly battalion-sized units. Base victory on beachhead supply, the Orne crossings and control of Caen. Read SCE.md, check local templates and list missing inputs. Separate documented unit identities, inferred deployments and balance changes. Show the map, both OOBs, representative counters, the full unit list, five plans showing both sides together and a bilingual briefing. Wait for my explicit approval before building events and the final scenario.

<a id="scenario-en"></a>
### Build and test a scenario

1. **Choose a mode.** When creating or remaking a playable scenario, the assistant should ask and wait if you haven't selected a mode. Two-step builds pause for review. One-step builds deliver the same review materials with the finished scenario. Map-only tasks, read-only audits and engine work skip this choice.
2. **Review the design.** Check both forces, equipment, supply, reinforcements and deployment. Each of the five plans should plot formation routes with red and blue arrows on the same map and explain both sides’ objectives. Read the English briefing and Chinese translation. In-game briefings, outcomes and news use English. For revisions, identify the plan, formation, hex and desired change. Review each revision in a new folder.
3. **Export and read back.** The [Northern Germany example](#north) shows the approval sequence. For another theater, follow [SCE.md](SCE.md) to prepare a complete GAM and supported template. Without the template, you can still build the map, prepare the OOB and use the editor import workflow. An SCE made from MML alone is a map draft.
4. **Playtest in TOAW IV.** Record file checks, editor loading, scenario startup, full turns for both sides and each Programmed Opponent (PO) track separately. Check occupation, reinforcements, track changes, end conditions and saves. Label file-only checks as “not tested in game.”

<a id="commands"></a>
## 命令速查 / Command reference

从仓库根目录运行。每次构建前先检查目标目录。

Run from the repository root. Check the destination before each build.

| 命令 / Command | 输入与用途 / Inputs and purpose |
| --- | --- |
| `python atlas.py --help` | 地图命令与选项 / Map commands and options |
| `python atlas.py build --full` | 从瓦片重建北京，允许修改结果 / Rebuild Beijing from tiles with your edits |
| `python atlas.py germany1985` | [德国中部 15 km/格](regions/germany1985/) → `out/Germany-1985/`. Central Germany, 15 km/hex. |
| `python atlas.py iceland1960` | [冰岛 v01](regions/iceland1960/README.md) · Restore `Meta/data` → `out/IcelandInputs/` |
| `python atlas.py iceland1960-v02` | [海岸与登陆 / Coastal access](regions/iceland1960/v02/README.md) · 另需 / also restore `Meta/coast` → `out/IcelandCoast/` |
| `python atlas.py iceland1960-v03` | [地名修订 / Label revision](regions/iceland1960/v03/README.md) · 同 v02 输入 / same inputs as v02 → `out/Iceland-1960-v03/` |
| `python atlas.py beijingwest` | 北京西北部 / NW Beijing · `Meta/out/WestBJInputs` → `out/WestBJInputs/` |
| `python atlas.py hispaniola1962` | 伊斯帕尼奥拉岛 / Hispaniola · `Meta/data` → `out/HispaniolaInputs/` |
| `python atlas.py sce --help` | [GAM 或 MML 写入 SCE / Write SCE from GAM or MML](SCE.md#调用) |
| `python atlas.py north --help` | 北德剧本、实验和归档检查 / Northern Germany scenario, experiments and audits |

**资料恢复 / Restoring inputs.** 表中 Meta 指对应地区本地交付包的资料目录。冰岛三条命令可加 `--fetch` 下载缺项并校验。校验失败时恢复与原哈希匹配的文件。

Meta paths refer to the corresponding local delivery. All three Iceland commands accept `--fetch` to download and verify missing data. If a hash differs, restore the matching archived file.

**离线构建 / Offline builds.** 德国中部首次归档会尝试下载约 94 MB 的[外部资料](regions/germany1985/sources.json)。PowerShell 中可先设 `$env:ATLAS_OFFLINE='1'`，用 `Remove-Item Env:ATLAS_OFFLINE` 恢复。地图可在资料未齐时生成，交付前检查“待核对”行。

The first Central Germany build tries to archive about 94 MB of sources. In PowerShell, set `$env:ATLAS_OFFLINE='1'` to skip archive downloads and use `Remove-Item Env:ATLAS_OFFLINE` to resume them. A map can build with missing sources. Check rows marked `待核对` (pending) before delivery.

<a id="north"></a>
### 北德 1989 / Northern Germany 1989

**新克隆不含以下私有输入。** 从匹配版本的本地 Meta 按原层级恢复，先核对已有文件的哈希，保留当前程序。

**Fresh clones lack these private inputs.** Restore the following paths from the matching local Meta archive. Check existing files against the manifest and keep the current code.

| 仓库相对路径 / Repository path | 内容 / Contents |
| --- | --- |
| `out/Lab1224/Event Lab L.sce` | 写入器校验的原始二进制模板 / Exact binary template verified by the writer |
| `out/SCE-v12/Cedar Plain 1943 5km v01/Cedar Plain.gam` | XML 底稿 / XML base |
| `out/Hamburg/inputs/` | 恢复整个目录 / Restore the entire directory, including `places.csv`, `formations.csv`, `plans.csv`, `orders.json`, `designations.csv`, `land.geojson`, `lakes.geojson`, `denmark-border.geojson`, `rivers_lake_centerlines.geojson`, `roads.geojson`, `railroads.geojson`, `narrative.json`, `Briefing.bmp`, `照片来源.md` |

每个构建使用新的版本名，仅用英文字母、数字和连字符。结果在 `out/Hamburg/<version>/`。

Use a new version name containing only ASCII letters, digits and hyphens for each build. Results go to `out/Hamburg/<version>/`.

**两步模式，先审阅 / Two-step mode, review first**

```sh
python atlas.py north build review-a --mode two-step
```

打开 `out/Hamburg/review-a/` 的 HTML，对照 `OOB.csv` 和 `Objectives.csv`。保留 `Review.json`，仅在用户明确批准本次编制与路径后执行下一条。

Open the HTML in `out/Hamburg/review-a/` alongside `OOB.csv` and `Objectives.csv`. Keep `Review.json`. Run the next command only after explicit approval of this roster and these routes.

```sh
python atlas.py north build approved-a --mode two-step --approve review-a
```

`--approve` 使用审阅目录名。程序会比对审阅材料、记录的源码与输入的 SHA-256 以及期限选项。发生变化时另建审阅目录并重新取得批准。

Pass the review folder name to `--approve`. The builder checks SHA-256 hashes of review files, tracked source code and inputs, plus the end-date option. If they change, create a fresh review and obtain approval again.

**一步模式 / One-step mode**

```sh
python atlas.py north build native-test --mode one-step
```

默认使用游戏原生期限。加 `--fixed-end` 可在进入第 25 日时触发结束事件。两步模式须在两次命令中保持一致。

The default uses TOAW’s native calendar. Add `--fixed-end` to trigger the end event on entry into day 25. Use the same setting at both stages of a two-step build.

<details>
<summary>实验、归档与验收记录 / Experiments, audits and historical playtests</summary>

| 命令 / Command | 用途 / Purpose |
| --- | --- |
| `python atlas.py north lab lab-test` | 回合和占领对照 / Turn and occupation controls |
| `python atlas.py north gate gate-test` | 相邻格占领和事件冲突 / Adjacent occupation and competing events |
| `python atlas.py north probe probe-test` | 修改部署的施韦林诊断副本 / Schwerin diagnostic with altered deployment |
| `python atlas.py north infantry v03` | 只读核查步兵、侦察组与补充池 / Audit infantry, reconnaissance and replacements |
| `python atlas.py north colors v03` | 只读核查配色 / Audit counter colors |

`lab` 和 `gate` 只需两个底稿。`probe` 还需完整地区输入。只读检查需要对应版本的本地完整归档。

`lab` and `gate` need both templates. `probe` also needs the regional inputs. Read-only audits require the complete local delivery for the named version.

历史记录仅适用于 TOAW IV 4.1.0.40 的特定归档。原生版两个玩家方向都完成过至少 24 回合。期限版仅有双电脑 24 回合记录。部分五轨证据来自换方或改部署的分支。

These records cover specific historical builds on TOAW IV 4.1.0.40. The native build reached at least 24 turns with a human playing each side in separate runs. The fixed build has a 24-turn computer-vs-computer record only. Some track evidence came from side switches or diagnostic deployments. See [验收 / Playtesting](SCE.md#验收).

</details>

### 验证与排错 / Checks and troubleshooting

```sh
python atlas.py verify
python atlas.py edge-tests
python atlas.py sce-tests
python -m unittest discover -s tests -v
```

| 现象 / Symptom | 处理 / Action |
| --- | --- |
| `Frozen file changed` | 对照 `SHA256SUMS` 检查 `inputs/` 和 `baseline/`，保留修改副本。 / Compare against the manifest and preserve edits separately. |
| `ModuleNotFoundError` | 用同一虚拟环境的解释器安装依赖和执行脚本。 / Run pip and the script with the same virtual environment interpreter. |
| `skipped` | 按测试提示恢复本地输入或生成所需样例，再复测。 / Read each skip reason, restore local inputs or build the required fixture, then rerun. |
| `Restore local inputs from Meta` | 核对上表所列的北德文件。 / Check the Northern Germany paths above. |
| `Review or inputs changed` | 用新版本名重新审阅，保留原审阅包。 / Keep the original review and repeat the review under a new name. |

### 开发与归档 / Development and archiving

- [北京基线 / Beijing baseline](baseline/北京地图说明%20v2.md) · [地图编码 / Map encoding](reference/terrain/地形分析/地图编码说明.md) · [编制 / Cold War OOB](COLD_WAR_OOB.md) · [剧本规则 / Scenario rules](SCE.md) · [协作约定 / Agent instructions](AGENTS.md)
- [格边 / Hex edges](src/edge_terrain.py) · [海岸 / Coasts](src/coast.py) · [成对导出 / Paired export](src/map_export.py) · [审阅 / Review](src/scenario_review.py) · [GAM 工具 / GAM tools](tools/toaw-gam-workflow.ps1)

使用 PowerShell 工具拆装 GAM 时，给 `-Project`、`-Gam` 和 `-Output` 传绝对路径。

For `extract`, `validate` and `build` in the PowerShell GAM tool, use absolute paths for `-Project`, `-Gam` and `-Output` as applicable.

新地区独立配置投影、尺度、年代、史料和测试。检查地形互斥、双向连接、出图端点、海岸和地名。调用 `save_pair(gam, text, sources=rows, meta_name="Project")` 时传入实际引用的非空来源表。每项含归档相对路径 `path`、用途 `title` 及仓库相对路径 `local` 或公开 `url`，远程原件建议固定 `sha256`。查看 Meta 中的 `00 资料索引.html` 和 `00 来源清单.csv`。

Define projection, scale, period, sources and tests per theater. Check incompatible terrain, reciprocal links, map exits, coasts and labels. Pass a nonempty source list to `save_pair`. Give each entry an archive-relative `path`, a descriptive `title` and a repository-relative `local` path or public `url`. Pin remote files with `sha256` where possible. Inspect the HTML index and CSV manifest in Meta.

在干净的 `main` 上用 `git pull --ff-only` 更新。历史标签包括 `beijing-v2.0`、`atlas-edge-v1.0` 和 `atlas-sce-v1.1`。冰岛 1960 v03 是最后一个随库提交的地图实例。后续成果、Meta、资料缓存、装备库和存档留在本机，按版本另行备份。只同步程序、可复用配置、测试与开发文档。

Update a clean `main` with `git pull --ff-only`. Historical tags include `beijing-v2.0`, `atlas-edge-v1.0` and `atlas-sce-v1.1`. Iceland 1960 v03 is the last bundled map. Keep later outputs, Meta folders, caches, equipment databases and saves local. Back them up by version. Commit only code, reusable configuration, tests and developer documentation.
