# TOAW4ScenarioCreator · TOAW IV 地图

这是可独立复算的TOAW4地图项目。使用 baseline/ 中的 .gam、.mml 和 HTML 预览无需安装 Python。生成和修改地图需要 Python 3.12 与依赖，无需安装游戏。实际载入测试需要 TOAW IV。这里已完成地图与剧本 XML 拆装，其他地区的自动适配、战斗序列和事件的自动设计仍待开发。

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
