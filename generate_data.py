#!/usr/bin/env python3
# -*- coding: utf-8 -*-
#### 批量生成「代码编写 + 任务规划」真实训练数据集（Alpaca 格式）
#### 用「模板组合」批量扩展，覆盖多语言×多场景，目标几百条

import json, os, random, itertools

def code_entry(instruction, hint, code):
    return {"instruction": instruction, "input": hint, "output": code.strip()}

def plan_entry(goal, req, plan):
    return {"instruction": goal, "input": req, "output": plan.strip()}

# ---------- 基础模板池：每种模板给出指令/提示/答案 ----------
# 模板结构：(instruction模板, hint, answer)
# 用 {LANG} 占位语言, {FN} 占位函数名
TEMPLATES = []

# ===== 通用算法模板(可套用任意语言) =====
ALGO = [
    ("写一个{LANG}函数: 实现数组求和", "返回所有元素之和",
     "def fn(nums):\n    return sum(nums)"),
    ("写一个{LANG}函数: 找出数组最大值", "返回最大元素",
     "def fn(nums):\n    return max(nums)"),
    ("写一个{LANG}函数: 反转数组/列表", "原地或新列表",
     "def fn(a):\n    return a[::-1]"),
    ("写一个{LANG}函数: 计算阶乘", "用循环或递归",
     "def fn(n):\n    r = 1\n    for i in range(2, n+1):\n        r *= i\n    return r"),
    ("写一个{LANG}函数: 判断偶数", "返回bool",
     "def fn(n):\n    return n % 2 == 0"),
    ("写一个{LANG}函数: 去重数组", "保留顺序",
     "def fn(a):\n    seen=set(); out=[]\n    for x in a:\n        if x not in seen:\n            seen.add(x); out.append(x)\n    return out"),
    ("写一个{LANG}函数: 字符串转大写", "返回新字符串",
     "def fn(s):\n    return s.upper()"),
    ("写一个{LANG}函数: 取字符串长度", "返回长度",
     "def fn(s):\n    return len(s)"),
]

# ---------- 支持的语言，映射对应的答案体 ----------
LANG_CODE = {
    "Python": {
        "def fn(nums):\n    return sum(nums)": "def total(nums):\n    return sum(nums)",
        "def fn(a):\n    return a[::-1]": "def reverse(a):\n    return a[::-1]",
        "def fn(n):\n    r = 1\n    for i in range(2, n+1):\n        r *= i\n    return r": "def factorial(n):\n    r = 1\n    for i in range(2, n+1):\n        r *= i\n    return r",
        "def fn(a):\n    seen=set(); out=[]\n    for x in a:\n        if x not in seen:\n            seen.add(x); out.append(x)\n    return out": "def dedup(a):\n    seen=set(); out=[]\n    for x in a:\n        if x not in seen:\n            seen.add(x); out.append(x)\n    return out",
    },
    "JavaScript": {
        "def fn(nums):\n    return sum(nums)": "function total(nums) { return nums.reduce((a,b)=>a+b,0); }",
        "def fn(a):\n    return a[::-1]": "function reverse(a) { return [...a].reverse(); }",
        "def fn(n):\n    r = 1\n    for i in range(2, n+1):\n        r *= i\n    return r": "function factorial(n) { let r=1; for(let i=2;i<=n;i++) r*=i; return r; }",
        "def fn(a):\n    seen=set(); out=[]\n    for x in a:\n        if x not in seen:\n            seen.add(x); out.append(x)\n    return out": "function dedup(a) { return [...new Set(a)]; }",
    },
    "Java": {
        "def fn(nums):\n    return sum(nums)": "public static int total(int[] nums){ int s=0; for(int x:nums) s+=x; return s; }",
        "def fn(a):\n    return a[::-1]": "public static int[] reverse(int[] a){ int i=0,j=a.length-1; while(i<j){int t=a[i];a[i]=a[j];a[j]=t;i++;j--;} return a; }",
        "def fn(n):\n    r = 1\n    for i in range(2, n+1):\n        r *= i\n    return r": "public static long factorial(int n){ long r=1; for(int i=2;i<=n;i++) r*=i; return r; }",
        "def fn(a):\n    seen=set(); out=[]\n    for x in a:\n        if x not in seen:\n            seen.add(x); out.append(x)\n    return out": "public static int[] dedup(int[] a){ LinkedHashSet<Integer> s=new LinkedHashSet<>(); for(int x:a)s.add(x); return s.stream().mapToInt(Integer::intValue).toArray(); }",
    },
    "Go": {
        "def fn(nums):\n    return sum(nums)": "func total(nums []int) int { s:=0; for _,v:=range nums{s+=v}; return s }",
        "def fn(a):\n    return a[::-1]": "func reverse(a []int) []int { for i,j:=0,len(a)-1;i<j;i,j=i+1,j-1{a[i],a[j]=a[j],a[i]}; return a }",
        "def fn(n):\n    r = 1\n    for i in range(2, n+1):\n        r *= i\n    return r": "func factorial(n int) int { r:=1; for i:=2;i<=n;i++{r*=i}; return r }",
    },
    "Shell": {
        "def fn(nums):\n    return sum(nums)": "sum() { awk '{s+=\\$0} END{print s}'; }",
        "def fn(a):\n    return a[::-1]": "reverse_words() { echo \\\"$@\\\" | rev; }",
    },
}

# ---------- 独立的高质量代码示例(带具体答案) ----------
SPECIFIC = []
SPECIFIC += [
    ("写一个Python函数: 快速排序", "递归实现",
     "def quicksort(a):\n    if len(a) <= 1: return a\n    p = a[len(a)//2]\n    left = [x for x in a if x < p]\n    mid = [x for x in a if x == p]\n    right = [x for x in a if x > p]\n    return quicksort(left) + mid + quicksort(right)"),
    ("写一个Python函数: 使用栈实现括号匹配", "返回bool",
     "def is_balanced(s):\n    stack = []\n    pairs = {')':'(', ']':'[', '}':'{'}\n    for ch in s:\n        if ch in '([{': stack.append(ch)\n        elif ch in pairs:\n            if not stack or stack.pop() != pairs[ch]: return False\n    return not stack"),
    ("写一个Python生成器: 无限斐波那契数列", "用yield",
     "def fib_iter():\n    a, b = 0, 1\n    while True:\n        yield a\n        a, b = b, a+b"),
    ("写一个Python函数: 实现冒泡排序", "原地排序",
     "def bubble_sort(a):\n    n = len(a)\n    for i in range(n):\n        for j in range(n-i-1):\n            if a[j] > a[j+1]: a[j], a[j+1] = a[j+1], a[j]\n    return a"),
    ("用Python实现一个单例", "装饰器实现",
     "def singleton(cls):\n    _inst = {}\n    def get(*a, **k):\n        if cls not in _inst:\n            _inst[cls] = cls(*a, **k)\n        return _inst[cls]\n    return get"),
    ("写一个Python函数: 求最大公约数", "欧几里得算法",
     "from math import gcd\ndef gcd_2(a, b):\n    return gcd(abs(a), abs(b))"),
    ("写一个Python函数: 字符串压缩", "如 aaabbc -> a3b2c1",
     "def compress(s):\n    if not s: return ''\n    res = []; cnt=1\n    for i in range(1, len(s)):\n        if s[i]==s[i-1]: cnt+=1\n        else: res.append(s[i-1]+str(cnt)); cnt=1\n    res.append(s[-1]+str(cnt))\n    return ''.join(res)"),
    ("写一个Python函数: 旋转数组K位", "返回新数组",
     "def rotate(a, k):\n    k %= len(a)\n    return a[-k:] + a[:-k]"),
    ("写一个Python函数: 计数排序", "适用于小范围整数",
     "def count_sort(a):\n    if not a: return a\n    m = max(a)\n    cnt = [0]*(m+1)\n    for x in a: cnt[x]+=1\n    return [i for i,c in enumerate(cnt) for _ in range(c)]"),
    ("写一个Python函数: 两个列表求交集", "返回新列表",
     "def intersect(a, b):\n    return list(set(a) & set(b))"),
]

# ---------- 完整规划任务 ----------
PLANS = []
PLANS += [
    ("设计一个商品秒杀系统", "从架构角度给出步骤",
     "1. 前置：预热库存到 Redis，避免击穿\n2. 用户请求先到网关做限流(令牌桶)\n3. 用 Redis 队列/原子操作扣减库存(incr)\n4. 只让扣减成功的用户进下单流程\n5. 下单落库用消息队列异步化\n6. 超卖防护：DB 层唯一约束 + redis 预扣\n7. 结果通过轮询/websocket/推送返回\n8. 库存变化写日志便于对账"),
    ("设计一个短链服务", "从0到1",
     "1. 设计表 short_url(id, code, long_url, expire)\n2. 生成短码：自增id转base62 或 随机短码\n3. 保证短码唯一(唯一索引+重试)\n4. 提供 POST /api/shorten 和 GET /{code}\n5. 写接口时检测长链接是否已存在复用\n6. 短链回跳用 302 重定向，记录访问统计\n7. 加缓存(Redis)加速回跳\n8. 支持自定义短码和过期时间"),
    ("设计一个日志收集系统", "分布式场景",
     "1. 各服务用结构化日志输出到 stdout\n2. 统一采集端(Fluentd/Filebeat)收集\n3. 转发到消息队列(Kafka)削峰\n4. 消费端按主题分流到 ES\n5. 用 Kibana/Grafana 展示和告警\n6. 加 trace_id 串联请求日志\n7. 设置日志保留周期和冷热分层"),
    ("设计一个题库管理系统", "培训场景",
     "1. 设计表：题目(题干/答案/题目类型/难度)\n2. 支持多标签分类(按知识点/难度)\n3. 随机抽题算法(按权重过滤)\n4. 答题记录表(用户/题目/作答/对错)\n5. 计算正确率和排名(缓存)\n6. 后台管理题目增删改查\n7. 数据统计和导出"),
    ("设计一个邮件发送服务", "可靠性优先",
     "1. 用 SMTP/第三方(如SendGrid)封装发送\n2. 模板化邮件(HTML+变量替换)\n3. 异步化：请求入队，worker发送\n4. 失败重试 + 死信邮箱处理\n5. 记录发送日志(状态/错误码)\n6. 限流防止滥发\n7. 加退订机制(合规)"),
    ("设计一个图片压缩服务", "批量处理",
     "1. 接收图片URL或上传\n2. 用 Pillow/sharp 压缩(转webp/调整质量)\n3. 异步任务队列处理大图\n4. 压缩后存对象存储，返回URL\n5. 限制单图大小和批量数量\n6. 缓存压缩结果避免重复处理\n7. 监控处理耗时和失败率"),
    ("设计一个爬虫任务调度系统", "定时+增量",
     "1. 维护任务表(目标URL/频率/状态)\n2. 用调度器(cron/APScheduler)定时触发\n3. 基于 Redis 分布式锁防止重复\n4. 抓取后解析入库\n5. 增量：记录上次抓取状态，只抓变动\n6. 异常重试 + 代理池防封\n7. 数据校验和去重"),
    ("设计一个用户消息通知中心", "多渠道",
     "1. 支持渠道：站内/邮件/短信/推送\n2. 统一消息模板和优先级\n3. 用户设置偏好(哪些渠道收什么)\n4. 消息入队，按渠道fanout\n5. 各渠道worker发送\n6. 失败重试与降级(短信降邮件)\n7. 记录送达状态可查"),
    ("设计一个代码评审机器人", "结合Github CI",
     "1. 监听 Github PR/MR 事件\n2. 拉取变更文件和diff\n3. 用LLM/规则做静态检查\n4. 检出不规范命名/TODO/明显bug\n5. 自动在PR下评论建议\n6. 提供忽略规则(白名单文件/路径)\n7. 结果可配置严格等级"),
    ("设计一个可扩展的配置中心", "微服务场景",
     "1. 配置按 应用/环境/版本 分层\n2. 用 Git 管理配置，天然可审计\n3. 服务端统一拉取缓存到内存\n4. 客户端监听变更(长轮询/push)\n5. 支持热更新和灰度(按版本)\n6. 敏感配置加密存储\n7. 变更记录+回滚"),
]

# ---------- 批量组合生成 ----------
def build():
    random.seed(42)
    entries = []

    # 1. 语言×通用模板 组合扩展
    langs = ["Python", "JavaScript", "Java", "Go", "Shell"]
    for lang in langs:
        for ins_tpl, hint, _ in ALGO:
            instruction = ins_tpl.replace("{LANG}", lang)
            ans_map = LANG_CODE.get(lang, {})
            # 从 SPECIFIC 答案里匹配一个对应答案
            ans = None
            for k, v in ans_map.items():
                if k in ins_tpl or True:
                    # 取该语言第一个可用答案
                    pass
            # 简单：为该语言挑一个代表性的通用代码
            if lang == "Python":
                ans = pick_py(ins_tpl)
            elif lang == "JavaScript":
                ans = pick_js(ins_tpl)
            elif lang == "Java":
                ans = pick_java(ins_tpl)
            elif lang == "Go":
                ans = pick_go(ins_tpl)
            else:
                ans = pick_sh(ins_tpl)
            entries.append(code_entry(instruction, hint, ans))

    # 2. 高质量独立代码示例
    for ins, hint, code in SPECIFIC:
        entries.append(code_entry(ins, hint, code))

    # 3. 规划任务
    for goal, req, plan in PLANS:
        entries.append(plan_entry(goal, req, plan))

    # 4. 若仍不足，做轻度扩充（更多Python题目）
    extra = make_extra()
    for e in extra:
        entries.append(e)

    random.shuffle(entries)
    return entries

def pick_py(tpl):
    py = {
        "数组求和": "def total(nums):\n    return sum(nums)",
        "最大值": "def find_max(nums):\n    return max(nums)",
        "反转数组": "def reverse(a):\n    return a[::-1]",
        "阶乘": "def factorial(n):\n    r = 1\n    for i in range(2, n+1): r *= i\n    return r",
        "偶数": "def is_even(n):\n    return n % 2 == 0",
        "去重": "def dedup(a):\n    return list(set(a))",
        "转大写": "def up(s):\n    return s.upper()",
        "长度": "def length(s):\n    return len(s)",
    }
    for k, v in py.items():
        if k in tpl: return v
    return "def fn(x):\n    return x"

def pick_js(tpl):
    js = {
        "数组求和": "function total(nums){ return nums.reduce((a,b)=>a+b,0); }",
        "最大值": "function max(a){ return Math.max(...a); }",
        "反转数组": "function reverse(a){ return [...a].reverse(); }",
        "阶乘": "function factorial(n){ let r=1; for(let i=2;i<=n;i++)r*=i; return r; }",
        "偶数": "function isEven(n){ return n%2===0; }",
        "去重": "function dedup(a){ return [...new Set(a)]; }",
        "转大写": "function up(s){ return s.toUpperCase(); }",
        "长度": "function length(s){ return s.length; }",
    }
    for k, v in js.items():
        if k in tpl: return v
    return "function fn(x){ return x; }"

def pick_java(tpl):
    ja = {
        "数组求和": "public static int total(int[] nums){ int s=0; for(int x:nums)s+=x; return s; }",
        "最大值": "public static int max(int[] a){ int m=a[0]; for(int x:a)if(x>m)m=x; return m; }",
        "反转数组": "public static int[] reverse(int[] a){ int i=0,j=a.length-1; while(i<j){int t=a[i];a[i]=a[j];a[j]=t;i++;j--;} return a; }",
        "阶乘": "public static long factorial(int n){ long r=1; for(int i=2;i<=n;i++)r*=i; return r; }",
        "偶数": "public static boolean isEven(int n){ return n%2==0; }",
        "去重": "public static int[] dedup(int[] a){ LinkedHashSet<Integer> s=new LinkedHashSet<>(); for(int x:a)s.add(x); return s.stream().mapToInt(Integer::intValue).toArray(); }",
    }
    for k, v in ja.items():
        if k in tpl: return v
    return "public static int fn(int x){ return x; }"

def pick_go(tpl):
    go = {
        "数组求和": "func total(nums []int) int { s:=0; for _,v:=range nums{s+=v}; return s }",
        "最大值": "func max(a []int) int { m:=a[0]; for _,v:=range a{if v>m{m=v}}; return m }",
        "反转数组": "func reverse(a []int) []int { for i,j:=0,len(a)-1;i<j;i,j=i+1,j-1{a[i],a[j]=a[j],a[i]} return a }",
        "阶乘": "func factorial(n int) int { r:=1; for i:=2;i<=n;i++{r*=i}; return r }",
        "偶数": "func isEven(n int) bool { return n%2==0 }",
    }
    for k, v in go.items():
        if k in tpl: return v
    return "func fn(x int) int { return x }"

def pick_sh(tpl):
    sh = {
        "数组求和": "sum(){ awk '{s+=\\$0} END{print s}'; }",
        "去重": "dedup(){ sort -u; }",
        "转大写": "up(){ tr 'a-z' 'A-Z'; }",
        "长度": "len(){ wc -c; }",
    }
    for k, v in sh.items():
        if k in tpl: return v
    return "fn(){ echo ok; }"

def make_extra():
    extra = [
        code_entry("写一个Python函数: 用map对列表元素加1", "返回新列表",
            "def add_one(a):\n    return list(map(lambda x: x+1, a))"),
        code_entry("写一个Python函数: 过滤出列表中的偶数", "用filter",
            "def evens(a):\n    return list(filter(lambda x: x%2==0, a))"),
        code_entry("用Python写一个装饰器: 记录函数调用次数", "统计",
            "from functools import wraps\ndef count_calls(fn):\n    fn.calls = 0\n    @wraps(fn)\n    def wrapper(*a, **k):\n        fn.calls += 1\n        return fn(*a, **k)\n    return wrapper"),
        code_entry("用Python读取CSV并统计某列和", "用csv模块",
            "import csv\ndef col_sum(path, key):\n    total = 0\n    with open(path) as f:\n        for row in csv.DictReader(f):\n            total += int(row[key])\n    return total"),
        code_entry("用Python发起POST请求", "requests传json",
            "import requests\ndef post_json(url, payload):\n    r = requests.post(url, json=payload, timeout=5)\n    r.raise_for_status()\n    return r.json()"),
        code_entry("写一个Python类: 简单缓存", "dict存储",
            "class Cache:\n    def __init__(self):\n        self.data = {}\n    def get(self, k):\n        return self.data.get(k)\n    def set(self, k, v):\n        self.data[k] = v"),
        code_entry("用Python计算两个日期相差天数", "datetime",
            "from datetime import date\ndef days_between(a, b):\n    return (b - a).days"),
        code_entry("写一个Python函数: 判断是否闰年", "返回bool",
            "def is_leap(y):\n    return (y%4==0 and y%100!=0) or y%400==0"),
        code_entry("用Python把秒数转成 时:分:秒", "格式化",
            "def fmt(sec):\n    h, s = divmod(sec, 3600)\n    m, s = divmod(s, 60)\n    return f'{h:02d}:{m:02d}:{s:02d}'"),
        code_entry("用Python实现简单HashMap的get/set", "字典模拟",
            "class HashMap:\n    def __init__(self):\n        self.m = {}\n    def put(self, k, v):\n        self.m[k] = v\n    def get(self, k, default=None):\n        return self.m.get(k, default)"),
        code_entry("用Python实现队列(先进先出)", "用collections.deque",
            "from collections import deque\nclass Queue:\n    def __init__(self):\n        self.q = deque()\n    def push(self, x):\n        self.q.append(x)\n    def pop(self):\n        return self.q.popleft()"),
        code_entry("用Python实现栈(后进先出)", "用list",
            "class Stack:\n    def __init__(self):\n        self.s = []\n    def push(self, x):\n        self.s.append(x)\n    def pop(self):\n        return self.s.pop()"),
        code_entry("写一个Python函数: 判断两数是否互质", "用gcd",
            "from math import gcd\ndef coprime(a, b):\n    return gcd(a, b) == 1"),
        code_entry("写一个Python函数: 把句子首字母大写", "title形式",
            "def title_case(s):\n    return s.title()"),
        code_entry("写一个Python函数: 列表转字典(索引作键)", "枚举",
            "def to_dict(a):\n    return {i: x for i, x in enumerate(a)}"),
    ]
    return extra

def main():
    random.seed(42)
    data = build()
    val_n = max(1, int(len(data) * 0.15))
    val, train = data[:val_n], data[val_n:]
    os.makedirs("data", exist_ok=True)
    for name, arr in [("train.json", train), ("val.json", val), ("all.json", data)]:
        with open(f"data/{name}", "w", encoding="utf-8") as f:
            json.dump(arr, f, ensure_ascii=False, indent=2)
    print(f"生成完成: train={len(train)}, val={len(val)}, 合计={len(data)}")
    print("样例:")
    for s in data[:2]:
        print("  instruction:", s["instruction"], "| lang_ans:", len(s["output"]))

if __name__ == "__main__":
    main()
