# B12-E2 接續文件 · 2026-12-14

**離線候選整體 BLOCKED**。已交付 [Native Finish 研究片段](e2.toml)、[靜態核對](verify_e2.py)、[高光量測](highlight.py) 與 [回歸測試](test_e2.py)。歷史 E1 暗化控制和回復已結案。原生高光、畫面右手套、左大腿與細接縫仍缺實機證據。新場次正式庫載入及雙程序關閉快照仍待驗，既有正式庫漂移另案處理。

## 重現本輪

E2-R01 已完成離線修正。執行 `python3 -m unittest -v test_e2.HighlightTests.test_five_bright_pixels_below_p99` 可重跑 5／1,975 案例。判讀時一起查看 `outside_p99`、`outside_max`、`outside_pixels`、`outside_largest`、`outside_exceeded` 和對照統計 `outside_off`。只有標籤 3 會接受外溢檢查，須事先標記細縫外側。實機接縫仍待驗。

在專案根目錄以 Python 3.12.14 執行。影像測試使用 NumPy 2.3.5、SciPy 1.17.0 與 Pillow 13.0.0。

```sh
python3 verify_e2.py
python3 -m unittest -v
```

第一個命令僅驗片段，預期會列出 R3 缺件。可在授權隔離位置以 `python3 verify_e2.py <隔離目錄>` 額外核對該目錄下的 R3.dds。比對值取自 E2 交接，仍需以本機授權清冊確認來源。片段的 SHA-256 為 `d017376a6d537a79669dc708e2830959fc8d5d4c837153c60d6fc2800dd059ad`。

## 下一輪先補齊 E2 離線驗收

1. 遵循 [AGENTS.md](AGENTS.md)。只在授權隔離副本核對完整 Original-Source、E1 無 Finish 對照、原版 R3、角色部件和依賴清冊。核對實際 format、Runtime 與官方唯讀 MCP 白名單。缺件時保留阻擋，禁止以合成遮罩替代 R3。
2. 研究片段依賴宿主提供 Sexy 開關、具有 UV 的 Body 部件與 R3.dds。對照 Aemeath Mia Body 的實際命名與 E1 選取範圍核對 `Body/*`，確認子件無誤後才可在獨立候選中綁定。核對名稱衝突、外部引用、路徑連結和其他 Finish。只在實驗副本排除既有 Oil 疊加。保存完整來源與回復清冊。對組合後描述重做獨立語義和 MCP 靜態檢查。
3. 以 E1 原圖評估 OFF 漂移與配準，依[驗收標準](ACCEPTANCE.md)事先固定門檻。選擇一個 Gloss 候選前須有可用的隔離預覽或其他證據。實機計畫為同構圖 O → W0 → Oil0 → 選定 G → O′，另取重複組，逐區檢查負對照及完整來源回復。實機操作限另有明確授權的本機輪次。

本輪止於離線檢查。E3、遮罩擴張和跨角色驗證尚未開始。

## Windows 本機接續

由 Codex 自主完成各項核驗與修正，只有需要使用者進行本機操作時才中斷。依既有安全限制，先完成 B12-E2。

在工作樹外建立隔離副本，從封存清冊獨立取得完整來源與 E1 無 Finish 對照的 SHA-256。將兩份授權副本分別命名為 Original-Source.toml、O.toml。同目錄放原版 R3.dds 和依照前述宿主檢查準備的 candidate.toml。用 Python 3.12 執行：

```text
python preflight.py <隔離目錄> <完整來源SHA256> <O對照SHA256>
```

工具只讀取檔案。將輸出保存到本機隔離證據目錄。核對範圍限 format 82、具名 Sexy 選項、原始 Oil 預設、無 Finish 的 O，以及候選語義等於 O 加原版片段的情況。若實際部件或引用需要調整，先核對實際來源再適配檢查器。描述比對通過後仍須逐一核對 UV、部件、依賴、官方 MCP 和回復清冊。
