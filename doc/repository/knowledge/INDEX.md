# 知识库索引 INDEX

最后验证: 2026-10-09 | 分支: main

## modules

| 模块 | 关键词 | 代码路径 | 知识文件 |
|---|---|---|---|
| 退出与升级事务协调 | shutdown, 在途事务, pending, 安全退出, 安装弹窗 | core/routing_shutdown.py, api.py, main.py, core/windows_desktop.py, build_lifecycle.py, installer/CXVPNTools.iss | modules/代理控制与运行状态.md, common/打包与分发.md |
| VPN 手工顺序 | 拖拽排序, vpn_order, 总览, 顺序保存 | ui/vpn_order.js, ui/app.js, core/config.py, core/config_maintenance.py, api.py | modules/CXVPNTools.md |
| 业务域名独立代理出口 | ChatGPT, GitHub, Claude, 业务规则集, proxy_outbounds, business_rules, 固定节点, 排除域名, schema10 | core/routing_business.py, core/routing.py, core/config_maintenance.py, ui/routing_business.js, ui/routing.js, ui/proxy.js, ui/routing_activity.js | modules/业务域名独立代理出口.md |
| 节点国家与地区识别 | 全球国家列表, 地区, 节点筛选, 地区搜索, 快捷筛选, 旗帜, ISO代码, OTHER, 智能优选 | ui/routing_regions.json, ui/routing_regions.js, ui/routing_nodes.js, ui/routing_region_picker.js, ui/routing.js, ui/style.css, core/routing_auto_policy.py, scripts/generate_routing_regions.py | modules/节点国家与地区识别.md |
| 2FA 账号管理 | 2FA, TOTP, DPAPI, 二维码, cx2fa, 加密备份, Google Authenticator, otpauth-migration, 拖拽排序, 官方图标 | core/two_factor.py, core/two_factor_api.py, core/two_factor_backup.py, core/two_factor_qr.py, core/two_factor_migration.py, ui/two_factor.js, ui/two_factor_order.js, ui/two_factor_brands.js, ui/two_factor.css, ui/icons/brands/ | modules/2FA账号管理.md |
| 网页快开与自动登录 | 网页快开, web_quick, 收藏夹, 拖入文件夹, 面包屑拖出, favicon, has_favicon, schema7, 自动登录, iFort, JumpServer, GitLab, 多平台, Edge 扩展, Native Messaging, 命名管道, DPAPI, CX Toolkit | core/web_quick.py, core/web_quick_api.py, core/web_quick_favicon.py, core/web_quick_login.py, core/edge_window.py, core/web_quick_pipe.py, core/web_quick_host.py, core/dpapi.py, core/state_store.py, main.py, api.py, extension/, ui/web_quick.js, ui/web_quick.css, ui/two_factor_order.js, build.py, installer/CXVPNTools.iss | modules/网页快开与自动登录.md |
| VPN 目标路由自动维护 | VPN, DNS, 首次访问, fake-IP, 路由租约, Named Pipe, 路由恢复, 核心定制, 未连接物理直连, TCP超时回退, physical_fallback, 实际出口, VPN服务器解析, 断网重连, 628 | core/routing.py, routing-service/src/vpn_route_os.rs, routing-service/src/vpn_routes.rs, routing-service/src/vpn_route_ipc.rs, routing-service/src/core_job.rs, patches/mihomo/, build_mihomo.py | modules/VPN目标路由自动维护.md |
| 本地状态事务与恢复 | SQLite, WAL, 强杀恢复, 节点丢失, 批次, 配置版本, 兼容导出, MSIX重定向, 单一用户数据 | core/state_store.py, core/config.py, core/app_paths.py, core/desktop_runtime.py, core/storage_probe.py, core/subscription_store.py, core/routing_tasks.py, core/routing_speedtest.py, main.py, api.py, ui/routing.js | modules/本地状态事务与恢复.md |
| 代理控制与运行状态 | 代理开关慢, 节点切换, 待机核心, fast_toggle_ready, 配置版本, 路由锁, IPC超时, 回读, UDP拒绝兜底核验, 后台快照, 测速渲染, 订阅更新调度, 自动物理出口, 网卡切换 | api.py, core/routing.py, core/routing_protection.py, core/routing_api_tasks.py, core/routing_tasks.py, core/routing_environment.py, core/routing_service.py, core/routing_network.py, core/pipe_io.py, core/routing_speedtest.py, core/routing_updates.py, ui/proxy.js, ui/routing.js, routing-service/src/ | modules/代理控制与运行状态.md |
| CXVPNTools | pywebview, WinForms, worker, vpn_service, 版本化状态流, wait_ui_state, 网络出口, IP, 总览, 全屏, 响应式布局, 续期, 开机自启, 系统托盘, 主窗口位置, window_placement, 窗口尺寸, 最大化恢复, 便携EXE, config, 软件版本, APP_VERSION, 发行构建 | main.py, api.py, core/ui_state_stream.py, core/ip_info.py, core/windows_desktop.py, core/config.py, core/, ui/, tests/test_ui_responsive.js, core/version.py, core/app_update.py, build.py, build_protected.py, build_release.py, installer/build_installer.ps1 | modules/CXVPNTools.md |
| 系统代理残留清扫 | 系统代理残留, proxy_guard, ProxyEnable, 脏标记, 开机自检, 关机清扫, CloseReason, 本地代理端口无人监听 | core/proxy_guard.py, api.py, core/windows_desktop.py, main.py | modules/系统代理残留清扫.md |
| WebView2 缓存新鲜度保障 | pywebview, bottle, static_file, no-cache, WebView2, embed, Network.setCacheDisabled, 启发式缓存, 固定端口 42001, 版本标记 | core/ui_cache.py, core/browser_win.py, main.py, tests/test_ui_cache.py | modules/WebView2缓存新鲜度保障.md |
| 内嵌浏览器画布停放 | NativeBrowser, set_visible, parked, _layout, bring_to_front, browser_set_visible, TabStop, ClientSize, goToPage, _ensure_page_visible, SW_SHOWNA, _ui_bounded, 停放, 不切页, 冷隐藏, 最小化, 原生输入 | core/browser_win.py, api.py, ui/app.js, core/worker.py | modules/内嵌浏览器画布停放.md |
| Codex 代理与模型传输配置 | CODEX_HOME, config.toml, state_5.sqlite, rollout, 历史任务, mixed_port, 手动启停, 导航隐藏, WSS, HTTPS/SSE, 自定义 API, API Key, experimental_bearer_token, supports_websockets, model_provider, Provider, 快照恢复, TOML 原子写入, OpenAI.Codex, MSIX, 重启 Codex | core/codex_proxy.py, core/codex_runtime.py, core/codex_session_provider.py, api.py, ui/index.html, ui/app.js | modules/Codex代理配置同步.md |
| Windows 统一域名分流 | 网络代理, 快速开关, 系统代理快切, 订阅, 节点, 智能优选, 地区故障转移, 仅故障切换, 延迟容差百分比, 首选节点, 线路关键词, 规则, 本地规则包, rule-packs, 连接, 核心日志, system-proxy, Proxy Guard, routing schema, 节点测速, 手动选点, 节点筛选, 节点排序, 节点定位, 焦点边框, 订阅流量, 套餐到期, WebSocket, 后端遥测中继, 版本化等待, 实时流量, 速率趋势, 悬停查看, 查看快照, Mihomo, Named Pipe, Windows Service, TUN, DNS分层, DNS高级模式, nameserver-policy, proxy-provider, Windows VPN, Clash Verge Rev, 常驻核心, mixed-port, 订阅引导, 系统代理绕过, 配置导入, 配置导出, 文件选择, 托盘快捷操作, 全局快捷键, 轻量模式 | core/routing.py, core/routing_auto_policy.py, core/config_maintenance.py, core/mihomo_telemetry.py, core/mihomo_activity.py, core/routing_rules.py, core/routing_service.py, core/ui_state_stream.py, core/windows_desktop.py, routing-service/, core/routing_speedtest.py, core/routing_selection.py, core/routing_updates.py, core/subscription_store.py, rule-packs/, api.py, main.py, ui/app.js, ui/proxy.js, ui/routing.js, ui/style.css, ui/routing_rules.css, ui/routing_workspace.js, ui/routing_activity.js, ui/routing_nodes.js, ui/routing_telemetry.js, runtime/routing/, build.py, build_protected.py, build_runtime.py | modules/Windows统一域名分流.md |

## common

| 主题 | 关键词 | 知识文件 |
|---|---|---|
| 短信验证码捕获 | wpndatabase.db, Phone Link, iPhone 快捷指令, IMAP, 邮箱授权码, toast XML, FILETIME | common/Windows短信验证码捕获.md |
| 超星图标点选验证码 | sprite, iconclick, VLM, 点选坐标, Referer | common/超星图标点选验证码识别.md |
| 授权页点选识别与接续 | textclick_v2、汉字点选、通用点选、视觉模型、未知题型、短信接续、core/captcha_text.py、core/captcha_generic.py、core/site_verification.py | common/授权页人工验证.md |
| 超星滑块验证码 | slider_v2, slide_rotate_v2, handle_slider, handle_rotate, solve_offset, RotateSolver, drag_slider, drag_rotate, bring_to_front, Input.dispatchMouseEvent, 题型切换, 冷隐藏, _ensure_page_visible, SW_SHOWNA, core/captcha_slider.py, core/captcha_rotate.py, core/browser_win.py | common/超星滑块验证码.md |
| Windows VPN 凭据 | RasDialW, RasSetCredentials, RasSetEapUserData, RASEAPF_NonInteractive, EAP-MSCHAPv2, rasdial, 691, 703, Get-VpnConnection, 事件日志 | common/Windows-VPN凭据与RAS-API.md |
| 打包与分发 | 打包, 分发, 内容缓存, build_release.py, build_nuitka_cache.py, core/app_update.py, installer/, Inno Setup, 轻量安装包, 共享依赖, WebView2, 升级守护, 签名校验, 离线依赖 | common/打包与分发.md |
| Git 仓库管理 | Git, GitHub, gitignore, 敏感配置, 构建产物, 运行时二进制 | common/Git仓库管理.md |
