# 冰岛 1960 · 5 km/hex · v03 地名修订

本版仅调整地图的地名字体。打开 Iceland 1960 5km v03.html 可选择地名查看所在格和颜色。Labels.csv 逐项列出 63 个地名的坐标、类别、前后编码和颜色。地图预览采用示意字体，游戏内字形由 TOAW IV 控制。

- Thingvallavatn、Myvatn、Thorisvatn 三处湖名统一采用 #2 正常大小蓝字。水体无论大小均按此规则。
- Selfoss、Hveragerdi、Eyrarbakki 等 21 个原蓝字居民点改为 #0 黄色。其余陆地地名保留已经正确的黄色字号，包括首都 #1 和机场、地标等 #3。地名看所指对象，沿海、岛屿、邻水、锚地均不改变颜色。
- 保留 v02 的 11,815 格、26 座通往外海的港口、189 个普通登陆格和 483 个仅两栖登陆格。海岸与路径资料见 Ports.csv、Landings.csv 和 Meta/project/regions/iceland1960/v02/README.md。

GAM 为 1960 年 9 月 6 日的地图底稿，未配置作战部队或胜利条件。MML 仅含地图，单独导入时请将目标剧本设为每格 5 公里。已按文件核查，未在游戏内实测 v03。用户提供的 v02 对照截图随本机 Meta/feedback 保存。

在仓库根目录用 Python 3.12 和 requirements.txt 安装的环境运行 python atlas.py iceland1960-v03。可从 Meta 将 data 和 coast 内容恢复到 out/IcelandInputs 和 out/IcelandCoast。截图只用于对照，可选恢复至 out/Iceland-v02-labels.png。输出在 out/Iceland-1960-v03，旧版本保留。
