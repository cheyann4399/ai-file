"""
调试脚本：手动运行 RAG 处理，查看完整错误信息。
用法：在 backend 目录下执行  python test_rag.py
"""
import sys
from pathlib import Path

# 确保 backend 为工作目录
sys.path.insert(0, str(Path(__file__).resolve().parent))

def main():
    storage = Path(__file__).parent / "storage"
    files = list(storage.glob("*.txt")) + list(storage.glob("*.pdf"))
    if not files:
        print("storage 目录下没有 .txt 或 .pdf 文件")
        return

    # 选第一个文件测试
    test_file = files[0]
    print(f"测试文件: {test_file.name}")
    print("=" * 50)

    try:
        from services.rag_pipeline import process_document
        ok, msg = process_document(
            str(test_file),
            file_id=999,
            file_name=test_file.name,
        )
        print(f"结果: {'成功' if ok else '失败'}")
        print(f"消息: {msg}")
    except Exception as e:
        print(f"异常: {type(e).__name__}: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    main()
