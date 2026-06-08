"""
ComfyUI Custom Node: DeepSeek Prompt Enhancer
==============================================
调用 DeepSeek API 进行提示词扩写、改写、翻译等操作。

Nodes:
    - DeepSeekPromptKeyEncrypt  : API Key 加密节点（Fernet + 前端 Encrypt 按钮）
    - DeepSeekPromptEnhancer    : 主节点—调用 DeepSeek API 处理文本

Features:
    - 支持 deepseek-v4-flash / deepseek-v4-pro 模型选择
    - 双输入框：用户内容 + 处理指令
    - API Key Fernet 加密存储（与 AlekPet SecretKeyNode 兼容），前端一键加密按钮
    - 单文本输出，方便串联其他节点

Author: ComfyUI DeepSeek Prompt
Version: 1.0.0
"""

from .nodes import DeepSeekPromptKeyEncrypt, DeepSeekPromptEnhancer

WEB_DIRECTORY = "./js"

NODE_CLASS_MAPPINGS = {
    "DeepSeekPromptKeyEncrypt": DeepSeekPromptKeyEncrypt,
    "DeepSeekPromptEnhancer": DeepSeekPromptEnhancer,
}

NODE_DISPLAY_NAME_MAPPINGS = {
    "DeepSeekPromptKeyEncrypt": "🔑 DeepSeek API Key (Encrypt)",
    "DeepSeekPromptEnhancer": "🤖 DeepSeek Prompt Enhancer",
}

__all__ = ["NODE_CLASS_MAPPINGS", "NODE_DISPLAY_NAME_MAPPINGS"]
