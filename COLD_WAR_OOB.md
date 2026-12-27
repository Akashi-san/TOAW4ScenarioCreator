# 冷战末期苏军与华约编制

## 工作顺序

1. 先定日期、国别、上级和独立算子边界。用 [ww2.dk](https://www.ww2.dk/new/newindex.htm) 核对番号与改编，按同日实装、邻年记录、同期该国编制、游戏折算的顺序取数。邻年实装用作满编代理时，仍须单列剧本现有率。
2. 逐团、逐营列出战斗、火力、侦察、防空、工兵和勤务分队。每个装备行必须有归属。团属分队并入团，师属独立营另列。专用指挥车、化学侦察车、炮兵观察车不增加战斗班。班组武器和车载导弹不再另算一次。
3. 用 src/cold_war_oob.py 的 components 选分支，按各分队数量乘单份装备并同类求和。src/north_region.py 的 unit_kit 根据本次装备库名称绑定 ITEM，把步兵和侦察组交给 infantry 规则。按满编汇总后再折现有数和计算各方补充池。原始 templates 仅供基础图标、未建分支和旧档审计。
4. 逐项对照 Components.csv 的 Count、Each、Full、Basis 与 Equipment.csv。检查 24 栏限制、实际装备库唯一性、空运标志、同回合各编队总运量、支援班满编和游戏内机动。文件核验不能证明 PO 成功投送或战斗平衡。

## 适用范围和输入

1988–1990 年为本组结构的可选区间，步兵武器、日期与番号须另有当年依据。原北德武器规则只提供 1989 年。旧档 RosterInputs 无 Profiles 列时，步兵专项审计使用旧模板，禁止新生产调用 legacy。其他时期和国家需要单独立项。苏军手册不直接决定非苏国家数量。

区域 orders.json 的 establishments 按编队名、Units 中的完整 spec、配置对象三层匹配。变更部队顺序或番号时须同时核对 spec。配置对象的 type 用下表值。空降和登陆分支按特定部队建模，其他部队使用前必须核对，不可直接当作全军通用实装。师属支援只有显式指定时采用 DIVISIONAL 表。

|国别与类型|可选分支|检查重点|
|---|---|---|
|SU MR / TR|BMP，MR 另有 BTR|三摩步营或一摩步营。TR 不设团反坦克导弹连。BTR 营另有徒步反坦克排|
|SU Para / Asslt / AirGun|BMD / foot / Nona|机械化伞兵团、徒步强击营、师炮兵分开。强击旅车载营不得套徒步营|
|PL MR|BWP / SKOT / SKOT-light|装甲载具、营属反坦克和迫击炮、团炮兵及高炮均有区别|
|PL TR|T55 / T55-DZ / T55-bn / T72|连制、无配属机械化连的连制、两种营制。是否配属以实际序列为准|
|PL Marine|TOPAS|五个登陆连，水陆坦克连及战斗支援。师属火箭炮另算|

苏军 BMP 型可另填 inventory 数组，依次为 BMP-1、BMP-2、BRM-1K 和 MT-55A 的全团记录。现有实现仅处理记录足以覆盖手册各营与侦察连且混装的情况。摩步团采用该批记录同时配套的 18 门 2S12。其他批次若迫击炮不同，应新建有来源的变体。手册标配 8 门每营。未细分车辆列为团内余量，不将其算作更多步兵连。

## 依据与限制

- [美国陆军 FM 100-2-3，1991 年 6 月版](https://irp.fas.org/doddir/army/fm100-2-3.pdf) 第 4 章的 BTR、BMP、坦克团、空降和空中突击部队表以及第 5 章 AGS-17 条目。用于回看八十年代末。摩步营按 3 个连、27 班、6 具 AGS、9 具便携防空导弹计算。履带营的 42 辆已含防空排和榴弹排。团侦察连有 1 BRM、3 BMP、4 BRDM，摩托车分队不单独增加战斗班。弹炮连取传统 4 加 4，近程导弹选 SA-13。其他换装方案需另有依据。
- [近卫第 16 坦克师](https://www.ww2.dk/new/army/td/16gvtd.htm) 与 [近卫第 76 空降师](https://www.ww2.dk/new/vdv/76gvvdd.htm) 的 1990 年 11 月 19 日装备记录用于邻年回推。[近卫第 35 旅](https://www.ww2.dk/new/vdv/35gvodshbr.htm) 的 1980、1990 年序列不同，车载营须另核。
- [波兰总参谋部学院 ASG WP 3748/83，机械化师与装甲师训练编制](https://pbio.akademia.mil.pl/wp-content/scans/usb1/PARTIA_6_I_EKSPORTOWA/03_PDF/44344.pdf) 第 II–X 节及师属部队表。优先采用各分队详表，注意扫描识别数值与汇总表有出入。训练编制无法证明每团当天实装。
- [Wiśniewski 对波兰军组织的研究](https://yadda.icm.edu.pl/baztech/element/bwmeta1.element.baztech-2ec4ab29-a4bb-4f7f-ab27-42ae16000c61/c/wisniewski_struktury_organizacyjne.pdf#page=7) 与 [波兰海军博物馆历史公报第 24 期，Mazurek](https://muzeummw.pl/wp-content/uploads/2022/05/24_2009.pdf#page=144)。用于交叉检查换装与登陆部队。BWP 按三连各十车加营部一车，战斗班只算 27。登陆团每连八辆战斗车，一辆指挥车归保障。师级总数均分须做标识。
- 模拟限制包括侦察组及工兵班折算、勤务与专用车抽象、部分型号代理。不要把 20mm 炮代理、BTR-RD 发射组、TOPAS 代理车当作型号实证。Support Squad 影响补给，不能按总员额简单除算。新闻、简报和界面文字的语言要求与本表独立。
