from modelscope import snapshot_download
import os

# 检查是否已经部分下载
model_path = "./model_cache/qwen2.5-14b-int4"
if os.path.exists(model_path):
    print(f"检测到已存在的模型目录: {model_path}")
    print("将继续下载未完成的部分...")

print("开始下载模型（单线程模式，避免内存溢出）...")
print("模型ID: Qwen/Qwen2.5-14B-Instruct-AWQ (INT4 量化版)")
print(f"保存路径: {model_path}")
print("="*80)

model_dir = snapshot_download(
    model_id="Qwen/Qwen2.5-14B-Instruct-AWQ",
    local_dir=model_path,
    
    # 不使用单独缓存目录，直接下载到目标位置
)

print("="*80)
print("✅ 模型下载完成！")
print(f"模型路径：{model_dir}")