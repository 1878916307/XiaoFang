#!/usr/bin/env python3
"""
GPU 可见性测试脚本

演示 CUDA_VISIBLE_DEVICES 如何控制进程能看到的 GPU
"""

import os
import torch


def test_gpu_visibility():
    """测试当前进程能看到的 GPU"""
    
    print("=" * 80)
    print("🔍 GPU 可见性测试")
    print("=" * 80)
    
    # 1. 显示环境变量
    visible_devices = os.environ.get('CUDA_VISIBLE_DEVICES', '未设置（可以看到所有 GPU）')
    print(f"\n📌 CUDA_VISIBLE_DEVICES: {visible_devices}")
    
    # 2. 检测到的 GPU 数量
    gpu_count = torch.cuda.device_count()
    print(f"📊 torch.cuda.device_count(): {gpu_count}")
    
    # 3. 每个 GPU 的信息
    if gpu_count > 0:
        print(f"\n💻 可用的 GPU:")
        for i in range(gpu_count):
            props = torch.cuda.get_device_properties(i)
            print(f"   GPU {i}:")
            print(f"     - 名称: {props.name}")
            print(f"     - 显存: {props.total_memory / 1024**3:.2f} GB")
            print(f"     - 计算能力: {props.major}.{props.minor}")
            
            # 当前使用情况
            allocated = torch.cuda.memory_allocated(i) / 1024**2
            reserved = torch.cuda.memory_reserved(i) / 1024**2
            print(f"     - 已分配显存: {allocated:.2f} MB")
            print(f"     - 已预留显存: {reserved:.2f} MB")
    else:
        print("\n❌ 没有检测到 GPU")
    
    # 4. 当前设备
    if gpu_count > 0:
        current = torch.cuda.current_device()
        print(f"\n🎯 当前设备索引: {current}")
        print(f"   设备名称: {torch.cuda.get_device_name(current)}")
    
    print("\n" + "=" * 80)


if __name__ == "__main__":
    test_gpu_visibility()
    
    print("\n💡 测试说明:")
    print("   1. 不设置环境变量: python test_gpu_visibility.py")
    print("      → 可以看到所有 GPU")
    print("\n   2. 只看 GPU 0: CUDA_VISIBLE_DEVICES=0 python test_gpu_visibility.py")
    print("      → 只能看到 GPU 0")
    print("\n   3. 只看 GPU 1: CUDA_VISIBLE_DEVICES=1 python test_gpu_visibility.py")
    print("      → 只能看到 GPU 1")
    print("\n   4. 看 GPU 0 和 1: CUDA_VISIBLE_DEVICES=0,1 python test_gpu_visibility.py")
    print("      → 可以看到 GPU 0 和 1")
