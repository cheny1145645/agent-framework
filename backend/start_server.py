"""
OmniAgent 启动脚本
"""
import os
import sys
import subprocess
import time
import signal

# 设置 PYTHONPATH
backend_dir = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, backend_dir)

def kill_port_8000():
    """杀掉占用8000端口的进程"""
    try:
        result = subprocess.run(
            ['netstat', '-ano'],
            capture_output=True,
            text=True,
            encoding='utf-8',
            errors='ignore'
        )
        for line in result.stdout.split('\n'):
            if ':8000' in line and 'LISTENING' in line:
                parts = line.split()
                if parts:
                    pid = parts[-1]
                    if pid.isdigit():
                        print(f"   终止进程 {pid}")
                        subprocess.run(['taskkill', '/F', '/PID', pid],
                                     capture_output=True)
    except Exception as e:
        print(f"   清理端口时出错: {e}")

def main():
    print("=" * 50)
    print("   OmniAgent 后端启动器")
    print("=" * 50)
    print()

    # 1. 清理端口
    print("[1/3] 清理端口 8000...")
    kill_port_8000()
    time.sleep(1)
    print()

    # 2. 检查Python
    print("[2/3] 检查 Python...")
    result = subprocess.run(['python', '--version'],
                           capture_output=True,
                           text=True)
    print(f"   {result.stdout.strip()}")
    print()

    # 3. 启动后端
    print("[3/3] 启动后端...")
    print()
    print("   访问 http://localhost:8000")
    print("   按 Ctrl+C 停止")
    print()

    os.chdir(backend_dir)

    try:
        # 启动 uvicorn
        proc = subprocess.Popen(
            [sys.executable, '-m', 'uvicorn', 'app.main:app',
             '--host', '0.0.0.0', '--port', '8000', '--reload'],
            cwd=backend_dir
        )

        # 等待启动
        time.sleep(3)

        # 检查是否成功
        try:
            import urllib.request
            response = urllib.request.urlopen('http://localhost:8000/health', timeout=5)
            if response.status == 200:
                print("   后端已就绪!")
        except:
            print("   等待后端启动...")

        # 等待进程结束
        proc.wait()

    except KeyboardInterrupt:
        print("\n   正在停止后端...")
        proc.terminate()
        proc.wait()
        print("   已停止")

if __name__ == '__main__':
    main()
