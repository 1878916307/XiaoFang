#!/bin/bash

# 并发压力测试脚本

echo "======================================"
echo "  消防知识库 - 并发压力测试"
echo "======================================"
echo ""

# 测试参数
NUM_REQUESTS=${1:-10}  # 默认10个请求
CONCURRENCY=${2:-5}    # 默认5个并发

echo "测试配置:"
echo "  - 总请求数: $NUM_REQUESTS"
echo "  - 并发数: $CONCURRENCY"
echo ""

# 准备测试问题
questions=(
    "消防通道宽度要求是多少？"
    "灭火器配置标准有哪些规定？"
    "高层建筑防火间距要求是什么？"
    "疏散楼梯宽度有什么要求？"
    "消防栓设置距离是多少？"
    "防火门等级如何划分？"
    "应急照明持续时间要求？"
    "消防控制室设置要求？"
    "喷淋系统覆盖范围？"
    "火灾报警系统配置要求？"
)

echo "开始测试..."
echo ""

start_time=$(date +%s%N)

# 发送并发请求
pids=()
for i in $(seq 1 $NUM_REQUESTS); do
    # 循环使用问题
    question_idx=$(( (i - 1) % ${#questions[@]} ))
    question="${questions[$question_idx]}"
    
    # 后台发送请求
    curl -s -X POST http://localhost:8000/api/v1/chat \
        -H "Content-Type: application/json" \
        -d "{\"question\": \"$question\"}" > /tmp/test_result_$i.json &
    
    pids+=($!)
    
    # 控制并发数
    if [ ${#pids[@]} -ge $CONCURRENCY ]; then
        wait ${pids[0]}
        pids=("${pids[@]:1}")
    fi
done

# 等待所有请求完成
wait

end_time=$(date +%s%N)
elapsed=$(( (end_time - start_time) / 1000000 ))

echo ""
echo "=== 测试结果 ==="
echo "总耗时: ${elapsed} ms ($(( elapsed / 1000 )) 秒)"
echo "平均每个请求: $(( elapsed / NUM_REQUESTS )) ms"
echo "吞吐量: $(( NUM_REQUESTS * 1000 / elapsed )) 请求/秒"
echo ""

# 统计成功/失败
success=0
failed=0
for i in $(seq 1 $NUM_REQUESTS); do
    if [ -f "/tmp/test_result_$i.json" ]; then
        if grep -q '"answer"' "/tmp/test_result_$i.json"; then
            success=$((success + 1))
        else
            failed=$((failed + 1))
        fi
    else
        failed=$((failed + 1))
    fi
done

echo "成功: $success / $NUM_REQUESTS"
echo "失败: $failed / $NUM_REQUESTS"
echo ""

# 显示前3个结果示例
echo "=== 结果示例（前3个）==="
for i in 1 2 3; do
    if [ -f "/tmp/test_result_$i.json" ]; then
        echo ""
        echo "请求 $i:"
        python3 -c "
import json
with open('/tmp/test_result_$i.json') as f:
    data = json.load(f)
    print(f'  问题: {data.get(\"query\", \"N/A\")[:50]}...')
    print(f'  答案: {data.get(\"answer\", \"N/A\")[:100]}...')
    print(f'  耗时: {data.get(\"query_time\", \"N/A\")}s')
"
    fi
done

echo ""
echo "测试完成！"

# 清理临时文件
rm -f /tmp/test_result_*.json
