#!/usr/bin/env python3
# -*- coding: utf-8 -*-
#### 批量追加生成数据集（AI产出，追加到现有 data/all.json）

import json, os, random

def e(ins, hint, out):
    return {"instruction": ins, "input": hint, "output": out}

# 一批高质量代码+规划样本（结构化，无转义问题）
BATCH = [
    e("写一个Python函数:两数之和", "输入列表和目标,返回两数下标",
      "def two_sum(nums, target):\n    m = {}\n    for i, v in enumerate(nums):\n        if target - v in m:\n            return [m[target - v], i]\n        m[v] = i\n    return []"),
    e("写一个Python函数:三数之和", "返回所有和为0的不重复三元组",
      "def three_sum(nums):\n    nums.sort(); res=[]; n=len(nums)\n    for i in range(n-2):\n        if i>0 and nums[i]==nums[i-1]: continue\n        l,r=i+1,n-1\n        while l<r:\n            s=nums[i]+nums[l]+nums[r]\n            if s==0:\n                res.append([nums[i],nums[l],nums[r]]); l+=1; r-=1\n                while l<r and nums[l]==nums[l-1]: l+=1\n                while l<r and nums[r]==nums[r+1]: r-=1\n            elif s<0: l+=1\n            else: r-=1\n    return res"),
    e("用Python实现最小栈", "支持push/pop/top/getMin O(1)",
      "class MinStack:\n    def __init__(self):\n        self.s = []\n        self.m = []\n    def push(self, x):\n        self.s.append(x)\n        self.m.append(min(x, self.m[-1] if self.m else x))\n    def pop(self):\n        self.s.pop(); self.m.pop()\n    def top(self):\n        return self.s[-1]\n    def getMin(self):\n        return self.m[-1]"),
    e("写一个Python函数:格雷码生成", "输入n返回格雷码序列",
      "def gray_code(n):\n    res = [0]\n    for i in range(n):\n        res += [x + (1<<i) for x in reversed(res)]\n    return res"),
    e("写一个Python函数:整数反转", "处理溢出",
      "def reverse_int(x):\n    sign = -1 if x < 0 else 1\n    r = int(str(abs(x))[::-1])\n    return sign * r if -2**31 <= sign*r <= 2**31-1 else 0"),
    e("用Python实现LRU缓存", "get/put O(1)",
      "from collections import OrderedDict\nclass LRUCache:\n    def __init__(self, cap):\n        self.cap = cap\n        self.d = OrderedDict()\n    def get(self, k):\n        if k not in self.d: return -1\n        self.d.move_to_end(k)\n        return self.d[k]\n    def put(self, k, v):\n        if k in self.d: self.d.move_to_end(k)\n        self.d[k] = v\n        if len(self.d) > self.cap: self.d.popitem(last=False)"),
    e("写一个Python函数:最长公共子序列长度", "动态规划",
      "def lcs(a, b):\n    m, n = len(a), len(b)\n    dp = [[0]*(n+1) for _ in range(m+1)]\n    for i in range(1, m+1):\n        for j in range(1, n+1):\n            if a[i-1]==b[j-1]: dp[i][j]=dp[i-1][j-1]+1\n            else: dp[i][j]=max(dp[i-1][j], dp[i][j-1])\n    return dp[m][n]"),
    e("写一个Python函数:字符串反转单词", "按空格分词反转",
      "def reverse_words(s):\n    return ' '.join(s.split()[::-1])"),
    e("设计一个RESTful接口规范", "给出约定步骤",
      "1. 资源用名词复数, 如 /users, /orders\n2. 动作用HTTP方法: GET读, POST建, PUT改, DELETE删\n3. 状态码规范: 200成功, 201创建, 204无内容, 400参数错, 401未认证, 403无权限, 404不存在, 500服务错\n4. 返回统一JSON格式: {code, msg, data}\n5. 版本控制用 /api/v1/\n6. 分页用 page/pageSize 参数\n7. 错误信息用 error 字段说明"),
    e("设计一个分布式ID生成器", "高并发场景",
      "1. 雪花算法: 64位=时间戳41位+机器ID10位+序列号12位\n2. 时间戳用毫秒, 支持69年\n3. 机器ID从中心配置/zk分配\n4. 序列号在单机内自增, 超限等下一毫秒\n5. 保证趋势递增且不重复\n6. 时钟回拨时拒绝生成或加偏移\n7. 客户端可直接生成无需集中请求"),
    e("设计一个消息去重方案", "防止重复消费",
      "1. 用唯一业务键生成幂等ID\n2. 消费前先查Redis setnx 占位\n3. 占位成功则处理, 失败说明已处理过\n4. 处理完写数据库唯一索引\n5. 死信队列兜底\n6. 用(业务ID+处理者)做唯一约束"),
    e("设计一个数据库分库分表方案", "数据量大",
      "1. 选分片键(如user_id/order_id)保证查询路由\n2. 用一致性哈希/取模分片\n3. 建立路由表或配置映射\n4. 跨片查询需多路并查后合并\n5. 全局ID避免主键冲突(雪花)\n6. 迁移用双写+校验\n7. 考虑热点数据打散"),
    e("设计一个文件去重(秒传)功能", "上传场景",
      "1. 客户端算文件MD5/SHA1\n2. 服务端查hash是否已存在\n3. 存在则直接返回已有文件引用(秒传)\n4. 不存在则上传并记录hash\n5. 用hash做唯一索引\n6. 定期清理无人引用的文件\n7. 大文件分片并行上传+合并"),
    e("设计一个订单状态机", "电商场景",
      "1. 状态: 待支付→已支付→已发货→已完成(→已取消)\n2. 用状态机控制合法迁移, 禁止跳转\n3. 每个迁移记录动作与时间\n4. 定时任务处理超时未支付订单自动关闭\n5. 幂等: 重复回调不重复改状态\n6. 加乐观锁防止并发放\n7. 状态变更写日志审计"),
    e("设计一个限流+熔断方案", "微服务稳定性",
      "1. 限流: 令牌桶(Redis)或Sentinel\n2. 熔断: 错误率/响应时间超阈值触发\n3. 熔断后进入半开, 试探恢复\n4. 降级: 熔断时返回默认值/兜底\n5. 隔离: 线程池/信号量隔离\n6. 用Hystrix/Resilience4j实现\n7. 配置中心动态调整阈值"),
]

def main():
    random.seed(42)
    path = "data/all.json"
    existing = json.load(open(path, encoding="utf-8"))
    seen = {x["instruction"] for x in existing}
    added = 0
    for d in BATCH:
        if d["instruction"] not in seen:
            existing.append(d); seen.add(d["instruction"]); added += 1
    random.shuffle(existing)
    # 重写三个文件
    val_n = max(1, int(len(existing)*0.15))
    val, train = existing[:val_n], existing[val_n:]
    os.makedirs("data", exist_ok=True)
    json.dump(train, open("data/train.json","w",encoding="utf-8"), ensure_ascii=False, indent=2)
    json.dump(val, open("data/val.json","w",encoding="utf-8"), ensure_ascii=False, indent=2)
    json.dump(existing, open("data/all.json","w",encoding="utf-8"), ensure_ascii=False, indent=2)
    print(f"新增 {added} 条, 当前总数 {len(existing)} (train={len(train)}, val={len(val)})")

if __name__ == "__main__":
    main()
