# 我的 RSS 源

用 GitHub Actions 定时把 JSON 接口转换成 RSS，不用服务器。

## 包含的源

- `60s.xml` — 每日简报（60s API）
- `newsnow-<源>.xml` — NewsNow 热榜，共 18 个源（知乎/微博/百度/抖音/B站/头条/澎湃/财联社/华尔街见闻/金十/V2EX/GitHub/贴吧/虎扑/豆瓣/快手/IT之家/36氪）
- `alerts.xml` — Google 快讯「双流」全文版

## 部署步骤（只做一次）

1. 在 GitHub 新建一个**公开**仓库，名字随意，比如 `rss-feeds`
2. 把本文件夹里的所有文件上传到仓库（包括隐藏的 `.github` 文件夹；网页上传时注意别漏）
3. 仓库 Settings → Pages → Source 选 **GitHub Actions**（不要选 Deploy from a branch，Actions 自动提交不会触发 Pages 重新发布，源会一直不更新）
4. 仓库 Actions 页 → 如果提示启用，点启用 → 左侧 Generate RSS → Run workflow 手动跑一次
5. 等一两分钟，打开 `https://你的用户名.github.io/rss-feeds/` 能看到源列表就成功了

## 订阅地址

```
https://你的用户名.github.io/rss-feeds/60s.xml
https://你的用户名.github.io/rss-feeds/newsnow-zhihu.xml
https://你的用户名.github.io/rss-feeds/alerts.xml
```

## 说明

- 每 30 分钟自动更新一次，GitHub 高峰期可能延迟
- 改热榜源或快讯地址：编辑 `generate.py` 顶部的配置区
- 公开仓库 60 天无活动会停用定时任务，到 Actions 页点一下重新启用即可
