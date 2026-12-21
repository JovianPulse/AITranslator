# 愛翻譯（AI 翻譯）版本管理

## 原則：各平台獨立版本號，共用規格版本

六版成熟度不同，不強制同一個版本號；用共用規格版本表示功能同步基準。

| 平台 | 目錄 | 目前版本 | Tag | Release 資產 |
|---|---|---|---|---|
| Android App | `apps/android` | 1.6.19（分 ABI，versionCode 391–394） | `android-v1.6.19` | `AITranslator-android-v1.6.19-<abi>.apk` |
| Windows 本地版 | `apps/windows` | 1.6.7 preview | `windows-v1.6.7` | `AITranslator-windows-v1.6.7.zip` |
| 瀏覽器插件 | `apps/extension` | 0.7.2 | `extension-v0.7.2` | `AITranslator-extension-v0.7.2.zip` / `.xpi`（未簽章） |
| iOS 原型 | `apps/ios` | 0.4.1（未簽章） | `ios-v0.4.1` | `AITranslator-ios-v0.4.1-unsigned.ipa`＋模擬器 zip |
| macOS 版 | `apps/macos` | 0.1.1（ad-hoc 簽章、未公證） | `macos-v0.1.1` | `AITranslator-macos-v0.1.1-universal.dmg`＋`.app.zip` |
| 空間版 | Muse artifact（不在 repo） | space-2026.12.21.17 | 無 tag | 空間內部署，版號顯示於空間內 |
| 共用規格 | `shared` | spec 1.0（建議） | 不單獨發 Release | 字幕格式、診斷欄位、串流 API 協定 |

## 版本號規則（SemVer）

- Patch（1.5.9 → 1.5.10）：修 bug，不加功能。
- Minor（1.5.9 → 1.6.0）：加功能，向後相容。
- Major（1.x → 2.0.0）：不相容變更，例如串流 API 協定、設定格式改版。
- Android 另外維護 `versionCode`，每次發佈必須遞增，不可重用。
- 共用規格改版時，六版在各自下一次發佈時註明支援的 spec 版本；協定不相容才升 major。

## 分支與發佈流程

1. 只用一條 `main` 主線；功能開發用短期分支，合併後刪除。不為各平台開長期分支，避免六版分叉。
2. 每版在自己目錄維護單一版本來源（Android：`build.gradle` 的 versionName/versionCode；Windows／插件／空間：`VERSION` 檔或 manifest），workflow 讀它打包，檔名帶版本號。
3. 一般 push 到 `main`：只建置＋上傳 Actions artifact（測試用，會過期），不發 Release。
4. 正式發佈：推該平台 tag（例如 `android-v1.5.9`），workflow 建置後自動建立 GitHub Release 並附打包檔；tag 版本必須與程式內版本一致，不一致就讓 workflow 失敗。
5. GitHub 的「Latest release」只會標一個，所以根目錄 README 維護版本對照表，連到各平台最新 Release。
6. 每版維護自己的 `CHANGELOG.md`；Release 說明寫：新功能、修正、已知限制、簽章狀態（debug／正式）、實測狀態（建置驗證／真機確認）。

## 相容性

- 本地版串流 API（`/api/extension/stream/*`）與診斷欄位屬共用規格，變更時先改 `shared` 規格與 spec 版本，再逐版跟進。
- 舊版 App／插件連新版本地版（或反之）不相容時，介面要明示版本不符，不要默默失敗。
