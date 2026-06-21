window.APP_JSON_DATA = {
  "app": {
    "name": "智愿",
    "subtitle": "AI驱动的志愿填报助手",
    "version": "1.0"
  },
  "statusBar": {
    "time": "9:41",
    "signal": "●●●●○",
    "wifi": "WiFi",
    "battery": "🔋"
  },
  "tabBar": [
    { "id": "home",    "label": "首页",   "icon": "🏠", "targetScreen": 0 },
    { "id": "schools", "label": "查院校", "icon": "🔍", "targetScreen": 7 },
    { "id": "majors",  "label": "查专业", "icon": "📖", "targetScreen": 7 },
    { "id": "mine",    "label": "我的",   "icon": "👤", "targetScreen": 8 }
  ],
  "screens": {
    "s01": {
      "cta": "新建方案 ›",
      "featureCards": [
        { "icon": "📋", "color": "purple", "title": "智能方案生成",  "desc": "3分钟输入，1键生成冲稳保方案", "animateClass": "delay-1" },
        { "icon": "🔍", "color": "orange", "title": "可解释推荐理由","desc": "每志愿附3层理由，拒绝黑箱",   "animateClass": "delay-2" },
        { "icon": "🗓️", "color": "green",  "title": "家庭共享决策",  "desc": "一键分享方案，全家协作",      "animateClass": "delay-3" },
        { "icon": "🏫", "color": "blue",   "title": "院校专业查询",  "desc": "1400+院校数据，精准筛选",     "animateClass": "" }
      ]
    },
    "s02": {
      "provinces": [
        { "value": "",             "label": "请选择省份" },
        { "value": "beijing",      "label": "北京" },
        { "value": "tianjin",      "label": "天津" },
        { "value": "hebei",        "label": "河北" },
        { "value": "shanxi",       "label": "山西" },
        { "value": "neimenggu",    "label": "内蒙古" },
        { "value": "liaoning",     "label": "辽宁" },
        { "value": "jilin",        "label": "吉林" },
        { "value": "heilongjiang", "label": "黑龙江" },
        { "value": "shanghai",     "label": "上海" },
        { "value": "jiangsu",      "label": "江苏" },
        { "value": "zhejiang",     "label": "浙江" },
        { "value": "anhui",        "label": "安徽" },
        { "value": "fujian",       "label": "福建" },
        { "value": "jiangxi",      "label": "江西" },
        { "value": "shandong",     "label": "山东" },
        { "value": "henan",        "label": "河南" },
        { "value": "hubei",        "label": "湖北" },
        { "value": "hunan",        "label": "湖南" },
        { "value": "guangdong",    "label": "广东" },
        { "value": "guangxi",      "label": "广西" },
        { "value": "hainan",       "label": "海南" },
        { "value": "chongqing",    "label": "重庆" },
        { "value": "sichuan",      "label": "四川" },
        { "value": "guizhou",      "label": "贵州" },
        { "value": "yunnan",       "label": "云南" },
        { "value": "xizang",       "label": "西藏" },
        { "value": "shaanxi",      "label": "陕西" },
        { "value": "gansu",        "label": "甘肃" },
        { "value": "qinghai",      "label": "青海" },
        { "value": "ningxia",      "label": "宁夏" },
        { "value": "xinjiang",     "label": "新疆" }
      ],
      "examModePlaceholder": "选择省份后自动识别",
      "subjects": [
        { "label": "物理",    "selected": true  },
        { "label": "化学",    "selected": true  },
        { "label": "生物",    "selected": false },
        { "label": "历史",    "selected": false },
        { "label": "地理",    "selected": false },
        { "label": "思想政治","selected": false },
        { "label": "技术",    "selected": false }
      ],
      "maxSubjects": 3,
      "score": {
        "placeholder": "请输入总分",
        "unit": "分"
      },
      "rank": {
        "label": "省排名",
        "placeholder": "填写后推荐精度提升约30%",
        "optionalHint": "（选填）"
      },
      "nextButton": "下一步 ›"
    },
    "s03": {
      "targetSchools": {
        "label": "目标院校",
        "optionalHint": "（选填）",
        "chips": [
          { "label": "不限",       "selected": true  },
          { "label": "清华大学",   "selected": false },
          { "label": "北京大学",   "selected": false },
          { "label": "浙江大学",   "selected": false },
          { "label": "复旦大学",   "selected": false },
          { "label": "上海交通大学","selected": false }
        ]
      },
      "regionPreferences": {
        "label": "地域偏好",
        "chips": [
          { "label": "不限",   "selected": true  },
          { "label": "北上广深","selected": false },
          { "label": "江浙沪", "selected": false },
          { "label": "川渝",   "selected": false },
          { "label": "华中",   "selected": false },
          { "label": "东北",   "selected": false }
        ]
      },
      "majorPreferences": {
        "label": "专业偏好",
        "chips": [
          { "label": "不限",   "selected": true  },
          { "label": "计算机类","selected": false },
          { "label": "电子信息","selected": false },
          { "label": "临床医学","selected": false },
          { "label": "金融经济","selected": false },
          { "label": "法学",   "selected": false }
        ]
      },
      "excludeLink": "+ 还有不想学的专业？",
      "nextButton": "下一步 ›"
    },
    "s04": {
      "priorityStrategies": {
        "label": "优先策略",
        "cards": [
          { "id": "prioritySchool",  "icon": "🏫", "title": "院校优先", "selected": true  },
          { "id": "priorityMajor",   "icon": "📚", "title": "专业优先", "selected": false },
          { "id": "priorityRegion",  "icon": "⚖️", "title": "地域优先", "selected": false },
          { "id": "prioritySafe",    "icon": "🛡️", "title": "求稳优先", "selected": false }
        ]
      },
      "graduationPlans": {
        "label": "毕业规划（可多选）",
        "chips": [
          { "label": "直接就业", "selected": true  },
          { "label": "考研",     "selected": false },
          { "label": "考公",     "selected": false },
          { "label": "留学",     "selected": false }
        ]
      },
      "careerTendencies": {
        "label": "职业倾向（可多选）",
        "chips": [
          { "label": "💻 互联网", "selected": true  },
          { "label": "💰 金融",   "selected": false },
          { "label": "🏛️ 公务员", "selected": false },
          { "label": "🎓 教育",   "selected": false },
          { "label": "🩺 医疗",   "selected": false }
        ]
      },
      "tuitionPreferences": {
        "label": "学费倾向",
        "optionalHint": "（选填）",
        "chips": [
          { "label": "仅公办 ≤8000/年",   "selected": true  },
          { "label": "经济型 ≤15000/年", "selected": false },
          { "label": "不限",             "selected": false }
        ]
      },
      "quickTemplates": {
        "label": "快捷模板",
        "chips": [
          { "label": "理科技术流", "type": "science" },
          { "label": "文科体制内", "type": "arts"    }
        ]
      },
      "generateButton": "✦ 生成方案"
    },
    "s05": {
      "icon": "✦",
      "title": "AI 正在为你生成方案…",
      "subtitle": "正在分析近年录取数据，为你匹配最佳志愿组合",
      "steps": [
        { "id": "genStep1", "text": "分析你的分数位次 — 已完成", "initialStatus": "done",    "dot": "✅" },
        { "id": "genStep2", "text": "匹配院校专业数据 — 进行中", "initialStatus": "doing",   "dot": "🔵" },
        { "id": "genStep3", "text": "生成冲稳保方案 — 等待中",   "initialStatus": "pending", "dot": "⚪" }
      ],
      "animationTimings": [
        { "delay": 2000, "step2Dot": "✅", "step2Text": "匹配院校专业数据 — 已完成", "step3Dot": "🔵", "step3Text": "生成冲稳保方案 — 进行中", "step3Status": "doing" },
        { "delay": 4000, "step3Dot": "✅", "step3Text": "生成冲稳保方案 — 已完成", "step3Status": "done" }
      ]
    },
    "s08": {
      "title": "查院校",
      "searchPlaceholder": "搜索院校名称...",
      "filters": [
        { "label": "985",  "selected": true  },
        { "label": "211",  "selected": false },
        { "label": "双一流","selected": false },
        { "label": "公办", "selected": false }
      ]
    },
    "s09": {
      "menuItems": [
        { "icon": "📄", "label": "我的方案", "action": "navigateTo(5)" },
        { "icon": "⭐", "label": "收藏院校", "action": "" },
        { "icon": "⚙️", "label": "设置",     "action": "" }
      ]
    }
  }
}
;
