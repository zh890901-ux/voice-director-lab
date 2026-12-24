# 百炼文本 API 独立 Demo

此 Demo 与现有导播程序分开运行，不改变现有入口、语音识别和 Agent。它用文本 Chat Completions 测试百炼 Key、地域、模型调用和复杂口令结构化解析。

Mac 双击 `Start-Qwen-API-Demo.command`；Windows 双击 `Start-Qwen-API-Demo.cmd`。启动器每次新建本机服务并自动打开浏览器，使用系统分配的空闲端口。请保留终端窗口，结束时按 Ctrl+C。若浏览器未打开，请访问终端显示的网址。请在新页面，填写 Key，选择地域和模型，然后点“发送给千问测试”。默认样本包含双视窗与延时包装、片声状态及返回动作、人工切出与标题/母线调节三种复杂口令。

推荐先测 `qwen4-max` 看复杂语句拆解能力，再比较 `qwen3.7-plus` 和 `qwen3.8-flash` 的时延与可用性。Key 只经本机服务转发到百炼，不会保存在文件或浏览器存储中。Demo 不调用 TC 或当前导播 Agent。

所有请求只会使用已选的北京或新加坡共享兼容 API 域名。若 Key 要求业务空间专属域名，需按百炼工作空间的 API Host 调整 `qwen_api_demo.py` 中的 host，不能猜 Workspace ID。
