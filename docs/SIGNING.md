# 簽章設定（Android 正式版／iOS／macOS）

## Android

GitHub Actions 的 runner 每次都是全新環境，沒有固定 keystore 時只能用
debug 簽章，簽章與先前安裝版不同就無法覆蓋安裝。正式版必須用同一把
release keystore 簽章，透過 GitHub Secrets 注入，**keystore 本身與密碼
絕不 commit 進 repo，也不要貼到聊天室**。

## 需要的 Secrets

Repo → Settings → Secrets and variables → Actions → New repository secret，
共四個：

| Secret | 內容 |
|---|---|
| `ANDROID_KEYSTORE_BASE64` | keystore 檔的 base64 全文（一行） |
| `ANDROID_KEYSTORE_PASSWORD` | keystore 密碼 |
| `ANDROID_KEY_ALIAS` | 金鑰別名（例如 `aitranslator`） |
| `ANDROID_KEY_PASSWORD` | 金鑰密碼（可與 keystore 密碼相同） |

tag（`android-v*`）建置若缺這些 secrets 會直接失敗，不會再靜默產出
debug 簽章冒充 release；一般 push 的 artifact 仍可 fallback debug 簽章，
log 會警告，僅供測試。

## 在 Windows 產生 keystore

需要 JDK（Android Studio 內建或 Temurin JDK 17 皆可），PowerShell 執行：

```powershell
keytool -genkeypair -v -keystore aitranslator-release.keystore `
  -alias aitranslator -keyalg RSA -keysize 2048 -validity 10000
```

依提示設定密碼與名稱資訊。產生後轉 base64 並複製到剪貼簿，貼到
`ANDROID_KEYSTORE_BASE64` secret：

```powershell
[Convert]::ToBase64String([IO.File]::ReadAllBytes("aitranslator-release.keystore")) | Set-Clipboard
```

其餘三個 secret 填你剛設定的密碼與別名。

## 備份警告（重要）

- keystore 檔與密碼**遺失就無法再更新已安裝的 App**，使用者只能解除
  安裝重裝，設定與已下載模型都會消失。請至少備份兩處（例如加密隨身碟
  ＋密碼管理器），不要只放在 GitHub Secrets 裡（secret 無法讀回）。
- 不要把 keystore、base64 或密碼 commit 進 repo、貼到聊天或 issue。

## 第一次正式簽章安裝

v1.5.13 是第一個正式簽章版。手機上現有的 CI debug 簽章版簽章不同，
**第一次必須先解除安裝舊版再裝 v1.5.13**，設定與已下載的 Whisper／
ML Kit 模型可能需重新設定與下載。之後每一版都用同一把 keystore，
即可直接覆蓋安裝、保留資料。

Actions 建置後會用 `apksigner verify --print-certs` 輸出證書 SHA-256
指紋到 log（指紋可公開），可用來確認每版簽章一致。

## iOS 簽章

目前未簽章（unsigned IPA 不能裝真 iPhone）。正式路徑：Apple Developer
Program（US$99/年）→ Xcode 簽章或 TestFlight；免費 Personal Team
簽章 7 天到期。App Groups／Broadcast Extension 需對應 provisioning。

## macOS 簽章與公證

目前 CI 以 ad-hoc 簽章（`codesign --sign -`）打包 universal
（arm64 + x86_64）DMG，**未經 Apple 公證**：

- 首次開啟被 Gatekeeper 攔下時，Finder 對 App 右鍵 →「打開」→
  再按「打開」；或「系統設定 → 隱私權與安全性」允許開啟。
- ad-hoc 簽章每次建置身分不同，更新後「螢幕錄製」「麥克風」等
  TCC 權限可能需重新授權。

正式發佈步驟（需 Apple Developer Program 帳號）：

1. 在 Apple Developer 建立 Developer ID Application 憑證，匯出
   .p12 存入 GitHub Secrets（憑證與密碼不進 repo、不貼聊天）。
2. CI archive 後以 Developer ID 簽章並啟用 Hardened Runtime
   （專案已開啟 `ENABLE_HARDENED_RUNTIME`）。
3. 以 `xcrun notarytool submit --wait` 送公證（需 App Store Connect
   API key 或 app 專用密碼，存 Secrets），通過後
   `xcrun stapler staple` 釘入 DMG／App。
4. 公證後 Gatekeeper 不再攔截，權限身分穩定。
