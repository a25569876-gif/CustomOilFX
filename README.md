# CustomOilFX

CustomOilFX 的唯一研發目標是製作可跨角色驗證的《鳴潮》DX12 通用原生油光模組。研究以 Timbre／Overtone Native Finish、Wet、Oil 與 DDS 遮罩為主。油光須在目標皮膚上產生可辨識的局部高光，並保留原始膚色、遮罩外材質及關閉後的回復能力。

目前為 B12-E2。已完成[五態研究片段](e2.toml)與[局部高光量測器](highlight.py)的離線測試。完整候選驗收受限於宿主、原版 R3 和官方工具缺件。原生高光與跨角色相容性仍待驗證。重現方式見[接續文件](HANDOFF.md)。

- [AGENTS.md](AGENTS.md) — 作業範圍、資產隔離與安全規則
- [RESEARCH_LOG.md](RESEARCH_LOG.md) — 歷史研究、來源與證據缺口
- [ACCEPTANCE.md](ACCEPTANCE.md) — 離線候選、實機高光與通用版驗收標準
- [HANDOFF.md](HANDOFF.md) — 當前狀態、已知問題與下一輪入口

## 冰露均光自動適配 v1

Python 3.11 以上，工具只需標準函式庫。在本目錄用 PowerShell 執行，將引號中的路徑換成實際路徑。

```
python -B scan_mods.py "角色庫" "庫外全新輸出目錄" --matcap "已驗證的均光貼圖.dds"
python -B auto_adapt.py "單一模組目錄" "另一個全新輸出目錄"
python -B -m unittest test_auto_adapt
```

支援 format 91、92 的離線分析與候選生成。讀取 overtone.mod.toml 和 .overtone/export.toml。依元件清冊、名稱、既有皮膚圖層與配色貼圖檔名分類，衣物與飾品詞優先排除。未知或矛盾部件不輸出至 on。可用時分析 UV 與貼圖像素，無法驗證遊戲內實際遮罩，無法保證同一部件中的布料完全隔離。請核對 report.json。

批次總表為 summary.csv。有身體候選時輸出 finish.preview.txt，含皮膚篩選、強度與可選臉部開關。已有圖層或光澤、命名衝突、沒有指定貼圖時列 review，不應直接疊加預覽。blocked 請查錯誤欄。只有提供符合 MATCAP 雜湊的本機貼圖且未觸發上述限制才輸出 candidate 描述、匯出對應和貼圖。保留原始模組其他相依資源，兩項開關預設關閉。候選僅供隔離審核，不會安裝或改寫來源。

## Windows 圖形介面

執行 python -B gui.py，或把模組資料夾拖到已設定的桌面捷徑。可用 --texture 預載本機均光 DDS，--dest 設定庫外輸出父目錄。單一模組選取含 overtone.mod.toml 的資料夾，搜尋部件或貼圖，按住 Ctrl 可多選。手動分類會依模組與原始設定記憶。支援七種預設與自訂、臉部獨立強度、網格預覽及批次更新。自動同步只刷新狀態。直接套用、更新與還原會修改勾選的模組，請先備份。

使用 Windows、Python 3.14（含 Tk）及 python -m pip install numpy Pillow moderngl。專案不含遊戲資產或均光 DDS，生成與套用需要自備符合 MATCAP 的貼圖。

首次執行可用「更換角色庫」。可設定 ICEDEW_LIBRARY 指向角色庫、ICEDEW_ICONS 指向角色圖示。ICEDEW_HOME 預設為使用者家目錄下的 .icedew，存放備份、記憶與測試副本。舊版使用者請先將 ICEDEW_HOME 指向原 IceDew-Direct 的父目錄再開啟，才能沿用原有備份。
