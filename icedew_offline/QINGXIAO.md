# 清宵離線開發交接
基準 dd0b9e9。另一工作樹曾回報 e45b913，這次遠端尚未包含它。若目前在該提交，先確認工作樹乾淨並 fetch，再將本功能分支的遠端更新合入本機功能分支，保留雙方提交。不可 reset 或強推。若換機看不到該提交，先從原雲端取回，不宣稱已有共用核心。

## 研究紀錄
原清冊 qingxiao.json 保留不改。新增 qingxiao_review.json 為隔離庫的研究摘要。以 source_sha256 對應原清冊，逐項核對兩份匯出的 43 個部件順序與索引範圍相同。ID 從 0 開始。原清冊版本只有 OilStyle 1–7 選層，隔離版另要求原生光澤為沿用舊版。0 不選舊層。OilStrength 0–10 是控制範圍，不能假設 0 代表停用。隔離版原生選項依序為冰露油亮、關閉、沿用舊版。現有冰露油亮為全域 skin，未有冰露均光。
ID 21 為七個舊油光層唯一目標，有三種漫反射變體，明確材質綁定只有該件使用。未證明其內部全部是皮膚。ID 27、28 各有不同的明確材質。
以匯出宣告的 R32_UINT 索引、16 bytes 步幅的第一組 R16G16_FLOAT 取 UV0。逐三角形於單位方格內掃描，128 及 256 兩種解析度，格心取樣、左含右不含、上下交點採半開區間。occupied 為 21 覆蓋格數，overlap 為與其他各件逐對交集，不能相加。無平鋪、無過濾模擬。不同材質座標重疊不等同使用同一遮罩。不可用全模型交集直接扣除皮膚。
## 驗收與入口
在儲存庫根目錄執行：
```
python -B icedew_offline/verify.py
python -B -m unittest -v icedew_offline.test_qingxiao_review
python -B -m unittest
```
Windows 隔離縮減資料驗證通過珂萊塔 16 列、露帕 56 列。新增 3 項摘要與規約測試通過。舊 verify 的 UV pending 指原清冊，新增摘要僅驗證座標交集。完整套件需在整合工作樹重跑。雲端沒有原始緩衝區，不可將摘要檢查列作重新量測。
下一步可做選項互斥與依材質分組的候選規則預覽。新模式測試只驗證既有層不啟用。ID 21 內部皮膚分區、最終遮罩、遊戲載入與畫面仍未驗，全部 43 件維持 review。

## 雲端整合後的唯讀預覽

已於 11e87b8 保留 e45b913 與 1ccd254a。根目錄執行 `python -B icedew_offline/verify.py --preview` 可輸出 JSON。existing_layers 各模式按 OilStyle 0–7 排列，每項為舊層編號或 null、既有全域冰露油亮是否選中。強度不決定選層。冰露均光僅模擬既有層全關，沒有新增可執行規則。

review_only 只列 21，三種變體分別待查。distinct_materials 列 27、28。unknown_materials 共 40 件，33 件有交集，7 件兩解析度皆未命中，均不得自動套用。pairwise_uv0 只列正交集格數。ID 9 在 128 未命中、256 命中 1 格。不得相加、推算外洩率或據此裁切。下一步需 21 內部各變體的分區與實際遮罩取樣證據。

## 751e2fd 後續靜態稽核

新增 qingxiao_audit.json。預覽的 static_audit.explicit_groups 按 piece.material 同名引用分組，18 件 14 組，unspecified_ids 為其餘 25 件。舊欄位 unknown_materials 與 unknown_with_overlap 保留原摘要的 40／33 件比較範圍，不能當作未指定引用數。不同引用仍無法證明執行時遮罩隔離，runtime_mask_isolation 保留 null。

existing_counts 只算既有三模式，強度 0 沒有明寫停用條件。id21_square_edges 記錄正方形邊長，三張漫反射、法線及材質圖均 4096，lightmap 為 256。尺寸無法證明皮膚分區。

## ID 21 鏡像 UV 離線模擬

預覽 id21_mirror 僅列本機回報。執行 `python -B -m unittest -v icedew_offline.test_qingxiao_review.MirrorSimulation` 重跑合成案例。mirror.simulate 以排序後的精確 UV0 三角形分組，恰兩個不同面編號且同一已知材質才可判讀一致分類。以所有保留 UV 的一對一排列，取 X 反射後三角點最大歐氏距離的最小值，容差 1e-4。重複角點仍計殘差，退化面不判讀分類。

不同 UV 組逐對做分離軸測試，連邊界接觸也保守標記。此法為小樣本二次時間模擬，不等同格心覆蓋重算，未模擬平鋪與過濾。跨材質、未知分類、衝突、額外重疊均不輸出一致分類。即使同類鏡像也只回報輸入標記一致，始終 review。

## 獨立正面積統計

`mirror.intersection_stats` 接受同材質的 UV 三角形序列。角點排序去重後，以輸入數值的二進位公分母轉整數，剔除零面積。依包圍盒最小 X 排序，淘汰 X 已分離或僅接觸者，再篩 Y 正長度交集。對候選的六條邊法向量要求投影交集皆為正長度。每對只計一次，涉及面按唯一 UV 組計。原 simulate 的邊界待查規則維持不變。

執行 `python -B -m unittest -v icedew_offline.test_qingxiao_review.StrictIntersections`。預覽 id21_mirror.strict_intersections 與 centre_histograms 取自本機回報，後者按解析度與覆蓋層數列占用格數。格心未命中不能排除正面積交疊，統計不作自動放行依據。

## 三配色合成分區檢查

在根目錄執行 `python -B -m icedew_offline.consensus` 查看五個合成案例的 JSON。以 `python -B -m unittest -v icedew_offline.test_qingxiao_review.VariantConsensus` 重跑反例。程式只處理合成標記，不讀貼圖，不用 alpha 或色差推斷皮膚。

evaluate 的 regions 為等權格到完整覆蓋組清單的映射，額外交疊格列出所有組，一格只計一次。清單完整性由輸入提供者確認，無法偵測未列出的幾何。evidence 每組須明確非退化、已確認鏡像，並提供 A/B/C × left/right 六筆標記。每筆都須確認方向及同一材質，且所有覆蓋組一致為 skin 或 non_skin。缺件、混合、未知及衝突都阻擋，即使該格未啟用。

reference 為獨立合成真值，candidate 為啟用格集合。loss_rate 為漏掉的皮膚格除以全部參考皮膚格，leak_rate 為啟用的非皮膚格除以全部參考非皮膚格。unsafe_active 另計未獲一致皮膚標記的啟用格。缺任一參考類別即 BLOCKED，無分母的比率為 null。合成 PASS 要求分類與真值一致、非零覆蓋、零損失及零外洩。這些條件只驗證合成方法，所有結果仍為 review。
