# hello-world

我的 Git 练习仓库。目前里面放着一个练手用的网站：**开平碉楼宣传单页**。

## 开平碉楼宣传网站

清新风格的开平碉楼与村落（世界文化遗产）宣传单页，包含景区介绍、图库和在线预约表单。

### 运行

需要 Node.js 18+，无需安装任何依赖：

```bash
node server.js
```

打开 http://localhost:3000 即可访问（端口可用环境变量 `PORT` 修改）。

### 预约数据

- 预约提交后保存在 `data/bookings.json`（已加入 `.gitignore`，不会被提交）。
- 查看全部预约：用 `ADMIN_TOKEN=自定义口令 node server.js` 启动，然后访问 `/api/bookings?token=自定义口令`。
- 若直接双击打开 `index.html` 或部署到纯静态托管（如 GitHub Pages），表单会回退为保存在访客浏览器本地，工作人员收不到数据。

> 这是演示级实现：数据以明文 JSON 存储，没有防重复提交和频率限制。若要真正对外收集姓名、手机号等个人信息，需要另行考虑存储安全与隐私合规。

### 目录

```
index.html        页面
css/style.css     样式
js/main.js        交互、表单校验与提交
server.js         静态服务 + 预约接口
images/           图片（来源与授权见 images/CREDITS.md）
```

### 发布前请核对

- 页面上的历史与数字（碉楼数量等）请对照官方资料核实。
- 票价、开放时间未写在页面上，请以景区官方公告为准后再补充。
- 图片均来自 Wikimedia Commons（CC BY / CC BY-SA），使用时需保留署名，见 `images/CREDITS.md`。
