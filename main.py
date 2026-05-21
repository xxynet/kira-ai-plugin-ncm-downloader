"""
NCM Downloader Plugin for KiraAI
网易云音乐歌曲搜索和下载插件
"""
import os
import re
import requests

from core.plugin import BasePlugin, logger, register
from core.chat.message_elements import File, Text
from core.chat.message_utils import MessageChain
from core.utils.path_utils import get_data_path
from core.agent.tool import ToolResult

from .api import NCMApi, VKeyApi, XcvtsApi
from .utils import NCMDumper


class NCMDownloaderPlugin(BasePlugin):
    """NCM Downloader 插件主类"""

    def __init__(self, ctx, cfg: dict):
        super().__init__(ctx, cfg)
        self.cookie: str = cfg.get("cookie", "")
        self.use_vkey_api: bool = cfg.get("section_vkey_api", {}).get("use_vkey_api", False)
        self.use_xcvts_api: bool = cfg.get("section_xcvts_api", {}).get("use_xcvts_api", False)
        self.xcvts_quality: str = cfg.get("section_xcvts_api", {}).get("xcvts_quality", "320kmp3")
        self.ncm_api = NCMApi(self.cookie)
        self.vkey_api = VKeyApi()
        self.xcvts_api = XcvtsApi(self.xcvts_quality)
        self.ncm_dumper = NCMDumper()
        self.temp_dir = os.path.join(str(get_data_path()), "temp", "ncm_downloader")
        os.makedirs(self.temp_dir, exist_ok=True)

    async def initialize(self):
        """插件初始化"""
        logger.info("NCM Downloader 插件已加载")
        if self.cookie:
            logger.info("Cookie 已配置，可以下载VIP歌曲")
        else:
            logger.info("未配置Cookie，只能下载免费歌曲")
        if self.use_vkey_api:
            logger.info("落月API已启用")
        if self.use_xcvts_api:
            logger.info(f"小尘API(波点音乐)已启用，音质: {self.xcvts_quality}")

    async def terminate(self):
        """插件卸载"""
        logger.info("NCM Downloader 插件已卸载")

    def _safe_filename(self, name: str) -> str:
        """生成安全的文件名"""
        illegal_chars = r'[\\/*?:"<>|\x00-\x1f]'
        return re.sub(illegal_chars, "_", name)

    def _generate_filename(self, song_name: str, artists: str) -> str:
        """生成文件名"""
        return f"{song_name} - {artists}.mp3"

    @register.tool(
        name="search_ncm_song",
        description="搜索网易云音乐歌曲，返回搜索结果列表",
        params={
            "type": "object",
            "properties": {
                "keyword": {
                    "type": "string",
                    "description": "搜索关键词，如歌曲名、歌手名"
                },
                "limit": {
                    "type": "number",
                    "description": "返回结果数量限制，默认10",
                    "default": 10
                }
            },
            "required": ["keyword"]
        }
    )
    async def search_song(self, _, keyword: str, limit: int = 10) -> str:
        """搜索歌曲"""
        result = self.ncm_api.search_songs(keyword, limit)

        if result["status"] != "success":
            return f"搜索失败: {result.get('message', '未知错误')}"

        songs = result["songs"]
        if not songs:
            return f"未找到与 '{keyword}' 相关的歌曲"

        response = f"找到 {len(songs)} 首相关歌曲:\n\n"
        for song in songs:
            response += f"{song['index']}. {song['name']} - {song['artists']}\n"
            response += f"   专辑: {song['album']}\n"
            response += f"   ID: {song['id']}\n\n"

        return response

    @register.tool(
        name="download_ncm_song",
        description="通过网易云音乐歌曲ID下载歌曲",
        params={
            "type": "object",
            "properties": {
                "song_id": {
                    "type": "number",
                    "description": "网易云音乐歌曲ID"
                }
            },
            "required": ["song_id"]
        }
    )
    async def download_song(self, _, song_id: int) -> ToolResult:
        """下载歌曲"""
        # 获取歌曲信息
        song_info = self.ncm_api.get_song_info(song_id)
        if song_info["status"] != "success":
            return ToolResult(text=f"获取歌曲信息失败: {song_info.get('message', '未知错误')}")

        song_name = song_info["name"]
        artists = ", ".join(song_info["artists"])

        # 尝试下载歌曲
        success, audio_data = self.ncm_api.download_song(song_id)

        if not success:
            # 如果下载失败且启用了VKey API
            if self.use_vkey_api:
                logger.info(f"使用VKey API尝试下载歌曲: {song_name}")
                vkey_result = self.vkey_api.get_song_info(song_id)
                if vkey_result and vkey_result.get("url"):
                    try:
                        audio_response = requests.get(vkey_result["url"], timeout=30)
                        if audio_response.ok:
                            audio_data = audio_response.content
                            success = True
                    except Exception as e:
                        logger.error(f"VKey API下载失败: {e}")

            # 如果VKey API失败且启用了小尘API
            if not success and self.use_xcvts_api:
                keyword = f"{song_name} - {artists}"
                logger.info(f"使用小尘API尝试下载歌曲: {keyword}")
                xcvts_success, xcvts_data, xcvts_song = self.xcvts_api.get_mp3_data(keyword)
                if xcvts_success and xcvts_data:
                    audio_data = xcvts_data
                    success = True
                    # 使用小尘API返回的歌曲信息更新文件名
                    if xcvts_song:
                        song_name = xcvts_song.get('name', song_name)
                        artists = xcvts_song.get('artist', artists)

            if not success:
                return ToolResult(text=f"下载失败: 歌曲 '{song_name}' 可能是VIP歌曲，请配置Cookie或启用第三方API")

        # 检查是否为NCM格式
        if audio_data and self.ncm_dumper.is_ncm_format(audio_data):
            logger.info(f"检测到NCM格式，正在解密: {song_name}")
            decrypted_data = self.ncm_dumper.decrypt_ncm(audio_data)
            if decrypted_data:
                audio_data = decrypted_data
            else:
                return ToolResult(text=f"解密失败: 歌曲 '{song_name}' 的NCM格式解密失败")

        if not audio_data:
            return ToolResult(text=f"下载失败: 歌曲 '{song_name}' 无法获取音频数据")

        # 保存文件
        filename = self._generate_filename(song_name, artists)
        safe_filename = self._safe_filename(filename)
        file_path = os.path.join(self.temp_dir, safe_filename)

        try:
            with open(file_path, "wb") as f:
                f.write(audio_data)
            logger.info(f"歌曲已保存: {file_path}")

            # 创建 File 对象并返回 ToolResult
            file_obj = File(file=file_path, name=filename)
            return ToolResult(
                text=f"已为您下载歌曲: {song_name} - {artists}",
                attachments=[file_obj]
            )
        except Exception as e:
            logger.error(f"保存文件时出错: {e}")
            return ToolResult(text=f"保存文件失败: {str(e)}")
