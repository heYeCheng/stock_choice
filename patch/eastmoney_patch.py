import hashlib
import os
import random
import secrets
import threading
import time
import requests
import json
import uuid
import logging
from fake_useragent import UserAgent

logger = logging.getLogger(__name__)

original_request = requests.Session.request

ua = UserAgent()


class AuthCache:
    def __init__(self):
        self.data = None
        self.expire_at = 0
        self.lock = threading.Lock()
        self.ttl = 20


_cache = AuthCache()


class PatchSign:
    def __init__(self):
        self.patched = False

    def set_patch(self, patched):
        self.patched = patched

    def is_patched(self):
        return self.patched


_patch_sign = PatchSign()


def _get_nid(user_agent):
    """
    获取东方财富的 NID 授权令牌

    注意：当前已禁用授权接口请求，直接返回 None
    因为授权接口 (anonflow2.eastmoney.com) 经常超时

    Returns:
        str: 始终返回 None
    """
    return None


def _patch_session(session_obj):
    """Patch a session instance to disable proxy for eastmoney APIs."""
    original = session_obj.request

    def patched_request(method, url, **kwargs):
        # 排除非目标域名
        is_target = any(
            d in (url or "")
            for d in [
                "fund.eastmoney.com",
                "push2.eastmoney.com",
                "push2his.eastmoney.com",
                "anonflow2.eastmoney.com",
            ]
        )
        if not is_target:
            return original(method, url, **kwargs)
        # 禁用代理 - 东方财富 API 直连
        kwargs['proxies'] = {}
        kwargs['verify'] = False
        # 移除环境变量中的代理设置
        for key in ['http_proxy', 'https_proxy', 'all_proxy']:
            os.environ.pop(key, None)
        # 设置 User-Agent
        headers = kwargs.get("headers", {})
        headers["User-Agent"] = ua.random
        kwargs["headers"] = headers
        # 随机休眠，降低被封风险
        sleep_time = random.uniform(0.3, 0.8)
        time.sleep(sleep_time)
        return original(method, url, **kwargs)

    session_obj.request = patched_request


def eastmoney_patch():
    """
    Patch requests and efinance sessions to disable proxy for eastmoney APIs.
    """
    if _patch_sign.is_patched():
        return

    # Patch base requests.Session
    def patched_request(self, method, url, **kwargs):
        # 排除非目标域名
        is_target = any(
            d in (url or "")
            for d in [
                "fund.eastmoney.com",
                "push2.eastmoney.com",
                "push2his.eastmoney.com",
                "anonflow2.eastmoney.com",
            ]
        )
        if not is_target:
            return original_request(self, method, url, **kwargs)
        # 禁用代理 - 东方财富 API 直连
        kwargs['proxies'] = {}
        kwargs['verify'] = False
        # 移除环境变量中的代理设置
        for key in ['http_proxy', 'https_proxy', 'all_proxy']:
            os.environ.pop(key, None)
        # 设置 User-Agent
        headers = kwargs.get("headers", {})
        headers["User-Agent"] = ua.random
        kwargs["headers"] = headers
        # 随机休眠，降低被封风险
        sleep_time = random.uniform(0.3, 0.8)
        time.sleep(sleep_time)
        return original_request(self, method, url, **kwargs)

    requests.Session.request = patched_request

    # Also patch efinance's CustomedSession if already imported
    try:
        from efinance.shared import tickflow_prompt
        if hasattr(tickflow_prompt, 'session'):
            _patch_session(tickflow_prompt.session)
            logger.info("Patched efinance.session")
    except ImportError:
        pass

    # Patch future efinance imports
    import efinance.shared.tickflow_prompt as tfp
    original_init = tfp.CustomedSession.__init__

    def patched_init(self):
        original_init(self)
        _patch_session(self)

    tfp.CustomedSession.__init__ = patched_init

    _patch_sign.set_patch(True)
