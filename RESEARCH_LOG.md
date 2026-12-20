# 研究紀錄

## 2026-12-16 全身遮罩研究交接

本機來源為 12 月 15 日 EdgeLab 0086 的全身 01–04 與配準擾動紀錄。今天複驗快照及單元測試。以下數字沿用封存結果，未重新掃描模型。

- 29,033 個三角形、437 個連通區。六區假設涵蓋 7,067 面，7,034 個中心符合探索特徵。未分類命中一律排除。
- UV0 為 1024 × 1024，每格 4 × 4 取樣須全數符合。173,740 個候選格中 2,359 格接觸其他區域。這些計數無法推算可見皮膚覆蓋率。
- 目前保守候選採環繞八鄰域、羽化寬度 4 格、逐層斜率上限 0.25。原基線第二層跳變達 1，0.125 衰減過強。以同層未排除風險的參考為分母，候選第 0、2、5 層權重分別為 84.73%、61.46%、6.37%，第 6 層歸零。僅適用理想盒式縮小與雙線性假設。

### 可散布的最小規格

[合成夾具](tests/fixtures/body_synthetic.json) 僅保留 mesh → main → component → 代用編號 → runs 的欄位結構。piece 表示抽象部件，at 表示索引起點與數量。schema、size、uv0_cells 為測試專用，每個索引映到原創方格座標，無模型、紋理或來源識別資料。重疊優先否決。工具不讀取實際匯出檔、不轉換任何原生格式。

[數值核心](body_mask.py) 僅重現取樣否決與斜率約束。以多源最短路徑求各格權重上界，對照環繞距離窮舉與 SciPy 反覆取最小值。亂數種子 86，邊長 2、5、8、16、32，斜率 1、0.25、0.125，每組 10 次。詳見[測試與限制](DEVELOPMENT_STATUS.md)。

## 2026-12-14 專案初始化

已閱讀原生 DX12 濕膚研究任務與 B12-E1 結案交接、B12-E2 技術交接、Overtone MCP 唯讀驗收規格及 OMS 專案分工。下列歷史結果來自可讀的對話摘要。本工作區只有新專案 Git checkout，Windows 研究原件、原始 PNG、Runtime 日誌與完整核驗清單仍留在本機，初始化未複驗這些原件。

| 來源 | 摘要所記載的結果 |
| --- | --- |
| 開發原生 DX12 濕膚油光模組 | 最終目標為獨立的原生 DX12 油光。早期診斷記載曾成功產生 DXIL，同時觀察到條件引用或自訂圖層未繪製。需分別驗證語法、登記、編譯、載入、繪製與視覺效果。 |
| B12-E1-LIVE 四圖報告 `PHASE-6-B12-E1-LIVE-REPORT.md` | Aemeath Mia Body 在 Sexy OFF 與原版 R3 下，O、W、W0、O′ 已完成局部暗化與可逆性比較。`darken=0.0` 的 W0 暗化控制於左右上臂和右大腿局部通過。局部高光仍待證實。 |
| B12-E1-RESTORE `PHASE-6-B12-E1-RESTORE-REPORT.md` | E1 已結案。隔離庫恢復完整 Original-Source，既有 Oil、Sexy 保留。正式庫 7,943 筆清冊、正式 Profile、39 份服裝存檔與 45 份 DXIL 符合該次放行基線，結案摘要記載 31 筆封存證據通過 SHA-256 核驗。新場次正式庫載入與雙程序關閉快照仍待驗。 |
| 接手技術審核的 B12-E2 交接 | 優先建立可重複辨識的原生高光對照，再研究 `shine.gloss`。早期 Native Oil、B12-C3／C5、E1 原圖及 Runtime 日誌是待核對來源。固定方向 HLSL 診斷僅供影像分析方法參考。 |
| 驗收 Overtone MCP 桌面會話 | 沿用八項官方相容唯讀工具的核對方式。當前 Cloud checkout 尚未執行 MCP 驗收。 |
| OMS 總開發指揮與技術審核 | CustomOilFX 採獨立私人庫，專責通用原生油光，與 OMS 的模型及材質工作台分開開發。 |

### E1 局部影像量測

下列數字為歷史四圖摘要中的 8 位元亮度碼值差，OFF 以配準後的 O／O′ 均值計算。

| 畫面取樣區 | W 相對 OFF | W0 相對 OFF | O′ 相對 O |
| --- | ---: | ---: | ---: |
| 左上臂 | −13.68 | +0.32 | −0.18 |
| 右上臂 | −17.60 | −0.36 | +0.93 |
| 右大腿 | −8.04 | −1.08 | +0.38 |

W0 的高亮端隨膚色回升，亮峰與周圍皮膚的對比仍未顯示可獨立辨識的高光增益。歷史摘要記載兩側絲襪、畫面左手套、右袖、裙片與鄰近皮膚的取樣平均差絕對值小於 0.85 碼值，結論限於該次取樣。畫面右手套因姿勢偏移及配準品質不足而 `BLOCKED`，左大腿及細接縫仍待驗。

### E2 技術線索

- 交接建議以 O（無實驗 Finish）、W0（Wet、`darken=0.0`）及 Oil0（Oil、`darken=0.0`）做離線比較。Oil0 為待驗正對照。W0 和 Oil0 的預設材質可能同時改變多個參數，單一參數因果比較需從同一基準建立。
- `shine.gloss` 是優先變因，`crisp`、`strength`、`mirror`、`fresnel`、光澤色調與遮罩等條件需固定並記錄。候選選定前核對實際版本、參數合法值、覆寫語義及格式。交接記載 `26.1212.1` 與 format 82，現行環境版本仍需核對，官方未公開的預設維持未知。 [Native Finish](https://tonewright.dev/finishes.html) · [描述規格](https://tonewright.dev/description.html#finishes) · [發行紀錄](https://tonewright.dev/whats-new.html)
- 交接記載 Timbre 材質預覽可初篩光澤、Gloss、Crisp 和 Strength。DDS 遮罩、場景反射、Normalmap 與自訂圖片光澤的驗收需另有對應證據。初始化未開啟 Timbre 或遊戲。

## 2026-12-14 B12-E2 離線研究

官方網站直連回傳 HTTP 403，改從 Tonewright 官方網站原始碼查閱同一版文件。CNAME 指向 tonewright.dev。該版文件適用 Timbre／Overtone 26.1212.1。描述範例仍有 format 77，片段不設定宿主格式，沿用交接的 format 82 作待核對基準。[Finish 指南](https://github.com/tonewright/tonewright.github.io/blob/6ba1fa8c5d7b705328588b7cdf5c4f1866c48e79/finishes.html) · [描述規格](https://github.com/tonewright/tonewright.github.io/blob/6ba1fa8c5d7b705328588b7cdf5c4f1866c48e79/description.html) · [發行紀錄](https://github.com/tonewright/tonewright.github.io/blob/6ba1fa8c5d7b705328588b7cdf5c4f1866c48e79/whats-new.html)

- Oil 的光澤偏暖且銳利，Wet 偏柔並帶邊緣光。預設 mirror 分別為 0.3 和 0.5。為隔離場景反射與底色暗化，本輪兩者都固定 mirror、darken 為 0，strength 為 1。W0 是本輪受控重建，與 E1 原件的一致性待查。
- [研究片段](e2.toml) 用單一選項切換五態。Original 關閉全部實驗 Finish。W0 與 Oil0 切換預設材質。G35 和 G85 同以 Oil 為基準，材質欄位只覆寫 shine.gloss，分別取 0.35 與 0.85，涵蓋寬柔與較集中亮峰，避開 0、1 極端。官方說明覆寫只改指定鍵，保留 Oil 的色調、coat、crisp、fresnel 及其他繼承項。預設 Gloss 數值未知。crisp 控制邊緣硬度，fresnel 影響正視光澤，blend 預設 add。
- where 限 skin，on 限部件，遮罩紅色通道控制覆蓋量。官方明列缺 UV 時會忽略遮罩，必須先確認 UV 和 Runtime 警告。Timbre 模型至多顯示四層 Finish，其中兩層發亮，無法呈現遮罩或場景反射。實機每部件上限八層，整合時須核對總數。
- 未取得歷史 Oil、C3／C5 及 E1 原圖。Oil0 保留為待驗正對照，現階段無證據可排定 G35 與 G85 的實機優劣。合成亮峰僅驗證偵測器。詳見[驗收結果](ACCEPTANCE.md)與[接續條件](HANDOFF.md)。

## 2026-12-14 E2-R01 遮罩外稀疏異常

基準 `5eb4051` 的 64×64 合成正對照中，O 與 O′ 相同。將候選首列前 5 個外區像素各提高 30 碼值，只占 1,975 個外區像素的 0.253%。原版外區 P99 為 0，回傳 SIGNAL。修正後相同輸入的 P99 仍為 0，最大差 30、異常數 5、最大八連通區 5，回傳 REJECT。遮罩內高光連通面積維持 97 像素。

採用單點、累計數與八連通面積三種檢查，分別捕捉強亮點、分散外溢及直向或斜向細縫。沿用 3 碼值的外區容差，另以 5 碼值篩選單點強差，允許少數分散的輕微雜訊。固定像素門檻只經合成資料測試，較大的 ROI 可能累積更多雜訊，實機仍需按解析度和 OFF 樣本校準。

驗收結果為 12／12 PASS。保留原六項，新增六項涵蓋指定重現、稀疏亮暗點、直向與斜向接縫、容差和忽略區、OFF 接縫漂移及 RGB 浮點邊界。

## B12-E2 本機驗收準備

新增唯讀 preflight.py，從獨立封存雜湊核對兩份來源並比對候選描述。15 項離線測試通過，含三項新增的合成測試，涵蓋唯讀、額外 Oil、選項變動及三份基準漂移。測試以合成內容替代雜湊輸入，實際原版 R3、Windows 宿主與官方 MCP 維持 BLOCKED。

## 冰露均光通用化第 3、4 項

基底 ba28591。以 git ls-remote 與 git ls-tree、git grep 核對 feature/icedew-universal-v1、main（同基底）及 work（963aca4），未找到 IceDew-Core-01、珂萊塔 RC2、Lupa-IceDew-01／RC1 或 qingxiao 的具名資料。露帕規格取自任務交接，零起算組合鍵僅供合成測試。

沿用 body_mask.py。已分開標記的皮膚和非皮膚共用 UV 格時，重疊格會被排除，完全重疊會失去全部效果。若混合材質整段都標成 candidate，取樣器無從辨別衣物，可能誤亮。未確認分區前不可把整段當皮膚。
