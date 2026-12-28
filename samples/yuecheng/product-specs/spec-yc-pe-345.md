---
title: 光電感測器 PE-345 產品規格書
category: product-specs
doc_id: SPEC-YC-PE-345
version: 1
effective_date: 2024-06-01
status: 現行
owner: 研發部
---

# 光電感測器 PE-345 產品規格書

## 1. 產品概述
YC-PE-345 是一款最新的高精度色標感測器，設計用於對顏色辨識精度要求極高的製藥與半導體封裝線。本產品整合了最新的 RGB 光譜分析模組與 IO-Link v1.1 通訊協議，能提供極高的色彩分辨能力與即時的設備診斷數據。

## 2. 基本規格
- **品名**：光電感測器 PE-345
- **料號**：YC-PE-345
- **規格摘要**：色標型，輸出 IO-Link，防護 IP68
- **單價**：2,020 TWD
- **保固**：18 個月
- **上市日期**：2024-06-01

## 3. 詳細技術參數

### 3.1 光學性能
- **偵測模式**：色標偵測 (Color Mark Detection)
- **偵測距離**：固定 $12 \text{ mm} \pm 1 \text{ mm}$
- **光源類型**：RGB 高亮度 LED (波長 465nm, 520nm, 635nm)
- **辨識精度**：$\Delta E \le 0.8$
- **響應時間**：$\le 0.1 \text{ ms}$
- **對比度要求**：$\ge 15\%$ (可偵測微弱色差)

### 3.2 電氣特性
- **供電電壓**：DC 18-30 V
- **功耗**：$\le 50 \text{ mA}$
- **輸出介面**：IO-Link v1.1 (COM3)
- **數位輸出**：PNP 輸出 (可透過 IO-Link 設定)
- **通訊速率**：最高 230.4 kbps
- **電磁相容性 (EMC)**：符合 EN 61326-2-1 標準

### 3.3 物理特性
- **外殼尺寸**：$14 \text{ mm} \times 38 \text{ mm} \times 22 \text{ mm}$
- **重量**：$78 \text{ g}$
- **外殼材質**：醫療級不鏽鋼 316Ti
- **防護等級**：IP68 (完全防塵、浸水防護)
- **接頭形式**：M12 5-pin 螺紋接頭 (公)
- **安裝孔徑**：$M4 \times 10 \text{ mm}$ (兩處)

### 3.4 環境與認證
- **操作溫度**：$-10^{\circ}\text{C}$ 至 $+65^{\circ}\text{C}$
- **儲存溫度**：$-30^{\circ}\text{C}$ 至 $+90^{\circ}\text{C}$
- **相對濕度**：5% 至 98% RH (無凝結)
- **認證**：CE, RoHS, FDA, ISO 13485
- **安裝方式**：固定式安裝 (適用 YC-AC-020)
- **相容閘道器**：YC-GW-310, YC-GW-320, YC-GW-330

## 4. 出廠設定與維護

### 4.1 出廠預設值
- **目標顏色**：白色 (White, RGB: 255, 255, 255)
- **容許誤差 (Tolerance)**：$\pm 5\%$
- **輸出邏輯**：正常開路 (NO)
- **IO-Link 設備名稱**：YC-PE-345-GEN

### 4.2 常見錯誤碼與診斷
透過 IO-Link 診斷暫存器讀取：
- **Error 0x10**：光學路徑受阻 (Blocked Path)
- **Error 0x11**：光源強度極低 (LED failure)
- **Error 0x12**：設定值異常 (Invalid Parameter)
- **Error 0x13**：內部溫度過高 ($\ge 70^{\circ}\text{C}$)

## 5. 安裝與接線指引
1. **接線定義**：
   - Pin 1 (Brown): +24 V DC
   - Pin 2 (White): Digital Output (PNP)
   - Pin 3 (Blue): 0 V (GND)
   - Pin 4 (Black): IO-Link C/Q
   - Pin 5 (Grey): NC
2. **安裝建議**：
   - 必須將感測頭與偵測物體保持在 $12 \text{ mm}$ 的精確距離，誤差 $\pm 1 \text{ mm}$。
   - 安裝時應使用精密量具校正高度。
   - 建議使用 YC-AC-011 屏蔽線材以確保 IO-Link 通訊品質。