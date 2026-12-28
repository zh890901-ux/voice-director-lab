# 语音导播实验室（Director Lab）

面向 **TriCaster 2 Elite 局域网彩排** 的 AI 语音/文字导播控制实验项目：浏览器页面采集语音与文字口令，本机 Python 服务完成口令理解、信号消歧与安全校验，再通过 TriCaster HTTP 接口直接读写切换台状态，并逐项回读核对。

> 仅用于测试彩排。开启「彩排直控」后，明确口令会直接切出 PGM、修改在播 ME，请勿在正式播出环境无保护使用。

## 当前进展（截至 2026-12-17）

- **口令输入**：页面支持按住讲话（百炼 `qwen3-asr-flash-realtime` 实时听写）与文字输入；语音不可用时可切换浏览器听写或整段 `qwen3-asr-flash` 转写；`diag_asr.py` 可逐事件诊断 ASR 链路。
- **口令理解**：本地规则（`tc_names.resolve` / `tc_windows` / `agent`）为主，支持：
  - 信号名/机位号/真机通道中文长名，例如「直接切北京嘉宾」「把北京嘉宾切出去」「北京嘉宾准备」「把北京嘉宾放到预监」
  - 按物理层改源：「ME2 的 A 通道改成 DDR1」「ME2 A层 DDR1，B层 CAM1」
  - 双窗/三窗：「ME一，双视窗准备，左窗北京嘉宾，右窗香港连线」「右窗换成上海记者」
  - ME 卡片：「ME1准备」「ME1上预监」「ME1切出」——模板就绪时直接当信号预监，不需要再补左右窗
  - ME 模式：「ME1切换到Effect模式」「ME3切回Mix模式」
  - 改名、预监直送、彩排直控、切预监等
  - 未命中且属于「未匹配/未登记」时，调用 `qwen-flash` 改写为**一条**标准口令（`Lab/nlu.py`），再回到原确定性管线重新解析并重做全部安全与回读校验；疑问/否定/条件/多动作不会调用模型。
- **设备控制**：`Director/tricaster.py` 直连 TC2 HTTP 接口（`/v1/dictionary`、`/v1/shortcut`），支持主切换行、Tally、按层改源与回读、逐层核对、彩排直控（`free`）、故障锁定、名称同步与改名事务。
- **ME1–3 多视窗模板**：`Lab/tc_template.py` 依据 `Lab/rehearsal/registry.json` 的 PNG 框坐标写入 TC2 Effect 模式层信号、位置与缩放；实测固件 `scale_x/scale_y` 为倍数（1.0=100%）、`position_x/position_y` 单位为 540px。已通过 LivePanel 视频 WebSocket 抓帧核对 ME1/ME2/ME3 三个布局与 PNG 一致；页面有「按 PNG 重建 ME1–3 多窗」按钮。
- **信号测试环境**：`Lab/rehearsal/` 可生成 12 路测试卡（TX01–TX12）、三套 ME 合成图与 NDI 测试流；TC2 的 INPUT1–INPUT11 当前已设为本地 Test Signal Generator 图案，INPUT12 仍为 Black（需在 TC 桌面手动设置）。
- **离线验证与测试**：`Lab/tc_offline.py` 离线拦截统计与回放页面；`Lab/TC2离线拦截明细.csv`、`Lab/导播口令映射.csv` 等语料；当前 **85 项单元测试**（Director 18 + Lab 67）全部通过。CI 工作流模板保存在 `ci/tests.yml`（复制到 `.github/workflows/tests.yml` 即可启用 GitHub Actions）。

最新一次真机状态（测试后）：PGM=`INPUT4`、PVW=`INPUT6`、ME1–3=Effect 多窗模板、彩排直控关闭。详细变更日志见 [`接入说明.md`](接入说明.md) 与 [`Lab/README.md`](Lab/README.md)。

## 目录结构

```
voice-director/
├── Director/                 核心库（无第三方依赖）
│   ├── domain.py             口令解析与模拟台状态机
│   ├── tricaster.py          TC2 HTTP 适配器（仅内网、不跟随重定向、白名单快捷指令）
│   ├── app.py                独立网页控制台 / Control 状态机（彩排授权、直控、回读）
│   ├── sources.json / *.csv  信号表、串联单等基础数据
│   └── tests/                18 项单元测试
├── Lab/                      主服务与实验页面
│   ├── server.py             本机 HTTP 服务：/tc、/agent、/studio、/listen、/pcm 等
│   ├── lab.html              单页控制台（语音、TC2 面板、信号表、模板、回放）
│   ├── agent.py              模拟台规则规划器
│   ├── signals.py            统一信号词典 / DeviceSignals / 口语归一
│   ├── tc_names.py           真机通道名同步、机位解析、口令入口
│   ├── tc_windows.py         双窗/多窗登记、层写入与回读校验
│   ├── tc_template.py        ME1–3 多视窗模板几何计算与写入
│   ├── tc_roundtrip.py       真机试运行往返检查
│   ├── channel_plan.py       节目信号分配表与改名事务
│   ├── studio.py             rehearsal 本地合成（测试卡/底板/名条）
│   ├── live.py / qwen_api.py 千问实时听写与兼容接口客户端
│   ├── nlu.py                口语→标准口令的大模型兜底（受控 JSON + 本地复核）
│   ├── diag_asr.py           ASR 诊断（Key 不回显、不落盘）
│   ├── tc_offline.py         离线拦截统计 / 回放
│   ├── rehearsal/            测试卡、ME 效果图与合成脚本、registry.json
│   ├── *.csv / *.json        评估语料、节目配置、测试数据
│   └── test_*.py             Lab 67 项单元测试
├── outputs/                  早期交付物（技术规划、口令表、V2 回放包）
├── 系统框架与重构方案_2026-12-17.html   现状框架、问题清单与重构路线图
├── 测试与优化计划_2026-12-24.html       拦截口径、解析动作、真机演练与分阶段测试计划
├── 接入说明.md               来源、启动方式与逐日变更记录
└── .gitignore                忽略虚拟环境、日志与本地文件
```

## 快速开始

要求：Python 3.10+（推荐 3.13）；Linux/macOS/Windows 均可运行测试，真机控制需本机可访问 TC2 的局域网地址。

```bash
# 1) 创建环境并安装依赖
python3 -m venv Lab/.venv
Lab/.venv/bin/python -m pip install -r Lab/requirements-live.txt

# 2) 运行测试（不需要真机）
cd Director && ../Lab/.venv/bin/python -m unittest discover -s tests -v && cd ..
cd Lab && ./.venv/bin/python -m unittest discover -v && cd ..

# 3) 启动本机服务（默认 18786 起查找端口；页面只监听 127.0.0.1）
cd Lab && ./.venv/bin/python launcher.py
```

- macOS 也可直接双击 `Lab/启动语音导播.command`；Windows 可双击 `Lab/Start-Windows.cmd`（需先按上法建好 `Lab\.venv`）。
- 常用环境变量：
  - `LAB_PORT=18778`：指定本机服务端口
  - `LAB_TC2=192.168.100.2`：启动后只读连接该 TC2 彩排机并开启预监直送（当前实验室默认地址；更换网段只改这里）
  - `LAB_TC2_PORT`：TC2 的 HTTP/WebSocket 端口，默认 **5952**（TriCaster 除 80 外的内置备用 HTTP API 端口，LivePanel 与 WebSocket 视频流同样可用；若 TC 的 80 端口被其它服务占用可改用它）
  - `DASHSCOPE_API_KEY=...`：百炼 Key；也可在页面「语音设置」临时填写（仅存进程内存，重启失效）
  - `TC_REGION=intl`：使用新加坡地域（默认北京）
- TC2 真机联调：`Lab/TC2联调.command`（默认连接 `192.168.100.2:5952`，可用 `LAB_TC2` / `LAB_TC2_PORT` 覆盖）。页面地址默认 `http://127.0.0.1:18778/`。

> 安全约定：**不要把 `DASHSCOPE_API_KEY`、个人路径、`.venv/`、`*.log` 提交到仓库**；`.gitignore` 已屏蔽。API Key 只在进程内存中使用，不落盘。

## 协作开发约定

- 主分支保护、功能分支开发：`feat/xxx`、`fix/xxx`；提交信息建议写清「模块 + 行为变化」。
- 所有真机动作必须保持：先校验整句 → 再校验权限/Tally/主行 → 写入后逐层回读；异常时锁定并保留原因，绝不静默重试。
- 改口令理解时请同步补测试：`Lab/test_nlu.py`、`Lab/test_signals.py`、`Lab/test_tc2.py`、`Lab/test_direct.py` 等；至少保证 `Lab` 与 `Director` 的全部测试通过。
- 不提交真实设备密钥或与本次彩排无关的个人数据；新增测试依赖请同步更新 `Lab/requirements-live.txt`。
- 更详细的口令语义、阈值与排查方法见 `Lab/README.md`；系统性重构蓝图见 `系统框架与重构方案_2026-12-17.html`；测试与优化路线见 `测试与优化计划_2026-12-24.html`（拦截分类统计可用 `cd Lab && ./.venv/bin/python analyze_intercepts.py` 重算）。

## 已知边界 / 下一步

1. **ME 模板底图与名条**：TC2 中当前为黑底 + 三组定位窗口；`rehearsal/ME*-bg.png`、`ME*-names.png` 的深色底板、标题与人名条尚未叠加到 TC（需要媒体层/NDI 底板或 DSK 方案）。
2. **INPUT12 测试信号**：TC 的本地测试信号发生器没有发现可用的 HTTP 快捷指令，INPUT12 仍为 Black，需在 TC 桌面「齿轮 → Input Source → Local → Test Signal Generator」手动选择。
3. **大模型兜底需 Key**：页面填写 Key 或设置 `DASHSCOPE_API_KEY` 后才启用；模型只负责改写，不直接下发设备。
4. **ASR 质量与延迟**：保留 `diag_asr.py` 与双通道历史；可继续做 VAD、热词、双轨终稿等优化。
5. 多设备/多演播室适配：目前只面向这一台 TC2 Elite（固件 8-1-230825）与局域网 HTTP 接口。
