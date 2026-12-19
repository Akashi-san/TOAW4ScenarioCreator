# TOAW4ScenarioCreator · TOAW IV 地图

## 德国中部 1985

[成品及史料说明](releases/Germany-1985/)覆盖卡塞尔、莱比锡和维尔茨堡周边。按下文安装依赖后，在仓库根目录执行 `python atlas.py germany1985`，得到 `out/Germany-1985/` 下的 GAM、同名 MML 和离线分层预览。修改 [地区配置与流程](regions/germany1985/) 后可单独重建。默认 build 和 reproduce 仍用于北京。

## 北京地图 v2

这是可独立复算的北京地图项目。使用 baseline/ 中的 .gam、.mml 和 HTML 预览无需安装 Python。生成和修改地图需要 Python 3.12 与依赖，无需安装游戏。实际载入测试需要 TOAW IV。这里已完成地图与剧本 XML 拆装，其他地区的自动适配、战斗序列和事件的自动设计仍待开发。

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

## 多设备协作

[项目私有仓库](https://github.com/Akashi-san/TOAW4ScenarioCreator) 的默认分支为 main，首个固定版本为 beijing-v2.0。使用有仓库权限的 GitHub 账号在新设备上克隆一次。

```sh
git clone https://github.com/Akashi-san/TOAW4ScenarioCreator.git
cd TOAW4ScenarioCreator
```

在 Codex 中打开克隆的目录，先读 AGENTS.md。按上面的说明安装依赖并验证。每次开始前在干净的 main 分支运行 git pull --ff-only。完成后检查 git status 和 git diff，提交希望同步的文件并执行 git push。并行修改时使用不同分支。out/ 为临时输出，验收后的成品请另存至 releases/ 下的新版本目录并提交。

其他设备只能拉取已推送的文件，聊天记录和虚拟环境不随仓库同步。原始 ZIP 的说明保留了创建仓库之前的示例地址，以本页为准。
