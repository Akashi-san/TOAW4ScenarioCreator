# TOAW4ScenarioCreator · TOAW IV 地图与剧本

冻结版本 `atlas-sce-v1.1` 支持地图生成、GAM/MML 成对导出、双方 OOB、补给和增援、事件控制的五轨计划，以及实验性 SCE 151 写入。北德流程把上述步骤串联起来。新地区仍需单独设计投影、地形、编制和事件。

使用 baseline/ 中的 GAM、MML 和 HTML 预览无需安装 Python。开发使用 Python 3.12 和 requirements.txt。离线生成无需启动游戏，实机验收需要 TOAW IV。

## 本版变更

相对 `atlas-sce-v1.0`，本版加入一步制作与两步审阅、双方五轨图、分队编制汇总、兵牌与番号校验、动员守备、边境筑垒、投送检查和同名 BMP 交付。详见 [冷战编制规则](COLD_WAR_OOB.md) 与 [剧本工作流](SCE.md)。旧版代码可通过原标签查阅。

## 验证冻结版

从仓库根目录用虚拟环境的 Python 运行，禁止使用 `-O`。

```sh
python atlas.py verify
python atlas.py sce-tests
python -m unittest discover -s tests -v
```

第一步校验北京冻结基线，第二步用合成数据检查 SCE 和换轨事件，第三步运行全套测试。新克隆不带本地实例，相关集成测试会显示跳过。恢复输入后再运行全套测试，核对跳过项。文件验证不替代实机测试。

## 实验性 SCE 写入

用 `python atlas.py sce --help` 查看参数。[SCE 写入说明](SCE.md) 列出底稿要求、地图尺寸、双方 OOB、事件和复核方法。仅有 MML 时生成地图底稿。具备受支持的完整 GAM 和指定 SCE 底稿时，可以直接生成新开局剧本。编辑器导入仍可使用。

## 冷战部队番号

查证冷战华约部队时先查 [Michael Holm 的编制与战斗序列资料库](https://www.ww2.dk/new/newindex.htm)，按战役日期逐级核对，保留团营和航空兵分队的完整出处。见 [番号考证](SCE.md#番号考证)。仅核对规则和本地输入时可运行 `python -m unittest discover -s tests -p test_designations.py -v`，无需生成剧本。

## 步兵班、侦察组与补充池

运行 `python atlas.py north infantry v03` 可用当前规则只读核查北德归档中的装备、侦察组与双方补充池，不生成剧本。将 v03 改为 v02 可核查原生版。此命令需要该版本的 GAM、SCE 和 Meta。规则与例外见 [步兵装备判读](SCE.md#步兵装备判读)。专项测试可用 `python -m unittest discover -s tests -p test_infantry.py -v`。

## 兵牌配色审查

可用 `python atlas.py north colors v03` 只读检查旧版配色，前提是在 out/Hamburg/v03 保留该版完整交付和 Meta。配色按国家和军种维护，详见 [兵牌配色](SCE.md#兵牌配色)。当前规则仍在校对，历史成品沿用原样。

## 剧本制作模式

先按用户指定的模式工作。未指定时先问用户，等答复再制作。仅做引擎维护、归档核查或单独地图时无需选择。

两步模式先生成审阅目录，打开其中的 HTML 检查地图、编队、代表算子及全表。切换五案时红蓝双方同图显示，点击编队名可单独核查路径，驻场航空兵仅画驻场。把摘要和页面交给用户。修改输入后用新目录再次审阅。用户明确批准本次编制与路径后，才用 `--approve` 指定审阅目录名，在另一新目录完成事件和正式输出。程序比对审阅文件、源码、输入与期限选项的 SHA-256，变化则拒绝继续。批准参数由操作者根据用户答复填写。一步模式直接制作并随成品提供相同材料。

## 北德剧本

在本地交付的 Meta 中找到以下三个路径，按原层级恢复到仓库根目录。只补充缺失的输入，已有文件先核对来源清单和哈希。保留当前仓库的 atlas.py 和 src/。

- `out/Lab1224/Event Lab L.sce` 为经过校验的二进制底稿。
- `out/SCE-v12/Cedar Plain 1943 5km v01/Cedar Plain.gam` 为 XML 底稿。
- `out/Hamburg/inputs/` 包括地理图层、地名、编队、计划表和设计依据。请从匹配本版的本地交付恢复完整目录，特别是 `orders.json`、`designations.csv`、`denmark-border.geojson`、`narrative.json`、`Briefing.bmp` 和 `照片来源.md`。旧归档可能缺少其中部分文件。跨设备时私下另行复制，详见 [指挥、边防与投送](SCE.md#指挥边防与投送)。仅 lab、gate 两组实验可以省略该目录。

全部命令离线运行，每次使用新的版本名，结果写入 `out/Hamburg/<版本名>/`。

|命令|结果|
|---|---|
|`python atlas.py north build review-a --mode two-step`|两步模式，先交审阅包并停下|
|`python atlas.py north build approved-a --mode two-step --approve review-a`|收到批准后复核并正式制作|
|`python atlas.py north build native-test --mode one-step`|一步制作，按原生规则结算|
|`python atlas.py north build fixed-test --mode one-step --fixed-end`|期限对照版 Hamburg 1989 Fixed，进入第 25 日时触发结束事件|
|`python atlas.py north lab lab-test`|固定回合和占领状态对照|
|`python atlas.py north gate gate-test`|相邻格实际占领、同条件事件冲突对照|
|`python atlas.py north probe probe-test`|施韦林占领实验，变更部署，保留当前原生方案的事件和目标，仅供诊断|

两种正式构建共用日历、地图、编制、目标、补给和基础事件。`--fixed-end` 会追加固定截止事件，并采用对应的简报结尾。归档源码和当前程序的 Meta 可能不同，跨设备字体也可能影响预览哈希。重建历史归档时应在独立目录使用该版 Meta 内的程序和输入。

以下实机结果只适用于历史归档。此前在 TOAW IV 4.1.0.40 的测试中，原生版两个玩家方向均完成至少 24 回合。期限版仅有双方电脑完成 24 回合的记录。两方五轨的证据来自多条分支，部分使用了读档换方或调整部署的诊断副本。详见 [验收方法](SCE.md#验收)。原始存档与验收表只保存在本地。

## 版本和本地输出

[冰岛 1960 v03](releases/Iceland-1960/v03/) 是最后一个随生成器归档的地图实例，版本标签为 `iceland1960-v3.0`。归档含成品、预览、核查表、来源清单及 SHA256SUMS。完整 Meta 和用户截图留在本地交付包。离线预览的资料索引链接需要同目录的 Iceland 1960 Meta 文件夹。

此后新生成的地图、剧本及其元数据（含预览、说明、核查表、来源清单和资料缓存）仅保存在本地。程序继续在 out/ 下生成完整交付包。验收后请在本地交付目录按版本保留整套文件。跨设备使用同一份输出时需要另行复制。GitHub 保留既有样例，后续同步程序、可复用配置、测试和开发文档。

## 线性地形与陡坡

新地区使用 src/edge_terrain.py。先保留原始矢量及图框外至少一格，按投影格心用 trace_sides 收集跨边证据。通过 write_terminals 选接水、出图方向。陆格指向水面的半边保留在陆格，图外半边按源线走向选取。不要只因邻水、靠图边就延长。用 simplify_frame 整理边缘路口，复查沿边切线、过密出口、连通分量和真实源头。用 escarpments 对高程进行法向剖面采样，分级阈值按地区与尺度设置，高侧写入方向位。导出后对两个文件分别执行 validate 并核查剩余断点。旧版冻结流程保持可复现。

格边处理首个冻结版本的标签为 `atlas-edge-v1.0`。`python atlas.py verify` 检查冻结基线，`python atlas.py edge-tests` 检查多尺度出图、河口与断崖。未恢复本地伊斯帕尼奥拉岛样例时，实图河口测试会跳过。

两个地区的生成程序及空白预览模板随代码保存。换机复算需另行恢复本地交付包中的输入。

- `python atlas.py beijingwest` 使用北京西北部交付包的 `Meta/out/WestBJInputs`，在仓库中恢复为 `out/WestBJInputs`。
- `python atlas.py hispaniola1962` 使用伊斯帕尼奥拉岛交付包的 `Meta/data`，在仓库中恢复为 `out/HispaniolaInputs`。在运行实图河口测试前先生成该图。

## 冰岛 1960

[第三版地名说明](regions/iceland1960/v03/README.md)。运行 `python atlas.py iceland1960-v03`，沿用第二版海岸设计并逐项检查蓝色水体与黄色陆地地名。

[第二版海岸通行规则及复算说明](regions/iceland1960/v02/README.md)。运行 `python atlas.py iceland1960-v02` 从固定第一版生成至 out/Iceland-1960-v02。第二版另需恢复 Meta/coast 至 out/IcelandCoast，可加 `--fetch` 下载。港口与登陆区可在 HTML 中逐格核查。

[冰岛 1960 v01 成品](releases/Iceland-1960/v01/)对应标签 `iceland1960-v1.0`。该版保留原始地名配色，后续版本按 AGENTS.md 使用黄色港镇地名。SHA256SUMS 可核对交付文件。仓库保存来源清单，完整 Meta 原件另存于交付包。HTML 中的资料索引链接需要同目录的 Iceland 1960 Meta 文件夹。

[全岛 5 km/hex 的资料与复算说明](regions/iceland1960/README.md)。恢复 Meta/data 到 out/IcelandInputs 后运行 `python atlas.py iceland1960`。可加 `--fetch` 下载缺项并校验。默认输出到 out/Iceland-1960。

## 德国中部 1985

[成品及史料说明](releases/Germany-1985/)覆盖卡塞尔、莱比锡和维尔茨堡周边。按下文安装依赖后，在仓库根目录执行 `python atlas.py germany1985`，得到 `out/Germany-1985/` 下的 GAM、同名 MML 和离线分层预览。修改 [地区配置与流程](regions/germany1985/) 后可单独重建。默认 build 和 reproduce 仍用于北京。

## 在新电脑开始

打开本项目根目录，让 Codex 阅读 AGENTS.md 和本文件。可直接给它以下指令。

> 先运行 python atlas.py verify。用 Python 3.12 建立项目虚拟环境，安装 requirements.txt，运行 python atlas.py reproduce --full。报告复现结果，日常修改只写入新版本。

Windows PowerShell 示例

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe atlas.py verify
.\.venv\Scripts\python.exe atlas.py reproduce --full
```

macOS 或 Linux

```sh
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python atlas.py verify
.venv/bin/python atlas.py reproduce --full
```

依赖版本取自原 Windows 运行环境。其他平台如需更换依赖版本，先用 reproduce 比较结果。verify 只需标准库。安装依赖后重建无需联网。reproduce 检查输入及成品哈希、成对地图内容和重建的 MAP 节点，不要求跨系统 XML 换行或预览文件逐字节相同。build 生成修改版，默认从第一版格网开始，带 --full 从离线瓦片重建第一版。运行会更新 out/ 下的同名文件。

## 文件

- baseline/ 是原成品和历史说明。旧说明中的路径与运行方法仅供溯源，本项目以本文件为准。
- inputs/ 是地形高程、边界、地名、底图瓦片、空白模板。gh0 含北京段，不能用于全国地名查询。数据来源和使用限制见 baseline/北京地图说明.md 与第二版说明。
- src/mvt.py、make.py、prepare_v2.py、beijing_v2.py、map_export.py、preview_v2.py 依次处理地理数据、初版、校准、地图构建、双文件输出和预览。fetch.py 是原始下载脚本，不参与离线生成。
- reference/terrain/ 保存两轮测试样本和研究成果。可选 Node 分析工具 terrain.cjs 依赖另外提供的历史剧本目录，绝对路径作为命令行参数传入。请在副本中做分析，因为它会刷新统计表。历史游戏剧本、游戏程序与手册不在项目内。
- tools/toaw-gam-workflow.ps1 提供 extract、validate、build，使用时指定 -Project 目录及 -Gam 输入或 -Output 输出。可从 baseline 中的 GAM 重新提取。
- SHA256SUMS 用于校验输入和固定成品。后续版本不要覆盖它们。

## 地图与剧本的来源归档

每次保存 GAM 和 MML 时，在成品旁生成“项目名 Meta”目录。打开 `00 资料索引.html` 可以查阅本地文件，`00 来源清单.csv` 记录相对路径、说明、网址或本地出处、大小、SHA-256 和状态。交付成品时一并复制这个目录。网页源码用 .html.txt 保存，原始网页的样式与外链资源不一定能离线加载。

北京自动归档仓库内的冻结输入和基础地图。德国的清单在 [sources.json](regions/germany1985/sources.json)。首次执行 `python atlas.py germany1985` 会在 `out/Germany-1985/Germany 1985 Meta/` 下载约 94 MB 的外部资料。已有同名目录可先复制到这里，校验通过的原件会复用。德国样例的来源清单已随历史版本保存，下载缓存保存在各设备本地。

如只想离线复算，可在 PowerShell 设置 `$env:ATLAS_OFFLINE='1'`。使用 `Remove-Item Env:ATLAS_OFFLINE` 恢复下载。网络失败、原件变化或缓存不匹配会列为“待核对”，地图仍可生成。再次运行会重试。检查待核对行后再确认资料是否齐全。

新增项目时，向 `save_pair(gam, text, sources=rows, meta_name="项目名")` 提供非空清单。每项用 path 指定归档内相对路径，title 写用途，local 为仓库内相对路径，url 为可公开记录的 HTTPS 地址。远程原件建议固定 sha256，可用首次归档的清单核对。不要记录临时签名地址或密钥。清单需由制作者在引用资料时维护，程序无法从成品反推出未登记的引用。

## 多设备协作

[项目私有仓库](https://github.com/Akashi-san/TOAW4ScenarioCreator) 的默认分支为 main，首个固定版本为 beijing-v2.0。使用有仓库权限的 GitHub 账号在新设备上克隆一次。

```sh
git clone https://github.com/Akashi-san/TOAW4ScenarioCreator.git
cd TOAW4ScenarioCreator
```

在 Codex 中打开克隆的目录，先读 AGENTS.md。按上面的说明安装依赖并验证。每次开始前在干净的 main 分支运行 git pull --ff-only。完成后检查 git status 和 git diff，逐项核对暂存文件后按用户指示推送。并行修改时使用不同分支。不要再向 releases/ 添加新实例。

其他设备只能拉取已推送的文件，聊天记录和虚拟环境不随仓库同步。原始 ZIP 的说明保留了创建仓库之前的示例地址，以本页为准。
