"""
NCM Downloader Plugin APIs
网易云音乐下载器 API 接口
"""
from typing import Optional, Dict, Any
import requests
import jsonpath

from core.plugin import logger


class NCMApi:
    """网易云音乐 API"""

    def __init__(self, cookie: str = ""):
        self.cookie = cookie
        self.headers = {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/114.0.0.0 Safari/537.36 Edg/114.0.1823.67',
            'Cookie': self.cookie,
            'Origin': 'https://music.163.com/',
            'Referer': 'https://music.163.com/'
        }

    def search_songs(self, keyword: str, limit: int = 10) -> Dict[str, Any]:
        """搜索歌曲"""
        api_url = f"https://163api.qijieya.cn/search?keywords={keyword}"
        try:
            resp = requests.get(api_url, timeout=10).json()
            songs = jsonpath.jsonpath(resp, "$.result.songs")
            if not songs:
                return {"status": "error", "message": "未找到相关歌曲"}

            songs = songs[0] if songs else []
            result = []
            for i, song in enumerate(songs[:limit]):
                song_name = jsonpath.jsonpath(song, "$.name")
                song_artists = jsonpath.jsonpath(song, "$.artists[*].name")
                song_id = jsonpath.jsonpath(song, "$.id")
                album_name = jsonpath.jsonpath(song, "$.album.name")

                if song_name and song_id:
                    result.append({
                        "index": i + 1,
                        "id": song_id[0],
                        "name": song_name[0],
                        "artists": ", ".join(song_artists) if song_artists else "未知艺术家",
                        "album": album_name[0] if album_name else "未知专辑"
                    })

            return {"status": "success", "songs": result}
        except Exception as e:
            logger.error(f"搜索歌曲时出错: {e}")
            return {"status": "error", "message": str(e)}

    def get_song_info(self, song_id: int) -> Dict[str, Any]:
        """获取歌曲详细信息"""
        song_api_url = f"http://music.163.com/api/song/detail/?ids=[{song_id}]"
        try:
            resp = requests.get(song_api_url, headers=self.headers, timeout=10)
            if resp.ok:
                resp_json = resp.json()
                song_info = {
                    'status': 'success',
                    'name': jsonpath.jsonpath(resp_json, "$.songs[0].name")[0],
                    'artists': jsonpath.jsonpath(resp_json, "$.songs[0].artists[*].name"),
                    'album_name': jsonpath.jsonpath(resp_json, "$.songs[0].album.name")[0],
                    'picUrl': jsonpath.jsonpath(resp_json, "$.songs[0].album.picUrl")[0],
                }
                return song_info
            return {'status': str(resp.status_code), 'message': '获取歌曲信息失败'}
        except Exception as e:
            logger.error(f"获取歌曲信息时出错: {e}")
            return {'status': 'error', 'message': str(e)}

    def download_song(self, song_id: int) -> tuple[bool, Optional[bytes]]:
        """下载歌曲音频数据"""
        audio_data = requests.get(f'https://music.163.com/song/media/outer/url?id={song_id}', headers=self.headers, timeout=30)
        content_type = audio_data.headers.get('Content-Type', '')
        if "text/html" not in content_type:
            return True, audio_data.content
        return False, None


class VKeyApi:
    """第三方API（落月API）用于下载VIP歌曲"""

    def __init__(self):
        self.desc = "落月API"

    def get_song_info(self, song_id: int, quality: int = 4) -> Optional[Dict[str, Any]]:
        """
        可选值	音质
        1	标准（64k）
        2	标准（128k）
        3	HQ极高（192k）
        4	HQ极高（320k）
        5	SQ无损
        6	高解析度无损（Hi-Res）
        7	高清臻音（Spatial Audio）
        8	沉浸环绕声（Surround Audio）
        9	超清母带（Master）
        """
        api_url = f"https://api.vkeys.cn/v2/music/netease?id={song_id}&quality={quality}"
        try:
            response = requests.get(api_url, timeout=15)
            response.raise_for_status()
            data = response.json()

            if data.get('code') != 200:
                return None

            if not data.get('data') or not data['data'].get('url'):
                return None

            return data['data']
        except requests.exceptions.RequestException:
            return None


class XcvtsApi:
    """小尘API - 波点音乐点歌接口，作为备用音源"""

    def __init__(self, quality: str = "320kmp3"):
        self.desc = "小尘API(波点音乐)"
        self.base_url = "https://api.xcvts.cn/api/music/bdyy"
        self.default_quality = quality

    def search_and_get_url(self, keyword: str, quality: str = None) -> Optional[Dict[str, Any]]:
        """
        通过关键词搜索歌曲并获取音频URL

        参数:
            keyword: 搜索关键词（歌名/歌手名）
            quality: 音质，可选值: 20201kmflac, 2000kflac, 320kmp3, 128kmp3, 48kaac, 192kogg, 100kogg
        返回:
            dict: {'name', 'artist', 'cover', 'play_url', 'lrc'} 或 None
        """
        params = {
            'msg': keyword,
            'n': 1,
            'type': 'json',
            'br': quality or self.default_quality
        }

        try:
            response = requests.get(self.base_url, params=params, timeout=15)
            response.raise_for_status()
            data = response.json()

            if data.get('code') != 200:
                logger.warning(f"小尘API错误: {data}")
                return None

            song_data = data.get('data')
            if not song_data or not song_data.get('play_url'):
                logger.warning("小尘API: 未获取到有效的音频URL")
                return None

            return song_data

        except requests.exceptions.RequestException as e:
            logger.error(f"小尘API请求失败: {e}")
            return None

    def get_mp3_data(self, keyword: str, quality: str = None) -> tuple[bool, Optional[bytes], Optional[Dict]]:
        """
        通过关键词搜索并下载音频数据

        参数:
            keyword: 搜索关键词
            quality: 音质
        返回:
            tuple: (is_success, audio_bytes, song_data_or_none)
        """
        song_data = self.search_and_get_url(keyword, quality)
        if not song_data:
            return False, None, None

        audio_url = song_data.get('play_url')
        try:
            audio_response = requests.get(audio_url, timeout=30)
            content_type = audio_response.headers.get('Content-Type', '')
            if 'text/html' in content_type or audio_response.status_code != 200:
                return False, None, None
            return True, audio_response.content, song_data
        except requests.exceptions.RequestException as e:
            logger.error(f"小尘API下载失败: {e}")
            return False, None, None
