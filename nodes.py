"""
ComfyUI Custom Nodes: DeepSeek Prompt Enhancer
==============================================
Nodes for calling DeepSeek API with encrypted API key support.

加密方案: Fernet (AES-128-CBC + HMAC)，与 AlekPet SecretKeyNode 使用相同的
         机器绑定密钥派生逻辑，保证加密的 Key 只能在本机解密。

Nodes:
    - DeepSeekPromptKeyEncrypt : Encrypts API key for safe workflow storage
    - DeepSeekPromptEnhancer   : Calls DeepSeek API with user input + instruction
"""

from __future__ import annotations

import hashlib
import base64
import os
import uuid
import socket
import getpass
from typing import Any, Dict, Tuple

import requests
from server import PromptServer
from aiohttp import web

# Fernet 加密（cryptography 库）
from cryptography.fernet import Fernet, InvalidToken


# ============================================================================
# API 路由：前端按钮调用的加密接口
# ============================================================================

@PromptServer.instance.routes.post("/deepseek_prompt/encrypt_key")
async def deepseek_encrypt_key_route(request):
    data = await request.json()
    plaintext = data.get("key", "")
    if not plaintext:
        return web.json_response({"encrypted": ""})
    encrypted = _encrypt_api_key(plaintext)
    return web.json_response({"encrypted": encrypted})


# ============================================================================
# API Key 加密 / 解密工具
# 硬件级密钥派生：MachineGuid + MAC + 用户名 → SHA256 → Fernet
# 与 AlekPet SecretKeyNode 使用相同方案，向后兼容旧版 hostname+username 密钥
# ============================================================================

def _get_machine_guid() -> str:
    """获取操作系统级别唯一机器标识符（Windows: MachineGuid, Linux: /etc/machine-id）。"""
    try:
        if os.name == 'nt':
            import winreg
            key = winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Microsoft\Cryptography")
            guid, _ = winreg.QueryValueEx(key, "MachineGuid")
            winreg.CloseKey(key)
            return guid.strip()
        else:
            with open("/etc/machine-id", "r") as f:
                return f.read().strip()
    except Exception:
        return ""


def _derive_key_strong() -> bytes:
    """硬件级密钥 (v2): MachineGuid + MAC + 用户名 → SHA256 → Fernet key。"""
    machine_guid = _get_machine_guid()
    mac = str(uuid.getnode())
    user = getpass.getuser()
    machine_id = f"{machine_guid}|{mac}|{user}"
    key_bytes = hashlib.sha256(machine_id.encode()).digest()
    return base64.urlsafe_b64encode(key_bytes)


def _derive_key_old() -> bytes:
    """旧版密钥 (v1): hostname + username，向后兼容旧工作流。"""
    machine_id = f"{socket.gethostname()}_{getpass.getuser()}"
    key_bytes = hashlib.sha256(machine_id.encode()).digest()
    return base64.urlsafe_b64encode(key_bytes)


def _encrypt_api_key(plaintext: str) -> str:
    """使用强密钥 (v2) 加密，返回 'ENC:' 前缀的 Fernet token。"""
    if not plaintext:
        return ""
    f = Fernet(_derive_key_strong())
    token = f.encrypt(plaintext.encode()).decode()
    return f"ENC:{token}"


def _decrypt_api_key(value: str) -> str:
    """解密 'ENC:' token，先试强密钥(v2)，失败则回退旧密钥(v1)兼容旧工作流。"""
    if not value or not value.startswith("ENC:"):
        return value
    token = value[4:]
    try:
        f = Fernet(_derive_key_strong())
        return f.decrypt(token.encode()).decode()
    except (InvalidToken, Exception):
        pass
    try:
        f = Fernet(_derive_key_old())
        return f.decrypt(token.encode()).decode()
    except (InvalidToken, Exception):
        return value


# ============================================================================
# DeepSeek 支持的模型列表
# ============================================================================

DEEPSEEK_MODELS: list = [
    "deepseek-v4-flash",
    "deepseek-v4-pro",
]

DEEPSEEK_BASE_URL: str = "https://api.deepseek.com"


# ============================================================================
# DeepSeekPromptKeyEncrypt — API Key 加密节点
# ============================================================================

class DeepSeekPromptKeyEncrypt:
    """
    DeepSeek API Key 加密节点

    与 AlekPet SecretKeyNode 使用相同加密方案（Fernet AES-128-CBC + HMAC）。
    - 输入明文 Key → 点击前端「Encrypt 🔒」按钮 → widget 原地替换为 ENC:... 密文
    - 加载已保存 workflow → 自动解密 ENC: 值 → 输出明文给下游节点
    - workflow JSON 中只存储 ENC: 密文，仅能在本机解密

    输入:
        - api_key: DeepSeek API Key（明文 或 ENC: 密文）

    输出:
        - api_key: 明文 API Key（供下游节点使用）
    """

    @classmethod
    def INPUT_TYPES(cls) -> Dict[str, Any]:
        return {
            "required": {
                "api_key": ("STRING", {
                    "multiline": False,
                    "default": "",
                    "placeholder": "sk-xxxxxxxx (点击下方 Encrypt 🔒 按钮加密)",
                    "tooltip": "输入 DeepSeek API Key，然后点击 Encrypt 按钮加密存储",
                }),
            },
        }

    RETURN_TYPES = ("STRING",)
    RETURN_NAMES = ("api_key",)
    OUTPUT_NODE = False
    FUNCTION = "get_api_key"
    CATEGORY = "🤖 DeepSeek Prompt"
    DESCRIPTION = (
        "安全存储 DeepSeek API Key（Fernet AES-128-CBC + HMAC 机器绑定加密）。\n"
        "输入 Key 后点击前端 Encrypt 🔒 按钮加密存储。\n"
        "输出明文 API Key，连接到 DeepSeekPromptEnhancer 的 api_key 输入。"
    )

    def get_api_key(self, api_key: str = "") -> Tuple[str]:
        # 如果是已加密的值（加载 workflow 时），自动解密
        plaintext = _decrypt_api_key(api_key)

        # 如果用户输入了新明文 Key（未加密），自动加密并更新 widget 存储
        if plaintext and not api_key.startswith("ENC:"):
            encrypted = _encrypt_api_key(plaintext)
            # 更新 widget 值为加密后的，确保 workflow JSON 中存储密文
            for widget in getattr(self, 'widgets', []):
                if widget.name == "api_key":
                    widget.value = encrypted
                    break

        return (plaintext,)


# ============================================================================
# DeepSeekPromptEnhancer — 主处理节点
# ============================================================================

class DeepSeekPromptEnhancer:
    """
    DeepSeek Prompt Enhancer 主节点

    调用 DeepSeek API（deepseek-v4-flash / deepseek-v4-pro），
    根据用户指令对输入文本进行处理（扩写/改写/翻译等）。

    输入:
        - model:         选择 DeepSeek 模型
        - api_key:       从 DeepSeekPromptKeyEncrypt 节点输出的明文 API Key
        - input_text:    框1 — 用户输入的内容（要处理的原文本）
        - instruction:   框2 — 对 DeepSeek 的要求/指令（system prompt）

    输出:
        - result_text:   DeepSeek 返回的处理结果
    """

    @classmethod
    def INPUT_TYPES(cls) -> Dict[str, Any]:
        return {
            "required": {
                "model": (DEEPSEEK_MODELS, {
                    "default": "deepseek-v4-flash",
                    "tooltip": (
                        "deepseek-v4-flash: 快速模型，性价比最高，支持思考/非思考模式\n"
                        "deepseek-v4-pro:  旗舰模型，质量最高，适合复杂任务"
                    ),
                }),
                "api_key": ("STRING", {
                    "default": "",
                    "multiline": False,
                    "placeholder": "从 🔑 DeepSeekPromptKeyEncrypt 节点连接",
                    "tooltip": "明文 API Key，从 DeepSeekPromptKeyEncrypt 节点的 api_key 输出连接过来",
                }),
                "input_text": ("STRING", {
                    "default": "",
                    "multiline": True,
                    "placeholder": (
                        "【框1】输入你想让 DeepSeek 处理的内容…\n"
                        "例如：a cat sitting on a windowsill"
                    ),
                    "tooltip": "框1：用户输入内容 — 你要处理的原文本",
                }),
                "instruction": ("STRING", {
                    "default": "",
                    "multiline": True,
                    "placeholder": (
                        "【框2】告诉 DeepSeek 怎么做…\n"
                        "例如：请将上面的提示词按照以下模板进行扩写：\n"
                        "主题：[xxx]，风格：[xxx]，光照：[xxx]，细节：[xxx]"
                    ),
                    "tooltip": "框2：对 DeepSeek 的指令 — 告诉它如何处理框1的内容",
                }),
            },
            "optional": {
                "temperature": ("FLOAT", {
                    "default": 0.7,
                    "min": 0.0,
                    "max": 2.0,
                    "step": 0.05,
                    "tooltip": "生成温度，越高越随机（0=确定，2=最随机）",
                }),
                "max_tokens": ("INT", {
                    "default": 4096,
                    "min": 64,
                    "max": 8192,
                    "step": 64,
                    "tooltip": "最大输出 token 数",
                }),
            },
        }

    RETURN_TYPES = ("STRING",)
    RETURN_NAMES = ("result_text",)
    FUNCTION = "enhance"
    CATEGORY = "🤖 DeepSeek Prompt"
    OUTPUT_NODE = True
    DESCRIPTION = (
        "调用 DeepSeek API 处理文本。\n"
        "框1 = 输入内容 | 框2 = 处理指令\n"
        "支持提示词扩写、改写、翻译、总结等任意文本任务。"
    )

    def enhance(
        self,
        model: str = "deepseek-v4-flash",
        api_key: str = "",
        input_text: str = "",
        instruction: str = "",
        temperature: float = 0.7,
        max_tokens: int = 4096,
    ) -> Tuple[str]:
        # ---- 检查 API Key ----
        if not api_key.strip():
            return ("❌ 错误：API Key 为空。请先连接 🔑 DeepSeekPromptKeyEncrypt 节点。",)

        # ---- 检查输入 ----
        if not input_text.strip() and not instruction.strip():
            return ("❌ 错误：请至少填写「输入内容」或「处理指令」中的一个。",)

        # ---- 构建消息 ----
        messages = []

        if instruction.strip():
            messages.append({
                "role": "system",
                "content": instruction.strip(),
            })

        user_content = input_text.strip() if input_text.strip() else "请根据系统指令生成内容。"
        messages.append({
            "role": "user",
            "content": user_content,
        })

        # ---- 调用 DeepSeek API ----
        headers = {
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
            "Accept": "application/json",
        }

        payload = {
            "model": model,
            "messages": messages,
            "temperature": temperature,
            "max_tokens": max_tokens,
            "stream": False,
        }

        try:
            response = requests.post(
                f"{DEEPSEEK_BASE_URL}/v1/chat/completions",
                headers=headers,
                json=payload,
                timeout=120,
            )

            if response.status_code == 200:
                data = response.json()
                result = data["choices"][0]["message"]["content"]
                return (result.strip() if result else "⚠️ DeepSeek 返回了空内容。",)

            elif response.status_code == 401:
                return ("❌ 错误：API Key 无效，请检查是否填写正确。",)
            elif response.status_code == 402:
                return ("❌ 错误：账户余额不足，请充值。",)
            elif response.status_code == 429:
                return ("❌ 错误：请求频率过高，请稍后重试。",)
            else:
                error_detail = ""
                try:
                    error_detail = response.json()
                except Exception:
                    error_detail = response.text[:500]
                return (f"❌ API 错误 [{response.status_code}]：{error_detail}",)

        except requests.exceptions.Timeout:
            return ("❌ 错误：API 请求超时（120秒），请检查网络或稍后重试。",)
        except requests.exceptions.ConnectionError:
            return ("❌ 错误：无法连接到 DeepSeek API，请检查网络。",)
        except Exception as e:
            return (f"❌ 未知错误：{str(e)}",)
