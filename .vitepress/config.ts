import { defineConfig } from 'vitepress'
import { withMermaid } from 'vitepress-plugin-mermaid'

// GitHub Pages 的「项目站点」部署在 https://<user>.github.io/<repo>/ 下，
// 需要把 base 设成 /<repo>/；本地开发与自定义域名保持 /。
// 优先级：VITEPRESS_BASE 环境变量 > CI 中的 GITHUB_REPOSITORY > /
const repo = process.env.GITHUB_REPOSITORY?.split('/')[1]
const base = process.env.VITEPRESS_BASE || (repo ? `/${repo}/` : '/')

const ch04Events = [
  ['2.1 技能的使用事件', '/book/ch04/2-01-skill-use'],
  ['2.2 需要使用牌事件', '/book/ch04/2-02-need-use-card'],
  ['2.3 牌的预使用事件', '/book/ch04/2-03-card-pre-use'],
  ['2.4 牌的使用事件', '/book/ch04/2-04-card-use'],
  ['2.5 需要打出牌事件', '/book/ch04/2-05-need-play-card'],
  ['2.6 预打出事件', '/book/ch04/2-06-pre-play'],
  ['2.7 打出事件', '/book/ch04/2-07-play'],
  ['2.8 拼点事件', '/book/ch04/2-08-pindian'],
  ['2.9 移动事件', '/book/ch04/2-09-move'],
  ['2.10 牌状态改变事件', '/book/ch04/2-10-card-state'],
  ['2.11 判定事件', '/book/ch04/2-11-judge'],
  ['2.12 伤害事件', '/book/ch04/2-12-damage'],
  ['2.13 失去体力事件', '/book/ch04/2-13-lose-hp'],
  ['2.14 扣减体力事件', '/book/ch04/2-14-deduct-hp'],
  ['2.15 回复体力事件', '/book/ch04/2-15-recover-hp'],
  ['2.16 减体力上限事件', '/book/ch04/2-16-minus-maxhp'],
  ['2.17 加体力上限事件', '/book/ch04/2-17-plus-maxhp'],
  ['2.18 濒死事件', '/book/ch04/2-18-dying'],
  ['2.19 死亡事件', '/book/ch04/2-19-death'],
].map(([text, link]) => ({ text, link }))

export default withMermaid(defineConfig({
  srcDir: 'docs',
  base,
  title: '三国杀官方规则集',
  description: '《三国杀游戏机制的创建与研究》· 凌天翼 著 · Markdown 版',
  lang: 'zh-CN',
  cleanUrls: false,
  // 书中的示意图（流程图、关系图）用 Mermaid 重绘，配色取书页的赭红/墨色
  mermaid: {
    theme: 'base',
    themeVariables: {
      fontFamily: '"Noto Serif SC", "Songti SC", "SimSun", serif',
      fontSize: '15px',
      primaryColor: '#f3e7cf',
      primaryBorderColor: '#8c4a3c',
      primaryTextColor: '#3a2b26',
      lineColor: '#8c4a3c',
      secondaryColor: '#e8dcc4',
      tertiaryColor: '#faf5ea',
      clusterBkg: '#f7efe0',
      clusterBorder: '#c9ab84',
    },
    flowchart: {
      htmlLabels: true,
      // 节点内长句按此宽度折行；配合页面正文宽度，避免整图被缩得过小
      wrappingWidth: 240,
      nodeSpacing: 22,
      rankSpacing: 30,
      padding: 8,
      // 阶段子图的标题与首个节点之间留出空隙，避免压字
      subGraphTitleMargin: { top: 6, bottom: 14 },
    },
  },
  themeConfig: {
    outline: { level: [2, 3], label: '本页目录' },
    nav: [
      { text: '首页', link: '/' },
      { text: '全书目录', link: '/book/' },
    ],
    sidebar: [
      {
        text: '卷首',
        items: [
          { text: '关于本书', link: '/book/' },
          { text: '代序（谜之灭）', link: '/book/preface-mizhimie' },
          { text: '代序（饶丰）', link: '/book/preface-raofeng' },
          { text: '前言', link: '/book/foreword' },
          { text: '本书图例', link: '/book/legend' },
        ],
      },
      {
        text: '第一章 游戏资料',
        collapsed: false,
        items: [
          { text: '本章提要', link: '/book/ch01/' },
          { text: '1.游戏配件', link: '/book/ch01/1-game-components' },
          { text: '2.游戏牌统计', link: '/book/ch01/2-card-statistics' },
          { text: '3.武将牌列表', link: '/book/ch01/3-general-list' },
        ],
      },
      {
        text: '第二章 游戏规则',
        collapsed: false,
        items: [
          { text: '本章提要', link: '/book/ch02/' },
          { text: '1.结算的原则', link: '/book/ch02/1-settlement-principles' },
          { text: '2.技能的要素', link: '/book/ch02/2-skill-elements' },
          { text: '专题一：锁定技', link: '/book/ch02/topic-lock-skill' },
          { text: '专题二：技能与效果的分类', link: '/book/ch02/topic-skill-effects' },
        ],
      },
      {
        text: '第三章 游戏用语',
        collapsed: false,
        items: [
          { text: '本章提要', link: '/book/ch03/' },
          { text: '1.与牌相关的用语', link: '/book/ch03/1-card-terms' },
          { text: '2.与牌面信息相关的用语', link: '/book/ch03/2-card-face-info-terms' },
          { text: '3.与区域相关的用语', link: '/book/ch03/3-zone-terms' },
          { text: '4.与数值相关的用语', link: '/book/ch03/4-value-terms' },
          { text: '5.与牌面描述相关的用语', link: '/book/ch03/5-card-text-terms' },
          { text: '6.与游戏流程相关的用语', link: '/book/ch03/6-game-flow-terms' },
          { text: '7.与事件结算相关的用语', link: '/book/ch03/7-event-settlement-terms' },
          { text: '8.与操作游戏牌相关的用语', link: '/book/ch03/8-card-operation-terms' },
          { text: '9.与操作武将牌相关的用语', link: '/book/ch03/9-general-card-operation-terms' },
        ],
      },
      {
        text: '第四章 游戏流程',
        collapsed: false,
        items: [
          { text: '本章提要', link: '/book/ch04/' },
          { text: '1.各模式的游戏流程', link: '/book/ch04/1-game-flow-modes' },
          {
            text: '2.各类事件的结算流程',
            collapsed: true,
            items: ch04Events,
          },
        ],
      },
      {
        text: '第五章 游戏卡牌',
        collapsed: false,
        items: [
          { text: '本章提要', link: '/book/ch05/' },
          { text: '1.身份牌', link: '/book/ch05/1-identity-cards' },
          { text: '2.体力牌', link: '/book/ch05/2-hp-cards' },
          {
            text: '3.游戏牌',
            collapsed: false,
            items: [
              { text: '基本牌', link: '/book/ch05/3-basic-cards' },
              { text: '锦囊牌', link: '/book/ch05/3-trick-cards' },
              { text: '武器', link: '/book/ch05/3-weapons' },
              { text: '防具', link: '/book/ch05/3-armors' },
              { text: '坐骑与宝物', link: '/book/ch05/3-mounts-and-treasures' },
              { text: '标志牌', link: '/book/ch05/3-marker-cards' },
            ],
          },
          {
            text: '4.武将牌',
            collapsed: false,
            items: [
              { text: '魏势力武将', link: '/book/ch05/4-heroes-wei' },
              { text: '蜀势力武将', link: '/book/ch05/4-heroes-shu' },
              { text: '吴势力武将', link: '/book/ch05/4-heroes-wu' },
              { text: '群势力武将', link: '/book/ch05/4-heroes-qun' },
              { text: '神武将', link: '/book/ch05/4-heroes-god' },
              { text: '西势力武将', link: '/book/ch05/4-heroes-west' },
            ],
          },
        ],
      },
      {
        text: '卷尾',
        items: [{ text: '后记', link: '/book/epilogue' }],
      },
    ],
    socialLinks: [],
    docFooter: { prev: '上一页', next: '下一页' },
    returnToTopLabel: '回到顶部',
    sidebarMenuLabel: '目录',
    darkModeSwitchLabel: '主题',
    outlineLabel: '本页目录',
  },
}))
