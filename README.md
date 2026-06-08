# ComfyUI DeepSeek Prompt Enhancer

调用 DeepSeek API 进行提示词扩写、改写、翻译、总结等任意文本处理任务。

## 节点说明

### 🔑 DeepSeek API Key (Encrypt)
- **功能**: 使用 Fernet (AES-128-CBC + HMAC) 机器绑定加密 API Key，与 AlekPet SecretKeyNode 兼容
- **输入**: 明文 API Key（`sk-xxx`）
- **输出**: `ENC:` 前缀的加密 Key 字符串

### 🤖 DeepSeek Prompt Enhancer
- **功能**: 调用 DeepSeek API 处理文本
- **输入**:
  - `model`: 模型选择（`deepseek-v4-flash` / `deepseek-v4-pro`）
  - `encrypted_key`: 从加密节点连接
  - `input_text`: **框1** — 用户输入的内容
  - `instruction`: **框2** — 对 DeepSeek 的处理指令
  - `temperature` (可选): 生成温度（0-2）
  - `max_tokens` (可选): 最大输出长度
- **输出**: 处理结果文本

## 使用示例

1. 添加 `🔑 DeepSeek API Key (Encrypt)` 节点，填入你的 API Key
2. 添加 `🤖 DeepSeek Prompt Enhancer` 节点
3. 将加密节点的输出连接到 Enhancer 的 `encrypted_key` 输入
4. 在 `input_text`（框1）中填入要处理的内容
5. 在 `instruction`（框2）中填入处理指令，例如：

```
请将上面的提示词按照以下格式进行专业扩写：
- 主题描述：
- 风格氛围：
- 光照细节：
- 构图方式：
- 色彩方案：
```

## 安装

```bash
cd ComfyUI/custom_nodes/
git clone <this-repo> comfyui-deepseek-prompt
cd comfyui-deepseek-prompt
pip install -r requirements.txt
```

## 获取 API Key

前往 [DeepSeek 开放平台](https://platform.deepseek.com/) 注册并获取 API Key。
