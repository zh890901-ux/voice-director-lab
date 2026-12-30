# AI 语音导播实验室

## 12 月 17 日 TC2 节目信号分配

双击 TC2联调.command 并保持终端开启。目标地址由 `LAB_TC2` / `LAB_TC2_PORT` 指定（当前 192.168.100.2:5952）。先核对连接与设备回读，再新建节目、填写名称、别名和备注，保存。点击用真机名补空白只填草稿。角色别名建议使用唯一称呼。摄像机编号跟随真机 CAM 名称，建议保留 CAM1 短名，长名写主持人。输入一始终表示 INPUT1。换节目后重新核对窗位与控制授权。

说“把输入一长名改为上海记者”或“DDR1短名改为主片”。核对设备编号、原名与新名，30 秒内确认一次。写后回读不符先核对设备，不重复写。节目表与真机名称独立，保存节目不下发。若保留了旧节目别名，改名后请同步清理。只有本地未命中且允许交给千问的口令会随节目分配表、备注等发往云端，勿填密钥或敏感信息。设备未返回的通道不能由模型补造。

### 延迟任务

模拟练习“准备双视窗，左边主持人右边上海记者，我手动切，两秒后分别上人名条”。确认计划后手动切出。真机建议由本地服务订阅 change_notifications，变化时重读 switcher、tally 与 shortcut_states。以目标成为稳定主输出为计时起点，避免预监、转场中或嵌套信号误触发。单调时钟计时，到点核对节目版本、连接、镜头序号、窗位、包装层占用与授权。切走再切回、失联、超时、人工取消均作废。按唯一任务号调用已彩排的上条宏 ID，查状态确认，禁止失败后盲重发或用 toggle。此方案尚未接通真机定时下发。音视频延时仅校正同步。

### 本机 LivePanel 远控索引

[查看对象前缀、参数与状态类型](http://10.80.39.209/#shortcuts) · [集成指南](https://cms.vizrt.com/wp-content/uploads/2025/12/Automation-and-Integration-Guide.pdf)

保留设备原分组与重名。下划线开头通常要加目标前缀，如 input1_long_name。包含只读状态和同名不同目标，不能直接当语音白名单。打开 PTZ 页签不代表可控制云台。

#### 转场与信号选择（41）

`_auto` `_auto_directional` `_reversed_auto` `_take`  
`_take_directional` `_up` `_down` `_up_fast`  
`_down_fast` `_goto_halfway` `_goto_top` `_goto_bottom`  
`_tbar_speed` `_value` `_toggle_reverse` `_toggle_autoreverse`  
`_select_index` `_select_next` `_select_prev` `_select_fade`  
`_slow` `_medium` `_fast` `_speed_next_preset`  
`_adjust_speed` `_speed` `_switch_transition` `_select_saved_nonfade_transition`  
`_select` `_select_named_input` `_switch_source` `_copy_to_previz`  
`_load_from_previz` `_toggle_mix_effect_mode` `_mix_effect_bin_index` `_macro_util`  
`_select_dskrow_delegate_flags_0_blink` `_select_dskrow_delegate_flags_1_blink` `_select_dskrow_delegate_flags_2_blink` `_select_dskrow_delegate_flags_3_blink`  
`refresh_ndi_sources`

#### 播放器、列表与回放（91）

`request_filebrowser_update` `replayddr_show_on_switcher` `_playspeed` `_play`  
`_play_toggle` `_stop` `_back` `_forward`  
`_selection_forward` `_selection_back` `_select_playhead` `_add_clips`  
`_add_clip` `_play_file` `_select_file` `_move_playhead_to_clip`  
`_select_clip` `_select_clips` `_select_clips_by_tag` `_deselect_clips`  
`_selectall_clips` `_select_preset` `_copy_preset` `_paste_preset`  
`_delete_preset` `_import_preset` `_export_preset` `_rename_preset`  
`_remove_currently_selected_clips` `_cache_currently_selected_clips` `_remove_currently_cached_clips` `_set_fade_transition_to_currently_selected_clips`  
`_relative_time` `_relative_frame` `_relative_frame_full` `_single_mode_toggle`  
`_playlist_mode_toggle` `_loop_mode_toggle` `_autoplay_mode_toggle` `_next_preset`  
`_previous_preset` `_shuttle` `_scrub_to_time_from_beginning` `_scrub_to_time_from_end`  
`_set_duration` `_mark_in` `_mark_out` `_split`  
`_mark_in_reset` `_mark_out_reset` `_mark_in_out_clear` `_copy_selected`  
`_paste_selected` `_set_audio_level` `_send_to_framebuffer` `_set_clip_tag`  
`_set_clip_alias` `_set_clip_comment` `_set_currentframe_as_thumbnail` `_set_clip_speed`  
`_add_to_playlist` `_remove_from_playlist` `_publish_selected_clips` `_set_clip_thumbnail`  
`_select_angle_index` `_select_angle_index_delta` `_select_angle` `_show_on_switcher`  
`_set_show_on_switcher_index` `_set_show_on_switcher_in_transition_type` `_set_show_on_switcher_in_transition_index` `_set_show_on_switcher_out_transition_type`  
`_set_show_on_switcher_out_transition_index` `_import_shared_playlist` `_multi_select_toggle` `_filename`  
`_is_loading` `_has_rendered` `_title_begin_edit` `_title_end_edit`  
`_framebuffer_title_select_anim_preset` `_framebuffer_title_select_data_preset` `_select_input` `_record_replay_add_play`  
`_record_replay_add_select` `_record_replay_add_play_x2dur` `_record_replay_add_select_x2dur` `_select_input`  
`select_input` `_follow_preview` `follow_preview`

#### 标题缓存（1）

`_open_title_editor`

#### 网页缓存（8）

`_open_web_browser` `_refresh_html` `_load_thumbnail` `_scale_html`  
`_select` `_save` `_clear` `_open_title_editor`

#### 位置、缩放、裁切与边框（44）

`_position_x` `_position_y` `_position_x_delta_value` `_position_y_delta_value`  
`_position_reset` `_scale_all` `_scale_x` `_scale_y`  
`_scale_x_delta_value` `_scale_y_delta_value` `_scale_delta_value` `_scale_reset`  
`_rotation_x` `_rotation_y` `_rotation_z` `_rotation_x_delta_value`  
`_rotation_y_delta_value` `_rotation_z_delta_value` `_rotation_reset` `_left_delta_value`  
`_right_delta_value` `_up_delta_value` `_down_delta_value` `_feather_delta_value`  
`_all_delta_value` `_crop_reset` `_positioning_and_crop_reset` `_lock_to_virtualset`  
`_parallex_delta_value` `_zindex_set_value` `_positioning_enable` `_border_enable`  
`_border_select_index` `_border_set` `_crop_enable` `_positioning_and_crop_enable`  
`_keep_aspectratio` `_select_color_group` `_switch_color_group` `_toggle_color_group`  
`_clear_color_group` `_ac_switch_color_group` `_bd_switch_color_group` `_take_piped`

#### ME合成、预置与Tally（59）

`virtualinputs_follow_preview` `_a_row` `_b_row` `_c_row`  
`_d_row` `_a_row_named_input` `_b_row_named_input` `_c_row_named_input`  
`_d_row_named_input` `_a_row_button` `_b_row_button` `_c_row_button`  
`_d_row_button` `_adjust_zoom` `_toggle_animate_zoom` `_zoom_speed_value`  
`_panx_speed_value` `_pany_speed_value` `_select_bkgd_mode` `_select_effect_mode`  
`_set_mix_effect_bin_index` `_set_mix_effect_bin_file` `_select_preset` `_copy_preset`  
`_paste_preset` `_delete_preset` `_set_liveset` `_select_dockpreset`  
`_load_compbin` `_save_compbin` `_delete_compbin` `_rename_compbin`  
`_open_compbin` `_close_compbin` `_cut_compbin` `_load_from_emem`  
`_save_to_emem` `_clear_emem` `_set_position` `_comp_preset_focus_select`  
`_comp_preset_select` `_comp_speed` `switcher_undo` `switcher_redo`  
`copy_main_to_previz` `copy_previz_to_main` `copy_me_to_previz` `copy_previz_to_me`  
`main_framebuffer_index` `v1_framebuffer_index` `v2_framebuffer_index` `v3_framebuffer_index`  
`v4_framebuffer_index` `v5_framebuffer_index` `v6_framebuffer_index` `v7_framebuffer_index`  
`v8_framebuffer_index` `program_tally` `preview_tally`

#### 录制、抓帧和分段（22）

`grab_still` `set_grab_destination` `record_toggle` `record_start`  
`record_start_and_chop` `record_start_and_chop_by_name` `record_replay` `record_replay_cs`  
`record_stop` `record_stop_index` `record_reset` `record_chop`  
`record_chop_noreplay` `record_filename` `record_setting` `record_chop_source` `replay_clip_duration` `replay_clip_speed`  
`replay_clip_destination` `record_add_export` `switcher_ui_bank` `switcher_surface_bank`

#### 调音、路由、色彩与键控（75）

`_volume` `_adjust_volume` `_mute` `_solo`  
`_skype_talkback` `_enable_noisegate` `_noisegate_level` `_enable_voiceisolation`  
`_voiceisolation_channel` `_audio_latency` `_follow` `_follow_sources`  
`_talk` `_name` `_enable_equalizer` `_enable_compressor`  
`_reset_equalizer` `_reset_compressor` `_pan_0` `_pan_1`  
`_eq_slider_0` `_eq_slider_1` `_eq_slider_2` `_eq_slider_3`  
`_eq_slider_4` `_eq_slider_5` `_eq_slider_6` `_gain_0`  
`_gain_1` `_gain_2` `_gain_3` `_gain_4`  
`_gain_5` `_gain_6` `_gain_7` `_accumulate_gain_0`  
`_accumulate_gain_1` `_routing_mask_0` `_routing_mask_1` `_routing_mask_2`  
`_routing_mask_3` `_cl_knob_0` `_cl_knob_1` `_cl_knob_2`  
`_cl_knob_3` `_cl_knob_4` `_use_video_name` `_hue`  
`_brightness` `_contrast` `_saturation` `_uoffset`  
`_voffset` `_ugain` `_vgain` `_roffset`  
`_goffset` `_boffset` `_rgain` `_ggain`  
`_bgain` `_red` `_green` `_blue`  
`_tolerance_c` `_tolerance_y` `_smoothness` `_is_lumakey`  
`_is_ultra` `_left` `crop_right` `crop_top`  
`crop_bottom` `crop_feathering` `crop_enabled`

#### 音画延时、调音预置与耳机（8）

`_audio_delay` `_video_delay` `audiomixer_solo` `audiomixer_save_to_emem`  
`audiomixer_load_from_emem` `audiomixer_restore_default_emem` `phones_adjust_volume` `phones_volume`

#### 推流、IP源、改名与抠像（27）

`streaming_toggle` `toggle_streaming_preset` `stream_setting` `skype_tally_onair_toggle`  
`switcher_begin_changes` `switcher_finish_and_send_changes` `display_version` `display_hardware_version`  
`set_router_mapping` `add_ip_camera` `video_set_ip_source` `audio_set_ip_source`  
`send_to_service` `me_pane_show` `me_pane_toggle` `switcher_toggle_livematte`  
`switcher_toggle_procamp` `_long_name` `_short_name` `_audio_name`  
`_comment` `_toggle_livematte` `_toggle_procamp` `_autocolor_is_enabled`  
`_autocolor_multicam_is_enabled` `_autocolor_listen_only_is_enabled` `_reset_procamp`

#### 包装数据DataLink（3）

`remove_datalink_key` `set_datalink` `datalink_set`

#### 宏、变量与请求（14）

`play_macro_byid` `play_macro_byname` `get_macroid_byname` `stop_all_macros`  
`stop_macro_byid` `stop_macro_byname` `continue_pausedmacro` `insert_pause_into_macro`  
`macro_is_enabled_byname` `macro_is_enabled_byid` `set_global_var` `set_local_var`  
`delete_global_var` `http_request`

#### 界面页签（22）

`show_ddr1_tab` `show_ddr2_tab` `show_ddr3_tab` `show_ddr4_tab`  
`show_gfx1_tab` `show_gfx2_tab` `show_sound_tab` `show_ptz_tab`  
`show_buffers_tab` `show_audiomixer` `show_livestory_tab` `show_v1_tab`  
`show_v2_tab` `show_v3_tab` `show_v4_tab` `show_v5_tab`  
`show_v6_tab` `show_v7_tab` `show_v8_tab` `show_previz_tab`  
`show_out1_tab` `show_out2_tab`

#### 输出交叉点（2）

`_crosspoint_source` `_output_source`

## 12 月 16 日离线复测

运行 `python3 tc_offline.py`，浏览器打开 http://127.0.0.1:18786/ 。此入口独立于语音测试台，仅收文字。没有麦克风、千问、真机连接或切出功能。每次发令重置台面，不能把上一次结果作为下一次初态。用 `python3 tc_offline.py test` 重跑统计。回归基线取自当天修改前的服务端代码，详见 TC2离线拦截明细.csv。复测不经过浏览器端口令改写。

测试模型以 12 月 15 日的一次快照为参考，主行 ME1、预监 ME2、CAM1 在 INPUT1，ME2 的 A/B/C/D 为 INPUT1、DDR1、DDR2、DDR4。没有假设效果槽 8 就是双窗。选择“ME2 左 A 右 B”才假设已在现场核实两个窗位。可分别试“ME2准备，左边DDR1右边一号机”“右窗换成输入二”“左右对调”。发生回读不符时已写的层可能保留，需复核。

### 节目前最少核实什么

| 项目 | 应核实并记录 | 现场可变项 |
|---|---|---|
| 节目与信号 | TC 会话、角色标签和物理输入的唯一对应，DDR 编号 | 具体嘉宾、素材，按现时标签重新查找 |
| 模板 | 模板名及版本、ME 编号、效果模式和槽号、左窗层、右窗层、背景及 KEY 保留层 | 窗内信号可替换，不能用槽号猜模板内容 |
| 画面 | 在 TC 内先保存合适的窗框、裁切、遮罩、位置、底图及叠加关系 | 换源后看实际预监，确认比例和人物构图 |
| 执行 | 允许改的层、互斥操作、可用备用 ME | 每条命令前核对当前 PGM、PVW、Tally、授权、转场，发送后逐层回读 |

本版登记保存在连接内，软件仅记录 ME、槽号和左右层。模板名、版本及画面几何需在 TC 上管理，同槽覆盖、重连或换节目要重新核对。按 A/B/C/D 改源无需左右窗登记，但会覆盖点名的层，层可能承载背景。使用两个视觉相同的模板做主备时，分别登记；只有明确提供两窗来源的完整配置才可自动准备另一台空闲 ME，单窗替换与对调不跨 ME 猜测。

下次实机先在空闲 ME 上改变一个与当前值不同的源，核对 TC 层值和画面，再复原。物理层成功后再测左右窗、同源拦截、换位与角色名。失败时保留输入原文、模板登记、写入前后各层读数、Tally 和时间。不要将模拟设备回显当成协议写入验证。

## 工作路径与启动

程序位于本仓库的 `Lab/` 目录。Mac 双击 `启动语音导播.command`，Windows 双击 `Start-Windows.cmd`。首次安装请在运行服务的 Python 环境执行 `python -m pip install -r requirements-live.txt`。启动器从 18786 查找可用版本，旧进程会顺延端口，以新打开的页面为准。服务仅监听本机，不连接 TC 真机。

## 真机按层改源与语音排查

“ME2 的 A 通道改成 DDR 一，ME2 的 B 通道改成摄像机 1”直接指定物理层，无需登记双窗，不动主 PGM/PVW，不启动 DDR。也可说“ME2 A层 DDR1，B层 CAM1”。一条指令限同一 ME，A/B 支持两种模式，C/D 要求读到效果模式与目标层。按 CAM 标签查实际机位。先校验整句、权限、Tally 和主行，再逐层写入回读。无法保证多层原子切换，异常请核对各层。仅真机入口支持。锁定后须恢复预监直送，不能把只读状态当成语音故障。

2026-12-17 恢复源码中保留的旧实时识别分支，关闭即时热词。松开提交音频，收到 completed 后关闭连接。分层改源使用独立能力标记。未找到 13 日完整快照。页面按首帧、松开至终稿、解析及设备往返显示耗时。录音库中的“流式复测”重放同一段 PCM，“录音复测”用普通录音转写，两者都不调用 TC。

## 语音使用

首次使用时展开“语音设置”，选择百炼地域，粘贴 API Key，点击“保存并启用”。保存只写入本机服务的内存，不会发起验证请求；密钥错误、模型权限不足或网络不通，会在实际语音调用时显示百炼返回的错误。服务重启后需重新填写，除非通过 `DASHSCOPE_API_KEY` 环境变量提供。

主按钮按住讲话，千问 qwen3-asr-flash-realtime 使用 16 kHz 单声道 PCM，每 64 ms 一块，松开后提交终稿。每句独立连接，收到转写完成即可提交本地解析。实时通道故障可点“浏览器听写”（依赖浏览器支持，可能走浏览器语音服务，无录音存档，使用本地规则），或“千问录音转写”（再次点击停止，WAV 提交 qwen3-asr-flash）。两种千问模式的录音保存在当前浏览器该端口下。旧端口录音需回原页面下载。

直接识别到“一号机准备”等明确、无需纠错的单步预监口令可自动送入模拟预监。模拟台其他动作需确认。浏览器听写和千问录音接口对听写结果的返回速度取决于浏览器及网络。实时听写失败时，请检查代理和网络连接。

## 处理链路

麦克风录音 → 千问语音识别 → 本地确定性口令解析 → 歧义/冲突拦截 → 单步预监或页面确认 → 模拟台状态更新。

## 模块说明

| 文件 | 职责 |
| --- | --- |
| `launcher.py` | 检查服务并在后台启动，等待健康检查后打开浏览器。 |
| `启动语音导播.command` / `Start-Windows.cmd` | Mac 与 Windows 启动入口。 |
| `server.py` | 本机 HTTP 服务；接收录音、调用百炼千问、解析指令和管理模拟台。API Key 仅保存在运行中的服务内存。 |
| `lab.html` | 语音采集、API 设置、原文和步骤展示、动作确认、模拟台、准确率记录及浏览器本地录音库。 |
| `agent.py` | 本地规则解析器和模拟状态机，负责信号别名、M/E、画面、包装、音频、联动、冲突检查。 |
| `live.py` | 千问实时听写、云端短口令补判。 |
| `qwen_api.py` | 百炼兼容 API 请求封装和清晰的网络/API 错误提示。 |
| `benchmark.py` / `results.csv` | 生成及保存 1000 条文本口令回归样本；用于检查规则解析，不代表语音识别准确率。 |
| `rundown.csv` | 演练节目串联单。 |
| `test_agent.py` | 本地解析器测试。 |
| `startup.log` / `service.log` | 启动及服务日志。 |

## API Key 与隐私

保存密钥时只传给本机服务，不请求阿里云，也不在页面回显。说话和点击录音复测时，音频会发送到所选地域的百炼服务，可能产生费用。清除按钮会清除当前服务内存中的密钥，不会撤销百炼控制台里的密钥。不要在共享电脑上留下 API Key。

若实际调用提示 `Connection refused`，先确认本机代理客户端正在运行。服务启动时会读取代理环境变量；代理重启或端口变化后，需重启导播服务并重新填写内存中的 API Key。HTTPS 证书校验错误时，应修复代理证书或系统信任链，不要关闭 TLS 校验。

## 当前边界

Mac 和 Windows 使用同一套浏览器录音、Python 服务和千问 API 路径，不依赖本机 Whisper。语音识别需要网络、正确地域、有效 API Key 及模型权限。TC 控制、真机状态回读、Tally 和不同机型兼容性仍未接入；当前所有切换和音频动作均为模拟。

## 节前准备与双视窗

在“节目信息表”核对节目名、默认 ME1–ME8、底板和人物线路。别名按线路填写，逗号分隔，保存写入本机 节目信息.json，旧候选作废。使用“流程跳到第5条”并确认可定位 C05。表内 45 个环节来自 rundown.csv，供核对和辅助理解，当前条目不会自行触发切播、调音或包装。姓名和基础线路由 signals.py 的 PEOPLE、NAMES 定义。演练数据把上海嘉宾临时指向 S 上海记者，如为不同人员须改绑并核对人名条。

两次互补的摆位合为一个双窗，按明确指定、预监双窗、最近确认双窗、默认、备用顺序选台。自动选择避开在播、联动占用和其他类型模板。沿用双窗保留原底板，口述背景优先。执行前核对分配明细。节目信息修改不会重写已有台面。

语音转写和语义分析是两次不同的处理。本地成功直接给候选。配置密钥后，文本或千问转写中符合条件的双窗语法失败会将原话、当前环节形式与内容、窗位表、预监、目标 ME 和命中的信号发给 qwen-flash。只接受两个已登记信号，方向必须与口述顺序一致，再由本地重新解析并等待确认。浏览器听写仅走本地解析。否定、在播保护和资源冲突不由模型放行。运行 python -m unittest 可检查口令库和模拟云端响应。

## TC2 局域网联调

启动时保持 Lab 和 Director 为同级目录。右侧 TC2 区输入设备 IPv4 和 HTTP 端口，点只读连接。设备需开启会话并允许本机访问自动化接口。读取 switcher 和 tally，核对 PGM、PVW 及 Tally 和实体台一致。若提示 HTTP 401/403，先核对设备访问设置，当前适配器没有实现账号认证。不要把密码填入 IP 栏。

初次只读试说“二号机准备”，核对返回 INPUT2。空闲彩排可选“仅预监”授权 120 秒，再说准备口令，在 12 秒内确认发送。核对实际 PVW 变化和 PGM 不变。需要测试切出时单独授权含主输出硬切，口令“切预监”，确认后背景硬切。Esc 撤销待发动作并锁定。写入后若无匹配回读，不自动重发，请核对设备。

设备信号表取自 Director/sources.json，改完要重启。前六路是样例，真实演播室需对照通道核实。真机支持查状态、预监、按 A/B/C/D 层号改源、已登记双窗的 A/B 配源、切出当前预监和停止。模拟调音及图文不下发。千问仅转写，预监可直送，切出需确认。语音密钥仅保存在当前进程，未配置时可以打字或使用受支持的浏览器听写。

### 断线恢复

Mac 使用 TC2联调.command 时保持终端开启，Control+C 退出新启动的前台服务。只读请求失败后清除待发动作和双窗登记，锁定写入。状态查询自动退避，最长间隔 3 秒，页面显示最新原因和连续失败次数。已发出的动作不会自动重发。恢复两次稳定回读后，在 TC2 专用启动页核对地址与画面，再点“恢复预监直送”。主输出权限不会恢复。双窗需重新登记。锁定期间的旧口令不会补发。

### 现场快速启动

Mac 双击 TC2联调.command，Windows 双击 TC2-LAN.cmd。启动器从 18779 起选择本机端口，新进程连接 `LAB_TC2` 指定地址、`LAB_TC2_PORT` 端口（当前 192.168.100.2:5952；5952 是 TriCaster 内置备用 HTTP/WebSocket API 端口）并启用预监直送。回读稳定后，可在空闲时点击“彩排 · 切出并恢复”。仅允许主、预监均在 INPUT1 至 INPUT6。依次从 INPUT2、INPUT1、INPUT3 选出一个与两行都不同的输入，送预监，硬切，短暂停留，再硬切，恢复原预监。各步检查硬件回读。发生异常或按 Esc 将停止后续操作，不会强行切回。此时请核对实体台。只核对两行信号，外部宏、跟随音频、媒体播放状态不会自动还原。成功步骤见页面和 service.log。

现场实测补充（10.80.39.209）

LivePanel 回读初始为 V1 / DDR1，预监 V2 后为 V1 / V2，Transition 选择 M/E 2 后为 V2 / V2，重新选择 M/E 1 后回到 V1 / DDR1。Tally 显示 input6、ddr1、v1 在播，ddr1 同时预监。现场验证了 LivePanel，尚未验证本机 shortcut 写入，不能将 Transition 等同背景 TAKE。若背景 TAKE 后没有按预期交换两行，程序停止并要求现场核对，绝不自动重发。

自动彩排增加 V1 / DDR1 初态，改用 V2 测试。可用「ME二准备」「M/E 2 准备」「合成二准备」「DDR一准备」等。INPUT1–16、DDR1–4、V1–8 支持编号。人物与机位关系沿用演练表，未经现场确认，请先使用编号。


### TC2 名称同步和免确认预监

使用 TC2 专用启动器新开页面。首次加载后确认显示“TC2 · 预监直送”。普通手工连接默认为只读。Esc 或“立即锁定”关闭直送，之后可用“仅预监”授权 120 秒。正常运行无需逐条确认准备动作。手动输入并点击“准备直送”也会真实改变主预监。语音用正常终稿，纠错猜测、录音复测及口令库示例不自动发送。主输出硬切仍需单独授权和确认。

从 shortcut_states 的 long_name、short_name、name 同步 CAM 编号。页面约每 3 秒刷新，也可点“同步名称”。按摄像机名称发令时重新读取，不使用失效的旧名称。只把完整 CAM1、CAM 01、Camera1、一号机等识别为机位，不能同时把相同名称赋给两个源。未命名的机位请直接使用“输入二准备”或“DDR一准备”。别名转移时清掉旧通道上的同名长短标签，等页面只有一个目标后再发令。真机按编号和 CAM 标签为准，主持人、上海嘉宾等角色须唯一匹配真机长短名称，节目角色也可显式绑定 CAM、INPUT 或 DDR，冲突时暂停。

现场 10.80.39.209 读得 input1_long_name=cam1、ddr1_long_name=DDR 1。经本机服务实际预监 INPUT1 并恢复 DDR2，主行保持 V1。这里只改变主切换台 B 行，没有发送播放、音频或 TAKE。须另外核对设备有无自定义宏响应预监事件。名字同步和预监直送需使用更新后的服务。


### TC2 双窗

“ME1准备”只选预监，不用报背景。需要改窗时，先在真机加载双窗效果，在“真机双窗”按现场模板登记实际左、右层，例如左 A 右 C。登记只在本次连接有效，效果槽号不能识别同槽内容被替换，手动重载模板后须重新核对。可从 A/B/C/D 中选两个不同层，未指定的层保持原样。不要把背景层登记成窗位。

“ME1准备，左边一号机，右边DDR1”按真机 CAM1 标签找信号。明确指定的 ME 在播或 Tally 不清时停止。只说“双视窗准备，左一号机右DDR1”优先预监中的已登记空闲 ME，再查节目默认和其它登记。仅预监直送或有效授权下的手动提交、语音终稿可配源。逐层发送并回读，非原子操作，操作期间避免手切；中断后核对已改层，不自动回滚。不会发 TAKE。

## TC2 的 M/E 控制范围（2026-12-16，tc2-replay3）

### 先看模式，再判断 A/B 的含义

- Mix 模式下 A、B 相当于这台子切换台的节目行和预监行。两行有信号并不产生左右双窗。
- Effect 模式下，效果可使用最多四个输入层。实际窗位、底图层、透明关系由效果及位置参数决定。A/B 不再以 Mix 方式互切。LiveSet 的推杆可控制虚拟镜头。
- “ME2准备”只把已有的 V2 送到主预监。无需报背景，也不加载模板。“ME2准备，左边一号机，右边播放器一”还要求软件知道哪个层是左窗。

### 这版真机入口的边界

| 操作 | 当前可用程度 | 限制或现场核验方式 |
|---|---|---|
| 回读主 PGM、PVW、Tally 和 CAM 标签 | 真机已读 | Tally 能辅助判断在播，不能推断画面几何 |
| ME1–8 整体送主预监 | 真机已接入，已回读 V1/V2 | 用“ME2准备”。其他编号未逐个实测 |
| 读取 A/B/C/D、效果状态与槽号 | ME1、ME2 已读 | 状态来自 shortcut_states。槽号不代表模板内容，也不能证明左右关系 |
| 登记实际左、右层，例如左 A 右 C | 软件本地功能 | 登记不改变 TC 画面。断线、重连或进程重启后需检查。同槽覆盖模板要重新登记 |
| 改两窗来源并送预监 | 已实现，模拟设备通过，真机换源待验 | 限已登记、未在播的 ME。来源为 INPUT1–16、DDR1–4 或唯一 CAM 对应的这些通道，不接受另一台 ME 作窗源。允许明确单窗替换及左右换位，不能同源。省略 ME 的局部修改限当前已登记的预监 |
| 主切换台硬切当前预监 | 已接入，独立授权并确认 | 会改变主 PGM。“切预监”不等于 ME 内部 TAKE |
| 按画面位置换底图、三四窗 | 真机未开放 | 指定物理层的配源不负责生成画面布局 |
| 选择或加载效果、切模式、调用模板预置 | 真机未开放 | 需在 TC 端先加载效果。登记只记录现有效果槽和顺序 |
| M/E 内 TAKE、AUTO、KEY 叠加、位置缩放、边框、LiveSet 镜头、合成嵌套 | 本项目真机未开放 | 台面功能依模式和模板变化，具体远控命令逐项验证 |
| LiveMatte 抠像、触发播放、调音及 AFV | 此双窗命令不控制 | 选 DDR1 只选信号，不发播放、定位或推声命令。设备已有自动逻辑仍可能生效 |

### 现场排查与验收

1. 查看主预监的实际画面。若左窗是一号机、右窗是播放器一，并且 A=INPUT1、B=DDR1，则在“真机双窗”选 ME2、左 A 右 B、登记窗位。反向布局就选左 B 右 A。若画面无法区分、只有单幅或存在额外叠层，先核对 TC 模板。
2. 重新发令。已相同的层会跳过写入，已在预监也不重复发送。出现登记提示表示本次没有发配源命令。
3. 验证实际写入须在离线彩排、确认 ME 不在播时，更换其中一路再复原。核对对应层值、实际窗位、其余层及主 PGM。仅看到输入值已相同不能判为写入通过。
4. 扩展控制时，用本机 Macro Editor 录制单个动作，核实 shortcut 和参数，再验证回读及画面。只读状态字段不能直接当成写命令。多条写入非原子操作，禁止在测试中手切上播。

参考 [TriCaster User Guide，第 16 章](https://downloads.newtek.com/LiveProductionSystems/TC2Elite/VizTCStudio.pdf#page=165) 与 [Automation and Integration Guide](https://cms.vizrt.com/wp-content/uploads/2025/12/Automation-and-Integration-Guide.pdf) 的 Finding Commands、HTTP 快捷指令和状态字典部分。项目实现见 tc_windows.py、tc_names.py、server.py 及 ../Director/tricaster.py。

## 2026-12-17 · 统一信号词典

从「节目信息表」维护节目、默认 ME、底板、附加叫法和人物的真机绑定。保存写入节目信息.json。真机绑定跟随本档节目，换设备或制作会话后请先在只读状态核对。模拟台使用节目角色，真机按实际回读，不假定主持人一定在 INPUT1。

| 发令 | 解析方式 |
|---|---|
| 一号机准备 | 真机查 CAM1，改名到 DDR1 后跟随 DDR1。输入一始终指 INPUT1 |
| 主持人准备 | 按名称，或把主持人绑定 CAM1、INPUT1 等。目标未回读或重名则暂停 |
| 双视窗准备，左边摄像机一，右边播放器一 | 真机选已登记且空闲的双窗。预监优先，再选默认和其他登记模板，保持背景。只选 DDR1，不启动播放 |
| ME2 A通道换主持人，B通道换一号播放器 | 直接改物理层。A、B 不推断为左右。读回目标层和主行，异常中止 |

- signals.py 管理通道、角色、节目别名、人物条、素材和标题。tc_names.py 读取 shortcut_states，通常每 3 秒刷新，超过 8 秒不再使用缓存名称。真机表列出适配器支持的 16 路 INPUT、4 路 DDR、8 路 ME。未读到名称不能证明设备存在或缺失。
- 真机双窗需先加载效果，核对槽号和左右层后登记，切换同槽模板也要重新登记。Tally、主输出、权限、会话版本和写后回读由本地控制器处理。多层修改可能部分完成，故障后核对实际画面。
- 本地未匹配且符合条件时，千问可收到原话、当前串联单条目、角色绑定、名称、模板、素材与包装计划，以及当前模式下的台面上下文。真机仅提取已返回的长短名、ME 模式、槽位、层路由、部分 DDR/GFX/DSK/Buffer 字段、PGM/PVW 和 Tally。未返回的播放列表、播出包装、音频或素材内容不作推断。建议必须使用已回读的候选，真机只显示建议，需要重新发令。模拟台建议经本地复核再确认。
- 双击启动语音导播.command 或 Start-Windows.cmd，使用新开页面。旧服务内存里的密钥不会迁移。测试命令为在 Lab 目录执行 python -m unittest discover。

## 财经彩排与真机边界

Mac 双击「财经彩排.command」一次，保持窗口打开。使用已装 NDI SDK 和 /usr/local/bin/python3 的 Pillow。12 路静音测试图 FS-LAB-TX01 至 TX12 为 640×360 10fps，三路预合成 FS-LAB-ME1 至 ME3 为 1080p 10fps。仅供封闭彩排。上次通道名称保存在 rehearsal/before.json，未备份视频路由。切勿将节目素材或真实人名当作测试图内容。

打开「彩排测试图」点击「在 TC2 查找测试源」。若发现为零，在 TC 的输入源选择器核对同一局域网 NDI 源。找不到时检查本机 NDI 网络接口和局域网访问。只看到名称不能证明有图。核实输入索引后可说“输入二换成测试图三”，仅允许本机 TX 图，保护在播和相邻通道。该接口尚未验证索引基准，建议先在 TC 选择器中逐路绑定同号源。没有证据时不猜测索引。语音选源发出后需以多画面为准。

带“模板”的合成口令只修改本机注册表、PNG 与运行中的预合成流。如“ME2 三视窗模板，左主持人中上海记者右深圳记者”“把 ME3 改成另一个双视窗”“ME3 撤人名条”。合成流使用本机测试卡，不包含 TC 摄像机画面。以 TC 的空闲输入接收合成流可以预览整版。原生 ME 需在 TC 的 Effect 模式选择支持足够输入层的效果，核实 A/B 或 A/B/C 顺序、背景层与定位，再登记双窗。三窗尚无原生登记。位置以 rehearsal/registry.json 中 1920×1080 的 x、y、宽、高为准。ME*-bg.png 为净底，ME*-names.png 为透明包装。姓名均为演示数据。切勿用测试图叠替真实人名。

## 2026-12-17 下午 · 彩排直控与 ME Effect 模式

真机测试阶段新增「彩排直控」开关（TC2 面板内，或 `POST /tc {op:"free", on:true|false}`）。开启后：明确口令/手动输入的预监、切出（`切预监`、`切二号机`）直接执行并回读主行，不再逐条确认；`tc_windows.prepare` 允许修改正在播出的 ME 的 A/B/C/D 层；`preview_now/take_now/cut_now` 只放宽「在播/授权/确认」检查，疑问、否定、歧义、信号未登记、模板槽指纹不符、模式不支持 C/D 层、回读不符等检查保持不变。`立即锁定`、Esc、断线、`fault` 都会关闭直控并作废待发动作。服务重启后直控默认关闭。验证：真机 `切预监` 将 PGM 由 INPUT5 切到 INPUT2、再切回 INPUT5（PVW 复原 V1），全程回读一致。

ME 模式切换：`/v1/shortcut?name=v{n}_select_effect_mode&value=true` 切到 Effect（回读 `v{n}_toggle_mix_effect_mode=true`），`v{n}_select_bkgd_mode&value=true` 切回 Mix。语音/文字口令「ME1切换到Effect模式」「ME二切到效果模式」「ME3切回Mix模式」，对应 `/tc {op:"meMode", me:"v1", mode:"effect"}`，写后轮询回读，切换会解除该 ME 的双窗登记。在播 ME 未开彩排直控时拒绝切换。真机已把 ME1、ME2、ME3 全部切到 Effect 并回读（PGM 保持 INPUT5）。

**关于内置测试信号发生器**：已核对本机 TC2（TriCaster 2 Elite，固件 8-1-230825）的 `/v1/dictionary` 全部 19 个键、`/v1/shortcut` 目录（`shortcuts_config`）与 `ndi_sources`：没有任何 test signal / pattern generator 的快捷指令或内置源，内置源只有 `Black`、`Silence` 和 TC 自身输出。因此无法通过自动化接口切换「内置 Test Signal Generator」；现有 `rehearsal/` 的本机测试卡 + NDI 预合成路径继续作为彩排测试信号来源（若要在 TC 原生输入里用内置测试图，需要在 TC 桌面输入配置面板手动选择，或确认该固件是否提供其它名称的内置源）。

ME 原生多窗模板仍需在 TC 的 Effect 模式里逐层设置位置/缩放/裁切/边框（`v1_a_position_x`、`v1_a_scale_all` 等细分指令）并人工核对画面；本轮只完成 Effect 模式切换与回读，未写入几何参数。

## 2026-12-17 15:40 · ME1–3 多窗模板实机建成 + 自然语言理解升级

**ME1–3 多窗模板（已写入真机并逐帧核对）**
- 新增 `Lab/tc_template.py`：从 `rehearsal/registry.json` 的 PNG 框计算 TC 参数。固件实测单位：`scale_x/scale_y` 是倍数（1.0=100%，不是 45.31 这样的百分数）；`position_x/position_y` 单位是半帧高 540px（`offset_px/540`），不是 ±20。`box_to_tc()` 已按此换算并加 `positioning_and_crop_enable=true`、`keep_aspectratio=false`、`_positioning_and_crop_reset`。
- ME1：Effect + A=INPUT1、B=INPUT2，左框 78,224,870,569 / 右框 972,224,870,569；ME2：Effect + A=INPUT1、B=INPUT2、C=INPUT3（原 C=DDR3 已改），三框 78,200,572,600 / 674,200,572,600 / 1270,200,572,600；ME3：Effect + A=INPUT4、B=INPUT6，左框 78,180,1036,640 / 右框 1138,250,704,500。
- 通过 LivePanel 视频 WebSocket `ws://<TC>/v1/video_notifications?name=output1` 抓帧核对：ME1/ME2/ME3 三个框的像素位置与 PNG 效果图一致（ME2 的 C 层为 INPUT3“Burst”测试图，画面本身近黑）。测试后已还原 PGM=INPUT4、PVW=INPUT6，ME1–3 保持 Effect 模式。`/tc {op:"template"}` 与页面「按 PNG 重建 ME1–3 多窗」按钮可重复执行。
- 背景装饰与名条（PNG 中的深色底、标题、白色人名条）尚未进入 TC；当前 ME 模板输出为黑底 + 三组定位窗口。需要的话可用 rehearsal 底板图片作 NDI 源/媒体层再叠加。

**自然语言理解（规则兜底层 + 大模型兜底）**
- `signals.word()`：支持 `m1`/`M一`/`艾美一`/`合成一` 等 ASR 变体归一为 `me1`。
- `tc_names.resolve()` 重写：支持「直接/马上/立刻/先/把……」等前后缀，支持「直接切北京嘉宾」「把北京嘉宾切出去」「把北京嘉宾放到预监」「ME1切出」「ME1上预监」以及裸目标词默认预监；保留疑问/否定拦截。
- 真机信号名（INPUT1–INPUT12 的中文长名：主持人/上海记者/…/北京嘉宾/…）直接可作为口令目标；`ME1准备` 在 ME1 模板就绪时直接送 PVW，无需再报左右窗（真机实测 PVW 由 INPUT6 → V1，PGM 未变）。
- 新增 `Lab/nlu.py`：本地规则未命中且属于「未匹配/未登记」时，用 `qwen-flash` 把口语改写成一条标准口令（JSON 受控、40 字内、拒绝多动作/疑问/否定），再由 `server._plan_once()` 用原确定性管线重新解析、重做全部设备校验后才发送；任何一步失败都报错不执行。无密钥或疑问/否定/条件/多动作不会调用模型；结果缓存 2 分钟。
- 说明：输入 1–11 当前已是 `Test Signal Generator (各测试图)`，输入 12 仍是 `Black`（LivePanel 的 `video_set_ip_source` 只对 NDI 源生效，测试信号发生器没有发现可用快捷指令；需在 TC 桌面齿轮→Input Source→Local→Test Signal Generator 手动点一次）。

**测试**：Lab 67 项（新增 `test_nlu.py` 6 项、`test_template.py` 2 项）全部通过。

### 2026-12-17 16:05 · 修正「ME1 双视窗准备，左窗X右窗Y」被拦

- 原因一：真机固件不回读 `v{n}_set_mix_effect_bin_index`，`tc_windows.fingerprint()` 返回 None，导致所有带左右窗的 ME 指令都报「未回读有效效果槽」。现在 Effect 已回读时用模板槽标记 `tpl`；`prepare()` 对 `rehearsal/registry.json` 的 ME1–3 模板按图层顺序（AB/ABC）自动登记，窗口数与模板层数一致才自动放行（ME2 三窗模板用「左右」两窗仍按旧规则拦截）。
- 原因二：`prepare()` 持有 `tc.io` 期间轮询线程无法刷新 `updated`，写入第一层回读后 `tc.ready()` 因超过 1.5 秒误判超时，触发「台面、Tally 或权限变化」并锁定。现在 `check()` 每次用刚读到的 `d.state()` 刷新 `tc.updated`。
- 真机验证：`ME一，双视窗准备，左窗北京嘉宾，右窗香港连线。` → 回读 `ME1 · 左 INPUT4 / 右 INPUT6 · 沿用背景 · 已在预监，PGM 未变`（ME1 行 A=INPUT4、B=INPUT6，PVW=V1，PGM=INPUT4，耗时约 1.85 秒）。

## 2026-12-28 16:10 · 真实语音口令修复：语气词/角色同义词/三视窗映射/整段复核终稿

- 双窗口令：`parse_windows` 去掉「好/嗯/呃/行/可以/请」等起手词与填充词，`好，准备双视窗，左边是 camera 一，右边是呃新加坡的专家。` 现解析为 `左 camera1 / 右 呃新加坡的专家`；`DeviceSignals` 支持角色后缀同义（`新加坡的专家 / 新加坡专家 / 新加坡的记者 → 新加坡记者 INPUT7`，`上海的专家 → 上海记者 INPUT2`）。
- 「三视窗准备」误走大模型被写成 `ME3准备` 的问题：新增 `tc_windows.parse_layout()`，按 `rehearsal/registry.json` 的模板层数映射——三视窗固定对应 3 层模板 **ME2**（不是 ME3），四视窗无模板时明确拒绝；`nlu` 增加 `_consistent()` 校验，LLM 把 N 视窗映射到层数不符的 ME（如三视窗→ME3）一律作废，也不许偷换原话里明确说出的 ME 编号。
- 大模型兜底上下文更完整：`device_context()` 增加 `templates`（各 ME 模板层数/输入）与最近 4 条口令；`nlu` 提示词补充「窗数≠ME 编号」「可纠正语音识别错字（如双十创≈双视窗）」，仍只在本地未命中时触发、改写结果必须重新走本地确定性管线校验。
- ASR：实时流只作低延迟草稿；松开后在页面用完整 16 kHz PCM 调 `/qwen`（`qwen3-asr-flash`，带导播词表/信号名系统上下文）做 **整段复核终稿**（3 秒超时，失败则回退实时终稿）。`/qwen` 系统上下文按 OpenAI 兼容数组 / 字符串 / 无上下文依次尝试，兼容服务端差异。
- 真机验证（192.168.100.2:5952）：口令「好，准备双视窗，左边是 camera 一，右边是呃新加坡的专家。」整句执行成功——当前预监为 ME3，写入 A=INPUT1、B=INPUT7，回读一致（PGM 保持 INPUT4）；「三视窗准备」「准备三视窗」只读解析为 `多视窗模板 · ME2`；「好，背双十创。」本地仍未命中（需整段复核终稿或大模型兜底，且服务需先填 API Key）。
- 测试：Lab 73 项（新增 `test_voice_phrases.py` 6 项）+ Director 18 项通过。

## 2026-12-28 16:35 · 流式草稿上屏、终稿并行复核、三视窗确认与延时联动

- 实时显示：说话过程中每收到实时草稿就更新输入框和状态行（“正在听写（实时草稿）”）；实时草稿到达前显示“已录 N 秒”计时，避免误以为没在工作。
- 速度：松开后「整段复核终稿」（qwen3-asr-flash + 导播词表上下文）与实时收尾**并行**发起，不再串行等待；复核未在 2.6 秒内返回则回退实时终稿。
- 三视窗：`三视窗准备` 的提示改为明确区分「已送预监」/「已在预监」（`tc_windows.prepare` 使用 `preview_now` 的变更结果）；真机复测 PVW 从 V3 切到 V2 并显示「ME2 · 已送预监，PGM 未变」。
- 延时联动（新增 `Lab/schedule.py`）：支持「切 X 之后 N 秒，依次执行步骤」——按 PGM 变化触发，延迟 N 秒后把每一步送进正常 `tc_action(plan)` 管线逐条校验执行（不直写设备）；支持「取消联动」；界面 TC 面板显示联动状态（等待切出 / 倒计时 / 执行中 / 已完成 / 失败），`/tc view` 返回 `schedule`。真机实测「切远程专家之后 2 秒，ME1准备」：切到 INPUT10 后 2 秒自动把预监送到 V1 并回读。
- 复合句「一会儿我会切远程专家，切远程专家之后五秒钟，把财经小编上到DSK一里面，然后作为包装上到右上角。」现在能解析出触发信号、延迟和两步动作，并明确报出：「把财经小编上到DSK一里面」与「作为包装上到右上角」尚未接入（DSK/包装角标定位未接入 TC2 控制）。已核对 TC2 当前 12 路信号名、文件浏览器（1692 条素材，无中文名）、DDR 列表、shortcut_states 与 macros_list：没有名为「财经小编」的信号/素材（最接近的是 INPUT9 财经小片）；`main_dsk1_select_named_input` 快捷指令可返回执行成功但回读不变，DSK 选择与右上角定位没有可用的 HTTP 控制路径。两步都不支持时联动不登记，避免假成功。
- 测试：Lab 77 项（新增 `test_schedule.py` 4 项）+ Director 18 项通过。

## 2026-12-28 16:45 · DSK1 显示/缩放/定位与「财经小编」纠错

- **语音纠错**：`DeviceSignals.resolve` 增加唯一一字之差模糊匹配（长度≥3 且候选唯一），「财经小编」自动解析为 `input9`（财经小片）；系统 ASR 上下文仍以信号名「财经小片」为准。
- **DSK 控制（Lab/dsk.py）**：支持主输出 DSK1–4；已实测固件要点：
  - `main_dsk1_select_named_input` 值需大写 `INPUT9`（小写不生效），回读 `main_dsk1_select_named_input=input9`；
  - `main_dsk1_take=true/false` 切入/关闭，淡入约 2 秒后 `take/value` 回读变化；
  - 定位器快捷键 `main_dsk1_positioning_and_crop_enable`、`main_dsk1_keep_aspectratio`、`main_dsk1_scale_x/_scale_y`（0.35=35%）、`main_dsk1_position_x/_position_y`（单位与 ME 层一致，px/540）可用；位置/缩放无 shortcut_states 回读，以 TC 画面为准（`main_dsk1_scale_reset` / `_positioning_and_crop_reset` 复位）。
- **语音口令**（需在 TC2 面板开启「彩排直控」，DSK 改动会影响主输出）：
  - 「把财经小片（或财经小编）上到 DSK1」→ 选源并切入（回读确认）；
  - 「DSK1 缩放到 35%」「DSK1 大小百分之三十」；
  - 「DSK1 放到右上角 / 左上角 / 右下角 / 左下角 / 居中」→ 默认作为包装 35% + 对应角（x=1.1, y=-0.606 为右上）；
  - 「DSK1 位置 x=1.0 y=-0.6」→ 直接指定位置；「关闭 DSK1」。
- **延时联动**：复合句「一会儿我会切远程专家，切远程专家之后五秒钟，把财经小编上到 DSK1 里面，然后作为包装上到右上角」现在两步都能解析支持（`财经小编→input9`、`作为包装上到右上角→DSK1 35% 右上`）；因含 DSK 操作，登记时会要求先开启「彩排直控」。
- **真机实测**：彩排直控下依次执行「把财经小编上到DSK一里面」→ DSK1 回读 input9/take=true，抓帧全屏青色画面；「DSK1缩放到35%」→ 画面缩到约 35%；「DSK1放到右上角」→ 抓帧确认缩放画面位于右上角；「关闭DSK1」→ 回读 take=false 画面恢复 INPUT4。测试后已关闭彩排直控。
- 测试：Lab 78 项 + Director 18 项通过。

## 2026-12-28 16:55 · 长句整段复核等待与「切上海记者…DSK1 右上角」联动解析

- 整段复核超时改为按录音长度动态计算（`min(8.5s, max(3.5s, 时长×1.1+1.6s))`，扣掉已等待时间，至少再等 2.4s）；此前长句 2.6s 固定超时会导致回退到实时草稿，出现「上海记者」被听成「新加坡专家」。
- `schedule.parse` 支持「一会儿我会切 X，然后呢，等我切出 X 之后，过五秒钟，把 A 作为 DSK1 的信号源，放在画面的右上角」：允许「之后，过五秒」与触发词重复、忽略起手句；无法确定触发信号（如 ASR 把触发词吞掉只剩「切出之后」）时返回 None，不乱猜。
- `dsk.parse` 支持「把 X 作为 DSK1 的信号源」以及省略 DSK 编号的后续步骤「放在画面的右上角 / 放到左上角…」（沿用上一步 DSK）；步骤拆分支持逗号后的「放在/放到/作为…」。
- 真机/只读验证：该句在彩排直控关闭时明确提示「该联动包含 DSK 操作，请先开启彩排直控再登记」；开启后登记触发=上海记者(INPUT2)、5 秒后 DSK1←INPUT9、35% 右上角。
- 测试：Lab 79 项通过。

## 2026-12-28 17:05 · DSK take 为翻转动作修复；联动第二步承接 DSK 修复

- **根因（第一次 DSK 上一会就下、第二次正常）**：真机 `main_dskN_take` 是**翻转（toggle）动作**而非置位，与写入值无关。实测：DSK 关闭时发 `take=true` → 约 1.8 秒淡入开启；已开启时再发 `take=true` → 约 1.6 秒淡出关闭；已关闭时发 `take=false` → 反而会开启。第一次执行时 DSK1 原本处于开启状态，`show` 又发了一次 take，把 DSK1 翻回关闭；第二次时 DSK1 已关，所以正常开启。
  - `dsk.apply('show')` 现在先回读 `take`：已开启时只切换信号、不再发 take（若切源导致意外关闭则补一次）；关闭时才发一次 take 打开。
  - `dsk.apply('hide')` 先回读，已关闭则返回「已是关闭状态，未重复发送」，不再盲发。
- **联动第二步失败修复**：执行联动时每步是独立重新解析的，之前「放在画面的右上角」拿不到上一步的 DSK 编号而报「请说明是哪个 DSK」。现在登记时按上下文把 DSK 步骤规范化为可独立执行的命令（`input7上到DSK1`、`DSK1放到右上角`、`DSK1缩放到35%` 等）存入 `exec_steps`，界面仍显示原话步骤；真机实测联动两步均成功（`DSK1 ← INPUT7 已切入并回读` + `DSK1 包装缩放 35.0% → 右上角`）。
- 自动执行遇到其它动作占用设备锁时，改为最多等待约 5 秒重试，不再立即判失败。
- 真机验证：DSK1 已开启时「把财经小片作为DSK1的信号源」→ 信号切到 INPUT9 且 `take` 保持 true（2.5 秒后仍开启）；「关闭DSK1」→ 回读 false；再次「关闭DSK1」→ 提示已是关闭状态且不会误开。测试后已恢复：DSK1 关闭、PGM=INPUT4、PVW=V2、彩排直控关闭。
- 测试：Lab 80 项 + Director 18 项通过。

## 2026-12-28 17:15 · 纯延时任务、DS 简写、切掉/下掉关闭词与「切出之后」承前指代

- `dsk.parse`：DSK 编号支持口语简写 `DS1` / `DS 一`（与 DSK1 等价）；关闭词增加「下掉 / 切掉 / 收掉 / 切走 / 撤走」，`三秒之后把DSK一下掉` 与 LLM 改写「DSK1切掉」都能识别为 hide。
- `schedule.parse_timer`：新增**纯延时任务**（无信号触发）：「三秒之后把DSK一下掉」→ 3 秒后执行关闭 DSK1；`/tc plan` 登记后由 tick 计时执行，界面显示「延时 #N：3s 后 → …」，可「取消联动」。含 DSK 的延时任务同样要求先开「彩排直控」。
- `schedule.parse`：支持**承前指代**——先说了「切新加坡记者」，后面只说「切出之后，呃，三秒钟之后…」时，从同一句前文取最近的切出目标作为触发；新增忽略 filler「呃/嗯/额」；「三秒钟之后」也识别为延迟。
- 真机只读验证：
  - `三秒之后把DSK一下掉。` → 提示「该延时任务包含 DSK 操作…请先开启彩排直控再登记」；
  - `一会儿我会切新加坡记者，然后切出之后，呃，三秒钟之后把行情图表作为 DS 一的信号源，放在画面的右上角。` → 解析为 触发 新加坡记者(INPUT7)、延迟 3 秒、步骤「行情图表作为DS1信号源」→「放在画面右上角」；同样因 DSK 要求先开彩排直控；`DSK1切掉` 也识别为关闭 DSK1。
- 测试：Lab 82 项 + Director 18 项通过。

---

## 2026-12-30：音频 / 播放器 / 转场 / 包装素材 + 节目总控 `/console` + 语料评测 + 真机演练台

### 新增能力（真机 HTTP 5952，已验证写入与回读）
- **音频混音** `Lab/audio.py`：`<通道>音量加/减N分贝`、`<通道>音量调到-N`、`<通道>静音/解除静音`、`<通道>独听`、`取消所有独听`、状态问答；支
  持 input（信号名/别名，如 主持人、上海记者、财经小片）、`主输出`、`辅助1-4`、`播放器1-4`、`图形1-2`、`输入N`、`ME1-8`。音量单位 dB，
  写入后等 `shortcut_states` 回读（约 1.6 秒）不一致即报错；`声音太小了/太大了` 按语义方向 ±2 dB；写操作需彩排直控。
- **播放器 DDR / GFX** `Lab/media.py`：`播放器一播放`、`播放器一播放片花一`、`播放器一播放第2条`、`停止/暂停/下一条/上一条/循环/自动播放/选第N条/状态`。
  素材点播用 `ddrN_play_file`（必须 `path` 与 `index` 作为独立查询参数，已验证）；素材名绑定在 `program_info.json` 的 `media`。
- **转场 / 切换** `Lab/transition.py`：`淡入淡出转场`、`用上次非淡入淡出转场`、`下一个/上一个转场`、`转场预设N`、`快速/中速/慢速转场`、
  `转场时长N秒`、`自动转场`、`硬切`、`切黑/恢复画面`、`反向转场`，以及 `ME1自动转场 / ME1硬切 / ME1淡入淡出转场`。Fade/非Fade/FTB/自动/硬切有回读。
- **DSK 组合口语**：`把财经小片作为DSK1的信号源，放在右上角` 一条口令完成选源+切入+缩放定位（`dsk.py`）。
- **包装测试素材** `Lab/gen_assets.py`（用系统 `python3` 运行，需 Pillow）：生成 20 张 1920×1080 中文素材到 `Lab/packaging/`：
  标题01–06、人名条01–07、角标01–03（透明底 PNG，可作 DSK 包装），片花01–04（1920×1080 测试卡，作 DDR 素材）；清单在 `packaging/manifest.json`。
  需把 `packaging/` 下四类 PNG 拷到 TC 的 `D:\Media\Packaging\`（或用 TC 能访问的共享目录），在 `/console` 绑定路径后即可语音点播/叠加。
- **节目单一数据源** `Lab/program_info.py` → `Lab/program_info.json`：节目名/副标题、DDR 素材绑定、热词增删、别名；热词＝指令词＋TC 信号名＋
  节目名＋播放器素材＋测试素材序号/名称＋手动词，`/qwen` 整段复核的 system context 直接读它，改一次三处生效（解析别名 / ASR 上下文 / 总控页）。
- **节目总控页** `http://127.0.0.1:18778/console`（`Lab/console.html`，数据接口 `GET /console/data`、`POST /console/info`）：节目名可编辑保存、
  12 路信号卡（PGM/PVW/Tally、预监/切出、改名）、PGM/PVW 大字监看、ME 模板（送预监/Effect/Mix/重建）、DSK 包装（选源上屏/下掉/角位/缩放）、
  音频推子/静音/独听、DDR 播放与素材绑定、转场按钮、测试素材库、热词启停与追加、最近动作日志。页面动作与语音走同一个 `/tc plan` 链路。

### 语料、评测与演练
- `Lab/corpus_gen.py`：生成 2626 条口令（信号 646 / 视窗 83 / DSK 276 / 音频 1161 / 播放器 174 / 转场 92 / 联动 81 / 改名 63 / 安全 30 / NLU 20），
  写入 `Lab/corpus/corpus.jsonl`，按模板组切分 dev/reg/blind。
- `Lab/eval_corpus.py`：离线评测（不含 20 条 NLU），输出 `Lab/corpus/eval_report.json`；当前 2606/2606 = 100%（模板语料，真人盲测仍待录音）。
- `Lab/drill.py`：真机演练台。快照基线 → 125 条真实 `/tc plan`（与语音同一链路）→ 回读断言 → 自动还原 PGM/PVW、DSK、ME 层、音频、转场、DDR，
  并关闭彩排直控；结果 `Lab/drill_report.json`。
- `Lab/tc_probe.py`：TC 状态读取/写入小工具；`Lab/labclient.py`：本地服务客户端。

### 运行
```bash
cd Lab
./.venv/bin/python -m unittest          # 91 项测试
python3 corpus_gen.py && ./.venv/bin/python eval_corpus.py
./.venv/bin/python drill.py             # 真机演练（约 4–5 分钟，自动还原）
python3 gen_assets.py                   # 重新生成测试包装素材
```
