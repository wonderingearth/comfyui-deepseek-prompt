/*
 * Title: DeepSeekPromptKeyEncrypt extension
 * Description: Adds Encrypt button to DeepSeekPromptKeyEncrypt node widget
 * 
 * 与 AlekPet SecretKeyNode 的前端按钮功能一致：
 * 点击 Encrypt 🔒 按钮 → 调用后端 /deepseek_prompt/encrypt_key → 
 * widget 原地替换为 ENC:... 密文
 */

import { app } from "../../scripts/app.js";
import { api } from "../../scripts/api.js";

const idExt = "deepseek_prompt.DeepSeekPromptKeyEncrypt";

app.registerExtension({
  name: idExt,

  async beforeRegisterNodeDef(nodeType, nodeData, app) {
    if (nodeData.name !== "DeepSeekPromptKeyEncrypt") return;

    const onNodeCreated = nodeType.prototype.onNodeCreated;
    nodeType.prototype.onNodeCreated = function () {
      const ret = onNodeCreated
        ? onNodeCreated.apply(this, arguments)
        : undefined;

      const apiKeyWidget = this.widgets.find((w) => w.name === "api_key");
      if (!apiKeyWidget) return ret;

      // Add Encrypt button
      const encryptButton = this.addWidget(
        "button",
        "encrypt_btn",
        "Encrypt 🔒",
        async () => {
          const currentValue = apiKeyWidget.value || "";

          // Skip if already encrypted
          if (currentValue.startsWith("ENC:")) {
            return;
          }

          if (!currentValue.trim()) {
            return;
          }

          try {
            const response = await api.fetchApi("/deepseek_prompt/encrypt_key", {
              method: "POST",
              headers: { "Content-Type": "application/json" },
              body: JSON.stringify({ key: currentValue }),
            });

            if (response.ok) {
              const data = await response.json();
              if (data.encrypted) {
                apiKeyWidget.value = data.encrypted;
                // Trigger widget update
                apiKeyWidget.callback?.(data.encrypted);
                this.setDirtyCanvas(true, true);
              }
            }
          } catch (err) {
            console.error("[DeepSeekPrompt] Encrypt failed:", err);
          }
        }
      );

      // Put the button right after the api_key input
      if (encryptButton && apiKeyWidget) {
        const btnIndex = this.widgets.indexOf(encryptButton);
        const keyIndex = this.widgets.indexOf(apiKeyWidget);
        if (btnIndex > keyIndex + 1) {
          this.widgets.splice(btnIndex, 1);
          this.widgets.splice(keyIndex + 1, 0, encryptButton);
        }
      }

      return ret;
    };
  },
});
