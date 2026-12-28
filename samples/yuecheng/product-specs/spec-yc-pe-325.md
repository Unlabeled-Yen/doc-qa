---
title: 光電感測器 PE-325 產品規格書
category: product-specs
doc_id: SPEC-YC-PE-325
version: 1
effective_date: 2019-03-01
status: 現行
owner: 研發部
---

# 光電感測器 PE-325 產品規格書

## 1. 產品概述
YC-PE-325 是一款專業級色標感測器 (Color Mark Sensor)，專為封裝線、印刷品及藥品包裝等對顏色敏感的工業應用而設計。該產品能精確辨識物體表面的色彩差異，並透過 IO-Link 介面提供數位化設定與診斷功能。

## 2. 基本規格
- **品名**：光電感測器 PE-325
- **料號**：YC-PE-325
- **規格摘要**：色標型，輸出 IO-Link，防護 IP67
- **單價**：2,930 TWD
- **保固**：18 個月
- **上市日期**：2019-03-01

## 3. 詳細技術參數

### 3.1 光學性能
- **偵測模式**：色標偵測 (Color Mark Detection)
- **偵測距離**：固定 $15 \text{ mm} \pm 2 \text{ mm}$
- **光源類型**：RGB 三色 LED (波長 470nm, 525nm, 630nm)
- **辨識精度**：$\Delta E \le 1.5$
- **響應時間**：$\le 0.2 \text{ ms}$
- **對比度要求**：$\ge 30\%$ (針對對比色)

### 3.2 電氣特性
- **供電電壓**：DC 18-30 V
- **功耗**：$\le 45 \text{ mA}$
- **輸出介面**：IO-Link v1.1 (COM2)
- **數位輸出**：PNP 輸出 (可透過 IO-Link 設定)
- **通訊速率**：38.4 kbps / 230.4 kbps
- **電磁相容性 (EMC)**：符合 EN 61326-1 標準

### 3.3 物理特性
- **外殼尺寸**：$15 \text{ mm} \times 40 \text{ mm} \times 25 \text{ mm}$
- **重量**：$82 \text{ g}$
- **外殼材質**：不鏽鋼 316L
- **防護等級**：IP67 (浸水防護)
- **接頭形式**：M12 5-pin 螺紋接頭 (公)
- **安裝孔徑**：$M4 \times 12 \text{ mm}$ (兩處)

### 3.4 環境與認證
- **操作溫度**：$-5^{\circ}\text{C}$ 至 $+60^{\circ}\text{C}$
- **儲存溫度**：$-25^{\circ}\text{C}$ 至 $+85^{\circ}\text{C}$
- **相對濕度**：5% 至 98% RH (無凝結)
- **認證**：CE, RoHS, FDA (食品級外殼)
- **安裝方式**：固定式安裝 (適用 YC-AC-020)
- **相容閘道器**：YC-GW-310, YC-GW-320, YC-GW-330

## 4. 出廠設定與維護

### 4.1 出廠預設值
- **目標顏色**：白色 (White, RGB: 255, 255, 255)
- **容許誤差 (Tolerance)**：$\pm 10\%$
- **輸出邏輯**：正常閉路 (NC)
- **IO-Link 設備名稱**：YC-PE-325-DEF

### 4.2 常見錯誤碼與診斷
透過 IO-Link 診斷暫存器讀取：
- **Error 0x01**：光源強度不足 (LED 衰減或鏡頭髒污)
- **Error 0x02**：設定值超出範圍 (Invalid Setpoint)
- **Error 0x03**：通訊超時 (Communication Timeout)
- **Error 0x04**：內部溫度過高 ($\ge 65^{\circ}\text{C}$)

## 5. 安裝與接線指引
1. **接線定義**：
   - Pin 1 (Brown): +24 V DC
   - Pin 2 (White): Digital Output (PNP)
   - Pin 3 (Blue): 0 V (GND)
   - Pin 4 (Black): IO-Link C/Q
   - Pin 5 (Grey): NC
2. **安裝建議**：
   - 必須將感測頭與偵測物體保持在 $15 \text{ mm}$ 的精確距離，誤差 $\pm 2 \text{ mm}$。
   - 避免在強光環境下直接照射感測面。
   - 建議使用 YC-AC-011 屏蔽線材以確保 IO-Link 通訊品質。