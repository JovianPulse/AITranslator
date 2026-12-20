# 愛翻譯 iOS 原型 v0.1.0

SwiftUI 原型，bundle id `com.ailivetranslate.app`，繁體中文介面，
目標語言預設繁體中文。四入口順序：**影片 → 對話 → 語音 → 畫面／截圖／文字**
（設定為第五分頁）。

## 功能

- **影片翻譯**：貼 YouTube／Twitch 連結，WKWebView 官方嵌入播放器播放；
  下方聊天面板自動連公開聊天室翻譯：
  - YouTube：自寫最小 Innertube live chat 解析（`/next` 取 continuation 後
    輪詢 `get_live_chat`），不引入 NewPipeExtractor 或任何 GPL 程式碼。
  - Twitch：匿名 IRC 唯讀（TLS 連 `irc.chat.twitch.tv:6697`，
    `justinfan`＋隨機數，PING/PONG、PRIVMSG 與 tags 徽章）。
  - 公開聊天免登入、免金鑰。會員限定／私人／聊天關閉／已結束直播讀不到，
    面板白話說明；不繞 DRM、會員、登入或地區限制，不產生假訊息。
  - 推薦預設：每則先偵測語系，已是目標語言只顯示原文、其他才翻
    （簡體中文本地轉繁體）；設定可改「只翻選定語系」或「全翻（熱門不抽樣）」。
    純表情／連結／數字／刷屏不送翻譯、重複合併 ×N、同句快取；熱門台
    （>40 則/分鐘）抽樣只翻最新並顯示丟棄數，佇列上限 40；
    Super Chat／會員／置頂／版主優先永遠翻譯。原文＋譯文雙行、
    語系小標籤（如 `[日文]`），可暫停、可切只看譯文。
- **對話翻譯**：雙區（我方／對方），對方區可旋轉 180 度面對面；
  各區選語言、麥克風辨識或打字，譯文大字顯示在對方區。
- **語音翻譯**：麥克風＋Apple Speech 框架辨識 → 後端翻譯。
- **畫面／截圖／文字**：貼文字翻譯；相簿選圖 Vision OCR → 翻譯。
- **翻譯後端（設定頁）**：OpenAI 相容端點／模型／金鑰，或 Windows 本地版
  區網端點（`POST /api/extension/translate`＋`X-Lan-Token`）。
  金鑰與 token 只存 Keychain、遮罩顯示，不進 repo。
  無後端時明講只顯示原文並引導設定。**iOS 版不能直接連 Muse**
  （Muse 沒有給 App 用的公開 API）。

## 邊界（明示）

- **iOS 沒有 Android 的內部音訊擷取，原型不做 ReplayKit**：影片字幕靠
  播放器內官方字幕、聊天翻譯、麥克風語音翻譯，或 Windows 本地版。
  畫面翻譯用相簿選圖 OCR，不是即時螢幕擷取。
- **未簽章 IPA 無法直接裝真 iPhone**：需 Apple Developer 簽章／TestFlight
  才能安裝。CI 產出的未簽章 IPA 與模擬器 .app 僅供建置驗證與模擬器測試。
- **未真機實測**：開發者沒有 iPhone，本原型只做到模擬器建置＋單元測試。
  真機麥克風／語音辨識、WKWebView 嵌入播放（尤其 Twitch parent 限制）、
  聊天真連線、OCR、區網連 Windows 本地版都待有 iPhone 時實測。
- 權限文案齊全（Info.plist）：麥克風、語音辨識、相簿、本地網路。

## 驗證狀態（v0.1.0）

- 核心邏輯（聊天解析 YT／Twitch、語系偵測過濾、刷屏合併、快取、
  節流抽樣、連結解析）抽在 `AITranslator/ChatCore.swift`（純 Foundation），
  單元測試 `AITranslatorTests/ChatCoreTests.swift` 在 CI 模擬器執行；
  fixture 依公開直播真連線錄製的格式修剪（與 Android 版同源），
  不以假訊息冒充真連線。
- YouTube 解析已以公開直播真連線驗證（2026-12-20 建置沙盒連
  Al Jazeera English、三立新聞 24 小時直播，各取得 66／70 則真實聊天
  並正確解析作者／訊息）。Twitch 匿名 IRC 因沙盒直連 TCP 被政策擋下，
  未能真連線，以 fixture 單元測試驗證解析，真連線待真機／一般網路實測。

## 建置

專案檔以 XcodeGen 定義（`project.yml`），CI 在 macos-15 runner 產生
`.xcodeproj` 後模擬器建置＋跑單元測試，並產出未簽章 IPA
（`CODE_SIGNING_ALLOWED=NO` archive 後打包 Payload）與模擬器 .app zip。
見 `.github/workflows/ios.yml`；tag `ios-v*` 發 prerelease 附未簽章 IPA。

本機（macOS）：

```bash
brew install xcodegen
cd apps/ios && xcodegen generate
open AITranslator.xcodeproj
```
