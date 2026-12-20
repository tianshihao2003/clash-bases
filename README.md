# 天涯阵型库

部落冲突（Clash of Clans）阵型展示网站，收录网络搜集和玩家提供的阵型，侵权联删。

## 技术栈

- **框架**: [Astro](https://astro.build) 5.x（静态输出）
- **样式**: [Tailwind CSS](https://tailwindcss.com) 3.x
- **数据**: Astro Content Collections（本地 Markdown 文件）
- **语言**: TypeScript

## 功能

- 阵型卡片展示（缩略图 + 大本营等级 + 用途标签）
- 按大本营等级（3-19）筛选
- 按用途（部落战/护资源/护杯/艺术阵）筛选
- 阵型名称搜索
- 精选阵型轮播（自动播放 + 无缝循环 + 滑动/滚轮/圆点切换；动态选取最新高本护杯阵型，构建时自动更新）
- 流动公告栏
- 深色/浅色主题切换
- 响应式设计（桌面/平板/手机）

## 快速开始

### 前置要求

- Node.js >= 22.12.0
- npm

### 安装

```bash
npm install
```

### 本地开发

```bash
npm run dev
```

访问 http://localhost:4321

### 构建

```bash
npm run build
```

构建产物输出到 `dist/` 目录。

## 添加阵型

### 方式一：手动创建

在 `src/content/bases/` 下创建 `.md` 文件：

```markdown
---
thLevel: 18
usage: war
image: https://example.com/image.png
createdAt: '2026-06-16'
copyLink: 'https://link.clashofclans.com/...'
---

阵型说明（可选，支持 Markdown）
```

### 方式二：批量脚本

```bash
node scripts/bases.mjs
```

按提示依次填写：大本营等级、用途、复制链接、图片URL。

### 字段说明

| 字段 | 必填 | 说明 |
|------|------|------|
| name | 否 | 阵型名称，留空则不显示 |
| thLevel | 是 | 大本营等级 1-19 |
| usage | 是 | war / farm / trophy / art |
| image | 是 | 图片 URL（支持外链） |
| isFeatured | 否 | 已弃用：首页精选改为构建时动态选取最新高本护杯阵型 |
| createdAt | 是 | 创建日期，格式 YYYY-MM-DD |
| copyLink | 否 | 游戏内阵型复制链接 |

### 用途说明

| 值 | 中文 |
|----|------|
| war | 部落战 |
| farm | 护资源 |
| trophy | 护杯 |
| art | 艺术阵 |

## 每周自动同步（单源 + 滚动淘汰）

唯一下载源：[clashofclans-layouts.com](https://clashofclans-layouts.com/zh/)（TH3-19 全覆盖、近日更、干净渲染图）。

已配置定时任务（每周日 10:23，云端执行）：检查源站 sitemap 更新 → 增量抓取每本最新 72 个（`scripts/scrape-layouts.py`，已有数据自动跳过，**createdAt 直接取源站 sitemap 真实 lastmod**）→ 真实日期同步（`scripts/fix-dates.py`，不再自定义日期）→ 缩略图（`scripts/make-thumbs.py`）→ **滚动淘汰（`scripts/prune-bases.py --keep 72`：每本恒定 72 个，进 N 新删 N 旧，全库 1224 个）** → 构建 → 提交推送。首页精选轮播随构建自动换成最新高本护杯阵型。

手动同步：

```bash
python3 scripts/scrape-layouts.py --per-th 72 --min-th 3 --max-th 19
python3 scripts/fix-dates.py
python3 scripts/make-thumbs.py
python3 scripts/prune-bases.py --keep 72
npm run build
```

## 部署

### 腾讯 EdgeOne Pages（当前使用，域名 coc.tsh520.cn）

1. 推送代码到 GitHub
2. EdgeOne Pages 导入仓库，开启自动部署
3. 框架预设 Astro，构建命令 `npm run build`，输出目录 `dist`，Node 版本 22

### Vercel / Netlify（备选）

1. 推送代码到 GitHub
2. 导入项目，构建命令 `npm run build`，发布目录 `dist`

## 许可证

个人项目，仅供学习交流。所有阵型均为网络搜集和玩家提供，侵权联删。

Clash of Clans © Supercell Oy
