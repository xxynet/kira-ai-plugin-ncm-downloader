"""
NCM Downloader Plugin Utilities
网易云音乐下载器工具类
"""
import json
import struct
import base64
import binascii
from typing import Optional
from Crypto.Cipher import AES

from core.plugin import logger


class NCMDumper:
    """NCM格式转换器"""

    @staticmethod
    def is_ncm_format(data: bytes) -> bool:
        """检查是否为NCM格式"""
        if len(data) < 8:
            return False
        return binascii.b2a_hex(data[:8]) == b'4354454e4644414d'

    @staticmethod
    def decrypt_ncm(ncm_data: bytes) -> Optional[bytes]:
        """解密NCM格式音频"""
        try:
            core_key = binascii.a2b_hex("687A4852416D736F356B496E62617857")
            meta_key = binascii.a2b_hex("2331346C6A6B5F215C5D2630553C2728")
            unpad = lambda s: s[0:-(s[-1] if type(s[-1]) == int else ord(s[-1]))]

            if not NCMDumper.is_ncm_format(ncm_data):
                return ncm_data

            f_data = ncm_data
            pos = 8
            f_data = f_data[pos:]

            key_length = struct.unpack('<I', f_data[:4])[0]
            key_data = f_data[4:4+key_length]
            key_data_array = bytearray(key_data)
            for i in range(len(key_data_array)):
                key_data_array[i] ^= 0x64
            key_data = bytes(key_data_array)
            cryptor = AES.new(core_key, AES.MODE_ECB)
            key_data = unpad(cryptor.decrypt(key_data))[17:]
            key_length = len(key_data)
            key_data = bytearray(key_data)
            key_box = bytearray(range(256))
            c = 0
            last_byte = 0
            key_offset = 0
            for i in range(256):
                swap = key_box[i]
                c = (swap + last_byte + key_data[key_offset]) & 0xff
                key_offset += 1
                if key_offset >= key_length:
                    key_offset = 0
                key_box[i] = key_box[c]
                key_box[c] = swap
                last_byte = c

            pos = 4 + key_length
            meta_length = struct.unpack('<I', f_data[pos:pos+4])[0]
            meta_data = f_data[pos+4:pos+4+meta_length]
            meta_data_array = bytearray(meta_data)
            for i in range(len(meta_data_array)):
                meta_data_array[i] ^= 0x63
            meta_data = bytes(meta_data_array)
            meta_data = base64.b64decode(meta_data[22:])
            cryptor = AES.new(meta_key, AES.MODE_ECB)
            meta_data = unpad(cryptor.decrypt(meta_data)).decode('utf-8')[6:]
            meta_data = json.loads(meta_data)

            pos = pos + 4 + meta_length
            crc32 = f_data[pos:pos+4]
            pos = pos + 4 + 5
            image_size = struct.unpack('<I', f_data[pos:pos+4])[0]
            pos = pos + 4 + image_size

            chunk = bytearray(f_data[pos:])
            chunk_length = len(chunk)
            for i in range(1, chunk_length + 1):
                j = i & 0xff
                chunk[i - 1] ^= key_box[(key_box[j] + key_box[(key_box[j] + j) & 0xff]) & 0xff]

            return bytes(chunk)
        except Exception as e:
            logger.error(f"解密NCM格式时出错: {e}")
            return None
