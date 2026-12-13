# 三国杀规则集

一个 VitePress 站点，装两套规则集：

| 卷 | 目录 | 内容 |
| --- | --- | --- |
| 官方规则集 | `docs/book/` | 凌天翼《三国杀游戏机制的创建与研究》（2018 年 12 月第二版）。原书 PDF 逐页 OCR 后人工校订；第五章第 3、4 节改由 v3.0.2 数据生成。 |
| 无名杀规则集 | `docs/noname/` | 从《无名杀》实现出发、按业务语义重写的规则：模型、回合、移动、使用与响应、判定、伤害与生死、技能、身份场、三类牌，另附源码对照与官方差异。 |

两卷的关系写在站点首页（`docs/index.md`）：官方卷是规范来源（术语、结算原则、牌面原文），无名杀卷是落地口径（时点、顺序、边界情形）；两卷不一致处一律以无名杀卷为准，逐条记在 `docs/noname/appendix-c-official-differences.md`。

## 目录结构

```
sgsrules/
├── docs/                     # VitePress 的 srcDir
│   ├── index.md              # 站点首页：两卷的入口与关系
│   ├── book/                 # 官方规则集（章节结构照原书）
│   │   ├── index.md          #   关于本书：目录、体例、出版信息
│   │   ├── ch01/ … ch05/     #   五章正文
│   │   └── preface-*.md …
│   ├── noname/               # 无名杀规则集
│   │   ├── index.md          #   覆盖范围、建模方式、读法
│   │   ├── 01-model.md … 08-skill.md        # 规则通则
│   │   ├── 09-identity.md … 12-equip-cards.md  # 身份场与三类牌
│   │   └── appendix-a/b/c-*.md              # 源码对照、方法、官方差异
│   └── public/figs/          # 原书裁图（仅官方卷使用）
├── .vitepress/
│   ├── config.ts             # 站点配置：base、两卷侧边栏、搜索、Mermaid 主题
│   └── theme/                # 自定义主题与 Vue 组件
├── data/                     # 官方卷第五章第 3、4 节的 JSON 数据源
├── tools/                    # OCR、裁图、数据提取与生成脚本（Python）
├── .github/workflows/        # GitHub Pages 构建与部署
└── _work/                    # 本地中间产物（已 gitignore）
```

## 本地开发

```bash
pnpm install
pnpm docs:dev       # 开发服务器，默认 http://localhost:5173
pnpm docs:build     # 静态构建到 .vitepress/dist
pnpm docs:preview   # 预览构建结果
```

`base` 由环境变量 `VITEPRESS_BASE` 决定；未设置时从 CI 的 `GITHUB_REPOSITORY` 推导为 `/<repo>/`，本地则为 `/`。推送到 `master` 触发 `.github/workflows/deploy.yml` 发布到 GitHub Pages。

## 新增一套规则集

两卷共用 `srcDir: 'docs'`，按目录分卷；侧边栏是「路径前缀 → 条目表」的映射，VitePress 取匹配最长的一组。所以加第三套只需三步：

1. 正文放进 `docs/<name>/`，页内互链用相对路径；
2. 在 `.vitepress/config.ts` 里加一份 `<name>Sidebar`，并挂到 `themeConfig.sidebar['/<name>/']`；
3. 在 `themeConfig.nav` 和首页 `docs/index.md` 各加一个入口。

## 内容维护

- **官方卷**：正文改动需对照原书，不要顺手「修正」原文措辞；第五章第 3、4 节由 `tools/gen_ch05_data.py` 从 `data/sgs_cards.json`、`data/sgs_heroes.json` 生成，数据口径见 `data/README.md`。
- **无名杀卷**：手工整理，版本锚点为 noname commit `7aa5e00`（2026-12-10）。正文不写函数名、字段名与行号，流程用步骤或伪代码；源码只出现在附录 A。新增条目时保持既有标记：`【矛盾】`、`【空白】`、`【耦合】`、`【术语】`，冲突说明就地写在对应章节。
