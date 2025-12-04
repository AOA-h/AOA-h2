# DaiP - 实时聊天应用

## 项目介绍
"DaiP"是一个基于Flask和Socket.IO开发的实时聊天应用，支持多人在线聊天、电影链接分享播放、AI助手交互等功能。

## 功能特性

- 🔄 **实时聊天**：基于Socket.IO实现的即时消息传递
- 🎬 **电影分享**：支持通过`@电影 URL`指令分享并播放网络视频
- 💬 **AI助手**：通过`@郝罗`指令与AI助手进行交互
- 😊 **表情支持**：内置常用表情快速插入功能
- 👥 **在线用户显示**：实时显示当前在线用户列表
- 📱 **响应式设计**：适配不同屏幕尺寸的设备

## 技术栈

- **后端**：Python 3.11+, Flask 3.1.2, Flask-SocketIO
- **前端**：HTML5, CSS3, JavaScript
- **实时通信**：Socket.IO
- **视频播放**：iframe嵌入+第三方解析服务

## 安装与运行

### 前提条件

- Python 3.11 或更高版本
- pip 包管理器

### 安装步骤

1. **克隆项目**（如果需要）
   ```bash
   git clone <项目仓库地址>
   cd d:\用户2.0\traeha
   ```

2. **创建虚拟环境**（推荐）
   ```bash
   # Windows
   python -m venv venv
   # 激活虚拟环境
   venv\Scripts\activate
   ```

3. **安装依赖**
   ```bash
   pip install -r requirements.txt
   ```

4. **启动应用**
   ```bash
   python app.py
   ```

5. **访问应用**
   打开浏览器，访问 http://localhost:5000

## 开发指南

### 项目结构

```
d:\用户2.0\traeha/
├── app.py              # Flask应用主入口
├── config.json         # 配置文件
├── requirements.txt    # 项目依赖
├── static/             # 静态资源目录
│   ├── css/            # CSS样式文件
│   │   └── style.css   # 主样式文件
│   └── js/             # JavaScript文件
├── templates/          # HTML模板
│   ├── chat.html       # 聊天页面
│   └── login.html      # 登录页面
└── venv/               # 虚拟环境（不提交到版本控制）
```

### 添加新功能

1. **修改后端**：在 `app.py` 中添加新的路由或Socket.IO事件处理函数
2. **修改前端**：在 `templates/chat.html` 中添加对应的UI元素和JavaScript代码
3. **添加样式**：在 `static/css/style.css` 中添加新的CSS样式

### 特殊指令开发

目前支持的特殊指令：

#### 1. @电影指令

格式：`@电影 视频URL`

实现原理：
- 后端接收指令后，使用第三方解析服务（jx.m3u8.tv）处理URL
- 返回嵌入iframe的响应，在前端居中显示视频播放器

#### 2. @郝罗指令

格式：`@郝罗 查询内容`

实现原理：
- 后端识别指令和查询内容
- 特殊处理自我介绍类请求（包含"介绍"和"自己"/"你"的查询）
- 其他查询返回通用响应

## 配置说明

### config.json

配置文件支持自定义服务器列表，格式如下：

```json
{
  "servers": [
    {
      "name": "服务器名称",
      "url": "服务器URL"
    }
  ]
}
```

## 部署指南

### 生产环境部署

1. **安装gunicorn和eventlet**
   ```bash
   pip install gunicorn eventlet
   ```

2. **使用gunicorn启动**
   ```bash
   gunicorn -k eventlet -w 1 app:app
   ```

3. **配合Nginx反向代理**（推荐）
   
   Nginx配置示例：
   ```nginx
   server {
       listen 80;
       server_name your-domain.com;
       
       location / {
           proxy_pass http://127.0.0.1:8000;
           proxy_http_version 1.1;
           proxy_set_header Upgrade $http_upgrade;
           proxy_set_header Connection 'upgrade';
           proxy_set_header Host $host;
           proxy_cache_bypass $http_upgrade;
       }
   }
   ```

## 常见问题

### Socket.IO连接错误

如果遇到 `Transport not open` 错误，检查：
1. 确保没有设置错误的async_mode参数
2. 确认Flask-SocketIO版本兼容
3. 尝试使用默认的异步模式（不指定async_mode）

### 视频播放问题

- 确保分享的视频URL是公开可访问的
- 部分网站可能限制嵌入，尝试使用其他源

## 许可证

[MIT](https://opensource.org/licenses/MIT)

## 作者

DaiP团队