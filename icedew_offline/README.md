# 冰露均光離線回歸資料
Python 3.11+，在儲存庫根目錄執行 python -B icedew_offline/verify.py。另執行 python -B -m unittest。勿用 -O。

兩份核心分別取自 IceDew-Core-01 和 Lupa-IceDew-01。封裝時已在本機以原始描述、匯出及 DDS 通過各自 plan 雜湊檢查，並核對輸出與 RC2、露帕 RC1 原有規則相同。profile.hashes 依序對應這三個原檔。雲端只含部件清冊、相關選項、規則和既有靜態矩陣，不含原始資產。verify 重驗清冊與規則、矩陣及部分顯示條件，無法重跑完整原檔 plan 或遊戲渲染。勿改寫原始雜湊來接受縮減資料。

露帕 matrix 各列為服裝值、涼鞋值、面部同步、既有比對結果。服裝 -1 對應介面 1/14，0 對應 2/14。珂萊塔保留已驗證的全域 skin 同步例外。露帕同名部件需帶網格與元件索引。

qingxiao 只有匯出部件標籤、順序編號和控制項。名稱不能證明皮膚範圍。材質遮罩與 UV 重疊未知，禁止自動套用。未包含帳號、絕對路徑、遊戲設定或影像。
首次驗證在珂萊塔索引 14 發生 IndexError。核對基準後改為珂萊塔索引 3、露帕索引 14，勿跨角色硬套位置。

## 共用規則回歸

兩個核心需與同目錄的 finish.py 一起使用。verify 從縮減清冊及 profile 重建 Body／Sync，與保存規則及 TOML 回讀結果比對。另核對完整樣式順序、同步選項、矩陣鍵唯一性、既有成功旗標與部分 show 條件。珂萊塔矩陣按 2×4×2 檢查鍵域，未假設兩個二值欄位的含義。露帕維持原始負索引。矩陣沒有逐列輸出摘要，不能重新計算舊效果差異。

以 python -B -m unittest -v test_icedew 分辨 ReducedRegression（縮減資料及其異動反例）、SyntheticPlanner（合成描述、匯出和記憶體標記，未解碼 DDS）及既有合成測試。qingxiao 的 BLOCKED 是相容性結論，清冊檢查成功仍不可套用。

## 匯出原生 Finish 片段

在專案根目錄執行。省略 --export-dir 時只向標準輸出寫入 UTF-8 TOML。匯出時請將下列父目錄換為已授權且已存在的工作樹外隔離位置。每次建立新子目錄，不覆寫既有目錄。

```sh
python -B -m icedew_offline.generate carlotta --export-dir /tmp/icedew-carlotta
python -B -m icedew_offline.generate lupa --export-dir /tmp/icedew-lupa
```

輸出 carlotta-RC2 或 lupa-RC1 同名 .toml 與 .json。僅接受隨庫兩份快照。先以 4dbaa42 的排序 JSON 摘要核對縮減輸入，再以共用核心重建並逐規則回讀。snapshot_sha256 使用 Python json.dumps(data, sort_keys=True) 的 UTF-8，toml_sha256 使用片段原始位元組。兩者都不替代原件 plan。片段依賴宿主既有選項、強度、部件及 MatCap，未包含資產或安裝功能。

報表依 axes 解讀 key。rules 只列命中的冰露均光規則，targets 為 on，show_hits 為相關 show 與 on 交集。空陣列代表無命中，null 代表珂萊塔全域 skin 無法列舉。只比對本版固定 when 條件，未執行遊戲條件解析或 draw。

- 珂萊塔另以鞋子 × 樣式索引 × 同步枚舉 16 組，僅索引 3 命中。原矩陣 16 列仍只核對鍵域和保存旗標，未指認兩個二值欄位。
- 露帕固定索引 14，依原矩陣服裝、涼鞋、同步重算 56 列，保留負值。同步目標包含臉部，現有 show 無法證實臉部繪製。
