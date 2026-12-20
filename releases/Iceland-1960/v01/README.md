# 冰岛全岛 · 1960 年 · 第 1 版

在浏览器打开 Iceland 1960 5km.html，可离线缩放、检索地名和查看格子坐标。PNG 为全图。Grid.csv 记录每格经纬度、现代高程采样、起伏、地名与方向掩码。

在 TOAW IV 编辑器中使用同名 GAM 作为剧本底稿，另存后再编辑。MML 仅含 GAME/MAP，导入其他剧本时请另设每格 5 公里和年代。GAM 的 ENVIRONMENT scale 为 1，CALENDAR 从 1960 年 9 月 6 日起。月日、天气、双方和 7 项默认事件沿用空白模板。没有配置部队、战斗任务或胜利条件。未在游戏内实测。

## 图幅

- 北向上，139 × 85 格，原点在左上角。奇数列向上半格。以北纬 65°、西经 19° 为中心的 WGS84 方位等距投影。相邻格中心相距 5 公里，列距为 4.3301 公里。每格约 21.65 平方公里。
- 11,815 格中有 4,727 格陆地，含 544 格积雪冰盖。保留赫马岛和格里姆塞岛各至少一格。小岛、狭窄峡湾和海岬有取舍。浅水用距陆地中心不超过 10 公里的近岸带表示，未按航海水深划分。主要湖泊按格概化。
- 63 个地名中包括 48 个城镇。采用 ASCII 转写。海岸聚落吸附至邻水陆格，最大偏移约 7.4 公里。26 处锚地只表示选定的沿岸交通节点，不代表深水港或吞吐量。4 个机场为雷克雅未克、凯夫拉维克、阿克雷里和埃伊尔斯塔济，部分与城镇同格。仅选录主要机场。
- 地势使用 AWS Terrain Tiles Terrarium 第 7 级的现代高程。格内采样中位数和极差用于分类，地名括号是资料峰高，与格内中位数含义不同。冰盖使用 Natural Earth 现代概略范围及积雪标志，未模拟历史冰缘、季节变动或绝对禁行。南部沙原、内陆荒地、丘陵和山地按区域及起伏概化。

## 年代依据及局限

[1959 年 12 月冰岛图](https://www.mapsland.com/europe/iceland/large-detailed-administrative-divisions-map-of-iceland-with-roads-and-cities-1959)是干线、聚落及河流走向的主要依据。以 [冰岛公路局建桥史](https://www.vegagerdin.is/vegagerdin/starfsemi/frettir/hringnum-lokad-50-ar-fra-opnun-hringvegar)校正东南段。1967、1968 年及 1974 年才完成的跨河连接未按可通车道路绘制。维克以东和赫本以西留有缺口。全图仅用普通公路，未添加高速公路、铁路、现代隧道、轮渡或高地季节性车辙。西峡湾等地区仅保留选定港镇，未穷举地方道路。线路由人工选点和陆地最短路径概化，图上公路与河流同格不保证历史桥位。

现代地理底图不代表 1960 年逐格实测。海岸及冰盖采用 Natural Earth 1:10m。湖泊与河流参考历史图和 GeoNames，Natural Earth 水系在冰岛覆盖不完整。坐标参考 [GeoNames](https://www.geonames.org/)（[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)，已筛选、转写和格网化）。机场史料、原图、输入数据、生成代码与 SHA-256 收录在 Iceland 1960 Meta 中，打开 00 资料索引.html 查阅。外部资料保留原作者权利，公开分发前请核查许可。

## 复算

在 TOAW4ScenarioCreator 仓库根目录使用 Python 3.12 虚拟环境，安装 requirements.txt。将 Meta 中 data 的内容放入 out/IcelandInputs，执行 python atlas.py iceland1960。输出到 out/Iceland-1960。需要联网补齐缺少的输入时添加 --fetch。外部网页和地名库会更新，哈希变化时优先恢复本版归档。地图由 regions/iceland1960 下的 places.txt、routes.txt 和 build.py 控制。坐标文件使用西经正数，Grid.csv 使用西经负数。保留原版，调整后另存新目录。
