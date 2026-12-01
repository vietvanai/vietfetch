# FlowDown — Product & Engineering Specification v0.1

**Trạng thái:** thiết kế và prototype UI; chưa có download engine hay installer. Tên FlowDown là tên tạm; cần kiểm tra thương hiệu trước khi phát hành. Mọi số liệu hiển thị trong prototype là dữ liệu mô phỏng. Tài liệu này mô tả kiến trúc đề xuất, chưa phải tính năng đã triển khai.

## 1. Phạm vi
Windows 10/11 x64, ARM64; macOS 13+ Apple Silicon/Intel (mục tiêu cần kiểm thử). Local-first; không tài khoản; tiếng Việt/Anh; theme hệ thống, sáng, tối. Không quảng cáo/telemetry mặc định. Chỉ tải nội dung có quyền lưu; không vượt DRM, paywall hoặc quyền truy cập.

## 2. Kiến trúc được chọn
- Tauri 2 + React/TypeScript: UI desktop, system tray, file picker, notifications, native menus, shortcuts; Windows WebView2, macOS WKWebView.
- Rust + Tokio + reqwest: engine HTTP(S), async workers, scheduler, retries, adaptive connections. Không cho renderer gọi shell tùy ý; quyền Tauri tối thiểu.
- SQLite (WAL, migration, transaction): task metadata, queues, segments, schedules, settings. Secrets: OS Keychain/Credential Manager; URL chứa token được bảo vệ và không đưa vào log/export.
- Native messaging host: extension Chrome/Edge/Brave/Firefox, chỉ nhận message từ extension IDs đã đăng ký, giới hạn kích thước và schema, yêu cầu xác nhận, không mở cổng mạng công khai. Cookie/auth là tùy chọn từng task, giới hạn origin, không tự chuyển qua host khác hoặc HTTPS->HTTP.
- One source tree, CI matrix Windows/macOS, engine + UI chung. Native adapters riêng: install/registration, file reveal, credentials, notifications, app lifecycle. Khởi chạy lại khôi phục state từ SQLite và đối chiếu partial files.

```text
Browser extension -> Native messaging host -> Local IPC (authenticated)
                                              |
Desktop UI -> Tauri commands/events -> Task service / Scheduler
                                              |
                                     HTTP download engine
                                              |
                                  SQLite + partial files
                                              |
                                  Verified final file
```

## 3. Modules / milestones
| Module | Release | Acceptance |
|---|---|---|
| Add URL + destination | MVP | Validate HTTP(S); detect suggested name, file size, duplicates; prompt on collision |
| Task lifecycle | MVP | Start/stop/resume/retry, cancel preserves partial by default, remove list distinct from delete file |
| Segmented downloads | MVP | Default 4 connections, configurable cap initially 16, fall back to one stream, never exceed server limits |
| Persistence & integrity | MVP | Restart recovers completed ranges safely; optional SHA-256; atomic finalization |
| Queue & bandwidth | MVP | Concurrent jobs default 3, per-host limit, global/per-task speed cap, priority |
| Refresh URL | MVP | Match same content identity; no blind append; confirmation + strong validator checks |
| Batch URL | MVP | Preview expansion; reject invalid URL; avoid duplicate names; user confirms destination |
| Scheduler | Phase 2 | Daily/weekly windows incl. midnight; timezone/DST handling, missed-window policy, sleep/wake handling |
| Browser handoff | Phase 2 | Chrome/Edge/Brave/Firefox; explicit user opt-in, per-site exclusion, native host registration |
| Category, backup & restore, CLI | Phase 2 | Export sanitized manifest, no credentials; import preview; CLI flowdown add/list/pause/resume |
| Site grabber | Phase 3 | Discover ordinary linked files user can access; filter and preview; rate limit |
| Authorized media/torrent | Phase 3 (optional) | License/compliance review, explicit enablement; no DRM bypass |

## 4. Engine correctness
1. Parse URL and filename; deny non-HTTP(S) or URL userinfo. Sanitize path, reserved Windows names, separators, traversal, symlinks, length; never silently overwrite. Probe via HEAD or GET range 0-0 if needed; don't assume HEAD or Accept-Ranges suffices.
2. Capture length, strong ETag (if present), Last-Modified and response identity. Request identity encoding for byte ranges. Validate HTTP 206 and exact Content-Range for each segment. If range unsupported or a ranged request returns 200, do not append; switch safely to a fresh single stream after user-visible decision as appropriate.
3. Store disjoint range progress and durable checkpoint after flush. On resume, use strong ETag / If-Range where possible; validate remote content and local partial size. Weak/missing validators require conservative restart or independent trusted hash verification; matching filename/size alone is not enough. A 416 response triggers range revalidation, not blind completion.
4. Adaptive scheduling: start small; per-host limit; exponentially backed-off retries with jitter; honor Retry-After on 429/503; reduce parallelism when throttled. 401/403 triggers auth/link renewal, not unlimited retry. User can pause/cancel; no background restart against user intent.
5. Enforce disk-space checks, safe file paths, bounded memory, per-task atomic state, no automatic overwrite. Merge segments in range order, verify length and optional expected SHA-256, fsync as supported, atomically rename in same volume. Failed verification preserves partial safely and marks error. No checksum provided means report length verified only, not cryptographic verification.
6. State: queued -> probing -> downloading -> verifying -> completed; downloading -> pausing -> paused -> probing; any running state -> error or needs_link; cancellation distinguished from removal. Restart converts interrupted active states into recovery; reconciliation must not trust DB progress alone.

## 5. Data model (proposed)
- downloads(id, source_secret_ref, display_name, target_path, tmp_path, queue_id, state, total_bytes, downloaded_bytes, validator, expected_sha256, error_code, created_at, updated_at)
- segments(download_id, start_byte, end_byte, committed_bytes, partial_path, state)
- queues(id, name, priority, max_active, speed_limit, enabled)
- schedules(id, queue_id, days, start_local, end_local, timezone, enabled, missed_window_policy)
- settings(key, value, updated_at); task_events(download_id, timestamp, event, redacted_detail)
- Unique destination reservation per task; foreign keys; versioned migrations; DB backup without credential material.

## 6. UI/UX specification
Desktop-first; sidebar Library (All/Active/Paused/Completed/Needs attention), queues, scheduler, settings, integration. Toolbar contextual actions and search. Main table: file name, status, progress, size, speed, ETA. Detail pane: destination, status reason, server range support, per-segment progress, retries, validation. Add URL dialog shows filename/destination/queue, preview and conflict choice before starting. Batch dialog expands numbered patterns and shows count before confirmation. Clear difference between remove record and delete local file; destructive action confirms target. Real app adds keyboard navigation, multi-select, drag drop (button alternative), open file/reveal, sorting, system shortcuts, progress events throttled to 4-10 Hz, virtual list for very large histories.

Design tokens: primary #087B72 (light), #66D5C4 (dark); surface #FFFFFF/#172326; background #F7F9FA/#111A1C; text #17292C/#E6EFEF. OS system font (Segoe UI / SF), base 14px desktop, 4/8px spacing, consistent outline icons, visible focus. No animation except useful state changes; respect OS reduced motion. Platform-native titlebar and dialogs; UI content consistent across OS. Real app must be checked with VoiceOver/Narrator, high contrast, keyboard and large text.

## 7. Platform & delivery
| Platform | Build | Release checks |
|---|---|---|
| Windows x64/ARM64 | Native Windows CI, NSIS .exe / MSI; portable later | Authenticode signing, WebView2 prerequisites, install/uninstall, SmartScreen/SAC |
| macOS arm64/x64 | Native macOS CI, universal app when all dependencies support both | Developer ID signing, hardened runtime, notarization + stapling, Gatekeeper, DMG install |
Use reproducible versioned releases and artifact SHA-256; verify update signatures, allow rollback policy, no silent overwrite of user data. No signing certificates are available in this design stage. Do not claim installers are built or signed.

## 8. QA gate before a beta release
- HTTP fixtures: 200/no range, 206, 416, wrong Content-Range, changing ETag, truncated responses, redirect across origin, 429/503, auth expiry, unknown length, corrupted hash.
- Restart/pause during every state; disconnect/reconnect; disk full; filesystem permission denied; existing target; cross-volume path; filename/path traversal; >4GB files.
- Queue ordering, limits, retry cancellation, time crossing midnight, DST, sleep/wake, system clock changes. No shutdown/sleep unless explicitly enabled.
- Browser extension spoofed sender, invalid messages, overlong input, origin changes, missing native host, user permission/revocation.
- UI: light/dark, keyboard-only, localization, long filenames, thousands of tasks, scaling 100–200%, screen readers on real devices.
- Release: verify hashes, signatures, clean install/upgrade/uninstall on each supported OS/architecture. Performance test with local controlled servers; don't promise fixed speed multiplier.

## 9. Prototype notes
Open FlowDown_Prototype.html in a browser. No external assets, network requests, disk writes, actual downloads or OS integration. Add URL, batch preview, pause/resume, search/filter, refresh link, schedule and settings dialogs simulate state for one session. Theme toggle supports light/dark. No persistence across reload. Browser integration is explanatory only. Prototype is not a native app; technical design specifies the next implementation stage. Sample data are not real downloads.

## References
- Nexonic guide: https://github.com/nexonic-technologies/nexonic-download-manager/blob/main/docs/HELP.md
- Nexonic project: https://nexonictechnologies.com/project/ndm/
- Tauri distribution: https://v2.tauri.app/distribute/
