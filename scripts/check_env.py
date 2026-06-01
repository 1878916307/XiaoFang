"""
环境验证脚本
验证 GPU、CUDA、PyTorch 等是否正确安装
"""

import sys
import torch

def check_python():
    """检查 Python 版本"""
    print("=" * 60)
    print("Python 环境检查")
    print("=" * 60)
    print(f"Python 版本: {sys.version}")
    print(f"Python 路径: {sys.executable}")
    print()

def check_cuda():
    """检查 CUDA 可用性"""
    print("=" * 60)
    print("CUDA 环境检查")
    print("=" * 60)
    
    cuda_available = torch.cuda.is_available()
    print(f"CUDA 可用: {cuda_available}")
    
    if cuda_available:
        print(f"CUDA 版本: {torch.version.cuda}")
        print(f"cuDNN 版本: {torch.backends.cudnn.version()}")
        print(f"GPU 数量: {torch.cuda.device_count()}")
        
        for i in range(torch.cuda.device_count()):
            print(f"\nGPU {i}:")
            print(f"  名称: {torch.cuda.get_device_name(i)}")
            print(f"  显存总量: {torch.cuda.get_device_properties(i).total_memory / 1024**3:.2f} GB")
            print(f"  计算能力: {torch.cuda.get_device_capability(i)}")
    else:
        print("⚠️  CUDA 不可用！请检查 NVIDIA 驱动和 CUDA 安装")
    print()

def check_torch():
    """检查 PyTorch"""
    print("=" * 60)
    print("PyTorch 环境检查")
    print("=" * 60)
    print(f"PyTorch 版本: {torch.__version__}")
    print(f"安装路径: {torch.__file__}")
    print()

def test_gpu_compute():
    """测试 GPU 计算能力"""
    print("=" * 60)
    print("GPU 计算测试")
    print("=" * 60)
    
    if not torch.cuda.is_available():
        print("⚠️  CUDA 不可用，跳过测试")
        return
    
    try:
        # 创建一个大矩阵进行乘法运算
        size = 5000
        print(f"执行 {size}x{size} 矩阵乘法测试...")
        
        a = torch.randn(size, size, device='cuda')
        b = torch.randn(size, size, device='cuda')
        
        import time
        start = time.time()
        c = torch.matmul(a, b)
        end = time.time()
        
        print(f"✅ GPU 计算测试通过")
        print(f"   耗时: {(end - start) * 1000:.2f} ms")
        print(f"   结果形状: {c.shape}")
    except Exception as e:
        print(f"❌ GPU 计算测试失败: {e}")
    print()

def check_packages():
    """检查关键依赖包"""
    print("=" * 60)
    print("关键依赖包检查")
    print("=" * 60)
    
    packages = [
        'transformers',
        'accelerate',
        'bitsandbytes',
    ]
    
    for package in packages:
        try:
            mod = __import__(package)
            version = getattr(mod, '__version__', 'unknown')
            print(f"✅ {package}: {version}")
        except ImportError:
            print(f"❌ {package}: 未安装")
    print()

def main():
    """主函数"""
    print("\n🔍 开始环境验证...\n")
    
    check_python()
    check_cuda()
    check_torch()
    test_gpu_compute()
    check_packages()
    
    print("=" * 60)
    print("✅ 环境验证完成")
    print("=" * 60)
    
    # 总结
    if torch.cuda.is_available():
        print("\n🎉 环境配置正确！可以开始开发。")
        gpu_name = torch.cuda.get_device_name(0)
        gpu_memory = torch.cuda.get_device_properties(0).total_memory / 1024**3
        print(f"   GPU: {gpu_name} ({gpu_memory:.2f} GB)")
    else:
        print("\n⚠️  环境配置有问题，请检查 CUDA 安装。")

if __name__ == "__main__":
    main()
