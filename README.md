# 开平碉楼宣传网站

清新风格的开平碉楼与村落（世界文化遗产）宣传单页网站，包含景区介绍、图库和在线预约表单。

## 运行

需要 Node.js 18+，无需安装任何依赖：

```bash
node server.js
```

打开 http://localhost:3000 即可访问。

- 预约提交后保存在 `data/bookings.json`（已加入 .gitignore）。
- 查看全部预约：`ADMIN_TOKEN=自定义口令 node server.js`，然后访问 `/api/bookings?token=自定义口令`。
- 若直接双击打开 `index.html` 或部署到纯静态托管（如 GitHub Pages），表单会自动回退为保存到浏览器本地，页面上可看到“我的预约记录”，但工作人员收不到数据。

## 目录

```
index.html        页面
css/style.css     样式
js/main.js        交互、表单校验与提交
server.js         静态服务 + 预约接口
images/           图片（来源与授权见 images/CREDITS.md）
```

## 注意

票价、开放时间等未写死在页面上，请以景区官方公告为准后再补充。
