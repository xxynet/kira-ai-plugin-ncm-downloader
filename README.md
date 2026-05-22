# NCM Downloader 插件

网易云音乐歌曲搜索和下载插件，支持搜索歌曲并通过ID下载发送给用户。

## 功能

1. **搜索歌曲**：通过关键词搜索网易云音乐歌曲
2. **下载歌曲**：通过歌曲ID下载歌曲文件并发送给用户
3. **NCM格式支持**：自动检测并解密NCM格式音频文件
4. **VIP歌曲支持**：支持配置Cookie或启用第三方API下载VIP歌曲

## 配置

在 `data/config/plugins/ncm_downloader.json` 中配置插件：

```json
{
  "cookie": "",
  "use_vkey_api": false
}
```

### 配置项说明

- **cookie**: 网易云音乐账号的Cookie，用于下载VIP歌曲（可选）
- **use_vkey_api**: 下载失败时是否使用第三方API解析（落月API），默认为false

## 如何获取Cookie

1. 登录网易云音乐网页版
2. 打开浏览器开发者工具（F12）
3. 切换到 Network 标签
4. 刷新页面，找到任意请求
5. 在请求头中找到 `Cookie` 字段
6. 复制完整的 Cookie 值到配置文件中

## 使用方法

### 搜索歌曲

在聊天中发送类似以下内容：

```
帮我搜索"稻香"
```

Bot会使用 `search_ncm_song` 工具搜索歌曲并返回结果。

### 下载歌曲

从搜索结果中获取歌曲ID，然后发送：

```
帮我下载歌曲ID 186016 的歌曲
```

Bot会使用 `download_ncm_song` 工具下载歌曲并发送文件给你。

## 注意事项

1. 请遵守网易云音乐的使用条款，仅用于个人学习和研究
2. 下载的歌曲会临时保存在 `data/temp/ncm_downloader/` 目录
3. VIP歌曲需要配置Cookie或启用VKey API才能下载
4. 第三方API（VKey API）可能不稳定，请谨慎使用

## 技术细节

- 插件基于 [NCM-Downloader](https://github.com/xxynet/NCM-Downloader) 项目开发
- 使用网易云音乐官方API和第三方API
- 支持NCM格式解密（基于 `ncmdump`）
- 集成到KiraAI插件系统，支持LLM工具调用

## 故障排除

### 下载失败

1. 检查Cookie是否正确配置
2. 尝试启用 `use_vkey_api` 选项
3. 确认歌曲ID是否正确

### NCM格式解密失败

1. 确保安装了 `pycryptodome` 库
2. 检查日志获取详细错误信息

## 许可证

本插件仅供学习和研究使用，请勿用于商业用途。