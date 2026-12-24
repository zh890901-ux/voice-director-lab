# 声控导播 Director 0.1.0｜局域网彩排版

本程序运行在导播电脑上。浏览器只连接本机 Python 服务，服务通过局域网 HTTP 控制指定的 TriCaster。TC 不用安装本程序。未做现场机型认证，仅用于隔离彩排。页面显示状态和示意图，不传输视频。

## 启动

先安装 [Python 3.10 或更高版本](https://www.python.org/downloads/)，建议 Python 3.13。采用标准库，无需 pip、Node 或独立数据库。全部解压到同一目录，避免在压缩包内双击。Windows 优先 Edge 或 Chrome，Mac 推荐 Chrome。保持启动窗口开启。

|模式|Windows 10/11|macOS|
|---|---|---|
|文字和模拟台|Start-Windows.cmd|Start-Mac.command|
|千问按住讲话|Voice-Windows.cmd|Voice-Mac.command|
|终端备用启动|py -3 -X utf8 app.py|python3 app.py|
|终端语音启动|py -3 -X utf8 app.py --voice|python3 app.py --voice|

终端命令需先进入解压后的 Director 文件夹。macOS 若解压后不能直接双击，可在终端运行 bash Start-Mac.command。Windows 安装 Python 时启用 py 启动器或加入 PATH。若系统提示 Python 版本不符，先确认解释器版本。若端口占用，可在启动前设置 TC_PORT 为其他本机端口。无自动弹窗时打开终端打印的地址，默认 http://127.0.0.1:8765/ 。仅开一个操作标签页。关闭时先点人工接管，再在启动窗口按 Ctrl+C。关闭网页不会自动停止服务。

语音模式在启动终端的隐藏输入框粘贴百炼 API Key 后回车。也可预设 DASHSCOPE_API_KEY。程序不将密钥写到文件或浏览器。默认北京地域，国际站新加坡可设 TC_REGION=intl。按住讲话，在“松开识别”出现后开始说话。首次允许麦克风后必要时重新按住。限制 15 秒，松开后整段以单声道 16 kHz WAV 通过 HTTPS 提交 qwen3-asr-flash，可能产生 API 费用。文字控制不依赖外网。不会上传 TC 状态或整份串联单。此版未接实时流式 ASR 或文本大模型兜底。云端识别的误听可能生成错误候选，必须核对原话、信号编号与动作。设备操作必须再次点确认。

## 先在模拟台跑通

1. 点“上海记者准备”，核对计划并点确认。PVW 应为 INPUT3。点“切出预监”，再确认，PGM 应为 INPUT3。
2. 点“准备双窗左主持人右上海记者”并确认，再点“双窗切稳两秒后上两边姓名条”并确认。30 秒内手切预监并确认。两秒后出现林岚和周遥，8 秒后撤下。若提前切回，延时任务作废。首次联动完成前不能占用同一层。
3. 选择 DDR1 并确认预监。点“等我手切小片一再推声上对应标题”并确认，切出预监并确认。会显示片声开启和消费观察标题，切回后清除。此处只模拟声路状态，未播放实际音视频。
4. 试“上海声音降三分贝”“上海推子调到负六分贝”“上海再低半个分贝”“上标题一”“下标题一”。推子值仅是模拟值。Esc 使待发计划失效并结束授权。模拟台接管还会清除模拟条和模拟片声。
5. 右侧为 45 条、90 分钟中文演练单，可换选环节并带入文字。intents.csv 是研发词典，未全部实现。仅支持上述有限语法和明确的预监、切换、查询，其他句式会拦截。多次演练可点“连接 TC → 返回模拟台”重置。

## 现场接入

1. 在 TC 开一个独立测试 Session，先核实软件 Build、Web 自动化服务、网段、权限、端口和防火墙。操作电脑要能访问该 IP 的 HTTP 接口。不要将 TC 接口或本服务映射到公网。当前仅支持可直接访问的 RFC1918 IPv4 与 HTTP，不支持需要登录、重定向或 TLS 的设备。若有访问限制保持原配置，由现场管理员核对。不要在正式播出环境尝试。
2. 启动前编辑 sources.json。每行第一项是 TC 内部源名，第二项是显示名，其余为唯一口语别名。INPUT1 主持人、INPUT3 上海等只是示例，删除现场没有的行。TC1、2 Elite、各款 Mini 要分别核对。v1 表示设备现有 M/E 预置，不是片源 V1。模拟姓名和小片使用演示默认映射。改配置要重启。
3. “连接 TC”填写设备 IPv4 与端口，默认 80。只读模式对照 TC 面板至少手切两次，核对 PGM、PVW 和 Tally。Tally 可同时有多路亮灯，不能据此判断全屏。信号卡来自本机配置，不能证明设备支持该源。Tally 缺失会显示未知，不影响主行读回。主行或 T-Bar 数据不兼容则不开放写入。
4. **首次仅用两个无自动宏的彩条源**。先核对原生 Tally 宏、DDR Autoplay、AFV 和背景委派。点击“授权彩排”，重新输入 IP，开放 120 秒。试“二机准备”，核对目标及设备 PVW 后再试“切预监”。只有预监与目标一致才可硬切。每项计划 12 秒失效。操作后必须核对设备画面。切换时原生联动仍可能影响声音和播放。
5. 设备模式仅允许 main_b_row_named_input 和 main_background_take。预监回读须为指定源，背景硬切后须为原 PGM、PVW 对调。按约 200 ms 间隔轮询 switcher，每五轮读取 tally 一次。设备协议差异可能导致回读不符，立即锁定核台，不能直接重复确认。面板抢控、网络延迟与最终发令之间仍存在竞态，不能保证帧精度。人工接管不能撤回已经提交的动作，也不会停用 TC 自身的宏或声音跟随。
6. 若读不到状态，在本机浏览器只读查看 http://设备IP/v1/dictionary?key=switcher 和 http://设备IP/v1/dictionary?key=tally 。适配器要求 main_source、preview_source、直接子元素 tbar 的 position 和 speed。仅在 speed 为 0 且 position 为 0 或 1 时允许彩排。不同版本需用实测 XML 和面板录制的宏核对，禁止猜测其他命令。

## 二次开发与验证

app.py 负责本机服务、确认、超时、回读、千问转写。domain.py 负责解析与模拟状态机。tricaster.py 隔离局域网访问。index.html 为无外部资源的页面。rundown.csv 与 intents.csv 是示例数据。模拟双窗、字幕、声量和跟随不会对 TC 下发对应动作，真机模式支持选择既有合成源，未实现对 M/E 内部、DSK、音频、母线、录推、响度等写操作。日志保留进程内最近 60 条。

在本目录运行 python3 -m unittest discover -s tests -v 或 Windows 的 py -3 -X utf8 -m unittest discover -s tests -v。测试启动本机临时 HTTP 设备，不会访问 TC 或消耗千问额度。附带 GitHub Actions 双平台测试配置，若使用该工作流，将 Director 内的文件作为仓库根目录。Windows 实机、千问线上识别、各型号真机仍需验证。

技术资料参考 [Vizrt 自动化集成指南 §8](https://cms.vizrt.com/wp-content/uploads/2025/12/Automation-and-Integration-Guide.pdf) 和 [百炼语音识别说明](https://help.aliyun.com/zh/model-studio/asr-model)。
