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

# 准备测试问题（100个）
questions=(
    # 基础概念类 (1-10)
    # "什么是火灾？"
    # "消防法有哪些主要规定？"
    # "如何预防火灾发生？"
    # "灭火器的正确使用方法是什么？"
    # "建筑物消防设施包括哪些？"
    # "消防安全责任制如何落实？"
    # "火灾发生时应该如何逃生？"
    # "消防演练的频率要求是多少？"
    # "易燃易爆物品存放有什么规定？"
    # "电气火灾如何预防？"
    
    # 消防通道与疏散 (11-20)
    # "消防通道宽度要求是多少？"
    # "疏散楼梯宽度有什么要求？"
    # "安全出口标志安装高度要求？"
    # "防烟楼梯间有什么要求？"
    # "消防电梯的设置条件是什么？"
    # "疏散指示标志的设置间距是多少？"
    # "应急照明持续时间要求？"
    # "避难层设置要求是什么？"
    # "疏散走道最小净宽度是多少？"
    # "安全出口数量如何确定？"
    
    # 灭火设施配置 (21-30)
    "灭火器配置标准有哪些规定？"
    "消防栓设置距离是多少？"
    "室外消火栓布置间距是多少？"
    "室内消火栓水带长度要求？"
    "喷淋系统覆盖范围？"
    "消防水池容量如何计算？"
    "消防水泵房设置要求是什么？"
    "自动喷水灭火系统适用场所？"
    "气体灭火系统适用于哪些场所？"
    "泡沫灭火系统的应用场景有哪些？"
    
    # 防火分隔与构造 (31-40)
    "防火门等级如何划分？"
    "防火墙耐火极限要求是多少？"
    "防火卷帘设置要求是什么？"
    "防火分区面积如何确定？"
    "建筑外墙保温材料防火要求？"
    "电缆井管道井防火封堵要求？"
    "中庭防火设计要求有哪些？"
    "玻璃幕墙防火措施有哪些？"
    "屋顶承重构件耐火极限要求？"
    "地下室防火分区特殊要求？"
    
    # 报警与联动系统 (41-50)
    "火灾报警系统配置要求？"
    "火灾自动报警系统联动控制要求？"
    "消防广播系统的设置标准？"
    "消防电源切换时间限制？"
    "感烟探测器安装间距要求？"
    "感温探测器适用场所？"
    "手动报警按钮设置位置要求？"
    "消防控制室设置要求？"
    "火灾显示盘安装要求是什么？"
    "消防电话系统设置要求？"
    
    # 法律法规类 (51-60)
    "《中华人民共和国消防法》何时修订的？"
    "单位消防安全责任人职责有哪些？"
    "消防安全管理人职责是什么？"
    "违反消防法的处罚措施有哪些？"
    "建设工程消防设计审查验收流程？"
    "注册消防工程师执业范围？"
    "消防产品监督管理规定有哪些？"
    "高层民用建筑消防安全管理规定要点？"
    "浙江省消防条例有哪些特色规定？"
    "消防技术服务机构资质要求？"
    
    # 特殊场所消防 (61-70)
    "大型商业综合体消防安全管理要求？"
    "小型商业网点消防安全管理规范？"
    "居住出租房消防安全基本要求？"
    "建设工程施工现场消防安全要求？"
    "电动自行车停放充电场所消防要求？"
    "电动汽车充电设施消防安全标准？"
    "厨房油烟管道清洗周期是多久？"
    "养老院消防安全特殊要求？"
    "学校消防安全管理规定？"
    "医院消防安全重点部位有哪些？"
    
    # 检测与维护 (71-80)
    "建筑消防设施检测技术规程要求？"
    "消防设施维护保养周期是多久？"
    "灭火器维修期限规定？"
    "消防给水系统日常检查内容？"
    "防烟排烟系统检测要求？"
    "消防应急照明检测标准？"
    "重大火灾隐患判定方法？"
    "消防产品现场检查判定规则？"
    "建筑消防设施检测评定标准？"
    "消防控制室值班记录要求？"
    
    # 技术规范类 (81-90)
    "建筑材料燃烧性能分级标准？"
    "消防词汇国家标准定义？"
    "消防安全标志设置规范？"
    "消防应急照明和疏散指示系统技术要求？"
    "火力发电厂防火设计规范要点？"
    "变电站设计防火规范要求？"
    "醇基液体燃料使用安全技术规范？"
    "电动自行车安全技术规范GB17761要求？"
    "浙江省建筑消防设施检测评定规程？"
    "浙江消防技术指南2020版主要内容？"
    
    # 综合管理类 (91-100)
    "消防安全重点单位界定标准？"
    "微型消防站建设标准是什么？"
    "消防档案管理制度要求？"
    "员工消防安全培训内容？"
    "消防应急预案编制要求？"
    "火灾隐患整改流程是什么？"
    "消防验收需要提交哪些资料？"
    "消防安全评估报告包含哪些内容？"
    "消防保险制度相关规定？"
    "智慧消防建设标准要求？"
)

echo "开始测试..."
echo ""

start_time=$(date +%s%N)

# 发送并发请求，记录每个请求的处理时间
pids=()
batch_num=1
batch_times_file="/tmp/batch_times.txt"

for i in $(seq 1 $NUM_REQUESTS); do
    # 循环使用问题
    question_idx=$(( (i - 1) % ${#questions[@]} ))
    question="${questions[$question_idx]}"
    
    # 后台发送请求，并记录时间
    (
        req_start=$(date +%s%N)
        curl -s -X POST http://localhost:8000/api/v1/chat \
            -H "Content-Type: application/json" \
            -d "{\"question\": \"$question\"}" > /tmp/test_result_$i.json
        req_end=$(date +%s%N)
        req_elapsed=$(( (req_end - req_start) / 1000000 ))
        echo "$req_elapsed" >> "$batch_times_file"
        echo "请求 $i: ${req_elapsed} ms"
    ) &
    
    pids+=($!)
    
    # 控制并发数
    if [ ${#pids[@]} -ge $CONCURRENCY ]; then
        # 记录批次开始时间
        batch_start=$(date +%s%N)
        
        # 等待当前批次完成
        for pid in "${pids[@]}"; do
            wait $pid
        done
        
        # 计算批次耗时
        batch_end=$(date +%s%N)
        batch_elapsed=$(( (batch_end - batch_start) / 1000000 ))
        batch_avg_by_time=$(( batch_elapsed / ${#pids[@]} ))
        
        # 计算实际平均耗时（所有请求耗时之和 / 请求数）
        if [ -f "$batch_times_file" ]; then
            actual_avg=$(awk '{sum+=$1; count++} END {printf "%.0f", sum/count}' "$batch_times_file")
            rm -f "$batch_times_file"
        else
            actual_avg=0
        fi
        
        echo "📊 批次 $batch_num (并发${#pids[@]}): 总耗时 ${batch_elapsed} ms, 批次平均 ${batch_avg_by_time} ms, 实际平均 ${actual_avg} ms"
        
        pids=()
        batch_num=$((batch_num + 1))
    fi
done

# 等待最后一批（如果有剩余）
if [ ${#pids[@]} -gt 0 ]; then
    batch_start=$(date +%s%N)
    
    for pid in "${pids[@]}"; do
        wait $pid
    done
    
    batch_end=$(date +%s%N)
    batch_elapsed=$(( (batch_end - batch_start) / 1000000 ))
    batch_avg_by_time=$(( batch_elapsed / ${#pids[@]} ))
    
    # 计算实际平均耗时
    if [ -f "$batch_times_file" ]; then
        actual_avg=$(awk '{sum+=$1; count++} END {printf "%.0f", sum/count}' "$batch_times_file")
        rm -f "$batch_times_file"
    else
        actual_avg=0
    fi
    
    echo "📊 批次 $batch_num (并发${#pids[@]}): 总耗时 ${batch_elapsed} ms, 批次平均 ${batch_avg_by_time} ms, 实际平均 ${actual_avg} ms"
fi

# 等待所有请求完成
wait

end_time=$(date +%s%N)
elapsed=$(( (end_time - start_time) / 1000000 ))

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

echo ""
echo "=== 测试结果汇总 ==="
echo "总耗时: ${elapsed} ms ($(( elapsed / 1000 )) 秒)"
echo "平均每个请求: $(( elapsed / NUM_REQUESTS )) ms"
echo "吞吐量: $(( NUM_REQUESTS * 1000 / elapsed )) 请求/秒"
echo "成功: $success / $NUM_REQUESTS"
echo "失败: $failed / $NUM_REQUESTS"

echo ""
echo "=== 问题与答案详情 ==="
for i in $(seq 1 $NUM_REQUESTS); do
    if [ -f "/tmp/test_result_$i.json" ]; then
        # 提取问题和答案
        question_idx=$(( (i - 1) % ${#questions[@]} ))
        question="${questions[$question_idx]}"
        
        # 使用 python3 解析 JSON 提取 answer
        answer=$(python3 -c "
import json, sys
try:
    with open('/tmp/test_result_$i.json', 'r') as f:
        data = json.load(f)
    print(data.get('answer', 'N/A'))
except:
    print('N/A')
")
        
        echo ""
        echo "--- 请求 $i ---"
        echo "问题: $question"
        echo "答案: $answer"
    fi
done

echo ""
echo "测试完成！"

# 清理临时文件
rm -f /tmp/test_result_*.json
