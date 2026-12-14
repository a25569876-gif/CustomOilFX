# 研究紀錄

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
