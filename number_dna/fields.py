# -*- coding: utf-8 -*-
"""八大磁場的資料：對應的數對與解讀文字。"""

from typing import Dict, List

# 磁場 -> 對應的兩位數字組合
FIELD_PAIRS: Dict[str, List[str]] = {
    "伏位": ["00", "11", "22", "33", "44", "66", "77", "88", "99"],
    "生氣": ["14", "41", "67", "76", "39", "93", "28", "82"],
    "天醫": ["13", "31", "68", "86", "49", "94", "27", "72"],
    "延年": ["19", "91", "78", "87", "34", "43", "26", "62"],
    "六煞": ["16", "61", "74", "47", "38", "83", "92", "29"],
    "絕命": ["12", "21", "69", "96", "84", "48", "37", "73"],
    "禍害": ["17", "71", "98", "89", "64", "46", "32", "23"],
    "五鬼": ["18", "81", "97", "79", "36", "63", "42", "24"],
}

GOOD_FIELDS = ["伏位", "生氣", "天醫", "延年"]

# 磁場 -> 解讀文字，鍵對應 models.FieldDetail 的欄位
FIELD_INFO: Dict[str, Dict[str, str]] = {
    "伏位": {
        "keywords": "蓄勢待發、狀況延續、臥虎藏龍",
        "strengths": "有耐心、責任心強、幽默風趣、善於溝通協調",
        "weaknesses": "矛盾交錯、沒有安全感、主觀意識強、作風保守",
        "financial_strategy": "耐心積累，穩健投資，適合選擇風險較低、回報穩定的金融產品",
        "relationship_advice": "尋求穩定與安全感，在互動中需要耐心溝通",
    },
    "生氣": {
        "keywords": "貴人、轉機、好名聲",
        "strengths": "樂天派、凡事不強求、熱心助人、擁有好人緣",
        "weaknesses": "企圖心不旺盛，由於對任何事不強求隨遇而安",
        "financial_strategy": "積極開拓，慎選機遇，避免盲目跟風",
        "relationship_advice": "積極互動，珍惜緣分，避免過度追求新鮮感",
    },
    "天醫": {
        "keywords": "主大才、天生聰穎、文筆好",
        "strengths": "賺錢有如神助、諸事順遂、外型氣質俱佳",
        "weaknesses": "極度善良，偶爾會被蒙騙",
        "financial_strategy": "智慧投資，行善積福，防範詐騙",
        "relationship_advice": "關懷對方，共同成長，給予情感支持",
    },
    "延年": {
        "keywords": "意志堅定的領袖格局",
        "strengths": "決斷力強、內斂成熟",
        "weaknesses": "缺少彈性變通，做事強勢，一板一眼",
        "financial_strategy": "領導風範，規劃未來，長期財務規劃",
        "relationship_advice": "領導與支持，平衡關係，聆聽對方意見",
    },
    "六煞": {
        "keywords": "情感、婚姻、或人際關係方面糾葛",
        "strengths": "異性緣特別好、具有俊男美女的外貌",
        "weaknesses": "總是為情所困，感情、事業、工作不順遂",
        "financial_strategy": "和諧人際，謹慎合作，明確權責界限",
        "relationship_advice": "和諧相處，避免糾纏，設定清晰界限",
    },
    "絕命": {
        "keywords": "高IQ低EQ、大起大落的極端特質",
        "strengths": "反應靈敏、善於謀略，重視精神層面",
        "weaknesses": "缺乏圓融、執著己見",
        "financial_strategy": "冷靜應對，規避風險，避免情緒化決策",
        "relationship_advice": "情緒管理，避免極端，冷靜處理糾紛",
    },
    "禍害": {
        "keywords": "口舌、病弱、心機",
        "strengths": "辯才無礙、能言善道",
        "weaknesses": "口舌之爭不斷、身體狀況不佳",
        "financial_strategy": "口才服人，謹慎決策，避免過度自信",
        "relationship_advice": "慎選言辭，避免衝突，注意言辭影響",
    },
    "五鬼": {
        "keywords": "最有才華但最不穩定、際遇波折",
        "strengths": "鬼才洋溢、快速的學習力",
        "weaknesses": "變動太快，難以產生安定力量",
        "financial_strategy": "創新思維，謹慎投資，避免忽視風險",
        "relationship_advice": "創新互動，忠誠為本，保持透明度",
    },
}
