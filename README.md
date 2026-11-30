# 媒体资源仓库（酒馆角色卡共用）

这个仓库只放**图片/音频等二进制物料**，不放代码、不放卡文件。多张卡共用一个仓库，靠一级目录分类。

线上仓库：<https://github.com/Zhao0813/qx-art>。卡里锁定 tag `art-2026-12`，换图时打新 tag，老卡不受影响。

## 目录

~~~
media-repo/
├── README.md              你正在看的这份
├── cards.json             所有卡的索引（脚本自动维护）
├── <卡slug>/              一张卡一个目录
│   ├── manifest.json      该卡的图录，会被内联进卡
│   ├── portrait/          立绘
│   └── face/              头像
└── tools/
    ├── build-media.py     母版 PNG -> WebP + manifest
    └── serve.py           本地验证服务（只在测试时开）
~~~

**卡目录名用 ASCII slug**，不用中文。原因：图和图录的 URL 会写死进卡里，一旦带中文就要依赖各 CDN 对 UTF-8 路径的编码处理；改 slug 就得重打包整张卡。中文卡名记录在 `cards.json` 和 `manifest.json` 里，搜索、阅读不受影响。

现有映射：

| 卡 | slug |
| --- | --- |
| 群星之下 | qunxing-zhixia |

## 文件命名

~~~
portrait/emp-01_v8.webp     立绘  768x1152
face/emp-01_v8.webp         头像  256x256
~~~

- ID 是角色在卡里的稳定 ID（emp-01、npc-0101…），和世界书/变量表里的键一致。
- 版本号必须写在文件名里。改图就出 v9，**不覆盖 v8**。覆盖会让已发出去的卡读到缓存里的旧图，还会让 jsDelivr 的缓存出现新旧不一致。
- 不加势力、不加中文名——那些进 manifest。

## 加一张新卡

1. 在卡项目里把母版放进 `素材/立绘/<势力>/*.png` 和 `素材/头像/<势力>/*.png`，文件名按 `<id>_<中文名>_立绘_v<版本>.png`。
2. 跑：

~~~
python tools/build-media.py --card <slug> --title "<中文卡名>" --src "<卡项目>素材"
~~~

3. 提交并推送。
4. 卡内图录由脚本生成的 `manifest.json` 提供，构建器会把它内联进卡。

## 加一个角色到现有卡

把图按命名规则丢进 `素材/` 对应目录，重跑同一条命令。脚本是增量的：已存在且体积一致的 webp 不重转。

## 访问方式

仓库是 jsDelivr 的源。卡里按下面顺序取图，任何一个失败自动换下一个：

1. `https://<子域>.jsdelivr.net/gh/Zhao0813/qx-art@<版本>/<slug>/<相对路径>`（4 个子域轮换）
2. `https://gh-proxy.com/https://raw.githubusercontent.com/Zhao0813/qx-art/<版本>/<slug>/<相对路径>`
3. `https://raw.githubusercontent.com/Zhao0813/qx-art/<版本>/<slug>/<相对路径>`（兜底，吃匿名限流）

`<版本>` 用 tag 或 commit，**不要用 main**：main 是移动的，换图或新增角色会让老卡读到不一致的内容。

## 本机测试

没有推送到 GitHub 之前，用本地服务模拟 CDN：

~~~
python tools/serve.py --port 8791
~~~

它会以 `Access-Control-Allow-Origin: *` 提供整个仓库目录，卡里把第一个源指向 `http://127.0.0.1:8791/<slug>/` 就能跑通完整链路。
