import SwiftUI
import AppKit
import CoreImage

// 愛翻譯 macOS v0.1.6 介面：影片留言區、一鍵本地模型
// 自我測試、登入入口盤點修正（精靈／狀態／登出／發言送出）。
// 與 iOS 共享邏輯在 CommentsCore／SelfTestCore／
// SearchAuthCore；本檔為 macOS 介面形態。

// ---------- 留言區 ----------
struct CommentsView: View {
    @ObservedObject var vm: CommentsViewModel
    @EnvironmentObject var settings: SettingsStore

    var body: some View {
        VStack(alignment: .leading, spacing: 8) {
            HStack(spacing: 8) {
                Text("影片留言").font(.headline)
                Picker("排序", selection: Binding(
                    get: { vm.sort },
                    set: { vm.setSort($0) })) {
                    Text("熱門").tag(CommentSort.hot)
                    Text("最新").tag(CommentSort.newest)
                }
                .pickerStyle(.segmented).fixedSize()
                .disabled(vm.loading)
                Picker("顯示", selection: $vm.displayMode) {
                    Text("原文+譯文").tag(0)
                    Text("只看譯文").tag(1)
                    Text("只看原文").tag(2)
                }
                .pickerStyle(.menu).fixedSize()
                Spacer()
                Button(vm.loading ? "載入中…" : "重新載入") {
                    vm.reload()
                }
                .disabled(vm.loading)
            }
            Text(vm.statusText).font(.footnote)
                .foregroundColor(.secondary)
                .fixedSize(horizontal: false, vertical: true)
            if vm.loading {
                ProgressView().controlSize(.small)
            }
            ScrollView {
                LazyVStack(alignment: .leading, spacing: 10) {
                    ForEach(vm.comments) { comment in
                        CommentRow(vm: vm, comment: comment,
                                   isReply: false)
                    }
                    if vm.hasMore {
                        Button(vm.loadingMore
                               ? "載入中…" : "載入更多留言") {
                            vm.loadMore()
                        }
                        .disabled(vm.loadingMore)
                    } else if !vm.comments.isEmpty {
                        Text("已載入全部留言")
                            .font(.caption)
                            .foregroundColor(.secondary)
                    }
                }
                .frame(maxWidth: .infinity, alignment: .leading)
            }
            BoundaryNote(text: "留言唯讀；B站已登入用你的帳號讀取、未登入讀公開留言；Twitch 不適用影片留言。")
        }
    }
}

struct CommentRow: View {
    @ObservedObject var vm: CommentsViewModel
    let comment: VideoComment
    let isReply: Bool

    var body: some View {
        VStack(alignment: .leading, spacing: 3) {
            HStack(spacing: 6) {
                Text(comment.author).font(.caption.bold())
                    .fixedSize(horizontal: false, vertical: true)
                if comment.pinned {
                    Text("📌 置頂").font(.caption2)
                        .foregroundColor(.orange)
                }
                if !comment.timeText.isEmpty {
                    Text(comment.timeText).font(.caption2)
                        .foregroundColor(.secondary)
                }
                if !comment.likeText.isEmpty {
                    Text("👍 \(comment.likeText)")
                        .font(.caption2)
                        .foregroundColor(.secondary)
                }
            }
            let translated = vm.translations[comment.id]
            if vm.displayMode != 1 || translated == nil {
                Text(comment.text).textSelection(.enabled)
                    .fixedSize(horizontal: false, vertical: true)
            }
            if vm.displayMode != 2, translated == nil,
               vm.translating {
                Text("譯文翻譯中…（先顯示原文）")
                    .font(.caption2).foregroundColor(.secondary)
            }
            if vm.displayMode != 2, let translated,
               translated != comment.text {
                Text(translated).foregroundColor(.secondary)
                    .textSelection(.enabled)
                    .fixedSize(horizontal: false, vertical: true)
            }
            if !isReply && comment.hasReplies {
                HStack(spacing: 8) {
                    Button(vm.expanded.contains(comment.id)
                           ? "收合回覆"
                           : "展開回覆（\(comment.replyCount)）") {
                        vm.toggleReplies(comment)
                    }
                    .buttonStyle(.link).font(.caption)
                    if vm.replyLoading.contains(comment.id) {
                        ProgressView().controlSize(.small)
                        Text("回覆載入中…").font(.caption2)
                            .foregroundColor(.secondary)
                    }
                }
                if vm.expanded.contains(comment.id) {
                    VStack(alignment: .leading, spacing: 8) {
                        ForEach(comment.replies) { reply in
                            CommentRow(vm: vm, comment: reply,
                                       isReply: true)
                        }
                        if comment.replies.isEmpty
                            && !vm.replyLoading
                                .contains(comment.id) {
                            Text("回覆讀不到，可到官方頁面看。")
                                .font(.caption2)
                                .foregroundColor(.secondary)
                        }
                        if !comment.repliesExhausted
                            && !comment.replies.isEmpty {
                            Button("載入更多回覆") {
                                vm.loadMoreReplies(comment)
                            }
                            .buttonStyle(.link).font(.caption)
                            .disabled(vm.replyLoading
                                .contains(comment.id))
                        }
                    }
                    .padding(.leading, 14)
                    .overlay(alignment: .leading) {
                        Rectangle().fill(Color.secondary
                            .opacity(0.25)).frame(width: 2)
                    }
                }
            }
        }
        .padding(.leading, isReply ? 0 : 0)
    }
}

// ---------- 一鍵本地模型自我測試 ----------
struct SelfTestView: View {
    @EnvironmentObject var settings: SettingsStore
    @StateObject private var test = LocalModelSelfTest()

    var body: some View {
        VStack(alignment: .leading, spacing: 8) {
            Button {
                test.run(settings: settings)
            } label: {
                Label(test.running
                      ? "自我測試進行中…"
                      : "一鍵測試本地模型",
                      systemImage: "stethoscope")
                    .font(.headline)
            }
            .buttonStyle(.borderedProminent)
            .disabled(test.running)
            if test.running {
                Button("取消測試") { test.cancel() }
            }
            BoundaryNote(text: "用測試音驗證辨識＋翻譯，不需麥克風、不改設定。")
            ForEach(test.steps) { step in
                HStack(alignment: .top, spacing: 6) {
                    Text(step.status.icon)
                    VStack(alignment: .leading, spacing: 2) {
                        HStack {
                            Text(step.title).font(.subheadline)
                            if let sec = step.seconds {
                                Text(String(format: "%.1f 秒",
                                            sec))
                                    .font(.caption)
                                    .foregroundColor(.secondary)
                            }
                        }
                        if !step.detail.isEmpty {
                            Text(step.detail).font(.footnote)
                                .foregroundColor(.secondary)
                                .fixedSize(horizontal: false,
                                           vertical: true)
                        }
                    }
                }
            }
            if let verdict = test.verdict {
                Text(verdict.headline).font(.headline)
                    .fixedSize(horizontal: false, vertical: true)
                    .padding(8)
                    .background(Color.accentColor.opacity(0.10))
                    .cornerRadius(8)
            }
            if !test.diagnostic.isEmpty {
                DisclosureGroup("診斷詳情（原始錯誤）") {
                    Text(test.diagnostic).font(.caption)
                        .textSelection(.enabled)
                        .fixedSize(horizontal: false,
                                   vertical: true)
                }
            }
        }
    }
}

// ---------- 登入入口（盤點修正：無死按鈕） ----------
// 每個按鈕按下都有可見結果：開啟授權／裝置碼／逐步引導，
// 或白話說明需先設定 Client ID 與下一步。含登入狀態、登出、
// 取消、忙碌狀態；Bilibili 明示未實作＋官方開啟備援。
struct LoginSectionView: View {
    @EnvironmentObject var settings: SettingsStore
    @EnvironmentObject var auth: ChatAuthService
    @State private var wizardPlatform: String?

    var body: some View {
        VStack(alignment: .leading, spacing: 10) {
            loginRow(platform: "google",
                     title: "Google／YouTube 登入發言",
                     clientId: $settings.googleClientId,
                     idLabel: "Google Client ID（iOS 類型）")
            Divider()
            loginRow(platform: "twitch",
                     title: "Twitch 登入發言＋官方搜尋",
                     clientId: $settings.twitchClientId,
                     idLabel: "Twitch Client ID")
            Divider()
            BiliQRLoginView()
            if !auth.statusText.isEmpty {
                Text(auth.statusText).font(.footnote)
                    .fixedSize(horizontal: false, vertical: true)
                    .padding(8)
                    .background(Color.accentColor.opacity(0.08))
                    .cornerRadius(8)
            }
            BoundaryNote(text: ChatAuthCore.googleClientTypeNote
                + "登入只用於發言（Twitch 另含官方搜尋），token 存 Keychain。")
        }
        .sheet(item: Binding(
            get: { wizardPlatform.map { WizardPlatform(id: $0) } },
            set: { wizardPlatform = $0?.id })) { item in
            LoginWizardView(platform: item.id)
                .environmentObject(settings)
                .environmentObject(auth)
                .frame(width: 560, height: 640)
        }
    }

    private struct WizardPlatform: Identifiable {
        var id: String
    }

    @ViewBuilder
    private func loginRow(platform: String, title: String,
                          clientId: Binding<String>,
                          idLabel: String) -> some View {
        let state = ChatAuthCore.loginEntryState(
            platform: platform,
            clientId: clientId.wrappedValue,
            loggedIn: auth.isLoggedIn(platform))
        VStack(alignment: .leading, spacing: 6) {
            HStack {
                Text(title).font(.headline)
                Spacer()
                Text(auth.tokenState(platform))
                    .font(.caption).foregroundColor(.secondary)
            }
            Text(state.nextStep).font(.footnote)
                .foregroundColor(.secondary)
                .fixedSize(horizontal: false, vertical: true)
            TextField(idLabel, text: clientId)
                .textFieldStyle(.roundedBorder)
            HStack(spacing: 8) {
                Button("逐步引導設定") {
                    wizardPlatform = platform
                }
                Button(auth.busyPlatform == platform
                       ? "登入進行中…"
                       : (platform == "google"
                          ? "Google 登入" : "Twitch 登入")) {
                    startLogin(platform)
                }
                .disabled(auth.busyPlatform != nil)
                if auth.busyPlatform == platform {
                    Button("取消登入") { auth.cancelLogin() }
                }
                Button("測試連線") {
                    if let problem = ChatAuthCore.clientIdProblem(
                        platform: platform,
                        clientId: clientId.wrappedValue) {
                        auth.statusText = problem
                        wizardPlatform = platform
                        return
                    }
                    auth.statusText = "測試連線中…"
                    Task {
                        let r = await auth.testConnection(platform)
                        auth.statusText = r.message
                    }
                }
                .disabled(auth.busyPlatform != nil)
                if auth.isLoggedIn(platform) {
                    Button("登出") { auth.logout(platform) }
                }
            }
        }
    }

    private func startLogin(_ platform: String) {
        // 未填／格式錯：立刻白話說明＋開引導，不做死按鈕
        let problem = ChatAuthCore.clientIdProblem(
            platform: platform,
            clientId: platform == "google"
                ? settings.googleClientId
                : settings.twitchClientId)
        if let problem {
            auth.statusText = problem
            wizardPlatform = platform
            return
        }
        auth.statusText = platform == "google"
            ? "正在開啟 Google 系統授權頁…"
            : "正在向 Twitch 取得裝置代碼…"
        Task {
            do {
                if platform == "google" {
                    try await auth.googleLogin()
                } else {
                    try await auth.twitchLogin { code, uri in
                        auth.statusText =
                            "Twitch 登入代碼：\(code)"
                            + "（已開啟 \(uri)，輸入代碼"
                            + "授權後自動完成；可按取消登入）"
                        if let url = URL(string: uri) {
                            NSWorkspace.shared.open(url)
                        }
                    }
                }
            } catch {
                auth.statusText =
                    (platform == "google"
                     ? "Google 登入未完成："
                     : "Twitch 登入未完成：")
                    + ((error as? LocalizedError)?
                        .errorDescription
                       ?? error.localizedDescription)
                    + "備援：免登入複製貼上發言照常可用。"
            }
        }
    }
}

// 逐步引導精靈：一步一畫面、開啟主控台、複製要填的值、
// 貼回 Client ID 儲存、最後登入＋測試。進度記住。
struct LoginWizardView: View {
    let platform: String
    @EnvironmentObject var settings: SettingsStore
    @EnvironmentObject var auth: ChatAuthService
    @Environment(\.dismiss) private var dismiss
    @State private var stepIndex: Int = 0
    @State private var inputText: String = ""
    @State private var note: String = ""

    private var steps: [ChatAuthCore.WizardStep] {
        ChatAuthCore.wizardSteps(platform: platform)
    }
    private var progressKey: String {
        "wizardStep-\(platform)"
    }

    var body: some View {
        VStack(alignment: .leading, spacing: 12) {
            HStack {
                Text(platform == "google"
                     ? "Google／YouTube 登入逐步引導"
                     : "Twitch 登入逐步引導")
                    .font(.title3.bold())
                Spacer()
                Button("關閉") { dismiss() }
            }
            Text("第 \(stepIndex + 1)／\(steps.count) 步："
                 + steps[stepIndex].title)
                .font(.headline)
            ScrollView {
                VStack(alignment: .leading, spacing: 10) {
                    Text(steps[stepIndex].body)
                        .fixedSize(horizontal: false,
                                   vertical: true)
                    if let label = steps[stepIndex].openLabel,
                       let urlString = steps[stepIndex].openURL,
                       let url = URL(string: urlString) {
                        Button(label) {
                            NSWorkspace.shared.open(url)
                        }
                    }
                    ForEach(Array(steps[stepIndex].copies
                        .enumerated()), id: \.offset) { _, copy in
                        HStack {
                            Text("\(copy.label)：\(copy.value)")
                                .font(.footnote)
                                .textSelection(.enabled)
                            Button("複製") {
                                NSPasteboard.general
                                    .clearContents()
                                NSPasteboard.general.setString(
                                    copy.value, forType: .string)
                                note = "已複製\(copy.label)"
                            }
                        }
                    }
                    if steps[stepIndex].input == 1
                        || steps[stepIndex].input == 2 {
                        TextField("貼上 Client ID",
                                  text: $inputText)
                            .textFieldStyle(.roundedBorder)
                        Button("儲存 Client ID") {
                            saveInput()
                        }
                    }
                    if steps[stepIndex].input == 3 {
                        HStack {
                            Button(auth.busyPlatform == platform
                                   ? "登入進行中…"
                                   : "登入") { startLogin() }
                                .disabled(auth.busyPlatform != nil)
                            if auth.busyPlatform == platform {
                                Button("取消登入") {
                                    auth.cancelLogin()
                                }
                            }
                            Button("測試連線") {
                                note = "測試連線中…"
                                Task {
                                    let r = await auth
                                        .testConnection(platform)
                                    note = r.message
                                }
                            }
                            if auth.isLoggedIn(platform) {
                                Button("登出") {
                                    auth.logout(platform)
                                    note = auth.statusText
                                }
                            }
                        }
                        Text("登入狀態："
                             + auth.tokenState(platform))
                            .font(.footnote)
                    }
                    if !note.isEmpty {
                        Text(note).font(.footnote)
                            .fixedSize(horizontal: false,
                                       vertical: true)
                    }
                    if !auth.statusText.isEmpty {
                        Text(auth.statusText).font(.footnote)
                            .foregroundColor(.secondary)
                            .fixedSize(horizontal: false,
                                       vertical: true)
                    }
                }
                .frame(maxWidth: .infinity, alignment: .leading)
            }
            HStack {
                Button("上一步") {
                    stepIndex = max(0, stepIndex - 1)
                    saveProgress()
                }
                .disabled(stepIndex == 0)
                Spacer()
                if stepIndex < steps.count - 1 {
                    Button("下一步") {
                        stepIndex += 1
                        saveProgress()
                    }
                    .buttonStyle(.borderedProminent)
                } else {
                    Button("完成") { dismiss() }
                        .buttonStyle(.borderedProminent)
                }
            }
        }
        .padding(16)
        .onAppear {
            stepIndex = min(
                max(0, UserDefaults.standard.integer(
                    forKey: progressKey)),
                steps.count - 1)
            inputText = platform == "google"
                ? settings.googleClientId
                : settings.twitchClientId
        }
    }

    private func saveProgress() {
        UserDefaults.standard.set(stepIndex, forKey: progressKey)
    }
    private func saveInput() {
        let value = inputText.trimmingCharacters(
            in: .whitespacesAndNewlines)
        if let problem = ChatAuthCore.clientIdProblem(
            platform: platform, clientId: value) {
            note = problem
            return
        }
        if platform == "google" {
            settings.googleClientId = value
        } else {
            settings.twitchClientId = value
        }
        note = "已儲存 Client ID，按下一步登入＋測試連線。"
    }
    private func startLogin() {
        if let problem = ChatAuthCore.clientIdProblem(
            platform: platform,
            clientId: platform == "google"
                ? settings.googleClientId
                : settings.twitchClientId) {
            note = problem + "（回到上一步貼上 Client ID）"
            return
        }
        note = platform == "google"
            ? "正在開啟 Google 系統授權頁…"
            : "正在向 Twitch 取得裝置代碼…"
        Task {
            do {
                if platform == "google" {
                    try await auth.googleLogin()
                } else {
                    try await auth.twitchLogin { code, uri in
                        note = "Twitch 登入代碼：\(code)"
                            + "（已開啟 \(uri)，輸入代碼"
                            + "授權後自動完成）"
                        if let url = URL(string: uri) {
                            NSWorkspace.shared.open(url)
                        }
                    }
                }
                note = auth.statusText
            } catch {
                note = "登入未完成："
                    + ((error as? LocalizedError)?
                        .errorDescription
                       ?? error.localizedDescription)
            }
        }
    }
}

// ---------- Bilibili QR 掃碼登入 ----------
struct BiliQRLoginView: View {
    @StateObject private var qr = BiliQRLogin()

    var body: some View {
        VStack(alignment: .leading, spacing: 8) {
            HStack {
                Text("Bilibili QR 掃碼登入").font(.headline)
                Spacer()
                Text(qr.isLoggedIn
                     ? "已登入（\(qr.accountLabel)）"
                     : (qr.sessionExpired
                        ? "登入已失效，需重登" : "未登入"))
                    .font(.caption).foregroundColor(.secondary)
            }
            Text(BiliQRCore.statusLine(
                loggedIn: qr.isLoggedIn,
                expired: qr.sessionExpired,
                uname: qr.isLoggedIn ? qr.accountLabel : ""))
                .font(.footnote).foregroundColor(.secondary)
                .fixedSize(horizontal: false, vertical: true)
            Text("用手機 B站 App 掃碼登入（QR 180 秒過期）。")
                .font(.footnote).foregroundColor(.secondary)
                .fixedSize(horizontal: false, vertical: true)
            if !qr.qrURL.isEmpty,
               let image = Self.qrImage(qr.qrURL) {
                Image(nsImage: image)
                    .interpolation(.none)
                    .resizable()
                    .frame(width: 180, height: 180)
                    .background(Color.white)
                    .cornerRadius(8)
            }
            Text(qr.state.statusText).font(.footnote)
                .fixedSize(horizontal: false, vertical: true)
            HStack(spacing: 8) {
                if qr.isLoggedIn {
                    Button("登出 Bilibili") { qr.logout() }
                    Button("重新掃碼登入") { qr.start() }
                        .disabled(qr.state.isBusy)
                } else if qr.state.isBusy {
                    Button("取消登入") { qr.cancel() }
                } else {
                    Button(qr.sessionExpired
                           ? "登入已失效，重新掃碼登入"
                           : (qr.state == .expired
                              ? "重新產生 QR 碼"
                              : "QR 掃碼登入")) { qr.start() }
                        .buttonStyle(.borderedProminent)
                }
                Button("在 Bilibili 官方頁面開啟") {
                    if let url = URL(
                        string: "https://www.bilibili.com/") {
                        NSWorkspace.shared.open(url)
                    }
                }
            }
            if qr.isLoggedIn {
                Text("播放器已套用登入狀態；以「\(qr.accountLabel)」預覽發言，App 不自動送出。")
                    .font(.footnote)
                    .foregroundColor(.secondary)
                    .fixedSize(horizontal: false,
                               vertical: true)
            }
            Text(BilibiliCore.loginBoundaryNote)
                .font(.footnote).foregroundColor(.secondary)
                .fixedSize(horizontal: false, vertical: true)
        }
        .onAppear { qr.refreshAccountState() }
    }

    static func qrImage(_ text: String) -> NSImage? {
        guard let filter = CIFilter(
            name: "CIQRCodeGenerator") else { return nil }
        filter.setValue(Data(text.utf8), forKey: "inputMessage")
        filter.setValue("M", forKey: "inputCorrectionLevel")
        guard let output = filter.outputImage else {
            return nil
        }
        let scaled = output.transformed(
            by: CGAffineTransform(scaleX: 8, y: 8))
        let rep = NSCIImageRep(ciImage: scaled)
        let image = NSImage(size: rep.size)
        image.addRepresentation(rep)
        return image
    }
}
