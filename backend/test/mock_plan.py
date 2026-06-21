"""
测试数据：志愿方案
原 test_data.js → s06
"""

MOCK_PLAN = {
    "shareLabel": "分享",
    "summary": {
        "title": "方案摘要",
        "rate": "92% 分数利用率",
        "stats": [
            {"val": "12", "label": "冲·冲刺"},
            {"val": "24", "label": "稳·稳妥"},
            {"val": "12", "label": "保·保险"},
        ],
    },
    "groups": [
        {
            "type": "rush",
            "title": "冲·冲刺",
            "badgeLabel": "20-40%",
            "schools": [
                {
                    "name": "武汉大学",
                    "rank": "冲",
                    "tags": ["985", "211"],
                    "major": "计算机科学与技术",
                    "location": "湖北 武汉",
                    "rate": "32%",
                    "detail": {
                        "category": "985",
                        "双一流标签": "双一流",
                        "major": "计算机科学与技术",
                        "tuition": "5850",
                        "duration": "四年",
                        "reasons": [
                            {
                                "type": "score",
                                "title": "🔵 分数匹配 · 可尝试冲击",
                                "desc": "你的排名5200高于该校计算机专业近3年最低录取位次（5800~6200），有冲刺可能性。建议放在第二志愿。"
                            },
                            {
                                "type": "match",
                                "title": "🟢 专业适配 · 高度匹配",
                                "desc": "计算机科学与技术是你的偏好首选。该校该专业就业率99%，与你的直接就业规划高度吻合。"
                            },
                            {
                                "type": "trend",
                                "title": "🟡 竞争态势 · 热度上升",
                                "desc": "该校计算机专业近2年报考热度上升15%，建议搭配稳妥选项以平衡风险。"
                            },
                        ],
                        "warning": "近3年录取位次持续上升趋势明显（2023: 6200 → 2024: 5950 → 2025: 5800），2026年预计位次可能进一步上移至 5500 左右，存在一定风险。"
                    },
                },
                {
                    "name": "华中科技大学",
                    "rank": "冲",
                    "tags": ["985"],
                    "major": "软件工程",
                    "location": "湖北 武汉",
                    "rate": "28%",
                    "detail": {
                        "category": "985",
                        "major": "软件工程",
                        "tuition": "5850",
                        "duration": "四年",
                        "reasons": [
                            {
                                "type": "score",
                                "title": "🔵 分数匹配 · 可尝试冲击",
                                "desc": "近3年最低录取位次6200~6500，你的排名5200有轻微冲刺空间。"
                            },
                            {
                                "type": "match",
                                "title": "🟢 专业适配 · 高度匹配",
                                "desc": "软件工程属计算机大类，就业率98%+，与你的职业规划高度匹配。"
                            },
                            {
                                "type": "trend",
                                "title": "🟡 竞争态势 · 热度上升",
                                "desc": "该校软件工程近年报考热度持续上升，竞争激烈。"
                            },
                        ],
                        "warning": "近3年录取位次波动较大，需关注大小年规律。"
                    },
                },
            ],
        },
        {
            "type": "stable",
            "title": "稳·稳妥",
            "badgeLabel": "40-70%",
            "schools": [
                {
                    "name": "西安电子科技大学",
                    "rank": "稳",
                    "tags": ["211"],
                    "major": "电子信息工程",
                    "location": "陕西 西安",
                    "rate": "56%",
                    "detail": {
                        "category": "211",
                        "major": "电子信息工程",
                        "tuition": "5500",
                        "duration": "四年",
                        "reasons": [
                            {
                                "type": "score",
                                "title": "🔵 分数匹配 · 稳妥录取",
                                "desc": "近3年平均录取位次4900，你的排名5200在安全范围内。"
                            },
                            {
                                "type": "match",
                                "title": "🟢 专业适配 · 高度匹配",
                                "desc": "电子信息工程就业面广，薪资水平高，符合你的偏好。"
                            },
                            {
                                "type": "trend",
                                "title": "🟡 竞争态势 · 稳中微升",
                                "desc": "该校该专业近年热度稳定，录取波动小。"
                            },
                        ],
                        "warning": "该校电子信息类专业在互联网行业认可度持续走高。"
                    },
                },
                {
                    "name": "西南交通大学",
                    "rank": "稳",
                    "tags": ["211"],
                    "major": "计算机类",
                    "location": "四川 成都",
                    "rate": "62%",
                    "detail": {
                        "category": "211",
                        "major": "计算机类",
                        "tuition": "4900",
                        "duration": "四年",
                        "reasons": [
                            {
                                "type": "score",
                                "title": "🔵 分数匹配 · 稳妥录取",
                                "desc": "近3年平均位次4600，你的排名有充裕空间。"
                            },
                            {
                                "type": "match",
                                "title": "🟢 专业适配 · 高度匹配",
                                "desc": "计算机类专业就业前景好，成都互联网产业快速发展。"
                            },
                            {
                                "type": "trend",
                                "title": "🟡 竞争态势 · 温和上涨",
                                "desc": "近年来成都吸引力增加，报考热度有所上升。"
                            },
                        ],
                        "warning": "成都互联网产业发展迅速，未来竞争可能加剧。"
                    },
                },
            ],
        },
        {
            "type": "safe",
            "title": "保·保险",
            "badgeLabel": ">70%",
            "schools": [],
        },
    ],
}
