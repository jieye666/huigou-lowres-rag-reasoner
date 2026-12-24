# -*- coding: utf-8 -*-
"""Deterministic dataset generator modeled on HuiGou's 60-SKU schema.

Builds:
- data/catalog_60skus.json (60 SKUs, 42 brands, 17 subcategories, 3 parent categories)
- data/spec_registry.json (frame slot/facet definitions for 17 subcategories)
- data/orders.json (10 timestamped orders with +08:00 timezone)
- data/platform_rules.json (3 formal rules: return_7d, price_guarantee_15d, shipping_insurance)
- data/swahili_lexicon.json (17 base terms, 17 paraphrases, 17 noisy/code-switched variants)
- data/lowres_qa_benchmark.json (236 paired Swahili QA + 68 noisy drift QA)
- data/multihop_qa_benchmark.json (2-to-4 hop KG QA with SKU-grouped train/val/test split)
- data/aftersales_cases.json (structured arbitration & Zadeh paradox test cases)
"""

from __future__ import annotations

import json
import random
from pathlib import Path
from typing import Any, Dict, List

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"

PARENT_CATEGORIES = {
    "3c": "3C数码",
    "apparel": "服饰鞋包",
    "skincare": "美妆个护",
}

# 17 subcategories with Swahili base terms, paraphrase terms, noisy/code-switched terms, and frame specs
SUBCATEGORIES: Dict[str, Dict[str, Any]] = {
    "laptop_bag": {
        "zh_name": "笔记本电脑包",
        "parent": "3c",
        "sw_base": "begi la kompyuta",
        "sw_paraphrase": "mkoba wa kompyuta",
        "sw_noisy": "begi ya kompyta",
        "sw_ood": "kipochi cha pc",
        "specs": {
            "screen_size": {"zh": "屏幕尺寸", "unit": "寸", "range": [13.0, 17.3]},
            "weight_g": {"zh": "重量", "unit": "g", "range": [320, 980]},
        },
    },
    "gan_charger": {
        "zh_name": "氮化镓充电器",
        "parent": "3c",
        "sw_base": "chaja ya simu",
        "sw_paraphrase": "kifaa cha kuchaji",
        "sw_noisy": "chaja y simu",
        "sw_ood": "adapta ya umeme",
        "specs": {
            "power_w": {"zh": "输出功率", "unit": "W", "range": [20, 140]},
            "ports": {"zh": "接口数", "unit": "个", "range": [1, 4]},
        },
    },
    "docking_station": {
        "zh_name": "拓展坞",
        "parent": "3c",
        "sw_base": "kituo cha uunganisho",
        "sw_paraphrase": "kigawanyaji cha usb",
        "sw_noisy": "kituo cha uunganish",
        "sw_ood": "adapta ya bandari",
        "specs": {
            "ports": {"zh": "接口数", "unit": "个", "range": [4, 12]},
            "power_w": {"zh": "供电功率", "unit": "W", "range": [60, 100]},
        },
    },
    "mech_keyboard": {
        "zh_name": "机械键盘",
        "parent": "3c",
        "sw_base": "kibodi ya mitambo",
        "sw_paraphrase": "kibodi ya kompyuta",
        "sw_noisy": "kibodi mitambo",
        "sw_ood": "ubao wa kuchapa",
        "specs": {
            "keys": {"zh": "按键数", "unit": "键", "range": [61, 108]},
            "weight_g": {"zh": "重量", "unit": "g", "range": [520, 1350]},
        },
    },
    "anc_headphone": {
        "zh_name": "头戴式降噪耳机",
        "parent": "3c",
        "sw_base": "vipokea sauti",
        "sw_paraphrase": "hedifoni",
        "sw_noisy": "vipokea saut",
        "sw_ood": "spika za masikio",
        "specs": {
            "battery_h": {"zh": "续航时长", "unit": "h", "range": [20, 65]},
            "noise_db": {"zh": "降噪深度", "unit": "dB", "range": [30, 50]},
        },
    },
    "power_bank": {
        "zh_name": "移动电源",
        "parent": "3c",
        "sw_base": "betri ya akiba",
        "sw_paraphrase": "benki ya umeme",
        "sw_noisy": "betri y akiba",
        "sw_ood": "hifadhi ya nguvu",
        "specs": {
            "capacity_mah": {"zh": "容量", "unit": "mAh", "range": [5000, 30000]},
            "power_w": {"zh": "快充功率", "unit": "W", "range": [18, 100]},
        },
    },
    "usb_cable": {
        "zh_name": "快充数据线",
        "parent": "3c",
        "sw_base": "waya wa kuchaji",
        "sw_paraphrase": "kebo ya data",
        "sw_noisy": "waya kuchaji",
        "sw_ood": "kamba ya simu",
        "specs": {
            "length_m": {"zh": "线长", "unit": "m", "range": [0.5, 3.0]},
            "power_w": {"zh": "承载功率", "unit": "W", "range": [60, 240]},
        },
    },
    "wireless_mouse": {
        "zh_name": "无线鼠标",
        "parent": "3c",
        "sw_base": "panya wa kompyuta",
        "sw_paraphrase": "kipanya kisichotumia waya",
        "sw_noisy": "panya kompyuta",
        "sw_ood": "kielekezi cha mkono",
        "specs": {
            "dpi": {"zh": "DPI", "unit": "DPI", "range": [1600, 26000]},
            "weight_g": {"zh": "重量", "unit": "g", "range": [45, 115]},
        },
    },
    "hoodie": {
        "zh_name": "卫衣",
        "parent": "apparel",
        "sw_base": "sweta yenye kofia",
        "sw_paraphrase": "hudi ya pamba",
        "sw_noisy": "sweta y kofia",
        "sw_ood": "vazi la baridi",
        "specs": {
            "fabric_gsm": {"zh": "克重", "unit": "g/m²", "range": [260, 480]},
            "cotton_pct": {"zh": "含棉量", "unit": "%", "range": [60, 100]},
        },
    },
    "shell_jacket": {
        "zh_name": "冲锋衣",
        "parent": "apparel",
        "sw_base": "koti la mvua",
        "sw_paraphrase": "jaketi ya nje",
        "sw_noisy": "koti l mvua",
        "sw_ood": "nguo ya mlima",
        "specs": {
            "waterproof_mm": {"zh": "防水指数", "unit": "mm", "range": [5000, 20000]},
            "weight_g": {"zh": "重量", "unit": "g", "range": [320, 780]},
        },
    },
    "tshirt": {
        "zh_name": "T恤",
        "parent": "apparel",
        "sw_base": "fulana ya mikono mifupi",
        "sw_paraphrase": "shati la pamba",
        "sw_noisy": "fulana mikono",
        "sw_ood": "nguo ya joto",
        "specs": {
            "fabric_gsm": {"zh": "克重", "unit": "g/m²", "range": [160, 280]},
            "cotton_pct": {"zh": "含棉量", "unit": "%", "range": [80, 100]},
        },
    },
    "knit_cardigan": {
        "zh_name": "针织开衫",
        "parent": "apparel",
        "sw_base": "sweta ya vifungo",
        "sw_paraphrase": "koti la sufu",
        "sw_noisy": "sweta vifungo",
        "sw_ood": "blazi ya nyuzi",
        "specs": {
            "wool_pct": {"zh": "羊毛含量", "unit": "%", "range": [10, 65]},
            "weight_g": {"zh": "重量", "unit": "g", "range": [280, 560]},
        },
    },
    "cargo_pants": {
        "zh_name": "工装裤",
        "parent": "apparel",
        "sw_base": "suruali ya kazi",
        "sw_paraphrase": "suruali yenye mifuko",
        "sw_noisy": "suruali y kazi",
        "sw_ood": "vazi la miguu",
        "specs": {
            "pockets": {"zh": "口袋数", "unit": "个", "range": [4, 8]},
            "cotton_pct": {"zh": "含棉量", "unit": "%", "range": [55, 98]},
        },
    },
    "face_cream": {
        "zh_name": "面霜",
        "parent": "skincare",
        "sw_base": "krimu ya uso",
        "sw_paraphrase": "mafuta ya ngozi",
        "sw_noisy": "krimu y uso",
        "sw_ood": "dawa ya kupaka",
        "specs": {
            "volume_ml": {"zh": "容量", "unit": "ml", "range": [30, 100]},
            "ceramide_pct": {"zh": "修护浓度", "unit": "%", "range": [1, 5]},
        },
    },
    "cleanser": {
        "zh_name": "氨基酸洁面",
        "parent": "skincare",
        "sw_base": "sabuni ya uso",
        "sw_paraphrase": "kisafisha uso",
        "sw_noisy": "sabuni y uso",
        "sw_ood": "povu la kuosha",
        "specs": {
            "volume_ml": {"zh": "容量", "unit": "ml", "range": [80, 200]},
            "ph_value": {"zh": "pH值", "unit": "pH", "range": [5.0, 6.5]},
        },
    },
    "sunscreen": {
        "zh_name": "防晒霜",
        "parent": "skincare",
        "sw_base": "krimu ya jua",
        "sw_paraphrase": "kinga ya mionzi",
        "sw_noisy": "krimu y jua",
        "sw_ood": "losheni ya mwanga",
        "specs": {
            "volume_ml": {"zh": "容量", "unit": "ml", "range": [30, 100]},
            "spf": {"zh": "防晒指数", "unit": "SPF", "range": [30, 50]},
        },
    },
    "toner": {
        "zh_name": "爽肤水",
        "parent": "skincare",
        "sw_base": "maji ya ngozi",
        "sw_paraphrase": "tona ya uso",
        "sw_noisy": "maji y ngozi",
        "sw_ood": "kinywaji cha ngozi",
        "specs": {
            "volume_ml": {"zh": "容量", "unit": "ml", "range": [120, 400]},
            "alcohol_free": {"zh": "无酒精", "unit": "", "enum": ["是", "否"]},
        },
    },
}

# Exactly 60 SKUs, 42 unique brands, 17 subcategories — multi-SKU brands mimic Report 5 hard negatives!
RAW_SKUS = [
    # UGREEN (4 SKUs - multi-SKU brand for hard negative testing)
    ("SKU-3C-001", "UGREEN", "laptop_bag", "绿联15.6寸防震笔记本电脑包", 25.9, 15.9, 180, {"screen_size": 15.6, "weight_g": 410}),
    ("SKU-3C-002", "UGREEN", "gan_charger", "绿联100W氮化镓四口充电器", 249.0, 199.0, 110, {"power_w": 100, "ports": 4}),
    ("SKU-3C-003", "UGREEN", "docking_station", "绿联十合一Type-C拓展坞", 229.0, 179.0, 95, {"ports": 10, "power_w": 100}),
    ("SKU-3C-004", "UGREEN", "usb_cable", "绿联240W编织快充数据线2m", 49.0, 35.0, 260, {"length_m": 2.0, "power_w": 240}),
    # Baseus (4 SKUs - multi-SKU brand with intentional same-original-price collision!)
    ("SKU-3C-005", "Baseus", "gan_charger", "倍思65W氮化镓快充头", 99.0, 79.0, 140, {"power_w": 65, "ports": 3}),
    ("SKU-3C-006", "Baseus", "docking_station", "倍思八合一金属拓展坞", 199.0, 149.0, 82, {"ports": 8, "power_w": 100}),
    ("SKU-3C-007", "Baseus", "anc_headphone", "倍思Bowie主动降噪头戴耳机", 199.0, 159.0, 74, {"battery_h": 50, "noise_db": 43}),
    ("SKU-3C-008", "Baseus", "power_bank", "倍思20000mAh数显移动电源", 139.0, 109.0, 125, {"capacity_mah": 20000, "power_w": 65}),
    # Anker (3 SKUs - note SKU-3C-009 is 30W charger held out as distractor like Report 5)
    ("SKU-3C-009", "Anker", "gan_charger", "安克30W迷你氮化镓充电器", 55.0, 35.0, 150, {"power_w": 30, "ports": 1}),
    ("SKU-3C-010", "Anker", "power_bank", "安克10000mAh磁吸移动电源", 199.0, 169.0, 68, {"capacity_mah": 10000, "power_w": 30}),
    ("SKU-3C-011", "Anker", "usb_cable", "安克100W液态硅胶数据线1.5m", 69.0, 49.0, 210, {"length_m": 1.5, "power_w": 100}),
    # Edifier (2 SKUs)
    ("SKU-3C-012", "Edifier", "anc_headphone", "漫步者W820NB头戴式降噪耳机", 299.0, 239.0, 92, {"battery_h": 49, "noise_db": 43}),
    ("SKU-3C-013", "Edifier", "wireless_mouse", "漫步者G3M双模轻量化无线鼠标", 189.0, 149.0, 60, {"dpi": 26000, "weight_g": 63}),
    # Other 3C brands (multi-brand coverage + conflict relaxation pairs)
    ("SKU-3C-014", "TOMTOC", "laptop_bag", "TOMTOC 17.3寸防震游戏本电脑包", 39.9, 29.9, 55, {"screen_size": 17.3, "weight_g": 680}),
    ("SKU-3C-015", "wiwu", "laptop_bag", "WIWU 14寸防水内胆电脑包", 29.0, 19.9, 130, {"screen_size": 14.0, "weight_g": 360}),
    ("SKU-3C-016", "Targus", "laptop_bag", "泰格斯16寸商务通勤电脑包", 189.0, 145.0, 48, {"screen_size": 16.0, "weight_g": 790}),
    ("SKU-3C-017", "Incase", "laptop_bag", "Incase 13.3寸轻薄保护电脑包", 159.0, 119.0, 66, {"screen_size": 13.3, "weight_g": 340}),
    ("SKU-3C-018", "Keychron", "mech_keyboard", "Keychron K2无线机械键盘84键", 429.0, 369.0, 45, {"keys": 84, "weight_g": 794}),
    ("SKU-3C-019", "VGN", "mech_keyboard", "VGN S99三模客制化机械键盘", 359.0, 299.0, 58, {"keys": 99, "weight_g": 1150}),
    ("SKU-3C-020", "RK", "mech_keyboard", "RK R65热插拔紧凑机械键盘", 219.0, 179.0, 88, {"keys": 65, "weight_g": 640}),
    ("SKU-3C-021", "Akko", "mech_keyboard", "Akko 5108B全尺寸机械键盘", 399.0, 329.0, 42, {"keys": 108, "weight_g": 1240}),
    ("SKU-3C-022", "Sony", "anc_headphone", "索尼WH-CH720N无线降噪耳机", 699.0, 549.0, 35, {"battery_h": 35, "noise_db": 45}),
    ("SKU-3C-023", "Soundcore", "anc_headphone", "声阔Space One头戴降噪耳机", 499.0, 399.0, 52, {"battery_h": 55, "noise_db": 48}),
    ("SKU-3C-024", "Cuktech", "power_bank", "酷态科15号20000mAh移动电源", 269.0, 219.0, 64, {"capacity_mah": 20000, "power_w": 100}),
    ("SKU-3C-025", "Romoss", "power_bank", "罗马仕30000mAh大容量充电宝", 119.0, 89.0, 145, {"capacity_mah": 30000, "power_w": 22}),
    ("SKU-3C-026", "Sharge", "power_bank", "闪极随行10000mAh快充移动电源", 179.0, 139.0, 50, {"capacity_mah": 10000, "power_w": 35}),
    ("SKU-3C-027", "Hagibis", "docking_station", "海备思6合1便携拓展坞", 129.0, 89.0, 108, {"ports": 6, "power_w": 85}),
    ("SKU-3C-028", "Alogic", "docking_station", "Alogic 12合1桌面扩展坞", 369.0, 289.0, 27, {"ports": 12, "power_w": 100}),
    ("SKU-3C-029", "Logitech", "wireless_mouse", "罗技G304轻量化无线鼠标", 229.0, 179.0, 160, {"dpi": 12000, "weight_g": 99}),
    ("SKU-3C-030", "Razer", "wireless_mouse", "雷蛇八岐大蛇V2无线鼠标", 299.0, 229.0, 72, {"dpi": 18000, "weight_g": 60}),
    ("SKU-3C-031", "MCHOSE", "wireless_mouse", "迈从A5三模游戏无线鼠标", 149.0, 119.0, 96, {"dpi": 26000, "weight_g": 59}),
    ("SKU-3C-032", "Belkin", "usb_cable", "贝尔金60W双头C口数据线1m", 79.0, 59.0, 112, {"length_m": 1.0, "power_w": 60}),
    ("SKU-3C-033", "NativeUnion", "gan_charger", "NativeUnion 45W双口氮化镓充电器", 189.0, 149.0, 41, {"power_w": 45, "ports": 2}),
    ("SKU-3C-034", "Satechi", "gan_charger", "Satechi 140W桌面氮化镓充电器", 459.0, 389.0, 29, {"power_w": 140, "ports": 4}),
    ("SKU-3C-035", "JSAUX", "laptop_bag", "JSAUX 15.6寸双肩防泼水电脑包", 149.0, 109.0, 84, {"screen_size": 15.6, "weight_g": 620}),
    # Apparel (15 SKUs - note SKU-APP-003 & 004 match Report 3 4-hop chain!)
    ("SKU-APP-001", "Uniqlo", "tshirt", "优衣库U系列重磅纯棉圆领T恤", 99.0, 79.0, 240, {"fabric_gsm": 240, "cotton_pct": 100}),
    ("SKU-APP-002", "Uniqlo", "knit_cardigan", "优衣库美利奴羊毛针织开衫", 249.0, 199.0, 118, {"wool_pct": 55, "weight_g": 360}),
    ("SKU-APP-003", "Pelliot", "hoodie", "伯希和抓绒加厚连帽卫衣", 189.0, 139.0, 95, {"fabric_gsm": 380, "cotton_pct": 72}),
    ("SKU-APP-004", "Camel", "hoodie", "骆驼重磅纯棉复古连帽卫衣", 199.0, 159.0, 130, {"fabric_gsm": 420, "cotton_pct": 95}),
    ("SKU-APP-005", "Camel", "shell_jacket", "骆驼三合一防风防水冲锋衣", 459.0, 349.0, 82, {"waterproof_mm": 15000, "weight_g": 680}),
    ("SKU-APP-006", "Kailas", "shell_jacket", "凯乐石轻量徒步硬壳冲锋衣", 899.0, 729.0, 33, {"waterproof_mm": 20000, "weight_g": 410}),
    ("SKU-APP-007", "Toread", "shell_jacket", "探路者透气户外防泼水冲锋衣", 399.0, 299.0, 71, {"waterproof_mm": 10000, "weight_g": 540}),
    ("SKU-APP-008", "NorthFace", "shell_jacket", "北面DryVent经典防水冲锋衣", 1199.0, 959.0, 24, {"waterproof_mm": 18000, "weight_g": 520}),
    ("SKU-APP-009", "Decathlon", "tshirt", "迪卡侬透气速干运动T恤", 69.0, 49.0, 210, {"fabric_gsm": 170, "cotton_pct": 82}),
    ("SKU-APP-010", "Carhartt", "tshirt", "Carhartt K87重磅口袋T恤", 169.0, 129.0, 91, {"fabric_gsm": 265, "cotton_pct": 100}),
    ("SKU-APP-011", "Champion", "hoodie", "冠军基础款刺绣连帽卫衣", 299.0, 239.0, 62, {"fabric_gsm": 360, "cotton_pct": 85}),
    ("SKU-APP-012", "MUJI", "knit_cardigan", "无印良品棉混纺基础针织开衫", 229.0, 179.0, 86, {"wool_pct": 20, "weight_g": 340}),
    ("SKU-APP-013", "COS", "knit_cardigan", "COS极简宽松罗纹针织开衫", 490.0, 379.0, 31, {"wool_pct": 60, "weight_g": 470}),
    ("SKU-APP-014", "Dickies", "cargo_pants", "Dickies 874多口袋直筒工装裤", 259.0, 199.0, 105, {"pockets": 6, "cotton_pct": 65}),
    ("SKU-APP-015", "Gramicci", "cargo_pants", "Gramicci户外宽松束脚工装裤", 429.0, 339.0, 49, {"pockets": 6, "cotton_pct": 92}),
    ("SKU-APP-016", "Lee", "cargo_pants", "Lee水洗耐磨直筒工装裤", 319.0, 249.0, 74, {"pockets": 7, "cotton_pct": 96}),
    # Skincare (9 SKUs - intentional same-original-price collision on 59.0!)
    ("SKU-SKN-001", "CeraVe", "face_cream", "适乐肤神经酰胺修护保湿面霜", 139.0, 109.0, 140, {"volume_ml": 85, "ceramide_pct": 3}),
    ("SKU-SKN-002", "CeraVe", "cleanser", "适乐肤水润温和氨基酸洁面", 59.0, 45.0, 165, {"volume_ml": 150, "ph_value": 5.5}),
    ("SKU-SKN-003", "LaRoche", "face_cream", "理肤泉B5多效修护保湿面霜", 159.0, 129.0, 112, {"volume_ml": 40, "ceramide_pct": 4}),
    ("SKU-SKN-004", "Winona", "face_cream", "薇诺娜特护修护保湿面霜", 199.0, 159.0, 98, {"volume_ml": 50, "ceramide_pct": 5}),
    ("SKU-SKN-005", "Freeplus", "cleanser", "芙丽芳丝净润氨基酸洁面乳", 129.0, 99.0, 185, {"volume_ml": 100, "ph_value": 5.8}),
    ("SKU-SKN-006", "Mistine", "sunscreen", "蜜丝婷小黄帽清爽防晒霜SPF50", 79.0, 59.0, 220, {"volume_ml": 40, "spf": 50}),
    ("SKU-SKN-007", "Anessa", "sunscreen", "安热沙小金瓶防水防晒霜SPF50+", 219.0, 179.0, 77, {"volume_ml": 60, "spf": 50}),
    ("SKU-SKN-008", "HadaLabo", "toner", "肌研极润保湿透明质酸爽肤水", 89.0, 65.0, 154, {"volume_ml": 170, "alcohol_free": "是"}),
    ("SKU-SKN-009", "KiehlS", "toner", "科颜氏金盏花舒缓植萃爽肤水", 329.0, 259.0, 58, {"volume_ml": 250, "alcohol_free": "是"}),
]

assert len(RAW_SKUS) == 60, f"Expected 60 SKUs, got {len(RAW_SKUS)}"


def build_catalog() -> List[Dict[str, Any]]:
    catalog = []
    for sku_id, brand, subcat, title, orig_price, final_price, stock, specs in RAW_SKUS:
        parent = SUBCATEGORIES[subcat]["parent"]
        catalog.append(
            {
                "sku_id": sku_id,
                "brand": brand,
                "subcategory": subcat,
                "subcategory_zh": SUBCATEGORIES[subcat]["zh_name"],
                "parent_category": parent,
                "parent_category_zh": PARENT_CATEGORIES[parent],
                "title": title,
                "original_price": float(orig_price),
                "final_price": float(final_price),
                "stock": int(stock),
                "specs": specs,
            }
        )
    return catalog


def build_spec_registry() -> Dict[str, Any]:
    return {
        "schema_version": "1.0",
        "parent_categories": PARENT_CATEGORIES,
        "subcategories": SUBCATEGORIES,
    }


def build_platform_rules() -> List[Dict[str, Any]]:
    return [
        {
            "rule_id": "RULE-RET-7D",
            "name": "7天无理由退货规则",
            "window_hours": 168.0,
            "anchor_field": "signed_at",
            "requires_unopened": True,
            "depends_on": None,
            "description": "签收起168小时内且商品完好未拆封可申请无理由退货。",
        },
        {
            "rule_id": "RULE-PG-15D",
            "name": "15天价格保护补差规则",
            "window_hours": 360.0,
            "anchor_field": "paid_at",
            "requires_unopened": False,
            "depends_on": None,
            "description": "支付起360小时内若当前到手价低于实付价，可申请退还差额。",
        },
        {
            "rule_id": "RULE-INS-01",
            "name": "运费险赔付规则",
            "window_hours": 168.0,
            "anchor_field": "signed_at",
            "requires_unopened": True,
            "depends_on": "RULE-RET-7D",
            "description": "依赖RULE-RET-7D，符合退货条件且含运费险时免退货运费。",
        },
    ]


def build_orders() -> List[Dict[str, Any]]:
    # Reference time used in deterministic tests: 2026-10-08T12:00:00+08:00
    return [
        {
            "order_id": "ORD-20261001-001",
            "sku_id": "SKU-3C-001",
            "status": "signed",
            "paid_at": "2026-10-01T10:00:00+08:00",
            "signed_at": "2026-10-04T12:00:00+08:00",
            "price_paid": 25.9,
            "is_opened": False,
            "has_insurance": True,
            "buyer_credit": 95,
            "blacklisted": False,
            "expected_sample_eligibility": "eligible_return_and_pg",
            "rules_ref": ["RULE-RET-7D", "RULE-PG-15D", "RULE-INS-01"],
            "evidence": {"sensor_g": 0.15, "cv_defect": 0.05, "risk_score": 0.05},
        },
        {
            "order_id": "ORD-20261001-002",
            "sku_id": "SKU-3C-005",
            "status": "signed",
            "paid_at": "2026-10-01T15:00:00+08:00",
            "signed_at": "2026-10-06T12:00:00+08:00",
            "price_paid": 89.0,
            "is_opened": True,
            "has_insurance": True,
            "buyer_credit": 88,
            "blacklisted": False,
            "expected_sample_eligibility": "reject_opened_pg_eligible",
            "rules_ref": ["RULE-RET-7D", "RULE-PG-15D"],
            "evidence": {"sensor_g": 0.12, "cv_defect": 0.08, "risk_score": 0.18},
        },
        {
            "order_id": "ORD-20261001-003",
            "sku_id": "SKU-APP-003",
            "status": "signed",
            "paid_at": "2026-10-01T09:00:00+08:00",
            "signed_at": "2026-10-05T10:00:00+08:00",
            "price_paid": 139.0,
            "is_opened": False,
            "has_insurance": True,
            "buyer_credit": 92,
            "blacklisted": False,
            "expected_sample_eligibility": "eligible_return",
            "rules_ref": ["RULE-RET-7D", "RULE-INS-01"],
            "evidence": {"sensor_g": 0.10, "cv_defect": 0.04, "risk_score": 0.08},
        },
        {
            "order_id": "ORD-20261001-004",
            "sku_id": "SKU-3C-012",
            "status": "signed",
            "paid_at": "2026-09-25T10:00:00+08:00",
            "signed_at": "2026-09-28T10:00:00+08:00",
            "price_paid": 239.0,
            "is_opened": False,
            "has_insurance": False,
            "buyer_credit": 82,
            "blacklisted": False,
            "expected_sample_eligibility": "expired_over_48h",
            "rules_ref": ["RULE-RET-7D", "RULE-PG-15D"],
            "evidence": {"sensor_g": 0.18, "cv_defect": 0.06, "risk_score": 0.14},
        },
        {
            "order_id": "ORD-20261001-005",
            "sku_id": "SKU-3C-018",
            "status": "signed",
            "paid_at": "2026-09-28T12:00:00+08:00",
            "signed_at": "2026-10-01T00:00:00+08:00",
            "price_paid": 389.0,
            "is_opened": False,
            "has_insurance": True,
            "buyer_credit": 96,
            "blacklisted": False,
            "expected_sample_eligibility": "micro_overdue_12h",
            "rules_ref": ["RULE-RET-7D", "RULE-PG-15D", "RULE-INS-01"],
            "evidence": {"sensor_g": 0.22, "cv_defect": 0.72, "risk_score": 0.08},
        },
        {
            "order_id": "ORD-20261001-006",
            "sku_id": "SKU-SKN-001",
            "status": "signed",
            "paid_at": "2026-09-29T08:00:00+08:00",
            "signed_at": "2026-10-01T00:00:00+08:00",
            "price_paid": 109.0,
            "is_opened": False,
            "has_insurance": True,
            "buyer_credit": 94,
            "blacklisted": False,
            "expected_sample_eligibility": "micro_overdue_12h_special",
            "rules_ref": ["RULE-RET-7D", "RULE-INS-01"],
            "evidence": {"sensor_g": 0.16, "cv_defect": 0.78, "risk_score": 0.10},
        },
        {
            "order_id": "ORD-20261001-007",
            "sku_id": "SKU-3C-002",
            "status": "signed",
            "paid_at": "2026-09-30T11:00:00+08:00",
            "signed_at": "2026-10-03T12:00:00+08:00",
            "price_paid": 199.0,
            "is_opened": False,
            "has_insurance": True,
            "buyer_credit": 91,
            "blacklisted": False,
            "expected_sample_eligibility": "extreme_conflict_zadeh",
            "rules_ref": ["RULE-RET-7D", "RULE-INS-01"],
            "evidence": {"sensor_g": 0.99, "cv_defect": 0.99, "risk_score": 0.02, "zadeh_extreme": True},
        },
        {
            "order_id": "ORD-20261001-008",
            "sku_id": "SKU-APP-005",
            "status": "signed",
            "paid_at": "2026-10-02T14:00:00+08:00",
            "signed_at": "2026-10-05T12:00:00+08:00",
            "price_paid": 349.0,
            "is_opened": True,
            "has_insurance": False,
            "buyer_credit": 55,
            "blacklisted": True,
            "expected_sample_eligibility": "blacklist_hard_reject",
            "rules_ref": ["RULE-RET-7D"],
            "evidence": {"sensor_g": 0.10, "cv_defect": 0.05, "risk_score": 0.92},
        },
        {
            "order_id": "ORD-20261001-009",
            "sku_id": "SKU-3C-024",
            "status": "signed",
            "paid_at": "2026-09-29T18:00:00+08:00",
            "signed_at": "2026-09-30T12:00:00+08:00",
            "price_paid": 219.0,
            "is_opened": False,
            "has_insurance": True,
            "buyer_credit": 76,
            "blacklisted": False,
            "expected_sample_eligibility": "micro_overdue_24h",
            "rules_ref": ["RULE-RET-7D", "RULE-INS-01"],
            "evidence": {"sensor_g": 0.86, "cv_defect": 0.25, "risk_score": 0.20},
        },
        {
            "order_id": "ORD-20261001-010",
            "sku_id": "SKU-SKN-006",
            "status": "signed",
            "paid_at": "2026-10-03T16:00:00+08:00",
            "signed_at": "2026-10-07T09:00:00+08:00",
            "price_paid": 79.0,
            "is_opened": False,
            "has_insurance": True,
            "buyer_credit": 89,
            "blacklisted": False,
            "expected_sample_eligibility": "eligible_return_and_pg",
            "rules_ref": ["RULE-RET-7D", "RULE-PG-15D", "RULE-INS-01"],
            "evidence": {"sensor_g": 0.08, "cv_defect": 0.03, "risk_score": 0.06},
        },
    ]


def build_lexicon() -> Dict[str, Any]:
    pairs = []
    for subcat, meta in SUBCATEGORIES.items():
        pairs.append(
            {
                "subcategory": subcat,
                "zh_name": meta["zh_name"],
                "sw_base": meta["sw_base"],
                "sw_paraphrase": meta["sw_paraphrase"],
                "sw_noisy": meta["sw_noisy"],
                "sw_ood": meta["sw_ood"],
            }
        )
    return {
        "language_pair": "sw-zh",
        "price_intents": {
            "sasa": "final_price",
            "leo": "final_price",
            "awali": "original_price",
            "zamani": "original_price",
        },
        "pairs": pairs,
    }


def build_lowres_qa(catalog: List[Dict[str, Any]]) -> Dict[str, Any]:
    """236 paired Swahili pricing QA (59 target SKUs * 2 expressions * 2 fields; Anker 30W held out)."""
    held_out = "SKU-3C-009"
    paired_questions = []
    noisy_questions = []
    qid = 1
    for sku in catalog:
        if sku["sku_id"] == held_out:
            continue
        meta = SUBCATEGORIES[sku["subcategory"]]
        for expr_type, sw_phrase in [("base", meta["sw_base"]), ("paraphrase", meta["sw_paraphrase"])]:
            for sw_intent, field in [("sasa", "final_price"), ("awali", "original_price")]:
                q_text = f"Bei ya {sw_intent} ya {sw_phrase} ({sku['brand']}) ni yuan ngapi?"
                paired_questions.append(
                    {
                        "id": f"SW-{qid:03d}",
                        "query": q_text,
                        "brand": sku["brand"],
                        "phrase": sw_phrase,
                        "expression_type": expr_type,
                        "price_intent": sw_intent,
                        "target_field": field,
                        "target_sku": sku["sku_id"],
                        "target_subcat": sku["subcategory"],
                        "gold_price": sku[field],
                    }
                )
                qid += 1

    # Add 68 noisy/typo/code-switch drift questions (17 subcategories * 2 SKUs * 2 variants)
    nid = 1
    seen_per_subcat: Dict[str, int] = {}
    for sku in catalog:
        if sku["sku_id"] == held_out:
            continue
        sc = sku["subcategory"]
        if seen_per_subcat.get(sc, 0) >= 2:
            continue
        seen_per_subcat[sc] = seen_per_subcat.get(sc, 0) + 1
        meta = SUBCATEGORIES[sc]
        for expr_type, sw_phrase in [("noisy", meta["sw_noisy"]), ("ood", meta["sw_ood"])]:
            q_text = f"Bei ya sasa ya {sw_phrase} ({sku['brand']}) ni yuan ngapi?"
            noisy_questions.append(
                {
                    "id": f"SWN-{nid:03d}",
                    "query": q_text,
                    "brand": sku["brand"],
                    "phrase": sw_phrase,
                    "expression_type": expr_type,
                    "price_intent": "sasa",
                    "target_field": "final_price",
                    "target_sku": sku["sku_id"],
                    "target_subcat": sc,
                    "gold_price": sku["final_price"],
                }
            )
            nid += 1

    return {
        "held_out_distractor": held_out,
        "paired_count": len(paired_questions),
        "noisy_count": len(noisy_questions),
        "paired_questions": paired_questions,
        "noisy_questions": noisy_questions,
    }


def build_multihop_qa(catalog: List[Dict[str, Any]], orders: List[Dict[str, Any]], rules: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Build 2-to-4 hop KG QA with SKU-grouped train/val/test split (seeded deterministically)."""
    rng = random.Random(2026)
    sku_map = {s["sku_id"]: s for s in catalog}
    rule_map = {r["rule_id"]: r for r in rules}
    by_subcat: Dict[str, List[Dict[str, Any]]] = {}
    for s in catalog:
        by_subcat.setdefault(s["subcategory"], []).append(s)

    questions: List[Dict[str, Any]] = []
    qid = 1

    # 2-hop: SKU -> subcat -> parent_cat
    for s in catalog:
        questions.append(
            {
                "id": f"MH-{qid:03d}",
                "group_sku": s["sku_id"],
                "hops": 2,
                "start_node": f"sku:{s['sku_id']}",
                "relation_template": ["belongs_to_subcat", "belongs_to_parent"],
                "target_type": "parent_category",
                "anchor_constraints": {},
                "gold_node": f"parent:{s['parent_category']}",
                "gold_value": s["parent_category_zh"],
                "question_zh": f"商品 {s['title']} ({s['sku_id']}) 属于哪个上级大类？",
            }
        )
        qid += 1

    # 2-hop: SKU -> spec_record -> spec_value (first numeric spec)
    for s in catalog:
        spec_key = next(iter(s["specs"].keys()))
        spec_val = s["specs"][spec_key]
        questions.append(
            {
                "id": f"MH-{qid:03d}",
                "group_sku": s["sku_id"],
                "hops": 2,
                "start_node": f"sku:{s['sku_id']}",
                "relation_template": ["has_spec", "spec_value"],
                "target_type": "spec_value",
                "anchor_constraints": {"1": f"spec:{s['sku_id']}:{spec_key}"},
                "gold_node": f"val:{spec_key}:{spec_val}",
                "gold_value": str(spec_val),
                "question_zh": f"商品 {s['sku_id']} 的 {SUBCATEGORIES[s['subcategory']]['specs'][spec_key]['zh']} 是多少？",
            }
        )
        qid += 1

    # 2-hop: Order -> SKU -> brand
    for o in orders:
        s = sku_map[o["sku_id"]]
        questions.append(
            {
                "id": f"MH-{qid:03d}",
                "group_sku": o["sku_id"],
                "hops": 2,
                "start_node": f"order:{o['order_id']}",
                "relation_template": ["ordered_sku", "has_brand"],
                "target_type": "brand",
                "anchor_constraints": {},
                "gold_node": f"brand:{s['brand']}",
                "gold_value": s["brand"],
                "question_zh": f"订单 {o['order_id']} 购买的商品属于哪个品牌？",
            }
        )
        qid += 1

    # 2-hop: Order -> RULE-RET-7D -> window_hours
    for o in orders:
        if "RULE-RET-7D" in o["rules_ref"]:
            r = rule_map["RULE-RET-7D"]
            questions.append(
                {
                    "id": f"MH-{qid:03d}",
                    "group_sku": o["sku_id"],
                    "hops": 2,
                    "start_node": f"order:{o['order_id']}",
                    "relation_template": ["refs_rule", "rule_window"],
                    "target_type": "window",
                    "anchor_constraints": {"1": "rule:RULE-RET-7D"},
                    "gold_node": f"window:{int(r['window_hours'])}",
                    "gold_value": f"{int(r['window_hours'])}h",
                    "question_zh": f"订单 {o['order_id']} 引用的退货规则时效窗口是多少小时？",
                }
            )
            qid += 1

    # 3-hop: SKU -> subcat -> sibling SKU -> brand (for SKUs with siblings)
    for s in catalog:
        siblings = [x for x in by_subcat[s["subcategory"]] if x["sku_id"] != s["sku_id"]]
        if not siblings:
            continue
        sib = siblings[0]
        questions.append(
            {
                "id": f"MH-{qid:03d}",
                "group_sku": s["sku_id"],
                "hops": 3,
                "start_node": f"sku:{s['sku_id']}",
                "relation_template": ["belongs_to_subcat", "subcat_has_sku", "has_brand"],
                "target_type": "brand",
                "anchor_constraints": {"2": f"sku:{sib['sku_id']}"},
                "gold_node": f"brand:{sib['brand']}",
                "gold_value": sib["brand"],
                "question_zh": f"与 {s['sku_id']} 同子类目的指定商品 {sib['sku_id']} 属于什么品牌？",
            }
        )
        qid += 1

    # 3-hop: Order -> SKU -> subcat -> parent_category
    for o in orders:
        s = sku_map[o["sku_id"]]
        questions.append(
            {
                "id": f"MH-{qid:03d}",
                "group_sku": o["sku_id"],
                "hops": 3,
                "start_node": f"order:{o['order_id']}",
                "relation_template": ["ordered_sku", "belongs_to_subcat", "belongs_to_parent"],
                "target_type": "parent_category",
                "anchor_constraints": {},
                "gold_node": f"parent:{s['parent_category']}",
                "gold_value": s["parent_category_zh"],
                "question_zh": f"订单 {o['order_id']} 关联商品的上级大类是什么？",
            }
        )
        qid += 1

    # 3-hop: Order -> RULE-INS-01 -> depends_on RULE-RET-7D -> anchor_field
    for o in orders:
        if "RULE-INS-01" in o["rules_ref"]:
            questions.append(
                {
                    "id": f"MH-{qid:03d}",
                    "group_sku": o["sku_id"],
                    "hops": 3,
                    "start_node": f"order:{o['order_id']}",
                    "relation_template": ["refs_rule", "depends_on", "rule_anchor"],
                    "target_type": "anchor_field",
                    "anchor_constraints": {"1": "rule:RULE-INS-01"},
                    "gold_node": "anchor:signed_at",
                    "gold_value": "signed_at",
                    "question_zh": f"订单 {o['order_id']} 运费险规则所依赖的前置规则起算字段是什么？",
                }
            )
            qid += 1

    # 4-hop: Order -> SKU -> subcat -> sibling SKU -> final_price (canonical Report 3 task!)
    for o in orders:
        s = sku_map[o["sku_id"]]
        siblings = [x for x in by_subcat[s["subcategory"]] if x["sku_id"] != s["sku_id"]]
        if not siblings:
            continue
        sib = siblings[0]
        questions.append(
            {
                "id": f"MH-{qid:03d}",
                "group_sku": o["sku_id"],
                "hops": 4,
                "start_node": f"order:{o['order_id']}",
                "relation_template": ["ordered_sku", "belongs_to_subcat", "subcat_has_sku", "has_final_price"],
                "target_type": "price",
                "anchor_constraints": {"3": f"sku:{sib['sku_id']}"},
                "gold_node": f"price:{sib['final_price']}",
                "gold_value": f"¥{sib['final_price']:.1f}",
                "question_zh": f"订单 {o['order_id']} 购买商品同子类目的 {sib['sku_id']}（{sib['title']}）当前到手价是多少？",
            }
        )
        qid += 1

    # Also add 4-hop SKU-based cross-brand price queries for more 4-hop coverage
    for s in catalog[:10]:
        siblings = [x for x in by_subcat[s["subcategory"]] if x["sku_id"] != s["sku_id"]]
        if not siblings:
            continue
        sib = siblings[-1]
        questions.append(
            {
                "id": f"MH-{qid:03d}",
                "group_sku": s["sku_id"],
                "hops": 4,
                "start_node": f"brand:{s['brand']}",
                "relation_template": ["brand_has_sku", "belongs_to_subcat", "subcat_has_sku", "has_final_price"],
                "target_type": "price",
                "anchor_constraints": {"1": f"sku:{s['sku_id']}", "3": f"sku:{sib['sku_id']}"},
                "gold_node": f"price:{sib['final_price']}",
                "gold_value": f"¥{sib['final_price']:.1f}",
                "question_zh": f"品牌 {s['brand']} 商品 {s['sku_id']} 同子类目的另一商品 {sib['sku_id']} 当前到手价是多少？",
            }
        )
        qid += 1

    # SKU-grouped split (36 train / 12 val / 12 test), ensuring every split has 4-hop questions
    sku_ids = [s["sku_id"] for s in catalog]
    rng.shuffle(sku_ids)
    train_skus = set(sku_ids[:36])
    val_skus = set(sku_ids[36:48])
    test_skus = set(sku_ids[48:])

    for q in questions:
        gs = q["group_sku"]
        if gs in train_skus:
            q["split"] = "train"
        elif gs in val_skus:
            q["split"] = "val"
        else:
            q["split"] = "test"

    # Rebalance 4-hop so test and val each have >= 4 four-hop questions
    hop4 = [q for q in questions if q["hops"] == 4]
    if sum(1 for q in hop4 if q["split"] == "val") < 4:
        for q in hop4:
            if q["split"] == "train":
                q["split"] = "val"
                if sum(1 for x in hop4 if x["split"] == "val") >= 4:
                    break
    if sum(1 for q in hop4 if q["split"] == "test") < 4:
        for q in hop4:
            if q["split"] == "train":
                q["split"] = "test"
                if sum(1 for x in hop4 if x["split"] == "test") >= 4:
                    break

    return {
        "total": len(questions),
        "splits": {
            "train": sum(1 for q in questions if q["split"] == "train"),
            "val": sum(1 for q in questions if q["split"] == "val"),
            "test": sum(1 for q in questions if q["split"] == "test"),
        },
        "hop_distribution": {
            "2": sum(1 for q in questions if q["hops"] == 2),
            "3": sum(1 for q in questions if q["hops"] == 3),
            "4": sum(1 for q in questions if q["hops"] == 4),
        },
        "questions": questions,
    }


def build_aftersales_cases() -> List[Dict[str, Any]]:
    return [
        {
            "case_id": "AS-001",
            "order_id": "ORD-20261001-001",
            "label": "常规合规退货+价保",
            "description": "签收72h未拆封、含运费险，且实付高于当前价",
        },
        {
            "case_id": "AS-002",
            "order_id": "ORD-20261001-002",
            "label": "已拆封硬拦截（价保符合）",
            "description": "签收48h但包装已拆封，退货硬拒但15天价保退差¥10.00",
        },
        {
            "case_id": "AS-003",
            "order_id": "ORD-20261001-006",
            "label": "微超期12h柔性特批",
            "description": "签收180h（微超期12h）、未拆封、高信誉94分，触发模糊关怀券",
        },
        {
            "case_id": "AS-004",
            "order_id": "ORD-20261001-007",
            "label": "极端证据冲突（Zadeh悖论 K=0.9999）",
            "description": "碰撞传感器判定物流全责0.9999，视觉质检判定商家全责0.9999",
        },
        {
            "case_id": "AS-005",
            "order_id": "ORD-20261001-008",
            "label": "黑名单一票否决",
            "description": "风险用户命中黑名单，Priority=100 短路剪枝直接拒退",
        },
        {
            "case_id": "AS-006",
            "order_id": "ORD-20261001-009",
            "label": "微超期24h中度信誉",
            "description": "签收192h（微超期24h）、未拆封、信誉76分、传感器异常",
        },
    ]


def main() -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    catalog = build_catalog()
    registry = build_spec_registry()
    rules = build_platform_rules()
    orders = build_orders()
    lexicon = build_lexicon()
    lowres = build_lowres_qa(catalog)
    multihop = build_multihop_qa(catalog, orders, rules)
    aftersales = build_aftersales_cases()

    outputs = {
        "catalog_60skus.json": catalog,
        "spec_registry.json": registry,
        "platform_rules.json": rules,
        "orders.json": orders,
        "swahili_lexicon.json": lexicon,
        "lowres_qa_benchmark.json": lowres,
        "multihop_qa_benchmark.json": multihop,
        "aftersales_cases.json": aftersales,
    }
    for name, payload in outputs.items():
        with (DATA_DIR / name).open("w", encoding="utf-8") as f:
            json.dump(payload, f, ensure_ascii=False, indent=2)

    human_eval_path = DATA_DIR / "human_eval_records.json"
    if not human_eval_path.exists():
        with human_eval_path.open("w", encoding="utf-8") as f:
            json.dump([], f, ensure_ascii=False, indent=2)

    print(f"SKUs: {len(catalog)}, Brands: {len({s['brand'] for s in catalog})}, Subcats: {len(SUBCATEGORIES)}")
    print(f"Low-res QA: {lowres['paired_count']} paired + {lowres['noisy_count']} noisy")
    print(f"Multi-hop QA: {multihop['total']} total | splits={multihop['splits']} | hops={multihop['hop_distribution']}")
    print(f"Orders: {len(orders)}, Rules: {len(rules)}, Aftersales cases: {len(aftersales)}")


if __name__ == "__main__":
    main()
