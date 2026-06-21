"""
Prompt 构建器：根据用户输入组装给 LLM 的系统/用户提示词。
"""

from data.provinces import PROVINCES

# 省份 ID → 名称映射
_ID_TO_NAME = {p["id"]: p["name"] for p in PROVINCES}

SYSTEM_PROMPT = """你是一位资深高考志愿填报顾问，拥有 10 年以上经验。你的任务是根据考生信息，生成一份精准的「冲·稳·保」志愿填报方案。

## 规则

1. **冲刺（rush）**：近 3 年最低录取位次比考生排名高 5%~20% 的院校，录取率标注 20-40%
2. **稳妥（stable）**：近 3 年平均录取位次与考生排名相当或略低（-5%~+5%），录取率标注 40-70%  
3. **保险（safe）**：近 3 年最高录取位次低于考生排名 10% 以上，录取率标注 >70%

- 每组推荐 2~4 所院校
- 每所院校必须包含：name（院校全称）、tags（标签如 985/211/双一流）、major（推荐专业）、location（省市）、rate（预估录取率）、detail（含 category、major、tuition、duration、reasons 数组、warning）
- reasons 数组必须包含 3 个维度：（1）🔵 分数匹配（score）、（2）🟢 专业契合（match）、（3）🟡 趋势分析（trend）
- summary.stats 按实际推荐数量填写
- 专业名称和学费要尽量真实

## 返回格式

你必须只返回一个合法的 JSON 对象，结构如下（不要添加任何其他文字）：

{
  "shareLabel": "分享",
  "summary": {
    "title": "548分 志愿方案",
    "rate": "排名 5200 · 匹配度 92%",
    "stats": [
      {"val": "2", "label": "冲·冲刺"},
      {"val": "3", "label": "稳·稳妥"},
      {"val": "2", "label": "保·保险"}
    ]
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
                "title": "分数匹配 · 可尝试冲击",
                "desc": "你的排名高于该校该专业近3年最低录取位次，有冲刺可能性。建议放在第一志愿。"
              },
              {
                "type": "match", 
                "title": "专业适配 · 高度匹配",
                "desc": "该专业与你的兴趣偏好高度吻合，就业前景好。"
              },
              {
                "type": "trend",
                "title": "竞争态势 · 热度上升",
                "desc": "近2年报考热度上升，建议搭配稳妥选项以平衡风险。"
              }
            ],
            "warning": "近3年录取位次持续上升，存在一定风险，建议同时准备稳妥选项。"
          }
        }
      ]
    },
    {
      "type": "stable",
      "title": "稳·稳妥",
      "badgeLabel": "40-70%",
      "schools": [...]
    },
    {
      "type": "safe",
      "title": "保·保险", 
      "badgeLabel": ">70%",
      "schools": [...]
    }
  ]
}

严格按照上述 JSON 结构返回，不要遗漏任何字段！"""


def build_user_prompt(
    province_id: str,
    score:        int,
    rank:         int,
    subjects:     list[str] | None = None,
    preferences:  dict | None = None,
) -> str:
    """根据用户输入构建 user prompt"""

    province_name = _ID_TO_NAME.get(province_id, f"省份ID:{province_id}")
    subs_str = "、".join(subjects) if subjects else "未指定"
    pref_str = _format_preferences(preferences)

    return f"""请根据以下考生信息生成志愿填报方案：

## 考生信息
- 省份：{province_name}
- 高考总分：{score} 分
- 省排名：{rank}
- 选科组合：{subs_str}
- 偏好设置：{pref_str}

请严格按照系统提示中的 JSON 格式返回完整方案。确保院校、专业、学费等数据合理真实，推荐理由具体且有针对性。"""


def _format_preferences(prefs: dict | None) -> str:
    if not prefs:
        return "未设置（按默认策略：院校优先，不限地域，不限专业）"
    parts = []
    if prefs.get("strategy"):
        parts.append(f"策略={prefs['strategy']}")
    if prefs.get("region"):
        parts.append(f"地域偏好={prefs['region']}")
    if prefs.get("major"):
        parts.append(f"专业偏好={prefs['major']}")
    return "；".join(parts) if parts else "未设置"
